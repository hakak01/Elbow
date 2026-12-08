"""Session 3 rig check: pose the skinned model (same math as the viewer: tools/rig_axes.pose + linear blend
skinning) and count what passes through bone. Run after build_rig.py:  python3 -I tools/check_rig.py
Bones: deepest point of one bone inside another, and the joint gaps (radial head-capitellum, ulna-trochlea).
Tissues: vertices more than DEPTH mm inside a bone, minus those already inside at the rest pose (atlas
imperfections). Writes data/raw/check_rig.txt and 'collision_check' in data/rig.json."""
import os, sys, json
import numpy as np
from scipy.spatial import cKDTree
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, 'tools'))
import rig_axes, corrective
from rgeom import SDF, xf, MM

BONES = ('humerus', 'ulna', 'radius')
DEPTH = 1.0                                         # mm
PRO, SUP = rig_axes.ROT_RANGE
POSES = [('rest (atlas)', None, None), ('extension, supination', 0, SUP), ('extension, neutral', 0, 0),
         ('90, pronation', 90, PRO), ('90, neutral', 90, 0), ('90, supination', 90, SUP),
         ('140, pronation', 140, PRO), ('140, neutral', 140, 0), ('140, supination', 140, SUP)]


def inside(sdfs, Ms, Q):
    """Depth (mm, >0 = inside) of points Q (posed) in each posed bone -> (n, 3)."""
    out = []
    for b, s in zip(BONES, sdfs):
        Mi = np.linalg.inv(Ms[b])
        out.append(-s(xf(Mi, Q)) / MM)
    return np.stack(out, 1)


def main():
    rig = json.load(open(os.path.join(ROOT, 'data/rig.json')))
    d = np.load(os.path.join(ROOT, 'data/raw/bones_rig.npz'))
    bv = {b: (d[b + '_v'], d[b + '_f']) for b in BONES}
    sdfs = [SDF(*bv[b]) for b in BONES]
    t = np.load(os.path.join(ROOT, 'data/raw/rig_rest.npz'))
    names, groups = list(t['names']), list(t['groups'])
    Dc = corrective.load()                          # fix B corrective shapes (empty before build_flex.py)
    tis = [(n, g, t['U%d' % i], t['W%d' % i], Dc.get(i)) for i, (n, g) in enumerate(zip(names, groups))
           if g not in ('bones', 'attachments')]
    P = {k: np.array(v) for k, v in json.load(open(os.path.join(ROOT, 'data/landmarks.json')))['points'].items()}
    rest = rig['flexion']['rest_deg'], rig['rotation']['rest_deg']
    base = {}
    lines, summary = [], []
    hdr = '%-24s %8s %8s %8s %8s | %7s %7s %7s %7s | worst' % (
        'pose', 'U in H', 'R in H', 'R in U', 'RH-cap', 'muscle', 'ligam', 'nerve', 'vessel')
    lines.append(hdr)
    for label, fl, ro in POSES:
        fl, ro = (rest if fl is None else (fl, ro))
        Ms = rig_axes.pose(rig, fl, ro)
        V = {b: xf(Ms[b], bv[b][0]) for b in BONES}
        dep = lambda a, k: max(0.0, float(inside([sdfs[k]], {BONES[0]: Ms[BONES[k]]}, V[a])[:, 0].max()))
        uh, rh, ru = dep('ulna', 0), dep('radius', 0), dep('radius', 1)
        cap = xf(Ms['humerus'], P['capitellum_centre'][None])
        rad_top = cKDTree(V['radius']).query(cap)[0][0] / MM - json.load(open(
            os.path.join(ROOT, 'data/landmarks.json')))['checks']['capitellum_radius_mm']
        cnt = {'muscles': 0, 'ligaments': 0, 'nerves': 0, 'vessels': 0}
        worst = []
        cw = corrective.influences(rig['flexion']['rest_deg'], fl)
        for n, g, U, W, D in tis:
            Q = rig_axes.skin(Ms, W, corrective.rest(U, D, cw), rig['joints']['names'])
            D = inside(sdfs, Ms, Q).max(1) > DEPTH
            if label.startswith('rest'):
                base[n] = D
            k = int((D & ~base[n]).sum())
            cnt[g] += k
            if k:
                worst.append((k, n))
        worst.sort(reverse=True)
        w = ', '.join('%s %d' % (n, k) for k, n in worst[:3])
        lines.append('%-24s %8.1f %8.1f %8.1f %8.1f | %7d %7d %7d %7d | %s' % (
            label, uh, rh, ru, rad_top, cnt['muscles'], cnt['ligaments'], cnt['nerves'], cnt['vessels'], w))
        summary.append(dict(pose=label, flexion=round(fl, 1), rotation=round(ro, 1),
                            bone_overlap_mm=dict(ulna_in_humerus=round(uh, 1), radius_in_humerus=round(rh, 1),
                                                 radius_in_ulna=round(ru, 1)),
                            radial_head_to_capitellum_surface_mm=round(rad_top, 1),
                            tissue_vertices_newly_in_bone=cnt, worst=[[n, k] for k, n in worst[:5]]))
    base_n = sum(int(v.sum()) for v in base.values())
    lines.append('tissue vertices > %.0f mm inside bone already at rest: %d of %d (not counted above)' % (
        DEPTH, base_n, sum(len(x[2]) for x in tis)))
    lines.append('U/R in H = deepest point of ulna/radius inside humerus (mm); RH-cap = radius surface to capitellum'
                 ' sphere (mm, > 0 = gap)')
    open(os.path.join(ROOT, 'data/raw/check_rig.txt'), 'w').write('\n'.join(lines) + '\n')
    print('\n'.join(lines))
    rig['collision_check'] = dict(depth_limit_mm=DEPTH, poses=summary, tissue_vertices_in_bone_at_rest=base_n)
    json.dump(rig, open(os.path.join(ROOT, 'data/rig.json'), 'w'), indent=1)


if __name__ == '__main__':
    main()
