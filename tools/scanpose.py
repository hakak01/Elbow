"""Session 3 (owner answer Q1): put the radius and ulna back where they sit relative to the humerus in the
original BodyParts3D scan. Session 2 fitted each bone separately to the Z-Anatomy bone (rigid ICP after one
global similarity fit), which left the forearm bones 4-6 mm too far from the humerus.
For each bone k: T_k = BodyParts3D STL (mm) -> final atlas position (exact similarity, same scale for all 3).
Scan position of forearm bone k = T_humerus applied to its STL, i.e. delta D_k = T_humerus o T_k^-1 (rigid).
Atlas frame (metres, +z up). Run alone to print the deltas: python3 -I tools/scanpose.py"""
import os, sys
import numpy as np
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, 'tools'))
import boneswap

STL = os.path.join(ROOT, 'data/raw/bp3d/assets/BodyParts3D_data/stl')
FMA = {'humerus': 'FMA23130', 'radius': 'FMA23464', 'ulna': 'FMA23467'}


def stl_to_atlas(full):
    """full: {bone: (V, F, cart)} atlas frame -> {bone: (s, R, t)} with V = s R stl + t (exact)."""
    out = {}
    for b, (V, F, _) in full.items():
        S = boneswap.load_stl(os.path.join(STL, FMA[b] + '.stl'))[0]
        assert len(S) == len(V), (b, len(S), len(V))
        s, R, t = boneswap.umeyama(S, V)
        err = np.abs(S * s @ R.T + t - V).max()
        assert err < 1e-6, (b, err)
        out[b] = (s, R, t)
    return out


def deltas(full):
    """-> {bone: 4x4 rigid matrix} moving each forearm bone (atlas frame) to its scan position."""
    T = stl_to_atlas(full)
    sh, Rh, th = T['humerus']
    out = {'humerus': np.eye(4)}
    for b in ('ulna', 'radius'):
        s, R, t = T[b]
        assert abs(s - sh) < 1e-9
        M = np.eye(4)
        M[:3, :3] = Rh @ R.T
        M[:3, 3] = th - Rh @ R.T @ t
        out[b] = M
    return out


def apply(M, P):
    return P @ M[:3, :3].T + M[:3, 3]


def describe(M, P):
    """Rotation angle (deg) and mean / max displacement (mm) of the points P."""
    ang = np.degrees(np.arccos(np.clip((np.trace(M[:3, :3]) - 1) / 2, -1, 1)))
    d = np.linalg.norm(apply(M, P) - P, axis=1) * 1000
    return ang, d.mean(), d.max()


if __name__ == '__main__':
    d = np.load(os.path.join(ROOT, 'data/raw/bones_full.npz'))
    full = {b: (d[b + '_v'], d[b + '_f'], d[b + '_c']) for b in FMA}
    D = deltas(full)
    for b in ('ulna', 'radius'):
        ang, mean, mx = describe(D[b], full[b][0])
        tr = D[b][:3, 3] + D[b][:3, :3] @ full[b][0].mean(0) - full[b][0].mean(0)
        print('%-6s rotation %.2f deg, bone moves mean %.2f mm (max %.2f); centroid shift (atlas x,y,z) %s mm'
              % (b, ang, mean, mx, np.round(tr * 1000, 2)))
