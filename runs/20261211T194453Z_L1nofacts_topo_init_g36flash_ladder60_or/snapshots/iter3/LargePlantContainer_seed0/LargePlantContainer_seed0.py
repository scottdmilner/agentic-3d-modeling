import bpy
import bmesh
import math
import random
from mathutils import Vector, Euler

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
    bsdf_p.inputs["Base Color"].default_value = (0.75, 0.70, 0.85, 1.0)
    bsdf_p.inputs["Roughness"].default_value = 0.35

    # Dark Rich Soil Material
    mat_soil = bpy.data.materials.new(name="Rich_Soil")
    mat_soil.use_nodes = True
    nodes_s = mat_soil.node_tree.nodes
    bsdf_s = nodes_s.get("Principled BSDF")
    bsdf_s.inputs["Base Color"].default_value = (0.10, 0.07, 0.05, 1.0)
    bsdf_s.inputs["Roughness"].default_value = 0.90

    # Leaf Material (Broad tropical green)
    mat_leaf = bpy.data.materials.new(name="Broad_Leaf_Green")
    mat_leaf.use_nodes = True
    nodes_l = mat_leaf.node_tree.nodes
    bsdf_l = nodes_l.get("Principled BSDF")
    bsdf_l.inputs["Base Color"].default_value = (0.07, 0.32, 0.10, 1.0)
    bsdf_l.inputs["Roughness"].default_value = 0.28

    return mat_planter, mat_soil, mat_leaf

mat_planter, mat_soil, mat_leaf = create_materials()

# -----------------------------------------------------------------------------
# Helper: Exact Quad Disk Cap Generator
# -----------------------------------------------------------------------------
def add_exact_32_quad_cap(bm, radius, z_height, normal_up=True):
    grid = [[None for _ in range(9)] for _ in range(9)]

    boundary_indices = []
    for i in range(8):
        boundary_indices.append((i, 0))
    for j in range(8):
        boundary_indices.append((8, j))
    for i in range(8, 0, -1):
        boundary_indices.append((i, 8))
    for j in range(8, 0, -1):
        boundary_indices.append((0, j))

    for k, (gi, gj) in enumerate(boundary_indices):
        ang = (k / 32.0) * math.pi * 2.0
        x = math.cos(ang) * radius
        y = math.sin(ang) * radius
        grid[gj][gi] = bm.verts.new((x, y, z_height))

    for gj in range(1, 8):
        for gi in range(1, 8):
            u = (gi / 8.0) * 2.0 - 1.0
            v = (gj / 8.0) * 2.0 - 1.0
            x = u * math.sqrt(max(0.0, 1.0 - (v ** 2) / 2.0)) * radius
            y = v * math.sqrt(max(0.0, 1.0 - (u ** 2) / 2.0)) * radius
            grid[gj][gi] = bm.verts.new((x, y, z_height))

    for gj in range(8):
        for gi in range(8):
            v1 = grid[gj][gi]
            v2 = grid[gj][gi + 1]
            v3 = grid[gj + 1][gi + 1]
            v4 = grid[gj + 1][gi]
            if normal_up:
                bm.faces.new([v1, v2, v3, v4])
            else:
                bm.faces.new([v1, v4, v3, v2])

# -----------------------------------------------------------------------------
# Geometry Generation: Wide Shallow Planter
# -----------------------------------------------------------------------------
def create_planter():
    profile_points = [
        Vector((0.180, 0.00, 0.045)),
        Vector((0.370, 0.00, 0.050)),
        Vector((0.395, 0.00, 0.130)),
        Vector((0.410, 0.00, 0.180)),
        Vector((0.420, 0.00, 0.195)),
        Vector((0.435, 0.00, 0.200)),
        Vector((0.450, 0.00, 0.195)),
        Vector((0.450, 0.00, 0.180)),
        Vector((0.420, 0.00, 0.120)),
        Vector((0.230, 0.00, 0.025)),
        Vector((0.220, 0.00, 0.012)),
        Vector((0.180, 0.00, 0.000))
    ]

    bm = bmesh.new()

    verts = [bm.verts.new(p) for p in profile_points]
    edges = [bm.edges.new((verts[i], verts[i+1])) for i in range(len(verts)-1)]

    spin_res = 32
    bmesh.ops.spin(
        bm,
        geom=verts + edges,
        angle=math.pi * 2,
        steps=spin_res,
        axis=(0, 0, 1),
        cent=(0, 0, 0)
    )

    add_exact_32_quad_cap(bm, radius=0.180, z_height=0.045, normal_up=True)
    add_exact_32_quad_cap(bm, radius=0.180, z_height=0.000, normal_up=False)

    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=0.001)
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
# Geometry Generation: Soil Bed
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

            x = u_val * math.sqrt(max(0.0, 1.0 - (v_val ** 2) / 2.0)) * soil_radius
            y = v_val * math.sqrt(max(0.0, 1.0 - (u_val ** 2) / 2.0)) * soil_radius

            r_frac = math.sqrt(x ** 2 + y ** 2) / soil_radius

            z_offset = -0.012 * (r_frac ** 2)
            if 0.05 < r_frac < 0.95:
                z_offset += random.uniform(-0.003, 0.004)
                x += random.uniform(-0.002, 0.002)
                y += random.uniform(-0.002, 0.002)

            v = bm.verts.new((float(x), float(y), float(soil_height + z_offset)))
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
# Geometry Generation: Robust Broad Leaf & Stem Mesh
# -----------------------------------------------------------------------------
def build_leaf_mesh(length=0.28, max_width=0.13, stem_length=0.16, stem_height_gain=0.14, arch_drop=0.08, tilt_fold=0.35):
    bm = bmesh.new()

    y_segments = 24
    x_segments = 8

    grid_verts = []
    total_length = stem_length + length

    for i in range(y_segments + 1):
        v_frac = i / y_segments
        y_raw = v_frac * total_length

        row = []
        if y_raw <= stem_length:
            # Petiole / Stem section
            t_stem = max(0.0, min(1.0, y_raw / stem_length))
            y_pos = y_raw
            z_stem = (t_stem ** 0.85) * stem_height_gain
            stem_rad_base = 0.0075
            stem_rad_top = 0.0045
            stem_r = stem_rad_base * (1.0 - t_stem * 0.5) + stem_rad_top * (t_stem * 0.5)

            for j in range(x_segments + 1):
                u_frac = (j / x_segments) * 2.0 - 1.0
                x_pos = u_frac * stem_r
                z_pos = z_stem - (1.0 - u_frac ** 2) * stem_r * 0.75
                row.append(bm.verts.new((float(x_pos), float(y_pos), float(z_pos))))
        else:
            # Leaf Blade section
            v_blade = max(0.0, min(1.0, (y_raw - stem_length) / length))
            y_pos = y_raw

            if v_blade < 0.15:
                w_factor = max(0.0, v_blade / 0.15) ** 0.7
            else:
                arg = max(0.0, min(1.0, (1.0 - v_blade) / 0.85))
                w_factor = max(0.0, math.sin(arg * (math.pi / 2.0))) ** 0.65

            stem_rad_top = 0.0045
            curr_width = max_width * w_factor + stem_rad_top * (1.0 - v_blade)
            z_center = stem_height_gain + (math.sin(v_blade * math.pi * 0.65) * 0.035) - ((v_blade ** 1.6) * arch_drop)

            for j in range(x_segments + 1):
                u_frac = (j / x_segments) * 2.0 - 1.0
                x_pos = u_frac * (curr_width * 0.5)

                v_fold = abs(u_frac) * (curr_width * 0.5) * tilt_fold
                z_midrib_dip = - ((1.0 - abs(u_frac)) ** 2) * 0.005 * (1.0 - v_blade)
                ripple = math.sin(v_blade * math.pi * 5.0 + u_frac * 3.0) * 0.0025 * (u_frac ** 2)

                z_pos = z_center + v_fold + z_midrib_dip + ripple
                row.append(bm.verts.new((float(x_pos), float(y_pos), float(z_pos))))

        grid_verts.append(row)

    for i in range(y_segments):
        for j in range(x_segments):
            v1 = grid_verts[i][j]
            v2 = grid_verts[i][j + 1]
            v3 = grid_verts[i + 1][j + 1]
            v4 = grid_verts[i + 1][j]
            bm.faces.new([v1, v2, v3, v4])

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
# Foliage Clustering & Assembly
# -----------------------------------------------------------------------------
def create_full_plant():
    plant_container = bpy.data.objects.new("Live_Plant_Foliage", None)
    bpy.context.collection.objects.link(plant_container)
    plant_container.location = (0, 0, 0.165)

    random.seed(101)

    leaf_layers = [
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

# Select planter as active object
bpy.ops.object.select_all(action='DESELECT')
planter_obj.select_set(True)
bpy.context.view_layer.objects.active = planter_obj
