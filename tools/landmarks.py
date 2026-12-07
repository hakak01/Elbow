"""Bone landmarks (SPEC, Session 2), measured on the FULL bones before the crop.
Input: atlas frame (metres, +z up, +y posterior, right arm lateral = -x). Output data/landmarks.json in the
model frame (x, y, z) = (atlas x, atlas z, -atlas y). Methods: extreme points along bone axes, least-squares
sphere/circle fits to articular surfaces or to exact cross-sections. Run alone (reads data/raw/bones_full.npz):
python3 -I tools/landmarks.py"""
import os, json
import numpy as np

UP, LAT0, ANT0 = np.array([0, 0, 1.]), np.array([-1., 0, 0]), np.array([0, -1., 0])
MM = 0.001


def unit(a):
    return a / np.linalg.norm(a)


def perp(v, a):
    return unit(v - (v @ a) * a)


def pca_axis(P, up=UP):
    c = P.mean(0)
    a = np.linalg.eigh(np.cov((P - c).T))[1][:, -1]
    return c, (a if a @ up > 0 else -a)


def fit_sphere(P):
    A = np.c_[2 * P, np.ones(len(P))]
    s = np.linalg.lstsq(A, (P ** 2).sum(1), rcond=None)[0]
    c = s[:3]
    r = np.sqrt(s[3] + c @ c)
    return c, r, np.abs(np.linalg.norm(P - c, axis=1) - r).mean()


def fit_circle(P, n, robust=False):
    """Circle in the plane normal to n -> centre (3D), radius, mean residual. robust: drop outliers."""
    u = perp(np.array([1., 0, 0]) if abs(n[0]) < .9 else np.array([0, 1., 0]), n)
    v = np.cross(n, u)
    o = P.mean(0)
    q = np.c_[(P - o) @ u, (P - o) @ v]
    keep = np.ones(len(q), bool)
    for _ in range(4 if robust else 1):
        A = np.c_[2 * q[keep], np.ones(keep.sum())]
        s = np.linalg.lstsq(A, (q[keep] ** 2).sum(1), rcond=None)[0]
        c2, r = s[:2], np.sqrt(s[2] + s[:2] @ s[:2])
        res = np.abs(np.linalg.norm(q - c2, axis=1) - r)
        keep = res < max(3 * np.median(res[keep]), 0.3 * MM)
    return o + c2[0] * u + c2[1] * v + n * ((P - o) @ n).mean(), r, res[keep].mean()


def section(V, F, n, h):
    """Exact cross-section: points where triangle edges cross the plane p.n = h."""
    s = V @ n - h
    out = []
    for i, j in ((0, 1), (1, 2), (2, 0)):
        a, b = s[F[:, i]], s[F[:, j]]
        m = a * b < 0
        w = (a[m] / (a[m] - b[m]))[:, None]
        out.append(V[F[m, i]] + w * (V[F[m, j]] - V[F[m, i]]))
    return np.vstack(out)


def profile(P, o, a):
    """Median distance of P from the axis (o, a) in 1 mm bins -> bin centres t, radii r."""
    t = (P - o) @ a
    r = np.linalg.norm((P - o) - np.outer(t, a), axis=1)
    e = np.arange(t.min(), t.max(), MM)
    med = np.array([np.median(r[(t >= x) & (t < x + MM)]) if ((t >= x) & (t < x + MM)).sum() >= 8
                    else np.nan for x in e])
    return e + MM / 2, med, t


def humerus(V, F, cart):
    z = V @ UP
    L = np.ptp(z)
    c, u = pca_axis(V[(z > z.min() + .25 * L) & (z < z.max() - .25 * L)])
    h = (V - c) @ u
    D = V[h < h.min() + 0.07]
    lat = perp(LAT0, u)
    for _ in range(6):                                   # epicondyles: extremes across the shaft
        le, me = D[np.argmax(D @ lat)], D[np.argmin(D @ lat)]
        lat = perp(le - me, u)
    P = V[np.unique(F[cart])]
    P = P[(P - c) @ u < h.min() + 0.06]                  # distal articular surface
    t = (P - (le + me) / 2) @ lat
    q = np.quantile(t, [.3, .7])
    o = fit_sphere(P[t < q[0]])[0]
    a = unit(fit_sphere(P[t > q[1]])[0] - o)             # first axis guess (medial -> lateral)
    for _ in range(3):
        tc, med, t = profile(P, o, a)
        lo, sp = tc[0], tc[-1] - tc[0]
        def low(f0, f1):
            m = (tc > lo + f0 * sp) & (tc < lo + f1 * sp)
            return tc[m][np.nanargmin(med[m])]
        tg, ctg = low(.15, .5), low(.5, .75)             # trochlear groove, capitulotrochlear groove
        cap = fit_sphere(P[t > ctg + MM])
        gro = fit_circle(P[np.abs(t - tg) < 2.5 * MM], a, robust=True)
        o, a = gro[0], unit(cap[0] - gro[0])
    pts = dict(lateral_epicondyle=le, medial_epicondyle=me, capitellum_centre=cap[0],
               trochlea_centre=gro[0])
    info = dict(transepicondylar_mm=np.linalg.norm(le - me) / MM, capitellum_radius_mm=cap[1] / MM,
                capitellum_fit_residual_mm=cap[2] / MM, trochlear_groove_radius_mm=gro[1] / MM,
                trochlear_groove_fit_residual_mm=gro[2] / MM,
                flexion_axis_vs_transepicondylar_deg=np.degrees(np.arccos(abs(a @ unit(le - me)))),
                capitellum_to_trochlea_centre_mm=np.linalg.norm(cap[0] - gro[0]) / MM)
    return pts, info, u


def radius(V, F, cart):
    c, u = pca_axis(V)
    for _ in range(2):                                   # refine the proximal (neck) axis
        top = (V @ u).max()
        secs = []
        for d in np.arange(1, 30, .5) * MM:
            S = section(V, F, u, top - d)
            if len(S) >= 12:
                secs.append((d, *fit_circle(S, u, robust=True)))
        rmax = max(s[2] for s in secs if s[0] < 12 * MM)
        head = [s for s in secs if s[0] < 12 * MM and s[2] >= .97 * rmax]
        hc = np.mean([s[1] for s in head], 0)
        neck = min((s for s in secs if 10 * MM < s[0] < 25 * MM), key=lambda s: s[2])
        u = unit(hc - neck[1])
    shaft = fit_circle(section(V, F, u, top - 45 * MM), u, robust=True)[0]
    ax = unit(neck[1] - shaft)
    d = top - V @ u
    m = (d > neck[0]) & (d < 40 * MM)
    off = (V[m] - shaft) - np.outer((V[m] - shaft) @ ax, ax)
    tub = V[m][np.argmax(np.linalg.norm(off, axis=1))]   # most prominent point below the neck
    cu = pca_axis(V)[1]
    sty = V[np.argmin(V @ cu)]                           # most distal point along the long axis
    Pf = V[np.unique(F[cart])]
    rr = np.linalg.norm((Pf - hc) - np.outer((Pf - hc) @ u, u), axis=1)
    fov = fit_sphere(Pf[((top - Pf @ u) < 5 * MM) & (rr < .7 * rmax)])     # concave dish only
    pts = dict(radial_head_centre=hc, radial_tuberosity=tub, radial_styloid=sty)
    info = dict(radial_head_radius_mm=np.mean([s[2] for s in head]) / MM, radial_head_sections=len(head),
                radial_head_level_below_top_mm=np.mean([s[0] for s in head]) / MM,
                radial_neck_radius_mm=neck[2] / MM, radial_neck_level_below_top_mm=neck[0] / MM,
                radial_fovea_sphere_radius_mm=fov[1] / MM,
                _fovea_c=fov[0],
                radial_length_head_to_styloid_mm=np.linalg.norm(hc - sty) / MM)
    return pts, info


def ulna(V, F, cart):
    c, u = pca_axis(V)
    h = V @ u
    ole = V[np.argmax(h)]
    prox = V[h > h.max() - 40 * MM]
    cor = prox[np.argmax(prox @ perp(ANT0, u))]          # most anterior point of the proximal ulna
    sty = V[np.argmin(h)]
    P = V[np.unique(F[cart])]
    P = P[P @ u < h.min() + 30 * MM]                    # distal articular surface (pole + seat)
    sph = fit_sphere(P)
    pts = dict(ulnar_head_centre=sph[0], coronoid_tip=cor, olecranon_tip=ole, ulnar_styloid=sty)
    info = dict(ulnar_head_sphere_radius_mm=sph[1] / MM, ulnar_head_fit_residual_mm=sph[2] / MM,
                olecranon_to_coronoid_tip_mm=np.linalg.norm(ole - cor) / MM)
    return pts, info


def to_model(p):
    p = np.asarray(p, float)
    return [round(float(p[0]), 5), round(float(p[2]), 5), round(float(-p[1]), 5)]


def compute(full):
    """full: {'humerus'|'radius'|'ulna': (V, F, cartilage-face mask)} in the atlas frame."""
    hp, hi, hu = humerus(*full['humerus'])
    rp, ri = radius(*full['radius'])
    up, ui = ulna(*full['ulna'])
    fc = ri.pop('_fovea_c')
    pts = {**hp, **rp, **up}
    rot = unit(pts['ulnar_head_centre'] - pts['radial_head_centre'])
    info = {**hi, **ri, **ui,
            'radial_head_to_capitellum_centre_mm': np.linalg.norm(pts['radial_head_centre'] -
                                                                  pts['capitellum_centre']) / MM,
            'radial_fovea_centre_to_capitellum_centre_mm': np.linalg.norm(fc - pts['capitellum_centre']) / MM,
            'rotation_axis_vs_humeral_shaft_deg': np.degrees(np.arccos(abs(rot @ hu)))}
    return dict(points=pts, checks={k: (round(v, 2) if isinstance(v, float) else v) for k, v in info.items()})


METHOD = {
    'lateral_epicondyle': 'most lateral point of the distal 70 mm of the humerus, across the shaft axis',
    'medial_epicondyle': 'most medial point of the distal 70 mm of the humerus, across the shaft axis',
    'capitellum_centre': 'least-squares sphere fit to the capitellum articular surface (lateral to the '
                         'capitulotrochlear groove)',
    'trochlea_centre': 'centre of a circle fitted to the trochlear groove (5 mm band at the deepest point), '
                       'in the plane normal to the capitellum-trochlea axis',
    'radial_head_centre': 'centre of circles fitted to exact cross-sections of the radial head at its widest '
                          'level (radius >= 97% of max), perpendicular to the head-neck axis',
    'radial_tuberosity': 'apex: point farthest from the proximal shaft axis between the neck and 40 mm below '
                         'the head',
    'radial_styloid': 'most distal point of the radius along its long (PCA) axis',
    'ulnar_head_centre': 'least-squares sphere fit to the distal ulna articular surface (pole + seat)',
    'coronoid_tip': 'most anterior point of the proximal 40 mm of the ulna (anterior = atlas -y, made '
                    'perpendicular to the ulnar axis)',
    'olecranon_tip': 'most proximal point of the ulna along its long axis',
    'ulnar_styloid': 'most distal point of the ulna along its long axis'}


def write(lm, path, band, about=None, extra=None):
    out = dict(
        _about=about or 'Bone landmarks measured on the full (uncropped) bones: BodyParts3D right humerus/radius/ulna '
               'ICP-fitted to Z-Anatomy, atlas pose. Built by tools/landmarks.py (Session 2).',
        frame='model frame = glTF/three.js: metres, +x towards the patient\'s left, +y up, +z anterior '
              '(= Z-Anatomy x, z, -y). Right arm: lateral is -x.',
        crop_band_model_y=[round(band[0], 4), round(band[1], 4)],
        points={k: to_model(v) for k, v in lm['points'].items()},
        method={k: METHOD[k] for k in lm['points']},
        checks=lm['checks'], **(extra or {}))
    json.dump(out, open(path, 'w'), indent=1)


if __name__ == '__main__':
    ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    d = np.load(os.path.join(ROOT, 'data/raw/bones_full.npz'))
    lm = compute({b: (d[b + '_v'], d[b + '_f'], d[b + '_c']) for b in ('humerus', 'radius', 'ulna')})
    for k, v in lm['points'].items():
        print('%-20s %s mm (atlas)' % (k, np.round(v / MM, 1)))
    print(json.dumps(lm['checks'])[:1500])
