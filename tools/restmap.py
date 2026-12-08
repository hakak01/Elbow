"""Fix C: raw models (atlas pose) <-> rig rest pose with exactly the weights tools/build_rig.py will use
(rig_weights.compute + rig_axes.skin with the scan move Dm). Model frame, metres."""
import os, json
import numpy as np
import rig_weights, rig_axes, landmarks
from rgeom import xf, unit, MM
from build_ligaments import rest_pose, RAW


class Skin:
    def __init__(self, attachments):
        self.rest, self.atlas, self.cart, self.P, self.rig, self.Dm = rest_pose()
        cur = json.load(open(os.path.join(os.path.dirname(RAW), 'landmarks.json')))  # as build_rig.py: atlas
        old = cur if 'scan_move' not in cur else json.load(open(os.path.join(RAW, 'landmarks_atlas.json')))
        self.P0 = P0 = {k: np.array(v) for k, v in old['points'].items()}            # atlas-pose landmarks
        rax = (P0['radial_head_centre'], (P0['ulnar_head_centre'] - P0['radial_head_centre']) /
               np.linalg.norm(P0['ulnar_head_centre'] - P0['radial_head_centre']))
        self.args = ([self.atlas[b] for b in ('humerus', 'ulna', 'radius')], (P0['capitellum_centre'] +
                     P0['trochlea_centre']) / 2, np.array(self.rig['shafts']['humerus_up']),
                     old['crop_band_model_y'][1], rax)
        self.att = attachments

    def forward(self, group, node, prims):
        """prims [(V, F, mat)] in the atlas pose -> rest positions per primitive, welded rest U, maps, weights."""
        data = {group: {node: prims}}
        if group == 'muscles':
            data['attachments'] = self.att
        e = rig_weights.compute(data, *self.args)[node]
        W = e['W'].copy()
        if e['name'] == 'Annular ligament of radius':                                # as build_rig.py
            W[:] = [0, 0, 1]
        U = rig_axes.skin(self.Dm, W, e['U'])
        return [U[m] for m in e['maps']], U, e['maps'], W

    def inverse(self, group, node, prims, target, iters=6):
        """Atlas positions whose rest positions are target (list per primitive). -> prims, max error (m)."""
        X = [v.copy() for v, f, m in prims]
        for _ in range(iters):
            Y = self.forward(group, node, [(x, f, m) for x, (v, f, m) in zip(X, prims)])[0]
            err = max(np.abs(t - y).max() for t, y in zip(target, Y))
            X = [x + (t - y) for x, t, y in zip(X, target, Y)]
        Y = self.forward(group, node, [(x, f, m) for x, (v, f, m) in zip(X, prims)])[0]
        return [(x, f, m) for x, (v, f, m) in zip(X, prims)], max(np.linalg.norm(t - y, axis=1).max()
                                                                   for t, y in zip(target, Y))

    def bone_xf(self, b, V):
        return xf(self.Dm[b], V)


class Frame:
    """Rest-pose bones, coronoid frame (h along the ulna, a anterior, m medial) and the coronoid tip line."""
    def __init__(self, sk):
        self.bones, P = sk.rest, sk.P
        self.tip = np.array(P['coronoid_tip']); ole = np.array(P['olecranon_tip'])
        self.u = unit((self.tip + ole) / 2 - np.array(P['ulnar_head_centre']))
        me, le = np.array(P['medial_epicondyle']), np.array(P['lateral_epicondyle'])
        m = unit(me - le); self.m = unit(m - (m @ self.u) * self.u)
        self.a = np.cross(self.u, self.m)
        if self.a @ (self.tip - ole) < 0:
            self.a = -self.a
        pd = unit(np.array(sk.rig['shafts']['humerus_up']))
        lat = le - me; lat = unit(lat - (lat @ pd) * pd)
        self.d = unit(self.a + np.cross(pd, lat))        # 'anterior' for the layer stack: between ulna and humerus
        V, F = self.bones['ulna']; R = []
        for mm in np.arange(-14, 14.01, 0.5):            # tip line: most anterior point of each sagittal slice
            S = landmarks.section(V, F, self.m, (self.tip @ self.m) + mm * MM)
            x = S - self.tip
            S = S[(x @ self.u > -15 * MM) & (x @ self.u < 6 * MM) & (x @ self.a > -12 * MM)]
            if len(S):
                R.append(S[np.argmax(S @ self.a)])
        self.ridge = np.array(R); self.rm = (self.ridge - self.tip) @ self.m

    def below_tip(self, P):
        """-> straight distance (mm) from the tip line in the same sagittal slice; notch = above the line."""
        k = np.abs(((P - self.tip) @ self.m)[:, None] - self.rm[None]).argmin(1)
        x = P - self.ridge[k]
        return np.linalg.norm(x, axis=1) / MM, x @ self.u > 0
