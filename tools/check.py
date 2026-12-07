"""Session 4 accuracy checks: measure the posed model against published values (data/checks.json) and print
one table (check, pose, model, expected, PASS/FAIL). Run after build_rig.py:  python3 -I tools/check.py
Writes data/check_results.json and data/raw/check_report.txt. Measures are defined in data/checks.json
('measure' + 'how'); the geometry is in tools/check_geom.py. Distances in mm, model frame (see rgeom.py)."""
import os, sys, json
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import rig_axes
from check_geom import Model, ROOT, Cyl, crossings, seg_dist, wrap
from rgeom import unit, MM

ROT = {'pronation': rig_axes.ROT_RANGE[0], 'neutral': 0, 'supination': rig_axes.ROT_RANGE[1]}
# 'PIN' = Z-Anatomy 'Deep branch of radial nerve' (the trunk that passes through the supinator). Z-Anatomy's
# 'Posterior interosseous nerve' object starts 27 mm below the radial head centre and runs deeper, beside it:
# it is measured too ('PIN_deep', shown in the notes) but not used for PASS/FAIL.
NERVES = {'PIN': ['Deep branch of radial nerve'], 'PIN_deep': ['Posterior interosseous nerve of forearm'],
          'radial': ['Radial nerve', 'Deep branch of radial nerve'], 'median': ['Median nerve'],
          'radial_trunk': ['Radial nerve']}


def perp(v, a):
    return v - np.outer(v @ a, a) if v.ndim > 1 else v - (v @ a) * a


def taut(S, inner):
    """Length of a taut string from S[0] to S[-1] lying over the surface points S (upper convex hull in the plane
    of the chord and the outward direction, away from the point 'inner' on the axis)."""
    u = unit(S[-1] - S[0]); w = unit(perp(S[len(S) // 2] - inner, u))
    x, y = (S - S[0]) @ u, np.maximum((S - S[0]) @ w, 0)
    hull = []
    for p in sorted(zip(x, y)):
        while len(hull) >= 2 and ((hull[-1][0] - hull[-2][0]) * (p[1] - hull[-2][1]) -
                                  (hull[-1][1] - hull[-2][1]) * (p[0] - hull[-2][0])) >= 0:
            hull.pop()
        hull.append(p)
    return float(np.linalg.norm(np.diff(np.array(hull), axis=0), axis=1).sum())


def epistyloid(M, Ms, c, nerve=None):
    """PIN crossing of a string from the lateral epicondyle to the radial styloid that lies on the muscle surface
    (paper: string over the forearm contour, skin removed). The string winds evenly around the forearm rotation
    axis (angle linear in height) over the radial side (the arc that does not pass over the ulna); its radius =
    outer surface of the muscles. The PIN crosses where its angle around the axis equals the string's.
    -> length of string from the epicondyle / TED."""
    cy = Cyl(M, Ms)
    (hL,), (tL,), _ = cy(M.point('lateral_epicondyle', Ms)); (hR,), (tR,), _ = cy(M.point('radial_styloid', Ms))
    hu, tu, _ = cy(M.bone('ulna', Ms)); k = (hu > 40 * MM) & (hu < 120 * MM)
    tu = np.degrees(np.arctan2(np.sin(np.radians(tu[k])).mean(), np.cos(np.radians(tu[k])).mean()))
    D = float(wrap(tR - tL)); x = float(wrap(tu - tL))
    if x * D > 0 and abs(x) < abs(D):
        D -= 360 * np.sign(D)                                     # go round the other way, not over the ulna
    line = lambda h: tL + D * (h - hL) / (hR - hL)
    C, _ = M.chain(NERVES[nerve or c['nerve']], Ms)
    hn, tn, rn = cy(C); s = wrap(tn - line(hn))
    X = [i for i in range(len(C) - 1) if s[i] * s[i + 1] <= 0 and abs(s[i] - s[i + 1]) < 90]
    if not X:
        return None, 'no crossing'
    i = X[0]; f = s[i] / (s[i] - s[i + 1]) if s[i] != s[i + 1] else 0
    hc = hn[i] + f * (hn[i + 1] - hn[i])
    hm, tm, rm = cy(M.tissue('muscles', Ms))
    hs = np.arange(hL, hc, MM)
    R = []
    for h in hs:
        m = (np.abs(hm - h) < 3 * MM) & (np.abs(wrap(tm - line(h))) < 10)
        R.append(rm[m].max() if m.any() else np.nan)
    R = np.array(R); R[np.isnan(R)] = np.interp(hs[np.isnan(R)], hs[~np.isnan(R)], R[~np.isnan(R)])
    S = np.vstack([M.point('lateral_epicondyle', Ms), cy.point(hs, line(hs), R)])
    L = taut(S, cy.point(np.array([hs.mean()]), line(np.array([hs.mean()])), np.zeros(1))[0])
    note = '%.1f mm along the string (%.1f mm straight), PIN %.1f mm under it, %d crossing(s), string arc %.0f deg' % (
        L / MM, np.linalg.norm(S[-1] - S[0]) / MM, (R[-1] - (rn[i] + f * (rn[i + 1] - rn[i]))) / MM, len(X), D)
    if nerve is None and c['nerve'] == 'PIN':
        alt = epistyloid(M, Ms, c, 'PIN_deep')[0]
        note += '; Z-Anatomy PIN object: %s' % ('none' if alt is None else '%.2f TED' % alt)
    return L / M.ted, note


def rh_midline(M, Ms, c):
    """Mean mediolateral offset (along the flexion axis, + = lateral) of the nerve from the radial head
    midline (rotation axis), for nerve points level with the radial head (8 mm below to 5 mm above its centre)."""
    o, r = M.rot_axis(Ms)
    C, _ = M.chain(NERVES[c['nerve']], Ms)
    h = (C - o) @ -r; rad = np.linalg.norm(perp(C - o, r), axis=1)
    m = (h > -8 * MM) & (h < 5 * MM) & (rad < 25 * MM)
    if not m.any():
        return None, 'no nerve points level with the radial head'
    return float(((C[m] - o) @ M.flex_axis).mean() / MM), '%d centre-line points' % m.sum()


def radial_head_anterior(M, Ms):
    """Most anterior point of the radial head (top 10 mm of the radius), anterior = the forearm's front (flexor)
    side, fixed to the ulna, in the current pose. In neutral rotation this is the anterior edge of the head."""
    cy = Cyl(M, Ms); V = M.bone('radius', Ms)
    h = cy(V)[0]; top = -M.info['radial_head_level_below_top_mm'] * MM
    H = V[h < top + 10 * MM]
    return H[np.argmax(H @ cy.e1)]


def nerve_point(M, Ms, c):
    """Shortest distance from the nerve centre line to a bony point (mm)."""
    C, rad = M.chain(NERVES[c['nerve']], Ms)
    p = radial_head_anterior(M, Ms) if c['target'] == 'radial_head_anterior' else M.point(c['target'], Ms)
    dd = seg_dist(C, p) / MM
    return dd, 'to nerve surface %.1f mm (tube radius %.1f mm)' % (dd - rad / MM, rad / MM)


def ml_percent(M, Ms, c):
    """Nerve mediolateral position where it crosses the humeral transverse plane through the flexion-axis
    centre, as % of the capitellar width from its lateral edge ('capitellum'), of the trochlear width from its
    medial edge ('trochlea'), or of the whole anterior articular width from the medial edge ('joint').
    Nerve point = its closest point to the flexion axis (where it passes in front of the joint)."""
    C, _ = M.chain(NERVES[c['nerve']], Ms)
    Q = C - M.J; dist = np.linalg.norm(perp(Q, M.flex_axis), axis=1)
    p = C[np.argmin(dist)]
    E = M.articular_edges(); s = (p - M.J) @ M.flex_axis
    v = {'capitellum': (E['lateral_edge'] - s) / E['capitellar_width'],
         'trochlea': (s - E['medial_edge']) / E['trochlear_width'],
         'joint': (s - E['medial_edge']) / (E['lateral_edge'] - E['medial_edge'])}[c['ref']] * 100
    return float(v), 'nerve %.1f mm in front of the flexion axis; capitellar width %.1f, trochlear width %.1f mm' % (
        dist.min() / MM, E['capitellar_width'] / MM, E['trochlear_width'] / MM)


def rotation_shift(M, Ms, c):
    """Largest movement of nerve centre-line points within 15 mm of the joint level (along the humeral shaft)
    between full pronation and full supination at the check's flexion (mm)."""
    fl = c['pose'][0]
    A, _ = M.chain(NERVES[c['nerve']], M.pose(fl, ROT['pronation']))
    B, _ = M.chain(NERVES[c['nerve']], M.pose(fl, ROT['supination']))
    m = np.abs((A - M.J) @ M.hum_up) < 15 * MM
    return float(np.linalg.norm(A[m] - B[m], axis=1).max() / MM), '%d points' % m.sum()


def radius_midaxis(M, Ms, c):
    """Distance (along the rotation axis) from the radiocapitellar joint (top of the radial head) to where the
    PIN centre line crosses the dorsal mid-axis of the radius (Thompson approach). Mid-axis = long axis of the
    radius 15-80 mm below its top. Dorsal = posterior in the atlas pose (anatomical position), carried with the
    radius (PASS/FAIL). Note: the same with the view fixed to the ulna (the bone turns under the view)."""
    o, r = M.rot_axis(Ms); V = M.bone('radius', Ms)
    top = o - r * M.info['radial_head_level_below_top_mm'] * MM
    h = (V - top) @ r; S = V[(h > 15 * MM) & (h < 80 * MM)]
    cpt = S.mean(0); u = np.linalg.eigh(np.cov((S - cpt).T))[1][:, -1]; u = u if u @ r > 0 else -u
    C, _ = M.chain(NERVES[c['nerve']], Ms)
    R0 = M.rig['rotation']; Rr = Ms['radius'][:3, :3]
    out = []
    for vd in (Rr @ perp(-M.ant, unit(np.array(R0['axis']))), np.cross(r, M.flex_axis)):
        vd = unit(perp(vd, u))
        X = crossings(C, (C - cpt) @ np.cross(u, vd), depth=lambda p: (p - cpt) @ vd)
        out.append([float((x - top) @ r / MM) for x in X])
    fmt = lambda X: ', '.join('%.1f' % x for x in X) or 'none'
    note = 'dorsal crossings (bone-fixed) %s; view fixed to ulna: %s' % (fmt(out[0]), fmt(out[1]))
    if c['nerve'] == 'PIN':
        note += '; Z-Anatomy PIN object: %s' % fmt([radius_midaxis(M, Ms, dict(c, nerve='PIN_deep'))[0] or 0])
    return (out[0][0] if out[0] else None), note


MEASURES = dict(epistyloid=epistyloid, rh_midline=rh_midline, nerve_point=nerve_point, ml_percent=ml_percent,
                rotation_shift=rotation_shift, radius_midaxis=radius_midaxis)


def main():
    spec = json.load(open(os.path.join(ROOT, 'data/checks.json')))
    M = Model(groups=('nerves', 'muscles'))
    sc = {k: (M.info['transepicondylar_mm'] / v['value'] if k == 'ted' else
              (M.info['radial_length_head_to_styloid_mm'] / v['value'] if v.get('value') else 1.0))
          for k, v in spec['scales'].items()}
    val, rows, res = {}, [], []
    for c in spec['checks']:
        note = ''
        if c['measure'] == 'diff':
            a, b = (val.get(k) for k in c['of'])
            v = None if a is None or b is None else a - b
        elif c['measure'] == 'qualitative':
            v, note = None, c['how']
        else:
            fl, ro = c['pose']
            v, note = MEASURES[c['measure']](M, M.pose(fl, ROT[ro]) if ro in ROT else None, c)
        if v is not None and c.get('scale'):
            note = ('model %.1f, x%.3f size; ' % (v, 1 / sc[c['scale']])) + note
            v = v / sc[c['scale']]
        val[c['id']] = v
        lo, hi = c['range'] or (None, None)
        ok = v is not None and (lo is None or v >= lo) and (hi is None or v <= hi)
        ok = 'OWNER' if c['measure'] == 'qualitative' else 'INFO' if c['range'] is None else 'PASS' if ok else 'FAIL'
        rng = 'info' if c['range'] is None else '%s..%s' % ('' if lo is None else '%g' % lo, '' if hi is None else '%g' % hi)
        pose = 'from above' if c['measure'] == 'diff' else '%d, %s' % (c['pose'][0], c['pose'][1][:3])
        rows.append((c['id'], c['label'], pose, '-' if v is None else '%.2f' % v,
                     '%s (%s)' % (c.get('expected', ''), rng), ok))
        res.append(dict(id=c['id'], model=None if v is None else round(v, 3), expected=c.get('expected'),
                        range=c['range'], unit=c['unit'], result=ok, note=note))
    w = [max(len(r[k]) for r in rows) for k in range(6)]
    lines = ['  '.join(r[k].ljust(w[k]) for k in range(6)) for r in
             [('id', 'check', 'pose', 'model', 'expected (pass range)', 'result')] + rows]
    lines.append(', '.join('%d %s' % (sum(r[5] == k for r in rows), k) for k in ('PASS', 'FAIL', 'INFO', 'OWNER')))
    lines += ['', 'notes:'] + ['%-22s %s' % (r['id'], r['note']) for r in res if r['note']]
    open(os.path.join(ROOT, 'data/raw/check_report.txt'), 'w').write('\n'.join(lines) + '\n')
    print('\n'.join(lines))
    json.dump(dict(_about='Output of tools/check.py (Session 4); definitions and sources in data/checks.json.',
                   size_factors={k: round(1 / v, 4) for k, v in sc.items()}, results=res),
              open(os.path.join(ROOT, 'data/check_results.json'), 'w'), indent=1)


if __name__ == '__main__':
    main()
