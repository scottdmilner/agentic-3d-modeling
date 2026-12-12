import bpy
import bmesh
import math
import random
from mathutils import Vector, Matrix, Quaternion

# 1. Clear default scene objects
bpy.ops.object.select_all(action='SELECT')
bpy.ops.object.delete(confirm=False)

random.seed(42)

# 2. Create Object & Mesh
mesh = bpy.data.meshes.new("MossFragmentMesh")
obj = bpy.data.objects.new("MossFragment", mesh)
bpy.context.collection.objects.link(obj)

bm = bmesh.new()

# Crescent wedge grid parameters
N_ARC = 40
N_RAD = 20
THETA_MAX = 1.2
R_CENTER = 1.2
W0 = 0.42
H_MAX = 0.45

top_verts = {}
bot_verts = {}

for i in range(N_ARC + 1):
    u = i / N_ARC
    theta = -THETA_MAX + 2.0 * THETA_MAX * u
    arc_factor = math.cos((theta / THETA_MAX) * (math.pi / 2.1))
    arc_factor = max(0.05, arc_factor ** 0.6)
    
    w = W0 * arc_factor
    r_in = R_CENTER - w
    r_out = R_CENTER + w
    
    for j in range(N_RAD + 1):
        v_rad = j / N_RAD
        r = r_in + v_rad * (r_out - r_in)
        
        x = r * math.cos(theta)
        y = r * math.sin(theta)
        
        rad_profile = math.sin(math.pi * v_rad) ** 0.7
        z_top = H_MAX * rad_profile * arc_factor
        macro_bump = 0.03 * math.sin(5 * x + 3 * y) * math.cos(4 * x - 6 * y)
        z_top = max(0.005, z_top + macro_bump * rad_profile)
        
        v_top = bm.verts.new((x, y, z_top))
        v_bot = bm.verts.new((x, y, 0.0))
        
        top_verts[(i, j)] = v_top
        bot_verts[(i, j)] = v_bot

# Build grid faces
for i in range(N_ARC):
    for j in range(N_RAD):
        bm.faces.new((top_verts[(i, j)], top_verts[(i + 1, j)], top_verts[(i + 1, j + 1)], top_verts[(i, j + 1)]))
        bm.faces.new((bot_verts[(i, j)], bot_verts[(i, j + 1)], bot_verts[(i + 1, j + 1)], bot_verts[(i + 1, j)]))

# Side wall faces
for i in range(N_ARC):
    bm.faces.new((top_verts[(i, 0)], bot_verts[(i, 0)], bot_verts[(i + 1, 0)], top_verts[(i + 1, 0)]))
    bm.faces.new((top_verts[(i, N_RAD)], top_verts[(i + 1, N_RAD)], bot_verts[(i + 1, N_RAD)], bot_verts[(i, N_RAD)]))

# Tip end caps
for j in range(N_RAD):
    bm.faces.new((top_verts[(0, j)], top_verts[(0, j + 1)], bot_verts[(0, j + 1)], bot_verts[(0, j)]))
    bm.faces.new((top_verts[(N_ARC, j)], bot_verts[(N_ARC, j)], bot_verts[(N_ARC, j + 1)], top_verts[(N_ARC, j + 1)]))

# 3. Add Micro Moss Foliage Shoots
def add_moss_shoot(bm, pos, normal, scale):
    up = Vector((0, 0, 1))
    norm = normal.normalized()
    if norm.length < 0.05:
        norm = up
    
    rot_base = up.rotation_difference(norm)
    yaw = Quaternion(norm, random.uniform(0, 2.0 * math.pi))
    tilt_axis = norm.cross(Vector((random.uniform(-1, 1), random.uniform(-1, 1), 0.2)))
    if tilt_axis.length < 0.001:
        tilt_axis = Vector((1, 0, 0))
    else:
        tilt_axis = tilt_axis.normalized()
    tilt = Quaternion(tilt_axis, random.uniform(-0.3, 0.3))
    orient = tilt @ yaw @ rot_base
    
    num_leaves = random.randint(4, 7)
    for l in range(num_leaves):
        angle = (2.0 * math.pi * l / num_leaves) + random.uniform(-0.2, 0.2)
        leaf_len = scale * random.uniform(0.8, 1.3)
        leaf_width = scale * 0.25
        
        r_base = scale * 0.08
        bx = pos.x + math.cos(angle) * r_base
        by = pos.y + math.sin(angle) * r_base
        bz = pos.z
        
        out_dir = orient @ Vector((math.cos(angle), math.sin(angle), 0.5)).normalized()
        p_base = Vector((bx, by, bz))
        p_mid = p_base + out_dir * (leaf_len * 0.5) + Vector((0, 0, leaf_len * 0.1))
        p_tip = p_base + out_dir * leaf_len
        
        perp = out_dir.cross(Vector((0, 0, 1)))
        if perp.length < 0.001:
            perp = out_dir.cross(Vector((1, 0, 0)))
        perp = perp.normalized() * (leaf_width * 0.5)
        
        v_b_l = bm.verts.new(p_base - perp * 0.7)
        v_b_r = bm.verts.new(p_base + perp * 0.7)
        v_m_l = bm.verts.new(p_mid - perp)
        v_m_r = bm.verts.new(p_mid + perp)
        v_tip = bm.verts.new(p_tip)
        
        bm.faces.new((v_b_l, v_b_r, v_m_r, v_m_l))
        bm.faces.new((v_m_l, v_m_r, v_tip))

for i in range(N_ARC):
    for j in range(N_RAD):
        v1 = top_verts[(i, j)].co
        v2 = top_verts[(i + 1, j)].co
        v3 = top_verts[(i + 1, j + 1)].co
        v4 = top_verts[(i, j + 1)].co
        norm = (v2 - v1).cross(v4 - v1).normalized()
        
        shoots = random.randint(2, 3)
        for _ in range(shoots):
            r_u, r_v = random.uniform(0.1, 0.9), random.uniform(0.1, 0.9)
            p = (1 - r_u) * (1 - r_v) * v1 + r_u * (1 - r_v) * v2 + r_u * r_v * v3 + (1 - r_u) * r_v * v4
            add_moss_shoot(bm, p, norm, random.uniform(0.05, 0.08))

# 4. Add Base Rhizoid Strands
def add_rhizoid(bm, start_p, length):
    curr_p = Vector(start_p)
    angle = random.uniform(0, 2 * math.pi)
    dir_vec = Vector((math.cos(angle), math.sin(angle), -0.1)).normalized()
    segments = 3
    step = length / segments
    w = 0.006
    
    prev_v1, prev_v2 = None, None
    for s in range(segments + 1):
        p = curr_p + Vector((random.uniform(-0.005, 0.005), random.uniform(-0.005, 0.005), random.uniform(-0.002, 0.001)))
        perp = Vector((dir_vec.y, -dir_vec.x, 0))
        if perp.length < 0.001:
            perp = Vector((1, 0, 0))
        else:
            perp = perp.normalized()
        perp = perp * (w * (1.0 - 0.5 * (s / segments)))
        v1 = bm.verts.new(p - perp)
        v2 = bm.verts.new(p + perp)
        if prev_v1 and prev_v2:
            bm.faces.new((prev_v1, prev_v2, v2, v1))
        prev_v1, prev_v2 = v1, v2
        curr_p += dir_vec * step

for i in range(0, N_ARC, 2):
    add_rhizoid(bm, bot_verts[(i, 0)].co, random.uniform(0.04, 0.08))
    add_rhizoid(bm, bot_verts[(i, N_RAD)].co, random.uniform(0.04, 0.08))

bmesh.ops.recalc_face_normals(bm, faces=bm.faces)

# Center bounding box along X/Y and set flat base at Z=0
min_x = min(v.co.x for v in bm.verts)
max_x = max(v.co.x for v in bm.verts)
min_y = min(v.co.y for v in bm.verts)
max_y = max(v.co.y for v in bm.verts)
min_z = min(v.co.z for v in bm.verts)

cx = (min_x + max_x) / 2.0
cy = (min_y + max_y) / 2.0

for v in bm.verts:
    v.co.x -= cx
    v.co.y -= cy
    v.co.z -= min_z

bm.to_mesh(mesh)
bm.free()

for poly in mesh.polygons:
    poly.use_smooth = True
mesh.update()

# 5. Procedural Muted Olive-Brown Material Setup
mat = bpy.data.materials.new(name="Muted_Olive_Brown_Moss")
mat.use_nodes = True
nodes = mat.node_tree.nodes
links = mat.node_tree.links
nodes.clear()

output_node = nodes.new(type='ShaderNodeOutputMaterial')
bsdf_node = nodes.new(type='ShaderNodeBsdfPrincipled')
noise_node = nodes.new(type='ShaderNodeTexNoise')
ramp_node = nodes.new(type='ShaderNodeValToRGB')
bump_node = nodes.new(type='ShaderNodeBump')

# Configure Noise Texture
if 'Scale' in noise_node.inputs:
    noise_node.inputs['Scale'].default_value = 35.0
if 'Detail' in noise_node.inputs:
    noise_node.inputs['Detail'].default_value = 8.0
if 'Roughness' in noise_node.inputs:
    noise_node.inputs['Roughness'].default_value = 0.7

# Muted Olive-Brown Palette
color_ramp = ramp_node.color_ramp
color_ramp.elements[0].position = 0.0
color_ramp.elements[0].color = (0.07, 0.04, 0.015, 1.0)   # Dark earth brown base

e1 = color_ramp.elements.new(0.35)
e1.color = (0.15, 0.12, 0.04, 1.0)                       # Muted dark olive-brown

e2 = color_ramp.elements.new(0.70)
e2.color = (0.20, 0.19, 0.06, 1.0)                       # Medium olive green-brown

e3 = color_ramp.elements.new(0.92)
e3.color = (0.26, 0.27, 0.08, 1.0)                       # Muted olive leaf highlight

noise_out = noise_node.outputs['Factor'] if 'Factor' in noise_node.outputs else noise_node.outputs[0]
links.new(noise_out, ramp_node.inputs[0])

base_color_in = bsdf_node.inputs['Base Color'] if 'Base Color' in bsdf_node.inputs else bsdf_node.inputs[0]
links.new(ramp_node.outputs[0], base_color_in)

# Bump Texture for fine surface detail
bump_node.inputs['Strength'].default_value = 0.5
bump_node.inputs['Distance'].default_value = 0.015
links.new(noise_out, bump_node.inputs['Height'])

normal_in = bsdf_node.inputs['Normal'] if 'Normal' in bsdf_node.inputs else bsdf_node.inputs[5]
links.new(bump_node.outputs['Normal'], normal_in)

links.new(bsdf_node.outputs[0], output_node.inputs[0])

if 'Roughness' in bsdf_node.inputs:
    bsdf_node.inputs['Roughness'].default_value = 0.92

obj.data.materials.append(mat)