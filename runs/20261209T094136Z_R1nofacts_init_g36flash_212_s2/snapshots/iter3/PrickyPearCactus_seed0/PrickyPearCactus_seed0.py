import math
import random
import bmesh
import bpy
from mathutils import Matrix, Vector, Quaternion, Euler

# Clear existing objects in scene
for obj in list(bpy.data.objects):
    bpy.data.objects.remove(obj, do_unlink=True)
for mesh in list(bpy.data.meshes):
    bpy.data.meshes.remove(mesh, do_unlink=True)
for mat in list(bpy.data.materials):
    bpy.data.materials.remove(mat, do_unlink=True)

# Create basic materials (pad green and spine white/cream)
mat_pad = bpy.data.materials.new(name="CactusPadMat")
mat_pad.use_nodes = True
nodes_pad = mat_pad.node_tree.nodes
bsdf_pad = nodes_pad.get("Principled BSDF")
if bsdf_pad:
    bsdf_pad.inputs["Base Color"].default_value = (0.15, 0.52, 0.12, 1.0)
    bsdf_pad.inputs["Roughness"].default_value = 0.35

mat_spine = bpy.data.materials.new(name="CactusSpineMat")
mat_spine.use_nodes = True
nodes_spine = mat_spine.node_tree.nodes
bsdf_spine = nodes_spine.get("Principled BSDF")
if bsdf_spine:
    bsdf_spine.inputs["Base Color"].default_value = (0.95, 0.93, 0.85, 1.0)
    bsdf_spine.inputs["Roughness"].default_value = 0.30


def add_spine_mesh(bm, base_pos, direction, length, r_base, r_tip=0.0005, segments=5, mat_idx=1):
    """Generates a spine cone mesh explicitly without relying on operator return dicts."""
    dir_norm = direction.normalized()
    rot = Vector((0, 0, 1)).rotation_difference(dir_norm).to_matrix().to_4x4()

    base_verts = []
    tip_verts = []

    for i in range(segments):
        ang = math.tau * i / segments
        cos_a = math.cos(ang)
        sin_a = math.sin(ang)

        v_base = Vector((r_base * cos_a, r_base * sin_a, 0.0))
        v_tip = Vector((r_tip * cos_a, r_tip * sin_a, length))

        p_base = base_pos + (rot @ v_base)
        p_tip = base_pos + (rot @ v_tip)

        base_verts.append(bm.verts.new(p_base))
        tip_verts.append(bm.verts.new(p_tip))

    for i in range(segments):
        i_next = (i + 1) % segments
        f = bm.faces.new([
            base_verts[i],
            base_verts[i_next],
            tip_verts[i_next],
            tip_verts[i]
        ])
        f.material_index = mat_idx
        f.smooth = True

    f_bot = bm.faces.new(list(reversed(base_verts)))
    f_bot.material_index = mat_idx
    f_top = bm.faces.new(tip_verts)
    f_top.material_index = mat_idx


def add_cushion_mesh(bm, base_pos, normal, radius=0.014, height=0.006, segments=6, mat_idx=1):
    """Generates a small fuzzy pad cushion at spine base."""
    dir_norm = normal.normalized()
    rot = Vector((0, 0, 1)).rotation_difference(dir_norm).to_matrix().to_4x4()

    base_verts = []
    top_verts = []
    r_top = radius * 0.7

    for i in range(segments):
        ang = math.tau * i / segments
        cos_a = math.cos(ang)
        sin_a = math.sin(ang)

        v_base = Vector((radius * cos_a, radius * sin_a, 0.0))
        v_top = Vector((r_top * cos_a, r_top * sin_a, height))

        p_base = base_pos + (rot @ v_base)
        p_top = base_pos + (rot @ v_top)

        base_verts.append(bm.verts.new(p_base))
        top_verts.append(bm.verts.new(p_top))

    for i in range(segments):
        i_next = (i + 1) % segments
        f = bm.faces.new([
            base_verts[i],
            base_verts[i_next],
            top_verts[i_next],
            top_verts[i]
        ])
        f.material_index = mat_idx
        f.smooth = True

    f_top = bm.faces.new(top_verts)
    f_top.material_index = mat_idx


def create_pad_mesh(bm, height, width, thick, rows=14, cols=20, transform=Matrix(), seed=42):
    """Builds a single flat elliptical cladode pad and populates its surfaces with spine clusters."""
    random.seed(seed)

    grid = []
    v_bot_loc = Vector((0, 0, 0))
    v_bot = bm.verts.new(transform @ v_bot_loc)

    v_top_loc = Vector((0, 0, height))
    v_top = bm.verts.new(transform @ v_top_loc)

    areole_candidates = []

    for r in range(1, rows):
        t = r / float(rows)
        z = t * height

        # Pad width and thickness shape profile (tapered base, wide center, rounded top)
        w_shape = math.sin(t * math.pi) ** 0.65
        w = width * w_shape
        th = thick * math.sin(t * math.pi) ** 0.85

        row_verts = []
        for c in range(cols):
            ang = math.tau * c / float(cols)
            cos_a = math.cos(ang)
            sin_a = math.sin(ang)

            x = 0.5 * w * cos_a
            y = 0.5 * th * sin_a

            # Natural surface organic undulation
            y_undul = math.sin(x * 8.0 + seed) * math.cos(z * 6.0) * 0.004 * (1.0 - abs(sin_a))
            y += y_undul

            p_loc = Vector((x, y, z))
            p_world = transform @ p_loc

            v = bm.verts.new(p_world)
            row_verts.append(v)

            # Local surface normal calculation
            nx = (2.0 / max(0.01, w)) * cos_a
            ny = (2.0 / max(0.01, th)) * sin_a
            nz = -math.cos(t * math.pi) * 0.3
            n_loc = Vector((nx, ny, nz)).normalized()
            n_world = (transform.to_3x3() @ n_loc).normalized()

            # Areole distribution along front, back, and rim edges
            if 2 <= r <= rows - 2:
                is_front = (abs(c - cols * 0.25) <= 2.0)
                is_back = (abs(c - cols * 0.75) <= 2.0)
                is_rim = (c == 0 or c == cols // 2 or abs(c - cols * 0.5) < 1.0)

                if (is_front or is_back or is_rim) and (r % 2 == (c % 2)):
                    areole_candidates.append((p_world, n_world, is_rim))

        grid.append(row_verts)

    # Bottom cap faces
    for c in range(cols):
        c_next = (c + 1) % cols
        f = bm.faces.new([v_bot, grid[0][c], grid[0][c_next]])
        f.material_index = 0
        f.smooth = True

    # Body quad faces
    for r in range(rows - 2):
        for c in range(cols):
            c_next = (c + 1) % cols
            v1 = grid[r][c]
            v2 = grid[r][c_next]
            v3 = grid[r + 1][c_next]
            v4 = grid[r + 1][c]
            f = bm.faces.new([v1, v2, v3, v4])
            f.material_index = 0
            f.smooth = True

    # Top cap faces
    for c in range(cols):
        c_next = (c + 1) % cols
        f = bm.faces.new([v_top, grid[-1][c_next], grid[-1][c]])
        f.material_index = 0
        f.smooth = True

    # Generate dense spines and glochids at areoles
    spine_scale = (height / 1.0)
    for pos, norm, is_rim in areole_candidates:
        add_cushion_mesh(
            bm, pos, norm,
            radius=0.014 * spine_scale,
            height=0.006 * spine_scale,
            mat_idx=1
        )

        # 1-3 prominent long central spines
        num_main = random.randint(2, 4) if is_rim else random.randint(1, 3)
        for _ in range(num_main):
            main_len = random.uniform(0.10, 0.20) * spine_scale
            main_r = random.uniform(0.005, 0.008) * spine_scale

            rand_axis = Vector((random.uniform(-1, 1), random.uniform(-1, 1), random.uniform(-1, 1))).cross(norm)
            if rand_axis.length > 0.001:
                rand_axis.normalize()
                angle = math.radians(random.uniform(5, 25))
                spine_dir = (Quaternion(rand_axis, angle) @ norm).normalized()
            else:
                spine_dir = norm

            add_spine_mesh(
                bm, pos + norm * 0.003, spine_dir,
                length=main_len, r_base=main_r, r_tip=0.0006 * spine_scale,
                segments=5, mat_idx=1
            )

        # 6-10 shorter radiating bristles/glochids
        num_glochids = random.randint(6, 10)
        v_dummy = Vector((1, 0, 0)) if abs(norm.x) < 0.8 else Vector((0, 1, 0))
        tangent1 = norm.cross(v_dummy).normalized()
        tangent2 = norm.cross(tangent1).normalized()

        for g in range(num_glochids):
            g_len = random.uniform(0.035, 0.065) * spine_scale
            g_r = random.uniform(0.002, 0.0035) * spine_scale

            base_angle = (g / float(num_glochids)) * math.tau + random.uniform(-0.15, 0.15)
            radial_dir = tangent1 * math.cos(base_angle) + tangent2 * math.sin(base_angle)
            tilt_angle = math.radians(random.uniform(50, 80))
            g_dir = (norm * math.cos(tilt_angle) + radial_dir * math.sin(tilt_angle)).normalized()

            add_spine_mesh(
                bm, pos + norm * 0.002, g_dir,
                length=g_len, r_base=g_r, r_tip=0.0004 * spine_scale,
                segments=4, mat_idx=1
            )


# Hierarchical specs for stacked column tapering toward top + 3D side branches
# Rotations along Z axis (and tilt X/Y) break planarity and branch into 3D volume
# (id, parent_id, attach_local, height, width, thick, rot_euler_rad, seed)
pad_specs = [
    # Main vertical stacked trunk column with alternating Z-rotations to span 3D space
    (0, None, Vector((0.0, 0.0, 0.0)), 0.75, 0.52, 0.16, (0.04, -0.03, 0.40), 101),
    (1, 0, Vector((0.01, 0.0, 0.68)), 0.68, 0.46, 0.14, (0.05, 0.08, -0.65), 102),
    (2, 1, Vector((-0.01, 0.01, 0.61)), 0.60, 0.40, 0.12, (-0.04, -0.05, 0.75), 103),
    (3, 2, Vector((0.01, -0.01, 0.53)), 0.52, 0.34, 0.10, (0.05, 0.06, -0.55), 104),
    (4, 3, Vector((0.0, 0.0, 0.45)), 0.44, 0.28, 0.085, (-0.03, -0.04, 0.60), 105),
    (5, 4, Vector((0.0, 0.0, 0.37)), 0.36, 0.22, 0.07, (0.03, 0.03, -0.45), 106),

    # Side branches reaching outwards in diverse 3D radial directions
    (6, 1, Vector((0.16, 0.04, 0.46)), 0.50, 0.33, 0.10, (0.35, 0.52, 0.60), 107),
    (7, 6, Vector((0.0, 0.0, 0.44)), 0.40, 0.26, 0.08, (-0.15, 0.25, -0.50), 108),
    (8, 2, Vector((-0.15, -0.04, 0.41)), 0.46, 0.30, 0.09, (-0.30, -0.48, -0.70), 109),
    (9, 8, Vector((0.0, 0.0, 0.40)), 0.36, 0.23, 0.07, (0.12, -0.22, 0.45), 110),
    (10, 1, Vector((-0.14, 0.05, 0.35)), 0.44, 0.28, 0.09, (0.40, -0.45, -0.55), 111),
    (11, 10, Vector((0.0, 0.0, 0.38)), 0.34, 0.21, 0.07, (-0.10, -0.20, 0.40), 112),
    (12, 3, Vector((0.12, -0.04, 0.34)), 0.38, 0.24, 0.075, (-0.35, 0.42, -0.65), 113),
    (13, 12, Vector((0.0, 0.0, 0.33)), 0.30, 0.19, 0.06, (0.10, 0.18, 0.50), 114),
    (14, 4, Vector((0.08, 0.03, 0.28)), 0.32, 0.20, 0.065, (0.30, 0.35, 0.70), 115),
]

bm = bmesh.new()
world_matrices = {}

for pad_id, parent_id, attach_local, h, w, th, rot_tuple, seed in pad_specs:
    rot_euler = Euler(rot_tuple, 'XYZ')

    if parent_id is None:
        mat = Matrix.Translation(attach_local) @ rot_euler.to_matrix().to_4x4()
    else:
        parent_mat = world_matrices[parent_id]
        attach_world = parent_mat @ attach_local
        rot_combined = parent_mat.to_quaternion() @ rot_euler.to_quaternion()
        mat = Matrix.Translation(attach_world) @ rot_combined.to_matrix().to_4x4()

    world_matrices[pad_id] = mat

    create_pad_mesh(
        bm, height=h, width=w, thick=th,
        rows=14, cols=20, transform=mat, seed=seed
    )

# Create final mesh object
cactus_mesh = bpy.data.meshes.new("PricklyPearCactusMesh")
bm.to_mesh(cactus_mesh)
bm.free()

cactus_obj = bpy.data.objects.new("PricklyPearCactus", cactus_mesh)
bpy.context.collection.objects.link(cactus_obj)

# Assign pad green and spine cream materials
cactus_mesh.materials.append(mat_pad)
cactus_mesh.materials.append(mat_spine)

cactus_obj.select_set(True)
bpy.context.view_layer.objects.active = cactus_obj
