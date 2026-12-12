import bpy
import bmesh
import math
import random
from mathutils import Vector, Euler, noise

# 1. Clear existing scene
if bpy.context.object and bpy.context.object.mode != 'OBJECT':
    bpy.ops.object.mode_set(mode='OBJECT')

bpy.ops.object.select_all(action='SELECT')
bpy.ops.object.delete(confirm=False)

# Seed random generators for consistent high-quality procedural result
random.seed(202)

# 2. Setup Materials
bark_mat = bpy.data.materials.new(name="Bark_TanBrown")
bark_mat.use_nodes = True
nodes_bark = bark_mat.node_tree.nodes
bsdf_bark = nodes_bark.get("Principled BSDF")
if bsdf_bark:
    bsdf_bark.inputs["Base Color"].default_value = (0.42, 0.30, 0.18, 1.0)  # Sandy tan-brown
    bsdf_bark.inputs["Roughness"].default_value = 0.95

wood_mat = bpy.data.materials.new(name="Wood_CreamSplinters")
wood_mat.use_nodes = True
nodes_wood = wood_mat.node_tree.nodes
bsdf_wood = nodes_wood.get("Principled BSDF")
if bsdf_wood:
    bsdf_wood.inputs["Base Color"].default_value = (0.92, 0.85, 0.70, 1.0)  # Pale cream wood
    bsdf_wood.inputs["Roughness"].default_value = 0.55

# 3. Helper Functions for Geometry
def get_trunk_radius(angle, z_norm):
    """Calculates procedural trunk radius with asymmetric root buttresses, bark ridges, and bumps."""
    r = 0.85 - 0.22 * z_norm

    # 1. Organic asymmetric root buttresses at base (z_norm < 0.4)
    if z_norm < 0.4:
        flare_power = ((0.4 - z_norm) / 0.4) ** 2.0
        
        # Asymmetric root positions (angle, gaussian width, strength)
        roots = [
            (0.35, 0.38, 0.65),   # Major front-right root flare
            (1.55, 0.25, 0.30),   # Minor side flare
            (2.75, 0.48, 0.75),   # Large main rear flare
            (3.20, 0.30, 0.45),   # Secondary merged flare
            (4.45, 0.22, 0.25),   # Small flare
            (5.40, 0.42, 0.55),   # Medium front-left flare
        ]
        
        root_wave = 0.0
        for r_ang, r_w, r_s in roots:
            d_ang = math.atan2(math.sin(angle - r_ang), math.cos(angle - r_ang))
            root_wave += math.exp(-0.5 * (d_ang / r_w) ** 2) * r_s

        r += flare_power * root_wave

    # 2. Vertical bark furrows
    primary_furrow = math.sin(17 * angle + math.sin(6 * z_norm)) * 0.045
    secondary_furrow = math.cos(33 * angle + 12 * z_norm) * 0.02

    # 3. Rough, large-grained coarse bumps
    noise_vec = Vector((math.cos(angle) * 3.5, math.sin(angle) * 3.5, z_norm * 6.0))
    coarse_bump = noise.noise(noise_vec) * 0.045

    r += primary_furrow + secondary_furrow + coarse_bump
    return max(0.15, r)

def get_break_height(angle):
    """Calculates the jagged height profile of the main stump break line."""
    h = 1.15 + 0.25 * math.sin(2 * angle + 0.4) + 0.14 * math.cos(5 * angle)
    h += 0.07 * math.sin(11 * angle)
    return h

def create_splinter(bm, origin, height, base_w, base_th, tip_w_ratio=0.05, tip_th_ratio=0.05, tilt_angle=0.1, tilt_dir=0.0, mat_index=1):
    """Generates wood splinter/fragment geometry ranging from broad torn timber slabs to sharp needle fibers."""
    num_seg = 5
    prev_verts = []

    # Orientation frame
    z_axis = Vector((
        math.sin(tilt_angle) * math.cos(tilt_dir),
        math.sin(tilt_angle) * math.sin(tilt_dir),
        math.cos(tilt_angle)
    )).normalized()

    ref_vec = Vector((0, 0, 1)) if abs(z_axis.z) < 0.9 else Vector((1, 0, 0))
    x_axis = z_axis.cross(ref_vec).normalized()
    y_axis = z_axis.cross(x_axis).normalized()

    twist_rate = random.uniform(-0.35, 0.35)
    curve_x = random.uniform(-0.10, 0.10)
    curve_y = random.uniform(-0.10, 0.10)

    for i in range(num_seg + 1):
        t = i / num_seg

        # Taper width and thickness independently
        w = base_w * (1.0 - t * (1.0 - tip_w_ratio))
        th = base_th * (1.0 - t * (1.0 - tip_th_ratio))

        # Add slight structural jaggedness along length
        jag_x = (random.uniform(-0.06, 0.06) * base_w) if 0 < i < num_seg else 0.0
        jag_y = (random.uniform(-0.06, 0.06) * base_th) if 0 < i < num_seg else 0.0

        cur_z = height * t
        cur_x = curve_x * (t ** 1.5) * height + jag_x
        cur_y = curve_y * (t ** 1.5) * height + jag_y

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

    # Cap top face of fragment/splinter
    try:
        f_cap = bm.faces.new(prev_verts)
        f_cap.material_index = mat_index
    except:
        pass

# 4. Create Main Mesh Construction BMesh
bm = bmesh.new()

rings = 45
sectors = 72

# Build solid trunk body grid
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

# Create trunk side faces
for r_idx in range(rings):
    for s_idx in range(sectors):
        s_next = (s_idx + 1) % sectors
        v1 = grid[r_idx][s_idx]
        v2 = grid[r_idx][s_next]
        v3 = grid[r_idx + 1][s_next]
        v4 = grid[r_idx + 1][s_idx]

        f = bm.faces.new([v1, v2, v3, v4])
        f.material_index = 0  # Bark material

# Create bottom ground cap
bottom_verts = grid[0]
center_bottom = bm.verts.new((0, 0, 0))
for s_idx in range(sectors):
    s_next = (s_idx + 1) % sectors
    f = bm.faces.new([center_bottom, bottom_verts[s_next], bottom_verts[s_idx]])
    f.material_index = 0

# Create jagged top heartwood cap
top_verts = grid[rings]
center_top_height = sum(v.co.z for v in top_verts) / sectors - 0.15
center_top = bm.verts.new((0, 0, center_top_height))

for s_idx in range(sectors):
    s_next = (s_idx + 1) % sectors
    f = bm.faces.new([center_top, top_verts[s_idx], top_verts[s_next]])
    f.material_index = 1  # Wood material

# 5. Populate Varied Splinter & Broken Timber Geometry

# Group A: Massive Torn Timber Slabs & Heavy Fragments (Broad structural breaks)
num_slabs = 9
for i in range(num_slabs):
    angle = random.uniform(0, 2 * math.pi)
    r_factor = random.uniform(0.65, 0.92)
    z_break = get_break_height(angle)
    r_trunk = get_trunk_radius(angle, 1.0)
    pos = Vector((r_trunk * r_factor * math.cos(angle), r_trunk * r_factor * math.sin(angle), z_break - 0.12))

    height = random.uniform(0.65, 1.30)
    width = random.uniform(0.16, 0.32)       # Broad timber width
    thick = random.uniform(0.05, 0.11)       # Thick slab body
    tip_w = random.uniform(0.35, 0.65)        # Flat/torn break end instead of a needle tip
    tip_th = random.uniform(0.40, 0.70)
    tilt_ang = random.uniform(0.05, 0.22)
    tilt_dir = angle + random.uniform(-0.4, 0.4)

    create_splinter(bm, pos, height, width, thick, tip_w, tip_th, tilt_ang, tilt_dir, mat_index=1)

# Group B: Medium Fractured Wood Blades & Shards
num_blades = 35
for i in range(num_blades):
    angle = random.uniform(0, 2 * math.pi)
    r_factor = random.uniform(0.35, 0.88)
    z_break = get_break_height(angle) * (0.85 + 0.15 * r_factor)
    r_trunk = get_trunk_radius(angle, 0.9)
    pos = Vector((r_trunk * r_factor * math.cos(angle), r_trunk * r_factor * math.sin(angle), z_break - 0.06))

    height = random.uniform(0.45, 1.05)
    width = random.uniform(0.07, 0.16)
    thick = random.uniform(0.025, 0.055)
    tip_w = random.uniform(0.10, 0.30)
    tip_th = random.uniform(0.15, 0.35)
    tilt_ang = random.uniform(0.03, 0.28)
    tilt_dir = angle + random.uniform(-0.8, 0.8)

    create_splinter(bm, pos, height, width, thick, tip_w, tip_th, tilt_ang, tilt_dir, mat_index=1)

# Group C: Narrow Sharp Wood Spires
num_spires = 45
for i in range(num_spires):
    angle = random.uniform(0, 2 * math.pi)
    r_factor = random.uniform(0.20, 0.80)
    z_break = center_top_height + random.uniform(0.05, 0.25)
    r_trunk = get_trunk_radius(angle, 0.85)
    pos = Vector((r_trunk * r_factor * math.cos(angle), r_trunk * r_factor * math.sin(angle), z_break))

    height = random.uniform(0.30, 0.80)
    width = random.uniform(0.03, 0.075)
    thick = random.uniform(0.015, 0.035)
    tip_w = random.uniform(0.02, 0.10)
    tip_th = random.uniform(0.02, 0.10)
    tilt_ang = random.uniform(0.0, 0.30)
    tilt_dir = random.uniform(0, 2 * math.pi)

    create_splinter(bm, pos, height, width, thick, tip_w, tip_th, tilt_ang, tilt_dir, mat_index=1)

# Group D: Fine Wood Fibers & Needles
num_fibers = 60
for i in range(num_fibers):
    angle = random.uniform(0, 2 * math.pi)
    r_factor = random.uniform(0.05, 0.60)
    z_break = center_top_height + random.uniform(0.02, 0.20)
    r_trunk = get_trunk_radius(angle, 0.8)
    pos = Vector((r_trunk * r_factor * math.cos(angle), r_trunk * r_factor * math.sin(angle), z_break))

    height = random.uniform(0.15, 0.50)
    width = random.uniform(0.012, 0.028)
    thick = random.uniform(0.008, 0.018)
    tip_w = 0.01
    tip_th = 0.01
    tilt_ang = random.uniform(0.0, 0.35)
    tilt_dir = random.uniform(0, 2 * math.pi)

    create_splinter(bm, pos, height, width, thick, tip_w, tip_th, tilt_ang, tilt_dir, mat_index=1)

# 6. Build Object and Assign to Scene
stump_mesh = bpy.data.meshes.new("TruncatedStumpMesh")
bm.to_mesh(stump_mesh)
bm.free()

stump_object = bpy.data.objects.new("Truncated_Stump", stump_mesh)
bpy.context.collection.objects.link(stump_object)

# Assign Materials to Object
stump_object.data.materials.append(bark_mat)
stump_object.data.materials.append(wood_mat)

# 7. Final Mesh Adjustments (Normals & Smooth Shading)
bpy.context.view_layer.objects.active = stump_object
stump_object.select_set(True)

# Set smooth shading for organic trunk curvature, keep splinters crisp
for poly in stump_mesh.polygons:
    if poly.material_index == 0:
        poly.use_smooth = True
    else:
        poly.use_smooth = False

stump_mesh.update()
