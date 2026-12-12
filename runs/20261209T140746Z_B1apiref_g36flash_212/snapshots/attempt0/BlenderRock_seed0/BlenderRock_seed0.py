import bpy
import bmesh
import mathutils
from mathutils import Vector, noise
import math
import numpy as np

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

# 3. Subdivide to gain high-density mesh resolution for fine crevice details
sub_mod = rock_obj.modifiers.new(name="Subsurf", type='SUBSURF')
sub_mod.levels = 1
sub_mod.render_levels = 1
bpy.ops.object.modifier_apply(modifier=sub_mod.name)

# 4. Access mesh data via BMesh for parametric displacement
mesh = rock_obj.data
bm = bmesh.new()
bm.from_mesh(mesh)
bm.verts.ensure_lookup_table()
bm.faces.ensure_lookup_table()

# Base non-uniform scale for compact boulder proportions
scale_vec = Vector((1.38, 1.02, 0.76))

# Tilted rotation matrix for realistic sedimentary layer stratification
rot_x = math.radians(15.0)
rot_y = math.radians(22.0)
rot_strata = mathutils.Euler((rot_x, rot_y, 0.0)).to_matrix()

# Vector seeds for deterministic noise multi-layering
seed_macro = Vector((12.3, 45.6, 78.9))
seed_strata = Vector((98.7, 65.4, 32.1))
seed_voronoi = Vector((23.4, 56.7, 89.0))
seed_crevice = Vector((34.5, 67.8, 90.1))
seed_micro = Vector((45.6, 78.9, 12.3))

# Calculate vertex displacements
for v in bm.verts:
    # Initial stretched proportions
    co_base = Vector((v.co.x * scale_vec.x, v.co.y * scale_vec.y, v.co.z * scale_vec.z))
    n = v.normal.copy()
    if n.length < 1e-5:
        n = co_base.normalized()
    else:
        n.normalize()
        
    p = co_base
    
    # --- Feature 1: Compact macro lumpiness ---
    p_macro = (p + seed_macro) * 0.7
    disp_macro = noise.fractal(p_macro, 0.85, 2.0, 3) * 0.35
    
    # --- Feature 2: Layered sedimentary ridges ---
    p_s = rot_strata @ p
    h_s = p_s.z * 5.8
    warp = noise.fractal(p * 1.3 + seed_strata, 0.7, 2.0, 3) * 0.85
    h_warped = h_s + warp
    
    # Sharp step-shelf profile for rock layers
    phase = h_warped * math.pi
    sin_p = math.sin(phase)
    disp_strata = (math.pow(abs(sin_p), 0.45) * float(np.sign(sin_p))) * 0.13
    
    # Secondary fine striation grooves
    disp_striation = math.sin(h_warped * math.pi * 3.2) * 0.022
    
    # --- Feature 3: Weathered voronoi facets ---
    v_dist = noise.voronoi((p + seed_voronoi) * 1.5, distance_metric='DISTANCE')[0]
    disp_facet = (0.42 - v_dist) * 0.20
    
    # --- Feature 4: Deep erosion crevices ---
    c_val = noise.noise((p + seed_crevice) * 2.8)
    disp_crevice = 0.0
    if c_val > 0.33:
        intensity = (c_val - 0.33) / (1.0 - 0.33)
        disp_crevice = -math.pow(intensity, 1.8) * 0.22
        
    # --- Feature 5: Micro surface grain ---
    disp_micro = noise.fractal((p + seed_micro) * 8.5, 0.5, 2.2, 4) * 0.028
    
    # Combine total radial displacement
    total_disp = disp_macro + disp_strata + disp_striation + disp_facet + disp_crevice + disp_micro
    
    # Displace vertex along normal
    v.co = co_base + (n * total_disp)
    
    # Additional horizontal protrusion along layer shelf edges
    strata_up = Vector((rot_strata[0][2], rot_strata[1][2], rot_strata[2][2]))
    strata_tangent = n - (n.dot(strata_up) * strata_up)
    if strata_tangent.length > 1e-4:
        strata_tangent.normalize()
        v.co += strata_tangent * (disp_strata * 0.32)

# Re-evaluate vertex normals
bm.normal_update()

# --- Feature 6: Flat-bottomed base cut ---
min_z = min(v.co.z for v in bm.verts)
max_z = max(v.co.z for v in bm.verts)
total_h = max_z - min_z

flat_cut_z = min_z + total_h * 0.13

# Cut plane at flat_cut_z
bmesh.ops.bisect_plane(
    bm,
    geom=bm.verts[:] + bm.edges[:] + bm.faces[:],
    plane_co=Vector((0, 0, flat_cut_z)),
    plane_no=Vector((0, 0, 1)),
    clear_outer=False,
    clear_inner=True
)

# Fill cut bottom hole
boundary_edges = [e for e in bm.edges if e.is_boundary]
if boundary_edges:
    bmesh.ops.holes_fill(bm, edges=boundary_edges, sides=0)

# Align flat base precisely to Z = 0.0 ground plane
for v in bm.verts:
    v.co.z -= flat_cut_z

# Enable smooth face shading
for f in bm.faces:
    f.smooth = True

# Transfer back to object mesh
bm.to_mesh(mesh)
bm.free()
mesh.update()

# Add Weighted Normal modifier for sharp stone facet clarity
wn_mod = rock_obj.modifiers.new(name="WeightedNormal", type='WEIGHTED_NORMAL')
wn_mod.keep_sharp = True