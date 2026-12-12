import bpy
import bmesh
import mathutils
import math

def clear_scene():
    bpy.ops.object.select_all(action='SELECT')
    bpy.ops.object.delete(use_global=False)
    bpy.context.scene.cursor.location = (0, 0, 0)

def create_navy_frame_material():
    mat = bpy.data.materials.new(name="NavyFrameMat")
    nodes = mat.node_tree.nodes
    bsdf = nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs['Base Color'].default_value = (0.015, 0.035, 0.09, 1.0)
        bsdf.inputs['Metallic'].default_value = 0.75
        bsdf.inputs['Roughness'].default_value = 0.25
    return mat

def create_glass_panel_material():
    mat = bpy.data.materials.new(name="BrownGlassMat")
    nodes = mat.node_tree.nodes
    bsdf = nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs['Base Color'].default_value = (0.35, 0.22, 0.12, 0.45)
        bsdf.inputs['Roughness'].default_value = 0.05
        bsdf.inputs['IOR'].default_value = 1.52
        if 'Transmission Weight' in bsdf.inputs:
            bsdf.inputs['Transmission Weight'].default_value = 0.85
        elif 'Transmission' in bsdf.inputs:
            bsdf.inputs['Transmission'].default_value = 0.85
    mat.blend_method = 'BLEND'
    return mat

def create_tread_material():
    mat = bpy.data.materials.new(name="TreadMat")
    nodes = mat.node_tree.nodes
    bsdf = nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs['Base Color'].default_value = (0.04, 0.05, 0.07, 1.0)
        bsdf.inputs['Metallic'].default_value = 0.3
        bsdf.inputs['Roughness'].default_value = 0.35
    return mat

def create_clamp_material():
    mat = bpy.data.materials.new(name="ClampMat")
    nodes = mat.node_tree.nodes
    bsdf = nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs['Base Color'].default_value = (0.12, 0.14, 0.18, 1.0)
        bsdf.inputs['Metallic'].default_value = 0.9
        bsdf.inputs['Roughness'].default_value = 0.2
    return mat

def add_box(bm, center, size):
    dx, dy, dz = size[0] / 2.0, size[1] / 2.0, size[2] / 2.0
    cx, cy, cz = center.x, center.y, center.z

    verts = [
        bm.verts.new((cx - dx, cy - dy, cz - dz)),
        bm.verts.new((cx + dx, cy - dy, cz - dz)),
        bm.verts.new((cx + dx, cy + dy, cz - dz)),
        bm.verts.new((cx - dx, cy + dy, cz - dz)),
        bm.verts.new((cx - dx, cy - dy, cz + dz)),
        bm.verts.new((cx + dx, cy - dy, cz + dz)),
        bm.verts.new((cx + dx, cy + dy, cz + dz)),
        bm.verts.new((cx - dx, cy + dy, cz + dz)),
    ]

    faces = [
        (verts[0], verts[1], verts[2], verts[3]),
        (verts[4], verts[7], verts[6], verts[5]),
        (verts[0], verts[4], verts[5], verts[1]),
        (verts[2], verts[6], verts[7], verts[3]),
        (verts[0], verts[3], verts[7], verts[4]),
        (verts[1], verts[5], verts[6], verts[2]),
    ]
    for f in faces:
        bm.faces.new(f)

def add_box_beam(bm, p1, p2, width, depth):
    dir_v = (p2 - p1)
    length = dir_v.length
    if length < 1e-4:
        return
    dir_n = dir_v.normalized()

    world_up = mathutils.Vector((0, 0, 1))
    right = dir_n.cross(world_up)
    if right.length < 1e-4:
        right = mathutils.Vector((1, 0, 0))
    else:
        right.normalize()

    down = dir_n.cross(right).normalized()

    w2 = right * (width / 2.0)
    d_vec = down * depth

    v0 = p1 - w2
    v1 = p1 + w2
    v2 = p1 + w2 + d_vec
    v3 = p1 - w2 + d_vec

    v4 = p2 - w2
    v5 = p2 + w2
    v6 = p2 + w2 + d_vec
    v7 = p2 - w2 + d_vec

    bverts = [bm.verts.new(v) for v in (v0, v1, v2, v3, v4, v5, v6, v7)]

    bm.faces.new((bverts[0], bverts[1], bverts[5], bverts[4]))
    bm.faces.new((bverts[3], bverts[2], bverts[6], bverts[7]))
    bm.faces.new((bverts[0], bverts[4], bverts[7], bverts[3]))
    bm.faces.new((bverts[1], bverts[2], bverts[6], bverts[5]))
    bm.faces.new((bverts[0], bverts[3], bverts[2], bverts[1]))
    bm.faces.new((bverts[4], bverts[5], bverts[6], bverts[7]))

def add_glass_panel(bm, p1_base, p1_top, p2_base, p2_top, thickness=0.012, inset=0.05):
    seg = p2_base - p1_base
    seg_len = seg.length
    if seg_len <= 2 * inset:
        return
    dir_seg = seg.normalized()

    world_up = mathutils.Vector((0, 0, 1))
    perp = dir_seg.cross(world_up)
    if perp.length < 1e-4:
        perp = mathutils.Vector((1, 0, 0))
    else:
        perp.normalize()

    t_vec = perp * (thickness / 2.0)

    b1 = p1_base + dir_seg * inset
    t1 = p1_top + dir_seg * inset
    b2 = p2_base - dir_seg * inset
    t2 = p2_top - dir_seg * inset

    b1_z = b1 + mathutils.Vector((0, 0, 0.05))
    t1_z = t1 - mathutils.Vector((0, 0, 0.05))
    b2_z = b2 + mathutils.Vector((0, 0, 0.05))
    t2_z = t2 - mathutils.Vector((0, 0, 0.05))

    v0 = b1_z - t_vec
    v1 = b1_z + t_vec
    v2 = t1_z + t_vec
    v3 = t1_z - t_vec

    v4 = b2_z - t_vec
    v5 = b2_z + t_vec
    v6 = t2_z + t_vec
    v7 = t2_z - t_vec

    gverts = [bm.verts.new(v) for v in (v0, v1, v2, v3, v4, v5, v6, v7)]

    bm.faces.new((gverts[0], gverts[1], gverts[2], gverts[3]))
    bm.faces.new((gverts[4], gverts[7], gverts[6], gverts[5]))
    bm.faces.new((gverts[0], gverts[4], gverts[5], gverts[1]))
    bm.faces.new((gverts[3], gverts[2], gverts[6], gverts[7]))
    bm.faces.new((gverts[0], gverts[3], gverts[7], gverts[4]))
    bm.faces.new((gverts[1], gverts[5], gverts[6], gverts[2]))

def create_object_from_bmesh(bm, name, material):
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()

    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)

    if material:
        obj.data.materials.append(material)

    return obj

def build_l_staircase():
    clear_scene()

    navy_mat = create_navy_frame_material()
    glass_mat = create_glass_panel_material()
    tread_mat = create_tread_material()
    clamp_mat = create_clamp_material()

    bm_struct = bmesh.new()
    bm_treads = bmesh.new()
    bm_glass = bmesh.new()
    bm_hardware = bmesh.new()

    width = 1.10
    rh = 0.18
    td = 0.28
    overhang = 0.02
    tread_thick = 0.04
    n_steps = 6

    offset = mathutils.Vector((-1.40, -1.40, 0.0))

    # --- 1. Flight 1 Treads & Brackets ---
    for i in range(n_steps):
        step_z = (i + 1) * rh
        y_start = i * td
        y_end = (i + 1) * td + overhang
        center_tread = mathutils.Vector(((0.0 + width) / 2.0, (y_start + y_end) / 2.0, step_z - tread_thick / 2.0)) + offset
        size_tread = (width, td + overhang, tread_thick)
        add_box(bm_treads, center_tread, size_tread)

        b_left = mathutils.Vector((0.05, (y_start + y_end) / 2.0, step_z - tread_thick - 0.01)) + offset
        b_right = mathutils.Vector((width - 0.05, (y_start + y_end) / 2.0, step_z - tread_thick - 0.01)) + offset
        add_box(bm_struct, b_left, (0.04, td - 0.04, 0.02))
        add_box(bm_struct, b_right, (0.04, td - 0.04, 0.02))

    # --- 2. Landing Platform ---
    landing_top_z = (n_steps + 1) * rh
    landing_thick = 0.06
    landing_center = mathutils.Vector((width / 2.0, n_steps * td + width / 2.0, landing_top_z - landing_thick / 2.0)) + offset
    add_box(bm_treads, landing_center, (width, width, landing_thick))

    # --- 3. Flight 2 Treads & Brackets ---
    landing_end_y = n_steps * td + width
    for j in range(n_steps):
        step_z = landing_top_z + (j + 1) * rh
        x_start = width + j * td
        x_end = width + (j + 1) * td + overhang
        center_tread = mathutils.Vector(((x_start + x_end) / 2.0, n_steps * td + width / 2.0, step_z - tread_thick / 2.0)) + offset
        size_tread = (td + overhang, width, tread_thick)
        add_box(bm_treads, center_tread, size_tread)

        b_front = mathutils.Vector(((x_start + x_end) / 2.0, n_steps * td + 0.05, step_z - tread_thick - 0.01)) + offset
        b_back = mathutils.Vector(((x_start + x_end) / 2.0, landing_end_y - 0.05, step_z - tread_thick - 0.01)) + offset
        add_box(bm_struct, b_front, (td - 0.04, 0.04, 0.02))
        add_box(bm_struct, b_back, (td - 0.04, 0.04, 0.02))

    # --- 4. Structural Framing (Stringers & Support Beams) ---
    s1_left_p1 = mathutils.Vector((-0.02, -0.05, 0.08)) + offset
    s1_left_p2 = mathutils.Vector((-0.02, n_steps * td, landing_top_z - 0.06)) + offset
    s1_right_p1 = mathutils.Vector((width + 0.02, -0.05, 0.08)) + offset
    s1_right_p2 = mathutils.Vector((width + 0.02, n_steps * td, landing_top_z - 0.06)) + offset
    add_box_beam(bm_struct, s1_left_p1, s1_left_p2, width=0.05, depth=0.18)
    add_box_beam(bm_struct, s1_right_p1, s1_right_p2, width=0.05, depth=0.18)

    lf_y1_p1 = mathutils.Vector((-0.02, n_steps * td, landing_top_z - 0.06)) + offset
    lf_y1_p2 = mathutils.Vector((width + 0.02, n_steps * td, landing_top_z - 0.06)) + offset
    lf_y2_p1 = mathutils.Vector((-0.02, landing_end_y, landing_top_z - 0.06)) + offset
    lf_y2_p2 = mathutils.Vector((width + 0.02, landing_end_y, landing_top_z - 0.06)) + offset
    lf_x1_p1 = mathutils.Vector((-0.02, n_steps * td, landing_top_z - 0.06)) + offset
    lf_x1_p2 = mathutils.Vector((-0.02, landing_end_y, landing_top_z - 0.06)) + offset
    lf_x2_p1 = mathutils.Vector((width + 0.02, n_steps * td, landing_top_z - 0.06)) + offset
    lf_x2_p2 = mathutils.Vector((width + 0.02, landing_end_y, landing_top_z - 0.06)) + offset

    add_box_beam(bm_struct, lf_y1_p1, lf_y1_p2, width=0.05, depth=0.15)
    add_box_beam(bm_struct, lf_y2_p1, lf_y2_p2, width=0.05, depth=0.15)
    add_box_beam(bm_struct, lf_x1_p1, lf_x1_p2, width=0.05, depth=0.15)
    add_box_beam(bm_struct, lf_x2_p1, lf_x2_p2, width=0.05, depth=0.15)

    col_h = (landing_top_z - 0.06) / 2.0
    cols = [
        mathutils.Vector((0.02, n_steps * td + 0.04, col_h)) + offset,
        mathutils.Vector((0.02, landing_end_y - 0.04, col_h)) + offset,
        mathutils.Vector((width - 0.02, landing_end_y - 0.04, col_h)) + offset,
        mathutils.Vector((width - 0.02, n_steps * td + 0.04, col_h)) + offset,
    ]
    for c_pos in cols:
        add_box(bm_struct, c_pos, (0.08, 0.08, landing_top_z - 0.06))

    flight2_top_z = landing_top_z + (n_steps + 1) * rh
    flight2_end_x = width + n_steps * td
    s2_front_p1 = mathutils.Vector((width, n_steps * td - 0.02, landing_top_z - 0.06)) + offset
    s2_front_p2 = mathutils.Vector((flight2_end_x, n_steps * td - 0.02, flight2_top_z - 0.06)) + offset
    s2_back_p1 = mathutils.Vector((width, landing_end_y + 0.02, landing_top_z - 0.06)) + offset
    s2_back_p2 = mathutils.Vector((flight2_end_x, landing_end_y + 0.02, flight2_top_z - 0.06)) + offset
    add_box_beam(bm_struct, s2_front_p1, s2_front_p2, width=0.05, depth=0.18)
    add_box_beam(bm_struct, s2_back_p1, s2_back_p2, width=0.05, depth=0.18)

    # --- 5. Railing Paths (Posts, Handrails, Glass Panels, Clamps) ---
    path1 = [
        mathutils.Vector((-0.02, 0.00, rh)) + offset,
        mathutils.Vector((-0.02, n_steps * td * 0.5, rh + n_steps * rh * 0.5)) + offset,
        mathutils.Vector((-0.02, n_steps * td, landing_top_z)) + offset,
        mathutils.Vector((-0.02, landing_end_y, landing_top_z)) + offset,
    ]

    path2 = [
        mathutils.Vector((-0.02, landing_end_y + 0.02, landing_top_z)) + offset,
        mathutils.Vector((width, landing_end_y + 0.02, landing_top_z)) + offset,
        mathutils.Vector((width + n_steps * td * 0.5, landing_end_y + 0.02, landing_top_z + n_steps * rh * 0.5)) + offset,
        mathutils.Vector((flight2_end_x, landing_end_y + 0.02, flight2_top_z)) + offset,
    ]

    path3 = [
        mathutils.Vector((width + 0.02, 0.00, rh)) + offset,
        mathutils.Vector((width + 0.02, n_steps * td * 0.5, rh + n_steps * rh * 0.5)) + offset,
        mathutils.Vector((width + 0.02, n_steps * td, landing_top_z)) + offset,
    ]

    path4 = [
        mathutils.Vector((width, n_steps * td - 0.02, landing_top_z)) + offset,
        mathutils.Vector((width + n_steps * td * 0.5, n_steps * td - 0.02, landing_top_z + n_steps * rh * 0.5)) + offset,
        mathutils.Vector((flight2_end_x, n_steps * td - 0.02, flight2_top_z)) + offset,
    ]

    post_h = 0.95

    for path in [path1, path2, path3, path4]:
        for pt in path:
            p_center = pt + mathutils.Vector((0, 0, post_h / 2.0))
            add_box(bm_struct, p_center, (0.04, 0.04, post_h))

        for k in range(len(path) - 1):
            h1 = path[k] + mathutils.Vector((0, 0, post_h))
            h2 = path[k + 1] + mathutils.Vector((0, 0, post_h))
            add_box_beam(bm_struct, h1, h2, width=0.06, depth=0.03)

            p1_base = path[k]
            p1_top = h1
            p2_base = path[k + 1]
            p2_top = h2
            add_glass_panel(bm_glass, p1_base, p1_top, p2_base, p2_top, thickness=0.012, inset=0.05)

            u_dir = (p2_base - p1_base).normalized()
            c_offsets = [
                p1_base + u_dir * 0.08 + mathutils.Vector((0, 0, 0.20)),
                p1_base + u_dir * 0.08 + mathutils.Vector((0, 0, 0.75)),
                p2_base - u_dir * 0.08 + mathutils.Vector((0, 0, 0.20)),
                p2_base - u_dir * 0.08 + mathutils.Vector((0, 0, 0.75)),
            ]
            for c_pos in c_offsets:
                add_box(bm_hardware, c_pos, (0.04, 0.04, 0.03))

    obj_struct = create_object_from_bmesh(bm_struct, "Staircase_Structure", navy_mat)
    create_object_from_bmesh(bm_treads, "Staircase_Treads", tread_mat)
    create_object_from_bmesh(bm_glass, "Staircase_GlassPanels", glass_mat)
    create_object_from_bmesh(bm_hardware, "Staircase_GlassClamps", clamp_mat)

    bpy.context.view_layer.objects.active = obj_struct
    obj_struct.select_set(True)

build_l_staircase()
