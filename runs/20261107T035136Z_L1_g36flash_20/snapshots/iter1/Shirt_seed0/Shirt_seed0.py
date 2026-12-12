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
    
    tex_wave = nodes_t.new('ShaderNodeTexWave')
    if 'Scale' in tex_wave.inputs:
        tex_wave.inputs['Scale'].default_value = 60.0
    if 'Distortion' in tex_wave.inputs:
        tex_wave.inputs['Distortion'].default_value = 1.5
    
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

# Torso outline shape parameters
y_min, y_max = -0.44, 0.28
neck_cx, neck_cy = 0.0, 0.19
neck_rx, neck_ry = 0.11, 0.075

def get_body_width(y):
    if y < 0.04:
        # Waist and bottom hem curve
        t = (y - (-0.44)) / 0.48
        t = max(0.0, min(1.0, t))
        return 0.26 - 0.02 * math.sin(t * math.pi)
    elif y < 0.18:
        # Armhole opening curve widening out to shoulder tip
        t = (y - 0.04) / 0.14
        t = max(0.0, min(1.0, t))
        return 0.26 + 0.16 * math.sin(t * math.pi * 0.5)
    else:
        # Shoulder slope tapering downward toward sleeve tip
        t = (y - 0.18) / 0.10
        t = max(0.0, min(1.0, t))
        return 0.42 - 0.29 * t

# --- A. BUILD TORSO WITH HOLLOW NECKLINE CUTOUT ---
nx_t = 33
ny_t = 41
torso_verts = {}
vert_inside_neck = {}

for j in range(ny_t):
    v = j / (ny_t - 1)
    y = y_min + v * (y_max - y_min)
    w = get_body_width(y)
    
    for i in range(nx_t):
        u = i / (nx_t - 1)
        x = (u - 0.5) * 2.0 * w
        
        # Check distance to neck ellipse
        dx = (x - neck_cx) / neck_rx
        dy = (y - neck_cy) / neck_ry
        dist_n = math.sqrt(dx * dx + dy * dy)
        
        inside = (dist_n < 0.98)
        vert_inside_neck[(i, j)] = inside
        
        # Project neck boundary vertices neatly around the hole
        if dist_n < 1.0 and dist_n > 0.0001:
            scale = 1.0 / dist_n
            x_pos = neck_cx + (x - neck_cx) * scale
            y_pos = neck_cy + (y - neck_cy) * scale
        else:
            x_pos = x
            y_pos = y
            
        # Draping cloth Z-profile with natural subtle folds
        z_base = 0.008 * (1.0 - (x_pos / (w + 0.001))**2) * (1.0 - ((y_pos - 0.0) / 0.45)**2)
        z_fold = 0.003 * math.sin(18.0 * x_pos + 14.0 * y_pos) * math.cos(8.0 * x_pos - 12.0 * y_pos)
        z_fold += 0.002 * math.sin(30.0 * y_pos)
        z = max(0.001, z_base + z_fold)
        
        vert = bm.verts.new((x_pos, y_pos, z))
        torso_verts[(i, j)] = vert

# Add Torso Faces (Skipping faces inside the neck hole cutout)
for j in range(ny_t - 1):
    v_curr = j / (ny_t - 1)
    y_curr = y_min + v_curr * (y_max - y_min)
    is_hem = (y_curr < -0.40)
    mat_idx = 1 if is_hem else 0
    
    for i in range(nx_t - 1):
        # Skip quads that lie completely inside the hollow neckline
        in_1 = vert_inside_neck[(i, j)]
        in_2 = vert_inside_neck[(i + 1, j)]
        in_3 = vert_inside_neck[(i + 1, j + 1)]
        in_4 = vert_inside_neck[(i, j + 1)]
        
        if in_1 and in_2 and in_3 and in_4:
            continue
            
        v1 = torso_verts[(i, j)]
        v2 = torso_verts[(i + 1, j)]
        v3 = torso_verts[(i + 1, j + 1)]
        v4 = torso_verts[(i, j + 1)]
        
        if len({v1, v2, v3, v4}) == 4:
            try:
                face = bm.faces.new((v1, v2, v3, v4))
                face.material_index = mat_idx
            except ValueError:
                pass

# --- B. BUILD RIBBED COLLAR TRIM RING ---
n_collar = 48
rx_in, ry_in = 0.095, 0.062
rx_out, ry_out = 0.115, 0.078

collar_in_verts = []
collar_out_verts = []

for i in range(n_collar):
    angle = (i / n_collar) * 2.0 * math.pi
    cos_a = math.cos(angle)
    sin_a = math.sin(angle)
    
    xi = neck_cx + rx_in * cos_a
    yi = neck_cy + ry_in * sin_a
    zi = 0.014 + 0.002 * math.sin(3.0 * angle)
    
    xo = neck_cx + rx_out * cos_a
    yo = neck_cy + ry_out * sin_a
    zo = 0.007 + 0.002 * math.sin(3.0 * angle)
    
    collar_in_verts.append(bm.verts.new((xi, yi, zi)))
    collar_out_verts.append(bm.verts.new((xo, yo, zo)))

for i in range(n_collar):
    i_next = (i + 1) % n_collar
    v1 = collar_in_verts[i]
    v2 = collar_out_verts[i]
    v3 = collar_out_verts[i_next]
    v4 = collar_in_verts[i_next]
    
    face = bm.faces.new((v1, v2, v3, v4))
    face.material_index = 1

# --- C. BUILD SMOOTH INTEGRATED SLEEVES (RAISED FROM BODY) ---
def build_sleeve(side_sign):
    ns_len = 28
    ns_w = 14
    sleeve_verts = {}
    
    for s_idx in range(ns_len):
        s = s_idx / (ns_len - 1)
        
        # Upper edge curve (shoulder tip to cuff top)
        x_top = side_sign * (0.42 + s * 0.30)
        y_top = 0.18 - s * 0.20 - 0.02 * math.sin(s * math.pi)
        
        # Lower edge curve (armpit to cuff bottom)
        x_bot = side_sign * (0.26 + s * 0.39)
        y_bot = 0.04 - s * 0.16 - 0.015 * math.sin(s * math.pi)
        
        # Elevated Z-profile: raised arms mid-sleeve above flat body plane
        z_shoulder = 0.010
        z_raise = 0.038 * math.sin((s ** 0.8) * math.pi)
        
        for t_idx in range(ns_w):
            t = t_idx / (ns_w - 1)
            
            x = (1.0 - t) * x_top + t * x_bot
            y = (1.0 - t) * y_top + t * y_bot
            
            # Smooth cross-sectional fabric arching and wrinkles
            z_arch = 0.014 * math.sin(t * math.pi)
            z_fold = 0.003 * math.sin(24.0 * s + 5.0 * t) + 0.002 * math.cos(14.0 * s)
            
            z = z_shoulder + z_raise + z_arch + z_fold
            
            vert = bm.verts.new((x, y, z))
            sleeve_verts[(s_idx, t_idx)] = vert
            
    # Add Sleeve Faces
    for s_idx in range(ns_len - 1):
        s_val = s_idx / (ns_len - 1)
        is_cuff = (s_val > 0.86)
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

# --- D. WELD AND FINISH MESH ---
# Merge coincident seam vertices along armholes and collar ring for single continuous topology
bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=0.012)

bm.to_mesh(mesh)
bm.free()

# Smooth shading
mesh.polygons.foreach_set('use_smooth', [True] * len(mesh.polygons))

# Solidify Modifier for realistic fabric thickness
mod_sol = obj.modifiers.new(name="Solidify", type='SOLIDIFY')
mod_sol.thickness = 0.0035
mod_sol.offset = -1.0

# Subdivision Surface Modifier for smooth organic cloth curvature
mod_sub = obj.modifiers.new(name="Subdivision", type='SUBSURF')
mod_sub.levels = 2
mod_sub.render_levels = 2