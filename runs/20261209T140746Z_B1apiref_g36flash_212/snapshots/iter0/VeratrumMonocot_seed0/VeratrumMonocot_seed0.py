import math
import random
import bmesh
import bpy
from mathutils import Matrix, Quaternion, Vector

# -----------------------------------------------------------------------------
# 1. SCENE CLEANUP
# -----------------------------------------------------------------------------
for obj in list(bpy.data.objects):
    bpy.data.objects.remove(obj, do_unlink=True)
for mesh in list(bpy.data.meshes):
    bpy.data.meshes.remove(mesh, do_unlink=True)
for mat in list(bpy.data.materials):
    bpy.data.materials.remove(mat, do_unlink=True)

if bpy.context.scene.cursor:
    bpy.context.scene.cursor.location = (0, 0, 0)

random.seed(101)


# -----------------------------------------------------------------------------
# 2. MATERIALS SETUP (Muted Green Tones)
# -----------------------------------------------------------------------------
mat_leaf = bpy.data.materials.new(name="Veratrum_Foliage")
bsdf_leaf = mat_leaf.node_tree.nodes.get("Principled BSDF")
if bsdf_leaf:
    bsdf_leaf.inputs["Base Color"].default_value = (0.17, 0.26, 0.15, 1.0)
    bsdf_leaf.inputs["Roughness"].default_value = 0.38

mat_floret = bpy.data.materials.new(name="Veratrum_Floret")
bsdf_floret = mat_floret.node_tree.nodes.get("Principled BSDF")
if bsdf_floret:
    bsdf_floret.inputs["Base Color"].default_value = (0.36, 0.42, 0.24, 1.0)
    bsdf_floret.inputs["Roughness"].default_value = 0.48


# -----------------------------------------------------------------------------
# 3. PROCEDURAL LEAF GENERATOR (Plicate / Ribbed Elliptical Leaf)
# -----------------------------------------------------------------------------
def create_leaf_bmesh(
    length=1.1,
    max_width=0.38,
    num_ribs=9,
    rib_depth=0.022,
    tilt_angle=math.radians(50),
    droop_angle=math.radians(25),
    twist=0.0,
    u_res=20,
    v_res=12,
    stem_radius=0.04,
):
    bm = bmesh.new()
    grid_verts = []
    spine_pts = []
    curr_y = 0.0
    curr_z = 0.0
    du = 1.0 / u_res

    # Pre-calculate central spine curvature
    for i in range(u_res + 1):
        u = i / u_res
        local_tilt = (
            tilt_angle * (0.25 + 0.75 * (u**0.5)) + droop_angle * (u**1.7)
        )
        ds = length * du
        dy = ds * math.sin(local_tilt)
        dz = ds * math.cos(local_tilt)
        spine_pts.append((curr_y, curr_z, local_tilt))
        curr_y += dy
        curr_z += dz

    # Generate leaf surface grid
    for i in range(u_res + 1):
        u = i / u_res
        sp_y, sp_z, tilt = spine_pts[i]

        if u < 0.15:
            w_factor = math.sin((u / 0.15) * (math.pi / 2.0)) * 0.4 + 0.2
        else:
            u_rel = (u - 0.15) / 0.85
            w_factor = math.sin(math.pi * (u_rel**0.55)) * (
                1.0 - 0.85 * (u_rel**2)
            )
            w_factor = max(0.01, w_factor)

        half_w = max_width * 0.5 * w_factor
        row = []

        for j in range(v_res + 1):
            v = (j / v_res) * 2.0 - 1.0  # Normalized width (-1 to 1)
            edge_fade = max(0.0, 1.0 - abs(v) ** 1.8)

            # Plicate corrugated longitudinal ribs
            rib_offset = (
                math.cos(v * num_ribs * math.pi)
                * rib_depth
                * edge_fade
                * w_factor
            )
            midrib_offset = -rib_depth * 0.7 * (1.0 - abs(v)) * edge_fade

            z_local = rib_offset + midrib_offset
            x_local = v * half_w

            # Base sheath wrapping around central vertical axis
            if u < 0.25:
                sheath_blend = max(0.0, 1.0 - (u / 0.25))
                phi = v * math.pi * 0.5
                x_sheath = stem_radius * math.sin(phi) * 1.4
                y_sheath = -stem_radius * (1.0 - math.cos(phi)) * 0.8
                x_local = x_local * (1.0 - sheath_blend) + x_sheath * sheath_blend
                sp_y_eff = sp_y + y_sheath * sheath_blend
            else:
                sp_y_eff = sp_y

            # Rotate local cross-section by spine tilt angle
            y_rot = sp_y_eff + z_local * math.cos(tilt)
            z_rot = sp_z - z_local * math.sin(tilt)

            if twist != 0.0:
                angle_tw = twist * u * v
                x_rot = x_local * math.cos(angle_tw) - z_rot * math.sin(angle_tw)
            else:
                x_rot = x_local

            v_obj = bm.verts.new((x_rot, y_rot, z_rot))
            row.append(v_obj)

        grid_verts.append(row)

    # Build faces
    for i in range(u_res):
        for j in range(v_res):
            v0 = grid_verts[i][j]
            v1 = grid_verts[i][j + 1]
            v2 = grid_verts[i + 1][j + 1]
            v3 = grid_verts[i + 1][j]
            bm.faces.new((v0, v1, v2, v3))

    bm.verts.ensure_lookup_table()
    bm.faces.ensure_lookup_table()

    # Solidify geometry for leaf thickness using correct 'geom' argument
    bmesh.ops.solidify(bm, geom=bm.faces[:], thickness=0.003)

    return bm


# -----------------------------------------------------------------------------
# 4. PROCEDURAL FLORET GENERATOR (6-Petal Star Flower)
# -----------------------------------------------------------------------------
def create_floret_bmesh():
    bm = bmesh.new()

    # Pedicel (flower stalklet)
    ped_len = 0.016
    ped_rad = 0.0008
    ped_seg = 4
    ped_rings = []
    for i in range(ped_seg + 1):
        t = i / ped_seg
        z = t * ped_len
        y = (t**2) * 0.002
        ring = []
        for s in range(6):
            ang = s * math.pi / 3.0
            v = bm.verts.new(
                (ped_rad * math.cos(ang), y + ped_rad * math.sin(ang), z)
            )
            ring.append(v)
        ped_rings.append(ring)

    for i in range(ped_seg):
        for s in range(6):
            s_next = (s + 1) % 6
            bm.faces.new(
                (
                    ped_rings[i][s],
                    ped_rings[i][s_next],
                    ped_rings[i + 1][s_next],
                    ped_rings[i + 1][s],
                )
            )

    floret_center = Vector((0, (1.0**2) * 0.002, ped_len))

    # 6 Star Tepals / Petals
    num_tepals = 6
    tepal_len = 0.0065
    tepal_w = 0.0022
    for k in range(num_tepals):
        angle = k * (2.0 * math.pi / num_tepals)
        rot = Quaternion((0, 0, 1), angle)
        t_verts = []

        for i_t in range(4):
            ut = i_t / 3.0
            w_factor = math.sin(math.pi * (ut**0.7))
            length_pos = ut * tepal_len
            z_pos = (ut**1.5) * 0.002
            w = tepal_w * w_factor

            v_left = rot @ Vector((-w * 0.5, length_pos, z_pos)) + floret_center
            v_right = rot @ Vector((w * 0.5, length_pos, z_pos)) + floret_center

            v_l_bm = bm.verts.new(v_left)
            v_r_bm = bm.verts.new(v_right)
            t_verts.append((v_l_bm, v_r_bm))

        for i_t in range(3):
            bm.faces.new(
                (
                    t_verts[i_t][0],
                    t_verts[i_t][1],
                    t_verts[i_t + 1][1],
                    t_verts[i_t + 1][0],
                )
            )

    # Central Ovary Cone
    ovary_h = 0.0022
    ovary_r = 0.0011
    ov_ring = []
    ov_top = bm.verts.new(floret_center + Vector((0, 0, ovary_h)))
    for s in range(6):
        ang = s * math.pi / 3.0
        v = bm.verts.new(
            floret_center
            + Vector((ovary_r * math.cos(ang), ovary_r * math.sin(ang), 0.0004))
        )
        ov_ring.append(v)
    for s in range(6):
        s_n = (s + 1) % 6
        bm.faces.new((ov_ring[s], ov_ring[s_n], ov_top))

    # 6 Stamens with Anther Tips
    stamen_h = 0.0035
    for k in range(6):
        angle = k * (2.0 * math.pi / 6.0) + math.pi / 6.0
        rad = 0.0009
        st_base = floret_center + Vector(
            (rad * math.cos(angle), rad * math.sin(angle), 0.0008)
        )
        st_tip = (
            floret_center
            + Vector((rad * 1.7 * math.cos(angle), rad * 1.7 * math.sin(angle), stamen_h))
        )
        v1 = bm.verts.new(st_base)
        v2 = bm.verts.new(st_tip)
        anther_sz = 0.0005
        v_a1 = bm.verts.new(st_tip + Vector((-anther_sz, 0, 0)))
        v_a2 = bm.verts.new(st_tip + Vector((anther_sz, 0, 0)))
        v_a3 = bm.verts.new(st_tip + Vector((0, 0, anther_sz)))
        bm.faces.new((v1, v_a1, v2))
        bm.faces.new((v1, v2, v_a2))
        bm.faces.new((v_a1, v_a3, v_a2))

    bm.verts.ensure_lookup_table()
    bm.faces.ensure_lookup_table()
    bmesh.ops.solidify(bm, geom=bm.faces[:], thickness=0.00025)
    return bm


# -----------------------------------------------------------------------------
# 5. MAIN PLANT ASSEMBLY
# -----------------------------------------------------------------------------
main_bm = bmesh.new()

# --- Central Flower Stalk (Scape) ---
stem_height = 1.82
stem_r_base = 0.038
stem_r_top = 0.005
curve_amount = 0.12
stem_segments = 36
stem_sides = 14

stem_rings = []
for i in range(stem_segments + 1):
    t = i / stem_segments
    z = t * stem_height

    # Arching curve extending outward and upward
    y_off = curve_amount * (math.sin(t * math.pi * 0.75) * 0.65 + (t**2) * 0.35)
    x_off = math.sin(t * math.pi * 1.5) * 0.012 * t
    r = stem_r_base * (1.0 - t * 0.82) + stem_r_top * t

    dt = 0.001
    t2 = min(1.0, t + dt)
    z2 = t2 * stem_height
    y_off2 = curve_amount * (
        math.sin(t2 * math.pi * 0.75) * 0.65 + (t2**2) * 0.35
    )
    x_off2 = math.sin(t2 * math.pi * 1.5) * 0.012 * t2

    tangent = Vector((x_off2 - x_off, y_off2 - y_off, z2 - z)).normalized()
    ref = Vector((1, 0, 0)) if abs(tangent.z) > 0.99 else Vector((0, 0, 1))
    right = tangent.cross(ref).normalized()
    forward = right.cross(tangent).normalized()

    center = Vector((x_off, y_off, z))
    ring_verts = []
    for s in range(stem_sides):
        ang = (s / stem_sides) * 2.0 * math.pi
        pt = (
            center
            + right * (math.cos(ang) * r)
            + forward * (math.sin(ang) * r)
        )
        v = main_bm.verts.new(pt)
        ring_verts.append(v)
    stem_rings.append(ring_verts)

for i in range(stem_segments):
    for s in range(stem_sides):
        s_next = (s + 1) % stem_sides
        main_bm.faces.new(
            (
                stem_rings[i][s],
                stem_rings[i][s_next],
                stem_rings[i + 1][s_next],
                stem_rings[i + 1][s],
            )
        )

main_bm.faces.new(stem_rings[0])
main_bm.faces.new(list(reversed(stem_rings[-1])))


# --- Leaf Rosette Layers ---
leaf_layers = [
    # Bottom outer broad leaves
    {
        "count": 6,
        "len": 1.15,
        "width": 0.44,
        "tilt": 62,
        "droop": 30,
        "z_min": 0.02,
        "z_max": 0.10,
        "stem_r": 0.045,
        "ribs": 11,
    },
    # Mid rosette leaves
    {
        "count": 5,
        "len": 0.96,
        "width": 0.37,
        "tilt": 48,
        "droop": 24,
        "z_min": 0.12,
        "z_max": 0.25,
        "stem_r": 0.038,
        "ribs": 9,
    },
    # Upper rosette leaves
    {
        "count": 4,
        "len": 0.78,
        "width": 0.29,
        "tilt": 36,
        "droop": 18,
        "z_min": 0.28,
        "z_max": 0.42,
        "stem_r": 0.032,
        "ribs": 9,
    },
    # Stem-clasping sheath bracts
    {
        "count": 4,
        "len": 0.52,
        "width": 0.17,
        "tilt": 24,
        "droop": 12,
        "z_min": 0.48,
        "z_max": 0.85,
        "stem_r": 0.024,
        "ribs": 7,
    },
]

golden_angle = 137.50776 * (math.pi / 180.0)
current_angle = 0.0

for layer in leaf_layers:
    cnt = layer["count"]
    for i in range(cnt):
        current_angle += golden_angle + random.uniform(-0.08, 0.08)
        t_i = i / max(1, cnt - 1)
        base_z = layer["z_min"] + t_i * (layer["z_max"] - layer["z_min"])

        l_var = layer["len"] * random.uniform(0.93, 1.07)
        w_var = layer["width"] * random.uniform(0.93, 1.07)
        tilt_var = math.radians(layer["tilt"] + random.uniform(-3, 3))
        droop_var = math.radians(layer["droop"] + random.uniform(-3, 3))

        leaf_bm = create_leaf_bmesh(
            length=l_var,
            max_width=w_var,
            num_ribs=layer["ribs"],
            rib_depth=0.022 * (w_var / 0.35),
            tilt_angle=tilt_var,
            droop_angle=droop_var,
            twist=random.uniform(-0.12, 0.12),
            u_res=20,
            v_res=12,
            stem_radius=layer["stem_r"],
        )

        mat_rot = Matrix.Rotation(current_angle, 4, "Z")
        mat_trans = Matrix.Translation((0, 0, base_z))
        mat_final = mat_trans @ mat_rot

        bmesh.ops.transform(leaf_bm, matrix=mat_final, verts=leaf_bm.verts[:])

        vert_map = {}
        for v in leaf_bm.verts:
            vert_map[v] = main_bm.verts.new(v.co)
        for f in leaf_bm.faces:
            try:
                main_bm.faces.new([vert_map[fv] for fv in f.verts])
            except ValueError:
                pass

        leaf_bm.free()

# Set material index 0 for all foliage faces currently created
main_bm.verts.ensure_lookup_table()
main_bm.faces.ensure_lookup_table()
for f in main_bm.faces:
    f.material_index = 0


# --- Inflorescence Panicle & Clustered Florets ---
floret_template_bm = create_floret_bmesh()
f_verts = [v.co.copy() for v in floret_template_bm.verts]
f_faces = [[v.index for v in f.verts] for f in floret_template_bm.faces]
floret_template_bm.free()

panicle_start_z = 0.95
num_side_branches = 12

for b in range(num_side_branches):
    frac = b / float(num_side_branches)
    branch_z = panicle_start_z + frac * (stem_height - panicle_start_z - 0.25)
    azimuth = b * golden_angle + random.uniform(-0.1, 0.1)

    b_length = 0.32 * (1.0 - 0.65 * frac)
    b_tilt = math.radians(38 + 16 * (1.0 - frac))

    dir_x = math.cos(azimuth) * math.sin(b_tilt)
    dir_y = math.sin(azimuth) * math.sin(b_tilt)
    dir_z = math.cos(b_tilt)
    b_dir = Vector((dir_x, dir_y, dir_z)).normalized()

    b_segments = 10
    b_rings = []
    b_base_pos = Vector(
        (0.015 * math.cos(azimuth), 0.015 * math.sin(azimuth), branch_z)
    )

    pts = []
    for i in range(b_segments + 1):
        t = i / b_segments
        curve_up = (t**1.8) * 0.08 * (1.0 - 0.3 * frac)
        pos = b_base_pos + b_dir * (t * b_length) + Vector((0, 0, curve_up))
        pts.append(pos)

        r_br = 0.003 * (1.0 - 0.7 * t)
        ring = []
        for s in range(6):
            ang = s * math.pi / 3.0
            up_vec = Vector((0, 0, 1))
            side_v = b_dir.cross(up_vec).normalized()
            up_v = side_v.cross(b_dir).normalized()
            pt_ring = (
                pos
                + side_v * (r_br * math.cos(ang))
                + up_v * (r_br * math.sin(ang))
            )
            v = main_bm.verts.new(pt_ring)
            v.select = False
            ring.append(v)
        b_rings.append(ring)

    for i in range(b_segments):
        for s in range(6):
            s_n = (s + 1) % 6
            f_br = main_bm.faces.new(
                (
                    b_rings[i][s],
                    b_rings[i][s_n],
                    b_rings[i + 1][s_n],
                    b_rings[i + 1][s],
                )
            )
            f_br.material_index = 0

    # Attach florets along side branch
    floret_count = int(22 * (1.0 - 0.5 * frac))
    for f_i in range(floret_count):
        t_f = 0.12 + 0.86 * (f_i / float(floret_count))
        idx = t_f * b_segments
        i0 = int(idx)
        i1 = min(b_segments, i0 + 1)
        interp = idx - i0
        f_pos = pts[i0].lerp(pts[i1], interp)

        tangent = (
            (pts[i1] - pts[i0]).normalized()
            if i1 < b_segments
            else (pts[b_segments] - pts[b_segments - 1]).normalized()
        )

        floret_angle = f_i * golden_angle
        r_axis = tangent.cross(Vector((0, 0, 1)))
        if r_axis.length < 1e-4:
            r_axis = Vector((1, 0, 0))
        else:
            r_axis.normalize()
        u_axis = r_axis.cross(tangent).normalized()

        out_dir = (
            r_axis * math.cos(floret_angle) + u_axis * math.sin(floret_angle)
        ).normalized()
        floret_dir = (
            out_dir * 0.75 + tangent * 0.35 + Vector((0, 0, 0.2))
        ).normalized()

        scale = (1.0 - 0.4 * t_f) * random.uniform(0.85, 1.1)
        rot_q = Vector((0, 0, 1)).rotation_difference(floret_dir)
        mat_rot = rot_q.to_matrix().to_4x4()
        mat_scale = Matrix.Scale(scale, 4)
        mat_trans = Matrix.Translation(f_pos)
        mat_final = mat_trans @ mat_rot @ mat_scale

        new_v = [main_bm.verts.new(mat_final @ v_co) for v_co in f_verts]
        for face_indices in f_faces:
            try:
                nf = main_bm.faces.new([new_v[idx_v] for idx_v in face_indices])
                nf.material_index = 1
            except ValueError:
                pass

# Main central terminal raceme florets
main_floret_count = 55
for f_i in range(main_floret_count):
    t_f = f_i / float(main_floret_count)
    f_z = (panicle_start_z + 0.2) + t_f * (stem_height - panicle_start_z - 0.15)
    floret_angle = f_i * golden_angle
    out_dir = Vector(
        (math.cos(floret_angle), math.sin(floret_angle), 0.35 + 0.2 * t_f)
    ).normalized()
    f_pos = Vector(
        (0.007 * math.cos(floret_angle), 0.007 * math.sin(floret_angle), f_z)
    )

    scale = (1.0 - 0.45 * t_f) * random.uniform(0.85, 1.1)
    rot_q = Vector((0, 0, 1)).rotation_difference(out_dir)
    mat_rot = rot_q.to_matrix().to_4x4()
    mat_scale = Matrix.Scale(scale, 4)
    mat_trans = Matrix.Translation(f_pos)
    mat_final = mat_trans @ mat_rot @ mat_scale

    new_v = [main_bm.verts.new(mat_final @ v_co) for v_co in f_verts]
    for face_indices in f_faces:
        try:
            nf = main_bm.faces.new([new_v[idx_v] for idx_v in face_indices])
            nf.material_index = 1
        except ValueError:
            pass

# Set all faces smooth
for f in main_bm.faces:
    f.smooth = True


# -----------------------------------------------------------------------------
# 6. CONVERT BMESH TO OBJECT
# -----------------------------------------------------------------------------
plant_mesh = bpy.data.meshes.new("Veratrum_Plant_Mesh")
main_bm.to_mesh(plant_mesh)
main_bm.free()

plant_obj = bpy.data.objects.new("Veratrum_Plant", plant_mesh)
bpy.context.collection.objects.link(plant_obj)

# Append materials
plant_obj.data.materials.append(mat_leaf)
plant_obj.data.materials.append(mat_floret)

# Set active and selected
bpy.context.view_layer.objects.active = plant_obj
plant_obj.select_set(True)
