import bpy
import bmesh
import mathutils
import math
import random


def clear_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.scene.cursor.location = (0, 0, 0)


def add_spine(bm, start_pos, direction, length, r_base, num_sides=4):
    direction = direction.normalized()
    up = mathutils.Vector((0, 0, 1))
    if abs(direction.dot(up)) > 0.85:
        up = mathutils.Vector((1, 0, 0))
    right = direction.cross(up).normalized()
    up_vec = right.cross(direction).normalized()

    base_verts = []
    for k in range(num_sides):
        angle = 2.0 * math.pi * k / num_sides
        offset = (right * math.cos(angle) + up_vec * math.sin(angle)) * r_base
        v = bm.verts.new(start_pos + offset)
        base_verts.append(v)

    tip_vert = bm.verts.new(start_pos + direction * length)

    bm.faces.new(base_verts)
    for k in range(num_sides):
        v1 = base_verts[k]
        v2 = base_verts[(k + 1) % num_sides]
        bm.faces.new([v1, v2, tip_vert])


def add_areole(bm, pos, normal, scale_factor=1.0, rng=None):
    if rng is None:
        rng = random.Random()
    norm = normal.normalized()

    r_cushion = 0.007 * scale_factor
    h_cushion = 0.003 * scale_factor

    ref = mathutils.Vector((0, 0, 1))
    if abs(norm.dot(ref)) > 0.85:
        ref = mathutils.Vector((1, 0, 0))
    u = norm.cross(ref).normalized()
    v = norm.cross(u).normalized()

    cushion_verts = []
    n_cush = 6
    cush_center = pos + norm * h_cushion
    for k in range(n_cush):
        ang = 2.0 * math.pi * k / n_cush
        c_pos = pos + (u * math.cos(ang) + v * math.sin(ang)) * r_cushion + norm * (h_cushion * 0.4)
        cushion_verts.append(bm.verts.new(c_pos))

    c_top = bm.verts.new(cush_center)
    for k in range(n_cush):
        k_next = (k + 1) % n_cush
        bm.faces.new([c_top, cushion_verts[k], cushion_verts[k_next]])

    tilt_u = rng.uniform(-0.2, 0.2)
    tilt_v = rng.uniform(-0.2, 0.2)
    spine_dir1 = (norm + u * tilt_u + v * tilt_v).normalized()
    spine_len1 = rng.uniform(0.06, 0.11) * scale_factor
    add_spine(bm, cush_center, spine_dir1, spine_len1, r_base=0.0022 * scale_factor, num_sides=4)

    if rng.random() > 0.35:
        spine_dir2 = (norm - u * tilt_u * 0.7 - v * tilt_v * 0.7 + mathutils.Vector((0, 0, -0.1))).normalized()
        spine_len2 = rng.uniform(0.04, 0.08) * scale_factor
        add_spine(bm, cush_center, spine_dir2, spine_len2, r_base=0.0018 * scale_factor, num_sides=4)

    num_radials = rng.randint(4, 6)
    for r_idx in range(num_radials):
        angle = (2.0 * math.pi * r_idx / num_radials) + rng.uniform(-0.25, 0.25)
        out_vec = (u * math.cos(angle) + v * math.sin(angle)).normalized()
        radial_dir = (norm * 0.45 + out_vec * 0.85).normalized()
        r_len = rng.uniform(0.025, 0.05) * scale_factor
        add_spine(bm, cush_center, radial_dir, r_len, r_base=0.0013 * scale_factor, num_sides=4)

    num_glochids = rng.randint(6, 10)
    for _ in range(num_glochids):
        g_ang = rng.uniform(0, 2.0 * math.pi)
        g_out = (u * math.cos(g_ang) + v * math.sin(g_ang)).normalized()
        g_dir = (norm * 0.65 + g_out * 0.5).normalized()
        g_len = rng.uniform(0.012, 0.022) * scale_factor
        g_pos = cush_center + g_out * (r_cushion * 0.45)
        add_spine(bm, g_pos, g_dir, g_len, r_base=0.0007 * scale_factor, num_sides=3)


def generate_pad(bm, world_matrix, width, height, thickness, scale_factor, seed):
    rng = random.Random(seed)

    n_rings = 18
    n_segs = 24

    grid = []

    v_bottom = bm.verts.new(world_matrix @ mathutils.Vector((0, 0, 0)))

    for i in range(1, n_rings):
        v_norm = i / n_rings
        z_loc = height * v_norm

        s = math.sin(math.pi * v_norm) ** 0.42
        w_i = width * s
        t_i = thickness * s

        ring = []
        for j in range(n_segs):
            theta = 2.0 * math.pi * j / n_segs

            x_loc = (w_i / 2.0) * math.cos(theta)
            y_loc = (t_i / 2.0) * math.sin(theta)

            n_disp = rng.uniform(-0.002, 0.002) * scale_factor
            pos_loc = mathutils.Vector((x_loc + n_disp, y_loc + n_disp, z_loc))

            v = bm.verts.new(world_matrix @ pos_loc)
            ring.append(v)

        grid.append(ring)

    v_top = bm.verts.new(world_matrix @ mathutils.Vector((0, 0, height)))

    for j in range(n_segs):
        j_next = (j + 1) % n_segs
        bm.faces.new([v_bottom, grid[0][j_next], grid[0][j]])

    for i in range(len(grid) - 1):
        r1 = grid[i]
        r2 = grid[i + 1]
        for j in range(n_segs):
            j_next = (j + 1) % n_segs
            bm.faces.new([r1[j], r1[j_next], r2[j_next], r2[j]])

    r_last = grid[-1]
    for j in range(n_segs):
        j_next = (j + 1) % n_segs
        bm.faces.new([v_top, r_last[j], r_last[j_next]])

    bm.verts.ensure_lookup_table()
    bm.faces.ensure_lookup_table()
    bm.normal_update()

    for i_idx in range(1, len(grid) - 1, 2):
        r_vert = grid[i_idx]
        offset = (i_idx // 2) % 2

        for j in range(n_segs):
            is_rim = (j == 0 or j == n_segs // 2 or j == 1 or j == (n_segs // 2) - 1)
            is_lattice = ((j + offset * 2) % 4 == 0)

            if is_rim or is_lattice:
                v_target = r_vert[j]
                pos_w = v_target.co.copy()
                norm_w = v_target.normal.copy()

                if norm_w.length < 1e-4:
                    norm_w = mathutils.Vector((0, 1, 0))
                else:
                    norm_w.normalize()

                sf = scale_factor * (1.25 if is_rim else 1.0)
                add_areole(bm, pos_w, norm_w, scale_factor=sf, rng=rng)


class PadSpec:
    def __init__(self, pad_id, width, height, thickness, scale_factor, seed, parent_id=None, attach_local=(0, 0, 0), rot_euler=(0, 0, 0)):
        self.pad_id = pad_id
        self.width = width
        self.height = height
        self.thickness = thickness
        self.scale_factor = scale_factor
        self.seed = seed
        self.parent_id = parent_id
        self.attach_local = mathutils.Vector(attach_local)
        self.rot_euler = mathutils.Euler(rot_euler)
        self.world_matrix = mathutils.Matrix.Identity(4)


def build_prickly_pear():
    clear_scene()

    pads = [
        # Main vertical column tapering toward top
        PadSpec(0, width=0.55, height=0.85, thickness=0.20, scale_factor=1.0, seed=101,
                parent_id=None, attach_local=(0, 0, 0), rot_euler=(0.04, -0.02, 0.05)),
        PadSpec(1, width=0.50, height=0.78, thickness=0.18, scale_factor=0.92, seed=102,
                parent_id=0, attach_local=(0, 0, 0.81), rot_euler=(0.06, 0.05, 0.35)),
        PadSpec(2, width=0.44, height=0.72, thickness=0.16, scale_factor=0.84, seed=103,
                parent_id=1, attach_local=(0, 0, 0.74), rot_euler=(-0.05, -0.04, -0.30)),
        PadSpec(3, width=0.38, height=0.65, thickness=0.14, scale_factor=0.75, seed=104,
                parent_id=2, attach_local=(0, 0, 0.68), rot_euler=(0.05, 0.06, 0.40)),
        PadSpec(4, width=0.32, height=0.58, thickness=0.12, scale_factor=0.66, seed=105,
                parent_id=3, attach_local=(0, 0, 0.61), rot_euler=(-0.04, -0.03, -0.25)),
        PadSpec(5, width=0.26, height=0.50, thickness=0.10, scale_factor=0.56, seed=106,
                parent_id=4, attach_local=(0, 0, 0.54), rot_euler=(0.04, 0.04, 0.30)),
        PadSpec(6, width=0.20, height=0.42, thickness=0.08, scale_factor=0.46, seed=107,
                parent_id=5, attach_local=(0, 0, 0.46), rot_euler=(-0.02, -0.02, -0.15)),

        # Secondary offshoot pads
        PadSpec(7, width=0.38, height=0.55, thickness=0.13, scale_factor=0.78, seed=201,
                parent_id=1, attach_local=(0.20, 0.0, 0.55), rot_euler=(0.08, 0.65, -0.25)),
        PadSpec(8, width=0.28, height=0.42, thickness=0.10, scale_factor=0.60, seed=202,
                parent_id=7, attach_local=(0.0, 0.0, 0.51), rot_euler=(-0.04, 0.15, 0.30)),
        PadSpec(9, width=0.35, height=0.50, thickness=0.12, scale_factor=0.70, seed=203,
                parent_id=2, attach_local=(-0.18, 0.0, 0.50), rot_euler=(-0.06, -0.60, 0.20)),
        PadSpec(10, width=0.28, height=0.42, thickness=0.10, scale_factor=0.58, seed=204,
                parent_id=3, attach_local=(0.14, 0.0, 0.45), rot_euler=(0.10, 0.52, -0.35)),
        PadSpec(11, width=0.22, height=0.35, thickness=0.08, scale_factor=0.48, seed=205,
                parent_id=4, attach_local=(-0.12, 0.0, 0.40), rot_euler=(-0.08, -0.45, 0.15)),
    ]

    spec_dict = {p.pad_id: p for p in pads}

    for p in pads:
        mat_rot = p.rot_euler.to_matrix().to_4x4()
        mat_loc = mathutils.Matrix.Translation(p.attach_local)
        local_mat = mat_loc @ mat_rot

        if p.parent_id is None:
            p.world_matrix = local_mat
        else:
            parent_p = spec_dict[p.parent_id]
            p.world_matrix = parent_p.world_matrix @ local_mat

    bm = bmesh.new()

    for p in pads:
        generate_pad(bm, p.world_matrix, p.width, p.height, p.thickness, p.scale_factor, p.seed)

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)

    mesh = bpy.data.meshes.new("PricklyPearCactusMesh")
    bm.to_mesh(mesh)
    bm.free()

    mesh.update()

    obj = bpy.data.objects.new("PricklyPearCactus", mesh)
    bpy.context.collection.objects.link(obj)

    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)
    bpy.ops.object.shade_smooth()


build_prickly_pear()
