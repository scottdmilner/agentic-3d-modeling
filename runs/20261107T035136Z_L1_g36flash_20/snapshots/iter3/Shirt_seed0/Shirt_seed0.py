import bpy
import bmesh
import math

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

# --- A. PARAMETRIC TORSO SHAPING (SOFT NATURAL CLOTH) ---
y_hem = -0.45
y_waist = -0.15
y_armpit = 0.02
y_shoulder = 0.20

w_hem = 0.28
w_waist = 0.25
w_chest = 0.27
w_shoulder = 0.40

neck_cx, neck_cy = 0.0, 0.16
neck_rx, neck_ry = 0.125, 0.08

def get_torso_width(v):
    if v < 0.45:
        t = v / 0.45
        return w_hem + (w_waist - w_hem) * math.sin(t * math.pi * 0.5)
    elif v < 0.70:
        t = (v - 0.45) / 0.25
        return w_waist + (w_chest - w_waist) * math.sin(t * math.pi * 0.5)
    else:
        t = (v - 0.70) / 0.30
        return w_chest + (w_shoulder - w_chest) * (t ** 0.85)

def get_torso_y(u, v):
    y_base = y_hem + v * (y_shoulder - y_hem)
    # Curved bottom hem
    hem_curve = -0.018 * (1.0 - u * u) * max(0.0, 1.0 - v * 2.5)
    # Sloping natural shoulder profile
    shoulder_slope = -0.03 * (abs(u) ** 1.5) * max(0.0, (v - 0.6) / 0.4)
    return y_base + hem_curve + shoulder_slope

def get_torso_z(u, v, x_pos, y_pos):
    edge_taper = math.cos(u * math.pi * 0.48)
    z_base = 0.016 * edge_taper * (1.0 - 0.25 * ((v - 0.5) ** 2))
    fold1 = 0.003 * math.sin(v * math.pi * 2.5) * math.cos(u * math.pi * 1.5)
    fold2 = 0.002 * math.cos(v * math.pi * 4.0 + u * 2.0)
    return max(0.001, z_base + fold1 + fold2)

nx_t = 35
ny_t = 45

torso_verts = {}
vert_inside_neck = {}

for j in range(ny_t):
    v = j / (ny_t - 1)
    for i in range(nx_t):
        u = (i / (nx_t - 1)) * 2.0 - 1.0
        
        w = get_torso_width(v)
        x = u * w
        y = get_torso_y(u, v)
        
        dx = (x - neck_cx) / neck_rx
        dy = (y - neck_cy) / neck_ry
        dist_n = math.sqrt(dx * dx + dy * dy)
        
        inside = (dist_n < 0.96)
        vert_inside_neck[(i, j)] = inside
        
        if dist_n < 1.0 and dist_n > 0.001:
            scale = 1.0 / dist_n
            x_pos = neck_cx + (x - neck_cx) * scale
            y_pos = neck_cy + (y - neck_cy) * scale
        else:
            x_pos = x
            y_pos = y
            
        z = get_torso_z(u, v, x_pos, y_pos)
        
        vert = bm.verts.new((x_pos, y_pos, z))
        torso_verts[(i, j)] = vert

# Add Torso Faces
for j in range(ny_t - 1):
    v_val = j / (ny_t - 1)
    is_hem = (v_val < 0.08)
    mat_idx = 1 if is_hem else 0
    
    for i in range(nx_t - 1):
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

# --- B. RIBBED COLLAR TRIM RING ---
n_collar = 48
rx_in, ry_in = neck_rx * 0.82, neck_ry * 0.82
rx_out, ry_out = neck_rx * 1.02, neck_ry * 1.02

collar_in_verts = []
collar_out_verts = []

for i in range(n_collar):
    angle = (i / n_collar) * 2.0 * math.pi
    cos_a = math.cos(angle)
    sin_a = math.sin(angle)
    
    xi = neck_cx + rx_in * cos_a
    yi = neck_cy + ry_in * sin_a
    zi = 0.015 + 0.002 * math.sin(2.0 * angle)
    
    xo = neck_cx + rx_out * cos_a
    yo = neck_cy + ry_out * sin_a
    zo = 0.008 + 0.002 * math.sin(2.0 * angle)
    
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

# --- C. SMOOTH INTEGRATED SLEEVES (RAISED FROM BODY) ---
def build_sleeve(side_sign):
    ns_len = 30
    ns_w = 16
    sleeve_verts = {}
    
    for s_idx in range(ns_len):
        s = s_idx / (ns_len - 1)
        
        # Upper edge curve (shoulder tip to cuff top)
        x_top = side_sign * (0.40 + s * 0.28)
        y_top = 0.17 - s * 0.14 - 0.015 * math.sin(s * math.pi)
        
        # Lower edge curve (armpit to cuff bottom)
        x_bot = side_sign * (0.27 + s * 0.31)
        y_bot = 0.02 - s * 0.12 - 0.010 * math.sin(s * math.pi)
        
        # Raised arm elevation
        z_shoulder = 0.010
        z_lift = 0.028 * math.sin(s * math.pi)
        
        for t_idx in range(ns_w):
            t = t_idx / (ns_w - 1)
            
            x = (1.0 - t) * x_bot + t * x_top
            y = (1.0 - t) * y_bot + t * y_top
            
            # Smooth cylindrical arch cross-section
            z_arch = 0.016 * math.sin(t * math.pi)
            
            # Gentle broad fabric drape fold along sleeve
            z_fold = 0.0025 * math.sin(s * math.pi * 2.0) * math.sin(t * math.pi)
            
            z = z_shoulder + z_lift + z_arch + z_fold
            
            vert = bm.verts.new((x, y, z))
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

# --- D. WELD AND FINISH MESH ---
bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=0.014)

bm.to_mesh(mesh)
bm.free()

# Smooth shading
mesh.polygons.foreach_set('use_smooth', [True] * len(mesh.polygons))

# Solidify Modifier for cloth thickness
mod_sol = obj.modifiers.new(name="Solidify", type='SOLIDIFY')
mod_sol.thickness = 0.003
mod_sol.offset = -1.0

# Subdivision Surface Modifier for clean continuous fabric curvature
mod_sub = obj.modifiers.new(name="Subdivision", type='SUBSURF')
mod_sub.levels = 2
mod_sub.render_levels = 2
