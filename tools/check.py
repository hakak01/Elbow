"""Session 4 accuracy checks: measure the posed model against published values (data/checks.json) and print
one table (check, pose, model, expected, PASS/FAIL). Run after build_rig.py:  python3 -I tools/check.py
Writes data/check_results.json and data/raw/check_report.txt. Measures are defined in data/checks.json
('measure' + 'how'); the geometry is in tools/check_geom.py. Distances in mm, model frame (see rgeom.py)."""
import os, sys, json
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from check_geom import Model, ROOT, Cyl, crossings, seg_dist, slice_mesh, ROT, NERVES, perp
from check_pin import PIN_MEASURES
from check_miller import MILLER_MEASURES
from check_lig import LIG_MEASURES
from check_flex import FLEX_MEASURES
from rgeom import MM, xf

def radial_head_anterior(M, Ms):
    """Most anterior point of the radial head (top 10 mm of the radius), anterior = the forearm's front (flexor)
    side, fixed to the ulna, in the current pose. In neutral rotation this is the anterior edge of the head."""
    cy = Cyl(M, Ms); V = M.bone('radius', Ms)
    h = cy(V)[0]; top = -M.info['radial_head_level_below_top_mm'] * MM
    H = V[h < top + 10 * MM]
    return H[np.argmax(H @ cy.e1)]


def nerve_point(M, Ms, c):
    """Shortest (3-D) distance from the nerve centre line to a bony point (mm). The note adds the distance in a
    sagittal view (plane perpendicular to the flexion axis; mediolateral offset ignored, nerve points within
    20 mm to the side), as Hackl 2015 measured on sagittal images (open question for the owner)."""
    C, rad = M.chain(NERVES[c['nerve']], Ms)
    p = radial_head_anterior(M, Ms) if c['target'] == 'radial_head_anterior' else M.point(c['target'], Ms)
    d3 = seg_dist(C, p) / MM
    note = 'to nerve surface %.1f mm (tube radius %.1f mm)' % (d3 - rad / MM, rad / MM)
    ml = (C - p) @ M.flex_axis; m = np.abs(ml) < 20 * MM
    if m.sum() > 1:
        Q = np.linalg.norm(perp(C - p, M.flex_axis), axis=1) + np.where(m, 0, 1)
        k = np.argmin(Q)
        note += '; sagittal view %.1f mm (nerve %.1f mm %s there)' % (Q[k] / MM, abs(ml[k]) / MM,
                                                                       'lateral' if ml[k] > 0 else 'medial')
    return d3, note


def axial_cross(M, Ms, nerve):
    """Hackl 2015: where the nerve crosses the axial plane through the flexion axis (perpendicular to the
    humeral shaft), in front of the joint (0-35 mm anterior, within 20 mm of the articular edges).
    -> (point or None, note)."""
    C, _ = M.chain(NERVES[nerve], Ms)
    E = M.articular_edges()
    for p in crossings(C, (C - M.J) @ M.hum_up):
        q = p - M.J; s = q @ M.flex_axis
        if 0 < q @ M.ant < 35 * MM and E['medial_edge'] - 20 * MM < s < E['lateral_edge'] + 20 * MM:
            return p, 'crosses the slice %.1f mm in front of the flexion axis' % (q @ M.ant / MM)
    Q = C - M.J; k = np.argmin(np.linalg.norm(perp(Q, M.flex_axis), axis=1))
    return None, 'does not cross the slice in front of the joint: closest to the flexion axis %.1f mm above the ' \
        'slice (%.1f mm in front)' % (Q[k] @ M.hum_up / MM, Q[k] @ M.ant / MM)


def ml_percent(M, Ms, c):
    """Hackl 2015: nerve position in the axial view through the flexion axis as % of the capitellar width from
    its lateral edge ('capitellum') or of the trochlear width from its medial edge ('trochlea')."""
    p, note = axial_cross(M, Ms, c['nerve'])
    if p is None:
        return None, note
    E = M.articular_edges(); s = (p - M.J) @ M.flex_axis
    v = {'capitellum': (E['lateral_edge'] - s) / E['capitellar_width'],
         'trochlea': (s - E['medial_edge']) / E['trochlear_width']}[c['ref']] * 100
    return float(v), note


def axial_ant(M, Ms, c):
    """Hackl 2015 M2 / R2: distance from the nerve to the humeral outline (anterior trochlea / capitulum) in
    the axial view through the flexion axis (mm)."""
    p, note = axial_cross(M, Ms, c['nerve'])
    if p is None:
        return None, note
    V, F = M.bones['humerus']
    S = slice_mesh(xf(Ms['humerus'], V), F, M.J, M.hum_up).reshape(-1, 3)
    return float(np.linalg.norm(S - p, axis=1).min() / MM), note


def articular_width(M, Ms, c):
    """Capitellar or trochlear width in the axial view (anterior articular surface along the flexion axis, mm)."""
    E = M.articular_edges()
    return float(E[c['ref'] + '_width'] / MM), 'lateral edge %.1f, groove %.1f, medial edge %.1f mm from the axis ' \
        'centre' % (E['lateral_edge'] / MM, E['groove'] / MM, E['medial_edge'] / MM)


def rotation_shift(M, Ms, c):
    """Largest movement of nerve centre-line points within 15 mm of the joint level (along the humeral shaft)
    between full pronation and full supination at the check's flexion (mm)."""
    fl = c['pose'][0]
    A, _ = M.chain(NERVES[c['nerve']], M.pose(fl, ROT['pronation']))
    B, _ = M.chain(NERVES[c['nerve']], M.pose(fl, ROT['supination']))
    h = np.abs((A - M.J) @ M.hum_up)
    m = h < 15 * MM
    if not m.any():                                  # flexion shapes moved the nerve end away from the joint level
        m = h <= np.sort(h)[9]
    return float(np.linalg.norm(A[m] - B[m], axis=1).max() / MM), '%d points%s' % (
        m.sum(), '' if (h < 15 * MM).any() else ' (none within 15 mm of the joint level: the 10 nearest)')


MEASURES = dict(nerve_point=nerve_point, ml_percent=ml_percent, axial_ant=axial_ant, articular_width=articular_width,
                rotation_shift=rotation_shift, **PIN_MEASURES, **MILLER_MEASURES, **LIG_MEASURES,
                **FLEX_MEASURES)


def main():
    spec = json.load(open(os.path.join(ROOT, 'data/checks.json')))
    M = Model(groups=('nerves', 'muscles', 'ligaments'))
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
