import bpy
import bmesh
import math

# ---------------------------------------------------------
# Clear default scene
# ---------------------------------------------------------
bpy.ops.wm.read_factory_settings(use_empty=True)

# ---------------------------------------------------------
# Helpers for robust BMesh box primitives
# ---------------------------------------------------------
def add_box(bm, x0, x1, y0, y1, z0, z1):
    """Adds a clean 6-faced solid axis-aligned box with outward normals."""
    v000 = bm.verts.new((x0, y0, z0))
    v100 = bm.verts.new((x1, y0, z0))
    v110 = bm.verts.new((x1, y1, z0))
    v010 = bm.verts.new((x0, y1, z0))
    v001 = bm.verts.new((x0, y0, z1))
    v101 = bm.verts.new((x1, y0, z1))
    v111 = bm.verts.new((x1, y1, z1))
    v011 = bm.verts.new((x0, y1, z1))

    bm.faces.new((v000, v010, v110, v100)) # Bottom (-Z)
    bm.faces.new((v001, v101, v111, v011)) # Top (+Z)
    bm.faces.new((v000, v001, v011, v010)) # Left (-X)
    bm.faces.new((v100, v110, v111, v101)) # Right (+X)
    bm.faces.new((v000, v100, v101, v001)) # Front (-Y)
    bm.faces.new((v010, v011, v111, v110)) # Back (+Y)

def add_trapezoid_box(bm, x0, x1, y0, y1, z0, z1_start, z1_end):
    """Adds a box segment whose top edge slopes from z1_start to z1_end."""
    v000 = bm.verts.new((x0, y0, z0))
    v100 = bm.verts.new((x1, y0, z0))
    v110 = bm.verts.new((x1, y1, z0))
    v010 = bm.verts.new((x0, y1, z0))
    v001 = bm.verts.new((x0, y0, z1_start))
    v101 = bm.verts.new((x1, y0, z1_start))
    v111 = bm.verts.new((x1, y1, z1_end))
    v011 = bm.verts.new((x0, y1, z1_end))

    bm.faces.new((v000, v010, v110, v100)) # Bottom
    bm.faces.new((v001, v101, v111, v011)) # Top
    bm.faces.new((v000, v001, v011, v010)) # Left
    bm.faces.new((v100, v110, v111, v101)) # Right
    bm.faces.new((v000, v100, v101, v001)) # Front
    bm.faces.new((v010, v011, v111, v110)) # Back

# ---------------------------------------------------------
# Procedural Material Creation: Rich Dark Wood Grain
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
    node_mapping.inputs['Scale'].default_value = (1.5, 4.5, 1.0)
    
    node_wave = nodes.new(type='ShaderNodeTexWave')
    node_wave.location = (-200, 100)
    node_wave.wave_type = 'RINGS'
    node_wave.rings_direction = 'Z'
    node_wave.inputs['Scale'].default_value = 8.0
    node_wave.inputs['Distortion'].default_value = 2.8
    node_wave.inputs['Detail'].default_value = 4.0
    node_wave.inputs['Detail Scale'].default_value = 1.5
    
    node_ramp = nodes.new(type='ShaderNodeValToRGB')
    node_ramp.location = (0, 100)
    
    # Dark walnut color ramp
    node_ramp.color_ramp.elements[0].position = 0.0
    node_ramp.color_ramp.elements[0].color = (0.025, 0.012, 0.005, 1.0)
    
    node_ramp.color_ramp.elements[1].position = 0.75
    node_ramp.color_ramp.elements[1].color = (0.095, 0.045, 0.018, 1.0)
    
    el2 = node_ramp.color_ramp.elements.new(1.0)
    el2.color = (0.14, 0.07, 0.03, 1.0)
    
    links.new(node_tex_coord.outputs['Object'], node_mapping.inputs['Vector'])
    links.new(node_mapping.outputs['Vector'], node_wave.inputs['Vector'])
    links.new(node_wave.outputs['Color'], node_ramp.inputs['Fac'])
    links.new(node_ramp.outputs['Color'], node_bsdf.inputs['Base Color'])
    links.new(node_bsdf.outputs['BSDF'], node_output.inputs['Surface'])
    
    return mat

# ---------------------------------------------------------
# Cabinet Drawer Box Mesh Construction
# ---------------------------------------------------------
def build_drawer_box():
    # Overall Drawer Dimensions
    W = 0.44         # Width (X)
    D = 0.50         # Depth (Y)
    T = 0.015        # Wall Thickness (1.5 cm)
    H_front = 0.080  # Short Front Wall Height
    H_back = 0.160   # Tall Back Wall Height

    half_w = W / 2.0
    half_d = D / 2.0

    bm = bmesh.new()

    # -----------------------------------------------------
    # 1. FRONT PANEL (with Center Handle Scoop & Finger Joints)
    # -----------------------------------------------------
    y_f0 = -half_d
    y_f1 = -half_d + T
    
    # 5 Horizontal finger layers
    n_fingers_f = 5
    h_f = H_front / n_fingers_f
    
    # Main center front body with ergonomic handle scoop
    nx_f = 16
    scoop_w = 0.08
    scoop_depth = 0.014
    
    x_f_pts = [-half_w + T + i * (W - 2 * T) / nx_f for i in range(nx_f + 1)]
    for i in range(nx_f):
        x0 = x_f_pts[i]
        x1 = x_f_pts[i + 1]
        x_mid_0 = x0
        x_mid_1 = x1
        
        # Calculate scoop top profile
        z_top_0 = H_front
        if abs(x_mid_0) < scoop_w:
            s0 = x_mid_0 / scoop_w
            z_top_0 = H_front - scoop_depth * ((1.0 - s0 * s0) ** 2)
            
        z_top_1 = H_front
        if abs(x_mid_1) < scoop_w:
            s1 = x_mid_1 / scoop_w
            z_top_1 = H_front - scoop_depth * ((1.0 - s1 * s1) ** 2)
            
        add_trapezoid_box(bm, x0, x1, y_f0, y_f1, 0.0, z_top_0, z_top_1)

    # Extended finger joint tabs on Left (-X) and Right (+X) ends
    for k in range(n_fingers_f):
        if k % 2 == 1: # Odd fingers extend to outer side edges
            z0 = k * h_f
            z1 = (k + 1) * h_f
            # Left finger tab
            add_box(bm, -half_w, -half_w + T, y_f0, y_f1, z0, z1)
            # Right finger tab
            add_box(bm, half_w - T, half_w, y_f0, y_f1, z0, z1)

    # -----------------------------------------------------
    # 2. BACK PANEL (Tall Panel with Finger Joints)
    # -----------------------------------------------------
    y_b0 = half_d - T
    y_b1 = half_d
    
    n_fingers_b = 9
    h_b = H_back / n_fingers_b
    
    # Center main back body
    add_box(bm, -half_w + T, half_w - T, y_b0, y_b1, 0.0, H_back)
    
    # Extended finger joint tabs on Left and Right ends
    for k in range(n_fingers_b):
        if k % 2 == 0: # Even fingers extend to outer side edges
            z0 = k * h_b
            z1 = (k + 1) * h_b
            # Left finger tab
            add_box(bm, -half_w, -half_w + T, y_b0, y_b1, z0, z1)
            # Right finger tab
            add_box(bm, half_w - T, half_w, y_b0, y_b1, z0, z1)

    # -----------------------------------------------------
    # 3. SIDE WALLS (Left & Right with Curved Top Rim & Interlocking Joints)
    # -----------------------------------------------------
    ny_side = 16
    y_side_pts = [y_f1 + i * (y_b0 - y_f1) / ny_side for i in range(ny_side + 1)]
    
    def side_top_profile(y_val):
        """Smooth S-curve connecting short front wall to tall back wall."""
        t = (y_val - y_f1) / (y_b0 - y_f1)
        if t <= 0.15:
            return H_front
        elif t >= 0.80:
            return H_back
        else:
            s = (t - 0.15) / (0.80 - 0.15)
            sc = s * s * (3.0 - 2.0 * s)
            return H_front + sc * (H_back - H_front)

    for i in range(ny_side):
        y0 = y_side_pts[i]
        y1 = y_side_pts[i + 1]
        z_t0 = side_top_profile(y0)
        z_t1 = side_top_profile(y1)
        
        # Left side wall segment
        add_trapezoid_box(bm, -half_w, -half_w + T, y0, y1, 0.0, z_t0, z_t1)
        # Right side wall segment
        add_trapezoid_box(bm, half_w - T, half_w, y0, y1, 0.0, z_t0, z_t1)

    # Front interlocking finger tabs for side walls (Even indices)
    for k in range(n_fingers_f):
        if k % 2 == 0:
            z0 = k * h_f
            z1 = (k + 1) * h_f
            # Left side front tab
            add_box(bm, -half_w, -half_w + T, y_f0, y_f1, z0, z1)
            # Right side front tab
            add_box(bm, half_w - T, half_w, y_f0, y_f1, z0, z1)

    # Back interlocking finger tabs for side walls (Odd indices)
    for k in range(n_fingers_b):
        if k % 2 == 1:
            z0 = k * h_b
            z1 = (k + 1) * h_b
            # Left side back tab
            add_box(bm, -half_w, -half_w + T, y_b0, y_b1, z0, z1)
            # Right side back tab
            add_box(bm, half_w - T, half_w, y_b0, y_b1, z0, z1)

    # -----------------------------------------------------
    # 4. BOTTOM PANEL (Grooved Plywood Base)
    # -----------------------------------------------------
    dado_overlap = 0.004
    x_bot0 = -half_w + T - dado_overlap
    x_bot1 = half_w - T + dado_overlap
    y_bot0 = -half_d + T - dado_overlap
    y_bot1 = half_d - T + dado_overlap
    z_bot0 = 0.008
    z_bot1 = 0.016
    
    add_box(bm, x_bot0, x_bot1, y_bot0, y_bot1, z_bot0, z_bot1)

    # -----------------------------------------------------
    # 5. INTERNAL COMPARTMENT DIVIDERS & ORGANIZERS
    # -----------------------------------------------------
    div_t = 0.006
    z_div_base = z_bot1
    
    # Main longitudinal divider
    x_div_main = -0.04
    add_box(bm, x_div_main - div_t / 2, x_div_main + div_t / 2, 
            y_f1, y_b0, z_div_base, 0.065)
    
    # Right section cross dividers
    y_c1 = -0.08
    add_box(bm, x_div_main + div_t / 2, half_w - T, 
            y_c1 - div_t / 2, y_c1 + div_t / 2, z_div_base, 0.058)
            
    y_c2 = 0.08
    add_box(bm, x_div_main + div_t / 2, half_w - T, 
            y_c2 - div_t / 2, y_c2 + div_t / 2, z_div_base, 0.058)

    # Left section cross divider
    y_c3 = 0.02
    add_box(bm, -half_w + T, x_div_main - div_t / 2, 
            y_c3 - div_t / 2, y_c3 + div_t / 2, z_div_base, 0.055)

    # Slanted organizer slats (Left front compartment)
    for k in range(3):
        y_slat = y_f1 + 0.045 + k * 0.038
        x0_s = -half_w + T + 0.005
        x1_s = x_div_main - div_t / 2 - 0.005
        
        # Angled slat box geometry
        v000 = bm.verts.new((x0_s, y_slat - 0.004, z_div_base))
        v100 = bm.verts.new((x1_s, y_slat - 0.004, z_div_base))
        v110 = bm.verts.new((x1_s, y_slat, z_div_base))
        v010 = bm.verts.new((x0_s, y_slat, z_div_base))
        
        v001 = bm.verts.new((x0_s, y_slat + 0.008, z_div_base + 0.022))
        v101 = bm.verts.new((x1_s, y_slat + 0.008, z_div_base + 0.022))
        v111 = bm.verts.new((x1_s, y_slat + 0.012, z_div_base + 0.022))
        v011 = bm.verts.new((x0_s, y_slat + 0.012, z_div_base + 0.022))

        bm.faces.new((v000, v010, v110, v100))
        bm.faces.new((v001, v101, v111, v011))
        bm.faces.new((v000, v001, v011, v010))
        bm.faces.new((v100, v110, v111, v101))
        bm.faces.new((v000, v100, v101, v001))
        bm.faces.new((v010, v011, v111, v110))

    # -----------------------------------------------------
    # 6. UNDER-DRAWER SLIDE RUNNERS
    # -----------------------------------------------------
    runner_w = 0.022
    runner_h = 0.008
    
    # Left under-runner
    add_box(bm, -half_w, -half_w + runner_w, -half_d + 0.01, half_d - 0.01, -runner_h, 0.0)
    # Right under-runner
    add_box(bm, half_w - runner_w, half_w, -half_d + 0.01, half_d - 0.01, -runner_h, 0.0)

    # Clean up coincident mesh elements
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=0.0001)

    # Finish and construct mesh
    mesh_data = bpy.data.meshes.new("Cabinet_Drawer_Box_Mesh")
    bm.to_mesh(mesh_data)
    bm.free()

    obj = bpy.data.objects.new("Cabinet_Drawer_Box", mesh_data)
    bpy.context.collection.objects.link(obj)

    # Set smooth shading
    for poly in mesh_data.polygons:
        poly.use_smooth = True

    # Add Bevel Modifier for natural soft woodworking joinery edges
    bevel_mod = obj.modifiers.new(name="Wood_Bevel", type='BEVEL')
    bevel_mod.width = 0.0010
    bevel_mod.segments = 3
    bevel_mod.limit_method = 'ANGLE'
    bevel_mod.angle_limit = math.radians(35)

    # Assign procedural dark wood material
    wood_mat = create_dark_wood_material()
    obj.data.materials.append(wood_mat)

    # Activate and select final object
    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)

# Build the complete drawer box object
build_drawer_box()
