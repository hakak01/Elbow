"""Ligament session: extra bone landmarks and ligament footprint centres, all in the RIG REST POSE (model frame,
metres: +x patient left, +y up, +z anterior; right arm lateral = -x). Every footprint comes from a paper
(SRC keys -> docs/SOURCES.md); measures are mean values, not scaled (no paper gives a size scale for them).
Bernholt 2020 and Camp 2018 measured in full extension + supination: those offsets are applied in the posed
extension (flexion 0, supination 85) and moved back to the rest pose with the ulna."""
import numpy as np
from scipy.spatial import cKDTree
import rig_axes, landmarks
from rgeom import unit, xf, MM

SRC = dict(
    camp2018='Camp CL et al. Orthop J Sports Med 2018;6(3):2325967118762751 (PMC5888833), CT-digitised, 10 elbows',
    frangiamore2018='Frangiamore SJ et al. Am J Sports Med 2018;46(3):687-694, numbers as quoted by Labott JR et al. '
                    'World J Orthop 2018;9(6):78-84 (PMC6033709)',
    labott2018='Labott JR et al. World J Orthop 2018;9(6):78-84 (PMC6033709), review',
    bernholt2020='Bernholt DL et al. Orthop J Sports Med 2020;8(10):2325967120961373 (PMC7607793), 10 elbows, '
                 'extension + supination',
    weber2009='Weber MF et al. Skeletal Radiol 2009;38(1):61-67 (abstract): AB flush with the articular margin '
              'in 63.6%',
    saengsirinavin2022='Saengsirinavin P et al. Indian J Orthop 2022;56(8):1417-1423 (PMC9283635, abstract): AB '
                       'width 6.23 mm, 56 elbows',
    ciccotti2014='Ciccotti MG et al. Am J Sports Med 2014;42(3):544-551 (PMC4131844): AB thickness 4.82 mm '
                 '(ultrasound, non-dominant arm, 368 men)',
    fukai2022='Fukai A et al. J Bone Joint Surg Am 2022;104(15):1370-1379 (abstract): lateral capsulo-aponeurotic '
              'membrane 4.8 +/- 1.2 mm, posterior humeroradial capsule 2.5 +/- 0.9 mm (micro-CT)',
    grays='Gray\'s Anatomy 42nd ed. (2020), elbow joint: posterior band of the UCL to the medial side of the '
          'olecranon (textbook; owner to confirm)')
EXT = (0, 85)                         # Bernholt / Camp measuring pose: full extension, full supination (owner limit)


def area_d(a_mm2):
    """Diameter (mm) of a circle with the published footprint area."""
    return 2 * np.sqrt(a_mm2 / np.pi)


class Bones:
    def __init__(self, bones, cart, P, rig):
        self.V = {b: v for b, (v, f) in bones.items()}
        self.F = {b: f for b, (v, f) in bones.items()}
        self.cart = cart
        self.P = {k: np.asarray(v, float) for k, v in P.items()}
        self.rig = rig
        self.pd = unit(np.array(rig['shafts']['humerus_up']))
        lat = self.P['lateral_epicondyle'] - self.P['medial_epicondyle']
        self.lat = unit(lat - (lat @ self.pd) * self.pd)                  # towards the lateral epicondyle (-x)
        self.ant = np.cross(self.pd, self.lat)                            # +z
        self.Ms = rig_axes.pose(rig, *EXT)
        self.trees = {b: cKDTree(v) for b, v in self.V.items()}
        c = self.P['coronoid_tip']; o = self.P['olecranon_tip']; uh = self.P['ulnar_head_centre']
        self.u = unit((c + o) / 2 - uh)                                   # ulnar long axis (proximal)
        m = -self.lat; self.um = unit(m - (m @ self.u) * self.u)          # ulnar medial
        self.ua = np.cross(self.u, self.um)
        if self.ua @ self.ant < 0:
            self.ua = -self.ua

    # ---- helpers
    def surf(self, b, p):
        """Nearest bone surface point (vertex-dense meshes: refine on the faces around the nearest vertex)."""
        V, F = self.V[b], self.F[b]
        i = self.trees[b].query(p)[1]
        best, bd = V[i], np.linalg.norm(V[i] - p)
        for f in F[np.any(F == i, axis=1)]:
            q = closest_on_tri(p, *V[f])
            d = np.linalg.norm(q - p)
            if d < bd:
                best, bd = q, d
        return best

    def to_ext(self, b, p):
        return xf(self.Ms[b], p)

    def from_ext(self, b, p):
        return xf(np.linalg.inv(self.Ms[b]), p)

    def off(self, p, ant=0., distal=0., lat=0.):
        return p + MM * (ant * self.ant - distal * self.pd + lat * self.lat)

    def cart_verts(self, b):
        return np.unique(self.F[b][self.cart[b]])

    def usection_extreme(self, h, sign):
        """Point of the ulnar cross-section at height h (m above the coronoid tip) farthest medial (sign +1)
        or lateral (sign -1)."""
        c = self.P['coronoid_tip']
        S = landmarks.section(self.V['ulna'], self.F['ulna'], self.u, c @ self.u + h)
        return S[np.argmax(sign * ((S - c) @ self.um))]

    # ---- landmarks
    def landmarks(self):
        L = {}
        # sublime tubercle: most medial point of the proximal ulna (+5 to -25 mm from the coronoid tip)
        hs = np.arange(5, -25.5, -0.5) * MM
        ridge = np.array([self.usection_extreme(h, +1) for h in hs])
        k = int(np.argmax((ridge - self.P['coronoid_tip']) @ self.um))
        L['sublime_tubercle'] = ridge[k]
        cu = self.V['ulna'][self.cart_verts('ulna')]
        cu = cu[(cu - self.P['coronoid_tip']) @ self.u > -40 * MM]       # proximal articular surface only
        d, j = cKDTree(cu).query(ridge[k])
        L['ulnar_margin_at_sublime'] = cu[j]
        L['_sublime_to_margin_mm'] = d / MM
        # medial ulnar ridge from the articular margin down 40 mm (AB insertion runs along it)
        top = float((cu[j] - self.P['coronoid_tip']) @ self.u)
        hs = np.arange(min(top, hs[k]) / MM, -45, -0.5) * MM
        L['_medial_ridge'] = np.array([self.usection_extreme(h, +1) for h in hs])
        # trochlear margin (Camp): most medial point of the humeral articular cartilage
        ch = self.V['humerus'][self.cart_verts('humerus')]
        ch = ch[np.linalg.norm(ch - np.array(self.rig['flexion']['point']), axis=1) < 40 * MM]   # elbow only
        L['trochlear_margin'] = ch[np.argmax(ch @ -self.lat)]
        # radiocapitellar joint line in extension (Bernholt): level halfway between the lowest capitellar
        # cartilage point and the highest radial head point
        cap = ch[np.linalg.norm(ch - self.P['capitellum_centre'], axis=1) < 15 * MM]
        low = cap[np.argmin(cap @ self.pd)]
        R = self.to_ext('radius', self.V['radius'])
        R = R[np.linalg.norm(R - self.to_ext('radius', self.P['radial_head_centre']), axis=1) < 15 * MM]
        hi = R[np.argmax(R @ self.pd)]
        L['_rc_joint_line'] = (low @ self.pd + hi @ self.pd) / 2
        L['_rc_gap_mm'] = (low @ self.pd - hi @ self.pd) / MM
        # supinator crest: most lateral points of the ulna below the radial notch; tubercle = the crest point
        # 26.8 mm distal to the RC joint line in extension (Bernholt; the bone mesh shows no separate bump)
        lat_c = cu[(cu - self.P['coronoid_tip']) @ self.um < -4 * MM]
        notch_low = float(((lat_c - self.P['coronoid_tip']) @ self.u).min())
        crest = np.array([self.usection_extreme(h, -1) for h in np.arange(notch_low / MM, -60, -0.5) * MM])
        lev = self.to_ext('ulna', crest) @ self.pd - L['_rc_joint_line']
        t = -26.8 * MM
        i = int(np.argmax(lev < t)); w = (lev[i - 1] - t) / (lev[i - 1] - lev[i])
        L['supinator_tubercle'] = crest[i - 1] + w * (crest[i] - crest[i - 1])
        L['_supinator_crest'] = crest
        return L

    # ---- footprint centres (rest pose)
    def footprints(self, L):
        P, Fp = self.P, {}
        me, le = P['medial_epicondyle'], P['lateral_epicondyle']
        Fp['ab_origin'] = self.surf('humerus', self.off(me, ant=7.8, distal=8.5))              # Frangiamore
        Fp['pb_origin'] = self.surf('humerus', self.off(Fp['ab_origin'], ant=-5.4))            # Camp 5.4 mm
        Fp['ab_insertion_apparent'] = L['sublime_tubercle']                                    # Camp
        Fp['lucl_origin'] = self.surf('humerus', self.off(le, ant=7.1, distal=9.8, lat=-2.4))  # Bernholt
        Fp['rcl_origin'] = self.surf('humerus', self.off(le, ant=6.6, distal=5.6, lat=-1.6))   # Bernholt
        tub = self.to_ext('ulna', L['supinator_tubercle'])
        ins = self.from_ext('ulna', self.off(tub, ant=1.4, distal=-2.4, lat=-1.2))             # Bernholt
        Fp['lucl_insertion'] = self.surf('ulna', ins)
        Fp['pb_insertion'] = self.pb_insertion(Fp['pb_origin'])
        return Fp

    def pb_insertion(self, org):
        """Medial edge of the olecranon articular surface (Gray's), at the PB lengths of Camp Table 3
        (origin to insertion centre 16.4 mm at 0 deg within 1 mm, then closest to 16.0 mm at 90 deg)."""
        F, c = self.F['ulna'], self.cart['ulna']
        inc = np.zeros(len(self.V['ulna']), int); outc = inc.copy()
        np.add.at(inc, F[c].ravel(), 1); np.add.at(outc, F[~c].ravel(), 1)
        B = self.V['ulna'][(inc > 0) & (outc > 0)]                        # cartilage border vertices
        x = B - self.P['coronoid_tip']
        B = B[(x @ self.u > -5 * MM) & (x @ self.um > 0) & (x @ self.ua < -12 * MM)]   # medial, olecranon part
        M90 = rig_axes.pose(self.rig, 90, EXT[1])['ulna']
        d0 = np.linalg.norm(self.to_ext('ulna', B) - org, axis=1)
        d90 = np.linalg.norm(xf(M90, B) - org, axis=1)
        ok = np.abs(d0 - 16.4 * MM) <= 1 * MM                           # length in extension within 1 mm
        return B[ok][np.argmin(np.abs(d90[ok] - 16.0 * MM))]


def closest_on_tri(p, a, b, c):
    """Closest point to p on triangle abc (Ericson, Real-Time Collision Detection 5.1.5)."""
    ab, ac, ap = b - a, c - a, p - a
    d1, d2 = ab @ ap, ac @ ap
    if d1 <= 0 and d2 <= 0: return a
    bp = p - b; d3, d4 = ab @ bp, ac @ bp
    if d3 >= 0 and d4 <= d3: return b
    vc = d1 * d4 - d3 * d2
    if vc <= 0 and d1 >= 0 and d3 <= 0: return a + d1 / (d1 - d3) * ab
    cp = p - c; d5, d6 = ab @ cp, ac @ cp
    if d6 >= 0 and d5 <= d6: return c
    vb = d5 * d2 - d1 * d6
    if vb <= 0 and d2 >= 0 and d6 <= 0: return a + d2 / (d2 - d6) * ac
    va = d3 * d6 - d5 * d4
    if va <= 0 and d4 - d3 >= 0 and d5 - d6 >= 0: return b + (d4 - d3) / ((d4 - d3) + (d5 - d6)) * (c - b)
    den = 1 / (va + vb + vc)
    return a + ab * vb * den + ac * vc * den
