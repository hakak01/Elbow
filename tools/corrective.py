"""Fix B corrective shapes (morph targets) shared by the build, the checks and (same maths) src/rig.js.
Each key flexion angle k has one rest-frame displacement per soft-tissue vertex, made by tools/build_flex.py so
that skinning (rig_axes.skin) of U + D_k gives the corrected shape exactly at that angle (forearm neutral).
Between keys the shapes are blended linearly: influence of key k = 'hat' function over the nodes
[rest flexion, key 1, key 2, ...]; at or below the rest flexion all influences are 0 (the stored shape).
Stored in data/raw/correctives.npz (rig_rest.npz object order) and as glTF morph targets named 'flex<deg>'."""
import os
import numpy as np

KEYS = [45, 90, 115, 140]                     # deg; 140 = full flexion (SPEC)
NAMES = ['flex%d' % k for k in KEYS]
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PATH = os.path.join(ROOT, 'data/raw/correctives.npz')


def influences(rest_deg, flex, keys=KEYS):
    """(len(keys),) morph weights at absolute flexion `flex` (deg)."""
    nodes = [rest_deg] + list(keys)
    w = np.zeros(len(keys))
    if flex <= nodes[0]:
        return w
    if flex >= nodes[-1]:
        w[-1] = 1.0
        return w
    i = int(np.searchsorted(nodes, flex) - 1)              # nodes[i] < flex <= nodes[i+1]
    t = (flex - nodes[i]) / (nodes[i + 1] - nodes[i])
    if i > 0:
        w[i - 1] = 1 - t
    w[i] = t
    return w


def load(path=PATH):
    """-> {object index in rig_rest.npz: (K, n, 3) rest-frame deltas} (empty when not built)."""
    if not os.path.exists(path):
        return {}
    d = np.load(path)
    return {int(k[1:]): d[k] for k in d.files if k.startswith('D')}


def rest(U, D, w):
    """Rest positions with the corrective shapes blended in (D: (K, n, 3) or None)."""
    if D is None or not np.any(w):
        return U
    return U + np.tensordot(w, D, axes=1)
