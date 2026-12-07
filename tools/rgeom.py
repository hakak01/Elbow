"""Geometry helpers for the Session 3 rig: frames, rotations, signed distance to a closed bone, mesh welding,
weight smoothing. Metres. Model frame = glTF (+x patient's left, +y up, +z anterior; right arm lateral = -x).
weld/smooth/smoothstep are adapted from Shoul3er-vr tools/rig_weights.py."""
import numpy as np
import scipy.sparse as sp
from scipy.spatial import cKDTree

MM = 0.001
D2R = np.pi / 180


def unit(v):
    return v / np.maximum(np.linalg.norm(v, axis=-1, keepdims=True), 1e-12)


def atlas_to_model(P):
    P = np.asarray(P, float)
    return np.stack([P[..., 0], P[..., 2], -P[..., 1]], -1)


def rot(axis, ang):
    """3x3 rotation by ang (radians) about unit axis (right hand rule)."""
    a = unit(np.asarray(axis, float)); K = np.array([[0, -a[2], a[1]], [a[2], 0, -a[0]], [-a[1], a[0], 0]])
    return np.eye(3) + np.sin(ang) * K + (1 - np.cos(ang)) * K @ K


def about(axis, point, ang):
    """4x4 rotation about the line (point, axis)."""
    M = np.eye(4); R = rot(axis, ang); M[:3, :3] = R; M[:3, 3] = point - R @ point
    return M


def xf(M, P):
    return P @ M[:3, :3].T + M[:3, 3]


def signed_angle(a, b, n):
    """Angle (deg) from a to b about n, both projected onto the plane normal to n."""
    n = unit(n); a = unit(a - (a @ n) * n); b = unit(b - (b @ n) * n)
    return np.degrees(np.arctan2(np.cross(a, b) @ n, a @ b))


def pca_axis(P, up):
    c = P.mean(0); a = np.linalg.eigh(np.cov((P - c).T))[1][:, -1]
    return c, (a if a @ up > 0 else -a)


def shaft_axis(V, up):
    """Long axis of the middle 50 % of a bone (pointing towards up)."""
    c, a = pca_axis(V, up); h = (V - c) @ a; lo, hi = np.quantile(h, [.25, .75])
    return pca_axis(V[(h > lo) & (h < hi)], up)


def sample_surface(V, F, spacing=0.5 * MM, seed=1):
    """Points on the surface (about one per spacing^2) with their face normals."""
    a, b, c = V[F[:, 0]], V[F[:, 1]], V[F[:, 2]]
    fn = np.cross(b - a, c - a); area = 0.5 * np.linalg.norm(fn, axis=1); fn = unit(fn)
    n = np.random.default_rng(seed).poisson(area / spacing ** 2) + 1
    idx = np.repeat(np.arange(len(F)), n)
    r = np.random.default_rng(seed + 1).random((len(idx), 2)); m = r.sum(1) > 1; r[m] = 1 - r[m]
    return a[idx] + r[:, :1] * (b[idx] - a[idx]) + r[:, 1:] * (c[idx] - a[idx]), fn[idx]


class SDF:
    """Approximate signed distance to a closed, outward-oriented mesh (negative = inside), from the nearest
    of dense surface samples. Exact enough near the surface (spacing 0.4 mm), which is where it is used."""
    def __init__(self, V, F, spacing=0.4 * MM):
        self.P, self.N = sample_surface(V, F, spacing)
        if np.einsum('ij,ij->i', self.P - self.P.mean(0), self.N).mean() < 0:
            self.N = -self.N                                       # make normals point outwards
        self.tree = cKDTree(self.P)

    def __call__(self, Q, k=3):
        d, i = self.tree.query(Q, k=k)
        s = np.einsum('ijk,ijk->ij', Q[:, None, :] - self.P[i], self.N[i])
        sign = np.where(s.sum(1) < 0, -1.0, 1.0)
        return sign * d[:, 0]


def weld(prims):
    """Unique positions over all primitives of one object -> U, per-primitive index maps, sparse adjacency."""
    allv = np.vstack([v for v, f in prims]); key = np.round(allv / (0.01 * MM)).astype(np.int64)
    _, first, inv = np.unique(key, axis=0, return_index=True, return_inverse=True)
    inv = inv.ravel(); U = allv[first]; maps, faces, o = [], [], 0
    for v, f in prims:
        m = inv[o:o + len(v)]; maps.append(m); faces.append(m[f]); o += len(v)
    F = np.vstack(faces); i = np.r_[F[:, 0], F[:, 1], F[:, 2]]; j = np.r_[F[:, 1], F[:, 2], F[:, 0]]
    A = sp.coo_matrix((np.ones(len(i)), (i, j)), shape=(len(U), len(U))).tocsr()
    return U, maps, ((A + A.T) > 0).astype(float)


def smooth(W, A, iters):
    deg = np.asarray(A.sum(1)).ravel(); deg[deg == 0] = 1
    for _ in range(iters):
        W = 0.5 * W + 0.5 * (A @ W) / deg[:, None]
    return W / W.sum(1, keepdims=True)


def smoothstep(a, b, x):
    t = np.clip((x - a) / max(b - a, 1e-9), 0, 1); return t * t * (3 - 2 * t)
