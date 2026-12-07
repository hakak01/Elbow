"""Cut a Blender mesh to the crop band z_lo..z_hi (atlas frame) and close each cut with a flat cap."""
import bmesh
from mathutils import Vector


def clean(me, dist=1e-5):
    """Merge duplicate vertices (atlas seams) and triangulate."""
    bm = bmesh.new()
    bm.from_mesh(me)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=dist)
    bmesh.ops.triangulate(bm, faces=bm.faces)
    bm.to_mesh(me)
    bm.free()


def crop(me, z_lo, z_hi, cap=True):
    """Returns number of cap triangles added. Faces outside the band are removed."""
    bm = bmesh.new()
    bm.from_mesh(me)
    added = 0
    for z, n in ((z_hi, Vector((0, 0, 1))), (z_lo, Vector((0, 0, -1)))):
        zs = [v.co.z for v in bm.verts]
        if not zs or (n.z > 0 and max(zs) <= z) or (n.z < 0 and min(zs) >= z):
            continue                                    # nothing to cut on this side
        geom = bm.verts[:] + bm.edges[:] + bm.faces[:]
        r = bmesh.ops.bisect_plane(bm, geom=geom, dist=1e-7, plane_co=Vector((0, 0, z)),
                                   plane_no=n, clear_outer=True)
        if not cap:
            continue
        cut = [e for e in r['geom_cut'] if isinstance(e, bmesh.types.BMEdge) and e.is_valid
               and e.is_boundary]
        if not cut:
            continue
        res = bmesh.ops.triangle_fill(bm, use_beauty=True, use_dissolve=False, edges=cut, normal=n)
        for f in res['geom']:
            if isinstance(f, bmesh.types.BMFace):
                f.material_index = 0
                f.normal_update()
                if f.normal.dot(n) < 0:
                    f.normal_flip()
                added += 1
    bmesh.ops.triangulate(bm, faces=bm.faces)
    bm.to_mesh(me)
    bm.free()
    return added
