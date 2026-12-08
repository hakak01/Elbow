"""Ligament session accuracy rows for tools/check.py: footprint distances and lengths of the built bands
(data/ligaments.json, rest pose) and the atlas annular ligament, posed with the rig. Model frame, metres."""
import os, json
import numpy as np
from check_geom import ROOT
from rgeom import MM, xf, unit, SDF
from hfield import attach_tip

_LIG = None


def lig():
    global _LIG
    if _LIG is None:
        _LIG = json.load(open(os.path.join(ROOT, 'data/ligaments.json')))
    return _LIG


def _pt(M, Ms, key):
    d = lig()
    if key in d['footprints']:
        f = d['footprints'][key]; return xf(Ms[f['bone']], np.array(f['point']))
    if key in d['landmarks']:
        return xf(Ms[d['landmark_bone'][key]], np.array(d['landmarks'][key]))
    return M.point(key, Ms)


def lig_len(M, Ms, c):
    """Straight distance (mm) between two footprint centres in the pose."""
    return float(np.linalg.norm(_pt(M, Ms, c['from']) - _pt(M, Ms, c['to'])) / MM), ''


def lig_static(M, Ms, c):
    """A distance on one bone, measured when the bands were built (data/ligaments.json measures)."""
    return float(lig()['measures'][c['key']]), ''


def lig_level(M, Ms, c):
    """Height (mm) of a point above (+) or below (-) the radiocapitellar joint line along the humeral shaft,
    in the pose (extension): line = lateral epicondyle level - its measured height above the line."""
    pd = unit(np.array(M.rig['shafts']['humerus_up']))
    le = M.P['lateral_epicondyle'] @ pd / MM - lig()['measures']['lateral_epicondyle_above_rc_line_mm']
    return float(_pt(M, Ms, c['point']) @ pd / MM - le), ''


def annular_level(M, Ms, c):
    """Annular ligament centre (mean of its vertices) above (+) the supinator tubercle along the humeral shaft."""
    pd = unit(np.array(M.rig['shafts']['humerus_up']))
    C = M.verts('Annular ligament of radius', Ms).mean(0)
    return float((C - _pt(M, Ms, 'supinator_tubercle')) @ pd / MM), 'centre = mean of the atlas mesh vertices'


def attach_tip_mm(M, Ms, c):
    """Fix C (Ablove 2006, sagittal sections): straight distance from the coronoid tip to the first part of a tissue
    lying on the ulna (< 0.5 mm), in the sagittal slab through the tip (+/- 2 mm)."""
    us = SDF(M.bone('ulna', Ms), M.bones['ulna'][1])
    t = c.get('touch_mm', 0.5)
    d = attach_tip(M.verts(c['tissue'], Ms), M.tis[c['tissue']]['F'], us, M.point('coronoid_tip', Ms),
                   M.flex_axis, touch=t * MM)
    return d, 'tissue within %.1f mm of the ulna counts as attached' % t


LIG_MEASURES = dict(lig_len=lig_len, lig_static=lig_static, lig_level=lig_level, annular_level=annular_level,
                    attach_tip=attach_tip_mm)
