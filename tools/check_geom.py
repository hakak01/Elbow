"""Session 4 geometry for the accuracy checks (tools/check.py, tools/sections.py): posed landmarks, nerve centre
lines, articular edges. Same pose math as the viewer and check_rig.py (rig_axes.pose + linear blend skinning).
Model frame, metres: +x patient's left, +y up, +z anterior; right arm lateral = -x (see rgeom.py)."""
import os, json
import numpy as np
from scipy.spatial import cKDTree
from scipy.sparse.csgraph import dijkstra
import glbio, rig_axes, landmarks, corrective
from rgeom import weld, unit, xf, MM

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RAW = os.path.join(ROOT, 'data/raw')
BONES = ('humerus', 'ulna', 'radius')
BONE_OF = dict(coronoid_tip='ulna', olecranon_tip='ulna', ulnar_head_centre='ulna', ulnar_styloid='ulna',
               radial_head_centre='radius', radial_tuberosity='radius', radial_styloid='radius')
ROT = {'pronation': rig_axes.ROT_RANGE[0], 'neutral': 0, 'supination': rig_axes.ROT_RANGE[1]}
# 'PIN' = Z-Anatomy 'Deep branch of radial nerve' (the trunk that passes through the supinator). Z-Anatomy's
# 'Posterior interosseous nerve' object starts 27 mm below the radial head centre and runs deeper, beside it:
# it is measured too ('PIN_deep', shown in the notes) but not used for PASS/FAIL.
NERVES = {'PIN': ['Deep branch of radial nerve'], 'PIN_deep': ['Posterior interosseous nerve of forearm'],
          'radial': ['Radial nerve', 'Deep branch of radial nerve'], 'median': ['Median nerve'],
          'radial_trunk': ['Radial nerve']}
SMOOTH = 40                                   # Laplacian passes that shrink a nerve tube onto its centre line
BIN = 1 * MM                                  # centre-line spacing (geodesic length along the tube)


class Model:
    def __init__(self, groups=('nerves',)):
        self.rig = json.load(open(os.path.join(ROOT, 'data/rig.json')))
        lm = json.load(open(os.path.join(ROOT, 'data/landmarks.json')))
        self.P = {k: np.array(v) for k, v in lm['points'].items()}
        self.info = lm['checks']
        self.ted = self.info['transepicondylar_mm'] * MM
        d = np.load(os.path.join(RAW, 'bones_rig.npz'))
        self.bones = {b: (d[b + '_v'], d[b + '_f']) for b in BONES}
        self.cart = np.load(os.path.join(RAW, 'bones_full.npz'))['humerus_c']   # same faces as bones_rig
        t = np.load(os.path.join(RAW, 'rig_rest.npz'))
        names = list(t['names'])
        Dc = corrective.load()                                                 # fix B shapes (may be empty)
        self.jn = self.rig['joints']['names']
        self.flex_axis = unit(np.array(self.rig['flexion']['axis']))          # points lateral
        self.J = np.array(self.rig['flexion']['point'])
        self.hum_up = unit(np.array(self.rig['shafts']['humerus_up']))
        self.ant = unit(np.cross(self.hum_up, self.flex_axis))                 # humeral anterior (+z)
        if self.ant[2] < 0:
            self.ant = -self.ant
        self.tis = {}
        for g in groups:
            for n, prims in glbio.read(os.path.join(RAW, 'models_rig', g + '.glb')).items():
                if n not in names:
                    continue
                U, maps, A = weld([(v, f) for v, f, m in prims])
                i = names.index(n)
                idx = cKDTree(t['U%d' % i]).query(U)[1]                       # welded order -> rig_rest order
                F = np.vstack([mp[f] for mp, (v, f, m) in zip(maps, prims)])
                self.tis[n] = dict(U=U, W=t['W%d' % i][idx], A=A, F=F, group=g,
                                   D=Dc[i][:, idx] if i in Dc else None, rest_idx=idx, rest_i=i)

    # ---- posing
    def pose(self, flex, rot, correct=True):
        Ms = rig_axes.pose(self.rig, flex, rot)
        Ms['_w'] = corrective.influences(self.rig['flexion']['rest_deg'], flex) if correct else 0
        return Ms

    def point(self, name, Ms):
        return xf(Ms[BONE_OF.get(name, 'humerus')], self.P[name])

    def bone(self, b, Ms):
        return xf(Ms[b], self.bones[b][0])

    def verts(self, name, Ms):
        T = self.tis[name]
        X = rig_axes.skin(Ms, T['W'], corrective.rest(T['U'], T['D'], Ms.get('_w', 0)), self.jn)
        return X + T['E'] if 'E' in T else X                                    # E: trial displacement (build_flex)

    def tissue(self, group, Ms):
        """All posed vertices of one group (e.g. 'muscles')."""
        return np.vstack([self.verts(n, Ms) for n, T in self.tis.items() if T['group'] == group])

    def rot_axis(self, Ms):
        """Posed forearm rotation axis: point (radial head centre), unit direction (distal)."""
        r = self.rig['rotation']
        return xf(Ms['ulna'], np.array(r['point'])), Ms['ulna'][:3, :3] @ unit(np.array(r['axis']))

    # ---- nerve centre lines
    def _order(self, name):
        T = self.tis[name]
        if 'g' not in T:
            A = T['A'].tocsr().copy()
            i, j = A.nonzero()
            A.data = np.linalg.norm(T['U'][i] - T['U'][j], axis=1)
            e1 = int(np.argmax(dijkstra(A, indices=0)))
            g = dijkstra(A, indices=e1)
            if T['U'][np.argmax(g), 1] > T['U'][e1, 1]:                       # proximal (higher) end first
                g = g.max() - g
            T['g'] = g
            deg = np.asarray(T['A'].sum(1)).ravel(); deg[deg == 0] = 1
            T['deg'] = deg
        return T

    def centreline(self, name, Ms):
        """Ordered (proximal -> distal) centre line of a nerve tube in pose Ms, and the mean tube radius (m)."""
        T = self._order(name)
        V = self.verts(name, Ms); S = V.copy()
        for _ in range(SMOOTH):
            S = 0.5 * S + 0.5 * (T['A'] @ S) / T['deg'][:, None]
        k = np.floor(T['g'] / BIN).astype(int)
        C = np.array([S[k == b].mean(0) for b in np.unique(k)])
        return C, float(np.mean(np.linalg.norm(V - S, axis=1)))

    def chain(self, names, Ms):
        """Several nerve objects joined into one polyline (each oriented to continue the previous one)."""
        out, rad = None, []
        for n in names:
            C, r = self.centreline(n, Ms); rad.append(r)
            if out is not None and np.linalg.norm(C[-1] - out[-1]) < np.linalg.norm(C[0] - out[-1]):
                C = C[::-1]
            out = C if out is None else np.vstack([out, C])
        return out, float(np.mean(rad))

    # ---- humeral articular surface (anterior half), measured along the flexion axis (+ = lateral)
    def articular_edges(self):
        V, F = self.bones['humerus']
        P = V[np.unique(F[self.cart])]
        P = P[((P - self.J) @ self.hum_up < 0.03) & ((P - self.J) @ self.ant > 0)]
        tro, cap = self.P['trochlea_centre'], self.P['capitellum_centre']
        a = unit(cap - tro)
        tc, med, t = landmarks.profile(P, tro, a)
        lo, sp = tc[0], tc[-1] - tc[0]
        m = (tc > lo + .5 * sp) & (tc < lo + .75 * sp)
        ctg = tro + a * tc[m][np.nanargmin(med[m])]                           # capitulotrochlear groove
        s = (P - self.J) @ self.flex_axis
        lat, medl = np.quantile(s, [.995, .005])
        g = (ctg - self.J) @ self.flex_axis
        return dict(lateral_edge=lat, groove=g, medial_edge=medl, capitellar_width=lat - g,
                    trochlear_width=g - medl)


class Cyl:
    """Cylinder coordinates about the posed forearm rotation axis: h (m, distal +, 0 = radial head centre),
    theta (deg; 0 = forearm anterior (fixed to the ulna), +90 = lateral at extension), rho (m)."""
    def __init__(self, M, Ms):
        self.o, self.r = M.rot_axis(Ms)
        self.e1 = unit(perp3(Ms['ulna'][:3, :3] @ M.ant, self.r)); self.e2 = np.cross(self.r, self.e1)
        if self.e2 @ (Ms['ulna'][:3, :3] @ M.flex_axis) < 0:
            self.e2 = -self.e2

    def __call__(self, P):
        Q = np.atleast_2d(P) - self.o; h = Q @ self.r
        return h, np.degrees(np.arctan2(Q @ self.e2, Q @ self.e1)), np.linalg.norm(Q - np.outer(h, self.r), axis=1)

    def point(self, h, th, rho):
        t = np.radians(th)
        return self.o + np.outer(h, self.r) + (rho * np.cos(t))[:, None] * self.e1 + (rho * np.sin(t))[:, None] * self.e2


def wrap(a):
    return (np.asarray(a) + 180) % 360 - 180


def perp3(v, a):
    return v - (v @ a) * a


def perp(v, a):
    return v - np.outer(v @ a, a) if v.ndim > 1 else v - (v @ a) * a


def crossings(C, s, depth=None):
    """Indices + fractions where the signed value s changes sign along polyline C (optionally only where
    depth > 0). -> list of points."""
    out = []
    for i in range(len(C) - 1):
        if s[i] == 0 or s[i] * s[i + 1] < 0:
            f = s[i] / (s[i] - s[i + 1]) if s[i] != s[i + 1] else 0
            p = C[i] + f * (C[i + 1] - C[i])
            if depth is None or depth(p) > 0:
                out.append(p)
    return out


def seg_dist(C, p):
    """Shortest distance from point p to polyline C (m)."""
    a, b = C[:-1], C[1:]
    ab = b - a
    t = np.clip(np.einsum('ij,ij->i', p - a, ab) / np.maximum(np.einsum('ij,ij->i', ab, ab), 1e-18), 0, 1)
    return float(np.min(np.linalg.norm(a + t[:, None] * ab - p, axis=1)))


def plane_cross(C, o, n):
    """Points where polyline C crosses the plane (o, n)."""
    return crossings(C, (C - o) @ n)


def slice_mesh(V, F, o, n):
    """Segments where the plane (o, n) cuts triangles (V, F) -> (k, 2, 3)."""
    d = (V - o) @ n; D = d[F]
    s = np.sign(D); m = (s.min(1) < 0) & (s.max(1) > 0)
    out = []
    for T, dd in zip(F[m], D[m]):
        pts = []
        for a, b in ((0, 1), (1, 2), (2, 0)):
            if dd[a] * dd[b] < 0:
                f = dd[a] / (dd[a] - dd[b]); pts.append(V[T[a]] + f * (V[T[b]] - V[T[a]]))
        if len(pts) == 2:
            out.append(pts)
    return np.array(out).reshape(-1, 2, 3)
