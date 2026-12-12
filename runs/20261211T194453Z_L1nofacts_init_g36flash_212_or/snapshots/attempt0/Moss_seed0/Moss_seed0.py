import bpy
import bmesh
import math
import random
from mathutils import Vector, Matrix, Quaternion

# 1. Clear default scene objects
bpy.ops.object.select_all(action='SELECT')
bpy.ops.object.delete(confirm=False)

# Set random seed for deterministic generation
random.seed(42)

# 2. Create Object & Mesh
mesh = bpy.data.meshes.new("MossFragmentMesh")
obj = bpy.data.objects.new("MossFragment", mesh)
bpy.context.collection.objects.link(obj)

bm = bmesh.new()

# Grid resolution & geometry parameters for crescent wedge
N_ARC = 36
N_RAD = 18
THETA_MAX = 1.15       # radians (~66 degrees arc span)
R_CENTER = 1.25        # radius of curvature
W0 = 0.40              # half-width of the crescent at maximum thickness
H_MAX = 0.45           # height of the rounded top cushion

top_verts = {}
bot_verts = {}

# Build base crescent volume geometry
for i in range(N_ARC + 1):
    u = i / N_ARC
    theta = -THETA_MAX + 2.0 * THETA_MAX * u
    
    # Arc profile tapering near ends
    arc_factor = math.cos((theta / THETA_MAX) * (math.pi / 2.15))
    arc_factor = max(0.02, arc_factor ** 0.65)
    
    w = W0 * arc_factor
    r_in = R_CENTER - w
    r_out = R_CENTER + w
    
    for j in range(N_RAD + 1):
        v_rad = j / N_RAD
        r = r_in + v_rad * (r_out - r_in)
        
        x = r * math.cos(theta)
        y = r * math.sin(theta)
        
        # Parabolic/sine profile across width to give rounded top surface
        rad_profile = math.sin(math.pi * v_rad) ** 0.75
        
        # Top surface height with subtle organic macro-displacement
        z_top = H_MAX * rad_profile * arc_factor
        macro_bump = 0.022 * math.sin(6 * x + 4 * y) * math.cos(5 * x - 7 * y)
        z_top += macro_bump * rad_profile
        z_top = max(0.002, z_top)
        
        # Flat base
        z_bot = 0.0
        
        v_top = bm.verts.new((x, y, z_top))
        v_bot = bm.verts.new((x, y, z_bot))
        
        top_verts[(i, j)] = v_top
        bot_verts[(i, j)] = v_bot

# Create top grid faces
for i in range(N_ARC):
    for j in range(N_RAD):
        v1 = top_verts[(i, j)]
        v2 = top_verts[(i + 1, j)]
        v3 = top_verts[(i + 1, j + 1)]
        v4 = top_verts[(i, j + 1)]
        bm.faces.new((v1, v2, v3, v4))

# Create flat bottom grid faces (inverted winding)
for i in range(N_ARC):
    for j in range(N_RAD):
        v1 = bot_verts[(i, j)]
        v2 = bot_verts[(i, j + 1)]
        v3 = bot_verts[(i + 1, j + 1)]
        v4 = bot_verts[(i + 1, j)]
        bm.faces.new((v1, v2, v3, v4))

# Inner curved side wall faces
for i in range(N_ARC):
    v_t1 = top_verts[(i, 0)]
    v_t2 = top_verts[(i + 1, 0)]
    v_b1 = bot_verts[(i, 0)]
    v_b2 = bot_verts[(i + 1, 0)]
    bm.faces.new((v_t1, v_b1, v_b2, v_t2))

# Outer curved side wall faces
for i in range(N_ARC):
    v_t1 = top_verts[(i, N_RAD)]
    v_t2 = top_verts[(i + 1, N_RAD)]
    v_b1 = bot_verts[(i, N_RAD)]
    v_b2 = bot_verts[(i + 1, N_RAD)]
    bm.faces.new((v_t1, v_t2, v_b2, v_b1))

# End cap faces at crescent tips
for j in range(N_RAD):
    # Tip i = 0
    bm.faces.new((top_verts[(0, j)], top_verts[(0, j + 1)], bot_verts[(0, j + 1)], bot_verts[(0, j)]))
    # Tip i = N_ARC
    bm.faces.new((top_verts[(N_ARC, j)], bot_verts[(N_ARC, j)], bot_verts[(N_ARC, j + 1)], top_verts[(N_ARC, j + 1)]))

# 3. Micro-Foliage Moss Shoot Generator
def add_moss_shoot(bm, pos, normal, scale):
    up = Vector((0, 0, 1))
    norm = normal.normalized()
    if norm.length < 0.05:
        norm = up
    
    rot_base = up.rotation_difference(norm)
    yaw = Quaternion(norm, random.uniform(0, 2.0 * math.pi))
    tilt_axis = norm.cross(Vector((random.uniform(-1, 1), random.uniform(-1, 1), 0.2))).normalized()
    tilt = Quaternion(tilt_axis, random.uniform(-0.25, 0.25))
    
    orient = tilt @ yaw @ rot_base
    
    num_leaves = random.randint(5, 8)
    for l in range(num_leaves):
        angle = (2.0 * math.pi * l / num_leaves) + random.uniform(-0.25, 0.25)
        leaf_len = scale * random.uniform(0.75, 1.25)
        leaf_width = scale * 0.22
        
        r_base = scale * 0.08
        bx = pos.x + math.cos(angle) * r_base
        by = pos.y + math.sin(angle) * r_base
        bz = pos.z
        
        out_dir = Vector((math.cos(angle), math.sin(angle), 0.45)).normalized()
        out_dir = orient @ out_dir
        
        p_base = Vector((bx, by, bz))
        p_mid = p_base + out_dir * (leaf_len * 0.5) + Vector((0, 0, leaf_len * 0.12))
        p_tip = p_base + out_dir * leaf_len + Vector((0, 0, leaf_len * 0.08))
        
        perp = out_dir.cross(Vector((0, 0, 1)))
        if perp.length < 0.001:
            perp = out_dir.cross(Vector((1, 0, 0)))
        perp = perp.normalized() * (leaf_width * 0.5)
        
        v_b_l = bm.verts.new(p_base - perp * 0.8)
        v_b_r = bm.verts.new(p_base + perp * 0.8)
        v_m_l = bm.verts.new(p_mid - perp)
        v_m_r = bm.verts.new(p_mid + perp)
        v_tip = bm.verts.new(p_tip)
        
        bm.faces.new((v_b_l, v_b_r, v_m_r, v_m_l))
        bm.faces.new((v_m_l, v_m_r, v_tip))

# 4. Populate micro moss foliage on rounded top surface
for i in range(N_ARC):
    for j in range(N_RAD):
        v1 = top_verts[(i, j)].co
        v2 = top_verts[(i + 1, j)].co
        v3 = top_verts[(i + 1, j + 1)].co
        v4 = top_verts[(i, j + 1)].co
        
        norm = (v2 - v1).cross(v4 - v1).normalized()
        v_rad = j / N_RAD
        scale_mod = math.sin(math.pi * v_rad) ** 0.5
        
        shoots_per_cell = random.randint(2, 4)
        for _ in range(shoots_per_cell):
            r_u = random.uniform(0.08, 0.92)
            r_v = random.uniform(0.08, 0.92)
            p = (1 - r_u) * (1 - r_v) * v1 + r_u * (1 - r_v) * v2 + r_u * r_v * v3 + (1 - r_u) * r_v * v4
            
            shoot_scale = random.uniform(0.045, 0.075) * (0.65 + 0.35 * scale_mod)
            add_moss_shoot(bm, p, norm, shoot_scale)

# 5. Add subtle organic rhizoid strands around base rim
def add_rhizoid(bm, start_p, length):
    curr_p = Vector(start_p)
    angle = random.uniform(0, 2 * math.pi)
    dir_vec = Vector((math.cos(angle), math.sin(angle), -0.15)).normalized()
    segments = 3
    step = length / segments
    w = 0.005
    
    prev_v1, prev_v2 = None, None
    for s in range(segments + 1):
        p = curr_p + Vector((random.uniform(-0.008, 0.008), random.uniform(-0.008, 0.008), random.uniform(-0.003, 0.001)))
        perp = Vector((dir_vec.y, -dir_vec.x, 0)).normalized() * (w * (1.0 - 0.6 * (s / segments)))
        v1 = bm.verts.new(p - perp)
        v2 = bm.verts.new(p + perp)
        if prev_v1 and prev_v2:
            bm.faces.new((prev_v1, prev_v2, v2, v1))
        prev_v1, prev_v2 = v1, v2
        curr_p += dir_vec * step

for i in range(0, N_ARC, 2):
    add_rhizoid(bm, bot_verts[(i, 0)].co, random.uniform(0.04, 0.09))
    add_rhizoid(bm, bot_verts[(i, N_RAD)].co, random.uniform(0.04, 0.09))

# Recalculate normals & shift geometry center to Origin (0,0,0)
bmesh.ops.recalc_face_normals(bm, faces=bm.faces)

# Bounding box centering along X/Y
x_sum = sum(v.co.x for v in bm.verts)
y_sum = sum(v.co.y for v in bm.verts)
num_v = len(bm.verts)
cx = x_sum / num_v
cy = y_sum / num_v

for v in bm.verts:
    v.co.x -= cx
    v.co.y -= cy

bm.to_mesh(mesh)
bm.free()

# Set smooth shading
for poly in mesh.polygons:
    poly.use_smooth = True
mesh.update()

# 6. Procedural Material Setup (Muted Olive-Brown Tone)
mat = bpy.data.materials.new(name="Muted_Olive_Brown_Moss")
mat.use_nodes = True
nodes = mat.node_tree.nodes
links = mat.node_tree.links

nodes.clear()

output_node = nodes.new(type='ShaderNodeOutputMaterial')
bsdf_node = nodes.new(type='ShaderNodeBsdfPrincipled')
noise_node = nodes.new(type='ShaderNodeTexNoise')
ramp_node = nodes.new(type='ShaderNodeValToRGB')

output_node.location = (400, 0)
bsdf_node.location = (100, 0)
ramp_node.location = (-180, 0)
noise_node.location = (-420, 0)

# Configure Noise Texture
noise_node.inputs['Scale'].default_value = 22.0
if 'Detail' in noise_node.inputs:
    noise_node.inputs['Detail'].default_value = 5.0
if 'Roughness' in noise_node.inputs:
    noise_node.inputs['Roughness'].default_value = 0.65

# Configure Muted Olive-Brown Color Ramp
color_ramp = ramp_node.color_ramp
color_ramp.elements[0].position = 0.0
color_ramp.color_ramp.elements[0].color = (0.20, 0.15, 0.07, 1.0)   # Dark earth brown

e1 = color_ramp.elements.new(0.38)
e1.color = (0.32, 0.27, 0.12, 1.0)                                   # Muted olive-brown base

e2 = color_ramp.elements.new(0.75)
e2.color = (0.37, 0.35, 0.14, 1.0)                                   # Olive green-brown highlight

links.new(noise_node.outputs['Factor'], ramp_node.inputs['Fac'] if 'Fac' in ramp_node.inputs else ramp_node.inputs[0])
links.new(ramp_node.outputs['Color'], bsdf_node.inputs['Base Color'])
links.new(bsdf_node.outputs['BSDF'], output_node.inputs['Surface'])

if 'Roughness' in bsdf_node.inputs:
    bsdf_node.inputs['Roughness'].default_value = 0.8
if 'Subsurface Weight' in bsdf_node.inputs:
    bsdf_node.inputs['Subsurface Weight'].default_value = 0.20
elif 'Subsurface' in bsdf_node.inputs:
    bsdf_node.inputs['Subsurface'].default_value = 0.20

if 'Subsurface Color' in bsdf_node.inputs:
    bsdf_node.inputs['Subsurface Color'].default_value = (0.35, 0.31, 0.12, 1.0)

obj.data.materials.append(mat)

# 7. Setup Slightly Elevated Perspective Camera & Key Light
cam_data = bpy.data.cameras.new("ElevatedCamera")
cam_obj = bpy.data.objects.new("ElevatedCamera", cam_data)
bpy.context.collection.objects.link(cam_obj)
bpy.context.scene.camera = cam_obj

cam_obj.location = Vector((1.85, -2.15, 1.65))
cam_target = Vector((0.0, 0.0, 0.18))
direction = cam_target - cam_obj.location
rot_quat = direction.to_track_quat('-Z', 'Y')
cam_obj.rotation_euler = rot_quat.to_euler()

light_data = bpy.data.lights.new(name="SunLight", type='SUN')
light_data.energy = 3.0
light_obj = bpy.data.objects.new(name="SunLight", object_data=light_data)
bpy.context.collection.objects.link(light_obj)
light_obj.location = Vector((3.0, -2.0, 5.0))
light_obj.rotation_euler = (math.radians(40), math.radians(15), math.radians(25))
