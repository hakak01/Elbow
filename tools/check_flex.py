"""Fix B check measures (owner PDFs 2026-12-08; rows in data/checks.json, run by tools/check.py):
- portal: Unlu 2006 - nerve to an arthroscopy portal pin (portal made at 90 deg, forearm neutral, then the elbow
  moved). Anteromedial / anterolateral portal pins ride with the forearm (skin entry on the forearm), the
  superomedial pin with the arm; the pin tip stays at the joint centre (on the flexion axis).
- moment_arm: Murray 1995 - flexion moment arm = shortening of the muscle path per radian of flexion.
- rh_surface: Hackl 2015 (Injury) - where the nerve crosses the plane of the radial head joint surface: A1 in
  front of the head on the anteroposterior line through its centre, A2 medial of its centre.
- nerve_length: Wright 2001 - change of the ulnar nerve path length across the elbow between two flexion angles."""
import numpy as np
from check_geom import Cyl, NERVES, perp, ROT
from rgeom import MM, xf, unit

NERVES_X = dict(NERVES, ulnar=['Ulnar nerve'])
MUSCLES = {'biceps': ['Long head of biceps brachii', 'Short head of biceps brachii'], 'brachialis': ['Brachialis muscle'],
           'brachioradialis': ['Brachioradialis muscle'], 'pronator_teres': ['Superficial head of pronator teres'],
           'triceps': ['Medial head of triceps brachii']}
# Unlu 2006 portal entries (mm, elbow 90 deg, forearm neutral): epicondyle + distal + anterior (+ proximal)
PORTALS = {'AMP': ('medial_epicondyle', 'ulna', 20, 20), 'ALP': ('lateral_epicondyle', 'ulna', 30, 10),
           'SMP': ('medial_epicondyle', 'humerus', -10, 10)}


def seg_dist(C, a, b):
    """Smallest distance from polyline points C to the segment a-b."""
    d = b - a; t = np.clip((C - a) @ d / (d @ d), 0, 1)
    return np.linalg.norm(C - (a + t[:, None] * d), axis=1).min()


def pin(M, name):
    """Portal pin in its carrier bone's rest frame: (bone, entry, tip) - made at 90 deg flexion, neutral."""
    lm, bone, dist, ant = PORTALS[name]
    Ms = M.pose(90, ROT['neutral'])
    R = Ms[bone][:3, :3]
    down = -R @ unit(np.array(M.rig['shafts']['ulna_up' if bone == 'ulna' else 'humerus_up']))
    front = unit(perp(R @ M.ant, down))
    e = M.point(lm, Ms) + (dist * down + ant * front) * MM
    Mi = np.linalg.inv(Ms[bone])
    return bone, xf(Mi, e[None])[0], xf(Mi, M.J[None])[0]


def portal(M, Ms, c):
    bone, e, t = pin(M, c['portal'])
    E, T = xf(Ms[bone], e[None])[0], xf(Ms[bone], t[None])[0]
    C, rad = M.chain(NERVES_X[c['nerve']], Ms)
    d = seg_dist(C, T, E)
    return float(d / MM), 'centre line to pin axis; pin entry %.0f mm from the joint centre, nerve tube radius %.1f mm' % (
        np.linalg.norm(E - T) / MM, rad / MM)


def _path(M, names, Ms, nb=24):
    """Muscle path: centroids of nb slabs of its vertices, slabs fixed by the rest-pose principal axis."""
    U = np.vstack([M.tis[n]['U'] for n in names]); X = np.vstack([M.verts(n, Ms) for n in names])
    a = np.linalg.svd(U - U.mean(0), full_matrices=False)[2][0]; t = (U - U.mean(0)) @ a
    k = np.minimum(((t - t.min()) / (np.ptp(t) + 1e-12) * nb).astype(int), nb - 1)
    return np.array([X[k == b].mean(0) for b in range(nb) if (k == b).any()])


def moment_arm(M, Ms, c):
    """Murray 1995 method (tendon excursion): moment arm = - d(path length) / d(flexion angle in radians) at the
    pose's flexion, from poses 5 deg either side (same forearm rotation). Path = centroids of 24 slabs of the
    muscle along its rest-pose long axis. Flexors +; c['sign'] = -1 for an extensor (reported as a positive size)."""
    fl = c['pose'][0]; ro = ROT[c['pose'][1]]; d = 5.0
    L = lambda f: np.linalg.norm(np.diff(_path(M, MUSCLES[c['muscle']], M.pose(f, ro)), axis=0), axis=1).sum()
    l0, l1 = L(fl - d), L(fl + d)
    ma = -(l1 - l0) / np.radians(2 * d) * c.get('sign', 1)
    return float(ma / MM), 'path %.1f -> %.1f mm from %g to %g deg; muscle %s' % (l0 / MM, l1 / MM, fl - d, fl + d,
                                                                                 ', '.join(MUSCLES[c['muscle']]))


def rh_surface(M, Ms, c):
    """Hackl 2015 Injury, axial view through the radial head joint surface: A1 = nerve in front of the radial head
    (anterior offset minus the head radius on the anteroposterior line), A2 = nerve medial of the head centre."""
    cy = Cyl(M, Ms); top = -M.info['radial_head_level_below_top_mm'] * MM
    C, rad = M.chain(NERVES_X[c['nerve']], Ms)
    h = (C - cy.o) @ cy.r - top
    for i in range(len(C) - 1):
        if h[i] * h[i + 1] <= 0 and h[i] != h[i + 1]:
            P = C[i] + h[i] / (h[i] - h[i + 1]) * (C[i + 1] - C[i]) - cy.o
            V = M.bone('radius', Ms) - cy.o; hv = V @ cy.r - top
            H = V[(hv > 0) & (hv < 3 * MM)]
            ant = H[np.abs(H @ cy.e2) < 2 * MM] @ cy.e1
            v = (P @ cy.e1 - ant.max()) if c['what'] == 'A1' else -(P @ cy.e2)
            return float(v / MM), 'nerve %.1f mm anterior, %.1f mm lateral of the head centre; head front %.1f mm' % (
                P @ cy.e1 / MM, P @ cy.e2 / MM, ant.max() / MM)
    return None, 'nerve does not cross the radial head surface plane'


def nerve_length(M, Ms, c):
    """Path length of the nerve centre line between its points 40 mm above and 40 mm below the flexion axis level
    (chosen in extension, same nerve points in every pose): this pose minus the reference flexion (mm)."""
    def length(Ms_):
        C, _ = M.chain(NERVES_X[c['nerve']], Ms_)
        return C
    C0 = length(M.pose(0, ROT['neutral'])); y = (C0 - M.J) @ M.hum_up
    i0, i1 = np.argmin(np.abs(y - 40 * MM)), np.argmin(np.abs(y + 40 * MM))
    i0, i1 = min(i0, i1), max(i0, i1)
    L = lambda C: np.linalg.norm(np.diff(C[i0:i1 + 1], axis=0), axis=1).sum()
    Cr = length(M.pose(c['ref'], ROT['neutral'])); C = length(Ms)
    return float((L(C) - L(Cr)) / MM), 'path %.1f mm at %d deg, %.1f mm here (%+.0f%%); the model nerve does not slide ' \
        'along its bed (no excursion)' % (L(Cr) / MM, c['ref'], L(C) / MM, 100 * (L(C) / L(Cr) - 1))


FLEX_MEASURES = dict(portal=portal, moment_arm=moment_arm, rh_surface=rh_surface, nerve_length=nerve_length)
