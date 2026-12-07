"""Dump every Z-Anatomy object (name, type, system, parents, world box, triangles)
to data/raw/z_objects.tsv so the inventory can be matched without reopening Blender.
Run from repo root:  python3 -I tools/zdump.py   (needs pip install bpy; ~1-2 min)"""
import os, re, sys
import bpy
import numpy as np
from mathutils import Vector

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BLEND = os.path.join(ROOT, 'data/raw/zblend/Z-Anatomy/Startup.blend')
OUT = os.path.join(ROOT, 'data/raw/z_objects.tsv')


def system(o):
    for c in o.users_collection:
        m = re.match(r'^(\d+):', c.name)
        if m:
            return int(m.group(1))
    return 0


def chain(o):
    s = [c.name for c in o.users_collection]
    p = o.parent
    while p:
        s.append(p.name)
        p = p.parent
    return ' > '.join(s)


def box(o):
    bb = [o.matrix_world @ Vector(c) for c in o.bound_box]
    return [min(v[i] for v in bb) for i in range(3)] + [max(v[i] for v in bb) for i in range(3)]


def tris(o, dg, zlo, zhi):
    """Whole-object triangles, triangles with centre inside the crop band,
    and mean edge length (mm) of those cropped triangles."""
    ev = o.evaluated_get(dg)
    try:
        me = ev.to_mesh()
    except RuntimeError:
        return -1, -1, -1
    if me is None:
        return -1, -1, -1
    me.calc_loop_triangles()
    n = len(me.loop_triangles)
    if n == 0:
        ev.to_mesh_clear()
        return 0, 0, 0
    v = np.empty(len(me.vertices) * 3)
    me.vertices.foreach_get('co', v)
    t = np.empty(n * 3, int)
    me.loop_triangles.foreach_get('vertices', t)
    ev.to_mesh_clear()
    m = np.array(o.matrix_world)
    v = v.reshape(-1, 3) @ m[:3, :3].T + m[:3, 3]
    p = v[t.reshape(-1, 3)]
    keep = (p[:, :, 2].mean(1) > zlo) & (p[:, :, 2].mean(1) < zhi)
    k = p[keep]
    e = np.linalg.norm(k - np.roll(k, 1, axis=1), axis=2).mean() * 1000 if len(k) else 0
    return n, int(keep.sum()), e


def main():
    bpy.ops.wm.open_mainfile(filepath=BLEND)
    dg = bpy.context.evaluated_depsgraph_get()
    hb, rb = box(bpy.data.objects['Humerus.r']), box(bpy.data.objects['Radius.r'])
    zhi, zlo = (hb[2] + hb[5]) / 2, (rb[2] + rb[5]) / 2      # mid-humerus, mid-forearm
    print('crop band z %.3f-%.3f m' % (zlo, zhi))
    rows = []
    for o in bpy.data.objects:
        if o.type not in ('MESH', 'CURVE'):
            continue
        b = box(o)
        # triangles only for right-sided or midline objects in the upper limb height band
        near = b[0] < 0.02 and b[5] > 0.75 and b[2] < 1.55
        t, tc, e = tris(o, dg, zlo, zhi) if near else (-2, -2, -2)
        mats = ','.join(m.name for m in getattr(o.data, 'materials', []) if m)
        rows.append([o.name, o.type, str(system(o)), str(t), str(tc), '%.2f' % e] + ['%.4f' % x for x in b] + [mats, chain(o)])
    with open(OUT, 'w') as f:
        f.write('name\ttype\tsys\ttris\ttris_crop\tedge_mm\tx0\ty0\tz0\tx1\ty1\tz1\tmats\tchain\n')
        for r in rows:
            f.write('\t'.join(r) + '\n')
    print(len(rows), 'objects ->', OUT)


main()
