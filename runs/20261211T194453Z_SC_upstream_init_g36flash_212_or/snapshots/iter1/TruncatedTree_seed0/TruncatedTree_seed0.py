import bpy
import bmesh
import math
import random
from mathutils import Vector, noise

# 1. Clear existing scene
if bpy.context.object and bpy.context.object.mode != 'OBJECT':
    bpy.ops.object.mode_set(mode='OBJECT')

bpy.ops.object.select_all(action='SELECT')
bpy.ops.object.delete(confirm=False)

random.seed(101)

# 2. Setup Procedural Materials
# Bark Material (Sandy Tan-Brown with Coarse Bump Texture)
bark_mat = bpy.data.materials.new(name="Bark_TanBrown")
bark_mat.use_nodes = True
nodes_bark = bark_mat.node_tree.nodes
links_bark = bark_mat.node_tree.links
nodes_bark.clear()

node_output = nodes_bark.new('ShaderNodeOutputMaterial')
bsdf_bark = nodes_bark.new('ShaderNodeBsdfPrincipled')
bsdf_bark.inputs['Roughness'].default_value = 0.95

tex_noise = nodes_bark.new('ShaderNodeTexNoise')
tex_noise.inputs['Scale'].default_value = 16.0
tex_noise.inputs['Detail'].default_value = 10.0
tex_noise.inputs['Roughness'].default_value = 0.75

color_ramp = nodes_bark.new('ShaderNodeValToRGB')
color_ramp.color_ramp.elements[0].position = 0.15
color_ramp.color_ramp.elements[0].color = (0.28, 0.18, 0.09, 1.0)  # Darker bark brown
color_ramp.color_ramp.elements[1].position = 0.85
color_ramp.color_ramp.elements[1].color = (0.48, 0.33, 0.19, 1.0)  # Sandy tan-brown

bump = nodes_bark.new('ShaderNodeBump')
bump.inputs['Strength'].default_value = 0.75
bump.inputs['Distance'].default_value = 0.06

links_bark.new(tex_noise.outputs['Factor'], color_ramp.inputs['Fac'])
links_bark.new(color_ramp.outputs['Color'], bsdf_bark.inputs['Base Color'])
links_bark.new(tex_noise.outputs['Factor'], bump.inputs['Height'])
links_bark.new(bump.outputs['Normal'], bsdf_bark.inputs['Normal'])
links_bark.new(bsdf_bark.outputs['BSDF'], node_output.inputs['Surface'])

# Fresh Splintered Wood Material (Pale Cream Wood)
wood_mat = bpy.data.materials.new(name="Wood_CreamSplinters")
wood_mat.use_nodes = True
nodes_wood = wood_mat.node_tree.nodes
bsdf_wood = nodes_wood.get("Principled BSDF")
if bsdf_wood:
    bsdf_wood.inputs["Base Color"].default_value = (0.94, 0.88, 0.73, 1.0)  # Pale cream wood
    bsdf_wood.inputs["Roughness"].default_value = 0.5

# 3. Procedural Shape Functions
def get_trunk_radius(angle, z_norm):
    """Calculates realistic thick trunk shape with root flare and coarse bark ridges."""
    r = 0.82 - 0.20 * z_norm

    # Organic thick root flares flaring outward at base
    root_flare = math.exp(-z_norm * 5.5) * (0.32 * (math.cos(2.5 * angle)**2) + 0.18 * (math.sin(4 * angle)**2))
    r += root_flare

    # Deep coarse vertical bark furrows & ridges
    furrow = 0.045 * math.sin(18 * angle + 2.0 * math.sin(4 * z_norm))
    furrow += 0.02 * math.cos(38 * angle + 8.0 * z_norm)

    # Large-grained bumpy geometric distortion
    n_pos = Vector((math.cos(angle) * 3.0, math.sin(angle) * 3.0, z_norm * 5.0))
    bump_disp = (noise.noise(n_pos) - 0.5) * 0.09

    return max(0.2, r + furrow + bump_disp)

def get_break_height(angle):
    """Irregular jagged height break profile for the broken stump."""
    h = 1.1 + 0.25 * math.sin(2 * angle + 0.5) + 0.15 * math.cos(5 * angle - 0.2)
    h += 0.08 * math.sin(12 * angle)
    return h

def create_splinter(bm, origin, height, base_w, base_th, tilt_angle, tilt_dir, mat_index):
    """Generates sharp, tapered, fragmented wood fiber splinters."""
    num_seg = 5
    prev_verts = []

    z_axis = Vector((
        math.sin(tilt_angle) * math.cos(tilt_dir),
        math.sin(tilt_angle) * math.sin(tilt_dir),
        math.cos(tilt_angle)
    )).normalized()

    ref_vec = Vector((0, 0, 1)) if abs(z_axis.z) < 0.9 else Vector((1, 0, 0))
    x_axis = z_axis.cross(ref_vec).normalized()
    y_axis = z_axis.cross(x_axis).normalized()

    twist_rate = random.uniform(-0.3, 0.3)
    curve_x = random.uniform(-0.1, 0.1)
    curve_y = random.uniform(-0.1, 0.1)

    for i in range(num_seg + 1):
        t = i / num_seg

        w = base_w * ((1.0 - t) ** 0.75) + 0.001
        th = base_th * ((1.0 - t) ** 0.85) + 0.001

        cur_z = height * t
        cur_x = curve_x * (t ** 1.6) * height
        cur_y = curve_y * (t ** 1.6) * height

        center = origin + z_axis * cur_z + x_axis * cur_x + y_axis * cur_y

        ang = t * twist_rate
        cos_a, sin_a = math.cos(ang), math.sin(ang)

        dx_w = (x_axis * cos_a + y_axis * sin_a) * (w * 0.5)
        dy_th = (-x_axis * sin_a + y_axis * cos_a) * (th * 0.5)

        v0 = center - dx_w - dy_th
        v1 = center + dx_w - dy_th
        v2 = center + dx_w + dy_th
        v3 = center - dx_w + dy_th

        curr_verts = [bm.verts.new(v) for v in (v0, v1, v2, v3)]

        if prev_verts:
            for j in range(4):
                f = bm.faces.new([prev_verts[j], prev_verts[(j + 1) % 4], curr_verts[(j + 1) % 4], curr_verts[j]])
                f.material_index = mat_index

        prev_verts = curr_verts

    try:
        f_cap = bm.faces.new(prev_verts)
        f_cap.material_index = mat_index
    except:
        pass

# 4. Construct Main Mesh
bm = bmesh.new()

rings = 50
sectors = 80

grid = []
for r_idx in range(rings + 1):
    z_norm = r_idx / rings
    ring_verts = []

    for s_idx in range(sectors):
        angle = (s_idx / sectors) * 2.0 * math.pi
        z_max = get_break_height(angle)
        z_pos = z_norm * z_max

        r = get_trunk_radius(angle, z_norm)
        x = r * math.cos(angle)
        y = r * math.sin(angle)

        v = bm.verts.new((x, y, z_pos))
        ring_verts.append(v)

    grid.append(ring_verts)

# Create outer trunk bark faces
for r_idx in range(rings):
    for s_idx in range(sectors):
        s_next = (s_idx + 1) % sectors
        v1, v2 = grid[r_idx][s_idx], grid[r_idx][s_next]
        v3, v4 = grid[r_idx + 1][s_next], grid[r_idx + 1][s_idx]

        f = bm.faces.new([v1, v2, v3, v4])
        f.material_index = 0  # Bark

# Base cap
bottom_verts = grid[0]
center_bottom = bm.verts.new((0, 0, 0))
for s_idx in range(sectors):
    s_next = (s_idx + 1) % sectors
    f = bm.faces.new([center_bottom, bottom_verts[s_next], bottom_verts[s_idx]])
    f.material_index = 0

# Broken interior wood cap
top_verts = grid[rings]
center_top_height = sum(v.co.z for v in top_verts) / sectors - 0.18
center_top = bm.verts.new((0, 0, center_top_height))

for s_idx in range(sectors):
    s_next = (s_idx + 1) % sectors
    f = bm.faces.new([center_top, top_verts[s_idx], top_verts[s_next]])
    f.material_index = 1  # Wood

# 5. Populate Explosive Sharp Splinter Geometry
# Primary tall outer spires
for i in range(18):
    angle = random.uniform(0, 2 * math.pi)
    r_factor = random.uniform(0.72, 0.94)
    z_break = get_break_height(angle)
    r_trunk = get_trunk_radius(angle, 1.0)
    pos = Vector((r_trunk * r_factor * math.cos(angle), r_trunk * r_factor * math.sin(angle), z_break - 0.12))

    height = random.uniform(0.8, 1.4)
    width = random.uniform(0.08, 0.15)
    thick = random.uniform(0.02, 0.05)
    tilt_ang = random.uniform(0.05, 0.22)
    tilt_dir = angle + random.uniform(-0.3, 0.3)

    create_splinter(bm, pos, height, width, thick, tilt_ang, tilt_dir, mat_index=1)

# Medium interior torn blades
for i in range(65):
    angle = random.uniform(0, 2 * math.pi)
    r_factor = random.uniform(0.35, 0.85)
    z_break = get_break_height(angle) * (0.82 + 0.18 * r_factor)
    r_trunk = get_trunk_radius(angle, 0.9)
    pos = Vector((r_trunk * r_factor * math.cos(angle), r_trunk * r_factor * math.sin(angle), z_break - 0.08))

    height = random.uniform(0.45, 1.0)
    width = random.uniform(0.03, 0.08)
    thick = random.uniform(0.015, 0.035)
    tilt_ang = random.uniform(0.02, 0.3)
    tilt_dir = angle + random.uniform(-0.8, 0.8)

    create_splinter(bm, pos, height, width, thick, tilt_ang, tilt_dir, mat_index=1)

# Dense core fiber needles
for i in range(110):
    angle = random.uniform(0, 2 * math.pi)
    r_factor = random.uniform(0.03, 0.45)
    z_break = center_top_height + random.uniform(0.02, 0.22)
    r_trunk = get_trunk_radius(angle, 0.8)
    pos = Vector((r_trunk * r_factor * math.cos(angle), r_trunk * r_factor * math.sin(angle), z_break))

    height = random.uniform(0.2, 0.7)
    width = random.uniform(0.01, 0.03)
    thick = random.uniform(0.008, 0.02)
    tilt_ang = random.uniform(0.0, 0.38)
    tilt_dir = random.uniform(0, 2 * math.pi)

    create_splinter(bm, pos, height, width, thick, tilt_ang, tilt_dir, mat_index=1)

# 6. Final Object & Smooth Shading Assembly
stump_mesh = bpy.data.meshes.new("TruncatedStumpMesh")
bm.to_mesh(stump_mesh)
bm.free()

stump_object = bpy.data.objects.new("Truncated_Stump", stump_mesh)
bpy.context.collection.objects.link(stump_object)

stump_object.data.materials.append(bark_mat)
stump_object.data.materials.append(wood_mat)

bpy.context.view_layer.objects.active = stump_object
stump_object.select_set(True)

for poly in stump_mesh.polygons:
    poly.use_smooth = (poly.material_index == 0)

stump_mesh.update()