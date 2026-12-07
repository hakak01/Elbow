"""Session 3 skin weights. Bones: 0 humerus (fixed), 1 ulna, 2 radius. Rules (SPEC 'Joint rig'):
- bones rigid; muscle footprints rigid to their nearest bone
- muscles: blended along their length from the origin bone(s) to the insertion bone; the switch is where the
  elbow lies between origin and insertion (method of Shoul3er-vr rig_weights.muscle). Muscles going on to the
  hand ('fore') follow the nearest forearm bone at their distal end. Supinator rides with the radius.
- ligaments / capsule: bands between the two bones they join (capsule, RCL -> annular lig. = ulna)
- nerves, vessels, fascia: humerus above a switch level (height along the humeral shaft from the elbow
  centre), nearest forearm bone below it. Median and radial n. stay with the humerus at joint level; ulnar n.
  stays with the medial epicondyle through the cubital tunnel. PIN (deep branch + Z-Anatomy PIN object) turns
  part of the way with the radius: 30% at the radial head, 100% from 120 mm below (owner, Session 4: fitted to
  the accuracy checks Kamineni 2017 and Arrigoni 2019; the SPEC first said 'with the radius').
Weights are computed with the bones and tissues in the Session 2 (atlas) position."""
import re
import numpy as np
from scipy.spatial import cKDTree
from rgeom import MM, sample_surface, weld, smooth, smoothstep

H, U, R = 0, 1, 2
INS = {'Long head of biceps brachii': R, 'Short head of biceps brachii': R, 'Brachialis muscle': U,
       'Lateral head of triceps brachii': U, 'Medial head of triceps brachii': U, 'Long head of triceps brachii': U,
       'Anconeus muscle': U, 'Brachioradialis muscle': R, 'Supinator': R,
       'Superficial head of pronator teres': R, 'Deep head of pronator teres': R}       # others: 'fore' (hand)
ORIG = {'Flexor digitorum profundus': U, 'Deep head of pronator teres': U}         # no footprint in the atlas
CE, CF = 'Common extensor tendon (origin)', 'Common flexor tendon (origin)'
FOOT = {'Long head of biceps brachii': ['Biceps brachii muscle (insertion)'],
        'Short head of biceps brachii': ['Biceps brachii muscle (insertion)'],
        'Brachialis muscle': ['Brachialis muscle (origin)', 'Brachialis muscle (insertion)'],
        'Lateral head of triceps brachii': ['Lateral head of triceps brachii (origin)', 'Triceps brachii muscle (insertion)'],
        'Medial head of triceps brachii': ['Medial head of triceps brachii (origin)', 'Triceps brachii muscle (insertion)'],
        'Long head of triceps brachii': ['Triceps brachii muscle (insertion)'],
        'Anconeus muscle': ['Anconeus muscle (origin)', 'Anconeus muscle (insertion)'],
        'Brachioradialis muscle': ['Brachioradialis muscle (origin)'],
        'Extensor carpi radialis longus': ['Extensor carpi radialis longus (origin)'],
        'Extensor carpi radialis brevis': [CE], 'Extensor digitorum': [CE], 'Extensor digiti minimi': [CE],
        'Humeral head of extensor carpi ulnaris': [CE], 'Ulnar head of extensor carpi ulnaris': ['Extensor carpi ulnaris (origin)'],
        'Supinator': ['Supinator (origin)', 'Supinator (insertion)'],
        'Superficial head of pronator teres': ['Pronator teres (origin)', 'Pronator teres (insertion)'],
        'Deep head of pronator teres': ['Pronator teres (insertion)'],
        'Flexor carpi radialis': [CF], 'Palmaris longus muscle': [CF], 'Humeral head of flexor carpi ulnaris': [CF],
        'Humero-ulnar head of flexor digitorum superficialis': [CF],
        'Radial head of flexor digitorum superficialis': ['Flexor digitorum superficialis (origin)'],
        'Ulnar head of flexor carpi ulnaris': ['Ulnar head of flexor carpi ulnaris (origin)'],
        'Flexor pollicis longus': ['Flexor pollicis longus (origin)', 'Flexor pollicis longus (origin 1)'],
        'Abductor pollicis longus': ['Abductor pollicis longus (origin)'],
        'Extensor pollicis longus': ['Extensor pollicis longus (origin)']}
RIGID = {'Medial intermuscular septum of arm': H, 'Lateral intermuscular septum of arm': H,
         'Bicipitoradial bursa': R,
         'Annular ligament of radius': U}
BAND = {'Articular capsule of elbow joint': (H, U), 'Subtendinous bursa of triceps brachii muscle': (H, U), 'Radial collateral ligament': (H, U),
        'Ulnar collateral ligament': (H, U), 'Quadrate ligament': (U, R),
        'Anterior bundle of ulnar collateral ligament': (H, U), 'Posterior bundle of ulnar collateral ligament': (H, U),
        'Lateral ulnar collateral ligament': (H, U),
        'Interosseous membrane of forearm': (U, R), 'Oblique cord': (U, R)}
# nerves/vessels: (switch height mm below the elbow centre, half band mm, forearm bone or None = nearest)
# (switch mm below the elbow centre, half band mm, bone below (None = nearest forearm bone), bone above = humerus)
# Radial and median n. lie ~20 mm in front of the flexion axis, where the radial head / coronoid swing in
# flexion: below the joint they follow the ULNA (flexion only), so forearm rotation does not move them at joint
# level (SPEC check 3). The radial n. ends where its 2 branches start (16 mm below the centre): the branches go
# on from the ulna to the radius at the supinator (PIN = radius).
LEVEL = {'Median nerve': (-5, 12, U), 'Ulnar nerve': (-20, 10, U), 'Radial nerve': (0, 12, U),
         'Superficial branch of radial nerve': (-28, 12, R, U)}
# PIN: share of the forearm rotation = L0 + (1 - L0) * smoothstep(H0, H1, h), h = mm along the rotation axis below
# the radial head centre (weights ulna 1 - share, radius share -> the rot1..5 twist joints turn it part way).
# Fix E (owner, Session 4 follow-up 3): H1 120 -> 400 mm, so the PIN turns only ~30-35% with the radius through
# the supinator (35% at 70 mm). Fits Calfee 2011 + Kamineni 2017 better (checks 22 -> 25 PASS).
PIN_RAMP = dict(names=('Deep branch of radial nerve', 'Posterior interosseous nerve of forearm'), L0=0.3, H0=10, H1=400)
DEFAULT_LEVEL = (0, 12, None)
SIGMA = 6 * MM


def base(name):
    return re.sub(r'\.\d{3}$', '', name)


class Field:
    def __init__(self, bones):                       # [(V, F)] for H, U, R
        self.trees = [cKDTree(sample_surface(v, f, 1.0 * MM)[0]) for v, f in bones]

    def dists(self, P):
        return np.stack([t.query(P)[0] for t in self.trees], 1)

    def fore(self, P):
        """Soft weights between ulna and radius (columns H, U, R; H = 0)."""
        D = self.dists(P)[:, 1:]; W = np.exp(-(D - D.min(1, keepdims=True)) / SIGMA)
        return np.c_[np.zeros(len(P)), W / W.sum(1, keepdims=True)]


def onehot(n, b):
    W = np.zeros((n, 3)); W[:, b] = 1; return W


def level_weights(field, U_, J, up, lev):
    sw, hb, fb = lev[:3]
    above = lev[3] if len(lev) > 3 else H
    h = (U_ - J) @ up / MM
    s = 1 - smoothstep(sw - hb, sw + hb, h)[:, None]                  # 1 below the switch level
    if fb is None:                       # nearest forearm bone; near the joint the radial head only spins in
        Wf = field.fore(U_)              # place, so the radius share grows from 15 to 50 mm below the centre
        k = smoothstep(15, 50, -h)
        Wf[:, U] += Wf[:, R] * (1 - k); Wf[:, R] *= k
    else:
        Wf = onehot(len(U_), fb)
    return (1 - s) * onehot(len(U_), above) + s * Wf


def band(field, U_, pair):
    D = field.dists(U_)
    a, b = pair
    db = D[:, b] if pair != (H, U) else np.minimum(D[:, U], D[:, R])    # capsule/RCL: forearm side = ulna
    t = smoothstep(0, 1, D[:, a] / np.maximum(D[:, a] + db, 1e-9))
    W = np.zeros((len(U_), 3)); W[:, a] = 1 - t; W[:, b] += t
    return W


def muscle(field, U_, name, feet, J, top_y):
    """feet: {footprint name: points}. Returns weights and a short description."""
    O, Ol, I, Il = [], [], [], []
    for fn in FOOT.get(name, []):
        P = feet.get(fn)
        if P is None:
            continue
        b = int(field.dists(P).mean(0).argmin())
        (O if '(origin' in fn else I).append(P); (Ol if '(origin' in fn else Il).append(np.full(len(P), b))
    y = U_[:, 1]; n5 = max(len(U_) // 20, 5)
    if U_[:, 1].max() > top_y - 1 * MM:                               # cut at the top of the crop: humerus side
        P = U_[y > top_y - 3 * MM]; O.append(P); Ol.append(np.full(len(P), H))
    if not O:
        P = U_[np.argsort(-y)[:n5]]; O.append(P); Ol.append(np.full(len(P), ORIG.get(name, H)))
    ins = INS.get(name, 'fore')
    if ins == 'fore' or not I:
        P = U_[np.argsort(y)[:n5]]; I = [P]; Il = [np.full(len(P), -1 if ins == 'fore' else ins)]
    O, Ol, I, Il = np.vstack(O), np.concatenate(Ol), np.vstack(I), np.concatenate(Il)
    to, ti = cKDTree(O), cKDTree(I)
    do, io = to.query(U_); di, ii = ti.query(U_)
    t = do / np.maximum(do + di, 1e-9)
    Wo = np.eye(3)[Ol[io]]
    Wi = np.where((Il[ii] < 0)[:, None], field.fore(U_), np.eye(3)[np.maximum(Il[ii], 0)])
    if name == 'Supinator':                                            # rides with the radius (SPEC)
        s = smoothstep(2 * MM, 10 * MM, do)[:, None]
        return (1 - s) * Wo + s * onehot(len(U_), R), 'origin footprints -> radius within 10 mm'
    crosses = (Ol == H).any()
    if crosses:
        dj, dk = to.query(J)[0], ti.query(J)[0]
        tj, hw = float(np.clip(dj / (dj + dk), 0.12, 0.88)), 0.2
    else:
        tj, hw = 0.5, 0.35
    s = smoothstep(tj - hw, tj + hw, t)[:, None]
    lab = lambda L: '+'.join(sorted({'humerus ulna radius'.split()[k] if k >= 0 else 'forearm' for k in set(L.tolist())}))
    return (1 - s) * Wo + s * Wi, '%s -> %s, switch at %.2f' % (lab(Ol), lab(Il), tj)


def pin_ramp(U_, rax):
    h = (U_ - rax[0]) @ rax[1] / MM
    lam = PIN_RAMP['L0'] + (1 - PIN_RAMP['L0']) * smoothstep(PIN_RAMP['H0'], PIN_RAMP['H1'], h)
    W = np.zeros((len(U_), 3)); W[:, U] = 1 - lam; W[:, R] = lam
    return W


def compute(data, bones_old, J, up, top_y, rax):
    """data: {group: {node: [(V, F, mat)]}} (atlas position); rax = (radial head centre, unit rotation axis
    pointing distal), atlas position. -> {node: dict(U, maps, W, group, rule)}"""
    field = Field(bones_old)
    feet = {base(k): np.vstack([p[0] for p in v]) for k, v in data.get('attachments', {}).items()}
    out = {}
    for g, nodes in data.items():
        for node, prims in nodes.items():
            name = base(node)
            U_, maps, A = weld([(v, f) for v, f, _ in prims])
            if g == 'bones':
                b = {'Humerus': H, 'Ulna': U, 'Radius': R}[name]; W, rule = onehot(len(U_), b), 'rigid'
            elif g == 'attachments':
                b = int(field.dists(U_).mean(0).argmin()); W, rule = onehot(len(U_), b), 'rigid (nearest bone)'
            elif name in PIN_RAMP['names']:
                W = pin_ramp(U_, rax)
                rule = 'turns with the radius %d%% at the radial head -> 100%% from %d mm below' % (
                    100 * PIN_RAMP['L0'], PIN_RAMP['H1'])
            elif name in RIGID:
                W, rule = onehot(len(U_), RIGID[name]), 'rigid'
            elif name in BAND:
                W, rule = smooth(band(field, U_, BAND[name]) + 1e-9, A, 3), 'band between 2 bones'
            elif g == 'muscles' and name in FOOT or name in ORIG:
                W, rule = muscle(field, U_, name, feet, J, top_y)
                W = smooth(np.clip(W, 0, 1) + 1e-9, A, 4)
            else:
                lev = LEVEL.get(name, DEFAULT_LEVEL)
                W = smooth(level_weights(field, U_, J, up, lev) + 1e-9, A, 3)
                nm = {None: 'nearest forearm bone', H: 'humerus', U: 'ulna', R: 'radius'}
                rule = '%s above %d mm, %s below' % (nm[lev[3] if len(lev) > 3 else H], lev[0], nm[lev[2]])
            W[W < 1e-4] = 0
            out[node] = dict(U=U_, maps=maps, W=W / W.sum(1, keepdims=True), group=g, rule=rule, name=name)
    return out
