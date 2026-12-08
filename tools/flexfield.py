"""Fix B geometry (used by tools/build_flex.py). All in the model frame, metres; the humerus does not move, so
the posed frame = the humeral frame. Cylindrical coordinates about the flexion axis (through rig flexion.point):
s along the axis (+ = lateral, mm), r distance from the axis (mm), phi angle about it (0 = anterior, +90 = up
the humeral shaft).
1. push(): in flexion the soft tissue in front of the joint is moved off the nearest bone surface (along
   its normal, smoothed over the mesh; medial side mixed with away-from-axis, DIR_MIX), most at the joint, none at the bone surface (so the gap between bone/capsule
   and the nerves opens, as measured by Hackl 2015, Miller 1995, Unlu 2006). First version pushed away from the
   flexion axis; in front of the forearm bones that is ALONG the forearm (the deep branch slid 8 mm distally along
   the radius), so the bone normal is used. Fades out along the arm and forearm, to the sides and behind the
   joint. Amplitude A_med on the medial side (median nerve), A_lat on the lateral side (radial n.).
2. collide(): soft tissue that skinning pushed into bone (and was not there at rest) is moved back out along
   the bone surface normal, the push spread smoothly over each mesh (muscle bulges against bone, capsule folds)."""
import numpy as np
from rgeom import MM, unit, smoothstep, SDF, xf

BONES = ('humerus', 'ulna', 'radius')
R_FULL, R_ZERO = 28, 55          # mm from the flexion axis: full push inside R_FULL, none beyond R_ZERO
S_FULL, S_ZERO = 45, 65          # mm to the side of the joint centre (along the axis)
PHI_FADE = 25                    # deg: fade-out of the push beyond the front wedge (arm shaft .. forearm shaft)
BONE_FADE = dict(nerves=1.5, vessels=1.5, muscles=4, ligaments=4)   # mm: push grows from 0 at the bone surface
                                 # to full at this distance (capsule / deep muscle stay on the bone; nerves move)
MED_LAT = (-10, 2)               # s (mm): medial amplitude below, lateral above, blended between
DIR_MIX = (0.5, 0.0)               # share of 'away from the flexion axis' in the push direction: medial side (median n.),
                                 # lateral side (radial n., PIN); rest = nearest-bone normal. FITTED: bone normal alone moves the
                                 # median nerve between Miller slices (Miller median 2 mm); the mix opens the gap (13 mm; paper 10)
CLEAR = 0.2                      # mm: clearance kept from bone by collide() (or the rest-pose depth if deeper)


class Bones:
    def __init__(self, M):
        self.M = M
        self.sdf = {b: SDF(*M.bones[b]) for b in BONES}

    def dist(self, X, Ms):
        """Signed distance to the nearest posed bone (m, < 0 inside) and the outward normal there."""
        best, nrm = np.full(len(X), np.inf), np.zeros_like(X)
        for b in BONES:
            Mi = np.linalg.inv(Ms[b]); Q = xf(Mi, X); s = self.sdf[b]
            d = s(Q); _, i = s.tree.query(Q)
            n = s.N[i] @ Ms[b][:3, :3].T
            m = d < best; best[m] = d[m]; nrm[m] = n[m]
        return best, nrm


def cyl(M, X):
    Q = X - M.J
    s, y, z = Q @ M.flex_axis, Q @ M.hum_up, Q @ M.ant
    r = np.hypot(y, z)
    ur = (y[:, None] * M.hum_up + z[:, None] * M.ant) / np.maximum(r, 1e-9)[:, None]
    return s / MM, r / MM, np.degrees(np.arctan2(y, z)), ur


def forearm_phi(M, Ms):
    """Angle (deg) of the posed distal ulnar shaft direction about the flexion axis (-76 at rest, 50 at 140 deg)."""
    d = Ms['ulna'][:3, :3] @ -unit(np.array(M.rig['shafts']['ulna_up']))
    return float(np.degrees(np.arctan2(d @ M.hum_up, d @ M.ant)))


def anchor_fade(U, Uref, d0=0.0, d1=40.0):
    """1 at the anchor object (Uref), falling to 0 at d1 mm from it (smoothstep): for a branch that must keep
    its own course (the deep branch of the radial nerve, Hackl 2015 Injury: no change with flexion)."""
    from scipy.spatial import cKDTree
    d = cKDTree(Uref).query(U)[0] / MM
    return 1 - smoothstep(d0, d1, d)


def bone_dir(nrm, A, iters=10):
    """Push direction: unit bone normals, smoothed over the mesh (adjacency A) so the field has no jumps."""
    u = np.array(nrm, dtype=float); deg = np.asarray(A.sum(1)).ravel(); deg[deg == 0] = 1
    for _ in range(iters):
        u = 0.5 * u + 0.5 * (A @ u) / deg[:, None]
    return u / np.maximum(np.linalg.norm(u, axis=1), 1e-9)[:, None]


def push(M, Ms, X, dbone, a_med, a_lat, fade, nrm=None, A=None, scale=1.0):
    """Push (posed displacement, m) of points X (posed, m); dbone = their signed bone distance (m); nrm = outward
    normal of the nearest bone (push direction, smoothed over mesh adjacency A; without it: away from the flexion
    axis); scale = per-point factor (anchor_fade)."""
    s, r, phi, ur = cyl(M, X)
    if nrm is not None:
        m = DIR_MIX[0] + (DIR_MIX[1] - DIR_MIX[0]) * smoothstep(MED_LAT[0], MED_LAT[1], s)
        ur = bone_dir(nrm, A) * (1 - m)[:, None] + ur * m[:, None]
        ur /= np.maximum(np.linalg.norm(ur, axis=1), 1e-9)[:, None]
    pf = forearm_phi(M, Ms)
    w = smoothstep(pf - PHI_FADE, pf, phi) * (1 - smoothstep(90, 90 + PHI_FADE, phi))
    w *= 1 - smoothstep(R_FULL, R_ZERO, r)
    w *= 1 - smoothstep(S_FULL, S_ZERO, np.abs(s))
    w *= smoothstep(0, fade, dbone / MM)
    a = a_med + (a_lat - a_med) * smoothstep(MED_LAT[0], MED_LAT[1], s)
    return (a * w * scale)[:, None] * ur * MM


def collide(X, need, nrm, A, iters):
    """Move points out of bone: need (m, > 0 = push needed along nrm). The push is spread over the mesh
    (adjacency A) by smoothing, re-imposing at least the needed push each pass. -> displacement (n, 3)."""
    m = need > 0.02 * MM
    P = np.zeros_like(X)
    if not m.any():
        return P
    P[m] = need[m, None] * nrm[m]
    deg = np.asarray(A.sum(1)).ravel(); deg[deg == 0] = 1
    for _ in range(iters):
        P = 0.5 * P + 0.5 * (A @ P) / deg[:, None]
        short = need[m] - np.einsum('ij,ij->i', P[m], nrm[m])
        P[m] += np.maximum(short, 0)[:, None] * nrm[m]
    return P


def to_rest(Ms, names, W, E):
    """Posed displacement -> rest-frame delta d with skin(U + d) = skin(U) + E (linear blend skinning)."""
    R = np.stack([Ms[n][:3, :3] for n in names])
    A = np.einsum('nj,jab->nab', W, R)
    return np.linalg.solve(A, E[..., None])[..., 0]
