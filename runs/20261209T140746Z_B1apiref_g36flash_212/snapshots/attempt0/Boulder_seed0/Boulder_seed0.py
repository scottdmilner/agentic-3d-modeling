import bpy
import bmesh
import mathutils
from mathutils import Vector, noise
import math

# Clear existing objects in the scene
bpy.context.scene.cursor.location = (0, 0, 0)
for obj in list(bpy.data.objects):
    bpy.data.objects.remove(obj, do_unlink=True)
for mesh in list(bpy.data.meshes):
    bpy.data.meshes.remove(mesh)
for mat in list(bpy.data.materials):
    bpy.data.materials.remove(mat)

# 1. Create base cube mesh
bpy.ops.mesh.primitive_cube_add(size=2.0, location=(0, 0, 0))
boulder_obj = bpy.context.active_object
boulder_obj.name = "Weathered_Sandstone_Boulder"

# 2. Apply Subdivision Surface modifier for high geometric resolution
subsurf = boulder_obj.modifiers.new(name="Subsurf", type='SUBSURF')
subsurf.levels = 7
subsurf.render_levels = 7
subsurf.subdivision_type = 'CATMULL_CLARK'

bpy.context.view_layer.objects.active = boulder_obj
boulder_obj.select_set(True)
bpy.ops.object.modifier_apply(modifier=subsurf.name)

# 3. Procedural shape generation & rock erosion displacement
mesh = boulder_obj.data
bm = bmesh.new()
bm.from_mesh(mesh)
bm.verts.ensure_lookup_table()
bm.faces.ensure_lookup_table()

# Pass 1: Global proportions & broad flat-topped macro shape
for v in bm.verts:
    p = v.co.copy()

    # Scale to wide, low-profile proportions (weathered sandstone slab)
    p.x *= 2.2
    p.y *= 1.6
    p.z *= 0.85

    # Macro asymmetric distortion
    macro_p = p * 0.35
    nx = noise.fractal(macro_p + Vector((0.0, 0.0, 0.0)), 0.65, 2.0, 3)
    ny = noise.fractal(macro_p + Vector((5.2, 1.3, 3.7)), 0.65, 2.0, 3)
    nz = noise.fractal(macro_p + Vector((2.1, 7.8, 0.4)), 0.65, 2.0, 3)
    
    p.x += nx * 0.40
    p.y += ny * 0.32
    p.z += nz * 0.22

    # Broad, flat-topped plateau flattening
    if p.z > 0.05:
        h = (p.z - 0.05) / 0.75
        h = max(0.0, min(1.0, h))
        flatten_factor = 1.0 - 0.48 * math.pow(h, 1.5)
        p.z *= flatten_factor

    # Slight base undercut near ground line
    if p.z < -0.3:
        undercut = 1.0 - 0.12 * math.pow(abs(p.z + 0.3) / 0.5, 1.4)
        p.x *= max(0.7, undercut)
        p.y *= max(0.7, undercut)

    v.co = p

bm.normal_update()

# Pass 2: Fine details (Sedimentary Strata, Fractures, Weathering Pits, Granular Texture)
for v in bm.verts:
    p = v.co.copy()
    norm = v.normal.copy()
    
    # A. Sedimentary Strata (Horizontal terracing ledges)
    strata_warp = noise.fractal(p * 0.6, 0.5, 2.0, 3) * 0.35
    strata_z = (p.z + strata_warp) * 8.5
    
    sin_val = math.sin(strata_z)
    step = math.tanh(sin_val * 3.5)
    
    # Differential erosion (steeper side faces recede deeper into soft strata layers)
    wall_weight = 0.25 + 0.75 * (1.0 - abs(norm.z))
    strata_disp = step * 0.085 * wall_weight
    
    # Micro-strata banding detail
    micro_strata = math.sin(strata_z * 2.8) * 0.015 * wall_weight

    # B. Vertical Rock Joint Fractures & Blocky Breaks
    crack_n1 = math.sin(p.x * 2.8 + noise.noise(p * 1.3) * 2.2)
    crack_n2 = math.sin(p.y * 2.6 + noise.noise(p * 1.3 + Vector((4, 4, 4))) * 2.2)
    fracture_val = crack_n1 * crack_n2
    fracture_disp = -max(0.0, fracture_val - 0.62) * 0.14

    # C. Weathering Basins on Top Flat Surface
    top_pit_disp = 0.0
    if norm.z > 0.35:
        top_n = noise.fractal(p * 2.2, 0.5, 2.0, 3)
        top_pit_disp = -max(0.0, top_n - 0.12) * 0.14 * norm.z

    # D. Granular Sandstone Roughness
    gran_n = noise.fractal(p * 11.0, 0.55, 2.1, 4) * 0.028

    # E. Fine Pitting & Surface Erosion Pockmarks
    pit_n = noise.noise(p * 26.0)
    fine_pit_disp = -max(0.0, pit_n - 0.52) * 0.045

    # Sum all displacement vectors along face normals
    total_normal_disp = strata_disp + micro_strata + fracture_disp + top_pit_disp + gran_n + fine_pit_disp
    v.co += norm * total_normal_disp

# Recalculate face normals and update mesh geometry
bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
bm.to_mesh(mesh)
bm.free()
mesh.update()

# Align object base directly to Z = 0.0
min_z = min((boulder_obj.matrix_world @ v.co).z for v in mesh.vertices)
boulder_obj.location.z -= min_z

# Apply smooth shading
bpy.ops.object.shade_smooth()