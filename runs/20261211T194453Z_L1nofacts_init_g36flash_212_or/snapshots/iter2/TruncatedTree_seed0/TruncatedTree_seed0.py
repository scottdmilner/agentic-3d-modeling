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

# Seed random generators for consistent procedural result
random.seed(2025)

# 2. Setup Materials (Bark & Raw Wood)
bark_mat = bpy.data.materials.new(name="Bark_TanBrown")
bark_mat.use_nodes = True
nodes_bark = bark_mat.node_tree.nodes
bsdf_bark = nodes_bark.get("Principled BSDF")
if bsdf_bark:
    bsdf_bark.inputs["Base Color"].default_value = (0.40, 0.28, 0.16, 1.0)
    bsdf_bark.inputs["Roughness"].default_value = 0.95

wood_mat = bpy.data.materials.new(name="Wood_CreamSplinters")
wood_mat.use_nodes = True
nodes_wood = wood_mat.node_tree.nodes
bsdf_wood = nodes_wood.get("Principled BSDF")
if bsdf_wood:
    bsdf_wood.inputs["Base Color"].default_value = (0.91, 0.83, 0.67, 1.0)
    bsdf_wood.inputs["Roughness"].default_value = 0.60

# 3. Procedural Trunk & Break Surface Mathematics

# Defined root flare angles (radiance) and strengths for organic rounded buttresses
ROOT_ANGLES = [0.3, 1.5, 2.9, 4.2, 5.4]
ROOT_STRENGTHS = [0.45, 0.38, 0.50, 0.42, 0.36]

def get_trunk_radius(angle, z_norm):
    """Calculates organic trunk radius with thick, rounded root flares and coarse bark ridges."""
    # Base radial taper (slightly wider at bottom, narrowing up)
    r = 0.82 - 0.20 * z_norm

    # Organic, thick, rounded root flares near base (z_norm < 0.4)
    if z_norm < 0.40:
        flare_factor = ((0.40 - z_norm) / 0.40) ** 1.8
        root_boost = 0.0
        for r_ang, r_str in zip(ROOT_ANGLES, ROOT_STRENGTHS):
            # Cosine lobe for smooth, rounded root shapes
            diff = math.atan2(math.sin(angle - r_ang), math.cos(angle - r_ang))
            lobe = max(0.0, math.cos(diff * 1.8)) ** 3.0
            root_boost += lobe * r_str
        r += flare_factor * root_boost

    # Deep vertical bark furrows & coarse texture
    furrow = math.sin(14 * angle + math.sin(4 * z_norm)) * 0.045
    sub_furrow = math.cos(28 * angle + 8 * z_norm) * 0.02
    
    # Large-grained coarse noise bump
    n_vec = Vector((math.cos(angle) * 3.0, math.sin(angle) * 3.0, z_norm * 5.0))
    coarse_bump = noise.noise(n_vec) * 0.04

    return max(0.20, r + furrow + sub_furrow + coarse_bump)

def get_break_surface_height(x, y):
    """
    Calculates the solid height profile of the broken cross-section.
    Models a sloped, stepped snapped tree break (higher on tension side, sheared on compression).
    """
    angle = math.atan2(y, x)
    dist = math.hypot(x, y)
    
    # Primary directional snap gradient (tree snapped leaning towards positive X)
    base_h = 1.35 - 0.25 * (x / 0.8)
    
    # Stepped shear planes and jagged cross-section variation
    step_noise = math.sin(x * 6.0 + y * 4.0) * 0.08
    jagged = math.sin(10 * angle) * 0.05 + math.cos(17 * angle) * 0.03
    
    # Elevated back-wall rim where fibers tore off high
    rim_boost = 0.0
    if x < -0.1:
        rim_boost = ((-x - 0.1) ** 1.5) * 0.45
        
    return base_h + step_noise + jagged + rim_boost

# 4. Helper Function to Build Flat Jagged Shards / Planks (Not Thin Needles)
def create_wooden_shard(bm, origin, height, width, thickness, heading_angle, tilt_out, mat_index=1):
    """
    Generates a flat, jagged, torn wooden fiber shard/splinter.
    Features a flat rectangular cross-section with an angled/chiseled torn tip.
    """
    # Local coordinate frame relative to splinter direction
    cos_h, sin_h = math.cos(heading_angle), math.sin(heading_angle)
    
    # Normal and tangent directions for flat plank cross-section
    dir_w = Vector((-sin_h, cos_h, 0.0))  # Along perimeter / wide face
    dir_th = Vector((cos_h, sin_h, 0.0))   # Radial / thickness direction
    
    # Upward vector with outward tilt
    dir_up = Vector((
        math.sin(tilt_out) * cos_h,
        math.sin(tilt_out) * sin_h,
        math.cos(tilt_out)
    )).normalized()

    # Create 3 height profile segments (Base -> Mid -> Chiseled Tip)
    num_steps = 3
    prev_ring = []

    for step in range(num_steps + 1):
        t = step / num_steps
        curr_pos = origin + dir_up * (height * t)

        # Flat plank taper: stays wide, thins out at tip
        w_factor = 1.0 - 0.45 * (t ** 0.8)
        th_factor = (1.0 - t ** 1.2) if step < num_steps else 0.1

        # Chiseled/angled tip displacement for torn appearance
        if step == num_steps:
            curr_pos += dir_w * random.uniform(-width * 0.3, width * 0.3)
            curr_pos.z += random.uniform(-0.04, 0.04)

        w = max(0.003, width * 0.5 * w_factor)
        th = max(0.002, thickness * 0.5 * th_factor)

        # 4 corners of the flat wooden shard cross-section
        v0 = bm.verts.new(curr_pos - dir_w * w - dir_th * th)
        v1 = bm.verts.new(curr_pos + dir_w * w - dir_th * th)
        v2 = bm.verts.new(curr_pos + dir_w * w + dir_th * th)
        v3 = bm.verts.new(curr_pos - dir_w * w + dir_th * th)

        curr_ring = [v0, v1, v2, v3]

        if prev_ring:
            for j in range(4):
                jn = (j + 1) % 4
                f = bm.faces.new([prev_ring[j], prev_ring[jn], curr_ring[jn], curr_ring[j]])
                f.material_index = mat_index

        prev_ring = curr_ring

    # Top chisel cap face
    try:
        f_cap = bm.faces.new(prev_ring)
        f_cap.material_index = mat_index
    except:
        pass

# 5. Main Geometry Construction using BMesh
bm = bmesh.new()

rings = 40
sectors = 72

# Build solid cylindrical trunk body grid
grid = []
for r_idx in range(rings + 1):
    z_norm = r_idx / rings
    ring_verts = []

    for s_idx in range(sectors):
        angle = (s_idx / sectors) * 2.0 * math.pi
        r = get_trunk_radius(angle, z_norm)
        x = r * math.cos(angle)
        y = r * math.sin(angle)
        
        # Calculate upper break line for top boundary
        z_max = get_break_surface_height(x, y)
        z_pos = z_norm * z_max

        v = bm.verts.new((x, y, z_pos))
        ring_verts.append(v)

    grid.append(ring_verts)

# Create outer trunk bark faces
for r_idx in range(rings):
    for s_idx in range(sectors):
        s_next = (s_idx + 1) % sectors
        v1 = grid[r_idx][s_idx]
        v2 = grid[r_idx][s_next]
        v3 = grid[r_idx + 1][s_next]
        v4 = grid[r_idx + 1][s_idx]

        f = bm.faces.new([v1, v2, v3, v4])
        f.material_index = 0  # Bark material

# Create bottom flat cap (ground interface)
bottom_verts = grid[0]
center_bottom = bm.verts.new((0, 0, 0))
for s_idx in range(sectors):
    s_next = (s_idx + 1) % sectors
    f = bm.faces.new([center_bottom, bottom_verts[s_next], bottom_verts[s_idx]])
    f.material_index = 0

# Create SOLID Top Broken Surface (Concentric Solid Cross-Section)
# Concentric inner rings create a solid, non-hollow uneven broken cross section
top_boundary_verts = grid[rings]
inner_rings_count = 5

concentric_rings = [top_boundary_verts]

for ring_i in range(1, inner_rings_count):
    factor = 1.0 - (ring_i / inner_rings_count)
    ring_verts = []
    for s_idx in range(sectors):
        b_v = top_boundary_verts[s_idx]
        x = b_v.co.x * factor
        y = b_v.co.y * factor
        z = get_break_surface_height(x, y) - 0.02 * (1.0 - factor)  # Solid textured cross section
        v = bm.verts.new((x, y, z))
        ring_verts.append(v)
    concentric_rings.append(ring_verts)

# Center vertex for raw wood core
center_top_z = get_break_surface_height(0, 0)
center_top = bm.verts.new((0, 0, center_top_z))

# Stitch concentric top wood faces
for ring_i in range(inner_rings_count - 1):
    outer = concentric_rings[ring_i]
    inner = concentric_rings[ring_i + 1]
    for s_idx in range(sectors):
        s_next = (s_idx + 1) % sectors
        f = bm.faces.new([outer[s_idx], outer[s_next], inner[s_next], inner[s_idx]])
        f.material_index = 1  # Wood material

# Stitch innermost ring to center
innermost = concentric_rings[-1]
for s_idx in range(sectors):
    s_next = (s_idx + 1) % sectors
    f = bm.faces.new([center_top, innermost[s_idx], innermost[s_next]])
    f.material_index = 1

# 6. Populate Realistic Fractured Wood Shards & Stepped Splinters

# Category A: High Torn Back-Wall Shards (Outer rim splintered break line)
num_rim_shards = 45
for i in range(num_rim_shards):
    angle = random.uniform(0, 2 * math.pi)
    r_trunk = get_trunk_radius(angle, 1.0)
    
    # Cluster more high splinters on the back-wall break (x < 0)
    x = r_trunk * math.cos(angle)
    y = r_trunk * math.sin(angle)
    z_surface = get_break_surface_height(x, y)

    # Shard proportions (Flat, broad wood ribbons)
    width = random.uniform(0.06, 0.16)
    thickness = random.uniform(0.015, 0.035)
    
    # Height controlled to natural broken top edge (max height ~0.35 above break)
    height_base = 0.25 if x < 0 else 0.12
    height = random.uniform( height_base, height_base + 0.22 )

    tilt = random.uniform(0.02, 0.18)
    pos = Vector((x * 0.94, y * 0.94, z_surface - 0.03))

    create_wooden_shard(bm, pos, height, width, thickness, angle, tilt, mat_index=1)

# Category B: Interior Stepped Shear Slabs & Wood Fiber Plates (Solid cross-section tears)
num_interior_slabs = 35
for i in range(num_interior_slabs):
    rad_norm = random.uniform(0.15, 0.80)
    angle = random.uniform(0, 2 * math.pi)
    r_trunk = get_trunk_radius(angle, 0.9)
    
    x = r_trunk * rad_norm * math.cos(angle)
    y = r_trunk * rad_norm * math.sin(angle)
    z_surface = get_break_surface_height(x, y)

    # Wider, flat wood fiber blocks along interior shear planes
    width = random.uniform(0.08, 0.22)
    thickness = random.uniform(0.02, 0.05)
    height = random.uniform(0.08, 0.28)
    tilt = random.uniform(-0.08, 0.08)

    pos = Vector((x, y, z_surface - 0.02))
    heading = angle + random.choice([0.0, math.pi * 0.5])

    create_wooden_shard(bm, pos, height, width, thickness, heading, tilt, mat_index=1)

# Category C: Fine Jagged Splinter Fibers along the break line
num_fine_fibers = 60
for i in range(num_fine_fibers):
    rad_norm = random.uniform(0.3, 0.95)
    angle = random.uniform(0, 2 * math.pi)
    r_trunk = get_trunk_radius(angle, 0.95)
    
    x = r_trunk * rad_norm * math.cos(angle)
    y = r_trunk * rad_norm * math.sin(angle)
    z_surface = get_break_surface_height(x, y)

    width = random.uniform(0.025, 0.06)
    thickness = random.uniform(0.008, 0.018)
    height = random.uniform(0.10, 0.32)
    tilt = random.uniform(0.0, 0.22)

    pos = Vector((x, y, z_surface - 0.01))
    create_wooden_shard(bm, pos, height, width, thickness, angle, tilt, mat_index=1)

# 7. Finalize Mesh and Assign to Scene
stump_mesh = bpy.data.meshes.new("TruncatedStumpMesh")
bm.to_mesh(stump_mesh)
bm.free()

stump_object = bpy.data.objects.new("Truncated_Stump", stump_mesh)
bpy.context.collection.objects.link(stump_object)

# Assign Materials to Object
stump_object.data.materials.append(bark_mat)
stump_object.data.materials.append(wood_mat)

# 8. Set Smooth Shading for Bark, Flat Shading for Broken Wood Cross-Section & Splinters
bpy.context.view_layer.objects.active = stump_object
stump_object.select_set(True)

for poly in stump_mesh.polygons:
    if poly.material_index == 0:
        poly.use_smooth = True   # Smooth organic trunk & roots
    else:
        poly.use_smooth = False  # Crisp, sharp wood splinters & shear faces

stump_mesh.update()
