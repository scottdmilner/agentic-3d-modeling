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

    return mat_planter, mat_soil, mat_leaf

mat_planter, mat_soil, mat_leaf = create_materials()

# -----------------------------------------------------------------------------
# Helper: Quad Disk Cap Generator (Pure Quad Topology)
# -----------------------------------------------------------------------------
def add_quad_disk_cap(bm, radius, z_height, grid_size=8, normal_up=True):
    grid_verts = []
    for j in range(grid_size + 1):
        row = []
        v_val = (j / grid_size) * 2.0 - 1.0
        for i in range(grid_size + 1):
            u_val = (i / grid_size) * 2.0 - 1.0

            # Square to disk mapping
            x = u_val * math.sqrt(max(0.0, 1.0 - (v_val ** 2) / 2.0)) * radius
            y = v_val * math.sqrt(max(0.0, 1.0 - (u_val ** 2) / 2.0)) * radius

            v = bm.verts.new((x, y, z_height))
            row.append(v)
        grid_verts.append(row)

    for j in range(grid_size):
        for i in range(grid_size):
            v1 = grid_verts[j][i]
            v2 = grid_verts[j][i + 1]
            v3 = grid_verts[j + 1][i + 1]
            v4 = grid_verts[j + 1][i]
            if normal_up:
                bm.faces.new([v1, v2, v3, v4])
            else:
                bm.faces.new([v1, v4, v3, v2])

# -----------------------------------------------------------------------------
# Geometry Generation: Wide Shallow Planter (100% Quad Topology)
# -----------------------------------------------------------------------------
def create_planter():
    # Wall Profile Curve Points (X: radius, Z: height)
    # Starts at inner floor opening (0.18, 0.045) and ends at outer base opening (0.18, 0.000)
    profile_points = [
        Vector((0.180, 0.00, 0.045)),  # Inner floor boundary
        Vector((0.370, 0.00, 0.050)),  # Inner wall curve lower
        Vector((0.395, 0.00, 0.130)),  # Inner wall curve mid
        Vector((0.410, 0.00, 0.180)),  # Inner lip transition
        Vector((0.420, 0.00, 0.195)),  # Inner lip top
        Vector((0.435, 0.00, 0.200)),  # Top rim crest
        Vector((0.450, 0.00, 0.195)),  # Outer lip top
        Vector((0.450, 0.00, 0.180)),  # Outer upper bulge
        Vector((0.420, 0.00, 0.120)),  # Outer body curve
        Vector((0.230, 0.00, 0.025)),  # Lower inset transition
        Vector((0.220, 0.00, 0.012)),  # Foot ring outer corner
        Vector((0.180, 0.00, 0.000))   # Outer base boundary
    ]

    bm = bmesh.new()

    verts = [bm.verts.new(p) for p in profile_points]
    edges = [bm.edges.new((verts[i], verts[i+1])) for i in range(len(verts)-1)]

    # Spin wall profile around Z-axis (32 steps)
    spin_res = 32
    bmesh.ops.spin(
        bm,
        geom=verts + edges,
        angle=math.pi * 2,
        steps=spin_res,
        axis=(0, 0, 1),
        cent=(0, 0, 0)
    )

    # Cap inner floor (Z=0.045, R=0.18) and outer base (Z=0.000, R=0.18) with quad grids
    add_quad_disk_cap(bm, radius=0.180, z_height=0.045, grid_size=8, normal_up=True)
    add_quad_disk_cap(bm, radius=0.180, z_height=0.000, grid_size=8, normal_up=False)

    # Weld boundary vertices between quad caps and spun walls
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=0.005)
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
# Geometry Generation: Soil Bed (Pure Quad Disc Grid)
# -----------------------------------------------------------------------------
def create_soil():
    bm = bmesh.new()
    soil_radius = 0.405
    soil_height = 0.165
    grid_size = 16

    grid_verts = []
    random.seed(42)

    for j in range(grid_size + 1):
        row = []
        v_val = (j / grid_size) * 2.0 - 1.0
        for i in range(grid_size + 1):
            u_val = (i / grid_size) * 2.0 - 1.0

            # Square-to-disk projection
            x = u_val * math.sqrt(max(0.0, 1.0 - (v_val ** 2) / 2.0)) * soil_radius
            y = v_val * math.sqrt(max(0.0, 1.0 - (u_val ** 2) / 2.0)) * soil_radius

            r_frac = math.sqrt(x ** 2 + y ** 2) / soil_radius

            # Concave center + subtle natural noise
            z_offset = -0.012 * (r_frac ** 2)
            if 0.05 < r_frac < 0.95:
                z_offset += random.uniform(-0.003, 0.004)
                x += random.uniform(-0.002, 0.002)
                y += random.uniform(-0.002, 0.002)

            v = bm.verts.new((x, y, soil_height + z_offset))
            row.append(v)
        grid_verts.append(row)

    for j in range(grid_size):
        for i in range(grid_size):
            v1 = grid_verts[j][i]
            v2 = grid_verts[j][i + 1]
            v3 = grid_verts[j + 1][i + 1]
            v4 = grid_verts[j + 1][i]
            bm.faces.new([v1, v2, v3, v4])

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
# Geometry Generation: Procedural Broad Leaf & Petiole
# -----------------------------------------------------------------------------
def build_leaf_mesh(length=0.30, max_width=0.13, stem_length=0.16, stem_height_gain=0.14, arch_drop=0.08, tilt_fold=0.35):
    bm = bmesh.new()

    y_segments = 16
    x_segments = 8

    # 1. Stem (Petiole) Quad Tube - Rises upward and outward from soil
    stem_steps = 10
    c_steps = 6
    stem_rad_base = 0.0075
    stem_rad_top = 0.0045

    stem_rings = []
    for s in range(stem_steps + 1):
        t = s / stem_steps
        sy = t * stem_length
        sz = (t ** 0.85) * stem_height_gain
        r = stem_rad_base * (1.0 - t * 0.5) + stem_rad_top * (t * 0.5)

        ring = []
        for c in range(c_steps):
            ang = (c / c_steps) * math.pi * 2
            rx = math.cos(ang) * r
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

    # 2. Leaf Blade Grid (Quad Grid Mesh)
    grid_verts = []
    for i in range(y_segments + 1):
        v_frac = i / y_segments
        y_pos = stem_length + (v_frac * length)

        if v_frac < 0.15:
            w_factor = (v_frac / 0.15) ** 0.7
        else:
            w_factor = math.sin(((1.0 - v_frac) / 0.85) * (math.pi / 2)) ** 0.65

        curr_width = max_width * w_factor

        # Controlled arching curve: starts at stem top height, gently arches outward
        z_center = stem_height_gain + (math.sin(v_frac * math.pi * 0.65) * 0.035) - ((v_frac ** 1.6) * arch_drop)

        row = []
        for j in range(x_segments + 1):
            u_frac = (j / x_segments) - 0.5
            x_pos = u_frac * curr_width

            # V-fold cross section + subtle leaf edge ripple
            v_fold = abs(u_frac) * curr_width * tilt_fold
            edge_dist = abs(u_frac) * 2.0
            ripple = math.sin(v_frac * math.pi * 5.0 + u_frac * 3.0) * 0.0025 * (edge_dist ** 2)

            z_pos = z_center + v_fold + ripple
            vert = bm.verts.new((x_pos, y_pos, z_pos))
            row.append(vert)
        grid_verts.append(row)

    # Create Leaf Blade Quads
    for i in range(y_segments):
        for j in range(x_segments):
            v1 = grid_verts[i][j]
            v2 = grid_verts[i][j + 1]
            v3 = grid_verts[i + 1][j + 1]
            v4 = grid_verts[i + 1][j]
            bm.faces.new([v1, v2, v3, v4])

    # 3. Leaf Midrib Ridge (Underside Quad Strip)
    midrib_verts = []
    mid_col = x_segments // 2
    for i in range(y_segments + 1):
        center_v = grid_verts[i][mid_col]
        v_frac = i / y_segments
        thick = (1.0 - v_frac * 0.7) * 0.005
        rib_v = bm.verts.new((center_v.co.x, center_v.co.y, center_v.co.z - thick))
        midrib_verts.append(rib_v)

    for i in range(y_segments):
        v_top1 = grid_verts[i][mid_col]
        v_top2 = grid_verts[i + 1][mid_col]
        v_bot1 = midrib_verts[i]
        v_bot2 = midrib_verts[i + 1]
        bm.faces.new([v_top1, v_top2, v_bot2, v_bot1])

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
# Plant Assembly & Organic Foliage Clustering
# -----------------------------------------------------------------------------
def create_full_plant():
    plant_container = bpy.data.objects.new("Live_Plant_Foliage", None)
    bpy.context.collection.objects.link(plant_container)
    plant_container.location = (0, 0, 0.165)  # Stem base originating at soil surface

    random.seed(101)

    # Foliage layers from outer spreading leaves to inner upright shoots
    leaf_layers = [
        # (count, len_range, wid_range, stem_len_range, height_gain_range, arch_drop_range, pitch_range, rad_dist_range)
        (8, (0.28, 0.34), (0.12, 0.15), (0.15, 0.18), (0.12, 0.15), (0.07, 0.10), (12, 20), (0.03, 0.08)),
        (7, (0.22, 0.28), (0.10, 0.13), (0.12, 0.15), (0.14, 0.18), (0.05, 0.08), (18, 26), (0.02, 0.05)),
        (5, (0.16, 0.22), (0.07, 0.10), (0.09, 0.12), (0.16, 0.20), (0.03, 0.05), (25, 34), (0.01, 0.03)),
        (3, (0.10, 0.15), (0.04, 0.07), (0.06, 0.09), (0.18, 0.22), (0.01, 0.03), (30, 42), (0.00, 0.02)),
    ]

    leaf_index = 0
    golden_angle = 137.508 * (math.pi / 180.0)

    for count, len_r, wid_r, stem_r, gain_r, drop_r, pitch_r, dist_r in leaf_layers:
        for i in range(count):
            leaf_length = random.uniform(*len_r)
            leaf_width = random.uniform(*wid_r)
            stem_len = random.uniform(*stem_r)
            height_gain = random.uniform(*gain_r)
            arch_drop = random.uniform(*drop_r)

            leaf_obj = build_leaf_mesh(
                length=leaf_length,
                max_width=leaf_width,
                stem_length=stem_len,
                stem_height_gain=height_gain,
                arch_drop=arch_drop,
                tilt_fold=random.uniform(0.30, 0.42)
            )

            angle = leaf_index * golden_angle + random.uniform(-0.10, 0.10)
            radius_offset = random.uniform(*dist_r)

            loc_x = math.cos(angle) * radius_offset
            loc_y = math.sin(angle) * radius_offset
            loc_z = random.uniform(-0.003, 0.003)

            leaf_obj.location = Vector((loc_x, loc_y, loc_z))

            pitch = math.radians(random.uniform(*pitch_r))
            roll = math.radians(random.uniform(-8, 8))
            yaw = angle - (math.pi / 2)  # Orient leaf radially outwards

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

# Select planter as active object
bpy.ops.object.select_all(action='DESELECT')
planter_obj.select_set(True)
bpy.context.view_layer.objects.active = planter_obj
