"""Fix C, option A (owner, 2026-12-08): the layers in front of the coronoid. The raw models (data/raw/models_raw,
atlas pose) are taken to the rig REST pose with the weights build_rig.py will use (tools/restmap.py), changed there
against the rest-pose bones (joint closed), and written back to the atlas pose. Model frame, metres. Run after
build_ligaments.py and before build_rig.py. Every step moves towards a target: a second run changes (almost) nothing.
 1. Capsule: the atlas anterior capsule lies inside the brachialis (h -8..41 mm). Its anterior wall is laid back
    onto the bones as a taut sheet (spans the fossae), attached on the coronoid from 2.36 mm below the tip
    (Ablove 2006); above that line it stays LIFT mm off the bone, over the tip.
 2. Brachialis: outside the capsule, and off the ulna less than 10.13 mm below the tip (Ablove 2006).
 3. Median nerve: moved towards the coronoid tip (smooth bump along the nerve) until it is MED_TARGET mm away
    (Hackl 2015, extension) or would touch the brachialis, capsule, a bone, muscle or vessel.
'Below the tip' = straight distance from the coronoid tip line (most anterior ulna point in each sagittal slice)."""
import os, json, time
import numpy as np
from scipy.spatial import cKDTree
import glbio
from restmap import Skin, Frame
from rgeom import unit, MM, SDF, weld, smoothstep, sample_surface
from hfield import Lines, neighbours, membrane, winding, attach_tip, refine, spread, partner
import ecfg

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RAW = os.path.join(ROOT, 'data/raw/models_raw')
CAP, BRA, MED, ANN = 'Articular capsule of elbow joint', 'Brachialis muscle', 'Median nerve', 'Annular ligament of radius'
SRC = dict(
    ablove2006='Ablove RH et al. Clin Orthop Relat Res 2006;449:259-261, PMID 16672900 (abstract): capsule 2.36 +/- '
               '0.39 mm and brachialis 10.13 +/- 1.6 mm below the coronoid tip (histology, 8 elbows)',
    hackl2015='Hackl M et al. Clin Orthop Relat Res 2015;473(11):3627-3634 (owner PDF): median nerve 5.4 mm from '
              'the coronoid tip in extension',
    shimura2016='Shimura H et al. J Shoulder Elbow Surg 2016;25(9):1517-1522 / Nimura A et al. JSES Int 2024 '
                '(PMC11064712): capsule 1.7-2.6 mm thick at the tip (not modelled: atlas capsule kept 0.5 mm)')
CAP_TIP, CAP_SD = 2.36, 0.39          # mm (Ablove)
BRA_TIP = 10.13                       # mm (Ablove)
CLEAR = 0.25                          # mm kept between layers (model choice)
LIFT = 0.9                            # mm extra over the tip, above the attachment line (model choice)
OFF = 1.3                             # mm the brachialis stays off the ulna above BRA_TIP (model choice; the
                                      # atlas brachialis lies 0.4-1.0 mm off the bone where it inserts)
CLEAR_B = 1.5                         # mm between the capsule and the brachialis in the rest pose (14 deg):
                                      # 0.5 + 1.0 for the different skin weights when the elbow straightens
REFINE = (14.0, 0.8)                  # capsule triangles within 14 mm of the tip split to edges <= 0.8 mm
SOFT = ('fascia', 'aponeurosis')
DISK = 1.2                            # mm: bones seen through a 1.2 mm disk (closes the joint space)
MARK = 'fix_coronoid'                 # asset.extras marker in the changed raw GLBs      # thin sheets: not used as obstacles for the nerve
MAXMOVE = 8.0                         # mm, largest capsule move
PRESS = 0.06                          # mm per step pulling the capsule sheet down (spans ~0.5 mm sag over 10 mm)
MED_TARGET = 5.4 * 0.982              # mm, Hackl 5.4 scaled to this arm (TED 62.4 / 63.59, as tools/check.py)
SIGMA = 15.0                          # mm, width of the nerve bump along the nerve


def log(*a):
    print('[fix_coronoid %5.1fs]' % (time.time() - T0), *a, flush=True)


def obstacles(fr, ann):
    """Bones + annular ligament as one mesh seen along d; label per triangle: 0 humerus, 1 ulna, 2 radius, 3 ann."""
    Vs, Fs, lab, o = [], [], [], 0
    for k, (V, F) in enumerate([fr.bones['humerus'], fr.bones['ulna'], fr.bones['radius'], ann]):
        keep = np.all(np.linalg.norm(V[F] - fr.tip, axis=2) < 70 * MM, axis=1)
        Vs.append(V); Fs.append(F[keep] + o); lab.append(np.full(keep.sum(), k)); o += len(V)
    return Lines(np.vstack(Vs), np.vstack(Fs), fr.d), np.concatenate(lab)


def landing(fr, ob, lab, U, r=DISK):
    """-> gap to the structure behind (m, inf if none), its label, landing point, mm below the tip, notch flag.
    Where the line slips through a narrow gap (the bone under a disk of radius r is > 3 mm higher), the
    highest bone under the disk counts (joint space closed)."""
    e1 = ob.E[:, 0]; e2 = ob.E[:, 1]
    best, tri = ob.below(U); hd, td = best.copy(), tri.copy()
    for t in np.linspace(0, 2 * np.pi, 8, endpoint=False):
        h, k = ob.below(U + r * MM * (np.cos(t) * e1 + np.sin(t) * e2))
        m = h > hd; hd[m] = h[m]; td[m] = k[m]
    with np.errstate(invalid='ignore'):
        slip = (hd - best > 3 * MM) | (~np.isfinite(best) & np.isfinite(hd))   # line went through a narrow gap
    best[slip] = hd[slip]; tri[slip] = td[slip]
    gap = np.where(tri >= 0, U @ fr.d - best, np.inf)
    L = U - np.where(np.isfinite(gap), gap, 0)[:, None] * fr.d
    s, notch = fr.below_tip(L)
    return gap, np.where(tri >= 0, lab[np.maximum(tri, 0)], -1), L, s, notch


def capsule(fr, ob, lab, U, F, bra):
    """U, F: welded capsule (rest); bra: brachialis meshes [(V, F)] (rest). -> new U, weight of the change."""
    inside = np.zeros(len(U), bool)
    box = np.vstack([v for v, f in bra]); lo, hi = box.min(0) - 2 * MM, box.max(0) + 2 * MM
    q = np.all((U > lo) & (U < hi), axis=1)
    for v, f in bra:
        inside[q] |= winding(U[q], v, f) > 0.5
    x = U - fr.tip
    front = (np.linalg.norm(x, axis=1) < 14 * MM) & (x @ fr.a > -6 * MM)
    core = inside | front
    dist = cKDTree(U[core]).query(U)[0]
    w = 1 - smoothstep(2 * MM, 10 * MM, dist); R = w > 0
    gap, kind, L, s, notch = landing(fr, ob, lab, U)
    c = np.where(kind == 1, np.where(notch, 1.0, 1 - smoothstep(CAP_TIP - 0.66, CAP_TIP + 0.34, s)),
                 np.where(kind == 2, 1.0, 0.0))                       # radius: keep off the turning radial head
    room = gap - (CLEAR + LIFT * c) * MM
    room[~np.isfinite(gap)] = np.nan
    sdfs = {b: SDF(*fr.bones[b]) for b in ('humerus', 'ulna', 'radius')}
    for b in sdfs:
        room[sdfs[b](U) < 0] = 0                                       # already in a bone (attachment): stays
    pt = partner(U, F, sdfs.values())[0]                               # thin shell: both faces move together
    room = np.fmin(room[pt], room)                                     # (a wrong partner cannot push it in)
    free = R & ~np.isfinite(room)                                      # no bone behind: not moved
    room = np.clip(np.where(np.isfinite(room), room, 0), 0, MAXMOVE * MM)
    pin = ((kind == 1) & ~notch & (s >= CAP_TIP - 0.7) & (s <= 14))[pt]  # attachment on the coronoid: on the bone
    Ri = np.flatnonzero(R); N = neighbours(U[Ri], 2.5 * MM)
    sm = np.zeros(len(U)); sm[Ri] = membrane(room[Ri], N, PRESS * MM, pin[Ri])
    Un = U - (w * sm)[:, None] * fr.d
    us = sdfs['ulna']                              # 2nd pass: wrap the attachment zone onto the nearest bone
    i = us.tree.query(Un)[1]; sd = us(Un)          # (also faces the line along d cannot reach, below the tip)
    sn, notch_n = fr.below_tip(us.P[i])
    kw = np.where(~notch_n & (sn <= 14) & (sd < 3 * MM) & R, smoothstep(CAP_TIP - 0.5, CAP_TIP, sn), 0)
    v = Un - us.P[i]; nv = v / np.maximum(np.linalg.norm(v, axis=1), 1e-9)[:, None]
    disp = np.where((sd > CLEAR * MM)[:, None], us.P[i] + nv * CLEAR * MM - Un, 0) * kw[:, None]
    Un = Un + disp[pt]                                                 # outer face follows its inner partner
    mv = np.linalg.norm(Un - U, axis=1) > 0.1 * MM
    xf_ = U[free] - fr.tip
    info = dict(inside_brachialis_before=int(inside.sum()), region=int(R.sum()), pinned=int((pin & R).sum()),
                no_bone_behind=int(free.sum()),
                no_bone_behind_h_a_m_mm=[[round(float(z.min() / MM)), round(float(z.max() / MM))] for z in
                                         (xf_ @ fr.u, xf_ @ fr.a, xf_ @ fr.m)] if free.any() else None,
                wrapped=int((kw > 0).sum()), moved_vertices=int(mv.sum()),
                move_mm_median=round(float(np.median(np.linalg.norm(Un - U, axis=1)[mv]) / MM), 2),
                move_mm_max=round(float(np.linalg.norm(Un - U, axis=1).max() / MM), 2))
    return Un, w, info


def brachialis(fr, U, F, capV, capF, capw):
    """U: welded brachialis (rest). Outside the laid-down capsule, off the ulna above BRA_TIP."""
    moved = capw[capF].max(1) > 0                                     # capsule triangles that were changed
    top = Lines(capV, capF[moved], fr.d).top(U)
    need = np.clip(top + CLEAR_B * MM - U @ fr.d, 0, 3 * MM)
    p = spread(U, need, 3 * MM)                                       # no step in the muscle surface
    U = U + p[:, None] * fr.d
    moved = p > 0
    sdfs = [SDF(*fr.bones[b]) for b in ('humerus', 'ulna', 'radius')]  # 2nd pass, any direction: points on the
    pt, inner = partner(capV, capF, sdfs)                              # bone side of the capsule go to its front
    T = np.median(np.linalg.norm(capV[~inner] - capV[pt[~inner]], axis=1))
    Pi = capV[inner]; Ni = -glbio.vertex_normals(capV, capF)[inner]; tc = cKDTree(Pi)
    for _ in range(6):
        dist, j = tc.query(U); x = U - Pi[j]; h = np.einsum('ij,ij->i', x, Ni[j])
        side = np.linalg.norm(x - h[:, None] * Ni[j], axis=1)          # beside the capsule edge: not over it
        need = np.where((dist < 4 * MM) & (side < 2 * MM), np.clip(T + CLEAR_B * MM - h, 0, 3 * MM), 0)
        p = spread(U, need, 3 * MM)
        U = U + p[:, None] * Ni[j]; moved |= p > 0
    us = sdfs[1]
    capP = sample_surface(capV, capF, 0.3 * MM)[0]; dcap = cKDTree(capP).query
    vn = glbio.vertex_normals(U, F)                # insertion: deep face onto the ulna from BRA_TIP down, where
    dist, i = us.tree.query(U); s, notch = fr.below_tip(us.P[i])         # the capsule does not cover the bone
    toward = us.P[i] - U
    k = (~notch & (s >= BRA_TIP) & (np.linalg.norm(us.P[i] - fr.tip, axis=1) < 35 * MM) & (dist < 3 * MM)
         & (dcap(U)[0] > 1.0 * MM) & (np.einsum('ij,ij->i', vn, toward) > 0) & (dist > CLEAR * MM))
    U[k] += toward[k] * ((dist[k] - CLEAR * MM) / dist[k])[:, None]; moved |= k
    for _ in range(4):                               # off the ulna (perpendicular) less than BRA_TIP below the tip
        dist, i = us.tree.query(U); s, notch = fr.below_tip(us.P[i])
        off = OFF * MM * np.where(notch, 1.0, 1 - smoothstep(BRA_TIP - 0.5, BRA_TIP + 0.5, s))
        off[np.linalg.norm(us.P[i] - fr.tip, axis=1) > 25 * MM] = 0
        k = dist < off
        U[k] += us.N[i[k]] * (off[k] - dist[k])[:, None]; moved |= k
    info = dict(moved_vertices=int(moved.sum()), pulled_onto_ulna=int(k.sum()))
    return U, info


def median(fr, U, A, obst, soft):
    """U, A: welded nerve tube (rest) and its adjacency; obst: [(name, distance function)] that stop the move
    (brachialis, capsule, bones: signed for closed meshes, unsigned for the thin capsule); soft: other muscles and
    vessels, only reported (the atlas nerve already runs inside some of them, e.g. pronator teres)."""
    deg = np.asarray(A.sum(1)).ravel(); S = U.copy()
    for _ in range(40):                                                # tube -> near its centre line
        S = 0.5 * S + 0.5 * (A @ S) / deg[:, None]
    k = int(np.argmin(np.linalg.norm(S - fr.tip, axis=1))); c = S[k]
    v = unit(fr.tip - c); g = np.exp(-0.5 * (np.linalg.norm(S - c, axis=1) / (SIGMA * MM)) ** 2)
    base = {n: f(U) for n, f in obst}
    d0 = np.linalg.norm(S - fr.tip, axis=1).min() / MM
    best, why = 0.0, 'target reached'
    for A_ in np.arange(0.1, 10.01, 0.1) * MM:
        if np.linalg.norm(S + A_ * g[:, None] * v - fr.tip, axis=1).min() / MM < MED_TARGET:
            break
        Un = U + A_ * g[:, None] * v
        hit = [n for n, f in obst if (f(Un) < np.minimum(CLEAR * MM, base[n]) - 0.05 * MM).any()]
        if hit:
            why = 'stopped at ' + ', '.join(hit); break
        best = A_
    d1 = np.linalg.norm(S + best * g[:, None] * v - fr.tip, axis=1).min() / MM
    Un = U + best * g[:, None] * v; rep = {}
    for n, f in soft:
        a, b = f(U), f(Un)
        a, b = np.where(a < -10 * MM, 0, a), np.where(b < -10 * MM, 0, b)     # far 'inside' = sign error
        if (a < 0).any() or (b < 0).any():
            rep[n] = 'inside %d -> %d vertices, deepest %.1f -> %.1f mm' % ((a < 0).sum(), (b < 0).sum(),
                                                                          -a.min() / MM, -b.min() / MM)
    return Un, dict(shift_mm=round(best / MM, 2), why=why, centre_to_tip_mm=[round(float(d0), 2),
                    round(float(d1), 2)], overlaps_other=rep)


def near(prims, p, r=40 * MM):
    return any((np.linalg.norm(v - p, axis=1) < r).any() for v, f, _ in prims)


def faces(prims, maps):
    return np.vstack([mp[f] for mp, (v, f, _) in zip(maps, prims)])


def main():
    done = [g for g in ('ligaments', 'muscles', 'nerves') if glbio.extras(os.path.join(RAW, g + '.glb')).get(MARK)]
    if done:
        raise SystemExit('fix_coronoid: already applied to %s; run build_models.py and build_ligaments.py first'
                         % ', '.join(done))
    G = {g: glbio.read(os.path.join(RAW, g + '.glb')) for g in ('ligaments', 'muscles', 'nerves', 'vessels',
                                                                 'attachments')}
    sk = Skin(G['attachments']); fr = Frame(sk); tip_atlas = sk.P0['coronoid_tip']
    (v, f, mat), = G['ligaments'][CAP]                                  # finer capsule around the tip
    v, f = refine(v, f, lambda P: np.linalg.norm(P - tip_atlas, axis=1) < REFINE[0] * MM, REFINE[1] * MM)
    n0 = len(G['ligaments'][CAP][0][1]); G['ligaments'][CAP] = [(v, f, mat)]
    rest = {}
    for g, n in (('ligaments', CAP), ('muscles', BRA), ('nerves', MED), ('ligaments', ANN)):
        Y, U, maps, W = sk.forward(g, n, G[g][n]); rest[n] = (U, maps, faces(G[g][n], maps))
    ob, lab = obstacles(fr, rest[ANN][::2])
    cU, cmaps, cF = rest[CAP]; bU, bmaps, bF = rest[BRA]
    bra = [(bU[m], f) for m, (v, f, _) in zip(bmaps, G['muscles'][BRA])]
    capV, capw, ci = capsule(fr, ob, lab, cU, cF, bra)
    ci['triangles'] = [n0, len(cF)]
    log('capsule', ci)
    braU, bi = brachialis(fr, bU, bF, capV, cF, capw)
    bi['capsule_inside_after'] = int(sum((winding(capV, braU[m], f) > 0.5).sum() for m, (v, f, _) in
                                          zip(bmaps, G['muscles'][BRA])))
    log('brachialis', bi)
    capP = sample_surface(capV, cF, 0.3 * MM)[0]; ctree = cKDTree(capP)
    obst = [('capsule', lambda Q: ctree.query(Q)[0]), ('brachialis', SDF(braU, bF))]
    obst += [(b, SDF(*fr.bones[b])) for b in ('humerus', 'ulna', 'radius')]
    soft = []
    for g in ('muscles', 'vessels'):
        for n, prims in G[g].items():
            if n != BRA and near(prims, tip_atlas) and not any(k in n.lower() for k in SOFT):
                U = sk.forward(g, n, prims)[1:3]; soft.append((n, SDF(U[0], faces(prims, U[1]))))
    mU, mmaps, mF = rest[MED]
    medU, mi = median(fr, mU, weld([(v, f) for v, f, _ in G['nerves'][MED]])[2], obst, soft)
    log('median nerve', mi)
    usdf = SDF(*fr.bones['ulna'])
    res = dict(capsule_attached_below_tip_mm=attach(capV, cF, usdf, fr.tip, fr.m),
               brachialis_on_ulna_below_tip_mm=attach(braU, bF, usdf, fr.tip, fr.m), **{'capsule_' + k: v for k, v in
               ci.items()}, **{'brachialis_' + k: v for k, v in bi.items()}, **{'median_' + k: v for k, v in mi.items()})
    log('result (rest pose)', {k: res[k] for k in list(res)[:2]})
    for g, n, U, maps in (('ligaments', CAP, capV, cmaps), ('muscles', BRA, braU, bmaps), ('nerves', MED, medU, mmaps)):
        prims, err = sk.inverse(g, n, G[g][n], [U[m] for m in maps])
        res['back_to_atlas_error_mm_' + g] = round(err / MM, 3)
        path = os.path.join(RAW, g + '.glb')
        if n == CAP:                                                   # new triangles: replace the node
            glbio.append(path, [(n, x, f, m) for x, f, m in prims], ecfg.COLOURS)
        else:
            glbio.set_positions(path, {n: [x for x, f, m in prims]})
        glbio.extras(path, **{MARK: True})
    log('back to atlas, max error mm', {k: v for k, v in res.items() if k.startswith('back')})
    out = dict(_about=__doc__, sources=SRC, constants=dict(cap_tip_mm=CAP_TIP, brachialis_tip_mm=BRA_TIP,
               clear_mm=CLEAR, lift_mm=LIFT, off_mm=OFF, press_mm=PRESS, median_target_mm=round(MED_TARGET, 2),
               sigma_mm=SIGMA), rest_pose=res)
    json.dump(out, open(os.path.join(ROOT, 'data/fix_coronoid.json'), 'w'), indent=1)
    note_structures(len(cF))
    log('wrote models_raw ligaments/muscles/nerves + data/fix_coronoid.json')


def note_structures(cap_tris):
    p = os.path.join(ROOT, 'data/structures.json'); st = json.load(open(p))
    for x in st['structures']:
        if x.get('node') in (CAP, BRA, MED):
            x['fix_c'] = 'tools/fix_coronoid.py (Ablove 2006 / Hackl 2015), see data/fix_coronoid.json'
            x['triangles'] = cap_tris if x['node'] == CAP else x.get('triangles')
    json.dump(st, open(p, 'w'), indent=1)


def attach(V, F, sdf, tip, axis):
    d = attach_tip(V, F, sdf, tip, axis)
    return None if d is None else round(d, 2)


T0 = time.time()
if __name__ == '__main__':
    main()
