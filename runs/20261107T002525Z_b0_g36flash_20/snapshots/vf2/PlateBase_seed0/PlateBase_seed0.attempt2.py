import bpy
import bmesh
import math

# Clear scene
if bpy.context.object and bpy.context.object.mode != 'OBJECT':
    bpy.ops.object.mode_set(mode='OBJECT')

bpy.ops.object.select_all(action='SELECT')
bpy.ops.object.delete(use_global=False)

for mesh in bpy.data.meshes:
    bpy.data.meshes.remove(mesh)
for mat in bpy.data.materials:
    bpy.data.materials.remove(mat)

# -----------------------------------------------------------------------------
# Materials
# -----------------------------------------------------------------------------
# Pale blue-gray mint-tinted ceramic material (tuned linear RGB values)
mat_mint = bpy.data.materials.new(name="MintCeramic")
mat_mint.use_nodes = True
bsdf_mint = mat_mint.node_tree.nodes.get("Principled BSDF")
if bsdf_mint:
    bsdf_mint.inputs["Base Color"].default_value = (0.18, 0.32, 0.28, 1.0)
    bsdf_mint.inputs["Roughness"].default_value = 0.15

# Dark matte base ring material
mat_dark = bpy.data.materials.new(name="DarkBaseRing")
mat_dark.use_nodes = True
bsdf_dark = mat_dark.node_tree.nodes.get("Principled BSDF")
if bsdf_dark:
    bsdf_dark.inputs["Base Color"].default_value = (0.02, 0.02, 0.02, 1.0)
    bsdf_dark.inputs["Roughness"].default_value = 0.80

# -----------------------------------------------------------------------------
# Plate Body Geometry (Revolved Profile)
# -----------------------------------------------------------------------------
profile_pts = [
    (0.000, 0.0060),  # Top center
    (0.040, 0.0065),  # Inner well floor
    (0.085, 0.0075),  # Well floor outer edge
    (0.100, 0.0110),  # Well-to-rim transition
    (0.120, 0.0170),  # Upward rim slope
    (0.136, 0.0210),  # Outer rim crest
    (0.140, 0.0215),  # Lip apex
    (0.142, 0.0190),  # Rounded outer edge
    (0.140, 0.0160),  # Lip bottom turn
    (0.125, 0.0120),  # Underside rim slope
    (0.100, 0.0080),  # Underside mid
    (0.083, 0.0060),  # Outer base ring junction
    (0.065, 0.0050),  # Inner base ring junction
    (0.035, 0.0042),  # Underside center well
    (0.000, 0.0040),  # Bottom center
]

mesh_plate = bpy.data.meshes.new("Plate_Mesh")
obj_plate = bpy.data.objects.new("DinnerPlate", mesh_plate)
bpy.context.collection.objects.link(obj_plate)

bm = bmesh.new()

# Create profile edges in XZ plane
v_profile = [bm.verts.new((pt[0], 0.0, pt[1])) for pt in profile_pts]
for i in range(len(v_profile) - 1):
    bm.edges.new((v_profile[i], v_profile[i + 1]))

# Spin profile around Z axis
N_SECTORS = 96
bmesh.ops.spin(
    bm,
    geom=bm.edges[:] + bm.verts[:],
    angle=2.0 * math.pi,
    steps=N_SECTORS,
    axis=(0.0, 0.0, 1.0),
    cent=(0.0, 0.0, 0.0),
    weld=True
)

# Merge pole vertices at X=0
bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=0.0005)
bmesh.ops.recalc_face_normals(bm, faces=bm.faces)

bm.to_mesh(mesh_plate)
bm.free()

# -----------------------------------------------------------------------------
# Base Ring Geometry
# -----------------------------------------------------------------------------
r_inner = 0.075
r_outer = 0.083
z_bottom = 0.0000
z_top = 0.0055

mesh_ring = bpy.data.meshes.new("BaseRing_Mesh")
obj_ring = bpy.data.objects.new("BaseRing", mesh_ring)
bpy.context.collection.objects.link(obj_ring)

bm_ring = bmesh.new()

ring_pts = [
    (r_inner, z_top),
    (r_inner + 0.001, z_bottom),
    (r_outer - 0.001, z_bottom),
    (r_outer, z_top)
]

ring_verts = [bm_ring.verts.new((pt[0], 0.0, pt[1])) for pt in ring_pts]
for i in range(len(ring_verts) - 1):
    bm_ring.edges.new((ring_verts[i], ring_verts[i + 1]))

bmesh.ops.spin(
    bm_ring,
    geom=bm_ring.edges[:] + bm_ring.verts[:],
    angle=2.0 * math.pi,
    steps=N_SECTORS,
    axis=(0.0, 0.0, 1.0),
    cent=(0.0, 0.0, 0.0),
    weld=True
)

bmesh.ops.recalc_face_normals(bm_ring, faces=bm_ring.faces)
bm_ring.to_mesh(mesh_ring)
bm_ring.free()

# -----------------------------------------------------------------------------
# Assembly & Material Setup
# -----------------------------------------------------------------------------
obj_plate.data.materials.append(mat_mint)
obj_ring.data.materials.append(mat_dark)

bpy.ops.object.select_all(action='DESELECT')
obj_plate.select_set(True)
obj_ring.select_set(True)
bpy.context.view_layer.objects.active = obj_plate

bpy.ops.object.join()

final_plate = bpy.context.active_object

for poly in final_plate.data.polygons:
    poly.use_smooth = True

subsurf = final_plate.modifiers.new(name="Subdivision", type='SUBSURF')
subsurf.levels = 1
subsurf.render_levels = 2