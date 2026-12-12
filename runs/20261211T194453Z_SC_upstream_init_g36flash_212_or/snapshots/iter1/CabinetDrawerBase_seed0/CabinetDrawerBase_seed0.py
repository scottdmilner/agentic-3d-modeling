import bpy
import bmesh
import math

# ---------------------------------------------------------
# Clear existing scene
# ---------------------------------------------------------
bpy.ops.wm.read_factory_settings(use_empty=True)

# ---------------------------------------------------------
# Procedural Material: Rich Dark Wood Grain
# ---------------------------------------------------------
def create_dark_wood_material():
    mat = bpy.data.materials.new(name="Rich_Dark_Wood")
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    links = mat.node_tree.links
    nodes.clear()

    node_output = nodes.new(type='ShaderNodeOutputMaterial')
    node_output.location = (600, 0)

    node_bsdf = nodes.new(type='ShaderNodeBsdfPrincipled')
    node_bsdf.location = (300, 0)
    node_bsdf.inputs['Roughness'].default_value = 0.35

    node_tex_coord = nodes.new(type='ShaderNodeTexCoord')
    node_tex_coord.location = (-600, 0)

    node_mapping = nodes.new(type='ShaderNodeMapping')
    node_mapping.location = (-400, 0)
    node_mapping.inputs['Scale'].default_value = (1.5, 6.0, 1.5)

    node_wave = nodes.new(type='ShaderNodeTexWave')
    node_wave.location = (-200, 100)
    node_wave.wave_type = 'RINGS'
    node_wave.rings_direction = 'Y'
    node_wave.inputs['Scale'].default_value = 14.0
    node_wave.inputs['Distortion'].default_value = 3.5
    node_wave.inputs['Detail'].default_value = 3.0

    node_ramp = nodes.new(type='ShaderNodeValToRGB')
    node_ramp.location = (0, 100)

    # Rich dark espresso & deep walnut wood color palette
    elements = node_ramp.color_ramp.elements
    elements[0].position = 0.0
    elements[0].color = (0.012, 0.005, 0.002, 1.0)  # Near-black grain line
    
    el_mid = elements.new(0.45)
    el_mid.color = (0.032, 0.015, 0.006, 1.0)       # Dark espresso base

    elements[1].position = 1.0
    elements[1].color = (0.065, 0.032, 0.012, 1.0) # Rich warm dark walnut

    links.new(node_tex_coord.outputs['Object'], node_mapping.inputs['Vector'])
    links.new(node_mapping.outputs['Vector'], node_wave.inputs['Vector'])
    links.new(node_wave.outputs['Fac'], node_ramp.inputs['Fac'])
    links.new(node_ramp.outputs['Color'], node_bsdf.inputs['Base Color'])
    links.new(node_bsdf.outputs['BSDF'], node_output.inputs['Surface'])

    return mat

# ---------------------------------------------------------
# BMesh Geometry Primitives
# ---------------------------------------------------------
def add_box(bm, min_pt, max_pt):
    x0, y0, z0 = min_pt
    x1, y1, z1 = max_pt
    if x1 <= x0 or y1 <= y0 or z1 <= z0:
        return
        
    v0 = bm.verts.new((x0, y0, z0))
    v1 = bm.verts.new((x1, y0, z0))
    v2 = bm.verts.new((x1, y1, z0))
    v3 = bm.verts.new((x0, y1, z0))
    v4 = bm.verts.new((x0, y0, z1))
    v5 = bm.verts.new((x1, y0, z1))
    v6 = bm.verts.new((x1, y1, z1))
    v7 = bm.verts.new((x0, y1, z1))
    
    bm.faces.new((v3, v2, v1, v0))
    bm.faces.new((v4, v5, v6, v7))
    bm.faces.new((v0, v1, v5, v4))
    bm.faces.new((v1, v2, v6, v5))
    bm.faces.new((v2, v3, v7, v6))
    bm.faces.new((v3, v0, v4, v7))

def add_prism(bm, x0, x1, y0, y1, z0, za_top, zb_top):
    v0 = bm.verts.new((x0, y0, z0))
    v1 = bm.verts.new((x1, y0, z0))
    v2 = bm.verts.new((x1, y1, z0))
    v3 = bm.verts.new((x0, y1, z0))
    
    v4 = bm.verts.new((x0, y0, za_top))
    v5 = bm.verts.new((x1, y0, zb_top))
    v6 = bm.verts.new((x1, y1, zb_top))
    v7 = bm.verts.new((x0, y1, za_top))
    
    bm.faces.new((v3, v2, v1, v0))
    bm.faces.new((v4, v5, v6, v7))
    bm.faces.new((v0, v1, v5, v4))
    bm.faces.new((v1, v2, v6, v5))
    bm.faces.new((v2, v3, v7, v6))
    bm.faces.new((v3, v0, v4, v7))

# ---------------------------------------------------------
# Drawer Box Construction
# ---------------------------------------------------------
W = 0.44         # Overall Width (X)
D = 0.52         # Overall Depth (Y)
T = 0.015        # Wall Board Thickness
H_front = 0.070  # Short Front Panel Height
H_back = 0.160   # Tall Back Panel Height

bm = bmesh.new()
half_w = W / 2.0
half_d = D / 2.0

# 1. Solid Front Panel (with smooth ergonomic top scoop)
y_f0 = -half_d
y_f1 = -half_d + T
n_sub_front = 32
x_coords_f = [-half_w + i * (W / n_sub_front) for i in range(n_sub_front + 1)]

def front_top_z(x):
    scoop_w = 0.085
    if abs(x) < scoop_w:
        t = x / scoop_w
        return H_front - 0.015 * ((1.0 - t*t) ** 2)
    return H_front

for i in range(n_sub_front):
    xa, xb = x_coords_f[i], x_coords_f[i+1]
    add_prism(bm, xa, xb, y_f0, y_f1, 0.0, front_top_z(xa), front_top_z(xb))

# 2. Solid Back Panel (tall panel with slide clearance notches)
y_b0 = half_d - T
y_b1 = half_d
notch_w = 0.035
notch_h = 0.012
x_l_notch = -half_w + 0.04
x_r_notch = half_w - 0.04 - notch_w

add_box(bm, (-half_w, y_b0, 0.0), (x_l_notch, y_b1, notch_h))
add_box(bm, (x_l_notch + notch_w, y_b0, 0.0), (x_r_notch, y_b1, notch_h))
add_box(bm, (x_r_notch + notch_w, y_b0, 0.0), (half_w, y_b1, notch_h))
add_box(bm, (-half_w, y_b0, notch_h), (half_w, y_b1, H_back))

# 3. Smooth Sloped Side Walls
n_sub_side = 32
y_coords_s = [y_f1 + i * ((y_b0 - y_f1) / n_sub_side) for i in range(n_sub_side + 1)]

def side_height(y):
    t = (y - y_f1) / (y_b0 - y_f1)
    if t < 0.12:
        return H_front
    elif t > 0.82:
        return H_back
    else:
        s = (t - 0.12) / (0.82 - 0.12)
        s_curve = s * s * (3.0 - 2.0 * s)
        return H_front + s_curve * (H_back - H_front)

for is_left in [True, False]:
    x0 = -half_w if is_left else half_w - T
    x1 = -half_w + T if is_left else half_w
    for i in range(n_sub_side):
        ya, yb = y_coords_s[i], y_coords_s[i+1]
        za, zb = side_height(ya), side_height(yb)
        add_prism(bm, x0, x1, ya, yb, 0.0, za, zb)

# 4. Bottom Panel
z_bot0, z_bot1 = 0.008, 0.016
dado = 0.004
add_box(bm, (-half_w + T - dado, -half_d + T - dado, z_bot0),
            (half_w - T + dado, half_d - T + dado, z_bot1))

# 5. Internal Storage Compartment Dividers
div_t = 0.006
z_div_bot = z_bot1

# Longitudinal main divider
x_div1 = -0.05
add_box(bm, (x_div1 - div_t/2, -half_d + T, z_div_bot),
            (x_div1 + div_t/2, half_d - T, z_div_bot + 0.052))

# Right side cross dividers
add_box(bm, (x_div1 + div_t/2, -0.09 - div_t/2, z_div_bot),
            (half_w - T, -0.09 + div_t/2, z_div_bot + 0.046))
add_box(bm, (x_div1 + div_t/2, 0.08 - div_t/2, z_div_bot),
            (half_w - T, 0.08 + div_t/2, z_div_bot + 0.046))

# Left side cross divider
add_box(bm, (-half_w + T, 0.01 - div_t/2, z_div_bot),
            (x_div1 - div_t/2, 0.01 + div_t/2, z_div_bot + 0.044))

# Under-drawer runner rails
runner_w = 0.022
runner_h = 0.008
add_box(bm, (-half_w, -half_d + 0.01, -runner_h), (-half_w + runner_w, half_d - 0.01, 0.0))
add_box(bm, (half_w - runner_w, -half_d + 0.01, -runner_h), (half_w, half_d - 0.01, 0.0))

# ---------------------------------------------------------
# Weld and Finalize Mesh
# ---------------------------------------------------------
bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=0.0001)

mesh_data = bpy.data.meshes.new("Drawer_Box_Mesh")
bm.to_mesh(mesh_data)
bm.free()

obj = bpy.data.objects.new("Cabinet_Drawer_Box", mesh_data)
bpy.context.collection.objects.link(obj)

for poly in mesh_data.polygons:
    poly.use_smooth = True

bevel_mod = obj.modifiers.new(name="Bevel", type='BEVEL')
bevel_mod.width = 0.0012
bevel_mod.segments = 2
bevel_mod.limit_method = 'ANGLE'
bevel_mod.angle_limit = math.radians(35)

wood_mat = create_dark_wood_material()
obj.data.materials.append(wood_mat)

bpy.context.view_layer.objects.active = obj
obj.select_set(True)