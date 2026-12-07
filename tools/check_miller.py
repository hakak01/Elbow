"""Miller, Jobe & Wright 1995 measures (tools/check.py; rows in data/checks.json, source miller1995).
Paper method: elbows frozen at 90 deg (one pair in extension), planed at 5 mm intervals PERPENDICULAR TO THE
HUMERAL SHAFT; in each section the distance from the median, radial and ulnar nerves to the closest point of
bone and of capsule was measured in the section plane (paper Fig. 4: never smaller than the 3-D distance).
Model: same in-plane distances, nerve outline to bone / capsule outline, on slices 1 mm apart. The paper's 5 mm
grid could start anywhere, so a 5 mm result is taken for each of the 5 possible starts and the MEDIAN is used.
'radial' = Z-Anatomy 'Radial nerve' + 'Deep branch of radial nerve' (superficial branch left out)."""
import numpy as np
from scipy.spatial import cKDTree
from check_geom import BONES, slice_mesh
from rgeom import MM, xf

CAPSULE = 'Articular capsule of elbow joint'
MIL_NERVES = {'radial': ['Radial nerve', 'Deep branch of radial nerve'], 'ulnar': ['Ulnar nerve'],
              'median': ['Median nerve']}
LEVELS = np.arange(80, -45, -1)                    # mm along the humeral shaft from the flexion-axis centre
_cache = {}


def _outline(V, F, o, n):
    S = slice_mesh(V, F, o, n)
    return S.reshape(-1, 3) if len(S) else None


def slice_dists(M, Ms, c):
    """In-plane distance (mm) from the nerve outline to the bone and capsule outlines at each level.
    -> list of (level mm, to bone or None, to capsule or None); only levels where the nerve is cut."""
    key = (c['pose'][0], c['pose'][1], c['nerve'])
    if key in _cache:
        return _cache[key]
    bones = [(xf(Ms[b], M.bones[b][0]), M.bones[b][1]) for b in BONES]
    cap = (M.verts(CAPSULE, Ms), M.tis[CAPSULE]['F'])
    nerves = [(M.verts(n, Ms), M.tis[n]['F']) for n in MIL_NERVES[c['nerve']]]
    out = []
    for lv in LEVELS:
        o = M.J + M.hum_up * lv * MM
        N = [p for p in (_outline(V, F, o, M.hum_up) for V, F in nerves) if p is not None]
        if not N:
            continue
        N = np.vstack(N)
        B = [p for p in (_outline(V, F, o, M.hum_up) for V, F in bones) if p is not None]
        C = _outline(*cap, o, M.hum_up)
        db = cKDTree(np.vstack(B)).query(N)[0].min() / MM if B else None
        dc = cKDTree(C).query(N)[0].min() / MM if C is not None else None
        out.append((int(lv), db, dc))
    _cache[key] = out
    return out


def _fmt(rows, k):
    return ' '.join('%+d:%.1f' % (r[0], r[k]) for r in rows if r[k] is not None and r[0] % 5 == 0)


def miller_capsule(M, Ms, c):
    """Narrowest in-plane nerve-to-capsule distance on any 5 mm slice (paper Table II): median over the 5
    possible grid starts (the note gives each start and the narrowest on 1 mm slices)."""
    rows = [r for r in slice_dists(M, Ms, c) if r[2] is not None]
    if not rows:
        return None, 'nerve and capsule never in the same slice'
    per = [min((r for r in rows if r[0] % 5 == p), key=lambda r: r[2], default=None) for p in range(5)]
    per = [r for r in per if r is not None]
    f = min(rows, key=lambda r: r[2])
    return float(np.median([r[2] for r in per])), '5 mm grid starts: %s; 1 mm slices: %.1f at %+d; ' \
        'level:mm %s' % (' '.join('%.1f@%+d' % (r[2], r[0]) for r in per), f[2], f[0], _fmt(rows, 2))


def miller_bone(M, Ms, c):
    """In-plane nerve-to-bone distance at the paper's level (paper Table I: the level where saline moved the
    nerve most, matched by bone landmarks; not given in mm). Model: of the slices that cut the capsule, the
    value closest to the pass range is reported (PASS if some capsule-level 1 mm slice lies in the range)."""
    rows = [r for r in slice_dists(M, Ms, c) if r[1] is not None and r[2] is not None]
    if not rows:
        return None, 'nerve, bone and capsule never in the same slice'
    lo, hi = c['range']
    gap = lambda v: max(lo - v, 0, v - hi)
    k = min(range(len(rows)), key=lambda i: gap(rows[i][1]))
    return float(rows[k][1]), 'at %+d mm; capsule-level slices every 5 mm, level:mm %s' % (rows[k][0], _fmt(rows, 1))


MILLER_MEASURES = dict(miller_capsule=miller_capsule, miller_bone=miller_bone)
