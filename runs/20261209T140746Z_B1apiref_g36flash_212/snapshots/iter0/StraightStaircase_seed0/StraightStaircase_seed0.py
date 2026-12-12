import bpy
import bmesh
from mathutils import Vector, Matrix
import math

# Clear existing scene completely
def clear_scene():
    bpy.ops.object.select_all(action='SELECT')
    bpy.ops.object.delete(use_global=False)
    bpy.context.scene.cursor.location = (0, 0, 0)

clear_scene()

# Set up procedural materials matching the description
def create_materials():
    materials = []
    
    # 0: Dark Maroon / Purple Structural Frame
    mat_frame = bpy.data.materials.new("DarkMaroonFrame")
    bsdf_frame = mat_frame.node_tree.nodes.get("Principled BSDF")
    if bsdf_frame:
        bsdf_frame.inputs['Base Color'].default_value = (0.16, 0.03, 0.07, 1.0)
        bsdf_frame.inputs['Roughness'].default_value = 0.35
        bsdf_frame.inputs['Metallic'].default_value = 0.65
    materials.append(mat_frame)
    
    # 1: Dark Matching Tread Surface
    mat_tread = bpy.data.materials.new("MaroonTread")
    bsdf_tread = mat_tread.node_tree.nodes.get("Principled BSDF")
    if bsdf_tread:
        bsdf_tread.inputs['Base Color'].default_value = (0.11, 0.02, 0.05, 1.0)
        bsdf_tread.inputs['Roughness'].default_value = 0.45
        bsdf_tread.inputs['Metallic'].default_value = 0.40
    materials.append(mat_tread)
    
    # 2: Semi-Transparent Brownish-Grey Glass Railing Panels
    mat_glass = bpy.data.materials.new("BrownishGreyGlass")
    bsdf_glass = mat_glass.node_tree.nodes.get("Principled BSDF")
    if bsdf_glass:
        bsdf_glass.inputs['Base Color'].default_value = (0.35, 0.29, 0.24, 0.45)
        bsdf_glass.inputs['Roughness'].default_value = 0.08
        for name in ['Transmission Weight', 'Transmission']:
            if name in bsdf_glass.inputs:
                bsdf_glass.inputs[name].default_value = 0.88
                break
        if 'IOR' in bsdf_glass.inputs:
            bsdf_glass.inputs['IOR'].default_value = 1.52
    materials.append(mat_glass)
    
    # 3: Stainless Steel Mounting Hardware & Capping Rails
    mat_steel = bpy.data.materials.new("StainlessSteel")
    bsdf_steel = mat_steel.node_tree.nodes.get("Principled BSDF")
    if bsdf_steel:
        bsdf_steel.inputs['Base Color'].default_value = (0.75, 0.75, 0.78, 1.0)
        bsdf_steel.inputs['Roughness'].default_value = 0.18
        bsdf_steel.inputs['Metallic'].default_value = 0.95
    materials.append(mat_steel)
    
    return materials

materials = create_materials()

# BMesh geometry primitives helpers
def add_box(bm, size, offset=Vector((0, 0, 0)), rot_matrix=None, mat_idx=0):
    dx, dy, dz = size[0] / 2.0, size[1] / 2.0, size[2] / 2.0
    local_verts = [
        Vector((-dx, -dy, -dz)),
        Vector(( dx, -dy, -dz)),
        Vector(( dx,  dy, -dz)),
        Vector((-dx,  dy, -dz)),
        Vector((-dx, -dy,  dz)),
        Vector(( dx, -dy,  dz)),
        Vector(( dx,  dy,  dz)),
        Vector((-dx,  dy,  dz)),
    ]
    if rot_matrix:
        local_verts = [rot_matrix @ v for v in local_verts]
    world_verts = [v + offset for v in local_verts]
    
    bm_verts = [bm.verts.new(v) for v in world_verts]
    
    faces_indices = [
        (0, 3, 2, 1), # bottom
        (4, 5, 6, 7), # top
        (0, 1, 5, 4), # front
        (2, 3, 7, 6), # back
        (0, 4, 7, 3), # left
        (1, 2, 6, 5), # right
    ]
    bm_faces = []
    for f_ind in faces_indices:
        f = bm.faces.new([bm_verts[i] for i in f_ind])
        f.material_index = mat_idx
        bm_faces.append(f)
    return bm_verts, bm_faces

def add_cylinder(bm, radius, height, segments=16, offset=Vector((0, 0, 0)), axis='Z', rot_matrix=None, mat_idx=0):
    bot_verts = []
    top_verts = []
    half_h = height / 2.0
    
    for i in range(segments):
        angle = 2.0 * math.pi * i / segments
        cos_a = math.cos(angle)
        sin_a = math.sin(angle)
        
        if axis == 'Z':
            v_bot = Vector((radius * cos_a, radius * sin_a, -half_h))
            v_top = Vector((radius * cos_a, radius * sin_a,  half_h))
        elif axis == 'X':
            v_bot = Vector((-half_h, radius * cos_a, radius * sin_a))
            v_top = Vector(( half_h, radius * cos_a, radius * sin_a))
        elif axis == 'Y':
            v_bot = Vector((radius * cos_a, -half_h, radius * sin_a))
            v_top = Vector((radius * cos_a,  half_h, radius * sin_a))
            
        if rot_matrix:
            v_bot = rot_matrix @ v_bot
            v_top = rot_matrix @ v_top
            
        bot_verts.append(bm.verts.new(v_bot + offset))
        top_verts.append(bm.verts.new(v_top + offset))
        
    created_faces = []
    for i in range(segments):
        next_i = (i + 1) % segments
        f = bm.faces.new([bot_verts[i], bot_verts[next_i], top_verts[next_i], top_verts[i]])
        f.material_index = mat_idx
        created_faces.append(f)
        
    f_bot = bm.faces.new(list(reversed(bot_verts)))
    f_bot.material_index = mat_idx
    f_top = bm.faces.new(top_verts)
    f_top.material_index = mat_idx
    created_faces.extend([f_bot, f_top])
    return created_faces

def add_prism_yz(bm, yz_verts, x_min, x_max, mat_idx=0):
    n = len(yz_verts)
    v_left = [bm.verts.new(Vector((x_min, y, z))) for y, z in yz_verts]
    v_right = [bm.verts.new(Vector((x_max, y, z))) for y, z in yz_verts]
    
    f_l = bm.faces.new(list(reversed(v_left)))
    f_l.material_index = mat_idx
    f_r = bm.faces.new(v_right)
    f_r.material_index = mat_idx
    
    for i in range(n):
        next_i = (i + 1) % n
        f = bm.faces.new([v_left[i], v_left[next_i], v_right[next_i], v_right[i]])
        f.material_index = mat_idx

# Main procedural assembly
bm = bmesh.new()

# Staircase dimensions
num_steps = 13
run = 0.28        # Step depth (run)
rise = 0.175      # Step height (rise)
tread_w = 1.06    # Tread width
tread_d = 0.30    # Tread depth (with overlap)
tread_t = 0.04    # Tread thickness

total_run = num_steps * run
total_rise = num_steps * rise

# Origin centering offsets
y_center = (total_run - run) / 2.0
z_center = (total_rise - rise) / 2.0

theta = math.atan2(rise, run)
rot_slope = Matrix.Rotation(theta, 4, 'X')

stringer_x_left = -0.42
stringer_x_right = 0.42

# 1. Treads & Anti-Slip Inlay Strips
for i in range(num_steps):
    y_i = i * run - y_center
    z_i = i * rise - z_center
    
    # Step Tread Box
    tread_center = Vector((0, y_i - 0.01, z_i - tread_t / 2.0))
    add_box(bm, Vector((tread_w, tread_d, tread_t)), offset=tread_center, mat_idx=1)
    
    # Metallic Anti-Slip Inlay Strips
    strip_w = tread_w - 0.12
    strip_d = 0.006
    strip_h = 0.003
    z_strip = z_i + strip_h / 2.0
    
    add_box(bm, Vector((strip_w, strip_d, strip_h)), offset=Vector((0, y_i - 0.11, z_strip)), mat_idx=3)
    add_box(bm, Vector((strip_w, strip_d, strip_h)), offset=Vector((0, y_i - 0.08, z_strip)), mat_idx=3)
    
    # Tread Support Brackets under each step
    bracket_w = 0.10
    bracket_d = 0.20
    bracket_h = 0.012
    z_bracket = z_i - tread_t - bracket_h / 2.0
    
    add_box(bm, Vector((bracket_w, bracket_d, bracket_h)), offset=Vector((stringer_x_left, y_i - 0.01, z_bracket)), mat_idx=0)
    add_box(bm, Vector((bracket_w, bracket_d, bracket_h)), offset=Vector((stringer_x_right, y_i - 0.01, z_bracket)), mat_idx=0)
    
    # Vertical web gussets under tread bracket connecting to stringer
    gusset_size = Vector((0.012, 0.16, 0.08))
    add_box(bm, gusset_size, offset=Vector((stringer_x_left, y_i - 0.01, z_bracket - 0.045)), mat_idx=0)
    add_box(bm, gusset_size, offset=Vector((stringer_x_right, y_i - 0.01, z_bracket - 0.045)), mat_idx=0)

# 2. Structural Stringers (Compact Dark Maroon / Purple Box Beams)
y_str_start = -y_center - 0.28
y_str_end = (num_steps - 1) * run - y_center + 0.38
l_stringer = math.hypot(y_str_end - y_str_start, (y_str_end - y_str_start) * math.tan(theta))

y_str_mid = (y_str_start + y_str_end) / 2.0
z_str_mid = (y_str_mid - (-y_center)) * math.tan(theta) - z_center - 0.15

str_size = Vector((0.07, l_stringer, 0.22))
add_box(bm, str_size, offset=Vector((stringer_x_left, y_str_mid, z_str_mid)), rot_matrix=rot_slope, mat_idx=0)
add_box(bm, str_size, offset=Vector((stringer_x_right, y_str_mid, z_str_mid)), rot_matrix=rot_slope, mat_idx=0)

# 3. Base Anchor Plates & Hardware at Floor / Top Landing
base_plate_size = Vector((0.14, 0.26, 0.02))
z_floor = -z_center - 0.22
y_floor_left = y_str_start + 0.10

add_box(bm, base_plate_size, offset=Vector((stringer_x_left, y_floor_left, z_floor)), mat_idx=0)
add_box(bm, base_plate_size, offset=Vector((stringer_x_right, y_floor_left, z_floor)), mat_idx=0)

# Anchor Bolts on Base Plates
for dx in [-0.045, 0.045]:
    for dy in [-0.09, 0.09]:
        add_cylinder(bm, radius=0.010, height=0.025, segments=12, offset=Vector((stringer_x_left + dx, y_floor_left + dy, z_floor + 0.015)), mat_idx=3)
        add_cylinder(bm, radius=0.010, height=0.025, segments=12, offset=Vector((stringer_x_right + dx, y_floor_left + dy, z_floor + 0.015)), mat_idx=3)

# 4. Semi-Transparent Brownish-Grey Glass Railing Panels (3 Segments per Side)
glass_x_left_min = -0.547
glass_x_left_max = -0.533
glass_x_right_min = 0.533
glass_x_right_max = 0.547

y_g_start = -y_center - 0.15
y_g_end = (num_steps - 1) * run - y_center + 0.25
total_g_len = y_g_end - y_g_start
panel_gap = 0.014
num_glass_panels = 3
panel_len = (total_g_len - (num_glass_panels - 1) * panel_gap) / num_glass_panels
glass_vert_h = 1.05 / math.cos(theta)

def get_glass_z_base(y_val):
    return (y_val - (-y_center)) * math.tan(theta) - z_center - 0.10

for p in range(num_glass_panels):
    py1 = y_g_start + p * (panel_len + panel_gap)
    py2 = py1 + panel_len
    
    pz1_base = get_glass_z_base(py1)
    pz2_base = get_glass_z_base(py2)
    pz1_top = pz1_base + glass_vert_h
    pz2_top = pz2_base + glass_vert_h
    
    # Polygon profile in YZ plane
    yz_poly = [
        (py1, pz1_base),
        (py2, pz2_base),
        (py2, pz2_top),
        (py1, pz1_top),
    ]
    
    # Left Glass Panel
    add_prism_yz(bm, yz_poly, glass_x_left_min, glass_x_left_max, mat_idx=2)
    # Right Glass Panel
    add_prism_yz(bm, yz_poly, glass_x_right_min, glass_x_right_max, mat_idx=2)
    
    # 5. Stainless Steel Glass Standoff Clamps (2 per panel)
    for ratio in [0.25, 0.75]:
        so_y = py1 + ratio * panel_len
        so_z = get_glass_z_base(so_y) + 0.14
        
        # Left Side Standoff Assembly
        # Barrel Spacer (Between stringer outer face -0.455 and glass inner face -0.533)
        add_cylinder(bm, radius=0.022, height=0.078, segments=16, offset=Vector((-0.494, so_y, so_z)), axis='X', mat_idx=3)
        # Outer Clamping Cap (Outside glass -0.547 to -0.560)
        add_cylinder(bm, radius=0.024, height=0.013, segments=16, offset=Vector((-0.5535, so_y, so_z)), axis='X', mat_idx=3)
        # Internal Pin
        add_cylinder(bm, radius=0.009, height=0.110, segments=12, offset=Vector((-0.500, so_y, so_z)), axis='X', mat_idx=3)
        
        # Right Side Standoff Assembly
        add_cylinder(bm, radius=0.022, height=0.078, segments=16, offset=Vector((0.494, so_y, so_z)), axis='X', mat_idx=3)
        add_cylinder(bm, radius=0.024, height=0.013, segments=16, offset=Vector((0.5535, so_y, so_z)), axis='X', mat_idx=3)
        add_cylinder(bm, radius=0.009, height=0.110, segments=12, offset=Vector((0.500, so_y, so_z)), axis='X', mat_idx=3)

# 6. Top Handrail Capping Channels (Capping top edge of glass panels)
hr_len = math.hypot(total_g_len, total_g_len * math.tan(theta)) + 0.06
hr_mid_y = (y_g_start + y_g_end) / 2.0
hr_mid_z = get_glass_z_base(hr_mid_y) + glass_vert_h + 0.012

hr_size = Vector((0.034, hr_len, 0.038))

# Left Handrail
add_box(bm, hr_size, offset=Vector((-0.540, hr_mid_y, hr_mid_z)), rot_matrix=rot_slope, mat_idx=3)
# Right Handrail
add_box(bm, hr_size, offset=Vector((0.540, hr_mid_y, hr_mid_z)), rot_matrix=rot_slope, mat_idx=3)

# End caps on handrails
for end_sign in [-1, 1]:
    end_y = hr_mid_y + end_sign * (total_g_len / 2.0 + 0.02) * math.cos(theta)
    end_z = hr_mid_z + end_sign * (total_g_len / 2.0 + 0.02) * math.sin(theta)
    cap_size = Vector((0.036, 0.02, 0.040))
    add_box(bm, cap_size, offset=Vector((-0.540, end_y, end_z)), rot_matrix=rot_slope, mat_idx=3)
    add_box(bm, cap_size, offset=Vector((0.540, end_y, end_z)), rot_matrix=rot_slope, mat_idx=3)

# Finalize mesh geometry
bmesh.ops.recalc_face_normals(bm, faces=bm.faces)

stair_mesh = bpy.data.meshes.new("StaircaseMesh")
bm.to_mesh(stair_mesh)
bm.free()

# Create main scene object
stair_obj = bpy.data.objects.new("Staircase", stair_mesh)
bpy.context.collection.objects.link(stair_obj)

# Assign materials to object
for mat in materials:
    stair_obj.data.materials.append(mat)

# Smooth shading context setup
bpy.context.view_layer.objects.active = stair_obj
stair_obj.select_set(True)
bpy.ops.object.shade_smooth()
