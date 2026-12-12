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

# Seed random generators for consistent procedural result
random.seed(2025)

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
    bsdf_wood.inputs["Roughness"].default_value = 0.60

# 3. Helper Functions for Geometry
def get_trunk_radius(angle, z_norm):
    """Calculates procedural trunk radius with root flares, bark ridges, and coarse bumps."""
    r = 0.90 - 0.20 * z_norm

    # Root buttresses near ground level
    if z_norm < 0.35:
        flare_power = ((0.35 - z_norm) / 0.35) ** 2.2
        root_wave = (math.cos(5 * angle + 0.3) ** 4) * 0.45 + (math.sin(3 * angle - 0.5) ** 2) * 0.20
        r += flare_power * root_wave

    # Bark furrows
    primary_furrow = math.sin(16 * angle + math.sin(5 * z_norm)) * 0.05
    secondary_furrow = math.cos(32 * angle + 10 * z_norm) * 0.025

    # Coarse bumps
    noise_vec = Vector((math.cos(angle) * 3.5, math.sin(angle) * 3.5, z_norm * 6.0))
    coarse_bump = noise.noise(noise_vec) * 0.045

    r += primary_furrow + secondary_furrow + coarse_bump
    return max(0.15, r)

def get_break_height(angle):
    """Calculates the jagged height profile of the main stump break line."""
    h = 1.15 + 0.25 * math.sin(2 * angle + 0.4) + 0.14 * math.cos(5 * angle)
    h += 0.07 * math.sin(11 * angle)
    return h

def create_thick_splinter(bm, origin, height, base_w, base_th, tilt_angle, tilt_dir, mat_index):
    """Generates a thick, solid, blade-like torn wood fiber splinter integrated into the stump."""
    num_seg = 6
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

    twist_rate = random.uniform(-0.3, 0.3)
    curve_x = random.uniform(-0.15, 0.15)
    curve_y = random.uniform(-0.15, 0.15)

    for i in range(num_seg + 1):
        t = i / num_seg

        # Taper profile: thick sturdy base transitioning to sharp jagged tip
        w = base_w * (1.0 - (t ** 0.75)) + 0.005
        th = base_th * (1.0 - (t ** 0.90)) + 0.003

        if i == num_seg:
            w = 0.002
            th = 0.002

        cur_z = height * t
        cur_x = curve_x * (t ** 1.6) * height
        cur_y = curve_y * (t ** 1.6) * height

        center = origin + z_axis * cur_z + x_axis * cur_x + y_axis * cur_y

        # Local rotation / twist along grain
        ang = t * twist_rate
        cos_a, sin_a = math.cos(ang), math.sin(ang)

        dx_w = (x_axis * cos_a + y_axis * sin_a) * (w * 0.5)
        dy_th = (-x_axis * sin_a + y_axis * cos_a) * (th * 0.5)

        # 4 corners of cross section
        v0 = center - dx_w - dy_th
        v1 = center + dx_w - dy_th
        v2 = center + dx_w + dy_th
        v3 = center - dx_w + dy_th

        curr_verts = [bm.verts.new(v0), bm.verts.new(v1), bm.verts.new(v2), bm.verts.new(v3)]

        if prev_verts:
            f0 = bm.faces.new([prev_verts[0], prev_verts[1], curr_verts[1], curr_verts[0]])
            f1 = bm.faces.new([prev_verts[1], prev_verts[2], curr_verts[2], curr_verts[1]])
            f2 = bm.faces.new([prev_verts[2], prev_verts[3], curr_verts[3], curr_verts[2]])
            f3 = bm.faces.new([prev_verts[3], prev_verts[0], curr_verts[0], curr_verts[3]])

            for f in (f0, f1, f2, f3):
                f.material_index = mat_index

        prev_verts = curr_verts

    # Cap tip face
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

# Create trunk side faces (Bark)
for r_idx in range(rings):
    for s_idx in range(sectors):
        s_next = (s_idx + 1) % sectors
        v1 = grid[r_idx][s_idx]
        v2 = grid[r_idx][s_next]
        v3 = grid[r_idx + 1][s_next]
        v4 = grid[r_idx + 1][s_idx]

        f = bm.faces.new([v1, v2, v3, v4])
        f.material_index = 0  # Bark material

# Create bottom cap (Bark)
bottom_verts = grid[0]
center_bottom = bm.verts.new((0, 0, 0))
for s_idx in range(sectors):
    s_next = (s_idx + 1) % sectors
    f = bm.faces.new([center_bottom, bottom_verts[s_next], bottom_verts[s_idx]])
    f.material_index = 0

# 5. Create Solid Jagged Inner Wood Cross-Section Top Interior
# Instead of a simple flat/concave cone fan, construct a solid stepped interior wood face array
inner_top_rings = 6
top_grid = []

for r_in in range(inner_top_rings):
    frac = r_in / (inner_top_rings - 1)  # 0 (center) to 1 (outer rim)
    ring_in_verts = []

    for s_idx in range(sectors):
        angle = (s_idx / sectors) * 2.0 * math.pi
        if r_in == inner_top_rings - 1:
            # Match top outer rim vertices exactly for seamless solid connection
            v_rim = grid[rings][s_idx]
            ring_in_verts.append(v_rim)
        else:
            r_trunk = get_trunk_radius(angle, 1.0)
            r_curr = r_trunk * frac * 0.95
            z_rim = get_break_height(angle)

            # Wood grain shear & stepped fracture height noise for realistic snapped wood interior
            shear = 0.18 * math.sin(angle * 2.0) + 0.10 * math.cos(angle * 4.0)
            step_fracture = math.floor((math.sin(r_curr * 14.0 + math.cos(angle * 3.0) * 2.5) + 1.0) * 2.0) * 0.06
            z_inner = z_rim * 0.82 - (1.0 - frac) * 0.12 + shear + step_fracture

            x = r_curr * math.cos(angle)
            y = r_curr * math.sin(angle)
            v = bm.verts.new((x, y, z_inner))
            ring_in_verts.append(v)

    top_grid.append(ring_in_verts)

# Connect concentric inner top rings to create solid fractured interior surface
for r_in in range(inner_top_rings - 1):
    for s_idx in range(sectors):
        s_next = (s_idx + 1) % sectors
        v1 = top_grid[r_in][s_idx]
        v2 = top_grid[r_in][s_next]
        v3 = top_grid[r_in + 1][s_next]
        v4 = top_grid[r_in + 1][s_idx]

        f = bm.faces.new([v1, v2, v3, v4])
        f.material_index = 1  # Wood material

# 6. Populate Thick Integrated Splinter Geometry & Torn Fiber Spires

# Group A: Massive Primary Outer Spires & Sheared Wood Planks (Integrated with broken rim)
num_spires = 22
for i in range(num_spires):
    angle = random.uniform(0, 2 * math.pi)
    r_factor = random.uniform(0.70, 0.96)
    z_break = get_break_height(angle)
    r_trunk = get_trunk_radius(angle, 1.0)

    # Embed origin down into solid wood interior for seamless connection
    pos = Vector((r_trunk * r_factor * math.cos(angle), r_trunk * r_factor * math.sin(angle), z_break - 0.25))

    height = random.uniform(0.70, 1.45)
    width = random.uniform(0.12, 0.26)       # Substantially widened base
    thick = random.uniform(0.04, 0.09)       # Thickened base
    tilt_ang = random.uniform(0.04, 0.22)
    tilt_dir = angle + random.uniform(-0.4, 0.4)

    create_thick_splinter(bm, pos, height, width, thick, tilt_ang, tilt_dir, mat_index=1)

# Group B: Medium Fractured Blades & Slabs (Inner sapwood & middle wood rings)
num_blades = 65
for i in range(num_blades):
    angle = random.uniform(0, 2 * math.pi)
    r_factor = random.uniform(0.35, 0.78)
    z_break = get_break_height(angle)
    r_trunk = get_trunk_radius(angle, 0.9)

    # Embedded base
    pos = Vector((r_trunk * r_factor * math.cos(angle), r_trunk * r_factor * math.sin(angle), z_break - 0.30))

    height = random.uniform(0.45, 1.05)
    width = random.uniform(0.08, 0.18)       # Robust blade width
    thick = random.uniform(0.03, 0.065)      # Sturdy thickness
    tilt_ang = random.uniform(0.02, 0.28)
    tilt_dir = angle + random.uniform(-0.8, 0.8)

    create_thick_splinter(bm, pos, height, width, thick, tilt_ang, tilt_dir, mat_index=1)

# Group C: Dense Heartwood Splinter Bundles & Structural Fiber Clusters
num_fibers = 80
for i in range(num_fibers):
    angle = random.uniform(0, 2 * math.pi)
    r_factor = random.uniform(0.05, 0.45)
    z_break = get_break_height(angle)
    r_trunk = get_trunk_radius(angle, 0.8)

    # Embedded base into core interior
    pos = Vector((r_trunk * r_factor * math.cos(angle), r_trunk * r_factor * math.sin(angle), z_break - 0.35))

    height = random.uniform(0.30, 0.75)
    width = random.uniform(0.04, 0.10)       # Substantial core fibers
    thick = random.uniform(0.02, 0.045)
    tilt_ang = random.uniform(0.0, 0.32)
    tilt_dir = random.uniform(0, 2 * math.pi)

    create_thick_splinter(bm, pos, height, width, thick, tilt_ang, tilt_dir, mat_index=1)

# 7. Build Object and Assign to Scene
stump_mesh = bpy.data.meshes.new("TruncatedStumpMesh")
bm.to_mesh(stump_mesh)
bm.free()

stump_object = bpy.data.objects.new("Truncated_Stump", stump_mesh)
bpy.context.collection.objects.link(stump_object)

# Assign Materials to Object
stump_object.data.materials.append(bark_mat)
stump_object.data.materials.append(wood_mat)

# 8. Final Mesh Adjustments (Normals & Smooth Shading)
bpy.context.view_layer.objects.active = stump_object
stump_object.select_set(True)

# Smooth shading for organic trunk sides, crisp flat shading for splinters & broken interior
for poly in stump_mesh.polygons:
    if poly.material_index == 0:
        poly.use_smooth = True
    else:
        poly.use_smooth = False

stump_mesh.update()
