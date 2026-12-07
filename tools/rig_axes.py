"""Session 3 joint rig: axes, zero pose and pose matrices (model frame, metres; see rgeom.py).
- Flexion axis: through the capitellum sphere centre and the trochlear groove circle centre (landmarks.json),
  pointing lateral, so a positive turn = flexion. Ulna and radius turn about it; humerus fixed.
- Rotation axis: radial head centre -> ulnar head centre, pointing distal, so a positive turn = supination
  (right arm). The radius turns about it relative to the ulna.
- Flexion angle = angle between the humeral and ulnar shaft axes (middle 50 % of each bone, PCA) seen along
  the flexion axis; 0 = straight.
- Rotation angle = position of the radial styloid around the rotation axis; 0 (neutral, 'thumb up') = styloid
  points to where the humeral shaft points (proximal) when the elbow is at 90 deg; + = supination.
The rest pose (the geometry as stored) is measured with these definitions; sliders give absolute angles.
Twist joints (standard 'twist bone' method): flex1..5 (children of the humerus) turn by k/6 of the flexion
change about the flexion axis; rot1..5 (children of the ulna) turn by k/6 of the rotation change about the
rotation axis. Tissue blended between two bones is weighted to these, so it turns part of the way around the
axis instead of being pulled straight across it (plain blending collapses tissue towards the axis)."""
import numpy as np
from rgeom import unit, rot, about, signed_angle, shaft_axis, D2R

UP = np.array([0, 1., 0])
FLEX_RANGE = [0, 140]                       # SPEC
NTW = 6                                      # twist steps (5 extra joints per axis)
ROT_RANGE = [-90, 90]                        # provisional = Holzbaur 2005 model pro_sup range; owner to confirm


def build(bones, P):
    """bones: {'humerus'|'ulna'|'radius': (V, F)} rest pose; P: landmark points. -> rig dict"""
    P = {k: np.asarray(v, float) for k, v in P.items()}
    cap, tro = P['capitellum_centre'], P['trochlea_centre']
    f = unit(cap - tro)
    if f[0] > 0:
        f = -f                                                     # lateral (right arm) = -x
    J = (cap + tro) / 2
    rhc, uhc = P['radial_head_centre'], P['ulnar_head_centre']
    r = unit(uhc - rhc)
    _, hu = shaft_axis(bones['humerus'][0], UP)                     # proximal direction
    _, uu = shaft_axis(bones['ulna'][0], UP)
    flex0 = signed_angle(-hu, -uu, f)
    ref = rot(f, -(90 - flex0) * D2R) @ hu                          # humerus direction in the ulna at 90 deg
    rot0 = signed_angle(ref, P['radial_styloid'] - rhc, r)
    n_c = unit(np.cross(f, hu))                                     # normal of the plane (flexion axis, shaft)
    carry = signed_angle(-hu, -uu, n_c)
    ang = lambda a, b: float(np.degrees(np.arccos(abs(np.clip(unit(a) @ unit(b), -1, 1)))))
    return dict(
        joints=dict(names=['humerus', 'ulna', 'radius'] + ['flex%d' % k for k in range(1, NTW)] +
                    ['rot%d' % k for k in range(1, NTW)],
                    parents=[-1, 0, 1] + [0] * (NTW - 1) + [1] * (NTW - 1),
                    heads=[J.tolist(), J.tolist(), rhc.tolist()] + [J.tolist()] * (NTW - 1) + [rhc.tolist()] * (NTW - 1),
                    twist_fraction=[0, 1, 1] + [k / NTW for k in range(1, NTW)] * 2),
        flexion=dict(point=J.tolist(), axis=f.tolist(), rest_deg=round(float(flex0), 2), range_deg=FLEX_RANGE),
        rotation=dict(point=rhc.tolist(), axis=r.tolist(), rest_deg=round(float(rot0), 2), range_deg=ROT_RANGE),
        shafts=dict(humerus_up=hu.tolist(), ulna_up=uu.tolist()),
        measures=dict(rest_flexion_deg=round(float(flex0), 2), rest_rotation_deg=round(float(rot0), 2),
                      carrying_angle_rest_deg=round(float(carry), 2),
                      flexion_axis_vs_humeral_shaft_deg=round(ang(f, hu), 2),
                      flexion_axis_vs_transepicondylar_deg=round(ang(f, P['lateral_epicondyle'] - P['medial_epicondyle']), 2),
                      rotation_axis_vs_ulnar_shaft_deg=round(ang(r, uu), 2),
                      rotation_axis_vs_flexion_axis_deg=round(ang(r, f), 2)))


def pose(rig, flex, rotation):
    """Absolute angles (deg) -> {joint: 4x4} from the rest pose (all joints of rig['joints'])."""
    fl, ro = rig['flexion'], rig['rotation']
    fa, fp, ra, rp = (np.array(x) for x in (fl['axis'], fl['point'], ro['axis'], ro['point']))
    df, dr = (flex - fl['rest_deg']) * D2R, (rotation - ro['rest_deg']) * D2R
    Mu = about(fa, fp, df)
    out = {'humerus': np.eye(4), 'ulna': Mu, 'radius': Mu @ about(ra, rp, dr)}
    for k in range(1, NTW):
        out['flex%d' % k] = about(fa, fp, df * k / NTW)
        out['rot%d' % k] = Mu @ about(ra, rp, dr * k / NTW)
    return out


def twist_weights(W):
    """(n, 3) weights humerus/ulna/radius -> (n, 3 + 2(NTW-1)) using the twist joints:
    humerus/ulna share -> spread over humerus, flex1..5, ulna; ulna/radius share (no humerus) -> ulna, rot1..5,
    radius. A vertex with humerus AND radius weight keeps its radius weight as it is."""
    n = len(W); out = np.zeros((n, 3 + 2 * (NTW - 1)))
    lev_f = [0] + list(range(3, 3 + NTW - 1)) + [1]                   # humerus, flex1..5, ulna
    lev_r = [1] + list(range(3 + NTW - 1, 3 + 2 * (NTW - 1))) + [2]   # ulna, rot1..5, radius
    def spread(mass, frac, lev):
        x = np.clip(frac, 0, 1) * NTW; i = np.minimum(np.floor(x).astype(int), NTW - 1); t = x - i
        for k in range(NTW):
            m = i == k
            out[m, lev[k]] += mass[m] * (1 - t[m]); out[m, lev[k + 1]] += mass[m] * t[m]
    wh, wu, wr = W[:, 0], W[:, 1], W[:, 2]
    a = wh > 1e-6
    hu = wh + wu
    spread(np.where(a, hu, 0), np.where(a, wu / np.maximum(hu, 1e-12), 0), lev_f)
    out[a, 2] += wr[a]
    ur = wu + wr
    spread(np.where(~a, ur, 0), np.where(~a, wr / np.maximum(ur, 1e-12), 0), lev_r)
    return out


def skin(Ms, W, P, names=None):
    """Linear blend skinning of points P with weights W (n x joints, order = names or the 3 bones)."""
    out = np.zeros_like(P)
    for k, b in enumerate(names or ('humerus', 'ulna', 'radius')):
        m = W[:, k] > 0
        if m.any():
            out[m] += W[m, k:k + 1] * (P[m] @ Ms[b][:3, :3].T + Ms[b][:3, 3])
    return out
