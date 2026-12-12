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

# Seed random generators for consistent high-quality procedural result
random.seed(101)

# 2. Setup Materials
bark_mat = bpy.data.materials.new(name="Bark_TanBrown")
bark_mat.use_nodes = True
nodes_bark = bark_mat.node_tree.nodes
bsdf_bark = nodes_bark.get("Principled BSDF")
if bsdf_bark:
    bsdf_bark.inputs["Base Color"].default_value = (0.42, 0.30, 0.18, 1.0)
    bsdf_bark.inputs["Roughness"].default_value = 0.95

wood_mat = bpy.data.materials.new(name="Wood_CreamSplinters")
wood_mat.use_nodes = True
nodes_wood = wood_mat.node_tree.nodes
bsdf_wood = nodes_wood.get("Principled BSDF")
if bsdf_wood:
    bsdf_wood.inputs["Base Color"].default_value = (0.92, 0.85, 0.70, 1.0)
    bsdf_wood.inputs["Roughness"].default_value = 0.60

# 3. Helper Functions for Geometry
def get_trunk_radius(angle, z_norm):
    """Calculates procedural trunk radius with root flares, bark ridges, and coarse bumps."""
    r = 0.85 - 0.20 * z_norm

    # Root buttresses near ground level (z_norm < 0.35)
    if z_norm < 0.35:
        flare_power = ((0.35 - z_norm) / 0.35) ** 2.2
        root_wave = (math.cos(5 * angle + 0.3) ** 4) * 0.45 + (math.sin(3 * angle - 0.5) ** 2) * 0.20
        r += flare_power * root_wave

    # Deep vertical bark furrows
    primary_furrow = math.sin(16 * angle + math.sin(5 * z_norm)) * 0.05
    secondary_furrow = math.cos(32 * angle + 10 * z_norm) * 0.025

    # Coarse bark bumps
    noise_vec = Vector((math.cos(angle) * 3.5, math.sin(angle) * 3.5, z_norm * 6.0))
    coarse_bump = noise.noise(noise_vec) * 0.045

    r += primary_furrow + secondary_furrow + coarse_bump
    return max(0.15, r)

def get_break_height(angle):
    """Calculates the jagged height profile of the main stump break line."""
    h = 1.15 + 0.20 * math.sin(2 * angle + 0.4) + 0.12 * math.cos(5 * angle)
    h += 0.06 * math.sin(11 * angle)
    return h

def create_splinter(bm, origin, height, base_w, base_th, tip_w_ratio, tip_th_ratio, tilt_angle, tilt_dir, mat_index=1):
    """Generates a thick, sharp, wedge-like fractured wood splinter embedded in the stump."""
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

    twist_rate = random.uniform(-0.25, 0.25)
    curve_x = random.uniform(-0.06, 0.06)
    curve_y = random.uniform(-0.06, 0.06)

    for i in range(num_seg + 1):
        t = i / num_seg

        w = base_w * ((1.0 - t) + t * tip_w_ratio)
        th = base_th * ((1.0 - t) + t * tip_th_ratio)

        cur_z = height * t
        cur_x = curve_x * (t ** 1.4) * height
        cur_y = curve_y * (t ** 1.4) * height

        center = origin + z_axis * cur_z + x_axis * cur_x + y_axis * cur_y

        ang = t * twist_rate
        cos_a, sin_a = math.cos(ang), math.sin(ang)

        dx_w = (x_axis * cos_a + y_axis * sin_a) * (w * 0.5)
        dy_th = (-x_axis * sin_a + y_axis * cos_a) * (th * 0.5)

        v0 = center - dx_w - dy_th
        v1 = center + dx_w - dy_th
        v2 = center + dx_w + dy_th
        v3 = center - dx_w + dy_th

        bm_v0 = bm.verts.new(v0)
        bm_v1 = bm.verts.new(v1)
        bm_v2 = bm.verts.new(v2)
        bm_v3 = bm.verts.new(v3)

        curr_verts = [bm_v0, bm_v1, bm_v2, bm_v3]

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

# 4. Create Main Mesh Construction BMesh
bm = bmesh.new()

rings = 40
sectors = 72

# Build solid trunk body side grid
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

# Create trunk side faces (Bark)
for r_idx in range(rings):
    for s_idx in range(sectors):
        s_next = (s_idx + 1) % sectors
        v1 = grid[r_idx][s_idx]
        v2 = grid[r_idx][s_next]
        v3 = grid[r_idx + 1][s_next]
        v4 = grid[r_idx + 1][s_idx]

        f = bm.faces.new([v1, v2, v3, v4])
        f.material_index = 0

# Create bottom ground cap
bottom_verts = grid[0]
center_bottom = bm.verts.new((0, 0, 0))
for s_idx in range(sectors):
    s_next = (s_idx + 1) % sectors
    f = bm.faces.new([center_bottom, bottom_verts[s_next], bottom_verts[s_idx]])
    f.material_index = 0

# Create solid uneven fractured top wood cross-section cap
top_num_rings = 8
top_grid = []

center_z_base = sum(v.co.z for v in grid[rings]) / sectors - 0.08
center_top = bm.verts.new((0, 0, center_z_base))
top_grid.append([center_top])

for tr_idx in range(1, top_num_rings + 1):
    r_ratio = tr_idx / top_num_rings
    if tr_idx == top_num_rings:
        # Outer rim matches top of trunk walls seamlessly
        top_grid.append(grid[rings])
    else:
        ring_verts = []
        for s_idx in range(sectors):
            angle = (s_idx / sectors) * 2.0 * math.pi
            r_outer = get_trunk_radius(angle, 1.0)
            r_curr = r_outer * r_ratio

            z_rim = grid[rings][s_idx].co.z
            z_noise = noise.noise(Vector((math.cos(angle) * 3.0, math.sin(angle) * 3.0, r_ratio * 4.0))) * 0.05
            z_curr = center_z_base + (z_rim - center_z_base) * (r_ratio ** 0.8) + z_noise

            x = r_curr * math.cos(angle)
            y = r_curr * math.sin(angle)

            v = bm.verts.new((x, y, z_curr))
            ring_verts.append(v)
        top_grid.append(ring_verts)

# Top cap faces (Wood)
for tr_idx in range(top_num_rings):
    if tr_idx == 0:
        c_v = top_grid[0][0]
        for s_idx in range(sectors):
            s_next = (s_idx + 1) % sectors
            f = bm.faces.new([c_v, top_grid[1][s_idx], top_grid[1][s_next]])
            f.material_index = 1
    else:
        for s_idx in range(sectors):
            s_next = (s_idx + 1) % sectors
            v1 = top_grid[tr_idx][s_idx]
            v2 = top_grid[tr_idx][s_next]
            v3 = top_grid[tr_idx + 1][s_next]
            v4 = top_grid[tr_idx + 1][s_idx]
            f = bm.faces.new([v1, v2, v3, v4])
            f.material_index = 1

# 5. Populate Fractured Wood Fiber Splinters (Deeply embedded in solid trunk)

# Group A: Massive Outer Torn Sapwood Slabs / Spires
num_slabs = 22
for i in range(num_slabs):
    angle = random.uniform(0, 2 * math.pi)
    r_factor = random.uniform(0.75, 0.96)
    z_break = get_break_height(angle)
    r_trunk = get_trunk_radius(angle, 1.0)

    # Sink splinter origin deep into the top surface (0.25m below break line)
    pos = Vector((
        r_trunk * r_factor * math.cos(angle),
        r_trunk * r_factor * math.sin(angle),
        z_break - 0.25
    ))

    height = random.uniform(0.40, 0.65)
    width = random.uniform(0.12, 0.22)
    thick = random.uniform(0.04, 0.09)
    tip_w = random.uniform(0.15, 0.35)
    tip_th = random.uniform(0.15, 0.30)
    tilt_ang = random.uniform(0.04, 0.18)
    tilt_dir = angle + random.uniform(-0.3, 0.3)

    create_splinter(bm, pos, height, width, thick, tip_w, tip_th, tilt_ang, tilt_dir, mat_index=1)

# Group B: Medium Fractured Wood Blades
num_blades = 50
for i in range(num_blades):
    angle = random.uniform(0, 2 * math.pi)
    r_factor = random.uniform(0.35, 0.75)
    z_break = get_break_height(angle) * (0.85 + 0.15 * r_factor)
    r_trunk = get_trunk_radius(angle, 0.9)

    pos = Vector((
        r_trunk * r_factor * math.cos(angle),
        r_trunk * r_factor * math.sin(angle),
        z_break - 0.25
    ))

    height = random.uniform(0.25, 0.48)
    width = random.uniform(0.07, 0.14)
    thick = random.uniform(0.03, 0.07)
    tip_w = random.uniform(0.15, 0.30)
    tip_th = random.uniform(0.15, 0.30)
    tilt_ang = random.uniform(0.03, 0.22)
    tilt_dir = angle + random.uniform(-0.6, 0.6)

    create_splinter(bm, pos, height, width, thick, tip_w, tip_th, tilt_ang, tilt_dir, mat_index=1)

# Group C: Inner Core Wood Chunks & Fibers
num_fibers = 60
for i in range(num_fibers):
    angle = random.uniform(0, 2 * math.pi)
    r_factor = random.uniform(0.05, 0.40)
    z_break = center_z_base + 0.04
    r_trunk = get_trunk_radius(angle, 0.8)

    pos = Vector((
        r_trunk * r_factor * math.cos(angle),
        r_trunk * r_factor * math.sin(angle),
        z_break - 0.20
    ))

    height = random.uniform(0.18, 0.35)
    width = random.uniform(0.04, 0.09)
    thick = random.uniform(0.02, 0.05)
    tip_w = random.uniform(0.20, 0.40)
    tip_th = random.uniform(0.20, 0.40)
    tilt_ang = random.uniform(0.0, 0.28)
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

# Smooth shading for organic trunk bark, flat/crisp for sharp splinters
for poly in stump_mesh.polygons:
    if poly.material_index == 0:
        poly.use_smooth = True
    else:
        poly.use_smooth = False

stump_mesh.update()
