"""Session 4: posterior interosseous nerve (PIN) measures for tools/check.py — Kamineni 2017 (epicondyle-styloid
line), Arrigoni 2019 (radial head midline), Calfee 2011 (fixed lateral view at 90 deg, supinator course).
Each measure(M, Ms, c) -> (value or None, note); M = check_geom.Model, Ms = posed joint matrices, c = checks.json row."""
import numpy as np
from check_geom import Cyl, NERVES, ROT, perp, wrap
from rgeom import unit, MM, SDF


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

def _top(M):
    """Height of the radiocapitellar joint (top of the radial head) on the forearm axis (m, distal +)."""
    return -M.info['radial_head_level_below_top_mm'] * MM


def radius_lateral(M, Ms, c):
    """Calfee 2011 (elbow at 90 deg, surgeon's fixed lateral view, Thompson approach): long axis of the radius
    drawn from the capitellum to the radial styloid (supination), Lister's tubercle (neutral) or ulnar head
    (pronation) = here the forearm rotation axis seen from lateral (fixed to the ulna). The PIN crosses it where
    its anterior offset in the view changes sign on the lateral (visible) side. -> distance along the axis from
    the radiocapitellar joint to the proximal margin of the nerve (centre - radius / sin(crossing angle)).
    c['view'] = 'coronal': seen from the front (Hackl 2015 Injury B2); c['margin'] = False: to the nerve centre."""
    cy = Cyl(M, Ms); top = _top(M)
    C, rad = M.chain(NERVES[c['nerve']], Ms)
    Q = C - cy.o; a, l, h = Q @ cy.e1, Q @ cy.e2, Q @ cy.r
    if c.get('view') == 'coronal':                   # Hackl 2015 Injury B2: seen from the front, front side visible
        a, l = l, a
    rs = M.point('radial_styloid', Ms) - cy.o
    sty = 'radial styloid %.1f mm %s of the axis in this view' % (abs(rs @ cy.e1) / MM,
                                                                     'anterior' if rs @ cy.e1 > 0 else 'posterior')
    for i in range(len(C) - 1):
        if a[i] * a[i + 1] <= 0 and a[i] != a[i + 1]:
            f = a[i] / (a[i] - a[i + 1])
            hc, lc = h[i] + f * (h[i + 1] - h[i]), l[i] + f * (l[i + 1] - l[i])
            if lc > 0 and hc > top:
                d = np.array([h[i + 1] - h[i], a[i + 1] - a[i]]); sn = abs(d[1]) / np.linalg.norm(d)
                m = min(rad / max(sn, 1e-3), 5 * MM) if c.get('margin', True) else 0.0   # Hackl: thread = centre
                return float((hc - m - top) / MM), 'centre crosses at %.1f mm, %.0f deg to the axis; %s' % (
                    (hc - top) / MM, np.degrees(np.arcsin(sn)), sty)
    return None, 'no crossing on the lateral side (anterior offset %.1f..%.1f mm); %s' % (a.min() / MM, a.max() / MM, sty)


def _in_supinator(M, Ms, nerve):
    S = SDF(M.verts('Supinator', Ms), M.tis['Supinator']['F'])
    C, _ = M.chain(NERVES[nerve], Ms)
    return C, S(C) < 0


def supinator_course(M, Ms, c):
    """Calfee 2011: PIN inside the supinator (signed distance to the posed supinator mesh < 0). 'exit' = distance
    along the forearm axis from the radiocapitellar joint to the last inside point; 'length' = straight distance
    from entry to exit (paper: sliding caliper) (mm)."""
    C, ins = _in_supinator(M, Ms, c['nerve'])
    if not ins.any():
        return None, 'nerve never inside the supinator'
    o, r = M.rot_axis(Ms); idx = np.where(ins)[0]
    h = ((C - o) @ r - _top(M)) / MM
    seg = np.linalg.norm(np.diff(C, axis=0), axis=1)
    path = float(seg[ins[:-1] & ins[1:]].sum() / MM)
    length = float(np.linalg.norm(C[idx[-1]] - C[idx[0]]) / MM)
    note = 'enters %.1f mm, leaves %.1f mm below the joint; %.1f mm straight, %.1f mm along the nerve%s%s' % (
        h[idx[0]], h[idx[-1]], length, path, '; %d separate runs' % (np.sum(np.diff(ins.astype(int)) == 1) + ins[0])
        if np.sum(np.diff(ins.astype(int)) == 1) + ins[0] > 1 else '', '; nerve object ENDS inside' if ins[-1] else '')
    return (float(h[idx[-1]]) if c['what'] == 'exit' else length), note


def supinator_keep(M, Ms, c):
    """Calfee 2011 ('the position of the PIN within the supinator remained constant'): share of the centre-line
    points that are inside the supinator at the check's flexion in neutral that are still inside in this pose."""
    _, ref = _in_supinator(M, M.pose(c['pose'][0], ROT['neutral']), c['nerve'])
    _, ins = _in_supinator(M, Ms, c['nerve'])
    return float((ins & ref).sum() / max(ref.sum(), 1)), '%d of %d points still inside, %d newly inside' % (
        (ins & ref).sum(), ref.sum(), (ins & ~ref).sum())


PIN_MEASURES = dict(epistyloid=epistyloid, rh_midline=rh_midline, radius_lateral=radius_lateral,
                    supinator_course=supinator_course, supinator_keep=supinator_keep)
