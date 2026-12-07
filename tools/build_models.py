"""Session 2: models/*.glb + data/landmarks.json + data/structures.json from Z-Anatomy + BodyParts3D.
Run from the repo root:  python3 -I tools/build_models.py   (~2-3 min; needs bpy, scipy, Node.js/npx)
Steps: extract right-arm structures -> swap the 3 bones for BodyParts3D (ICP fit) -> landmarks on the
full bones -> crop to mid-humerus..mid-radius (flat caps) -> smooth coarse meshes -> export per group."""
import os, re, sys, json, subprocess
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, 'tools'))
import bpy
import numpy as np
import ecfg, boneswap, subdiv, crop, landmarks, structures

BLEND = os.path.join(ROOT, 'data/raw/zblend/Z-Anatomy/Startup.blend')
STL = os.path.join(ROOT, 'data/raw/bp3d/assets/BodyParts3D_data/stl')
RAW = os.path.join(ROOT, 'data/raw')
MODELS = os.path.join(ROOT, 'models')
BONES = {'Humerus.r': 'FMA23130', 'Radius.r': 'FMA23464', 'Ulna.r': 'FMA23467'}
MAX_ERR = 1.5            # mm: keep the atlas bone if the BodyParts3D fit is worse (owner, Session 2)
log_f = open(os.path.join(RAW, 'build_log.txt'), 'w')


def log(*a):
    print(*a, file=log_f, flush=True)


def system(o):
    for c in o.users_collection:
        m = re.match(r'^(\d+):', c.name)
        if m:
            return int(m.group(1))
    return 0


def box(o):
    from mathutils import Vector
    bb = [o.matrix_world @ Vector(c) for c in o.bound_box]
    return [min(v[i] for v in bb) for i in range(3)] + [max(v[i] for v in bb) for i in range(3)]


def mesh_arrays(me):
    v = np.empty(len(me.vertices) * 3)
    me.vertices.foreach_get('co', v)
    me.calc_loop_triangles()
    t = np.empty(len(me.loop_triangles) * 3, int)
    me.loop_triangles.foreach_get('vertices', t)
    p = np.empty(len(me.loop_triangles), int)
    me.loop_triangles.foreach_get('polygon_index', p)
    mi = np.empty(len(me.polygons), int)
    me.polygons.foreach_get('material_index', mi)
    return v.reshape(-1, 3), t.reshape(-1, 3), mi[p]


def set_geometry(me, v, f, mat):
    me.clear_geometry()
    me.from_pydata(np.asarray(v).tolist(), [], np.asarray(f).tolist())
    me.update()
    me.polygons.foreach_set('material_index', np.asarray(mat, np.int32))


def extract():
    bpy.ops.wm.open_mainfile(filepath=BLEND)
    hb, rb = box(bpy.data.objects['Humerus.r']), box(bpy.data.objects['Radius.r'])
    band = ((rb[2] + rb[5]) / 2, (hb[2] + hb[5]) / 2)        # mid-radius .. mid-humerus (as Session 1)
    dg = bpy.context.evaluated_depsgraph_get()
    items = []
    for o in list(bpy.data.objects):
        if o.type not in ('MESH', 'CURVE'):
            continue
        c = ecfg.classify(o.name, system(o))
        if not c:
            continue
        b = box(o)
        if b[5] < band[0] or b[2] > band[1]:
            continue
        if c[0] == 'attachments' and (b[0] + b[3]) / 2 > ecfg.LIMB_X:
            continue
        me = bpy.data.meshes.new_from_object(o.evaluated_get(dg), depsgraph=dg)
        if len(me.polygons) == 0:
            log('skip (no faces):', o.name)
            continue
        me.transform(o.matrix_world)
        mats = [s.material.name if s.material else '' for s in o.material_slots] or ['']
        items.append(dict(src=o.name, name=ecfg.clean_name(o.name), group=c[0], spec=c[1], me=me,
                          mats=mats, kind=o.type.lower(), source='Z-Anatomy'))
    for o in list(bpy.data.objects):                     # free the clean names for the export objects
        o.name = 'Z_' + o.name
    log('band z %.4f-%.4f m, %d objects' % (band[0], band[1], len(items)))
    return items, band


def swap_bones(items):
    bones = {it['src']: it for it in items if it['src'] in BONES}
    z = {k: mesh_arrays(it['me']) for k, it in bones.items()}
    bp = {k: boneswap.load_stl(os.path.join(STL, BONES[k] + '.stl')) for k in bones}
    s, R, t = boneswap.umeyama(np.array([bp[k][0].mean(0) for k in bones]),
                               np.array([z[k][0].mean(0) for k in bones]))
    log('global fit (3 centroids): scale %.6f' % s)
    full = {}
    for k, it in bones.items():
        zv, zf, zm = z[k]
        nv, nf, mat, mean, mx = boneswap.swap_bone(zv, zf, zm, bp[k][0] * s @ R.T + t, bp[k][1])
        ok = mean <= MAX_ERR
        log('%-10s BP3D %s: mean %.2f mm, max %.2f mm, tris %d -> %d, %s' % (
            k, BONES[k], mean, mx, len(zf), len(nf), 'SWAPPED' if ok else 'kept atlas'))
        it['fit'] = dict(mean_mm=round(mean, 2), max_mm=round(mx, 2), bp3d=BONES[k])
        if ok:
            set_geometry(it['me'], nv, nf, mat)
            it['source'] = 'BodyParts3D %s, ICP-fitted to Z-Anatomy' % BONES[k]
        v, f, m = mesh_arrays(it['me'])
        cart = np.array([('artilage' in it['mats'][i]) if i < len(it['mats']) else False for i in m])
        full[k.split('.')[0].lower()] = (v, f, cart)
    np.savez(os.path.join(RAW, 'bones_full.npz'), **{
        '%s_%s' % (b, n): a for b, (v, f, c) in full.items() for n, a in (('v', v), ('f', f), ('c', c))})
    return full


def std_materials():
    out = {}
    for name, hexc in ecfg.COLOURS.items():
        m = bpy.data.materials.new(name)
        m.use_nodes = True
        rgb = [int(hexc[i:i + 2], 16) / 255 for i in (1, 3, 5)]
        lin = [c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4 for c in rgb]
        bsdf = m.node_tree.nodes.get('Principled BSDF')
        bsdf.inputs['Base Color'].default_value = lin + [1]
        bsdf.inputs['Roughness'].default_value = 0.65
        bsdf.inputs['Metallic'].default_value = 0
        out[name] = m
    return out


def assign_materials(it, mats):
    me = it['me']
    std = [ecfg.material(it['group'], m, it['src']) for m in it['mats']]
    uniq = list(dict.fromkeys(std))
    mi = np.empty(len(me.polygons), np.int32)
    me.polygons.foreach_get('material_index', mi)
    remap = np.array([uniq.index(s) for s in std])
    me.materials.clear()
    for s in uniq:
        me.materials.append(mats[s])
    me.polygons.foreach_set('material_index', remap[np.clip(mi, 0, len(std) - 1)].astype(np.int32))
    me.polygons.foreach_set('use_smooth', [True] * len(me.polygons))
    it['materials'] = uniq


def export(items):
    os.makedirs(MODELS, exist_ok=True)
    os.makedirs(os.path.join(RAW, 'models_raw'), exist_ok=True)
    col = bpy.data.collections.new('EXPORT')
    bpy.context.scene.collection.children.link(col)
    for it in items:
        it['me'].name = it['name']
        it['obj'] = bpy.data.objects.new(it['name'], it['me'])
        col.objects.link(it['obj'])
        assert it['obj'].name == it['name'], it['name']
    sizes = {}
    for g in ecfg.GROUPS:
        bpy.ops.object.select_all(action='DESELECT')
        for it in items:
            if it['group'] == g:
                it['obj'].select_set(True)
        raw = os.path.join(RAW, 'models_raw', g + '.glb')
        bpy.ops.export_scene.gltf(filepath=raw, export_format='GLB', use_selection=True,
                                  export_yup=True, export_texcoords=False, export_normals=True,
                                  export_materials='EXPORT', export_image_format='NONE',
                                  export_animations=False, export_skins=False, export_morph=False,
                                  export_cameras=False, export_lights=False, export_extras=False)
        out = os.path.join(MODELS, g + '.glb')
        subprocess.run('npx -y -q @gltf-transform/cli meshopt "%s" "%s" --level medium' % (raw, out),
                       shell=True, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        sizes[g] = (os.path.getsize(raw) / 1e6, os.path.getsize(out) / 1e6)
    return sizes


def main():
    items, band = extract()
    full = swap_bones(items)
    if '--swap-only' in sys.argv:
        return
    lm = landmarks.compute(full)
    landmarks.write(lm, os.path.join(ROOT, 'data/landmarks.json'), band)
    for k, p in lm['points'].items():
        log('landmark %-28s %s' % (k, np.round(np.asarray(p) * 1000, 1)))
    for k, v in lm['checks'].items():
        log('check    %-28s %s' % (k, v))
    mats = std_materials()
    keep = []
    for it in items:
        me = it['me']
        crop.clean(me)
        cap = it['group'] != 'attachments' and not ecfg.NOCAP.search(it['src'])
        it['caps'] = crop.crop(me, band[0], band[1], cap)
        if len(me.polygons) == 0:
            log('outside band after cut:', it['src'])
            continue
        if ecfg.SMOOTH.search(it['src']):
            v, f, m = mesh_arrays(me)
            nv, nf, nm, dev = subdiv.smooth(v, f, m)
            set_geometry(me, nv, nf, nm)
            it['smoothed'] = round(dev, 2)
            log('smooth %-50s %6d -> %6d tris, max shape change %.2f mm' % (it['src'], len(f), len(nf), dev))
        assign_materials(it, mats)
        it['tris'] = len(me.polygons)
        keep.append(it)
    sizes = export(keep)
    structures.write(keep, band, sizes, log)


if __name__ == '__main__':
    main()
