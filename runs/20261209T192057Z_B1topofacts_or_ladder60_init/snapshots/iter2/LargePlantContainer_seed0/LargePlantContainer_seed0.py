import bpy
import bmesh
import math
import random
from mathutils import Vector, Matrix, Euler

# -----------------------------------------------------------------------------
# Clean Scene Setup
# -----------------------------------------------------------------------------
def clear_scene():
    if bpy.context.object and bpy.context.object.mode != 'OBJECT':
        bpy.ops.object.mode_set(mode='OBJECT')
    bpy.ops.object.select_all(action='SELECT')
    bpy.ops.object.delete(use_global=False)

clear_scene()

# -----------------------------------------------------------------------------
# Materials Setup
# -----------------------------------------------------------------------------
def create_materials():
    # Pastel Lavender Ceramic Material
    mat_planter = bpy.data.materials.new(name="Pastel_Lavender_Ceramic")
    mat_planter.use_nodes = True
    nodes_p = mat_planter.node_tree.nodes
    bsdf_p = nodes_p.get("Principled BSDF")
    bsdf_p.inputs["Base Color"].default_value = (0.73, 0.68, 0.83, 1.0)
    bsdf_p.inputs["Roughness"].default_value = 0.32

    # Dark Rich Soil Material
    mat_soil = bpy.data.materials.new(name="Rich_Soil")
    mat_soil.use_nodes = True
    nodes_s = mat_soil.node_tree.nodes
    bsdf_s = nodes_s.get("Principled BSDF")
    bsdf_s.inputs["Base Color"].default_value = (0.11, 0.08, 0.06, 1.0)
    bsdf_s.inputs["Roughness"].default_value = 0.92

    # Leaf Material (Broad tropical green)
    mat_leaf = bpy.data.materials.new(name="Broad_Leaf_Green")
    mat_leaf.use_nodes = True
    nodes_l = mat_leaf.node_tree.nodes
    bsdf_l = nodes_l.get("Principled BSDF")
    bsdf_l.inputs["Base Color"].default_value = (0.06, 0.30, 0.09, 1.0)
    bsdf_l.inputs["Roughness"].default_value = 0.25

    # Stem Material
    mat_stem = bpy.data.materials.new(name="Stem_Green")
    mat_stem.use_nodes = True
    nodes_st = mat_stem.node_tree.nodes
    bsdf_st = nodes_st.get("Principled BSDF")
    bsdf_st.inputs["Base Color"].default_value = (0.10, 0.36, 0.11, 1.0)
    bsdf_st.inputs["Roughness"].default_value = 0.35

    return mat_planter, mat_soil, mat_leaf, mat_stem

mat_planter, mat_soil, mat_leaf, mat_stem = create_materials()

# -----------------------------------------------------------------------------
# Quad Topology Helpers
# -----------------------------------------------------------------------------
def create_quad_patch(bm, N, radius, z_height, flip_normals=False):
    """Generates an N x N quad grid patch mapped to a smooth circle of given radius."""
    grid = []
    for i in range(N + 1):
        row = []
        u = (i / N) * 2.0 - 1.0
        for j in range(N + 1):
            v = (j / N) * 2.0 - 1.0
            x_sq = u * math.sqrt(max(0.0, 1.0 - 0.5 * v * v))
            y_sq = v * math.sqrt(max(0.0, 1.0 - 0.5 * u * u))
            vert = bm.verts.new((x_sq * radius, y_sq * radius, z_height))
            row.append(vert)
        grid.append(row)

    for i in range(N):
        for j in range(N):
            v1 = grid[i][j]
            v2 = grid[i + 1][j]
            v3 = grid[i + 1][j + 1]
            v4 = grid[i][j + 1]
            if flip_normals:
                bm.faces.new([v1, v4, v3, v2])
            else:
                bm.faces.new([v1, v2, v3, v4])

    boundary = []
    for i in range(N):
        boundary.append(grid[i][0])
    for j in range(N):
        boundary.append(grid[N][j])
    for i in range(N, 0, -1):
        boundary.append(grid[i][N])
    for j in range(N, 0, -1):
        boundary.append(grid[0][j])

    return boundary

# -----------------------------------------------------------------------------
# Geometry Generation: Wide Shallow Planter (All-Quad Topology)
# -----------------------------------------------------------------------------
def create_planter():
    bm = bmesh.new()
    N = 8
    num_b = 4 * N

    # Outer bottom center quad patch (faces pointing down)
    loop_prev = create_quad_patch(bm, N=N, radius=0.12, z_height=0.0, flip_normals=True)

    # Revolve profile parameters (radius, z)
    profile = [
        (0.200, 0.000),  # Base floor outer
        (0.220, 0.012),  # Foot ring outer corner
        (0.230, 0.025),  # Inset transition
        (0.420, 0.120),  # Soft lower bulge
        (0.450, 0.180),  # Wide upper rim outer edge
        (0.450, 0.195),  # Top lip outer radius
        (0.435, 0.200),  # Top lip rounded crest
        (0.420, 0.195),  # Inner lip top
        (0.410, 0.180),  # Inner lip transition
        (0.395, 0.130),  # Inner wall curve
        (0.370, 0.050),  # Inner wall bottom radius
    ]

    # Extrude quad rings along planter wall profile
    for r, z in profile:
        loop_next = []
        for k in range(num_b):
            v = loop_prev[k]
            ang = math.atan2(v.co.y, v.co.x)
            new_v = bm.verts.new((r * math.cos(ang), r * math.sin(ang), z))
            loop_next.append(new_v)

        for k in range(num_b):
            v1 = loop_prev[k]
            v2 = loop_next[k]
            v3 = loop_next[(k + 1) % num_b]
            v4 = loop_prev[(k + 1) % num_b]
            bm.faces.new([v1, v2, v3, v4])

        loop_prev = loop_next

    # Inner floor center quad patch (faces pointing up)
    inner_boundary = create_quad_patch(bm, N=N, radius=0.150, z_height=0.045, flip_normals=False)

    # Bridge inner wall bottom ring to inner floor patch boundary
    for k in range(num_b):
        v1 = loop_prev[k]
        v2 = inner_boundary[k]
        v3 = inner_boundary[(k + 1) % num_b]
        v4 = loop_prev[(k + 1) % num_b]
        bm.faces.new([v1, v2, v3, v4])

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)

    mesh = bpy.data.meshes.new("Planter_Mesh")
    bm.to_mesh(mesh)
    bm.free()

    obj = bpy.data.objects.new("Planter", mesh)
    bpy.context.collection.objects.link(obj)

    for poly in mesh.polygons:
        poly.use_smooth = True

    subsurf = obj.modifiers.new(name="Subdivision", type='SUBSURF')
    subsurf.render_levels = 2
    subsurf.levels = 2

    obj.data.materials.append(mat_planter)
    return obj

# -----------------------------------------------------------------------------
# Geometry Generation: Soil Bed (All-Quad Topology)
# -----------------------------------------------------------------------------
def create_soil():
    bm = bmesh.new()
    N = 10
    radius = 0.405
    z_height = 0.165
    num_b = 4 * N

    top_boundary = create_quad_patch(bm, N=N, radius=radius, z_height=z_height, flip_normals=False)
    bot_boundary = create_quad_patch(bm, N=N, radius=radius * 0.95, z_height=z_height - 0.04, flip_normals=True)

    # Connect top and bottom soil surfaces with quad rim wall
    for k in range(num_b):
        v1 = bot_boundary[k]
        v2 = top_boundary[k]
        v3 = top_boundary[(k + 1) % num_b]
        v4 = bot_boundary[(k + 1) % num_b]
        bm.faces.new([v1, v2, v3, v4])

    # Organic soil displacement
    random.seed(42)
    for v in bm.verts:
        if v.co.z > z_height - 0.02:
            dist = math.sqrt(v.co.x**2 + v.co.y**2)
            frac = dist / radius
            concavity = -0.012 * (frac ** 2)
            v.co.z += concavity + random.uniform(-0.004, 0.005)
            v.co.x += random.uniform(-0.002, 0.002)
            v.co.y += random.uniform(-0.002, 0.002)

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)

    mesh = bpy.data.meshes.new("Soil_Mesh")
    bm.to_mesh(mesh)
    bm.free()

    obj = bpy.data.objects.new("Soil", mesh)
    bpy.context.collection.objects.link(obj)

    for poly in mesh.polygons:
        poly.use_smooth = True

    obj.data.materials.append(mat_soil)
    return obj

# -----------------------------------------------------------------------------
# Geometry Generation: Procedural Broad Leaf & Petiole (Manifold Quads)
# -----------------------------------------------------------------------------
def build_leaf_mesh(length=0.38, max_width=0.14, stem_length=0.22, arch_degree=45.0, tilt_fold=0.4):
    bm = bmesh.new()

    y_segments = 16
    x_segments = 8

    grid_verts = []

    # 1. Generate Leaf Blade Vertices (100% Quad Grid Surface)
    for i in range(y_segments + 1):
        v_frac = i / y_segments  # 0 (leaf base) to 1 (leaf tip)
        y_pos = stem_length + (v_frac * length)

        if v_frac < 0.15:
            w_factor = (v_frac / 0.15) ** 0.7
        else:
            w_factor = math.sin(((1.0 - v_frac) / 0.85) * (math.pi / 2)) ** 0.65

        curr_width = max_width * w_factor

        arch_rad = math.radians(arch_degree)
        sag = - (v_frac ** 1.7) * length * math.sin(arch_rad)
        forward_shift = (v_frac ** 1.2) * length * (1.0 - math.cos(arch_rad)) * 0.3

        row = []
        for j in range(x_segments + 1):
            u_frac = (j / x_segments) - 0.5  # -0.5 to 0.5
            x_pos = u_frac * curr_width

            # Integrated fold, midrib crease, and edge ruffling
            v_fold = abs(u_frac) * curr_width * tilt_fold
            midrib_dip = -0.006 * math.exp(- (u_frac / 0.12) ** 2) * (1.0 - v_frac * 0.5)

            edge_dist = abs(u_frac) * 2.0
            ripple = math.sin(v_frac * math.pi * 6.0 + u_frac * 3.0) * 0.003 * (edge_dist ** 2)

            z_pos = sag + v_fold + midrib_dip + ripple

            vert = bm.verts.new((x_pos, y_pos + forward_shift, z_pos))
            row.append(vert)
        grid_verts.append(row)

    # Create Leaf Blade Quad Faces
    for i in range(y_segments):
        for j in range(x_segments):
            v1 = grid_verts[i][j]
            v2 = grid_verts[i][j + 1]
            v3 = grid_verts[i + 1][j + 1]
            v4 = grid_verts[i + 1][j]
            bm.faces.new([v1, v2, v3, v4])

    # 2. Generate Petiole (Stem Quad Cylinder)
    stem_steps = 10
    stem_rad_base = 0.007
    stem_rad_top = 0.0045
    c_steps = 6

    stem_rings = []
    for s in range(stem_steps + 1):
        t = s / stem_steps
        sy = t * stem_length
        sz = (t ** 1.3) * (stem_length * 0.15)
        sx = 0.0

        r = stem_rad_base * (1.0 - t) + stem_rad_top * t

        ring = []
        for c in range(c_steps):
            ang = (c / c_steps) * math.pi * 2
            rx = sx + math.cos(ang) * r
            rz = sz + math.sin(ang) * r
            ring.append(bm.verts.new((rx, sy, rz)))
        stem_rings.append(ring)

    for s in range(stem_steps):
        for c in range(c_steps):
            v1 = stem_rings[s][c]
            v2 = stem_rings[s][(c + 1) % c_steps]
            v3 = stem_rings[s + 1][(c + 1) % c_steps]
            v4 = stem_rings[s + 1][c]
            bm.faces.new([v1, v2, v3, v4])

    # Quad cap at bottom base of stem
    stem_bottom = stem_rings[0]
    bm.faces.new([stem_bottom[0], stem_bottom[1], stem_bottom[2], stem_bottom[3]])
    bm.faces.new([stem_bottom[3], stem_bottom[4], stem_bottom[5], stem_bottom[0]])

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)

    mesh = bpy.data.meshes.new("Leaf_Mesh")
    bm.to_mesh(mesh)
    bm.free()

    obj = bpy.data.objects.new("Leaf", mesh)
    for poly in mesh.polygons:
        poly.use_smooth = True

    obj.data.materials.append(mat_leaf)
    return obj

# -----------------------------------------------------------------------------
# Plant Assembly & Organic Clustering
# -----------------------------------------------------------------------------
def create_full_plant():
    plant_container = bpy.data.objects.new("Live_Plant_Foliage", None)
    bpy.context.collection.objects.link(plant_container)
    plant_container.location = (0, 0, 0.145)

    random.seed(101)

    leaf_layers = [
        (10, (0.34, 0.42), (0.13, 0.16), (50, 65), (0.12, 0.22), 0.16),
        (8,  (0.28, 0.35), (0.11, 0.14), (35, 50), (0.08, 0.15), 0.35),
        (6,  (0.20, 0.27), (0.08, 0.11), (20, 35), (0.02, 0.08), 0.55),
        (4,  (0.14, 0.19), (0.05, 0.08), (10, 20), (0.00, 0.04), 0.75),
    ]

    leaf_index = 0
    golden_angle = 137.508 * (math.pi / 180.0)

    for count, len_r, wid_r, arch_r, dist_r, pitch_factor in leaf_layers:
        for i in range(count):
            leaf_length = random.uniform(*len_r)
            leaf_width = random.uniform(*wid_r)
            arch_deg = random.uniform(*arch_r)
            stem_len = leaf_length * random.uniform(0.55, 0.70)

            leaf_obj = build_leaf_mesh(
                length=leaf_length,
                max_width=leaf_width,
                stem_length=stem_len,
                arch_degree=arch_deg,
                tilt_fold=random.uniform(0.30, 0.45)
            )

            angle = leaf_index * golden_angle + random.uniform(-0.15, 0.15)
            radius_offset = random.uniform(0.01, 0.06)

            loc_x = math.cos(angle) * radius_offset
            loc_y = math.sin(angle) * radius_offset
            loc_z = random.uniform(-0.01, 0.01)

            leaf_obj.location = Vector((loc_x, loc_y, loc_z))

            pitch = math.radians(random.uniform(15, 30) * pitch_factor)
            roll = math.radians(random.uniform(-12, 12))
            yaw = angle - (math.pi / 2)

            leaf_obj.rotation_euler = Euler((pitch, roll, yaw), 'XYZ')
            leaf_obj.parent = plant_container

            bpy.context.collection.objects.link(leaf_obj)
            leaf_index += 1

    return plant_container

# -----------------------------------------------------------------------------
# Construct Scene Geometry
# -----------------------------------------------------------------------------
planter_obj = create_planter()
soil_obj = create_soil()
plant_group = create_full_plant()

bpy.ops.object.select_all(action='DESELECT')
planter_obj.select_set(True)
bpy.context.view_layer.objects.active = planter_obj