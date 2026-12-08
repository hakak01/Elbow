"""Fix C helpers: meshes seen along one direction d (like a height field). Model frame, metres."""
import numpy as np
from scipy.spatial import cKDTree
from scipy import sparse as sp
from rgeom import unit


class Lines:
    """Crossings of the lines through query points, parallel to d, with a triangle mesh."""
    def __init__(self, V, F, d):
        self.d = unit(np.asarray(d, float))
        e1 = unit(np.cross(self.d, [1.0, 0, 0] if abs(self.d[0]) < 0.9 else [0, 1.0, 0])); e2 = np.cross(self.d, e1)
        self.E = np.c_[e1, e2]
        self.T = (V @ self.E)[F]                                       # triangles in the plane across d
        self.H = (V @ self.d)[F]                                       # their heights along d
        c = self.T.mean(1)
        self.r = float(np.linalg.norm(self.T - c[:, None], axis=2).max())
        self.tree = cKDTree(c)

    def hits(self, Q):
        """-> query index, height along d, triangle index of every crossing."""
        q2 = Q @ self.E
        L = self.tree.query_ball_point(q2, self.r)
        qi = np.repeat(np.arange(len(Q)), [len(x) for x in L]); ti = np.concatenate([np.asarray(x, int) for x in L])
        if not len(qi):
            return qi, np.zeros(0), ti
        a, b, c = self.T[ti, 0], self.T[ti, 1], self.T[ti, 2]; p = q2[qi]
        v0, v1, v2 = b - a, c - a, p - a
        den = v0[:, 0] * v1[:, 1] - v1[:, 0] * v0[:, 1]
        ok = np.abs(den) > 1e-14
        den = np.where(ok, den, 1)
        s = (v2[:, 0] * v1[:, 1] - v1[:, 0] * v2[:, 1]) / den
        t = (v0[:, 0] * v2[:, 1] - v2[:, 0] * v0[:, 1]) / den
        ok &= (s >= 0) & (t >= 0) & (s + t <= 1)
        h = (1 - s - t) * self.H[ti, 0] + s * self.H[ti, 1] + t * self.H[ti, 2]
        return qi[ok], h[ok], ti[ok]

    def below(self, Q, eps=0.0):
        """Highest crossing below each query point (-> height, triangle; -inf / -1 where none)."""
        qi, h, ti = self.hits(Q)
        k = h < Q[qi] @ self.d + eps
        qi, h, ti = qi[k], h[k], ti[k]
        best = np.full(len(Q), -np.inf); tri = np.full(len(Q), -1)
        o = np.lexsort((h, qi))                                        # last per query = highest
        qi, h, ti = qi[o], h[o], ti[o]
        last = np.r_[qi[1:] != qi[:-1], True] if len(qi) else np.zeros(0, bool)
        best[qi[last]] = h[last]; tri[qi[last]] = ti[last]
        return best, tri

    def top(self, Q):
        """Highest crossing of each line (-> height, -inf where none)."""
        qi, h, _ = self.hits(Q)
        best = np.full(len(Q), -np.inf); np.maximum.at(best, qi, h)
        return best


def neighbours(P, r):
    """Row-normalised sparse matrix: mean over the points within r (3-D)."""
    pairs = cKDTree(P).query_pairs(r, output_type='ndarray')
    i = np.r_[pairs[:, 0], pairs[:, 1], np.arange(len(P))]; j = np.r_[pairs[:, 1], pairs[:, 0], np.arange(len(P))]
    A = sp.coo_matrix((np.ones(len(i)), (i, j)), shape=(len(P), len(P))).tocsr()
    return sp.diags(1 / np.asarray(A.sum(1)).ravel()) @ A


def membrane(allow, N, press, pin=None, iters=1500):
    """Move of a sheet pulled towards the bones (press per step) against its own tension (mean of the
    neighbours), never more than allow: it rests on the bones where they bulge and spans hollows with a small
    sag (~ press * (width / neighbour radius)^2). pin: points held at allow (attached to the bone)."""
    s = allow.copy()
    for _ in range(iters):
        s = np.minimum(allow, N @ s + press)
        if pin is not None:
            s[pin] = allow[pin]                                        # held on the bone (attachment)
    return s


def winding(Q, V, F, chunk=300):
    """Generalised winding number of points Q for a closed mesh (> 0.5 = inside)."""
    T = V[F]; out = np.zeros(len(Q))
    for i in range(0, len(Q), chunk):
        R = T[None] - Q[i:i + chunk, None, None, :]
        L = np.linalg.norm(R, axis=3); a, b, c = R[..., 0, :], R[..., 1, :], R[..., 2, :]
        num = np.einsum('qtk,qtk->qt', a, np.cross(b, c))
        den = (L[..., 0] * L[..., 1] * L[..., 2] + np.einsum('qtk,qtk->qt', a, b) * L[..., 2]
               + np.einsum('qtk,qtk->qt', a, c) * L[..., 1] + np.einsum('qtk,qtk->qt', b, c) * L[..., 0])
        out[i:i + chunk] = 2 * np.arctan2(num, den).sum(1) / (4 * np.pi)
    return out


def attach_tip(V, F, bone_sdf, tip, axis, half=2e-3, touch=0.5e-3, spacing=0.25e-3):
    """Straight distance (mm) from a point (coronoid tip) to the nearest part of a surface that lies on the bone
    (closer than touch), in the slab |(p - tip) . axis| < half (a sagittal section); None if none touches."""
    from rgeom import sample_surface
    P = sample_surface(V, F, spacing)[0]
    P = P[np.abs((P - tip) @ axis) < half]
    on = bone_sdf(P) < touch
    return float(np.linalg.norm(P[on] - tip, axis=1).min() * 1e3) if on.any() else None


def refine(V, F, near, lmax, rounds=4):
    """Split triangles near a spot until their edges there are <= lmax (red-green: neighbours get 1-2 cuts, so no
    cracks). near(points) -> bool. Orientation kept. -> V, F."""
    V, F = V.copy(), F.copy()
    for _ in range(rounds):
        E = np.sort(np.c_[F[:, [0, 1]], F[:, [1, 2]], F[:, [2, 0]]].reshape(-1, 2), axis=1)
        E = np.unique(E, axis=0)
        cut = E[(np.linalg.norm(V[E[:, 0]] - V[E[:, 1]], axis=1) > lmax) & (near(V[E[:, 0]]) | near(V[E[:, 1]]))]
        if not len(cut):
            break
        mid = {(int(i), int(j)): len(V) + k for k, (i, j) in enumerate(cut)}
        V = np.vstack([V, (V[cut[:, 0]] + V[cut[:, 1]]) / 2])
        out = []
        for t in F:
            m = [mid.get((min(t[k], t[(k + 1) % 3]), max(t[k], t[(k + 1) % 3])), -1) for k in range(3)]
            n = sum(x >= 0 for x in m)
            if n == 0:
                out.append(t); continue
            if n == 3:
                a, b, c = t; ab, bc, ca = m
                out += [[a, ab, ca], [ab, b, bc], [ca, bc, c], [ab, bc, ca]]; continue
            r = [k for k in range(3) if (m[k] >= 0) == (n == 1)][0]    # 1 cut: that edge first; 2: the uncut last
            r = r if n == 1 else (r + 1) % 3
            a, b, c = t[r], t[(r + 1) % 3], t[(r + 2) % 3]; ab, bc = m[r], m[(r + 1) % 3]
            out += [[a, ab, c], [ab, b, c]] if n == 1 else [[a, ab, bc], [ab, b, bc], [a, bc, c]]
        F = np.array(out)
    return V, F


def spread(U, need, r):
    """Moves 'need' (>= 0) spread to the points around (falling to 0 at distance r): no step in a surface."""
    p = need.copy(); idx = np.flatnonzero(need > 0)
    for i, nb in zip(idx, cKDTree(U).query_ball_point(U[idx], r)):
        nb = np.asarray(nb, int); t = np.clip(np.linalg.norm(U[nb] - U[i], axis=1) / r, 0, 1)
        p[nb] = np.maximum(p[nb], need[i] * (1 - t * t * (3 - 2 * t)))
    return p


def partner(U, F, sdfs):
    """Index of the inner-face vertex (facing the nearest bone) for every vertex of a thin closed shell."""
    best = np.full(len(U), np.inf); toward = np.zeros_like(U)
    for f in sdfs:
        d, i = f.tree.query(U); m = d < best; best[m] = d[m]; toward[m] = f.P[i[m]] - U[m]
    inner = np.einsum('ij,ij->i', _vnormals(U, F), toward) > 0
    pt = np.arange(len(U)); ii = np.flatnonzero(inner); oi = np.flatnonzero(~inner)
    pt[oi] = ii[cKDTree(U[ii]).query(U[oi])[1]]
    return pt, inner


def _vnormals(v, f):
    fn = np.cross(v[f[:, 1]] - v[f[:, 0]], v[f[:, 2]] - v[f[:, 0]]); vn = np.zeros_like(v)
    for k in range(3):
        np.add.at(vn, f[:, k], fn)
    return vn / np.maximum(np.linalg.norm(vn, axis=1, keepdims=True), 1e-12)
