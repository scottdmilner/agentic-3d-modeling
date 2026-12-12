import bpy
import bmesh
import math
import numpy as np

# 1. Clear existing scene objects
if bpy.context.object and bpy.context.object.mode != 'OBJECT':
    bpy.ops.object.mode_set(mode='OBJECT')
bpy.ops.object.select_all(action='SELECT')
bpy.ops.object.delete(confirm=False)

# 2. Setup Materials
# Base blush pink fabric material
mat_pink = bpy.data.materials.new(name="BlushPink_Fabric")
mat_pink.use_nodes = True
nodes_p = mat_pink.node_tree.nodes
bsdf_p = nodes_p.get("Principled BSDF")
if bsdf_p:
    bsdf_p.inputs['Base Color'].default_value = (0.92, 0.70, 0.73, 1.0)
    bsdf_p.inputs['Roughness'].default_value = 0.65

# Dark patterned trim material
mat_trim = bpy.data.materials.new(name="Dark_Trim")
mat_trim.use_nodes = True
nodes_t = mat_trim.node_tree.nodes
links_t = mat_trim.node_tree.links
bsdf_t = nodes_t.get("Principled BSDF")

if bsdf_t:
    bsdf_t.inputs['Base Color'].default_value = (0.10, 0.09, 0.12, 1.0)
    bsdf_t.inputs['Roughness'].default_value = 0.5
    
    # Micro wave/pattern texture for dark trim
    tex_wave = nodes_t.new('ShaderNodeTexWave')
    if 'Scale' in tex_wave.inputs:
        tex_wave.inputs['Scale'].default_value = 50.0
    if 'Distortion' in tex_wave.inputs:
        tex_wave.inputs['Distortion'].default_value = 1.2
    
    val_to_rgb = nodes_t.new('ShaderNodeValToRGB')
    val_to_rgb.color_ramp.elements[0].color = (0.07, 0.06, 0.08, 1.0)
    val_to_rgb.color_ramp.elements[1].color = (0.18, 0.15, 0.19, 1.0)
    
    links_t.new(tex_wave.outputs['Color'], val_to_rgb.inputs['Fac'])
    links_t.new(val_to_rgb.outputs['Color'], bsdf_t.inputs['Base Color'])

# 3. Create Mesh and Object
mesh = bpy.data.meshes.new("ShirtMesh")
obj = bpy.data.objects.new("Shirt", mesh)
bpy.context.collection.objects.link(obj)

obj.data.materials.append(mat_pink)
obj.data.materials.append(mat_trim)

bm = bmesh.new()

# Function for body contour width
def get_body_width(y):
    if y < -0.05:
        t = (y - (-0.35)) / 0.30
        return 0.24 - 0.025 * math.sin(max(0.0, min(1.0, t)) * math.pi)
    elif y < 0.15:
        t = (y - (-0.05)) / 0.20
        return 0.215 + 0.035 * t
    else:
        t = (y - 0.15) / 0.15
        return 0.25 + 0.02 * t

# --- A. BUILD TORSO ---
nx_t = 36
ny_t = 44
y_min, y_max = -0.35, 0.30
neck_cx, neck_cy = 0.0, 0.20
neck_rx, neck_ry = 0.09, 0.062

torso_verts = {}

for j in range(ny_t):
    v = j / (ny_t - 1)
    y = y_min + v * (y_max - y_min)
    w = get_body_width(y)
    
    for i in range(nx_t):
        u = i / (nx_t - 1)
        x = (u - 0.5) * 2.0 * w
        
        # Smoothly deform grid around neck hole opening
        dx = x / neck_rx
        dy = (y - neck_cy) / neck_ry
        dist_n = math.sqrt(dx * dx + dy * dy)
        
        if dist_n < 1.0 and dist_n > 0.0001:
            scale = 1.0 / dist_n
            x_pos = x * scale
            y_pos = neck_cy + (y - neck_cy) * scale
        else:
            x_pos = x
            y_pos = y
            
        # Realistic fabric Z-offset and procedural cloth wrinkles
        z_base = 0.010 * (1.0 - (x_pos / (w + 0.001))**2) * (1.0 - ((y_pos - 0.05) / 0.4)**2)
        z_fold = 0.005 * math.sin(26.0 * x_pos + 12.0 * y_pos) * math.cos(10.0 * x_pos - 16.0 * y_pos)
        z_fold += 0.003 * math.sin(40.0 * y_pos)
        z = max(0.0, z_base + z_fold)
        
        vert = bm.verts.new((x_pos, y_pos, z))
        torso_verts[(i, j)] = vert

# Add Torso Faces
for j in range(ny_t - 1):
    v_curr = j / (ny_t - 1)
    y_curr = y_min + v_curr * (y_max - y_min)
    is_hem = (y_curr < -0.32)
    mat_idx = 1 if is_hem else 0
    
    for i in range(nx_t - 1):
        v1 = torso_verts[(i, j)]
        v2 = torso_verts[(i + 1, j)]
        v3 = torso_verts[(i + 1, j + 1)]
        v4 = torso_verts[(i, j + 1)]
        
        # Avoid degenerate boundary quads near neck
        if len({v1, v2, v3, v4}) == 4:
            try:
                face = bm.faces.new((v1, v2, v3, v4))
                face.material_index = mat_idx
            except ValueError:
                pass

# --- B. BUILD SLEEVES (RAISED FROM BODY SURFACE) ---
def build_sleeve(side_sign):
    ns_len = 30
    ns_w = 16
    
    p_start = np.array([side_sign * 0.25, 0.18])
    p_end = np.array([side_sign * 0.74, 0.01])
    
    dir_vec = p_end - p_start
    length = np.linalg.norm(dir_vec)
    dir_unit = dir_vec / length
    perp_unit = np.array([-dir_unit[1], dir_unit[0]])
    
    sleeve_verts = {}
    
    for s_idx in range(ns_len):
        s = s_idx / (ns_len - 1)
        p_center = p_start + s * dir_vec
        
        width = 0.11 * (1.0 - 0.38 * s)
        
        # Raised arms elevation profile (peaks mid-sleeve above the body plane)
        z_raise = 0.045 * math.sin(math.pi * (s**0.75))
        
        for t_idx in range(ns_w):
            t = t_idx / (ns_w - 1)
            t_centered = t - 0.5
            
            p_pos = p_center + t_centered * 2.0 * width * perp_unit
            
            z_arch = 0.012 * math.cos(t_centered * math.pi)
            z_fold = 0.004 * math.sin(34.0 * s + 8.0 * t) + 0.003 * math.cos(20.0 * s)
            
            z = z_raise + z_arch + z_fold
            
            vert = bm.verts.new((p_pos[0], p_pos[1], z))
            sleeve_verts[(s_idx, t_idx)] = vert
            
    # Add Sleeve Faces
    for s_idx in range(ns_len - 1):
        s_val = s_idx / (ns_len - 1)
        is_cuff = (s_val > 0.88)
        mat_idx = 1 if is_cuff else 0
        
        for t_idx in range(ns_w - 1):
            v1 = sleeve_verts[(s_idx, t_idx)]
            v2 = sleeve_verts[(s_idx + 1, t_idx)]
            v3 = sleeve_verts[(s_idx + 1, t_idx + 1)]
            v4 = sleeve_verts[(s_idx, t_idx + 1)]
            
            if len({v1, v2, v3, v4}) == 4:
                try:
                    face = bm.faces.new((v1, v2, v3, v4))
                    face.material_index = mat_idx
                except ValueError:
                    pass

build_sleeve(-1.0) # Left sleeve
build_sleeve(1.0)  # Right sleeve

# --- C. BUILD COLLAR TRIM RING ---
n_ring = 48
r_in_x, r_in_y = 0.088, 0.060
r_out_x, r_out_y = 0.106, 0.078

collar_inner = []
collar_outer = []

for i in range(n_ring):
    angle = (i / n_ring) * 2.0 * math.pi
    cos_a = math.cos(angle)
    sin_a = math.sin(angle)
    
    xi = neck_cx + r_in_x * cos_a
    yi = neck_cy + r_in_y * sin_a
    zi = 0.012 + 0.003 * math.sin(4.0 * angle)
    
    xo = neck_cx + r_out_x * cos_a
    yo = neck_cy + r_out_y * sin_a
    zo = 0.008 + 0.003 * math.sin(4.0 * angle) + 0.002 * math.sin(48.0 * angle)
    
    v_in = bm.verts.new((xi, yi, zi))
    v_out = bm.verts.new((xo, yo, zo))
    
    collar_inner.append(v_in)
    collar_outer.append(v_out)

for i in range(n_ring):
    i_next = (i + 1) % n_ring
    v1 = collar_inner[i]
    v2 = collar_outer[i]
    v3 = collar_outer[i_next]
    v4 = collar_inner[i_next]
    
    face = bm.faces.new((v1, v2, v3, v4))
    face.material_index = 1

# Complete Mesh Construction
bm.to_mesh(mesh)
bm.free()

# Set smooth shading
mesh.polygons.foreach_set('use_smooth', [True] * len(mesh.polygons))

# Solidify Modifier (realistic fabric thickness)
mod_sol = obj.modifiers.new(name="Solidify", type='SOLIDIFY')
mod_sol.thickness = 0.003
mod_sol.offset = -1.0

# Subdivision Surface Modifier (smooth cloth curvature)
mod_sub = obj.modifiers.new(name="Subdivision", type='SUBSURF')
mod_sub.levels = 2
mod_sub.render_levels = 2