"""Session 3: cross-check the rig axes against the Holzbaur 2005 OpenSim upper-limb model (SPEC).
Holzbaur KR, Murray WM, Delp SL. Ann Biomed Eng 2005;33(6):829-840. simtk.org is blocked here, so the values
come from two public copies of the model (downloads in data/raw/opensim/, git-ignored):
- opensim-org/opensim-models Models/Arm26/arm26.osim (+ Geometry/arm_r_humerus.vtp, arm_r_ulna.vtp): elbow axis
- MyoHub/myo_sim myo_sim/models/arm/assets/myoarm_r_chain.xml (MyoArm, converted from MoBL-ARMS, which keeps
  Holzbaur's elbow and forearm joints): same elbow axis + the pro_sup axis and the radius origin in the ulna.
Method: scale + rigid ICP of the Holzbaur humerus / ulna mesh onto ours, then map the Holzbaur axes into our
frame and measure angles and distances. Also registration-free angles (axis vs own bone shaft).
Run after build_rig.py:  python3 -I tools/opensim_axes.py   (adds 'opensim_check' to data/rig.json)"""
import os, re, sys, json
import numpy as np
from scipy.spatial import cKDTree
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, 'tools'))
from rgeom import unit, sample_surface, shaft_axis, signed_angle, MM
from boneswap import umeyama

OS = os.path.join(ROOT, 'data/raw/opensim')
GEO = os.path.join(OS, 'om/Geometry')
M0 = np.array([[0, 0, -1.], [0, 1, 0], [1, 0, 0]])           # OpenSim (x ant, y up, z right) -> model frame
# Holzbaur joint data (checked equal in arm26.osim and myoarm_r_chain.xml, see read_axes())
ELBOW_AXIS = np.array([0.0494, 0.0366, 0.99810825])          # in the humerus frame
ELBOW_POS = np.array([0.0061, -0.2904, -0.0123])             # ulna origin in the humerus frame
PROSUP_AXIS = np.array([-0.017161, 0.992666, -0.119668])     # in the ulna frame
PROSUP_POS = np.array([0.0004, -0.0115, 0.02])                # radius origin (on the axis) in the ulna frame


def read_axes():
    """Check the constants above against the downloaded files."""
    a = open(os.path.join(OS, 'om/Models/Arm26/arm26.osim')).read()
    m = open(os.path.join(OS, 'myosim/myo_sim/models/arm/assets/myoarm_r_chain.xml')).read()
    ok = '0.049400010000000001 0.036600010000000002 0.99810825000000003' in a and \
        'axis="0.0494004 0.0366003 0.998108" name="elbow_flexion_r"' in m and \
        'axis="-0.017161 0.992666 -0.119668" name="pro_sup_r"' in m and 'pos="0.0004 -0.0115 0.02"' in m
    return ok


def read_vtp(path):
    s = open(path).read()
    arr = lambda blk, name=None: np.array(re.search(
        r'<%s>.*?<DataArray[^>]*%s[^>]*>(.*?)</DataArray>' % (blk, ('Name="%s"' % name) if name else ''), s, re.S)
        .group(1).split(), float)
    V = arr('Points').reshape(-1, 3)
    con, off = arr('Polys', 'connectivity').astype(int), arr('Polys', 'offsets').astype(int)
    F, st = [], 0
    for e in off:
        p = con[st:e]; F += [[p[0], p[k], p[k + 1]] for k in range(1, len(p) - 1)]; st = e
    return V, np.array(F)


def register(A, B, iters=80):
    """Similarity ICP of points A onto B (symmetric nearest neighbours) -> s, R, t, rms mm."""
    tb = cKDTree(B); s, R, t = 1.0, np.eye(3), B.mean(0) - A.mean(0)
    s = np.sqrt(((B - B.mean(0)) ** 2).sum(1).mean() / ((A - A.mean(0)) ** 2).sum(1).mean())
    t = B.mean(0) - s * A.mean(0)
    for _ in range(iters):
        X = s * A @ R.T + t; ta = cKDTree(X)
        i = tb.query(X)[1]; j = ta.query(B)[1]
        s, R, t = umeyama(np.vstack([A, A[j]]), np.vstack([B[i], B]))
    X = s * A @ R.T + t
    rms = np.sqrt(np.r_[tb.query(X)[0] ** 2, cKDTree(X).query(B)[0] ** 2].mean()) / MM
    return s, R, t, rms


def line_dist(p, q, d):
    v = p - q; return float(np.linalg.norm(v - (v @ d) * d) / MM)


def ang(a, b):
    return float(np.degrees(np.arccos(abs(np.clip(unit(a) @ unit(b), -1, 1)))))


def main():
    rig = json.load(open(os.path.join(ROOT, 'data/rig.json')))
    P = {k: np.array(v) for k, v in json.load(open(os.path.join(ROOT, 'data/landmarks.json')))['points'].items()}
    d = np.load(os.path.join(ROOT, 'data/raw/bones_rig.npz'))
    f, J = np.array(rig['flexion']['axis']), np.array(rig['flexion']['point'])
    r, rp = np.array(rig['rotation']['axis']), np.array(rig['rotation']['point'])
    out = dict(files_match=read_axes())
    hv, hf = read_vtp(os.path.join(GEO, 'arm_r_humerus.vtp')); uv, uf = read_vtp(os.path.join(GEO, 'arm_r_ulna.vtp'))
    reg = {}
    for b, (V, F) in (('humerus', (hv, hf)), ('ulna', (uv, uf))):
        A = sample_surface(V @ M0.T, F, 1.0 * MM)[0]
        B = sample_surface(d[b + '_v'], d[b + '_f'], 1.0 * MM)[0]
        reg[b] = register(A, B)
        out[b + '_fit'] = dict(scale=round(reg[b][0], 3), rms_mm=round(reg[b][3], 2))
    s, R, t, _ = reg['humerus']
    e = unit(R @ M0 @ ELBOW_AXIS); e = e if e @ f > 0 else -e
    ec = s * R @ M0 @ ELBOW_POS + t
    s2, R2, t2, _ = reg['ulna']
    a = unit(R2 @ M0 @ PROSUP_AXIS); a = a if a @ r > 0 else -a
    ac = s2 * R2 @ M0 @ PROSUP_POS + t2
    # registration-free: each axis against its own bone's shaft (same shaft method for both models)
    up = np.array([0, 1., 0])
    hu_h = shaft_axis(hv @ M0.T, up)[1]; uu_h = shaft_axis(uv @ M0.T, up)[1]
    hu, uu = np.array(rig['shafts']['humerus_up']), np.array(rig['shafts']['ulna_up'])
    eH, aH = M0 @ unit(ELBOW_AXIS), M0 @ unit(PROSUP_AXIS)
    eH = eH if eH[0] < 0 else -eH
    out.update(
        flexion_axis_angle_deg=round(ang(f, e), 2),
        flexion_axis_distance_at_elbow_centre_mm=round(line_dist(J, ec, e), 2),
        holzbaur_elbow_centre_to_our_axis_mm=round(line_dist(ec, J, f), 2),
        rotation_axis_angle_deg=round(ang(r, a), 2),
        rotation_axis_distance_at_radial_head_mm=round(line_dist(rp, ac, a), 2),
        rotation_axis_distance_at_ulnar_head_mm=round(line_dist(P['ulnar_head_centre'], ac, a), 2),
        flexion_axis_vs_humeral_shaft_deg=dict(ours=round(ang(f, hu), 2), holzbaur=round(ang(eH, hu_h), 2)),
        rotation_axis_vs_ulnar_shaft_deg=dict(ours=round(ang(r, uu), 2), holzbaur=round(ang(aH, uu_h), 2)),
        rotation_vs_flexion_axis_deg=dict(ours=round(ang(r, f), 2), holzbaur=round(ang(aH, eH), 2)),
        valgus_of_axis_vs_humeral_shaft_deg=dict(          # + = lateral end of the axis higher (trochlea lower)
            ours=round(90 - np.degrees(np.arccos(f @ hu)), 2), holzbaur=round(90 - np.degrees(np.arccos(eH @ hu_h)), 2)),
        carrying_angle_ulna_vs_humerus_shaft_deg=dict(     # at 0 flexion; + = valgus
            ours=round(signed_angle(-hu, -(rig_rot(rig, uu)), unit(np.cross(f, hu))), 2),
            holzbaur=round(signed_angle(-hu_h, -uu_h, unit(np.cross(eH, hu_h))), 2)),
        source='Holzbaur KR, Murray WM, Delp SL. Ann Biomed Eng 2005;33:829-840 (axes as in OpenSim arm26.osim '
               'and MyoArm/MoBL-ARMS). Shafts: PCA of the middle 50 % of each bone mesh.')
    rig['opensim_check'] = out
    json.dump(rig, open(os.path.join(ROOT, 'data/rig.json'), 'w'), indent=1)
    for k, v in out.items():
        print('%-45s %s' % (k, v))


def rig_rot(rig, uu):
    """Ulnar shaft direction at 0 flexion (rest pose is flexed)."""
    from rgeom import rot, D2R
    return rot(np.array(rig['flexion']['axis']), -rig['flexion']['rest_deg'] * D2R) @ uu


if __name__ == '__main__':
    main()
