"""Session 3: forearm bones to the BodyParts3D scan position + joint rig + skinned models.
Run AFTER tools/build_models.py (needs data/raw/models_raw/*.glb and data/raw/bones_full.npz):
  python3 -I tools/build_rig.py     (~1 min; needs numpy, scipy, Node.js npx for meshopt)
Writes models/*.glb (3-joint skin: humerus > ulna > radius), data/rig.json, data/landmarks.json (rig rest pose),
'moves_with' in data/structures.json, data/raw/models_rig/*.glb (uncompressed), data/raw/rig_rest.npz."""
import os, sys, json, subprocess, time
import numpy as np
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, 'tools'))
import glbio, glbskin, landmarks, scanpose, rig_axes, rig_weights, ecfg
from rgeom import atlas_to_model, unit

RAW, MODELS, DATA = (os.path.join(ROOT, p) for p in ('data/raw', 'models', 'data'))
BONES = ('humerus', 'ulna', 'radius')
C = np.array([[1., 0, 0], [0, 0, 1], [0, -1, 0]])                 # model = C @ atlas
LOG = open(os.path.join(RAW, 'rig_log.txt'), 'w')


def log(*a):
    s = ' '.join(str(x) for x in a); print(s); LOG.write(s + '\n'); LOG.flush()


def to_model_matrix(M):
    out = np.eye(4); out[:3, :3] = C @ M[:3, :3] @ C.T; out[:3, 3] = C @ M[:3, 3]; return out


def main():
    t0 = time.time()
    keep = os.path.join(RAW, 'landmarks_atlas.json')                 # Session 2 landmarks (atlas pose)
    cur = json.load(open(os.path.join(DATA, 'landmarks.json')))
    if 'scan_move' not in cur:
        json.dump(cur, open(keep, 'w'), indent=1)
    old_lm = json.load(open(keep))
    d = np.load(os.path.join(RAW, 'bones_full.npz'))
    full = {b: (d[b + '_v'], d[b + '_f'], d[b + '_c']) for b in BONES}
    D = scanpose.deltas(full)                                        # atlas frame
    move = {}
    for b in ('ulna', 'radius'):
        ang, mean, mx = scanpose.describe(D[b], full[b][0])
        move[b] = dict(rotation_deg=round(ang, 2), mean_mm=round(mean, 2), max_mm=round(mx, 2))
        log('scan move %-6s rotation %.2f deg, mean %.2f mm, max %.2f mm' % (b, ang, mean, mx))
    new = {b: (scanpose.apply(D[b], v), f, c) for b, (v, f, c) in full.items()}
    lm = landmarks.compute(new)
    band = old_lm['crop_band_model_y']
    landmarks.write(lm, os.path.join(DATA, 'landmarks.json'), (band[0], band[1]),
                    about='Bone landmarks on the full (uncropped) bones in the RIG REST POSE (Session 3): BodyParts3D '
                          'humerus ICP-fitted to Z-Anatomy; radius and ulna moved to their BodyParts3D scan position '
                          'relative to the humerus (owner, Session 3). Built by tools/build_rig.py + landmarks.py.',
                    extra=dict(scan_move=move, atlas_pose_points={k: v for k, v in old_lm['points'].items()
                                                                   if k not in ('lateral_epicondyle', 'medial_epicondyle',
                                                                                'capitellum_centre', 'trochlea_centre')}))
    P = json.load(open(os.path.join(DATA, 'landmarks.json')))['points']
    bones_new = {b: (atlas_to_model(new[b][0]), new[b][1]) for b in BONES}
    np.savez(os.path.join(RAW, 'bones_rig.npz'), **{'%s_%s' % (b, n): a for b in BONES
                                                    for n, a in (('v', bones_new[b][0]), ('f', bones_new[b][1]))})
    rig = rig_axes.build(bones_new, P)
    log('rig measures', json.dumps(rig['measures']))

    data = {g: glbio.read(os.path.join(RAW, 'models_raw', g + '.glb')) for g in ecfg.GROUPS}
    bones_old = [(atlas_to_model(full[b][0]), full[b][1]) for b in BONES]
    P0 = {k: np.array(v) for k, v in old_lm['points'].items()}
    J0 = (P0['capitellum_centre'] + P0['trochlea_centre']) / 2
    up0 = np.array(rig['shafts']['humerus_up'])
    rax0 = (P0['radial_head_centre'], unit(P0['ulnar_head_centre'] - P0['radial_head_centre']))
    Wd = rig_weights.compute(data, bones_old, J0, up0, band[1], rax0)
    log('weights done %.0f s' % (time.time() - t0))

    Dm = {b: to_model_matrix(D[b]) for b in BONES}
    names, parents, heads = rig['joints']['names'], rig['joints']['parents'], rig['joints']['heads']
    os.makedirs(os.path.join(RAW, 'models_rig'), exist_ok=True)
    rest, moves = {}, {}
    for g in ecfg.GROUPS:
        geo, wts = {}, {}
        for node in data[g]:
            e = Wd[node]
            Ws = e['W'].copy()
            if e['name'] == 'Annular ligament of radius':             # the ring stays around the radial head
                Ws[:] = [0, 0, 1]
            Un = rig_axes.skin(Dm, Ws, e['U'])
            geo[node] = [(Un[m], None) for m in e['maps']]
            Wt = rig_axes.twist_weights(e['W'])
            wts[node] = [Wt[m] for m in e['maps']]
            rest[node] = (Un, Wt, g)
            mw = e['W'].mean(0)
            moves[e['name']] = dict({b: round(float(w), 2) for b, w in zip(BONES, mw) if w >= 0.005}, rule=e['rule'])
        raw = os.path.join(RAW, 'models_rig', g + '.glb')
        glbskin.add_skin(os.path.join(RAW, 'models_raw', g + '.glb'), raw, names, parents, heads, wts, geo)
        out = os.path.join(MODELS, g + '.glb')
        subprocess.run('npx -y -q @gltf-transform/cli meshopt "%s" "%s" --level medium' % (raw, out),
                       shell=True, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        log('%-12s %3d objects -> %s (%.2f MB)' % (g, len(data[g]), out, os.path.getsize(out) / 1e6))
    keys = sorted(rest)
    np.savez(os.path.join(RAW, 'rig_rest.npz'), names=np.array(keys), groups=np.array([rest[k][2] for k in keys]),
             **{'U%d' % i: rest[k][0] for i, k in enumerate(keys)}, **{'W%d' % i: rest[k][1] for i, k in enumerate(keys)})

    st = json.load(open(os.path.join(DATA, 'structures.json')))
    for s in st['structures']:
        if s.get('node'):
            s['moves_with'] = moves.get(rig_weights.base(s['node']), s.get('moves_with'))
    json.dump(st, open(os.path.join(DATA, 'structures.json'), 'w'), indent=1)
    rig.update(
        _about='Elbow joint rig (Session 3), model frame (metres, +x patient left, +y up, +z anterior). Built by '
               'tools/build_rig.py; axes and angle definitions in tools/rig_axes.py. Pose: ulna turns (flex - '
               'flexion.rest_deg) deg about flexion.axis through flexion.point; radius additionally turns '
               '(rotation - rotation.rest_deg) deg about rotation.axis through rotation.point. glTF skin joints '
               '"rig:humerus" > "rig:ulna" > "rig:radius" at joints.heads, rest rotation identity; twist joints '
               '"rig:flexK" (child of humerus) turn K/6 of the flexion change, "rig:rotK" (child of ulna) K/6 of the '
               'rotation change (see tools/rig_axes.py).',
        definitions=dict(flexion='angle between humeral and ulnar shaft axes about the flexion axis; 0 = straight',
                         rotation='radial styloid position around the rotation axis; 0 = neutral (styloid towards '
                                  'the humeral shaft when the elbow is at 90 deg, thumb up); + supination, - pronation'),
        ranges_source=dict(flexion='SPEC (0-140 deg)', rotation='owner (orthopaedic surgeon), Session 3: pronation 80 deg, supination 85 deg. The atlas rest pose (86.5 deg) is 1.5 deg past full supination.'),
        scan_move=move, presets={'extension (anatomical position)': [0, ROT[1]], '90 pronation': [90, ROT[0]], '90 neutral': [90, 0],
                                 '90 supination': [90, ROT[1]]})
    json.dump(rig, open(os.path.join(DATA, 'rig.json'), 'w'), indent=1)
    log('done %.0f s' % (time.time() - t0))


ROT = rig_axes.ROT_RANGE
if __name__ == '__main__':
    main()
