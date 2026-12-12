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

# 2. Setup Materials
bark_mat = bpy.data.materials.new(name="Bark_TanBrown")
bark_mat.use_nodes = True
bsdf_bark = bark_mat.node_tree.nodes.get("Principled BSDF")
if bsdf_bark:
    bsdf_bark.inputs["Base Color"].default_value = (0.42, 0.30, 0.18, 1.0)
    bsdf_bark.inputs["Roughness"].default_value = 0.95

wood_mat = bpy.data.materials.new(name="Wood_CreamSplinters")
wood_mat.use_nodes = True
bsdf_wood = wood_mat.node_tree.nodes.get("Principled BSDF")
if bsdf_wood:
    bsdf_wood.inputs["Base Color"].default_value = (0.92, 0.85, 0.70, 1.0)
    bsdf_wood.inputs["Roughness"].default_value = 0.55

# 3. Procedural Parameters & Functions
ROOT_DATA = [
    (0.3, 0.48, 0.45),
    (1.5, 0.40, 0.40),
    (2.8, 0.52, 0.50),
    (4.1, 0.36, 0.42),
    (5.3, 0.44, 0.45),
]

def get_root_flare(angle, z_norm):
    """Calculates thick, smooth, rounded root flares tapering into the ground."""
    if z_norm >= 0.45:
        return 0.0
    
    z_factor = ((0.45 - z_norm) / 0.45) ** 1.8
    total_flare = 0.0
    
    for r_ang, r_str, r_wid in ROOT_DATA:
        d = abs((angle - r_ang + math.pi) % (2.0 * math.pi) - math.pi)
        if d < r_wid:
            profile = (math.cos((d / r_wid) * math.pi * 0.5)) ** 1.4
            total_flare += profile * r_str * z_factor
            
    return total_flare

def get_trunk_radius(angle, z_norm):
    """Calculates trunk radius with rounded root flares, deep bark furrows, and coarse bumps."""
    base_r = 0.80 - 0.18 * z_norm
    root_r = get_root_flare(angle, z_norm)
    
    # Bark furrows and plate structure
    primary_furrow = math.sin(16 * angle + math.sin(4 * z_norm)) * 0.04
    secondary_furrow = math.cos(32 * angle + 12 * z_norm) * 0.02
    
    # Large-grained coarse bark bumps (3D Perlin noise)
    noise_pos = Vector((math.cos(angle) * 2.5, math.sin(angle) * 2.5, z_norm * 4.5))
    coarse_bump = noise.noise(noise_pos) * 0.06
    
    fine_noise_pos = Vector((math.cos(angle) * 7.0, math.sin(angle) * 7.0, z_norm * 12.0))
    fine_bump = noise.noise(fine_noise_pos) * 0.025
    
    r = base_r + root_r + primary_furrow + secondary_furrow + coarse_bump + fine_bump
    return max(0.2, r)

def get_break_height(angle):
    """Calculates the jagged height profile of the main stump break line."""
    h = 1.05 + 0.18 * math.sin(2 * angle + 0.5) + 0.10 * math.cos(5 * angle)
    h += 0.05 * math.sin(11 * angle)
    return h

def get_top_surface_z(r_ratio, angle):
    """Calculates Z height of the solid broken wood top surface cross-section."""
    z_break = get_break_height(angle)
    center_dip = (1.0 - (r_ratio ** 1.5)) * 0.12
    ring_steps = math.sin(r_ratio * math.pi * 5.0) * 0.035
    shear_plane = (math.floor((angle + 0.3 * r_ratio) * 3.5 / math.pi) % 2) * 0.06
    
    grain_pos = Vector((r_ratio * math.cos(angle) * 6.0, r_ratio * math.sin(angle) * 6.0, 1.5))
    grain_disp = noise.noise(grain_pos) * 0.04
    
    return z_break - center_dip + ring_steps + shear_plane + grain_disp

def create_splinter(bm, origin, height, base_w, base_th, tilt_angle, tilt_dir, mat_index):
    """Generates a jagged wood fiber splinter blade/shard."""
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
    curve_x = random.uniform(-0.08, 0.08)
    curve_y = random.uniform(-0.08, 0.08)

    for i in range(num_seg + 1):
        t = i / num_seg

        w = base_w * (1.0 - (t ** 0.7)) + 0.002
        th = base_th * (1.0 - (t ** 0.9)) + 0.002

        if i == num_seg:
            w = 0.001
            th = 0.001

        cur_z = height * t
        cur_x = curve_x * (t ** 1.5) * height
        cur_y = curve_y * (t ** 1.5) * height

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
            f0 = bm.faces.new([prev_verts[0], prev_verts[1], curr_verts[1], curr_verts[0]])
            f1 = bm.faces.new([prev_verts[1], prev_verts[2], curr_verts[2], curr_verts[1]])
            f2 = bm.faces.new([prev_verts[2], prev_verts[3], curr_verts[3], curr_verts[2]])
            f3 = bm.faces.new([prev_verts[3], prev_verts[0], curr_verts[0], curr_verts[3]])

            for f in (f0, f1, f2, f3):
                f.material_index = mat_index

        prev_verts = curr_verts

    try:
        f_cap = bm.faces.new(prev_verts)
        f_cap.material_index = mat_index
    except:
        pass

# 4. Construct BMesh
bm = bmesh.new()

rings_body = 40
rings_top = 8
sectors = 64

# --- A. Build Side Trunk Grid ---
grid_body = []
for r_idx in range(rings_body + 1):
    z_norm = r_idx / rings_body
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

    grid_body.append(ring_verts)

# Side Bark Faces
for r_idx in range(rings_body):
    for s_idx in range(sectors):
        s_next = (s_idx + 1) % sectors
        v1 = grid_body[r_idx][s_idx]
        v2 = grid_body[r_idx][s_next]
        v3 = grid_body[r_idx + 1][s_next]
        v4 = grid_body[r_idx + 1][s_idx]

        f = bm.faces.new([v1, v2, v3, v4])
        f.material_index = 0  # Bark

# Bottom Cap
bottom_verts = grid_body[0]
center_bottom = bm.verts.new((0, 0, 0))
for s_idx in range(sectors):
    s_next = (s_idx + 1) % sectors
    f = bm.faces.new([center_bottom, bottom_verts[s_next], bottom_verts[s_idx]])
    f.material_index = 0

# --- B. Build Solid Broken Top Cross-Section Grid ---
grid_top = []

for tr_idx in range(1, rings_top + 1):
    r_ratio = tr_idx / rings_top
    top_ring = []

    for s_idx in range(sectors):
        angle = (s_idx / sectors) * 2.0 * math.pi
        r_outer = get_trunk_radius(angle, 1.0)
        r = r_ratio * r_outer
        x = r * math.cos(angle)
        y = r * math.sin(angle)
        z = get_top_surface_z(r_ratio, angle)

        if tr_idx == rings_top:
            v = grid_body[rings_body][s_idx]
            v.co.z = z
        else:
            v = bm.verts.new((x, y, z))

        top_ring.append(v)

    grid_top.append(top_ring)

# Connect Solid Top Faces (Wood Material)
center_top_z = get_top_surface_z(0.0, 0.0)
center_top = bm.verts.new((0, 0, center_top_z))

# Center fan
for s_idx in range(sectors):
    s_next = (s_idx + 1) % sectors
    f = bm.faces.new([center_top, grid_top[0][s_idx], grid_top[0][s_next]])
    f.material_index = 1

# Concentric rings
for tr_idx in range(rings_top - 1):
    for s_idx in range(sectors):
        s_next = (s_idx + 1) % sectors
        v1 = grid_top[tr_idx][s_idx]
        v2 = grid_top[tr_idx][s_next]
        v3 = grid_top[tr_idx + 1][s_next]
        v4 = grid_top[tr_idx + 1][s_idx]

        f = bm.faces.new([v1, v2, v3, v4])
        f.material_index = 1  # Wood

# --- C. Populate Deeply Embedded Wood Splinters ---

# Group A: Massive Torn Outer Slabs along break rim
num_slabs = 16
for i in range(num_slabs):
    angle = random.uniform(0, 2 * math.pi)
    r_ratio = random.uniform(0.75, 0.92)
    r_outer = get_trunk_radius(angle, 1.0)
    z_surf = get_top_surface_z(r_ratio, angle)
    
    pos = Vector((r_outer * r_ratio * math.cos(angle), r_outer * r_ratio * math.sin(angle), z_surf - 0.25))

    height = random.uniform(0.35, 0.60)
    width = random.uniform(0.10, 0.22)
    thick = random.uniform(0.03, 0.06)
    tilt_ang = random.uniform(0.05, 0.28)
    tilt_dir = angle + random.uniform(-0.4, 0.4)

    create_splinter(bm, pos, height, width, thick, tilt_ang, tilt_dir, mat_index=1)

# Group B: Medium Fractured Wood Blades across middle rings
num_blades = 45
for i in range(num_blades):
    angle = random.uniform(0, 2 * math.pi)
    r_ratio = random.uniform(0.35, 0.80)
    r_outer = get_trunk_radius(angle, 0.95)
    z_surf = get_top_surface_z(r_ratio, angle)

    pos = Vector((r_outer * r_ratio * math.cos(angle), r_outer * r_ratio * math.sin(angle), z_surf - 0.20))

    height = random.uniform(0.22, 0.45)
    width = random.uniform(0.04, 0.10)
    thick = random.uniform(0.015, 0.04)
    tilt_ang = random.uniform(0.05, 0.35)
    tilt_dir = random.uniform(0, 2 * math.pi)

    create_splinter(bm, pos, height, width, thick, tilt_ang, tilt_dir, mat_index=1)

# Group C: Fine Heartwood Shards and Fiber Needles
num_shards = 60
for i in range(num_shards):
    angle = random.uniform(0, 2 * math.pi)
    r_ratio = random.uniform(0.05, 0.45)
    r_outer = get_trunk_radius(angle, 0.9)
    z_surf = get_top_surface_z(r_ratio, angle)

    pos = Vector((r_outer * r_ratio * math.cos(angle), r_outer * r_ratio * math.sin(angle), z_surf - 0.15))

    height = random.uniform(0.12, 0.30)
    width = random.uniform(0.015, 0.04)
    thick = random.uniform(0.008, 0.02)
    tilt_ang = random.uniform(0.0, 0.40)
    tilt_dir = random.uniform(0, 2 * math.pi)

    create_splinter(bm, pos, height, width, thick, tilt_ang, tilt_dir, mat_index=1)

# 5. Finalize Mesh and Object
stump_mesh = bpy.data.meshes.new("TruncatedStumpMesh")
bm.to_mesh(stump_mesh)
bm.free()

stump_object = bpy.data.objects.new("Truncated_Stump", stump_mesh)
bpy.context.collection.objects.link(stump_object)

stump_object.data.materials.append(bark_mat)
stump_object.data.materials.append(wood_mat)

# 6. Smooth Shading Assignment
bpy.context.view_layer.objects.active = stump_object
stump_object.select_set(True)

for poly in stump_mesh.polygons:
    poly.use_smooth = (poly.material_index == 0)

stump_mesh.update()
