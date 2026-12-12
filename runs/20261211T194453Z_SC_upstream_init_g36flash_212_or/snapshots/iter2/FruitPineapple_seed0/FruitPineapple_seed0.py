import bpy
import bmesh
import math
from mathutils import Vector, Matrix, Quaternion

# Clear existing scene objects and data
for obj in list(bpy.data.objects):
    bpy.data.objects.remove(obj, do_unlink=True)
for mesh in list(bpy.data.meshes):
    bpy.data.meshes.remove(mesh, do_unlink=True)
for mat in list(bpy.data.materials):
    bpy.data.materials.remove(mat, do_unlink=True)

# ---------------------------------------------------------
# PARAMETERS & PROFILE
# ---------------------------------------------------------
HEIGHT = 2.4
R_MAX = 0.78
R_TOP = 0.48
R_BOT = 0.42

U_COUNT = 14  # Around circumference
V_COUNT = 16  # Vertical rows

def get_barrel_radius(t):
    # t in [0, 1]
    # Smooth plump oval profile
    z_norm = (t - 0.5) * 2.0  # -1 to 1
    r = R_MAX * (1.0 - 0.28 * (z_norm ** 2) - 0.12 * (z_norm ** 4))
    if z_norm > 0:
        r = r * (1.0 - 0.15 * z_norm)
    return r

def get_body_pos_and_normal(u_idx, v_idx):
    t_v = (v_idx + 0.5) / float(V_COUNT)
    z = -HEIGHT / 2.0 + t_v * HEIGHT
    
    r = get_barrel_radius(t_v)
    angle = (2.0 * math.pi / U_COUNT) * (u_idx + 0.5 * (v_idx % 2))
    
    # Numerical derivative for smooth normal
    eps = 0.01
    r_up = get_barrel_radius(min(1.0, t_v + eps))
    r_dn = get_barrel_radius(max(0.0, t_v - eps))
    dz = eps * HEIGHT * 2.0
    dr = r_up - r_dn
    
    cos_a, sin_a = math.cos(angle), math.sin(angle)
    pos = Vector((r * cos_a, r * sin_a, z))
    
    # Normal pointing outwards
    tan_z = Vector((-dr * cos_a, -dr * sin_a, dz)).normalized()
    tan_a = Vector((-sin_a, cos_a, 0.0))
    norm = tan_a.cross(tan_z).normalized()
    
    return pos, norm, angle

# ---------------------------------------------------------
# 1. CORE INNER BODY MESH
# ---------------------------------------------------------
bm_core = bmesh.new()
core_rings = []
for j in range(V_COUNT + 1):
    t = j / float(V_COUNT)
    z = -HEIGHT / 2.0 + t * HEIGHT
    r = get_barrel_radius(t) * 0.92
    ring = []
    for i in range(U_COUNT):
        angle = (2.0 * math.pi / U_COUNT) * (i + 0.5 * (j % 2))
        v = bm_core.verts.new((r * math.cos(angle), r * math.sin(angle), z))
        ring.append(v)
    core_rings.append(ring)

# Connect core rings
for j in range(V_COUNT):
    r1 = core_rings[j]
    r2 = core_rings[j+1]
    for i in range(U_COUNT):
        i_next = (i + 1) % U_COUNT
        try:
            bm_core.faces.new([r1[i], r1[i_next], r2[i_next], r2[i]])
        except ValueError:
            pass

# Caps for core
v_bot_center = bm_core.verts.new((0, 0, -HEIGHT / 2.0 - 0.05))
v_top_center = bm_core.verts.new((0, 0, HEIGHT / 2.0 + 0.05))
for i in range(U_COUNT):
    i_next = (i + 1) % U_COUNT
    bm_core.faces.new([v_bot_center, core_rings[0][i_next], core_rings[0][i]])
    bm_core.faces.new([v_top_center, core_rings[-1][i], core_rings[-1][i_next]])

# ---------------------------------------------------------
# 2. DIAMOND SCALE FRUITLETS
# ---------------------------------------------------------
bm_scales = bmesh.new()

for j in range(V_COUNT):
    t_v = (j + 0.5) / float(V_COUNT)
    r_curr = get_barrel_radius(t_v)
    
    w_scale = (2.0 * math.pi * r_curr / U_COUNT) * 0.54
    h_scale = (HEIGHT / V_COUNT) * 0.58
    
    for i in range(U_COUNT):
        pos, norm, angle = get_body_pos_and_normal(i, j)
        
        # Build local scale diamond geometry
        # Diamond vertices relative to origin
        p_center = Vector((0, 0, 0.08))
        p_peak = Vector((0, 0, 0.13))
        p_tip = Vector((0, -h_scale * 0.35, 0.11)) # Small pointed spine tip
        
        p_top = Vector((0, h_scale, 0.02))
        p_bot = Vector((0, -h_scale, 0.02))
        p_left = Vector((-w_scale, 0, 0.02))
        p_right = Vector((w_scale, 0, 0.02))
        
        # Inner raised diamond
        p_itop = Vector((0, h_scale * 0.55, 0.07))
        p_ibot = Vector((0, -h_scale * 0.55, 0.07))
        p_ileft = Vector((-w_scale * 0.55, 0, 0.07))
        p_iright = Vector((w_scale * 0.55, 0, 0.07))
        
        scale_verts = [p_bot, p_right, p_top, p_left,
                       p_ibot, p_iright, p_itop, p_ileft,
                       p_peak, p_tip]
        
        # Rotation matrix aligning Local Z to Surface Normal and Local Y to Up
        z_axis = norm
        y_axis = Vector((0, 0, 1)) - z_axis * z_axis.z
        if y_axis.length < 1e-4:
            y_axis = Vector((0, 1, 0))
        else:
            y_axis.normalize()
        x_axis = y_axis.cross(z_axis).normalized()
        
        rot_mat = Matrix([
            [x_axis.x, y_axis.x, z_axis.x],
            [x_axis.y, y_axis.y, z_axis.y],
            [x_axis.z, y_axis.z, z_axis.z]
        ])
        
        bm_v = []
        for v_local in scale_verts:
            v_world = pos + rot_mat @ v_local
            bm_v.append(bm_scales.verts.new(v_world))
        
        # Outer slope ring faces
        # Outer: 0:bot, 1:right, 2:top, 3:left
        # Inner: 4:ibot, 5:iright, 6:itop, 7:ileft
        # Center peak: 8, Tip: 9
        bm_scales.faces.new([bm_v[0], bm_v[1], bm_v[5], bm_v[4]])
        bm_scales.faces.new([bm_v[1], bm_v[2], bm_v[6], bm_v[5]])
        bm_scales.faces.new([bm_v[2], bm_v[3], bm_v[7], bm_v[6]])
        bm_scales.faces.new([bm_v[3], bm_v[0], bm_v[4], bm_v[7]])
        
        # Inner pyramid faces to peak
        bm_scales.faces.new([bm_v[4], bm_v[5], bm_v[8]])
        bm_scales.faces.new([bm_v[5], bm_v[6], bm_v[8]])
        bm_scales.faces.new([bm_v[6], bm_v[7], bm_v[8]])
        bm_scales.faces.new([bm_v[7], bm_v[4], bm_v[8]])
        
        # Spine tip protrusion
        bm_scales.faces.new([bm_v[4], bm_v[8], bm_v[9]])
        bm_scales.faces.new([bm_v[5], bm_v[9], bm_v[8]])

# Merge body core and scale geometry
bm_core.faces.ensure_lookup_table()
bm_scales.faces.ensure_lookup_table()

mesh_body = bpy.data.meshes.new("PineappleBodyMesh")
bm_scales.to_mesh(mesh_body)
bm_scales.free()

mesh_core = bpy.data.meshes.new("PineappleCoreMesh")
bm_core.to_mesh(mesh_core)
bm_core.free()

obj_body = bpy.data.objects.new("PineappleBody", mesh_body)
obj_core = bpy.data.objects.new("PineappleCore", mesh_core)

bpy.context.collection.objects.link(obj_body)
bpy.context.collection.objects.link(obj_core)

# ---------------------------------------------------------
# 3. CROWN LEAVES (ROSETTE)
# ---------------------------------------------------------
bm_crown = bmesh.new()

NUM_LEAVES = 85
CROWN_BASE_Z = HEIGHT / 2.0 - 0.12

for k in range(NUM_LEAVES):
    t_layer = k / float(NUM_LEAVES)  # 0: outer, 1: inner
    
    angle = k * 2.39996323  # Golden angle
    r_base = (R_TOP * 0.65) * ((1.0 - t_layer) ** 0.8)
    z_base = CROWN_BASE_Z + 0.45 * (t_layer ** 0.75)
    
    # Outer leaves curve downwards/outwards, inner leaves stand erect
    tilt_deg = 62.0 * ((1.0 - t_layer) ** 0.8) + 4.0
    bend_deg = 35.0 * (1.0 - t_layer) + 2.0
    
    leaf_len = 0.65 + 0.50 * math.sin(math.pi * (t_layer ** 0.5))
    leaf_w_max = 0.085 * (1.0 - 0.4 * t_layer)
    
    SEGMENTS = 8
    leaf_rings = []
    
    curr_y = 0.0
    curr_z = 0.0
    
    for s in range(SEGMENTS + 1):
        u = s / float(SEGMENTS)
        
        # Blade width profile
        w = leaf_w_max * math.sin(math.pi * (u ** 0.5)) * (1.0 - 0.95 * u) + 0.001
        if s == SEGMENTS:
            w = 0.0005
            
        step_len = leaf_len / SEGMENTS
        curr_angle = math.radians(tilt_deg + bend_deg * (u ** 1.2))
        
        if s > 0:
            curr_y += step_len * math.cos(curr_angle)
            curr_z += step_len * math.sin(curr_angle)
            
        v_depth = w * 0.4
        thick = 0.006 * (1.0 - 0.8 * u)
        
        v_l = bm_crown.verts.new((-w, curr_y, curr_z + v_depth))
        v_m = bm_crown.verts.new((0.0, curr_y, curr_z))
        v_r = bm_crown.verts.new((w, curr_y, curr_z + v_depth))
        v_b = bm_crown.verts.new((0.0, curr_y, curr_z - thick))
        
        leaf_rings.append([v_l, v_m, v_r, v_b])

    # Connect leaf segment rings
    for s in range(SEGMENTS):
        r1 = leaf_rings[s]
        r2 = leaf_rings[s+1]
        try:
            bm_crown.faces.new([r1[0], r1[1], r2[1], r2[0]])
            bm_crown.faces.new([r1[1], r1[2], r2[2], r2[1]])
            bm_crown.faces.new([r1[0], r2[0], r2[3], r1[3]])
            bm_crown.faces.new([r1[2], r1[3], r2[3], r2[2]])
        except ValueError:
            pass

    # Position leaf in crown rosette
    rot_x = Matrix.Rotation(math.radians(90.0), 4, 'X')
    rot_z = Matrix.Rotation(angle, 4, 'Z')
    trans = Matrix.Translation(Vector((r_base * math.cos(angle), r_base * math.sin(angle), z_base)))
    
    mat_transform = trans @ rot_z @ rot_x
    
    created_verts = set()
    for ring in leaf_rings:
        for v in ring:
            if v not in created_verts:
                v.co = mat_transform @ v.co
                created_verts.add(v)

bm_crown.faces.ensure_lookup_table()
mesh_crown = bpy.data.meshes.new("PineappleCrownMesh")
bm_crown.to_mesh(mesh_crown)
bm_crown.free()

obj_crown = bpy.data.objects.new("PineappleCrown", mesh_crown)
bpy.context.collection.objects.link(obj_crown)

# ---------------------------------------------------------
# 4. MATERIALS & SHADING (WARM GOLDEN YELLOW, GREEN TINTS)
# ---------------------------------------------------------
# Body Material
mat_body = bpy.data.materials.new(name="Pineapple_Body_Mat")
mat_body.use_nodes = True
nodes = mat_body.node_tree.nodes
links = mat_body.node_tree.links
nodes.clear()

output_node = nodes.new(type='ShaderNodeOutputMaterial')
bsdf = nodes.new(type='ShaderNodeBsdfPrincipled')

# Color nodes for organic texture
tex_coord = nodes.new(type='ShaderNodeTexCoord')
mapping = nodes.new(type='ShaderNodeMapping')
noise = nodes.new(type='ShaderNodeTexNoise')
color_ramp = nodes.new(type='ShaderNodeValToRGB')

noise.inputs['Scale'].default_value = 12.0
noise.inputs['Detail'].default_value = 3.0

# Color ramp setup: Brown grooves -> Golden Yellow -> Greenish hints
color_ramp.color_ramp.elements[0].position = 0.25
color_ramp.color_ramp.elements[0].color = (0.55, 0.28, 0.03, 1.0) # Warm brown center/groove

color_ramp.color_ramp.elements[1].position = 0.60
color_ramp.color_ramp.elements[1].color = (0.95, 0.58, 0.05, 1.0) # Rich golden yellow

color_ramp.color_ramp.elements.new(0.88)
color_ramp.color_ramp.elements[2].position = 0.88
color_ramp.color_ramp.elements[2].color = (0.32, 0.48, 0.12, 1.0) # Subtle green tint

links.new(tex_coord.outputs['Object'], mapping.inputs['Vector'])
links.new(mapping.outputs['Vector'], noise.inputs['Vector'])
links.new(noise.outputs['Factor'], color_ramp.inputs['Factor'])
links.new(color_ramp.outputs['Color'], bsdf.inputs['Base Color'])

bsdf.inputs['Roughness'].default_value = 0.35

links.new(bsdf.outputs['BSDF'], output_node.inputs['Surface'])

# Crown Material
mat_crown = bpy.data.materials.new(name="Pineapple_Crown_Mat")
mat_crown.use_nodes = True
nodes_c = mat_crown.node_tree.nodes
links_c = mat_crown.node_tree.links
nodes_c.clear()

out_c = nodes_c.new(type='ShaderNodeOutputMaterial')
bsdf_c = nodes_c.new(type='ShaderNodeBsdfPrincipled')

tex_coord_c = nodes_c.new(type='ShaderNodeTexCoord')
noise_c = nodes_c.new(type='ShaderNodeTexNoise')
ramp_c = nodes_c.new(type='ShaderNodeValToRGB')

noise_c.inputs['Scale'].default_value = 8.0

ramp_c.color_ramp.elements[0].position = 0.3
ramp_c.color_ramp.elements[0].color = (0.08, 0.26, 0.18, 1.0) # Deep blue-gray green

ramp_c.color_ramp.elements[1].position = 0.8
ramp_c.color_ramp.elements[1].color = (0.18, 0.38, 0.22, 1.0) # Fresh leaf green

links_c.new(tex_coord_c.outputs['Object'], noise_c.inputs['Vector'])
links_c.new(noise_c.outputs['Factor'], ramp_c.inputs['Factor'])
links_c.new(ramp_c.outputs['Color'], bsdf_c.inputs['Base Color'])

bsdf_c.inputs['Roughness'].default_value = 0.28

links_c.new(bsdf_c.outputs['BSDF'], out_c.inputs['Surface'])

# Assign materials
obj_body.data.materials.append(mat_body)
obj_core.data.materials.append(mat_body)
obj_crown.data.materials.append(mat_crown)

# Smooth shading
for obj in [obj_body, obj_core, obj_crown]:
    for poly in obj.data.polygons:
        poly.use_smooth = True

# Join into single pineapple object
bpy.ops.object.select_all(action='DESELECT')
obj_body.select_set(True)
obj_core.select_set(True)
obj_crown.select_set(True)
bpy.context.view_layer.objects.active = obj_body
bpy.ops.object.join()

pineapple = bpy.context.active_object
pineapple.name = "Pineapple"
pineapple.location = (0, 0, 0)