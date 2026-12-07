"""Ligament session: a flat ligament band as a closed mesh along a path that lies on / wraps over bone.
Cross-section = rounded rectangle (width x thickness), its flat side on the bone. Model frame, metres."""
import numpy as np
from rgeom import SDF, unit, MM

NR = 16                    # vertices per cross-section ring
STEP = 0.5 * MM            # ring spacing along the path
CLEAR = 0.2 * MM           # gap kept between the band and the bone


class Bed:
    """Union of bone surfaces (cropped to the elbow) for nearest point / normal / signed distance."""
    def __init__(self, bones, centre, radius=0.08):
        self.sdfs = []
        for V, F in bones:
            keep = np.all(np.linalg.norm(V[F] - centre, axis=2) < radius, axis=1)
            if keep.any():
                self.sdfs.append(SDF(V, F[keep]))

    def near(self, Q):
        """-> signed distance (m), nearest surface point, outward normal (min over the bones)."""
        best = None
        for s in self.sdfs:
            d = s(Q)
            i = s.tree.query(Q)[1]
            if best is None:
                best = [d, s.P[i], s.N[i]]
            else:
                m = d < best[0]
                best[0][m] = d[m]; best[1][m] = s.P[i][m]; best[2][m] = s.N[i][m]
        return best


def resample(P, step=STEP):
    seg = np.linalg.norm(np.diff(P, axis=0), axis=1)
    s = np.r_[0, np.cumsum(seg)]
    t = np.linspace(0, s[-1], max(int(s[-1] / step), 2) + 1)
    return np.c_[[np.interp(t, s, P[:, k]) for k in range(3)]].T, t / s[-1]


def push(bed, C, half_t, fixed, lift):
    """Move points closer than half thickness (+ gap) to the bone out: along lift (taut string pulled over the
    bones from that side) or, without lift, to the nearest surface point."""
    for _ in range(12 if lift is not None else 1):
        d, S, N = bed.near(C)
        low = (d < half_t + CLEAR) & ~fixed
        if not low.any():
            break
        if lift is None:
            C[low] = S[low] + N[low] * (half_t[low, None] + CLEAR)
        else:
            C[low] += lift * np.maximum(half_t[low] + CLEAR - d[low], 0.1 * MM)[:, None]
    return C


def lay(bed, P, half_t, fixed, iters=40, lift=None):
    """Centre line: points on bone sit at half thickness above it, free spans may lift off; ends 'fixed' stay."""
    C = P.copy()
    for _ in range(iters):
        C = push(bed, C, half_t, fixed, lift)
        Cs = C.copy()
        Cs[1:-1] = 0.5 * C[1:-1] + 0.25 * (C[:-2] + C[2:])
        C[~fixed] = Cs[~fixed]
    return push(bed, C, half_t, fixed, lift)


def build(bed, ctrl, width_mm, thick_mm, on_bone, lift=None):
    """ctrl: control points (n x 3) on the bone surface; width_mm / thick_mm: values at the control points
    (linear along the path); on_bone: per control point, True where the band lies on that bone point
    (footprints), False for free spans; lift: side the band is pulled over the bones from (unit vector).
    -> V, F of a closed band mesh and its centre line."""
    ctrl = np.asarray(ctrl, float)
    P, frac = resample(ctrl)
    sc = np.r_[0, np.cumsum(np.linalg.norm(np.diff(ctrl, axis=0), axis=1))]; sc /= sc[-1]
    w = np.interp(frac, sc, width_mm) * MM
    t = np.interp(frac, sc, thick_mm) * MM
    _, S0, N0 = bed.near(ctrl)
    anchor = np.zeros(len(P), bool)
    for k, ob in enumerate(on_bone):                                   # control points on bone: lift by t/2
        if ob:
            j = int(np.argmin(np.abs(frac - sc[k])))
            P[j] = S0[k] + N0[k] * (t[j] / 2 + CLEAR); anchor[j] = True
    C = lay(bed, P, t / 2, anchor, lift=lift)
    for _ in range(3):                         # even spacing again (pushing out can bunch points), keep ends
        s = np.r_[0, np.cumsum(np.linalg.norm(np.diff(C, axis=0), axis=1))]
        u = np.linspace(0, s[-1], max(int(s[-1] / STEP), 2) + 1)
        w, t = np.interp(u, s, w), np.interp(u, s, t)
        C = np.c_[[np.interp(u, s, C[:, k]) for k in range(3)]].T
        fixed = np.zeros(len(C), bool); fixed[[0, -1]] = True
        C = lay(bed, C, t / 2, fixed, iters=8, lift=lift)
    _, _, N = bed.near(C)
    for _ in range(10):                                                # smooth the normals (no twisting)
        N[1:-1] = unit(N[1:-1] + 0.5 * (N[:-2] + N[2:]))
    T = unit(np.gradient(C, axis=0))
    W = unit(np.cross(T, N)); N = unit(np.cross(W, T))
    th = np.linspace(0, 2 * np.pi, NR, endpoint=False)
    cx, sy = np.cos(th), np.sin(th)
    ex = np.sign(cx) * np.abs(cx) ** 0.5; ey = np.sign(sy) * np.abs(sy) ** 0.5       # rounded rectangle
    V = (C[:, None, :] + (w[:, None, None] / 2) * ex[None, :, None] * W[:, None, :]
         + (t[:, None, None] / 2) * ey[None, :, None] * N[:, None, :]).reshape(-1, 3)
    n = len(C); F = []
    for i in range(n - 1):
        for k in range(NR):
            a, b = i * NR + k, i * NR + (k + 1) % NR
            F += [[a, a + NR, b], [b, a + NR, b + NR]]
    V = np.vstack([V, C[0], C[-1]]); c0, c1 = len(V) - 2, len(V) - 1
    for k in range(NR):
        F += [[c0, (k + 1) % NR, k], [c1, (n - 1) * NR + k, (n - 1) * NR + (k + 1) % NR]]
    F = np.array(F)
    if np.einsum('ij,ij->i', np.cross(V[F[:, 1]] - V[F[:, 0]], V[F[:, 2]] - V[F[:, 0]]),
                 V[F[:, 0]] - C.mean(0)).mean() < 0:
        F = F[:, ::-1]                                                 # outward faces
    d, S, Nn = bed.near(V)                                             # last safety pass: nothing in bone
    m = d < CLEAR / 2
    V[m] = S[m] + Nn[m] * CLEAR / 2
    return V, F, C
