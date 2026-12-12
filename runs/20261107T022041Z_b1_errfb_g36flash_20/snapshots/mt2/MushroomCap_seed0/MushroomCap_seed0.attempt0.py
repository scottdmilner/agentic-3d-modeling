import math
import random
import bmesh
import bpy
from mathutils import Vector


def clear_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    for obj in list(bpy.data.objects):
        bpy.data.objects.remove(obj, do_unlink=True)
    for me in list(bpy.data.meshes):
        bpy.data.meshes.remove(me)
    for mat in list(bpy.data.materials):
        bpy.data.materials.remove(mat)


def cap_top_point(u, theta):
    R_max = 1.85
    H = 0.72

    r = 0.02 + u * (R_max - 0.02)

    # Base dome profile with smooth parabolic droop
    z_dome = H * math.pow(max(0.0, 1.0 - math.pow(u, 1.85)), 0.65)

    # Natural asymmetric edge undulation
    rim_wave = (
        0.045 * math.sin(5 * theta)
        + 0.03 * math.sin(8 * theta + 1.2)
        + 0.02 * math.cos(3 * theta)
    )
    z_dome += rim_wave * math.pow(u, 2.2)

    # Organic wavy line patterns / radial veins across the surface
    wavy_phase = 7.5 * math.sin(2.8 * u) + 2.8 * math.sin(5.0 * u + theta)
    wave1 = math.sin(30 * theta + wavy_phase)
    wave2 = 0.45 * math.sin(60 * theta - 12 * u)
    wave3 = 0.3 * math.sin(16 * u + 4 * theta)

    # Ridge height amplitude peaking on the upper/mid dome
    amp = 0.026 * math.sin(math.pi * u) * (0.2 + 0.8 * u)
    ridge = (wave1 + wave2 + wave3) * amp

    # Radial distortion for irregular organic shape
    r_distort = r + 0.03 * math.sin(4 * theta) * u + 0.018 * math.cos(7 * theta) * u

    x = r_distort * math.cos(theta)
    y = r_distort * math.sin(theta)
    z = z_dome + ridge

    return Vector((x, y, z))


def cap_inner_point(u, theta):
    pt_top = cap_top_point(u, theta)
    # Cap shell thickness decreases smoothly from center to margin
    thickness = 0.15 * (1.0 - math.pow(u, 1.3)) + 0.04 * u
    return Vector((pt_top.x, pt_top.y, pt_top.z - thickness))


def create_materials():
    # 1. Cap Upper Surface Material: Organic Beige-Tan
    mat_top = bpy.data.materials.new(name="Mushroom_Cap_Top")
    mat_top.use_nodes = True
    nodes_top = mat_top.node_tree.nodes
    bsdf_top = nodes_top.get("Principled BSDF")
    if bsdf_top:
        bsdf_top.inputs["Base Color"].default_value = (0.74, 0.61, 0.46, 1.0)
        bsdf_top.inputs["Roughness"].default_value = 0.58

    # 2. Gill Underside Material: Dark Chocolate Brown
    mat_gills = bpy.data.materials.new(name="Mushroom_Gills_Dark")
    mat_gills.use_nodes = True
    nodes_gills = mat_gills.node_tree.nodes
    bsdf_gills = nodes_gills.get("Principled BSDF")
    if bsdf_gills:
        bsdf_gills.inputs["Base Color"].default_value = (0.08, 0.05, 0.04, 1.0)
        bsdf_gills.inputs["Roughness"].default_value = 0.82

    # 3. Stem Stub Material: Soft Pale Tan
    mat_stem = bpy.data.materials.new(name="Mushroom_Stem")
    mat_stem.use_nodes = True
    nodes_stem = mat_stem.node_tree.nodes
    bsdf_stem = nodes_stem.get("Principled BSDF")
    if bsdf_stem:
        bsdf_stem.inputs["Base Color"].default_value = (0.78, 0.73, 0.64, 1.0)
        bsdf_stem.inputs["Roughness"].default_value = 0.65

    return mat_top, mat_gills, mat_stem


def generate_mushroom_cap():
    clear_scene()

    bm = bmesh.new()

    N_rings = 36
    N_segments = 120

    top_grid = []
    inner_grid = []

    # 1. Create Top and Inner Surface Vertices
    for i in range(N_rings):
        u = (i + 1) / N_rings
        top_row = []
        inner_row = []
        for j in range(N_segments):
            theta = (j / N_segments) * 2.0 * math.pi
            p_top = cap_top_point(u, theta)
            p_inner = cap_inner_point(u, theta)

            v_top = bm.verts.new(p_top)
            v_inner = bm.verts.new(p_inner)

            top_row.append(v_top)
            inner_row.append(v_inner)

        top_grid.append(top_row)
        inner_grid.append(inner_row)

    # Center apex vertices
    v_top_center = bm.verts.new(cap_top_point(0.001, 0.0))
    v_inner_center = bm.verts.new(cap_inner_point(0.001, 0.0))

    # Top surface faces (Beige-Tan, material index 0)
    for j in range(N_segments):
        j_next = (j + 1) % N_segments
        f = bm.faces.new([v_top_center, top_grid[0][j], top_grid[0][j_next]])
        f.material_index = 0

    for i in range(N_rings - 1):
        for j in range(N_segments):
            j_next = (j + 1) % N_segments
            v1 = top_grid[i][j]
            v2 = top_grid[i + 1][j]
            v3 = top_grid[i + 1][j_next]
            v4 = top_grid[i][j_next]
            f = bm.faces.new([v1, v2, v3, v4])
            f.material_index = 0

    # Inner ceiling faces (Dark Underside, material index 1)
    for j in range(N_segments):
        j_next = (j + 1) % N_segments
        f = bm.faces.new([v_inner_center, inner_grid[0][j_next], inner_grid[0][j]])
        f.material_index = 1

    for i in range(N_rings - 1):
        for j in range(N_segments):
            j_next = (j + 1) % N_segments
            v1 = inner_grid[i][j]
            v2 = inner_grid[i + 1][j]
            v3 = inner_grid[i + 1][j_next]
            v4 = inner_grid[i][j_next]
            f = bm.faces.new([v1, v4, v3, v2])
            f.material_index = 1

    # Cap rim margin connection
    for j in range(N_segments):
        j_next = (j + 1) % N_segments
        v_t1 = top_grid[-1][j]
        v_t2 = top_grid[-1][j_next]
        v_i1 = inner_grid[-1][j]
        v_i2 = inner_grid[-1][j_next]
        f = bm.faces.new([v_t1, v_t2, v_i2, v_i1])
        f.material_index = 0

    # 2. Generate Dense 3D Radial Gill Blades (Lamellae)
    gill_list = []
    # Primary long gills (64)
    num_primary = 64
    for g in range(num_primary):
        angle = (g / num_primary) * 2.0 * math.pi
        gill_list.append((angle, 0.11, 0.96))

    # Secondary medium gills (64)
    num_secondary = 64
    for g in range(num_secondary):
        angle = ((g + 0.5) / num_secondary) * 2.0 * math.pi
        gill_list.append((angle, 0.35, 0.96))

    # Tertiary short outer gills (128)
    num_tertiary = 128
    for g in range(num_tertiary):
        angle = ((g + 0.25) / num_tertiary) * 2.0 * math.pi
        gill_list.append((angle, 0.65, 0.96))

    for angle, u_start, u_end in gill_list:
        N_sub = 8
        left_top, right_top = [], []
        left_bot, right_bot = [], []

        nx = -math.sin(angle)
        ny = math.cos(angle)

        for k in range(N_sub + 1):
            t_span = k / N_sub
            u_k = u_start + (u_end - u_start) * t_span

            p_top = cap_inner_point(u_k, angle)

            h_profile = math.sin(math.pi * math.pow(t_span, 0.75))
            h_max = 0.23 * (1.0 - 0.22 * u_k)
            gill_h = h_max * h_profile

            # Organic wavy ripple along each gill blade length
            ripple = 0.005 * math.sin(24.0 * u_k + angle * 7.0)
            thick = 0.004 * (1.0 - 0.4 * t_span)

            offset_l = Vector((nx * thick + nx * ripple, ny * thick + ny * ripple, 0.0))
            offset_r = Vector((-nx * thick + nx * ripple, -ny * thick + ny * ripple, 0.0))

            pt_tl = p_top + offset_l
            pt_tr = p_top + offset_r
            pt_bl = p_top + offset_l * 0.4 + Vector((0, 0, -gill_h))
            pt_br = p_top + offset_r * 0.4 + Vector((0, 0, -gill_h))

            left_top.append(bm.verts.new(pt_tl))
            right_top.append(bm.verts.new(pt_tr))
            left_bot.append(bm.verts.new(pt_bl))
            right_bot.append(bm.verts.new(pt_br))

        # Gill quad faces (Dark Gill Material, index 1)
        for k in range(N_sub):
            f_left = bm.faces.new([left_top[k], left_bot[k], left_bot[k + 1], left_top[k + 1]])
            f_left.material_index = 1

            f_right = bm.faces.new([right_top[k + 1], right_bot[k + 1], right_bot[k], right_top[k]])
            f_right.material_index = 1

            f_bot = bm.faces.new([left_bot[k], right_bot[k], right_bot[k + 1], left_bot[k + 1]])
            f_bot.material_index = 1

        f_start = bm.faces.new([left_top[0], right_top[0], right_bot[0], left_bot[0]])
        f_start.material_index = 1
        f_end = bm.faces.new([left_top[-1], left_bot[-1], right_bot[-1], right_top[-1]])
        f_end.material_index = 1

    # 3. Central Stalk Socket / Stem Stub
    stem_rings = 10
    stem_segs = 32
    stem_grid = []

    z_top_stem = cap_inner_point(0.11, 0.0).z
    z_bot_stem = z_top_stem - 0.42

    for i in range(stem_rings + 1):
        t = i / stem_rings
        z_curr = z_top_stem * (1.0 - t) + z_bot_stem * t
        r_curr = 0.17 * (1.0 - 0.22 * t) + 0.012 * math.sin(t * math.pi)

        row = []
        for j in range(stem_segs):
            theta = (j / stem_segs) * 2.0 * math.pi
            r_ridge = r_curr + 0.005 * math.sin(16 * theta)
            x = r_ridge * math.cos(theta)
            y = r_ridge * math.sin(theta)
            row.append(bm.verts.new(Vector((x, y, z_curr))))
        stem_grid.append(row)

    # Stem quad faces (Stem Material, index 2)
    for i in range(stem_rings):
        for j in range(stem_segs):
            j_next = (j + 1) % stem_segs
            f = bm.faces.new([stem_grid[i][j], stem_grid[i + 1][j], stem_grid[i + 1][j_next], stem_grid[i][j_next]])
            f.material_index = 2

    v_stem_bot_center = bm.verts.new(Vector((0, 0, z_bot_stem - 0.015)))
    for j in range(stem_segs):
        j_next = (j + 1) % stem_segs
        f = bm.faces.new([v_stem_bot_center, stem_grid[-1][j_next], stem_grid[-1][j]])
        f.material_index = 2

    # Finalize Mesh & Object
    bm.normal_update()

    mesh = bpy.data.meshes.new("MushroomCapMesh")
    bm.to_mesh(mesh)
    bm.free()

    obj = bpy.data.objects.new("MushroomCap", mesh)
    bpy.context.collection.objects.link(obj)

    # Attach Materials
    mat_top, mat_gills, mat_stem = create_materials()
    obj.data.materials.append(mat_top)
    obj.data.materials.append(mat_gills)
    obj.data.materials.append(mat_stem)

    # Set Smooth Shading
    for poly in mesh.polygons:
        poly.use_smooth = True

    # Slightly tilt and position the cap to display both top patterns and dark underside
    obj.rotation_euler = (math.radians(24), math.radians(-14), math.radians(25))
    obj.location = (0, 0, 0.15)


generate_mushroom_cap()