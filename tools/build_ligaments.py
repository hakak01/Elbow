"""Ligament session: MCL anterior + posterior bundles, radial collateral ligament and LUCL as bands between
published footprint centres (tools/ligfoot.py; sources in data/ligaments.json and docs/SOURCES.md).
Run AFTER tools/build_models.py and BEFORE tools/build_rig.py:  python3 -I tools/build_ligaments.py  (~30 s)
Footprints are found and the bands laid over the bones in the rig rest pose (same bones and rig as build_rig.py);
then each band is moved back to the atlas pose with the weights build_rig.py will give it (rig_weights 'band between
2 bones': humerus -> ulna), so that build_rig.py treats it like every other ligament and returns it to this shape. Writes: new nodes in data/raw/models_raw/ligaments.glb,
data/ligaments.json, entries in data/structures.json. The atlas 'Ulnar collateral ligament' and 'Radial
collateral ligament' are left out (tools/ecfg.py REPLACED)."""
import os, sys, json
import numpy as np
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, 'tools'))
import glbio, scanpose, landmarks, rig_axes, rig_weights, ligfoot, band, ecfg
from rgeom import atlas_to_model, xf, smoothstep, MM

RAW, DATA = os.path.join(ROOT, 'data/raw'), os.path.join(ROOT, 'data')
BONES = ('humerus', 'ulna', 'radius')
C = np.array([[1., 0, 0], [0, 0, 1], [0, -1, 0]])                 # model = C @ atlas
GLB = os.path.join(RAW, 'models_raw', 'ligaments.glb')
AB_LEN, AB_W0, AB_W1 = 29.7, 9.4, 3.2   # Camp: footprint length 29.7, proximal width 9.4 (Labott), area 187.6 ->
                                        # distal width (2 x 187.6 / 29.7 - 9.4) = 3.2 mm (straight taper)


def rest_pose():
    """Same steps as build_rig.py: forearm bones to the BodyParts3D scan position, landmarks, rig."""
    d = np.load(os.path.join(RAW, 'bones_full.npz'))
    full = {b: (d[b + '_v'], d[b + '_f'], d[b + '_c']) for b in BONES}
    D = scanpose.deltas(full)
    new = {b: (scanpose.apply(D[b], v), f, c) for b, (v, f, c) in full.items()}
    P = {k: atlas_to_model(v) for k, v in landmarks.compute(new)['points'].items()}
    rest = {b: (atlas_to_model(new[b][0]), new[b][1]) for b in BONES}
    atlas = {b: (atlas_to_model(full[b][0]), full[b][1]) for b in BONES}
    Dm = {}
    for b in BONES:
        M = np.eye(4); M[:3, :3] = C @ D[b][:3, :3] @ C.T; M[:3, 3] = C @ D[b][:3, 3]; Dm[b] = M
    return rest, atlas, {b: full[b][2] for b in BONES}, P, rig_axes.build(rest, P), Dm


def along(R, s_mm):
    """Point at arc length s (mm) along polyline R."""
    s = np.r_[0, np.cumsum(np.linalg.norm(np.diff(R, axis=0), axis=1))] / MM
    return np.c_[[np.interp(s_mm, s, R[:, k]) for k in range(3)]].T


def main():
    rest, atlas, cart, P, rig, Dm = rest_pose()
    B = ligfoot.Bones(rest, cart, P, rig)
    L = B.landmarks(); Fp = B.footprints(L)
    ann = glbio.read(GLB)['Annular ligament of radius'][0]
    ann = (xf(Dm['radius'], ann[0]), ann[1])                          # rest pose: build_rig skins it to the radius
    J = np.array(rig['flexion']['point'])
    bed = band.Bed(list(rest.values()), J)
    sweep = [(xf(rig_axes.pose(rig, rig['flexion']['rest_deg'], r)['radius'], rest['radius'][0]), rest['radius'][1])
             for r in (-80, -50, -20, 10, 40)]                         # radial head in every rotation (LUCL, RCL)
    bed_lat = band.Bed(list(rest.values()) + [ann] + sweep, J)
    field = rig_weights.Field([rest[b] for b in BONES])
    ulna_back = np.linalg.inv(Dm['ulna'])
    # AB footprint along the medial ulnar ridge (from the articular margin), tapered
    s = np.arange(0, AB_LEN + 0.01, 3.0)
    ridge = along(L['_medial_ridge'], s)
    sc = AB_LEN * (AB_W0 + 2 * AB_W1) / (3 * (AB_W0 + AB_W1))             # centroid of the taper from the top
    Fp['ab_insertion_centroid'] = along(L['_medial_ridge'], [sc])[0]
    Fp['ab_insertion_distal_end'] = ridge[-1]
    lat_most = ann[0][np.argmax(ann[0] @ B.lat)]                       # most lateral point of the ring
    abo, pbo = Fp['ab_origin'], Fp['pb_origin']
    defs = [
        dict(name='Anterior bundle of ulnar collateral ligament', spec=['MCL anterior bundle'], bed=bed, lift=-B.lat,
             ctrl=[abo, (abo + ridge[0]) / 2] + list(ridge),
             on=[True, False] + [True] * len(ridge),
             width=[ligfoot.area_d(32.3), 6.23] + list(AB_W0 + (AB_W1 - AB_W0) * s / AB_LEN),
             thick=[4.8, 4.8] + list(4.8 + (1.0 - 4.8) * s / AB_LEN),
             src=['camp2018', 'frangiamore2018', 'labott2018', 'saengsirinavin2022', 'ciccotti2014', 'weber2009'],
             how='origin: medial epicondyle apex + 8.5 mm distal + 7.8 mm anterior, onto the bone (Frangiamore); '
                 'insertion: from the articular margin above the sublime tubercle apex 29.7 mm down the medial '
                 'ulnar ridge (Camp), width 9.4 -> 3.2 mm (area 187.6 mm2), thickness 4.8 -> 1.0 mm; origin width '
                 '6.4 mm (area 32.3 mm2), mid-substance 6.2 mm (Saengsirinavin), thickness 4.8 mm (Ciccotti US)'),
        dict(name='Posterior bundle of ulnar collateral ligament', spec=['MCL posterior bundle'], bed=bed, lift=-B.lat,
             ctrl=[pbo, (pbo + Fp['pb_insertion']) / 2, Fp['pb_insertion']],
             on=[True, False, True], width=[ligfoot.area_d(25.9), 5.1, ligfoot.area_d(15.8)], thick=[2.5] * 3,
             src=['camp2018', 'grays', 'fukai2022'],
             how='origin: 5.4 mm posterior of the AB origin centre (Camp; text says "PB insertion", read as PB '
                 'origin: owner to confirm); insertion: medial edge of the olecranon articular surface (Gray\'s) at '
                 '16.4 mm from the origin in extension (Camp Table 3); widths from the footprint areas 25.9 / 15.8 '
                 'mm2; thickness 2.5 mm = posterior capsule (Fukai), PROVISIONAL: no free source for PB thickness'),
        dict(name='Lateral ulnar collateral ligament', spec=['Lateral ulnar collateral ligament (LUCL)'],
             bed=bed_lat, lift=B.lat, ctrl=[Fp['lucl_origin'], None, Fp['lucl_insertion']],
             on=[True, False, True], width=[ligfoot.area_d(16.6), 4.6, ligfoot.area_d(13.6)], thick=[4.8] * 3,
             src=['bernholt2020', 'fukai2022'],
             how='origin: lateral epicondyle + 7.1 mm anterior + 9.8 mm distal + 2.4 mm medial (Bernholt, extension, '
                 'humeral frame); insertion: supinator tubercle (crest point 26.8 mm below the radiocapitellar '
                 'joint line) + 1.4 mm anterior + 2.4 mm proximal + 1.2 mm medial; widths from the footprint areas '
                 '16.6 / 13.6 mm2; thickness 4.8 mm = capsulo-aponeurotic membrane (Fukai)'),
        dict(name='Radial collateral ligament', spec=['Radial collateral ligament'], bed=bed_lat, lift=B.lat,
             ctrl=[Fp['rcl_origin'], None, lat_most], on=[True, False, True],
             width=[ligfoot.area_d(44.3)] * 3, thick=[4.8] * 3, src=['bernholt2020', 'fukai2022'],
             how='origin: lateral epicondyle + 6.6 mm anterior + 5.6 mm distal + 1.6 mm medial (Bernholt); distal end '
                 'blends into the annular ligament (Bernholt, qualitative): most lateral point of the atlas annular '
                 'ligament; width 7.5 mm from the footprint area 44.3 mm2; thickness 4.8 mm (Fukai)')]
    objects, entries = [], []
    for dd in defs:
        ctrl = [None if c is None else np.asarray(c, float) for c in dd['ctrl']]
        if ctrl[1] is None:
            ctrl[1] = (ctrl[0] + ctrl[2]) / 2
        V, F, Cl = band.build(dd['bed'], np.array(ctrl), dd['width'], dd['thick'], dd['on'], dd['lift'])
        D = field.dists(V)                                             # rest -> atlas pose, rig_weights.band()
        t = smoothstep(0, 1, D[:, 0] / np.maximum(D[:, 0] + np.minimum(D[:, 1], D[:, 2]), 1e-9))[:, None]
        objects.append((dd['name'], (1 - t) * V + t * xf(ulna_back, V), F, 'ligament'))
        print('%-46s %5d tris, length %.1f mm' % (dd['name'], len(F),
                                                  np.linalg.norm(np.diff(Cl, axis=0), axis=1).sum() / MM))
        entries.append(dict(id=ecfg.slug(dd['name']), name=dd['name'], group='ligaments', file='models/ligaments.glb',
                            node=dd['name'], atlas=None, kind='band', spec=dd['spec'], extra=False, status='built',
                            source='built from papers: ' + ', '.join(dd['src']), materials=['ligament'],
                            triangles=int(len(F)), visible=True, moves_with=None, how=dd['how']))
    glbio.append(GLB, objects, ecfg.COLOURS, drop=('Ulnar collateral ligament', 'Radial collateral ligament'))
    write_json(B, L, Fp, defs, entries)


def write_json(B, L, Fp, defs, entries):
    BONE = dict(ab_origin='humerus', pb_origin='humerus', lucl_origin='humerus', rcl_origin='humerus',
                ab_insertion_apparent='ulna', ab_insertion_centroid='ulna', ab_insertion_distal_end='ulna',
                pb_insertion='ulna', lucl_insertion='ulna')
    r = lambda p: [round(float(x), 5) for x in p]
    dist = lambda a, b: round(float(np.linalg.norm(np.asarray(a) - np.asarray(b)) / MM), 2)
    lm = {k: r(v) for k, v in L.items() if not k.startswith('_')}
    doc = dict(
        _about='Ligament session: landmarks and footprint centres in the RIG REST POSE (model frame, metres: +x '
               'patient left, +y up, +z anterior). Built by tools/build_ligaments.py (tools/ligfoot.py, band.py). '
               'Measuring pose of Bernholt and Camp = full extension + supination (flexion 0, rotation 85).',
        sources=ligfoot.SRC, landmarks=lm,
        landmark_bone=dict(sublime_tubercle='ulna', ulnar_margin_at_sublime='ulna', trochlear_margin='humerus',
                           supinator_tubercle='ulna'),
        landmark_method=dict(
            sublime_tubercle='most medial point of the proximal ulna (cross-sections 5 mm above to 25 mm below the '
                             'coronoid tip, medial = humeral medial made perpendicular to the ulnar axis)',
            ulnar_margin_at_sublime='nearest proximal articular (cartilage) point of the ulna',
            trochlear_margin='most medial point of the distal humeral articular cartilage (Camp does not define it)',
            supinator_tubercle='point of the supinator crest (most lateral points of the ulnar cross-sections below '
                               'the radial notch) 26.8 mm distal to the radiocapitellar joint line in extension '
                               '(Bernholt); the bone mesh shows no separate bump there',
            rc_joint_line='level along the humeral shaft halfway between the lowest capitellar cartilage point and '
                          'the highest radial head point, in extension'),
        footprints={k: dict(point=r(v), bone=BONE[k]) for k, v in Fp.items()},
        bands=[dict(name=d['name'], sources=d['src'], how=d['how']) for d in defs],
        todo=['MCL transverse bundle (Cooper): Camp gives areas and the insertion 7.4 mm from the AB insertion centre, '
              'but no origin position in the free text -> needs a source (owner)',
              'Accessory lateral collateral ligament: Martin 1958 (open, PMC1245018) is a scan without text here, '
              'Barnes 2018 paywalled -> needs a source (owner)'],
        measures=dict(sublime_tubercle_to_articular_margin_mm=round(L['_sublime_to_margin_mm'], 2),
                      ab_origin_to_medial_epicondyle_mm=dist(Fp['ab_origin'], B.P['medial_epicondyle']),
                      ab_origin_to_trochlear_margin_mm=dist(Fp['ab_origin'], L['trochlear_margin']),
                      pb_origin_to_ab_origin_mm=dist(Fp['pb_origin'], Fp['ab_origin']),
                      ab_centroid_to_sublime_apex_mm=dist(Fp['ab_insertion_centroid'], L['sublime_tubercle']),
                      rc_gap_extension_mm=round(L['_rc_gap_mm'], 2),
                      lateral_epicondyle_above_rc_line_mm=round(float(
                          (B.P['lateral_epicondyle'] @ B.pd - L['_rc_joint_line']) / MM), 2)))
    json.dump(doc, open(os.path.join(DATA, 'ligaments.json'), 'w'), indent=1)
    print(json.dumps(doc['measures']))
    sp = os.path.join(DATA, 'structures.json'); st = json.load(open(sp))
    built = {s for e in entries for s in e['spec']} | {'MCL transverse bundle'}
    ids = {e['id'] for e in entries}
    st['structures'] = [e for e in st['structures'] if e['id'] not in ids and
                        not (e.get('status') in ('missing', 'todo') and set(e.get('spec') or []) & built)]
    st['structures'] += entries + [dict(id='mcl_transverse_bundle', name='MCL transverse bundle', group='ligaments',
                                        file=None, node=None, atlas=None, spec=['MCL transverse bundle'], extra=False,
                                        status='todo', todo=doc['todo'][0])]
    tri = sum(e['triangles'] for e in entries)
    st['files']['ligaments']['triangles'] = sum(e.get('triangles', 0) for e in st['structures']
                                                if e['group'] == 'ligaments' and e.get('file'))
    st['total_triangles'] = sum(e.get('triangles', 0) for e in st['structures'] if e.get('file'))
    json.dump(st, open(sp, 'w'), indent=1)
    print('structures.json: %d built ligament bands, %d triangles' % (len(entries), tri))


if __name__ == '__main__':
    main()
