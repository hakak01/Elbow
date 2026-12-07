"""Session 4, accuracy check 5 (qualitative): cross-sections of the posed model at 90 deg flexion, neutral
rotation, for comparison with Miller, Jobe & Wright 1995 (5 mm slices of elbows frozen at 90 deg).
Slices are 5 mm apart, perpendicular to the humeral shaft, from 40 mm above to 15 mm below the flexion-axis
centre; seen from distal (like a CT), anterior up, lateral on the left (right arm).
Writes data/raw/sections_90.svg (outlines in the SPEC colours) and data/raw/sections_90.txt (shortest
distance from each main nerve to bone in each slice).  Run:  python3 -I tools/sections.py [flexion rotation]"""
import os, sys
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from check_geom import Model, ROOT, BONES
from rgeom import MM, xf

LEVELS = np.arange(40, -16, -5)                     # mm along the humeral shaft from the flexion-axis centre
WIN = (-50, 50, -50, 130)                           # lateral..medial, posterior..anterior (mm) shown
PX = 2.0                                            # pixels per mm
COL = dict(bones='#e9e1c9', muscles='#c0453a', ligaments='#b9b09a', nerves='#f0cf2e', artery='#ff4040',
           vein='#4f7fe0', attachments=None)
WIDTH = dict(bones=1.6, muscles=0.6, ligaments=0.8, nerves=2.2, artery=1.2, vein=1.2)
MAIN = {'Median nerve': 'median', 'Radial nerve': 'radial', 'Deep branch of radial nerve': 'PIN',
        'Superficial branch of radial nerve': 'sup. radial', 'Ulnar nerve': 'ulnar',
        'Posterior interosseous nerve of forearm': 'PIN (Z-A)', 'Musculocutaneous nerve': 'musculocut.',
        'Lateral antebrachial cutaneous nerve': 'LABCN', 'Anterior interosseous nerve of forearm': 'AIN'}


def slice_mesh(V, F, o, n):
    """Segments where the plane (o, n) cuts triangles (V, F) -> (k, 2, 3)."""
    d = (V - o) @ n; D = d[F]
    s = np.sign(D); m = (s.min(1) < 0) & (s.max(1) > 0)
    out = []
    for T, dd in zip(F[m], D[m]):
        pts = []
        for a, b in ((0, 1), (1, 2), (2, 0)):
            if dd[a] * dd[b] < 0:
                f = dd[a] / (dd[a] - dd[b]); pts.append(V[T[a]] + f * (V[T[b]] - V[T[a]]))
        if len(pts) == 2:
            out.append(pts)
    return np.array(out).reshape(-1, 2, 3)


def main():
    fl, ro = (float(sys.argv[1]), float(sys.argv[2])) if len(sys.argv) > 2 else (90.0, 0.0)
    M = Model(groups=('muscles', 'ligaments', 'vessels', 'nerves'))
    Ms = M.pose(fl, ro)
    up, lat, ant = M.hum_up, M.flex_axis, M.ant
    objs = [('bones', b, xf(Ms[b], M.bones[b][0]), M.bones[b][1]) for b in BONES]
    for n, T in M.tis.items():
        if T['group'] != 'attachments':
            g = T['group'] if T['group'] != 'vessels' else ('vein' if 'vein' in n.lower() else 'artery')
            objs.append((g, n, M.verts(n, Ms), T['F']))
    order = ['muscles', 'ligaments', 'artery', 'vein', 'bones', 'nerves']
    objs.sort(key=lambda x: order.index(x[0]))
    pw, ph = (WIN[1] - WIN[0]) * PX, (WIN[3] - WIN[2]) * PX
    cols = 6; rows = int(np.ceil(len(LEVELS) / cols))
    W, H = cols * (pw + 10) + 10, rows * (ph + 40) + 40
    svg = ['<svg xmlns="http://www.w3.org/2000/svg" width="%d" height="%d" font-family="sans-serif">' % (W, H),
           '<rect width="100%%" height="100%%" fill="#1c2026"/>',
           '<text x="10" y="22" fill="#ddd" font-size="14">Right elbow, %g deg flexion, rotation %g: slices '
           'perpendicular to the humeral shaft, seen from distal. A = anterior (up), L = lateral (left). '
           'Bone ivory, muscle red, nerve yellow, artery red, vein blue, ligament grey.</text>' % (fl, ro)]
    txt = ['Shortest distance (mm) from nerve outline to bone outline in each slice, %g deg flexion, rotation %g'
           % (fl, ro), 'level = mm along the humeral shaft from the flexion-axis centre (+ = proximal)']
    for k, lv in enumerate(LEVELS):
        o = M.J + up * lv * MM
        x0, y0 = 10 + (k % cols) * (pw + 10), 40 + (k // cols) * (ph + 40)
        svg.append('<g transform="translate(%.0f,%.0f)"><rect width="%.0f" height="%.0f" fill="none" '
                   'stroke="#555"/>' % (x0, y0, pw, ph))
        svg.append('<text x="5" y="%.0f" fill="#ddd" font-size="12">%+d mm</text>' % (ph + 15, lv))
        svg.append('<text x="%.0f" y="14" fill="#888" font-size="11">A</text><text x="4" y="%.0f" fill="#888" '
                   'font-size="11">L</text>' % (pw / 2, ph / 2))
        to2 = lambda P: np.stack([(-(P - M.J) @ lat / MM - WIN[0]) * PX, (WIN[3] - (P - M.J) @ ant / MM) * PX], -1)
        bone_pts, nerve_pts = [], {}
        for g, n, V, F in objs:
            S = slice_mesh(V, F, o, up)
            if not len(S):
                continue
            Q = to2(S.reshape(-1, 3)).reshape(-1, 2, 2)
            d = ''.join('M%.1f %.1fL%.1f %.1f' % (a[0], a[1], b[0], b[1]) for a, b in Q)
            svg.append('<path d="%s" stroke="%s" stroke-width="%.1f" fill="none"/>' % (d, COL[g], WIDTH[g]))
            if g == 'bones':
                bone_pts.append(S.reshape(-1, 3))
            if g == 'nerves' and n in MAIN:
                nerve_pts[n] = S.reshape(-1, 3)
                c = Q.reshape(-1, 2).mean(0)
                svg.append('<text x="%.0f" y="%.0f" fill="#f0cf2e" font-size="9">%s</text>' % (c[0] + 5, c[1] - 4, MAIN[n]))
        row = ['%+3d mm:' % lv]
        if bone_pts:
            from scipy.spatial import cKDTree
            tree = cKDTree(np.vstack(bone_pts))
            for n, P in nerve_pts.items():
                row.append('%s %.1f' % (MAIN[n], tree.query(P)[0].min() / MM))
        txt.append('  '.join(row))
        svg.append('</g>')
    svg.append('</svg>')
    tag = '' if (fl, ro) == (90.0, 0.0) else '_%g_%g' % (fl, ro)
    open(os.path.join(ROOT, 'data/raw/sections_90%s.svg' % tag), 'w').write('\n'.join(svg))
    open(os.path.join(ROOT, 'data/raw/sections_90%s.txt' % tag), 'w').write('\n'.join(txt) + '\n')
    print('\n'.join(txt))


if __name__ == '__main__':
    main()
