import bpy
import bmesh
import mathutils
from mathutils import Vector, noise
import math

# 1. Clear existing objects and mesh data
for obj in list(bpy.data.objects):
    bpy.data.objects.remove(obj, do_unlink=True)
for mesh in list(bpy.data.meshes):
    bpy.data.meshes.remove(mesh)
for mat in list(bpy.data.materials):
    bpy.data.materials.remove(mat)

bpy.context.scene.cursor.location = (0, 0, 0)

# 2. Add base primitive icosphere
bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=5, radius=1.0, location=(0, 0, 0))
rock_obj = bpy.context.active_object
rock_obj.name = "Natural_Rock"
bpy.context.view_layer.objects.active = rock_obj
rock_obj.select_set(True)

# 3. Access mesh data via BMesh for procedural displacement
mesh = rock_obj.data
bm = bmesh.new()
bm.from_mesh(mesh)
bm.verts.ensure_lookup_table()
bm.faces.ensure_lookup_table()

# Proportional scaling for a compact boulder shape
scale_vec = Vector((1.35, 1.05, 0.80))

# Direction vector for tilted sedimentary stratification layers
layer_dir = Vector((0.25, 0.35, 0.90)).normalized()

# Vector seed offsets for noise multi-layering
seed_macro = Vector((1.5, 2.7, 3.1))
seed_warp = Vector((7.2, 1.3, 4.8))
seed_crevice = Vector((4.1, 8.6, 2.3))
seed_micro = Vector((9.3, 3.4, 5.2))

# 4. Parametric vertex displacement
for v in bm.verts:
    # Initial stretched shape
    co = Vector((v.co.x * scale_vec.x, v.co.y * scale_vec.y, v.co.z * scale_vec.z))
    n = v.normal.copy()
    if n.length < 1e-5:
        n = co.normalized()
    else:
        n.normalize()

    # --- Feature 1: Compact macro lumpy shape ---
    macro_disp = noise.fractal((co + seed_macro) * 0.85, 0.8, 2.0, 3) * 0.35

    # --- Feature 2: Layered sedimentary ridges ---
    layer_coord = co.dot(layer_dir)
    warp = noise.fractal((co + seed_warp) * 1.3, 0.7, 2.0, 3) * 0.35
    warped_coord = (layer_coord + warp) * 5.5

    # Step-shelf sin profile for rock stratification
    sin_val = math.sin(warped_coord * math.pi)
    layer_disp = (math.pow(abs(sin_val), 0.45) * (1.0 if sin_val >= 0 else -1.0)) * 0.13
    
    # Secondary fine striation grooves along layers
    striation = math.sin(warped_coord * math.pi * 3.2) * 0.022

    # --- Feature 3: Erosion crevices ---
    c_val = noise.noise((co + seed_crevice) * 2.6)
    crevice_disp = 0.0
    if c_val > 0.48:
        crevice_disp = -pow((c_val - 0.48) * 1.92, 1.5) * 0.22

    # --- Feature 4: Micro surface grain ---
    micro_disp = noise.fractal((co + seed_micro) * 7.5, 0.5, 2.1, 4) * 0.028

    # Combine displacements along normal
    total_disp = macro_disp + layer_disp + striation + crevice_disp + micro_disp
    v.co = co + (n * total_disp)

bm.normal_update()

# 5. Create flat-bottomed base cut
min_z = min(v.co.z for v in bm.verts)
max_z = max(v.co.z for v in bm.verts)
cut_z = min_z + (max_z - min_z) * 0.14

bmesh.ops.bisect_plane(
    bm,
    geom=bm.verts[:] + bm.edges[:] + bm.faces[:],
    plane_co=Vector((0, 0, cut_z)),
    plane_no=Vector((0, 0, 1)),
    clear_outer=False,
    clear_inner=True
)

# Fill cut bottom cap
boundary_edges = [e for e in bm.edges if e.is_boundary]
if boundary_edges:
    bmesh.ops.holes_fill(bm, edges=boundary_edges, sides=0)

# Align flat base precisely to Z = 0 ground plane
min_z_new = min(v.co.z for v in bm.verts)
for v in bm.verts:
    v.co.z -= min_z_new

# Set face smooth shading
for f in bm.faces:
    f.smooth = True

# Transfer bmesh back to object
bm.to_mesh(mesh)
bm.free()
mesh.update()

# Add Weighted Normal modifier for crisp facet definition
wn_mod = rock_obj.modifiers.new(name="WeightedNormal", type='WEIGHTED_NORMAL')
wn_mod.keep_sharp = True