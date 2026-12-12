import bpy
import bmesh
import math
from mathutils import Vector

# ---------------------------------------------------------
# Clear default scene
# ---------------------------------------------------------
bpy.ops.wm.read_factory_settings(use_empty=True)

# ---------------------------------------------------------
# Procedural Material Creation: Rich Dark Wood Grain
# ---------------------------------------------------------
def create_dark_wood_material():
    mat = bpy.data.materials.new(name="Rich_Dark_Wood")
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    links = mat.node_tree.links
    nodes.clear()
    
    # Material Output
    node_output = nodes.new(type='ShaderNodeOutputMaterial')
    node_output.location = (600, 0)
    
    # Principled BSDF
    node_bsdf = nodes.new(type='ShaderNodeBsdfPrincipled')
    node_bsdf.location = (300, 0)
    node_bsdf.inputs['Roughness'].default_value = 0.32
    
    # Texture Coordinate
    node_tex_coord = nodes.new(type='ShaderNodeTexCoord')
    node_tex_coord.location = (-600, 0)
    
    # Mapping
    node_mapping = nodes.new(type='ShaderNodeMapping')
    node_mapping.location = (-400, 0)
    node_mapping.inputs['Scale'].default_value = (1.2, 4.0, 0.8)
    
    # Wave Texture (Wood grain lines)
    node_wave = nodes.new(type='ShaderNodeTexWave')
    node_wave.location = (-200, 100)
    node_wave.wave_type = 'RINGS'
    node_wave.rings_direction = 'Z'
    node_wave.inputs['Scale'].default_value = 10.0
    node_wave.inputs['Distortion'].default_value = 3.2
    node_wave.inputs['Detail'].default_value = 4.0
    node_wave.inputs['Detail Scale'].default_value = 1.5
    
    # ColorRamp for rich dark espresso/walnut tone
    node_ramp = nodes.new(type='ShaderNodeValToRGB')
    node_ramp.location = (0, 100)
    
    # Dark espresso base & warmer dark brown grain
    node_ramp.color_ramp.elements[0].position = 0.0
    node_ramp.color_ramp.elements[0].color = (0.035, 0.018, 0.008, 1.0)
    node_ramp.color_ramp.elements[1].position = 1.0
    node_ramp.color_ramp.elements[1].color = (0.12, 0.065, 0.028, 1.0)
    
    # Connect Shader Nodes
    links.new(node_tex_coord.outputs['Object'], node_mapping.inputs['Vector'])
    links.new(node_mapping.outputs['Vector'], node_wave.inputs['Vector'])
    links.new(node_wave.outputs['Color'], node_ramp.inputs['Fac'])
    links.new(node_ramp.outputs['Color'], node_bsdf.inputs['Base Color'])
    links.new(node_bsdf.outputs['BSDF'], node_output.inputs['Surface'])
    
    return mat

# ---------------------------------------------------------
# BMesh Primitive Helpers
# ---------------------------------------------------------
def add_box(bm, min_pt, max_pt):
    x0, y0, z0 = min_pt
    x1, y1, z1 = max_pt
    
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

# ---------------------------------------------------------
# Drawer Component Geometry Generation
# ---------------------------------------------------------
def add_front_panel(bm, W, D, T, H_front):
    half_w = W / 2.0
    y_front = -D / 2.0
    y_back = -D / 2.0 + T
    
    n_fingers = 5
    h_finger = H_front / n_fingers
    t_finger = T
    
    for k in range(n_fingers):
        z0 = k * h_finger
        z1 = (k + 1) * h_finger
        
        # Interlocking box joints: odd fingers extend to full width
        if k % 2 == 1:
            x_min = -half_w
            x_max = half_w
        else:
            x_min = -half_w + t_finger
            x_max = half_w - t_finger
            
        if k == n_fingers - 1:
            # Top tier featuring an ergonomic routed finger scoop cutout
            add_scooped_top_tier(bm, x_min, x_max, y_front, y_back, z0, z1)
        else:
            add_box(bm, (x_min, y_front, z0), (x_max, y_back, z1))

def add_scooped_top_tier(bm, x_min, x_max, y0, y1, z0, z1):
    scoop_w = 0.075
    scoop_depth = 0.018
    
    x_coords = [x_min]
    if -scoop_w > x_min:
        x_coords.append(-scoop_w)
    
    n_scoop = 12
    for i in range(1, n_scoop):
        x_val = -scoop_w + (2.0 * scoop_w * i / n_scoop)
        if x_min < x_val < x_max:
            x_coords.append(x_val)
            
    if scoop_w < x_max:
        x_coords.append(scoop_w)
    x_coords.append(x_max)
    
    x_coords = sorted(list(set([round(x, 6) for x in x_coords])))
    
    for i in range(len(x_coords) - 1):
        xa = x_coords[i]
        xb = x_coords[i+1]
        
        za_top = z1
        if abs(xa) < scoop_w:
            t = xa / scoop_w
            za_top = z1 - scoop_depth * ((1.0 - t*t)**2)
            
        zb_top = z1
        if abs(xb) < scoop_w:
            t = xb / scoop_w
            zb_top = z1 - scoop_depth * ((1.0 - t*t)**2)
            
        v0 = bm.verts.new((xa, y0, z0))
        v1 = bm.verts.new((xb, y0, z0))
        v2 = bm.verts.new((xb, y1, z0))
        v3 = bm.verts.new((xa, y1, z0))
        
        v4 = bm.verts.new((xa, y0, za_top))
        v5 = bm.verts.new((xb, y0, zb_top))
        v6 = bm.verts.new((xb, y1, zb_top))
        v7 = bm.verts.new((xa, y1, za_top))
        
        bm.faces.new((v3, v2, v1, v0))
        bm.faces.new((v4, v5, v6, v7))
        bm.faces.new((v0, v1, v5, v4))
        bm.faces.new((v1, v2, v6, v5))
        bm.faces.new((v2, v3, v7, v6))
        bm.faces.new((v3, v0, v4, v7))

def add_back_panel(bm, W, D, T, H_back):
    half_w = W / 2.0
    y_front = D / 2.0 - T
    y_back = D / 2.0
    
    n_fingers = 10
    h_finger = H_back / n_fingers
    t_finger = T
    
    for k in range(n_fingers):
        z0 = k * h_finger
        z1 = (k + 1) * h_finger
        
        if k % 2 == 0:
            x_min = -half_w
            x_max = half_w
        else:
            x_min = -half_w + t_finger
            x_max = half_w - t_finger
            
        if k == 0:
            # Undermount drawer slide clearance notches on bottom back edge
            notch_w = 0.035
            notch_x_left = -half_w + 0.045
            notch_x_right = half_w - 0.045 - notch_w
            
            add_box(bm, (x_min, y_front, z0), (notch_x_left, y_back, z1))
            add_box(bm, (notch_x_left + notch_w, y_front, z0), (notch_x_right, y_back, z1))
            add_box(bm, (notch_x_right + notch_w, y_front, z0), (x_max, y_back, z1))
        else:
            add_box(bm, (x_min, y_front, z0), (x_max, y_back, z1))

def add_side_wall(bm, W, D, T, H_front, H_back, is_left=True):
    half_w = W / 2.0
    if is_left:
        x_min = -half_w
        x_max = -half_w + T
    else:
        x_min = half_w - T
        x_max = half_w
        
    y_front_end = -D / 2.0
    y_front_inner = -D / 2.0 + T
    y_back_inner = D / 2.0 - T
    y_back_end = D / 2.0
    
    # 1. Front Interlocking Fingers
    n_fingers_front = 5
    h_f = H_front / n_fingers_front
    for k in range(n_fingers_front):
        if k % 2 == 0:
            z0 = k * h_f
            z1 = (k + 1) * h_f
            add_box(bm, (x_min, y_front_end, z0), (x_max, y_front_inner, z1))
            
    # 2. Back Interlocking Fingers
    n_fingers_back = 10
    h_b = H_back / n_fingers_back
    for k in range(n_fingers_back):
        if k % 2 == 1:
            z0 = k * h_b
            z1 = (k + 1) * h_b
            add_box(bm, (x_min, y_back_inner, z0), (x_max, y_back_end, z1))
            
    # 3. Curved Side Wall Profile (smooth rise from short front to tall back)
    n_steps = 24
    y_coords = [y_front_inner + (i / n_steps) * (y_back_inner - y_front_inner) for i in range(n_steps + 1)]
    
    def side_profile_z(y):
        t_y = (y - y_front_inner) / (y_back_inner - y_front_inner)
        if t_y < 0.18:
            return H_front
        elif t_y > 0.75:
            return H_back
        else:
            s = (t_y - 0.18) / (0.75 - 0.18)
            sc = s * s * (3.0 - 2.0 * s)
            return H_front + sc * (H_back - H_front)
            
    for i in range(n_steps):
        ya = y_coords[i]
        yb = y_coords[i+1]
        za = side_profile_z(ya)
        zb = side_profile_z(yb)
        
        v0 = bm.verts.new((x_min, ya, 0.0))
        v1 = bm.verts.new((x_max, ya, 0.0))
        v2 = bm.verts.new((x_max, yb, 0.0))
        v3 = bm.verts.new((x_min, yb, 0.0))
        
        v4 = bm.verts.new((x_min, ya, za))
        v5 = bm.verts.new((x_max, ya, za))
        v6 = bm.verts.new((x_max, yb, zb))
        v7 = bm.verts.new((x_min, yb, zb))
        
        bm.faces.new((v3, v2, v1, v0))
        bm.faces.new((v4, v5, v6, v7))
        bm.faces.new((v0, v1, v5, v4))
        bm.faces.new((v1, v2, v6, v5))
        bm.faces.new((v2, v3, v7, v6))
        bm.faces.new((v3, v0, v4, v7))

def add_bottom_panel(bm, W, D, T):
    half_w = W / 2.0
    half_d = D / 2.0
    dado_depth = 0.005 # dado groove depth into walls
    
    x_min = -half_w + T - dado_depth
    x_max = half_w - T + dado_depth
    y_min = -half_d + T - dado_depth
    y_max = half_d - T + dado_depth
    
    z0 = 0.010
    z1 = 0.017
    
    add_box(bm, (x_min, y_min, z0), (x_max, y_max, z1))

def add_internal_dividers(bm, W, D, T):
    half_w = W / 2.0
    half_d = D / 2.0
    
    div_t = 0.007
    z_bot = 0.017
    
    # Longitudinal main divider
    x_div_main = -0.04
    y_start = -half_d + T
    y_end = half_d - T
    z_top_main = 0.065
    
    add_box(bm, (x_div_main - div_t/2, y_start, z_bot), (x_div_main + div_t/2, y_end, z_top_main))
    
    # Right side cross dividers
    add_box(bm, (x_div_main + div_t/2, -0.08 - div_t/2, z_bot), (half_w - T, -0.08 + div_t/2, 0.058))
    add_box(bm, (x_div_main + div_t/2, 0.08 - div_t/2, z_bot), (half_w - T, 0.08 + div_t/2, 0.058))
    
    # Left side cross divider
    add_box(bm, (-half_w + T, 0.0 - div_t/2, z_bot), (x_div_main - div_t/2, 0.0 + div_t/2, 0.055))
    
    # Front-left slanted organizer insert slats
    for k in range(3):
        y_c = -half_d + T + 0.045 + k * 0.038
        
        v0 = bm.verts.new((-half_w + T + 0.008, y_c, z_bot))
        v1 = bm.verts.new((x_div_main - div_t/2 - 0.008, y_c, z_bot))
        v2 = bm.verts.new((x_div_main - div_t/2 - 0.008, y_c + 0.014, z_bot + 0.024))
        v3 = bm.verts.new((-half_w + T + 0.008, y_c + 0.014, z_bot + 0.024))
        
        v4 = bm.verts.new((-half_w + T + 0.008, y_c - 0.006, z_bot))
        v5 = bm.verts.new((x_div_main - div_t/2 - 0.008, y_c - 0.006, z_bot))
        v6 = bm.verts.new((x_div_main - div_t/2 - 0.008, y_c + 0.008, z_bot + 0.024))
        v7 = bm.verts.new((-half_w + T + 0.008, y_c + 0.008, z_bot + 0.024))
        
        bm.faces.new((v3, v2, v1, v0))
        bm.faces.new((v4, v5, v6, v7))
        bm.faces.new((v0, v1, v5, v4))
        bm.faces.new((v1, v2, v6, v5))
        bm.faces.new((v2, v3, v7, v6))
        bm.faces.new((v3, v0, v4, v7))

def add_under_runners(bm, W, D, T):
    half_w = W / 2.0
    half_d = D / 2.0
    
    runner_w = 0.022
    runner_h = 0.008
    
    add_box(bm, (-half_w, -half_d + 0.01, -runner_h), (-half_w + runner_w, half_d - 0.01, 0.0))
    add_box(bm, (half_w - runner_w, -half_d + 0.01, -runner_h), (half_w, half_d - 0.01, 0.0))

# ---------------------------------------------------------
# Build Object
# ---------------------------------------------------------
W = 0.44      # Drawer Width (X)
D = 0.50      # Drawer Depth (Y)
T = 0.015     # Panel Thickness
H_front = 0.070  # Short Front Panel Height
H_back = 0.160   # Tall Back Panel Height

bm = bmesh.new()

add_front_panel(bm, W, D, T, H_front)
add_back_panel(bm, W, D, T, H_back)
add_side_wall(bm, W, D, T, H_front, H_back, is_left=True)
add_side_wall(bm, W, D, T, H_front, H_back, is_left=False)
add_bottom_panel(bm, W, D, T)
add_internal_dividers(bm, W, D, T)
add_under_runners(bm, W, D, T)

# Merge coincident vertices along joints cleanly
bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=0.0002)

mesh_data = bpy.data.meshes.new("Cabinet_Drawer_Box_Mesh")
bm.to_mesh(mesh_data)
bm.free()

obj = bpy.data.objects.new("Cabinet_Drawer_Box", mesh_data)
bpy.context.collection.objects.link(obj)

# Smooth shading & Normal handling
for poly in mesh_data.polygons:
    poly.use_smooth = True

# Apply Bevel Modifier for natural wooden edges
bevel_mod = obj.modifiers.new(name="Wood_Bevel", type='BEVEL')
bevel_mod.width = 0.0012
bevel_mod.segments = 3
bevel_mod.limit_method = 'ANGLE'
bevel_mod.angle_limit = math.radians(35)

# Assign procedural wood grain material
wood_mat = create_dark_wood_material()
obj.data.materials.append(wood_mat)

# Center object and set active
bpy.context.view_layer.objects.active = obj
obj.select_set(True)