import bpy
import bmesh
import math
from mathutils import Vector, Matrix, Euler

def clear_scene():
    """Clear all existing objects, meshes, and materials from the scene."""
    for obj in list(bpy.data.objects):
        bpy.data.objects.remove(obj, do_unlink=True)
    for mesh in list(bpy.data.meshes):
        bpy.data.meshes.remove(mesh, do_unlink=True)
    for mat in list(bpy.data.materials):
        bpy.data.materials.remove(mat, do_unlink=True)

def create_materials():
    """Create PBR materials for covers, pages, metallic accents, and ribbons."""
    materials = {}

    def make_mat(name, color, roughness=0.4, metallic=0.0):
        mat = bpy.data.materials.new(name=name)
        mat.use_nodes = True
        nodes = mat.node_tree.nodes
        bsdf = nodes.get("Principled BSDF")
        if bsdf:
            bsdf.inputs['Base Color'].default_value = color
            bsdf.inputs['Roughness'].default_value = roughness
            if 'Metallic' in bsdf.inputs:
                bsdf.inputs['Metallic'].default_value = metallic
        return mat

    cover_colors = [
        (0.08, 0.14, 0.26, 1.0), # Deep Royal Navy
        (0.36, 0.08, 0.12, 1.0), # Crimson Burgundy
        (0.10, 0.22, 0.15, 1.0), # Emerald Green
        (0.24, 0.13, 0.07, 1.0), # Rich Dark Leather
        (0.65, 0.45, 0.16, 1.0), # Ochre Gold
        (0.16, 0.17, 0.24, 1.0), # Slate Gray
        (0.28, 0.14, 0.24, 1.0), # Plum Purple
        (0.52, 0.22, 0.14, 1.0), # Terracotta Amber
        (0.06, 0.18, 0.14, 1.0), # Forest Pine
        (0.05, 0.07, 0.18, 1.0), # Midnight Blue
        (0.42, 0.28, 0.14, 1.0), # Antique Tan Leather
        (0.18, 0.18, 0.20, 1.0), # Charcoal
    ]

    mats_cover = [make_mat(f"Mat_Cover_{i}", col, roughness=0.35) for i, col in enumerate(cover_colors)]
    materials['covers'] = mats_cover

    materials['page_paper'] = make_mat("Mat_Pages_Paper", (0.92, 0.89, 0.82, 1.0), roughness=0.85)
    materials['page_aged']  = make_mat("Mat_Pages_Aged",  (0.86, 0.79, 0.65, 1.0), roughness=0.90)
    materials['page_gold']  = make_mat("Mat_Pages_Gold",  (0.85, 0.68, 0.22, 1.0), roughness=0.25, metallic=0.85)

    materials['gold_foil']   = make_mat("Mat_Gold_Foil",  (0.85, 0.68, 0.22, 1.0), roughness=0.30, metallic=0.85)
    materials['ribbon_red']  = make_mat("Mat_Ribbon_Red", (0.65, 0.06, 0.08, 1.0), roughness=0.30)
    materials['ribbon_gold'] = make_mat("Mat_Ribbon_Gold",(0.80, 0.60, 0.15, 1.0), roughness=0.30)

    return materials

def create_book_mesh(width, depth, height, is_hardcover=True, num_ribs=4, has_bookmark=False):
    """Generate a detailed parametric book mesh using BMesh."""
    bm = bmesh.new()

    c_thick = 0.0028 if is_hardcover else 0.0015
    c_over  = 0.0035 if is_hardcover else 0.0010

    # 1. PAGE BLOCK
    pw = width - (2 * c_thick) - 0.0015
    pd = depth - c_over - 0.006
    ph = height - (2 * c_over)

    px_min, px_max = -pw / 2.0, pw / 2.0
    py_min, py_max = -depth / 2.0 + c_thick + 0.006, depth / 2.0 - c_over
    pz_min, pz_max = c_over, height - c_over

    v_b_bl = bm.verts.new((px_min, py_min + 0.003, pz_min))
    v_b_br = bm.verts.new((px_max, py_min + 0.003, pz_min))
    v_b_fr = bm.verts.new((px_max, py_max, pz_min))
    v_b_fl = bm.verts.new((px_min, py_max, pz_min))

    v_t_bl = bm.verts.new((px_min, py_min + 0.003, pz_max))
    v_t_br = bm.verts.new((px_max, py_min + 0.003, pz_max))
    v_t_fr = bm.verts.new((px_max, py_max, pz_max))
    v_t_fl = bm.verts.new((px_min, py_max, pz_max))

    v_b_bc = bm.verts.new((0, py_min + 0.006, pz_min))
    v_t_bc = bm.verts.new((0, py_min + 0.006, pz_max))

    f_p_front = bm.faces.new([v_b_fr, v_t_fr, v_t_fl, v_b_fl])
    f_p_left  = bm.faces.new([v_b_fl, v_t_fl, v_t_bl, v_b_bl])
    f_p_right = bm.faces.new([v_b_br, v_t_br, v_t_fr, v_b_fr])
    f_p_top   = bm.faces.new([v_t_bl, v_t_fl, v_t_fr, v_t_br])
    f_p_bot   = bm.faces.new([v_b_bl, v_b_br, v_b_fr, v_b_fl])
    f_p_b1    = bm.faces.new([v_b_bl, v_t_bl, v_t_bc, v_b_bc])
    f_p_b2    = bm.faces.new([v_b_bc, v_t_bc, v_t_br, v_b_br])

    for f in [f_p_front, f_p_left, f_p_right, f_p_top, f_p_bot, f_p_b1, f_p_b2]:
        f.material_index = 1

    # 2. COVER BOARDS & SPINE
    lb_x0, lb_x1 = -width / 2.0, -width / 2.0 + c_thick
    lb_y0, lb_y1 = -depth / 2.0 + c_thick + 0.004, depth / 2.0

    rb_x0, rb_x1 = width / 2.0 - c_thick, width / 2.0
    rb_y0, rb_y1 = -depth / 2.0 + c_thick + 0.004, depth / 2.0

    def add_box(x0, x1, y0, y1, z0, z1, mat_idx=0):
        v = [
            bm.verts.new((x0, y0, z0)), bm.verts.new((x1, y0, z0)),
            bm.verts.new((x1, y1, z0)), bm.verts.new((x0, y1, z0)),
            bm.verts.new((x0, y0, z1)), bm.verts.new((x1, y0, z1)),
            bm.verts.new((x1, y1, z1)), bm.verts.new((x0, y1, z1))
        ]
        faces = [
            bm.faces.new([v[0], v[1], v[2], v[3]]),
            bm.faces.new([v[7], v[6], v[5], v[4]]),
            bm.faces.new([v[0], v[4], v[5], v[1]]),
            bm.faces.new([v[2], v[6], v[7], v[3]]),
            bm.faces.new([v[0], v[3], v[7], v[4]]),
            bm.faces.new([v[1], v[5], v[6], v[2]]),
        ]
        for f in faces:
            f.material_index = mat_idx
        return v, faces

    add_box(lb_x0, lb_x1, lb_y0, lb_y1, 0, height, mat_idx=0)
    add_box(rb_x0, rb_x1, rb_y0, rb_y1, 0, height, mat_idx=0)

    # Spine Curve
    spine_segments = 10
    spine_verts_bot, spine_verts_top = [], []

    for i in range(spine_segments + 1):
        t = i / spine_segments
        angle = math.pi * (t - 0.5)
        sx = (width / 2.0) * math.sin(angle)
        sy = (-depth / 2.0 + c_thick + 0.004) - (width * 0.22) * math.cos(angle)
        spine_verts_bot.append(bm.verts.new((sx, sy, 0)))
        spine_verts_top.append(bm.verts.new((sx, sy, height)))

    for i in range(spine_segments):
        f = bm.faces.new([
            spine_verts_bot[i], spine_verts_bot[i+1],
            spine_verts_top[i+1], spine_verts_top[i]
        ])
        f.material_index = 0
        f.smooth = True

    # 3. SPINE RIBS (RAISED BANDS)
    if is_hardcover and num_ribs > 0:
        rib_h = 0.0045
        rib_p = 0.0022
        margin = height * 0.14
        usable_h = height - 2 * margin

        for r in range(num_ribs):
            rz = height / 2.0 if num_ribs == 1 else margin + usable_h * (r / (num_ribs - 1))
            rz0, rz1 = rz - rib_h / 2.0, rz + rib_h / 2.0

            for i in range(spine_segments):
                ang0 = math.pi * (i / spine_segments - 0.5)
                ang1 = math.pi * ((i + 1) / spine_segments - 0.5)

                sx0 = (width / 2.0) * math.sin(ang0)
                sy0 = (-depth / 2.0 + c_thick + 0.004) - (width * 0.22) * math.cos(ang0)
                sx1 = (width / 2.0) * math.sin(ang1)
                sy1 = (-depth / 2.0 + c_thick + 0.004) - (width * 0.22) * math.cos(ang1)

                rx0 = (width / 2.0 + rib_p) * math.sin(ang0)
                ry0 = (-depth / 2.0 + c_thick + 0.004) - (width * 0.22 + rib_p) * math.cos(ang0)
                rx1 = (width / 2.0 + rib_p) * math.sin(ang1)
                ry1 = (-depth / 2.0 + c_thick + 0.004) - (width * 0.22 + rib_p) * math.cos(ang1)

                v0 = bm.verts.new((sx0, sy0, rz0))
                v1 = bm.verts.new((sx1, sy1, rz0))
                v2 = bm.verts.new((sx1, sy1, rz1))
                v3 = bm.verts.new((sx0, sy0, rz1))

                v4 = bm.verts.new((rx0, ry0, rz0))
                v5 = bm.verts.new((rx1, ry1, rz0))
                v6 = bm.verts.new((rx1, ry1, rz1))
                v7 = bm.verts.new((rx0, ry0, rz1))

                rib_faces = [
                    bm.faces.new([v4, v5, v6, v7]),
                    bm.faces.new([v3, v2, v6, v7]),
                    bm.faces.new([v0, v4, v5, v1]),
                    bm.faces.new([v0, v3, v7, v4]),
                    bm.faces.new([v1, v5, v6, v2])
                ]
                rib_mat = 2 if (r % 2 == 1 or num_ribs == 5) else 0
                for rf in rib_faces:
                    rf.material_index = rib_mat
                    rf.smooth = True

    # 4. DEBOSSED GOLD FRAME ON COVER
    if is_hardcover:
        fx = width / 2.0 + 0.0003
        fy0, fy1 = -depth / 2.0 + 0.025, depth / 2.0 - 0.015
        fz0, fz1 = 0.025, height - 0.025
        f_thick = 0.0035

        iy0, iy1 = fy0 + f_thick, fy1 - f_thick
        iz0, iz1 = fz0 + f_thick, fz1 - f_thick

        v_o0 = bm.verts.new((fx, fy0, fz0))
        v_o1 = bm.verts.new((fx, fy1, fz0))
        v_o2 = bm.verts.new((fx, fy1, fz1))
        v_o3 = bm.verts.new((fx, fy0, fz1))

        v_i0 = bm.verts.new((fx, iy0, iz0))
        v_i1 = bm.verts.new((fx, iy1, iz0))
        v_i2 = bm.verts.new((fx, iy1, iz1))
        v_i3 = bm.verts.new((fx, iy0, iz1))

        frame_faces = [
            bm.faces.new([v_o0, v_o1, v_i1, v_i0]),
            bm.faces.new([v_o1, v_o2, v_i2, v_i1]),
            bm.faces.new([v_o2, v_o3, v_i3, v_i2]),
            bm.faces.new([v_o3, v_o0, v_i0, v_i3])
        ]
        for ff in frame_faces:
            ff.material_index = 2

    # 5. BOOKMARK RIBBON
    if has_bookmark:
        rw = 0.007
        rb_pts = [
            Vector((0.0, -depth / 4.0, height - c_over)),
            Vector((0.0, -depth / 2.0 - 0.008, height + 0.006)),
            Vector((width / 2.0 + 0.004, -depth / 4.0, height * 0.70)),
            Vector((width / 2.0 + 0.008, 0.02, height * 0.35)),
            Vector((width / 2.0 + 0.012, 0.05, 0.01)),
        ]

        prev_vl, prev_vr = None, None
        for k in range(len(rb_pts) - 1):
            pA, pB = rb_pts[k], rb_pts[k+1]
            dir_vec = (pB - pA).normalized()
            side_vec = dir_vec.cross(Vector((0, 0, 1))).normalized() * (rw / 2.0)
            if side_vec.length < 0.001:
                side_vec = Vector((rw / 2.0, 0, 0))

            v_l0 = bm.verts.new(pA - side_vec) if k == 0 else prev_vl
            v_r0 = bm.verts.new(pA + side_vec) if k == 0 else prev_vr
            v_l1 = bm.verts.new(pB - side_vec)
            v_r1 = bm.verts.new(pB + side_vec)

            f_rb = bm.faces.new([v_l0, v_r0, v_r1, v_l1])
            f_rb.material_index = 3

            prev_vl, prev_vr = v_l1, v_r1

    bm.normal_update()
    mesh = bpy.data.meshes.new("Mesh_Book")
    bm.to_mesh(mesh)
    bm.free()
    return mesh

def main():
    clear_scene()
    materials = create_materials()

    # Column / Row Specification for 14 books
    # (height, depth, width, tilt_y_deg, tilt_x_deg, y_shift, cover_color_idx, ribs, bookmark, page_type)
    books_spec = [
        (0.265, 0.185, 0.045,   0.5,   0.2,  0.002, 0,  5, True,  'gold'),
        (0.240, 0.170, 0.032,  -0.8,  -0.3, -0.003, 1,  0, False, 'paper'),
        (0.280, 0.195, 0.052,   1.2,   0.4,  0.005, 3,  5, False, 'aged'),
        (0.225, 0.160, 0.026,  -0.5,   0.0,  0.000, 4,  0, False, 'paper'),
        (0.255, 0.175, 0.038,   0.8,  -0.4, -0.004, 2,  4, True,  'paper'),
        (0.270, 0.190, 0.046,  -0.3,   0.3,  0.003, 6,  4, False, 'aged'),
        (0.235, 0.165, 0.030,   0.4,  -0.2,  0.001, 7,  0, False, 'paper'),
        (0.260, 0.180, 0.040,  -1.0,   0.3, -0.002, 5,  3, False, 'gold'),

        # Leaning stack leaning against the upright block
        (0.250, 0.175, 0.036,  -6.5,   0.4,  0.003, 8,  4, True,  'paper'),
        (0.245, 0.170, 0.034, -12.0,  -0.3, -0.002, 9,  0, False, 'paper'),
        (0.275, 0.185, 0.048, -17.5,   0.5,  0.004, 1,  5, False, 'aged'),
        (0.230, 0.160, 0.028, -22.0,  -0.2, -0.003, 10, 0, False, 'paper'),
        (0.255, 0.175, 0.038, -26.0,   0.3,  0.002, 3,  4, True,  'paper'),
        (0.220, 0.155, 0.025, -29.0,  -0.4, -0.001, 11, 0, False, 'paper'),
    ]

    book_objects = []
    current_x = 0.0

    for idx, spec in enumerate(books_spec):
        h, d, w, tilt_y, tilt_x, y_shift, c_idx, ribs, bm_flag, p_type = spec
        is_hc = ribs > 0 or c_idx % 2 == 0

        mesh = create_book_mesh(w, d, h, is_hardcover=is_hc, num_ribs=ribs, has_bookmark=bm_flag)
        obj = bpy.data.objects.new(f"Book_{idx:02d}", mesh)

        # Attach materials to object slots
        obj.data.materials.append(materials['covers'][c_idx % len(materials['covers'])])
        obj.data.materials.append(materials[f'page_{p_type}'])
        obj.data.materials.append(materials['gold_foil'])
        obj.data.materials.append(materials['ribbon_red'] if idx % 2 == 0 else materials['ribbon_gold'])

        # Calculate positioning along X axis
        if idx > 0:
            w_prev = books_spec[idx-1][2]
            t_prev = books_spec[idx-1][3]
            if tilt_y < -3.0:
                dt = abs(tilt_y) - abs(t_prev)
                step_x = (w_prev * 0.5 + w * 0.5) * math.cos(math.radians(abs(tilt_y))) + (h * 0.26) * math.sin(math.radians(max(0, dt))) + 0.0015
            else:
                step_x = (w_prev * 0.5 + w * 0.5) + 0.001
            current_x += step_x
        else:
            current_x = w / 2.0

        # Apply rotation
        rot = Euler((math.radians(tilt_x), math.radians(tilt_y), 0.0), 'XYZ')
        obj.rotation_euler = rot

        # Position transform & ground adjustment
        obj.location = Vector((current_x, y_shift, 0.0))

        # Ensure lowest vertex touches ground Z = 0
        bpy.context.scene.collection.objects.link(obj)
        bpy.context.view_layer.update()

        matrix_w = obj.matrix_world
        local_verts = [matrix_w @ Vector(v.co) for v in obj.data.vertices]
        min_z = min(v.z for v in local_verts)
        obj.location.z -= min_z

        book_objects.append(obj)

    # Join all books into a single vertical column object
    bpy.ops.object.select_all(action='DESELECT')
    for b_obj in book_objects:
        b_obj.select_set(True)
    bpy.context.view_layer.objects.active = book_objects[0]
    bpy.ops.object.join()

    main_obj = bpy.context.view_layer.objects.active
    main_obj.name = "VerticalBookColumn"

    # Center object bounding box to Origin (0,0,0) sitting on Z = 0
    bpy.context.view_layer.update()
    bbox = [main_obj.matrix_world @ Vector(corner) for corner in main_obj.bound_box]
    center_x = (min(v.x for v in bbox) + max(v.x for v in bbox)) / 2.0
    center_y = (min(v.y for v in bbox) + max(v.y for v in bbox)) / 2.0
    min_z = min(v.z for v in bbox)

    main_obj.location.x -= center_x
    main_obj.location.y -= center_y
    main_obj.location.z -= min_z

    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)

if __name__ == "__main__":
    main()