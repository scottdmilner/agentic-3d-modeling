import bpy
import bmesh
import math
from mathutils import Vector, Matrix, Quaternion

# Clear default scene
for obj in list(bpy.data.objects):
    bpy.data.objects.remove(obj, do_unlink=True)
for mesh in list(bpy.data.meshes):
    bpy.data.meshes.remove(mesh, do_unlink=True)
for curve in list(bpy.data.curves):
    bpy.data.curves.remove(curve, do_unlink=True)
for mat in list(bpy.data.materials):
    bpy.data.materials.remove(mat, do_unlink=True)

# ---------------------------------------------------------
# 1. GENERATE PALM LEAF BLADE MESH
# ---------------------------------------------------------
blade_mesh = bpy.data.meshes.new("PalmBlade_Mesh")
blade_obj = bpy.data.objects.new("PalmBlade", blade_mesh)
bpy.context.collection.objects.link(blade_obj)

bm = bmesh.new()

num_segments = 36       # Number of radiating fan segments
rad_steps = 22          # Radial resolution along segment length
angle_span = math.radians(215) # Total spread angle of fan
R_in = 0.10             # Inner radius at hastula
R_max = 1.15            # Outer radius at center tip
split_t = 0.32          # Fraction of radius where segments separate

for s in range(num_segments):
    # Normalized position across fan (-1 to 1)
    frac = (s / (num_segments - 1)) * 2.0 - 1.0  
    angle_center = frac * (angle_span / 2.0)
    angle_step = angle_span / (num_segments - 1)
    
    # Outer radius tapers slightly toward outer segments
    R_out = R_max * (1.0 - 0.22 * (frac ** 2))
    
    seg_grid = []
    
    for r_i in range(rad_steps + 1):
        t = r_i / rad_steps
        r = R_in + t * (R_out - R_in)
        
        # Natural arching across blade and downward droop near tips
        z_arch = 0.12 * (1.0 - 0.5 * (frac ** 2)) * math.cos(t * 0.6)
        z_droop = -0.34 * (t ** 2.2) * (1.0 + 0.15 * abs(frac))
        
        # Pleat depth (accordion fold height)
        pleat_h = 0.048 * (1.0 - 0.3 * abs(frac)) * math.sin(math.pi * min(t / 0.85, 1.0))
        
        # Segment width factor (narrow slightly after split point to form individual fingers)
        if t < split_t:
            w_factor = 0.50
        else:
            w_factor = 0.50 * (1.0 - 0.20 * ((t - split_t) / (1.0 - split_t)))
            
        if r_i == rad_steps:
            w_factor = 0.0 # Taper to sharp tip
            
        a_left = angle_center - angle_step * w_factor
        a_right = angle_center + angle_step * w_factor
        
        # Organic tip wave
        tip_wave = 0.0
        if t > 0.5:
            tip_wave = math.sin(s * 1.7 + t * 5.0) * 0.012 * (t - 0.5)
            
        v_z_center = z_arch + z_droop + pleat_h + tip_wave
        v_z_sides  = z_arch + z_droop - pleat_h + tip_wave
        
        pos_center = Vector((r * math.sin(angle_center), r * math.cos(angle_center), v_z_center))
        pos_left   = Vector((r * math.sin(a_left),   r * math.cos(a_left),   v_z_sides))
        pos_right  = Vector((r * math.sin(a_right),  r * math.cos(a_right),  v_z_sides))
        
        if r_i == rad_steps:
            v_c = bm.verts.new(pos_center)
            seg_grid.append((v_c, v_c, v_c))
        else:
            v_l = bm.verts.new(pos_left)
            v_c = bm.verts.new(pos_center)
            v_r = bm.verts.new(pos_right)
            seg_grid.append((v_l, v_c, v_r))

    # Construct faces for this segment
    for r_i in range(rad_steps):
        l1, c1, r1 = seg_grid[r_i]
        l2, c2, r2 = seg_grid[r_i + 1]
        
        if r_i == rad_steps - 1:
            # Triangular tip faces
            bm.faces.new((l1, c1, c2))
            bm.faces.new((c1, r1, c2))
        else:
            # Quad faces forming V-shaped pleats
            bm.faces.new((l1, c1, c2, l2))
            bm.faces.new((c1, r1, r2, c2))

# Weld inner connected portion of leaf blade
bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=0.005)
bm.to_mesh(blade_mesh)
bm.free()

# ---------------------------------------------------------
# 2. GENERATE PETIOLE (STEM) MESH
# ---------------------------------------------------------
petiole_mesh = bpy.data.meshes.new("Petiole_Mesh")
petiole_obj = bpy.data.objects.new("Petiole", petiole_mesh)
bpy.context.collection.objects.link(petiole_obj)

bm_p = bmesh.new()

# Curve parameters for petiole path
stem_steps = 30
p_start = Vector((0.0, -0.75, -1.15))
p_mid   = Vector((0.0, -0.35, -0.45))
p_end   = Vector((0.0,  0.02,  0.08))

def get_stem_point(t):
    # Quadratic Bezier curve
    return ((1 - t)**2) * p_start + 2 * (1 - t) * t * p_mid + (t**2) * p_end

def get_stem_tangent(t):
    tangent = 2 * (1 - t) * (p_mid - p_start) + 2 * t * (p_end - p_mid)
    return tangent.normalized()

prev_ring = []
for i in range(stem_steps + 1):
    t = i / stem_steps
    pos = get_stem_point(t)
    tangent = get_stem_tangent(t)
    
    # Calculate orientation orthogonal frame
    normal = Vector((1.0, 0.0, 0.0))
    binormal = tangent.cross(normal).normalized()
    normal = binormal.cross(tangent).normalized()
    
    # Tapering radius and cross section shape
    rad_x = 0.022 * (1.0 - 0.45 * t)
    rad_z = 0.016 * (1.0 - 0.45 * t)
    
    # Create C-shaped / flat-topped petiole cross section (8 profile points)
    ring_verts = []
    num_prof = 10
    for j in range(num_prof):
        angle = (j / num_prof) * math.tau
        # Flatten top surface slightly
        local_x = rad_x * math.cos(angle)
        local_z = rad_z * math.sin(angle)
        if local_z > 0:
            local_z *= 0.6 # Flatten upper channel
            
        pt_3d = pos + (normal * local_x) + (binormal * local_z)
        v = bm_p.verts.new(pt_3d)
        ring_verts.append(v)
        
    if prev_ring:
        for j in range(num_prof):
            next_j = (j + 1) % num_prof
            bm_p.faces.new((prev_ring[j], prev_ring[next_j], ring_verts[next_j], ring_verts[j]))
            
    prev_ring = ring_verts
    
    # Add small lateral spines along petiole edges
    if 0.1 < t < 0.85 and (i % 2 == 0):
        for side in [-1, 1]:
            spine_base = pos + (normal * (rad_x * side))
            spine_tip = spine_base + (normal * (0.014 * side)) + (tangent * 0.008) - (binormal * 0.004)
            
            v_b1 = bm_p.verts.new(spine_base + binormal * 0.005)
            v_b2 = bm_p.verts.new(spine_base - binormal * 0.005)
            v_tip = bm_p.verts.new(spine_tip)
            bm_p.faces.new((v_b1, v_b2, v_tip))

bm_p.to_mesh(petiole_mesh)
bm_p.free()

# ---------------------------------------------------------
# 3. GENERATE HASTULA (CENTRAL COLLAR/CREST)
# ---------------------------------------------------------
hastula_mesh = bpy.data.meshes.new("Hastula_Mesh")
hastula_obj = bpy.data.objects.new("Hastula", hastula_mesh)
bpy.context.collection.objects.link(hastula_obj)

bm_h = bmesh.new()

# Triangular crest at petiole attachment point
h_center = Vector((0.0, 0.04, 0.095))
h_size_x = 0.045
h_size_y = 0.060
h_height = 0.025

v0 = bm_h.verts.new(h_center + Vector((-h_size_x, -0.02, 0.0)))
v1 = bm_h.verts.new(h_center + Vector((h_size_x, -0.02, 0.0)))
v2 = bm_h.verts.new(h_center + Vector((0.0, h_size_y, 0.0)))
v_top = bm_h.verts.new(h_center + Vector((0.0, 0.01, h_height)))

bm_h.faces.new((v0, v1, v_top))
bm_h.faces.new((v1, v2, v_top))
bm_h.faces.new((v2, v0, v_top))
bm_h.faces.new((v0, v2, v1))

bm_h.to_mesh(hastula_mesh)
bm_h.free()

# ---------------------------------------------------------
# 4. COMBINE & APPLY MODIFIERS FOR REALISTIC DETAIL
# ---------------------------------------------------------
# Select blade and apply modifiers
bpy.ops.object.select_all(action='DESELECT')
blade_obj.select_set(True)
bpy.context.view_layer.objects.active = blade_obj

# Solidify modifier for realistic leaf blade thickness
mod_sol = blade_obj.modifiers.new(name="Solidify", type='SOLIDIFY')
mod_sol.thickness = 0.0022
mod_sol.offset = 0.0

# Subdivision surface for smooth curvature
mod_sub = blade_obj.modifiers.new(name="Subsurf", type='SUBSURF')
mod_sub.levels = 2
mod_sub.render_levels = 2

# Apply modifier to Petiole
petiole_obj.select_set(True)
bpy.context.view_layer.objects.active = petiole_obj
mod_p_sub = petiole_obj.modifiers.new(name="Subsurf", type='SUBSURF')
mod_p_sub.levels = 1

# Join all parts into a single coherent object
bpy.ops.object.select_all(action='DESELECT')
blade_obj.select_set(True)
petiole_obj.select_set(True)
hastula_obj.select_set(True)
bpy.context.view_layer.objects.active = blade_obj

bpy.ops.object.join()

# Final object renaming & smooth shading
final_obj = bpy.context.active_object
final_obj.name = "Fan_Palm_Leaf"

for poly in final_obj.data.polygons:
    poly.use_smooth = True

# Clean selection state
bpy.ops.object.select_all(action='DESELECT')
final_obj.select_set(True)
bpy.context.view_layer.objects.active = final_obj
