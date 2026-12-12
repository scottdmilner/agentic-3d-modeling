import bpy
import bmesh
import math
from mathutils import Vector, Matrix

# Clear existing scene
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

num_segments = 30              # Number of radiating fan fingers
angle_span = math.radians(175) # Total fan spread angle (~175 degrees)
R_in = 0.05                    # Inner radius at hastula base
R_max = 0.95                   # Center tip radius
N_inner = 6                    # Radial divisions in fused inner portion
N_outer = 10                   # Radial divisions in split outer fingers
N_total = N_inner + N_outer
t_split = N_inner / N_total    # Fraction where segments separate (0.375)

S = num_segments
num_rays = 2 * S + 1

# Generate inner continuous pleated grid (fused leaf base)
inner_grid = []
for k in range(N_inner + 1):
    t = k / N_total
    row = []
    for j in range(num_rays):
        theta = -angle_span / 2.0 + j * (angle_span / (num_rays - 1))
        norm_angle = theta / (angle_span / 2.0)
        
        # Outer radius tapers toward fan edges
        R_out_j = R_max * (1.0 - 0.26 * (norm_angle ** 2))
        r = R_in + t * (R_out_j - R_in)
        
        # Flatter, natural leaf arching (gentle curve, not a hemispherical dome)
        z_arch = 0.035 * math.sin(math.pi * t) - 0.05 * (t ** 1.3)
        z_trans = -0.025 * (norm_angle ** 2)
        
        # Pleat depth (accordion fold height)
        h_pleat = 0.020 * math.sin(math.pi * t) * (1.0 - 0.15 * (abs(norm_angle) ** 2))
        pleat_z = h_pleat if (j % 2 == 1) else -h_pleat
        
        x = r * math.sin(theta)
        y = r * math.cos(theta)
        z = z_arch + z_trans + pleat_z
        
        v = bm.verts.new(Vector((x, y, z)))
        row.append(v)
    inner_grid.append(row)

# Create quad faces for inner fused blade portion
for k in range(N_inner):
    for j in range(2 * S):
        v00 = inner_grid[k][j]
        v01 = inner_grid[k][j + 1]
        v11 = inner_grid[k + 1][j + 1]
        v10 = inner_grid[k + 1][j]
        bm.faces.new((v00, v01, v11, v10))

# Generate radiating finger segments (split outer portion)
for s in range(S):
    # Base vertices from inner fused boundary
    prev_vL = inner_grid[N_inner][2 * s]
    prev_vC = inner_grid[N_inner][2 * s + 1]
    prev_vR = inner_grid[N_inner][2 * s + 2]
    
    theta_C = -angle_span / 2.0 + (2 * s + 1) * (angle_span / (num_rays - 1))
    norm_angle = theta_C / (angle_span / 2.0)
    R_out_C = R_max * (1.0 - 0.26 * (norm_angle ** 2))
    half_w_orig = angle_span / (num_rays - 1)
    
    for k in range(N_inner + 1, N_total + 1):
        t = k / N_total
        t_rel = (t - t_split) / (1.0 - t_split)
        
        if k < N_total:
            # Taper width of segment ribbon as it extends outward
            w_factor = 1.0 - 0.85 * (t_rel ** 0.85)
            half_w = half_w_orig * w_factor
            
            theta_L = theta_C - half_w
            theta_R = theta_C + half_w
            
            r = R_in + t * (R_out_C - R_in)
            
            z_arch = 0.035 * math.sin(math.pi * t) - 0.05 * (t ** 1.3)
            z_trans = -0.025 * (norm_angle ** 2)
            h_pleat = 0.020 * math.sin(math.pi * t) * (1.0 - 0.15 * (abs(norm_angle) ** 2))
            droop = -0.035 * (t_rel ** 2)
            
            # Center vertex (Ridge)
            xC = r * math.sin(theta_C)
            yC = r * math.cos(theta_C)
            zC = z_arch + z_trans + h_pleat + droop
            vC = bm.verts.new(Vector((xC, yC, zC)))
            
            # Left edge vertex
            xL = r * math.sin(theta_L)
            yL = r * math.cos(theta_L)
            zL = z_arch + z_trans - h_pleat * w_factor + droop
            vL = bm.verts.new(Vector((xL, yL, zL)))
            
            # Right edge vertex
            xR = r * math.sin(theta_R)
            yR = r * math.cos(theta_R)
            zR = z_arch + z_trans - h_pleat * w_factor + droop
            vR = bm.verts.new(Vector((xR, yR, zR)))
            
            bm.faces.new((prev_vL, prev_vC, vC, vL))
            bm.faces.new((prev_vC, prev_vR, vR, vC))
            
            prev_vL, prev_vC, prev_vR = vL, vC, vR
        else:
            # Taper to sharp tip vertex
            r = R_in + 1.0 * (R_out_C - R_in)
            z_arch = -0.05
            z_trans = -0.025 * (norm_angle ** 2)
            droop = -0.035
            
            xT = r * math.sin(theta_C)
            yT = r * math.cos(theta_C)
            zT = z_arch + z_trans + droop
            vT = bm.verts.new(Vector((xT, yT, zT)))
            
            bm.faces.new((prev_vL, prev_vC, vT))
            bm.faces.new((prev_vC, prev_vR, vT))

bm.to_mesh(blade_mesh)
bm.free()

# ---------------------------------------------------------
# 2. GENERATE PETIOLE (STEM) MESH
# ---------------------------------------------------------
petiole_mesh = bpy.data.meshes.new("Petiole_Mesh")
petiole_obj = bpy.data.objects.new("Petiole", petiole_mesh)
bpy.context.collection.objects.link(petiole_obj)

bm_p = bmesh.new()

stem_steps = 28
p_start = Vector((0.0, -0.65, -0.85))
p_mid   = Vector((0.0, -0.30, -0.35))
p_end   = Vector((0.0,  0.01, -0.01))

def get_stem_point(t):
    return ((1 - t) ** 2) * p_start + 2 * (1 - t) * t * p_mid + (t ** 2) * p_end

def get_stem_tangent(t):
    tangent = 2 * (1 - t) * (p_mid - p_start) + 2 * t * (p_end - p_mid)
    return tangent.normalized()

prev_ring = []
num_prof = 10

for i in range(stem_steps + 1):
    t = i / stem_steps
    pos = get_stem_point(t)
    tangent = get_stem_tangent(t)
    
    normal = Vector((1.0, 0.0, 0.0))
    binormal = tangent.cross(normal).normalized()
    normal = binormal.cross(tangent).normalized()
    
    rad_x = 0.018 * (1.0 - 0.45 * t)
    rad_z = 0.014 * (1.0 - 0.45 * t)
    
    ring_verts = []
    for j in range(num_prof):
        angle = (j / num_prof) * math.tau
        lx = rad_x * math.cos(angle)
        lz = rad_z * math.sin(angle)
        
        # Flatten/groove the upper surface of petiole (C-shaped cross section)
        if lz > 0:
            lz *= 0.55
            
        pt = pos + (normal * lx) + (binormal * lz)
        v = bm_p.verts.new(pt)
        ring_verts.append(v)
        
    if prev_ring:
        for j in range(num_prof):
            next_j = (j + 1) % num_prof
            bm_p.faces.new((prev_ring[j], prev_ring[next_j], ring_verts[next_j], ring_verts[j]))
            
    prev_ring = ring_verts
    
    # Small lateral teeth/spines along lower petiole margins
    if 0.15 < t < 0.80 and (i % 2 == 0):
        for side in [-1, 1]:
            spine_base = pos + (normal * (rad_x * side))
            spine_tip = spine_base + (normal * (0.010 * side)) + (tangent * 0.006) - (binormal * 0.003)
            
            v_b1 = bm_p.verts.new(spine_base + binormal * 0.004)
            v_b2 = bm_p.verts.new(spine_base - binormal * 0.004)
            v_tip = bm_p.verts.new(spine_tip)
            bm_p.faces.new((v_b1, v_b2, v_tip))

bm_p.to_mesh(petiole_mesh)
bm_p.free()

# ---------------------------------------------------------
# 3. GENERATE HASTULA (CENTRAL CREST)
# ---------------------------------------------------------
hastula_mesh = bpy.data.meshes.new("Hastula_Mesh")
hastula_obj = bpy.data.objects.new("Hastula", hastula_mesh)
bpy.context.collection.objects.link(hastula_obj)

bm_h = bmesh.new()

# Triangular hastula crest sitting at petiole-blade junction
h_center = Vector((0.0, 0.015, 0.010))
h_w = 0.035
h_l = 0.045
h_h = 0.016

v0 = bm_h.verts.new(h_center + Vector((-h_w, -0.015, -0.005)))
v1 = bm_h.verts.new(h_center + Vector((h_w, -0.015, -0.005)))
v2 = bm_h.verts.new(h_center + Vector((0.0, h_l, -0.005)))
v_top = bm_h.verts.new(h_center + Vector((0.0, 0.01, h_h)))

bm_h.faces.new((v0, v1, v_top))
bm_h.faces.new((v1, v2, v_top))
bm_h.faces.new((v2, v0, v_top))
bm_h.faces.new((v0, v2, v1))

bm_h.to_mesh(hastula_mesh)
bm_h.free()

# ---------------------------------------------------------
# 4. MODIFIERS & FINAL ASSEMBLY
# ---------------------------------------------------------
# Apply Solidify to give realistic thin leaf thickness
mod_sol = blade_obj.modifiers.new(name="Solidify", type='SOLIDIFY')
mod_sol.thickness = 0.0012
mod_sol.offset = 0.0

# Apply Subdivision surface for smooth ribbon curvature
mod_sub = blade_obj.modifiers.new(name="Subsurf", type='SUBSURF')
mod_sub.levels = 1
mod_sub.render_levels = 1

mod_p_sub = petiole_obj.modifiers.new(name="Subsurf", type='SUBSURF')
mod_p_sub.levels = 1

# Join components into single cohesive object
bpy.ops.object.select_all(action='DESELECT')
blade_obj.select_set(True)
petiole_obj.select_set(True)
hastula_obj.select_set(True)
bpy.context.view_layer.objects.active = blade_obj

bpy.ops.object.join()

final_obj = bpy.context.active_object
final_obj.name = "Fan_Palm_Leaf"

# Set smooth shading across polygons
for poly in final_obj.data.polygons:
    poly.use_smooth = True

# Select final object
bpy.ops.object.select_all(action='DESELECT')
final_obj.select_set(True)
bpy.context.view_layer.objects.active = final_obj
