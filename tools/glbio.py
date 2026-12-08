"""Minimal GLB read/write with numpy (no compression). Used by build_gaps.py."""
import json, struct
import numpy as np

CT = {5126: np.float32, 5125: np.uint32, 5123: np.uint16, 5121: np.uint8}
NC = {'SCALAR': 1, 'VEC3': 3, 'VEC2': 2, 'VEC4': 4}


def read(path):
    """-> {node name: list of (verts Nx3 float64, faces Mx3 int, material name)}"""
    b = open(path, 'rb').read()
    n = struct.unpack('<I', b[12:16])[0]
    j = json.loads(b[20:20 + n])
    binp = 20 + n + 8
    def acc(i):
        a = j['accessors'][i]; bv = j['bufferViews'][a['bufferView']]
        off = binp + bv.get('byteOffset', 0) + a.get('byteOffset', 0)
        dt = CT[a['componentType']]; k = NC[a['type']]
        return np.frombuffer(b, dt, a['count'] * k, off).reshape(-1, k) if k > 1 else \
            np.frombuffer(b, dt, a['count'], off)
    out = {}
    for nd in j['nodes']:
        if 'mesh' not in nd:
            continue
        prims = []
        for p in j['meshes'][nd['mesh']]['primitives']:
            v = acc(p['attributes']['POSITION']).astype(np.float64)
            f = acc(p['indices']).astype(np.int64).reshape(-1, 3)
            prims.append((v, f, j['materials'][p['material']]['name'] if 'material' in p else ''))
        out[nd['name']] = prims
    return out


def vertex_normals(v, f):
    fn = np.cross(v[f[:, 1]] - v[f[:, 0]], v[f[:, 2]] - v[f[:, 0]])
    vn = np.zeros_like(v)
    for k in range(3):
        np.add.at(vn, f[:, k], fn)
    return vn / np.maximum(np.linalg.norm(vn, axis=1, keepdims=True), 1e-12)


def write(path, objects):
    """objects: list of (name, [(verts, faces, material name), ...])"""
    blob = bytearray(); views = []; accs = []; mats = []; meshes = []; nodes = []
    def add(arr, target, typ):
        arr = np.ascontiguousarray(arr)
        while len(blob) % 4:
            blob.append(0)
        views.append(dict(buffer=0, byteOffset=len(blob), byteLength=arr.nbytes, target=target))
        blob.extend(arr.tobytes())
        a = dict(bufferView=len(views) - 1, componentType=5126 if arr.dtype == np.float32 else 5125,
                 count=len(arr) if typ == 'VEC3' else arr.size, type=typ)
        if typ == 'VEC3':
            a['min'] = arr.min(0).tolist(); a['max'] = arr.max(0).tolist()
        accs.append(a)
        return len(accs) - 1
    for name, prims in objects:
        ps = []
        for v, f, m in prims:
            if m not in mats:
                mats.append(m)
            v = np.asarray(v, np.float32); f = np.asarray(f, np.uint32)
            pa = add(v, 34962, 'VEC3'); na = add(vertex_normals(v.astype(np.float64), f.astype(np.int64)).astype(np.float32), 34962, 'VEC3')
            ia = add(f.reshape(-1), 34963, 'SCALAR')
            ps.append(dict(attributes=dict(POSITION=pa, NORMAL=na), indices=ia, material=mats.index(m)))
        meshes.append(dict(name=name, primitives=ps))
        nodes.append(dict(name=name, mesh=len(meshes) - 1))
    j = dict(asset=dict(version='2.0', generator='Han-vr build_gaps.py'), scene=0,
             scenes=[dict(nodes=list(range(len(nodes))))], nodes=nodes, meshes=meshes,
             materials=[dict(name=m, pbrMetallicRoughness=dict(metallicFactor=0, roughnessFactor=0.7)) for m in mats],
             accessors=accs, bufferViews=views, buffers=[dict(byteLength=len(blob))])
    js = json.dumps(j, separators=(',', ':')).encode()
    js += b' ' * (-len(js) % 4)
    while len(blob) % 4:
        blob.append(0)
    with open(path, 'wb') as fh:
        fh.write(struct.pack('<III', 0x46546C67, 2, 12 + 8 + len(js) + 8 + len(blob)))
        fh.write(struct.pack('<II', len(js), 0x4E4F534A)); fh.write(js)
        fh.write(struct.pack('<II', len(blob), 0x004E4942)); fh.write(bytes(blob))


def append(path, objects, colours, drop=()):
    """Add mesh nodes to an existing uncompressed GLB in place (Elbow ligament session); nodes named in drop are
    removed first. objects: list of (name, verts, faces, material name); a new material gets colours[name]."""
    b = open(path, 'rb').read(); n = struct.unpack('<I', b[12:16])[0]
    j = json.loads(b[20:20 + n]); blob = bytearray(b[20 + n + 8:])
    keep = [i for i, nd in enumerate(j['nodes']) if nd.get('name') not in drop and nd.get('name') not in
            [o[0] for o in objects]]
    remap = {old: new for new, old in enumerate(keep)}
    j['nodes'] = [j['nodes'][i] for i in keep]
    for sc in j['scenes']:
        sc['nodes'] = [remap[i] for i in sc['nodes'] if i in remap]
    used = sorted({nd['mesh'] for nd in j['nodes'] if 'mesh' in nd})       # drop meshes no node uses any more
    j['meshes'] = [j['meshes'][i] for i in used]
    for nd in j['nodes']:
        if 'mesh' in nd:
            nd['mesh'] = used.index(nd['mesh'])
    def add(arr, target, typ):
        arr = np.ascontiguousarray(arr)
        while len(blob) % 4:
            blob.append(0)
        j['bufferViews'].append(dict(buffer=0, byteOffset=len(blob), byteLength=arr.nbytes, target=target))
        blob.extend(arr.tobytes())
        a = dict(bufferView=len(j['bufferViews']) - 1, componentType=5126 if arr.dtype == np.float32 else 5125,
                 count=len(arr) if typ == 'VEC3' else arr.size, type=typ)
        if typ == 'VEC3':
            a['min'] = arr.min(0).tolist(); a['max'] = arr.max(0).tolist()
        j['accessors'].append(a)
        return len(j['accessors']) - 1
    names = [m['name'] for m in j['materials']]
    for name, v, f, mat in objects:
        if mat not in names:
            hexc = colours[mat]; rgb = [int(hexc[i:i + 2], 16) / 255 for i in (1, 3, 5)]
            lin = [c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4 for c in rgb]
            j['materials'].append(dict(name=mat, pbrMetallicRoughness=dict(baseColorFactor=lin + [1],
                                                                          metallicFactor=0, roughnessFactor=0.65)))
            names.append(mat)
        v = np.asarray(v, np.float32); f = np.asarray(f, np.uint32)
        prim = dict(attributes=dict(POSITION=add(v, 34962, 'VEC3'),
                                    NORMAL=add(vertex_normals(v.astype(float), f.astype(np.int64)).astype(np.float32),
                                               34962, 'VEC3')),
                    indices=add(f.reshape(-1), 34963, 'SCALAR'), material=names.index(mat))
        j['meshes'].append(dict(name=name, primitives=[prim]))
        j['nodes'].append(dict(name=name, mesh=len(j['meshes']) - 1))
        j['scenes'][j.get('scene', 0)]['nodes'].append(len(j['nodes']) - 1)
    while len(blob) % 4:
        blob.append(0)
    j['buffers'] = [dict(byteLength=len(blob))]
    js = json.dumps(j, separators=(',', ':')).encode(); js += b' ' * (-len(js) % 4)
    with open(path, 'wb') as fh:
        fh.write(struct.pack('<III', 0x46546C67, 2, 12 + 8 + len(js) + 8 + len(blob)))
        fh.write(struct.pack('<II', len(js), 0x4E4F534A)); fh.write(js)
        fh.write(struct.pack('<II', len(blob), 0x004E4942)); fh.write(bytes(blob))


def set_positions(path, new):
    """Overwrite vertex positions (and normals) of existing nodes in place, same vertex counts (Elbow fix C).
    new: {node name: [verts per primitive]}. Running it twice with the same data gives the same file."""
    b = bytearray(open(path, 'rb').read()); n = struct.unpack('<I', b[12:16])[0]
    j = json.loads(bytes(b[20:20 + n])); binp = 20 + n + 8
    def put(i, arr):
        a = j['accessors'][i]; bv = j['bufferViews'][a['bufferView']]
        assert a['componentType'] == 5126 and a['count'] == len(arr) and bv.get('byteStride', 12) == 12
        off = binp + bv.get('byteOffset', 0) + a.get('byteOffset', 0)
        arr = np.ascontiguousarray(arr, np.float32); b[off:off + arr.nbytes] = arr.tobytes()
        a['min'] = arr.min(0).tolist(); a['max'] = arr.max(0).tolist()
    for nd in j['nodes']:
        if nd.get('name') not in new or 'mesh' not in nd:
            continue
        for p, v in zip(j['meshes'][nd['mesh']]['primitives'], new[nd['name']]):
            put(p['attributes']['POSITION'], v)
            if 'NORMAL' in p['attributes']:
                ia = j['accessors'][p['indices']]; ib = j['bufferViews'][ia['bufferView']]
                off = binp + ib.get('byteOffset', 0) + ia.get('byteOffset', 0)
                f = np.frombuffer(bytes(b), CT[ia['componentType']], ia['count'], off).astype(np.int64).reshape(-1, 3)
                put(p['attributes']['NORMAL'], vertex_normals(np.asarray(v, float), f))
    js = json.dumps(j, separators=(',', ':')).encode(); js += b' ' * (-len(js) % 4)
    rest = bytes(b[20 + n:])                                            # binary chunk (header + data)
    with open(path, 'wb') as fh:
        fh.write(struct.pack('<III', 0x46546C67, 2, 12 + 8 + len(js) + len(rest)))
        fh.write(struct.pack('<II', len(js), 0x4E4F534A)); fh.write(js); fh.write(rest)


def extras(path, **kv):
    """Read (and with keywords, set) asset.extras of a GLB, e.g. a marker that a fix was applied."""
    b = open(path, 'rb').read(); n = struct.unpack('<I', b[12:16])[0]
    j = json.loads(b[20:20 + n]); ex = j.setdefault('asset', {}).setdefault('extras', {})
    if kv:
        ex.update(kv)
        js = json.dumps(j, separators=(',', ':')).encode(); js += b' ' * (-len(js) % 4)
        with open(path, 'wb') as fh:
            fh.write(struct.pack('<III', 0x46546C67, 2, 12 + 8 + len(js) + len(b) - 20 - n))
            fh.write(struct.pack('<II', len(js), 0x4E4F534A)); fh.write(js); fh.write(b[20 + n:])
    return ex
