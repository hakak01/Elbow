"""Fix B: flexion corrective shapes (morph targets). Run AFTER build_rig.py (and before the checks):
  python3 -I tools/build_flex.py      (~2 min; numpy, scipy, Node.js npx for meshopt)
For each key flexion (tools/corrective.py KEYS, forearm neutral) the skinned soft tissue gets
 1. a radial push away from the flexion axis in front of the joint (tools/flexfield.py push), with amplitudes
    fitted so the median nerve-coronoid tip and radial nerve-anterior radial head distances change from
    extension as published (TARGETS below), and
 2. a push back out of bone for tissue that skinning drove into bone (flexfield.collide).
The posed displacement is turned into a rest-frame morph target (exact at the key angle; linear blend between).
Writes data/raw/correctives.npz, data/raw/models_flex/*.glb (uncompressed), models/*.glb (morph targets
'flex45' ... 'flex140' on the meshes that change), rig.json 'correctives', data/flex.json (report)."""
import os, sys, json, subprocess, time
import numpy as np
from scipy.spatial import cKDTree
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, 'tools'))
import glbio, glbskin, corrective as CO, flexfield as FF
from check_geom import Model, NERVES
from check import nerve_point
from rgeom import MM, weld

RAW, DATA, MODELS = (os.path.join(ROOT, p) for p in ('data/raw', 'data', 'models'))
GROUPS = ('muscles', 'nerves', 'vessels', 'ligaments')
ITERS = dict(muscles=15, nerves=40, vessels=40, ligaments=15)
ANCHORED = {'Deep branch of radial nerve': 'Radial nerve'}   # keeps its course away from the fork (Hackl 2015 Injury)
ANCHOR_MM = 40.0
GROUP_PUSH = dict(muscles=1.0, nerves=1.0, vessels=1.0, ligaments=0.0)   # capsule/ligaments stay on the bone (only bone
# collision relief): O'Driscoll 1990, capsule least tense at 80 deg = slack in flexion; Miller 1995, nerve-capsule gap opens
FITS = os.path.join(RAW, 'flex_fits.json')                          # pass-1 amplitudes (nerves only); python3 build_flex.py --reuse
UNLU = dict(med=(7.9, 12.9, 16.2), rad=(2.0, 4.8, 2.6))   # Unlu 2006 Tables I-II: full ext, 90 deg, full flexion
TARGETS = {
    'median': dict(nerve='median', target='coronoid_tip', d90=3.7,
                   dff=3.7 * (UNLU['med'][2] - UNLU['med'][0]) / (UNLU['med'][1] - UNLU['med'][0])),
    'radial': dict(nerve='radial', target='radial_head_anterior', d90=3.0,
                   dff=3.0 * (UNLU['rad'][2] - UNLU['rad'][0]) / (UNLU['rad'][1] - UNLU['rad'][0]))}
SOURCES = dict(
    hackl2015='Hackl M et al. Clin Orthop Relat Res 2015;473:3627-34 (owner PDF): extension -> 90 deg, median nerve-'
              'coronoid tip +3.7 mm (5.4 -> 9.1), radial nerve-anterior radial head +3.0 mm (4.7 -> 7.7).',
    unlu2006='Unlu MC et al. J Shoulder Elbow Surg 2006;15:457-62 (owner PDF), distended cadaver elbows, nerve to '
             'portal pin: median-anteromedial 7.9 / 12.9 / 16.2 mm, radial-anterolateral 2.0 / 4.8 / 2.6 mm (full '
             'extension / 90 deg / full flexion). Used only as the ratio of the full-flexion change to the 90 deg '
             'change (median 1.66, radial 0.21), applied to the Hackl 90 deg change.',
    wright1996='Wright TW et al. J Bone Joint Surg Am 1996;78:1897-903 (abstract): the median nerve at the elbow '
               'wrinkles (slack) in flexion: it bows away, it is not stretched across the joint.',
    odriscoll1990='O\'Driscoll SW et al. Arthroscopy 1990;6:100-3 (owner PDF): capsule capacity 23 +/- 4 ml, least '
                  'tension at 80 +/- 8 deg: the anterior capsule is slack in flexion (folds, lies on the bone).')


def log(*a):
    s = ' '.join(str(x) for x in a); print(s); LOG.write(s + '\n'); LOG.flush()


def target_change(t, fl):
    return float(np.interp(fl, [0, 90, 140], [0, t['d90'], t['dff']]))


def bisect(f, hi=14.0, n=10):
    """Smallest a in [0, hi] (mm) with f(a) >= 0 (f increasing); 0 if f(0) >= 0. If the goal cannot be reached
    (another part of the nerve becomes the closest one), the smallest a within 0.3 mm of the best reachable.
    -> (a, free): free = the push does not change the distance at all, so the target does not set a."""
    if f(0) >= 0:
        return 0.0, False
    top = f(hi)
    if top < 0:
        f0 = f
        f = lambda a: f0(a) - (top - 0.3)
        if f(0) >= 0:
            return 0.0, True
    lo = 0.0
    for _ in range(n):
        mid = 0.5 * (lo + hi)
        lo, hi = (lo, mid) if f(mid) >= 0 else (mid, hi)
    return hi, False


def smooth(fits):
    """fits: per key ((a_med, free), (a_lat, free)). An amplitude the target does not set (free) follows the published
    change curve: a(k) = a(r) * change(k) / change(r), r = the nearest earlier key where the target sets it."""
    out = [[a for a, _ in f] for f in fits]
    for side, t in enumerate(('median', 'radial')):
        for ki, f in enumerate(fits):
            r = [j for j in range(ki) if not fits[j][side][1]]
            if f[side][1] and r:
                r = r[-1]
                out[ki][side] = fits[r][side][0] * target_change(TARGETS[t], CO.KEYS[ki]) / target_change(TARGETS[t], CO.KEYS[r])
    return out


def main():
    t0 = time.time()
    M = Model(groups=GROUPS)
    for T in M.tis.values():
        T['D'] = None                                                   # build from the plain skin
    spec = json.load(open(os.path.join(DATA, 'checks.json')))
    sc = M.info['transepicondylar_mm'] / spec['scales']['ted']['value']
    B = FF.Bones(M)
    SCALE = {n: FF.anchor_fade(M.tis[n]['U'], M.tis[a]['U'], 0, ANCHOR_MM) for n, a in ANCHORED.items()}
    rig = M.rig
    Ms0 = M.pose(rig['flexion']['rest_deg'], rig['rotation']['rest_deg'], False)     # identity (stored shape)
    d0 = {n: B.dist(M.verts(n, Ms0), Ms0)[0] for n in M.tis}
    meas = lambda k, Ms: nerve_point(M, Ms, TARGETS[k])[0] / sc
    base = {k: meas(k, M.pose(0, 0, False)) for k in TARGETS}
    log('extension (0 deg) baseline: ' + ', '.join('%s %.2f mm' % kv for kv in base.items()))
    nerves = sorted(set(NERVES['median'] + NERVES['radial']))              # the fitted nerves
    rest_D = {n: np.zeros((len(CO.KEYS), len(T['U']), 3)) for n, T in M.tis.items()}
    report, fits = [], []
    reuse = '--reuse' in sys.argv and os.path.exists(FITS)
    if reuse:
        fits = [tuple(tuple(x) for x in f) for f in json.load(open(FITS))]; amps = smooth(fits)
        log('reusing pass-1 amplitudes from', FITS)
    for npass in ((2,) if reuse else (1, 2)):
      for ki, key in enumerate(CO.KEYS):
        for T in M.tis.values():
            T.pop('E', None)                                            # plain skin at every key
        Ms = M.pose(key, 0, False)
        X0 = {n: M.verts(n, Ms) for n in M.tis}
        DB = {n: B.dist(X0[n], Ms) for n in M.tis}

        def apply(am, al, objs, rounds=1):
            for n in objs:
                T = M.tis[n]
                E = FF.push(M, Ms, X0[n], DB[n][0], am, al, FF.BONE_FADE[T['group']], DB[n][1], T['A'], SCALE.get(n, 1.0) * GROUP_PUSH[T['group']])
                for _ in range(rounds):
                    d, nr = B.dist(X0[n] + E, Ms)
                    E = E + FF.collide(X0[n] + E, np.minimum(d0[n], FF.CLEAR * MM) - d, nr, T['A'], ITERS[T['group']])
                T['E'] = E
        before = {k: meas(k, Ms) for k in TARGETS}
        goal = {k: base[k] + target_change(TARGETS[k], key) for k in TARGETS}
        fit_m = lambda al: bisect(lambda a: (apply(a, al, nerves, 2), meas('median', Ms) - goal['median'])[1])
        fit_l = lambda am: bisect(lambda a: (apply(am, a, nerves, 2), meas('radial', Ms) - goal['radial'])[1])
        if npass == 1:                                                  # pass 1: fit both amplitudes
            (am, fm), (al, fl) = (0.0, False), (0.0, False)
            for _ in range(2):
                am, fm = fit_m(al)
                al, fl = fit_l(am)
            fits.append(((am, fm), (al, fl)))
            log('fit %3d: A_med %.2f%s A_lat %.2f%s' % (key, am, ' (free)' * fm, al, ' (free)' * fl))
            if ki == len(CO.KEYS) - 1:
                amps = smooth(fits); json.dump(fits, open(FITS, 'w'))
            continue
        (am, fm), (al, fl) = fits[ki]                                   # pass 2: smoothed free amplitudes
        if fl and not fm:
            am = fit_m(amps[ki][1])[0]
        am, al = (amps[ki][0] if fm else am), amps[ki][1]
        apply(am, al, list(M.tis), rounds=2)
        after = {k: meas(k, Ms) for k in TARGETS}
        moved, inside = 0, 0
        for n, T in M.tis.items():
            E = T.pop('E')
            rest_D[n][ki] = FF.to_rest(Ms, M.jn, T['W'], E)
            moved += int((np.linalg.norm(E, axis=1) > 0.1 * MM).sum())
            d, _ = B.dist(X0[n] + E, Ms)
            inside += int(((d < -1 * MM) & (d < d0[n] - 1 * MM)).sum())
        row = dict(flexion=key, amplitude_mm=dict(medial=round(am, 2), lateral=round(al, 2)),
                   amplitude_set_by=dict(medial='follows the change curve' if fm else 'target',
                                         lateral='follows the change curve' if fl else 'target'),
                   **{k: dict(goal=round(goal[k], 2), skin_only=round(before[k], 2), corrected=round(after[k], 2))
                      for k in TARGETS}, vertices_moved=moved, vertices_still_in_bone_1mm=inside)
        report.append(row)
        log('flex %3d: A_med %.1f A_lat %.1f mm | median %.1f -> %.1f (goal %.1f) | radial %.1f -> %.1f (goal %.1f) | '
            'moved %d, still >1 mm in bone %d (%.0f s)' % (key, am, al, before['median'], after['median'],
            goal['median'], before['radial'], after['radial'], goal['radial'], moved, inside, time.time() - t0))
    save(M, rest_D, report, base)
    log('done %.0f s' % (time.time() - t0))


def save(M, rest_D, report, base):
    t = np.load(os.path.join(RAW, 'rig_rest.npz')); names = list(t['names'])
    out, per_node = {}, {}
    for n, D in rest_D.items():
        if np.abs(D).max() < 0.01 * MM:
            continue
        i = names.index(n); idx = M.tis[n]['rest_idx']
        assert len(np.unique(idx)) == len(idx), n                       # no two vertices share a rest vertex
        Ur = t['U%d' % i]; Dr = np.zeros((len(CO.KEYS), len(Ur), 3)); Dr[:, idx] = D
        miss = np.setdiff1d(np.arange(len(Ur)), idx)                    # a few unused rest vertices: nearest one
        if len(miss):
            Dr[:, miss] = D[:, cKDTree(M.tis[n]['U']).query(Ur[miss])[1]]
        out['D%d' % i] = Dr.astype(np.float32); per_node[n] = (i, Dr)
    np.savez_compressed(CO.PATH, **out)
    os.makedirs(os.path.join(RAW, 'models_flex'), exist_ok=True)
    for g in GROUPS:
        src = os.path.join(RAW, 'models_rig', g + '.glb'); tg = {}
        for node, prims in glbio.read(src).items():
            if node not in per_node:
                continue
            i, Dr = per_node[node]
            U, maps, _ = weld([(v, f) for v, f, m in prims])
            k = cKDTree(t['U%d' % i]).query(U)[1]
            tg[node] = [[Dr[j][k[mp]] for j in range(len(CO.KEYS))] for mp in maps]
        raw = os.path.join(RAW, 'models_flex', g + '.glb'); dst = os.path.join(MODELS, g + '.glb')
        glbskin.add_targets(src, raw, CO.NAMES, tg)
        subprocess.run('npx -y -q @gltf-transform/cli meshopt "%s" "%s" --level medium' % (raw, dst),
                       shell=True, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        log('%-10s morph targets on %3d objects -> %s (%.2f MB)' % (g, len(tg), dst, os.path.getsize(dst) / 1e6))
    rig = json.load(open(os.path.join(DATA, 'rig.json')))
    rig['correctives'] = dict(
        names=CO.NAMES, keys_deg=CO.KEYS, rest_deg=rig['flexion']['rest_deg'],
        about='Fix B corrective shapes (tools/build_flex.py): glTF morph targets, relative rest-frame positions, '
              'applied before skinning. Influence of key k at flexion f = hat function over the nodes [rest_deg] + '
              'keys_deg (0 at or below rest_deg, linear between neighbours, key 140 = 1 at 140); same at every '
              'forearm rotation (tools/corrective.py influences()).')
    json.dump(rig, open(os.path.join(DATA, 'rig.json'), 'w'), indent=1)
    json.dump(dict(_about='Fix B report (tools/build_flex.py). Distances in mm, check units (x size factor as '
                          'tools/check.py), forearm neutral.', extension_baseline={k: round(v, 2) for k, v in base.items()},
                   targets=TARGETS, sources=SOURCES, keys=report,
                   amplitude_rule='Amplitudes are fitted to the targets at each key (pass 1). Where a bigger push does '
                                  'not change the measured distance at all (another part of the nerve, near the bone, '
                                  'stays closest), the amplitude is not set by the target ("follows the change curve"): '
                                  'a(k) = a(r) * change(k) / change(r), r = the nearest earlier key set by its target; '
                                  'then the other side is refitted (pass 2).',
                   anchored={k: dict(follows=v, fades_to_zero_mm=ANCHOR_MM) for k, v in ANCHORED.items()},
                   group_push=GROUP_PUSH,
                   direction='nearest bone surface normal (smoothed over the mesh), mixed with away-from-axis on the medial side: dir_mix medial/lateral = %s (fitted to Miller 1995 median-capsule)' % (FF.DIR_MIX,),
                   field=dict(r_full_mm=FF.R_FULL, r_zero_mm=FF.R_ZERO, side_full_mm=FF.S_FULL, side_zero_mm=FF.S_ZERO,
                              phi_fade_deg=FF.PHI_FADE, bone_fade_mm=FF.BONE_FADE, med_lat_blend_mm=FF.MED_LAT,
                              clearance_mm=FF.CLEAR)),
              open(os.path.join(DATA, 'flex.json'), 'w'), indent=1)


LOG = open(os.path.join(RAW, 'flex_log.txt'), 'w')
if __name__ == '__main__':
    main()
