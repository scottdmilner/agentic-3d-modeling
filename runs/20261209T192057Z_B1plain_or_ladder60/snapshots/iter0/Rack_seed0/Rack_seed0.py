import math
import bmesh
import bpy
from mathutils import Matrix, Vector

# Clear existing scene
bpy.ops.object.select_all(action="SELECT")
bpy.ops.object.delete(confirm=False)

for block in bpy.data.meshes:
    if block.users == 0:
        bpy.data.meshes.remove(block)
for block in bpy.data.materials:
    if block.users == 0:
        bpy.data.materials.remove(block)


def setup_materials():
    mats = {}

    # Dark Steel (Uprights & Frame Struts)
    mat_dark = bpy.data.materials.new(name="DarkSteel")
    mat_dark.use_nodes = True
    bsdf = mat_dark.node_tree.nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs["Base Color"].default_value = (0.10, 0.11, 0.13, 1.0)
        bsdf.inputs["Metallic"].default_value = 0.85
        bsdf.inputs["Roughness"].default_value = 0.35
    mats["DarkSteel"] = mat_dark

    # Industrial Orange (Load Beams)
    mat_beam = bpy.data.materials.new(name="RackOrange")
    mat_beam.use_nodes = True
    bsdf = mat_beam.node_tree.nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs["Base Color"].default_value = (0.85, 0.22, 0.03, 1.0)
        bsdf.inputs["Metallic"].default_value = 0.25
        bsdf.inputs["Roughness"].default_value = 0.35
    mats["RackOrange"] = mat_beam

    # Galvanized Steel (Wire Decking & Fasteners)
    mat_galv = bpy.data.materials.new(name="GalvanizedSteel")
    mat_galv.use_nodes = True
    bsdf = mat_galv.node_tree.nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs["Base Color"].default_value = (0.55, 0.58, 0.62, 1.0)
        bsdf.inputs["Metallic"].default_value = 0.90
        bsdf.inputs["Roughness"].default_value = 0.25
    mats["GalvanizedSteel"] = mat_galv

    # Safety Yellow (Column Guards)
    mat_yellow = bpy.data.materials.new(name="SafetyYellow")
    mat_yellow.use_nodes = True
    bsdf = mat_yellow.node_tree.nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs["Base Color"].default_value = (0.95, 0.65, 0.02, 1.0)
        bsdf.inputs["Metallic"].default_value = 0.10
        bsdf.inputs["Roughness"].default_value = 0.40
    mats["SafetyYellow"] = mat_yellow

    return mats


def create_bolt_head_bmesh(bm, location, radius=0.008, head_h=0.007, washer_r=0.012, washer_h=0.002):
    # Washer
    v_w_bot, v_w_top = [], []
    segments = 8
    for i in range(segments):
        ang = 2 * math.pi * i / segments
        ca, sa = math.cos(ang), math.sin(ang)
        v_w_bot.append(bm.verts.new(location + Vector((washer_r * ca, washer_r * sa, 0))))
        v_w_top.append(bm.verts.new(location + Vector((washer_r * ca, washer_r * sa, washer_h))))
    bm.faces.new(v_w_bot)
    bm.faces.new(v_w_top[::-1])
    for i in range(segments):
        ni = (i + 1) % segments
        bm.faces.new([v_w_bot[i], v_w_bot[ni], v_w_top[ni], v_w_top[i]])

    # Hex Head
    v_h_bot, v_h_top = [], []
    for i in range(6):
        ang = 2 * math.pi * i / 6
        ca, sa = math.cos(ang), math.sin(ang)
        v_h_bot.append(bm.verts.new(location + Vector((radius * ca, radius * sa, washer_h))))
        v_h_top.append(bm.verts.new(location + Vector((radius * ca, radius * sa, washer_h + head_h))))
    bm.faces.new(v_h_top[::-1])
    for i in range(6):
        ni = (i + 1) % 6
        bm.faces.new([v_h_bot[i], v_h_bot[ni], v_h_top[ni], v_h_top[i]])


def add_c_channel_strut(bm, p1, p2, width=0.035, depth=0.02, thick=0.002):
    v = p2 - p1
    length = v.length
    if length < 1e-4:
        return

    z_axis = v.normalized()
    if abs(z_axis.x) < 0.9 and abs(z_axis.y) < 0.9:
        x_axis = Vector((0, 0, 1)).cross(z_axis).normalized()
    else:
        x_axis = Vector((1, 0, 0)).cross(z_axis).normalized()
    y_axis = z_axis.cross(x_axis).normalized()

    rot_mat = Matrix([
        [x_axis.x, y_axis.x, z_axis.x],
        [x_axis.y, y_axis.y, z_axis.y],
        [x_axis.z, y_axis.z, z_axis.z]
    ])

    w2 = width / 2.0
    profile_outer = [(-w2, depth), (-w2, 0), (w2, 0), (w2, depth)]
    profile_inner = [(w2 - thick, depth), (w2 - thick, thick), (-w2 + thick, thick), (-w2 + thick, depth)]
    profile = profile_outer + profile_inner

    v_start, v_end = [], []
    for px, py in profile:
        v_start.append(bm.verts.new(p1 + rot_mat @ Vector((px, py, 0))))
        v_end.append(bm.verts.new(p1 + rot_mat @ Vector((px, py, length))))

    n_pts = len(profile)
    for i in range(n_pts):
        ni = (i + 1) % n_pts
        bm.faces.new([v_start[i], v_start[ni], v_end[ni], v_end[i]])
    bm.faces.new(v_start[::-1])
    bm.faces.new(v_end)


def build_master_upright_post(height=4.2, mat=None):
    w_half = 0.040
    d = 0.075
    lip = 0.020

    profile_pts = [
        (-w_half + lip, d),
        (-w_half, d),
        (-w_half, 0),
        (w_half, 0),
        (w_half, d),
        (w_half - lip, d)
    ]

    bm = bmesh.new()
    v_bot = [bm.verts.new((x, y, 0)) for x, y in profile_pts]
    v_top = [bm.verts.new((x, y, height)) for x, y in profile_pts]

    for i in range(len(profile_pts) - 1):
        bm.faces.new([v_bot[i], v_bot[i + 1], v_top[i + 1], v_top[i]])

    mesh = bpy.data.meshes.new("MasterPostMesh")
    bm.to_mesh(mesh)
    bm.free()

    post_obj = bpy.data.objects.new("MasterPost", mesh)
    bpy.context.collection.objects.link(post_obj)

    sol = post_obj.modifiers.new(name="Solidify", type='SOLIDIFY')
    sol.thickness = 0.0035
    sol.offset = -1

    num_slots = int((height - 0.2) / 0.05)
    bm_cut = bmesh.new()
    slot_w, slot_h, depth = 0.012, 0.026, 0.04

    for i in range(num_slots):
        z = 0.12 + i * 0.05
        for x_off in [-0.020, 0.020]:
            hw, hh, hd = slot_w / 2, slot_h / 2, depth / 2
            v = [
                bm_cut.verts.new((x_off - hw, -hd, z - hh)),
                bm_cut.verts.new((x_off + hw, -hd, z - hh)),
                bm_cut.verts.new((x_off + hw, hd, z - hh)),
                bm_cut.verts.new((x_off - hw, hd, z - hh)),
                bm_cut.verts.new((x_off - hw, -hd, z + hh)),
                bm_cut.verts.new((x_off + hw, -hd, z + hh)),
                bm_cut.verts.new((x_off + hw, hd, z + hh)),
                bm_cut.verts.new((x_off - hw, hd, z + hh))
            ]
            bm_cut.faces.new([v[0], v[1], v[2], v[3]])
            bm_cut.faces.new([v[4], v[7], v[6], v[5]])
            bm_cut.faces.new([v[0], v[4], v[5], v[1]])
            bm_cut.faces.new([v[1], v[5], v[6], v[2]])
            bm_cut.faces.new([v[2], v[6], v[7], v[3]])
            bm_cut.faces.new([v[3], v[7], v[4], v[0]])

    cutter_mesh = bpy.data.meshes.new("CutterMesh")
    bm_cut.to_mesh(cutter_mesh)
    bm_cut.free()

    cutter_obj = bpy.data.objects.new("SlotCutter", cutter_mesh)
    bpy.context.collection.objects.link(cutter_obj)

    bool_mod = post_obj.modifiers.new(name="SlotCut", type='BOOLEAN')
    bool_mod.operand_type = 'OBJECT'
    bool_mod.object = cutter_obj
    bool_mod.operation = 'DIFFERENCE'

    bpy.context.view_layer.objects.active = post_obj
    post_obj.select_set(True)
    bpy.ops.object.convert(target='MESH')

    bpy.data.objects.remove(cutter_obj, do_unlink=True)
    bpy.data.meshes.remove(cutter_mesh, do_unlink=True)

    if mat:
        post_obj.data.materials.append(mat)

    return post_obj


def build_master_baseplate(mat_dark=None, mat_hardware=None):
    bm = bmesh.new()
    w, d, h = 0.14, 0.14, 0.01
    hw, hd = w / 2, d / 2

    v_plate = [
        bm.verts.new((-hw, -hd, 0)), bm.verts.new((hw, -hd, 0)),
        bm.verts.new((hw, hd, 0)), bm.verts.new((-hw, hd, 0)),
        bm.verts.new((-hw, -hd, h)), bm.verts.new((hw, -hd, h)),
        bm.verts.new((hw, hd, h)), bm.verts.new((-hw, hd, h))
    ]
    bm.faces.new([v_plate[0], v_plate[1], v_plate[2], v_plate[3]])
    bm.faces.new([v_plate[4], v_plate[7], v_plate[6], v_plate[5]])
    bm.faces.new([v_plate[0], v_plate[4], v_plate[5], v_plate[1]])
    bm.faces.new([v_plate[1], v_plate[5], v_plate[6], v_plate[2]])
    bm.faces.new([v_plate[2], v_plate[6], v_plate[7], v_plate[3]])
    bm.faces.new([v_plate[3], v_plate[7], v_plate[4], v_plate[0]])

    for bx, by in [(-0.05, -0.05), (0.05, -0.05), (0.05, 0.05), (-0.05, 0.05)]:
        create_bolt_head_bmesh(bm, location=Vector((bx, by, h)), radius=0.008, head_h=0.008, washer_r=0.012, washer_h=0.002)

    mesh = bpy.data.meshes.new("MasterBaseplateMesh")
    bm.to_mesh(mesh)
    bm.free()

    bp_obj = bpy.data.objects.new("MasterBaseplate", mesh)
    bpy.context.collection.objects.link(bp_obj)

    if mat_dark:
        bp_obj.data.materials.append(mat_dark)

    return bp_obj


def build_frame_truss_mesh(mat_dark=None, mat_galv=None):
    y_front = -0.51
    y_rear = 0.51
    bm = bmesh.new()

    z_levels = [0.10, 0.775, 1.45, 2.125, 2.80, 3.475, 4.15]

    add_c_channel_strut(bm, Vector((0, y_front, z_levels[0])), Vector((0, y_rear, z_levels[0])))
    add_c_channel_strut(bm, Vector((0, y_front, z_levels[-1])), Vector((0, y_rear, z_levels[-1])))

    for i in range(len(z_levels) - 1):
        z1, z2 = z_levels[i], z_levels[i + 1]
        p1 = Vector((0, y_front, z1)) if i % 2 == 0 else Vector((0, y_rear, z1))
        p2 = Vector((0, y_rear, z2)) if i % 2 == 0 else Vector((0, y_front, z2))

        add_c_channel_strut(bm, p1, p2)

        for node in [p1, p2]:
            g_hw, g_hd, g_hz = 0.01, 0.03, 0.03
            gp_v = [
                bm.verts.new((node.x - g_hw, node.y - g_hd, node.z - g_hz)),
                bm.verts.new((node.x + g_hw, node.y - g_hd, node.z - g_hz)),
                bm.verts.new((node.x + g_hw, node.y + g_hd, node.z - g_hz)),
                bm.verts.new((node.x - g_hw, node.y + g_hd, node.z - g_hz)),
                bm.verts.new((node.x - g_hw, node.y - g_hd, node.z + g_hz)),
                bm.verts.new((node.x + g_hw, node.y - g_hd, node.z + g_hz)),
                bm.verts.new((node.x + g_hw, node.y + g_hd, node.z + g_hz)),
                bm.verts.new((node.x - g_hw, node.y + g_hd, node.z + g_hz))
            ]
            bm.faces.new([gp_v[0], gp_v[1], gp_v[2], gp_v[3]])
            bm.faces.new([gp_v[4], gp_v[7], gp_v[6], gp_v[5]])
            bm.faces.new([gp_v[0], gp_v[4], gp_v[5], gp_v[1]])
            bm.faces.new([gp_v[1], gp_v[5], gp_v[6], gp_v[2]])
            bm.faces.new([gp_v[2], gp_v[6], gp_v[7], gp_v[3]])
            bm.faces.new([gp_v[3], gp_v[7], gp_v[4], gp_v[0]])

            create_bolt_head_bmesh(bm, location=node + Vector((0.01, 0, 0)), radius=0.006, head_h=0.005)

    mesh = bpy.data.meshes.new("MasterTrussMesh")
    bm.to_mesh(mesh)
    bm.free()

    truss_obj = bpy.data.objects.new("MasterTruss", mesh)
    bpy.context.collection.objects.link(truss_obj)

    if mat_dark:
        truss_obj.data.materials.append(mat_dark)

    return truss_obj


def build_master_load_beam(span=2.62, mat_beam=None, mat_galv=None):
    bm = bmesh.new()

    profile = [
        (0.000, 0.000), (0.000, 0.100),
        (0.025, 0.100), (0.025, 0.080),
        (0.045, 0.080), (0.045, 0.000)
    ]

    v_start = [bm.verts.new((0, y, z)) for y, z in profile]
    v_end = [bm.verts.new((span, y, z)) for y, z in profile]

    n = len(profile)
    for i in range(n):
        ni = (i + 1) % n
        bm.faces.new([v_start[i], v_start[ni], v_end[ni], v_end[i]])
    bm.faces.new(v_start[::-1])
    bm.faces.new(v_end)

    for x_pos in [0, span]:
        bx, by_start, bz_start = x_pos, -0.015, -0.02
        bw = 0.015 if x_pos == 0 else -0.015
        bd, bh = 0.075, 0.14

        v_b = [
            bm.verts.new((bx, by_start, bz_start)),
            bm.verts.new((bx + bw, by_start, bz_start)),
            bm.verts.new((bx + bw, by_start + bd, bz_start)),
            bm.verts.new((bx, by_start + bd, bz_start)),
            bm.verts.new((bx, by_start, bz_start + bh)),
            bm.verts.new((bx + bw, by_start, bz_start + bh)),
            bm.verts.new((bx + bw, by_start + bd, bz_start + bh)),
            bm.verts.new((bx, by_start + bd, bz_start + bh))
        ]
        bm.faces.new([v_b[0], v_b[1], v_b[2], v_b[3]])
        bm.faces.new([v_b[4], v_b[7], v_b[6], v_b[5]])
        bm.faces.new([v_b[0], v_b[4], v_b[5], v_b[1]])
        bm.faces.new([v_b[1], v_b[5], v_b[6], v_b[2]])
        bm.faces.new([v_b[2], v_b[6], v_b[7], v_b[3]])
        bm.faces.new([v_b[3], v_b[7], v_b[4], v_b[0]])

        for z_hook in [0.01, 0.05, 0.09]:
            create_bolt_head_bmesh(bm, location=Vector((x_pos, by_start - 0.002, bz_start + z_hook)), radius=0.007, head_h=0.006)

    mesh = bpy.data.meshes.new("MasterBeamMesh")
    bm.to_mesh(mesh)
    bm.free()

    beam_obj = bpy.data.objects.new("MasterBeam", mesh)
    bpy.context.collection.objects.link(beam_obj)

    if mat_beam:
        beam_obj.data.materials.append(mat_beam)

    return beam_obj


def build_master_wire_deck(width=1.28, depth=1.06, mat_galv=None):
    bm = bmesh.new()

    ch_x_pos = [0.10, width / 2.0, width - 0.10]
    ch_w, ch_h, ch_t = 0.035, 0.020, 0.002

    for cx in ch_x_pos:
        p_out = [(cx - ch_w / 2, 0), (cx - ch_w / 2, -ch_h), (cx + ch_w / 2, -ch_h), (cx + ch_w / 2, 0)]
        p_in = [(cx + ch_w / 2 - ch_t, 0), (cx + ch_w / 2 - ch_t, -ch_h + ch_t), (cx - ch_w / 2 + ch_t, -ch_h + ch_t), (cx - ch_w / 2 + ch_t, 0)]
        profile = p_out + p_in
        v_0 = [bm.verts.new((px, 0, pz)) for px, pz in profile]
        v_d = [bm.verts.new((px, depth, pz)) for px, pz in profile]

        np = len(profile)
        for i in range(np):
            npi = (i + 1) % np
            bm.faces.new([v_0[i], v_0[npi], v_d[npi], v_d[i]])
        bm.faces.new(v_0[::-1])
        bm.faces.new(v_d)

    def add_thin_wire(bm, p1, p2, radius=0.0025):
        v = p2 - p1
        L = v.length
        if L < 1e-4:
            return
        z_ax = v.normalized()
        if abs(z_ax.x) < 0.9 and abs(z_ax.y) < 0.9:
            x_ax = Vector((0, 0, 1)).cross(z_ax).normalized()
        else:
            x_ax = Vector((1, 0, 0)).cross(z_ax).normalized()
        y_ax = z_ax.cross(x_ax).normalized()

        rot = Matrix([
            [x_ax.x, y_ax.x, z_ax.x],
            [x_ax.y, y_ax.y, z_ax.y],
            [x_ax.z, y_ax.z, z_ax.z]
        ])

        r = radius
        square_profile = [(-r, -r), (r, -r), (r, r), (-r, r)]
        v1 = [bm.verts.new(p1 + rot @ Vector((px, py, 0))) for px, py in square_profile]
        v2 = [bm.verts.new(p1 + rot @ Vector((px, py, L))) for px, py in square_profile]

        for i in range(4):
            ni = (i + 1) % 4
            bm.faces.new([v1[i], v1[ni], v2[ni], v2[i]])
        bm.faces.new(v1[::-1])
        bm.faces.new(v2)

    num_trans = 14
    dx_trans = width / (num_trans - 1)
    for i in range(num_trans):
        wx = i * dx_trans
        add_thin_wire(bm, Vector((wx, 0, 0)), Vector((wx, depth, 0)))
        add_thin_wire(bm, Vector((wx, 0, 0)), Vector((wx, -0.02, -0.03)))
        add_thin_wire(bm, Vector((wx, depth, 0)), Vector((wx, depth + 0.02, -0.03)))

    num_long = 10
    dy_long = depth / (num_long - 1)
    wire_z = 0.005
    for i in range(num_long):
        wy = i * dy_long
        add_thin_wire(bm, Vector((0, wy, wire_z)), Vector((width, wy, wire_z)))

    mesh = bpy.data.meshes.new("MasterDeckMesh")
    bm.to_mesh(mesh)
    bm.free()

    deck_obj = bpy.data.objects.new("MasterDeck", mesh)
    bpy.context.collection.objects.link(deck_obj)

    if mat_galv:
        deck_obj.data.materials.append(mat_galv)

    return deck_obj


def build_master_column_guard(mat_yellow=None):
    bm = bmesh.new()
    w_base, h_guard = 0.22, 0.40

    v_b = [
        bm.verts.new((-w_base / 2, -w_base / 2, 0)),
        bm.verts.new((w_base / 2, -w_base / 2, 0)),
        bm.verts.new((w_base / 2, w_base / 2, 0)),
        bm.verts.new((-w_base / 2, w_base / 2, 0)),
        bm.verts.new((-w_base / 2, -w_base / 2, 0.01)),
        bm.verts.new((w_base / 2, -w_base / 2, 0.01)),
        bm.verts.new((w_base / 2, w_base / 2, 0.01)),
        bm.verts.new((-w_base / 2, w_base / 2, 0.01))
    ]
    bm.faces.new([v_b[0], v_b[1], v_b[2], v_b[3]])
    bm.faces.new([v_b[4], v_b[7], v_b[6], v_b[5]])
    bm.faces.new([v_b[0], v_b[4], v_b[5], v_b[1]])
    bm.faces.new([v_b[1], v_b[5], v_b[6], v_b[2]])
    bm.faces.new([v_b[2], v_b[6], v_b[7], v_b[3]])
    bm.faces.new([v_b[3], v_b[7], v_b[4], v_b[0]])

    thick = 0.008
    ou_w, ou_d = 0.13, 0.13
    p_outer = [(-ou_w, ou_d), (-ou_w, -ou_d), (ou_w, -ou_d), (ou_w, ou_d)]
    p_inner = [(ou_w - thick, ou_d), (ou_w - thick, -ou_d + thick), (-ou_w + thick, -ou_d + thick), (-ou_w + thick, ou_d)]
    profile = p_outer + p_inner

    v_g0 = [bm.verts.new((px, py, 0.01)) for px, py in profile]
    v_gh = [bm.verts.new((px, py, h_guard)) for px, py in profile]

    np = len(profile)
    for i in range(np):
        npi = (i + 1) % np
        bm.faces.new([v_g0[i], v_g0[npi], v_gh[npi], v_gh[i]])
    bm.faces.new(v_g0[::-1])
    bm.faces.new(v_gh)

    for bx, by in [(-0.08, -0.08), (0.08, -0.08), (0.08, 0.08), (-0.08, 0.08)]:
        create_bolt_head_bmesh(bm, location=Vector((bx, by, 0.01)), radius=0.009, head_h=0.008, washer_r=0.014)

    mesh = bpy.data.meshes.new("MasterGuardMesh")
    bm.to_mesh(mesh)
    bm.free()

    guard_obj = bpy.data.objects.new("MasterGuard", mesh)
    bpy.context.collection.objects.link(guard_obj)

    if mat_yellow:
        guard_obj.data.materials.append(mat_yellow)

    return guard_obj


# Initialize Materials
mats = setup_materials()

# Build Master Templates
master_post = build_master_upright_post(height=4.2, mat=mats["DarkSteel"])
master_bp = build_master_baseplate(mat_dark=mats["DarkSteel"], mat_hardware=mats["GalvanizedSteel"])
master_truss = build_frame_truss_mesh(mat_dark=mats["DarkSteel"], mat_galv=mats["GalvanizedSteel"])
master_beam = build_master_load_beam(span=2.62, mat_beam=mats["RackOrange"], mat_galv=mats["GalvanizedSteel"])
master_deck = build_master_wire_deck(width=1.28, depth=1.06, mat_galv=mats["GalvanizedSteel"])
master_guard = build_master_column_guard(mat_yellow=mats["SafetyYellow"])

# Instantiate Upright Frames
frame_x_positions = [-2.7, 0.0, 2.7]

for i, fx in enumerate(frame_x_positions):
    # Front Post
    p_front = bpy.data.objects.new(f"Post_F_{i}", master_post.data)
    p_front.location = (fx, -0.55, 0)
    bpy.context.collection.objects.link(p_front)

    # Rear Post
    p_rear = bpy.data.objects.new(f"Post_R_{i}", master_post.data)
    p_rear.location = (fx, 0.55, 0)
    p_rear.rotation_euler = (0, 0, math.pi)
    bpy.context.collection.objects.link(p_rear)

    # Baseplates
    bp_front = bpy.data.objects.new(f"Baseplate_F_{i}", master_bp.data)
    bp_front.location = (fx, -0.55, 0)
    bpy.context.collection.objects.link(bp_front)

    bp_rear = bpy.data.objects.new(f"Baseplate_R_{i}", master_bp.data)
    bp_rear.location = (fx, 0.55, 0)
    bpy.context.collection.objects.link(bp_rear)

    # Frame Trussing
    truss = bpy.data.objects.new(f"Truss_{i}", master_truss.data)
    truss.location = (fx, 0, 0)
    bpy.context.collection.objects.link(truss)

    # Column Protector Guard (Front)
    guard = bpy.data.objects.new(f"Guard_{i}", master_guard.data)
    guard.location = (fx, -0.55, 0)
    bpy.context.collection.objects.link(guard)


# Instantiate Beams & Decking (2 Bays, 4 Levels)
bay_spans = [(-2.66, -0.04), (0.04, 2.66)]
beam_z_levels = [0.35, 1.55, 2.75, 3.95]

for bay_idx, (x_start, x_end) in enumerate(bay_spans):
    for lvl_idx, bz in enumerate(beam_z_levels):
        # Front Beam
        bm_front = bpy.data.objects.new(f"Beam_F_Bay{bay_idx}_Lvl{lvl_idx}", master_beam.data)
        bm_front.location = (x_start, -0.55, bz)
        bpy.context.collection.objects.link(bm_front)

        # Rear Beam
        bm_rear = bpy.data.objects.new(f"Beam_R_Bay{bay_idx}_Lvl{lvl_idx}", master_beam.data)
        bm_rear.location = (x_end, 0.55, bz)
        bm_rear.rotation_euler = (0, 0, math.pi)
        bpy.context.collection.objects.link(bm_rear)

        # Wire Decking Panels
        deck1 = bpy.data.objects.new(f"Deck1_Bay{bay_idx}_Lvl{lvl_idx}", master_deck.data)
        deck1.location = (x_start + 0.02, -0.53, bz + 0.08)
        bpy.context.collection.objects.link(deck1)

        deck2 = bpy.data.objects.new(f"Deck2_Bay{bay_idx}_Lvl{lvl_idx}", master_deck.data)
        deck2.location = (x_start + 1.32, -0.53, bz + 0.08)
        bpy.context.collection.objects.link(deck2)

# Unlink unpositioned template objects
bpy.context.collection.objects.unlink(master_post)
bpy.context.collection.objects.unlink(master_bp)
bpy.context.collection.objects.unlink(master_truss)
bpy.context.collection.objects.unlink(master_beam)
bpy.context.collection.objects.unlink(master_deck)
bpy.context.collection.objects.unlink(master_guard)
