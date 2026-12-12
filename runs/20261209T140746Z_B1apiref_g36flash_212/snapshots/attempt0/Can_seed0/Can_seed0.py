import math
import bmesh
import bpy
from mathutils import Matrix, Vector

def clear_scene():
    """Clear default scene objects and reset 3D cursor."""
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.scene.cursor.location = (0, 0, 0)

def get_rounded_square_profile(size_x=1.0, size_y=1.0, radius=0.15, corner_seg=10):
    """
    Generate 2D vertex coordinates and uniform outward normals 
    for a rounded square profile in the XY plane.
    """
    coords = []
    normals = []
    hx = size_x / 2.0 - radius
    hy = size_y / 2.0 - radius

    corners = [
        (hx, hy, 0.0, math.pi / 2.0),
        (-hx, hy, math.pi / 2.0, math.pi),
        (-hx, -hy, math.pi, 3.0 * math.pi / 2.0),
        (hx, -hy, 3.0 * math.pi / 2.0, 2.0 * math.pi)
    ]

    for cx, cy, start_a, end_a in corners:
        for i in range(corner_seg):
            t = i / float(corner_seg)
            angle = start_a + t * (end_a - start_a)
            nx = math.cos(angle)
            ny = math.sin(angle)
            x = cx + radius * nx
            y = cy + radius * ny
            coords.append(Vector((x, y, 0.0)))
            normals.append(Vector((nx, ny, 0.0)))

    return coords, normals

def add_concentric_lid_ring(bm, center_z=0.992, mat_idx=1):
    """Add a raised circular ridge on the central lid surface."""
    res = 32
    r_outer = 0.22
    r_inner = 0.19
    h_ridge = 0.006

    v_bot_out, v_top_out = [], []
    v_bot_in, v_top_in = [], []

    for i in range(res):
        a = (i / float(res)) * 2.0 * math.pi
        cos_a = math.cos(a)
        sin_a = math.sin(a)

        xo = r_outer * cos_a
        yo = r_outer * sin_a
        xi = r_inner * cos_a
        yi = r_inner * sin_a

        v_bot_out.append(bm.verts.new((xo, yo, center_z)))
        v_top_out.append(bm.verts.new((xo, yo, center_z + h_ridge)))
        v_bot_in.append(bm.verts.new((xi, yi, center_z)))
        v_top_in.append(bm.verts.new((xi, yi, center_z + h_ridge)))

    for i in range(res):
        i_next = (i + 1) % res
        # Top ring face
        f = bm.faces.new((v_top_out[i], v_top_out[i_next], v_top_in[i_next], v_top_in[i]))
        f.material_index = mat_idx
        f.smooth = True
        # Outer wall
        f = bm.faces.new((v_bot_out[i], v_bot_out[i_next], v_top_out[i_next], v_top_out[i]))
        f.material_index = mat_idx
        f.smooth = True
        # Inner wall
        f = bm.faces.new((v_bot_in[i], v_top_in[i], v_top_in[i_next], v_bot_in[i_next]))
        f.material_index = mat_idx
        f.smooth = True

def add_pull_tab(bm, pivot, mat_idx=2):
    """Build a detailed metal ring pull tab attached to the lid face."""
    # Rivet base
    rivet_res = 16
    r_rivet = 0.020
    h_rivet = 0.010

    top_verts, bot_verts = [], []
    for i in range(rivet_res):
        a = (i / float(rivet_res)) * 2.0 * math.pi
        x = pivot.x + r_rivet * math.cos(a)
        y = pivot.y + r_rivet * math.sin(a)
        bot_verts.append(bm.verts.new((x, y, pivot.z)))
        top_verts.append(bm.verts.new((x, y, pivot.z + h_rivet)))

    for i in range(rivet_res):
        i_next = (i + 1) % rivet_res
        f = bm.faces.new((bot_verts[i], bot_verts[i_next], top_verts[i_next], top_verts[i]))
        f.material_index = mat_idx
        f.smooth = True

    f_cap = bm.faces.new(top_verts)
    f_cap.material_index = mat_idx
    f_cap.smooth = True

    # Tab lever & ring handle
    tab_verts = []
    tz0, tz1 = pivot.z + 0.003, pivot.z + 0.007
    ring_center_y = pivot.y + 0.095
    r_outer = 0.052
    r_inner = 0.034
    ring_res = 20

    ring_outer_top, ring_outer_bot = [], []
    ring_inner_top, ring_inner_bot = [], []

    for i in range(ring_res):
        a = (i / float(ring_res)) * 2.0 * math.pi
        cos_a = math.cos(a)
        sin_a = math.sin(a)

        xo = r_outer * cos_a
        yo = ring_center_y + r_outer * sin_a
        xi = r_inner * cos_a
        yi = ring_center_y + r_inner * sin_a

        vo_b = bm.verts.new((xo, yo, tz0))
        vo_t = bm.verts.new((xo, yo, tz1))
        vi_b = bm.verts.new((xi, yi, tz0))
        vi_t = bm.verts.new((xi, yi, tz1))

        ring_outer_bot.append(vo_b)
        ring_outer_top.append(vo_t)
        ring_inner_bot.append(vi_b)
        ring_inner_top.append(vi_t)

        tab_verts.extend([vo_b, vo_t, vi_b, vi_t])

    # Ring faces
    for i in range(ring_res):
        i_next = (i + 1) % ring_res
        f = bm.faces.new((ring_outer_top[i], ring_outer_top[i_next], ring_inner_top[i_next], ring_inner_top[i]))
        f.material_index = mat_idx
        f.smooth = True

        f = bm.faces.new((ring_outer_bot[i], ring_inner_bot[i], ring_inner_bot[i_next], ring_outer_bot[i_next]))
        f.material_index = mat_idx
        f.smooth = True

        f = bm.faces.new((ring_outer_bot[i], ring_outer_bot[i_next], ring_outer_top[i_next], ring_outer_top[i]))
        f.material_index = mat_idx
        f.smooth = True

        f = bm.faces.new((ring_inner_bot[i], ring_inner_top[i], ring_inner_top[i_next], ring_inner_bot[i_next]))
        f.material_index = mat_idx
        f.smooth = True

    # Connector tongue between rivet and ring
    t_v0 = bm.verts.new((-0.022, pivot.y - 0.012, tz0))
    t_v1 = bm.verts.new(( 0.022, pivot.y - 0.012, tz0))
    t_v2 = bm.verts.new(( 0.022, ring_center_y - r_inner + 0.005, tz0))
    t_v3 = bm.verts.new((-0.022, ring_center_y - r_inner + 0.005, tz0))

    t_v4 = bm.verts.new((-0.022, pivot.y - 0.012, tz1))
    t_v5 = bm.verts.new(( 0.022, pivot.y - 0.012, tz1))
    t_v6 = bm.verts.new(( 0.022, ring_center_y - r_inner + 0.005, tz1))
    t_v7 = bm.verts.new((-0.022, ring_center_y - r_inner + 0.005, tz1))

    tab_verts.extend([t_v0, t_v1, t_v2, t_v3, t_v4, t_v5, t_v6, t_v7])

    faces_conn = [
        (t_v0, t_v1, t_v5, t_v4),
        (t_v1, t_v2, t_v6, t_v5),
        (t_v3, t_v7, t_v6, t_v2),
        (t_v0, t_v4, t_v7, t_v3),
        (t_v4, t_v5, t_v6, t_v7),
        (t_v0, t_v3, t_v2, t_v1)
    ]
    for f_verts in faces_conn:
        f = bm.faces.new(f_verts)
        f.material_index = mat_idx
        f.smooth = True

    # Tilt tab ring upwards by -12 degrees around X axis at rivet
    rot_mat = Matrix.Translation(pivot) @ Matrix.Rotation(math.radians(-12.0), 4, 'X') @ Matrix.Translation(-pivot)
    for v in tab_verts:
        v.co = rot_mat @ v.co

def create_square_tin_can():
    clear_scene()

    bm = bmesh.new()

    # Base profile loop configuration (width=1.0, depth=1.0, corner radius=0.15)
    base_coords, base_normals = get_rounded_square_profile(size_x=1.0, size_y=1.0, radius=0.15, corner_seg=10)
    N_verts = len(base_coords)

    # Vertical profile layers spec: (z_height, outward_offset, cap_fill)
    layers_spec = [
        # Bottom Recessed Floor & Crimp Seam
        (0.000, -0.050, True),   # 0: Bottom recessed plate
        (0.015, -0.050, False),  # 1: Bottom recessed wall top
        (0.015, -0.015, False),  # 2: Bottom seam inner turn
        (0.000, -0.015, False),  # 3: Bottom seam lowest point
        (0.000,  0.018, False),  # 4: Bottom seam flange outer bottom
        (0.035,  0.018, False),  # 5: Bottom seam flange outer top
        (0.045,  0.000, False),  # 6: Main body lower wall

        # Lower Embossed Side Rib
        (0.160,  0.000, False),  # 7: Lower rib base
        (0.170, -0.005, False),  # 8: Lower rib inner crease
        (0.185,  0.012, False),  # 9: Lower rib peak
        (0.200, -0.005, False),  # 10: Lower rib inner crease
        (0.210,  0.000, False),  # 11: Main body lower mid

        # Upper Embossed Side Rib
        (0.830,  0.000, False),  # 12: Main body upper mid
        (0.840,  0.000, False),  # 13: Upper rib base
        (0.850, -0.005, False),  # 14: Upper rib inner crease
        (0.865,  0.012, False),  # 15: Upper rib peak
        (0.880, -0.005, False),  # 16: Upper rib inner crease
        (0.890,  0.000, False),  # 17: Main body top wall

        # Top Crimp Seam & Rolled Lip
        (0.990,  0.000, False),  # 18: Top seam start
        (1.005,  0.022, False),  # 19: Top crimp flange bottom
        (1.035,  0.022, False),  # 20: Top crimp flange top
        (1.045,  0.005, False),  # 21: Rolled top rim apex
        (1.040, -0.012, False),  # 22: Rolled top rim inner roll
        (0.970, -0.012, False),  # 23: Recessed well vertical drop
        (0.970, -0.038, False),  # 24: Recessed lid seating shelf

        # Recessed Lid Profile (Material index 1)
        (0.974, -0.038, False),  # 25: Lid outer edge step
        (0.974, -0.055, False),  # 26: Lid perimeter channel outer wall
        (0.966, -0.055, False),  # 27: Lid perimeter channel bottom
        (0.982, -0.075, False),  # 28: Lid perimeter channel inner wall
        (0.988, -0.075, False),  # 29: Raised lid pad outer edge
        (0.992, -0.120, False),  # 30: Lid plateau slope
        (0.992, -0.450, True),   # 31: Lid central top surface (closed cap)
    ]

    layer_rings = []
    for layer_idx, (z, offset, is_cap) in enumerate(layers_spec):
        ring = []
        mat_idx = 0 if layer_idx <= 24 else 1

        for i in range(N_verts):
            pt = base_coords[i] + offset * base_normals[i]
            v = bm.verts.new((pt.x, pt.y, z))
            ring.append(v)

        layer_rings.append((ring, mat_idx, is_cap))

    # Bridge adjacent rings to form the body and lid mesh
    for k in range(len(layer_rings) - 1):
        ring_curr, mat_curr, _ = layer_rings[k]
        ring_next, mat_next, _ = layer_rings[k + 1]

        face_mat = mat_next if k >= 24 else mat_curr

        for i in range(N_verts):
            i_next = (i + 1) % N_verts
            v1, v2 = ring_curr[i], ring_curr[i_next]
            v3, v4 = ring_next[i_next], ring_next[i]

            f = bm.faces.new((v1, v2, v3, v4))
            f.material_index = face_mat
            f.smooth = True

    # Fill bottom and top center caps
    ring_0, mat_0, cap_0 = layer_rings[0]
    if cap_0:
        f_bot = bm.faces.new(list(reversed(ring_0)))
        f_bot.material_index = mat_0
        f_bot.smooth = True

    ring_last, mat_last, cap_last = layer_rings[-1]
    if cap_last:
        f_top = bm.faces.new(ring_last)
        f_top.material_index = mat_last
        f_top.smooth = True

    # Add lid surface details (concentric ring & ring pull tab)
    add_concentric_lid_ring(bm, center_z=0.992, mat_idx=1)
    add_pull_tab(bm, pivot=Vector((0.0, -0.08, 0.992)), mat_idx=2)

    # Shift all vertices so the model center is exactly at (0, 0, 0)
    z_center = 1.045 / 2.0
    for v in bm.verts:
        v.co.z -= z_center

    # Recalculate face normals for clean shading
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)

    # Mesh creation & object setup
    mesh = bpy.data.meshes.new("Square_Tin_Can_Mesh")
    bm.to_mesh(mesh)
    bm.free()

    can_obj = bpy.data.objects.new("Square_Tin_Can", mesh)
    bpy.context.collection.objects.link(can_obj)
    bpy.context.view_layer.objects.active = can_obj
    can_obj.select_set(True)

    # Materials creation
    # 1. Warm Brown Metallic Exterior
    mat_body = bpy.data.materials.new(name="Warm_Brown_Metallic")
    bsdf_body = mat_body.node_tree.nodes.get("Principled BSDF")
    if bsdf_body:
        bsdf_body.inputs["Base Color"].default_value = (0.38, 0.18, 0.07, 1.0)
        bsdf_body.inputs["Metallic"].default_value = 0.88
        bsdf_body.inputs["Roughness"].default_value = 0.26

    # 2. Recessed Dark Lid Metallic
    mat_lid = bpy.data.materials.new(name="Dark_Lid_Metallic")
    bsdf_lid = mat_lid.node_tree.nodes.get("Principled BSDF")
    if bsdf_lid:
        bsdf_lid.inputs["Base Color"].default_value = (0.07, 0.07, 0.08, 1.0)
        bsdf_lid.inputs["Metallic"].default_value = 0.92
        bsdf_lid.inputs["Roughness"].default_value = 0.32

    # 3. Pull Tab Metal
    mat_tab = bpy.data.materials.new(name="Pull_Tab_Metallic")
    bsdf_tab = mat_tab.node_tree.nodes.get("Principled BSDF")
    if bsdf_tab:
        bsdf_tab.inputs["Base Color"].default_value = (0.55, 0.52, 0.48, 1.0)
        bsdf_tab.inputs["Metallic"].default_value = 0.95
        bsdf_tab.inputs["Roughness"].default_value = 0.20

    can_obj.data.materials.append(mat_body)
    can_obj.data.materials.append(mat_lid)
    can_obj.data.materials.append(mat_tab)

    # Subtle Bevel modifier for crisp mechanical edge highlights
    bevel_mod = can_obj.modifiers.new(name="Bevel", type='BEVEL')
    bevel_mod.width = 0.0015
    bevel_mod.segments = 2
    bevel_mod.limit_method = 'ANGLE'
    bevel_mod.angle_limit = math.radians(35.0)

create_square_tin_can()
