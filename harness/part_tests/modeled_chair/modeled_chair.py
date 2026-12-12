import bpy, bmesh
from mathutils import Vector
me = bpy.data.meshes.new("chair"); bm = bmesh.new()
bmesh.ops.create_grid(bm, x_segments=5, y_segments=5, size=0.5)
ext = bmesh.ops.extrude_face_region(bm, geom=bm.faces[:])
bmesh.ops.translate(bm, vec=(0,0,0.1), verts=[v for v in ext["geom"] if isinstance(v, bmesh.types.BMVert)])
bm.faces.ensure_lookup_table()
# legs: extrude the 4 corner bottom faces downward
bottom = [f for f in bm.faces if f.normal.z < -0.9]
corners = [f for f in bottom if abs(f.calc_center_median().x) > 0.35 and abs(f.calc_center_median().y) > 0.35]
for f in corners:
    r = bmesh.ops.extrude_face_region(bm, geom=[f])
    bmesh.ops.translate(bm, vec=(0,0,-0.5), verts=[v for v in r["geom"] if isinstance(v, bmesh.types.BMVert)])
    bmesh.ops.delete(bm, geom=[f], context="FACES_ONLY")
# back: extrude a row of top faces upward
top = [f for f in bm.faces if f.normal.z > 0.9 and f.calc_center_median().y > 0.35]
r = bmesh.ops.extrude_face_region(bm, geom=top)
bmesh.ops.translate(bm, vec=(0,0,0.8), verts=[v for v in r["geom"] if isinstance(v, bmesh.types.BMVert)])
bmesh.ops.delete(bm, geom=top, context="FACES_ONLY")
bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
bm.to_mesh(me); ob = bpy.data.objects.new("chair", me); bpy.context.scene.collection.objects.link(ob)
ob.location.z = 0.5
