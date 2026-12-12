import math
import random
import bmesh
import bpy
import mathutils


def clear_scene():
    if bpy.context.object and bpy.context.object.mode != "OBJECT":
        bpy.ops.object.mode_set(mode="OBJECT")
    bpy.ops.object.select_all(action="SELECT")
    bpy.ops.object.delete(use_global=False)

    for mesh in list(bpy.data.meshes):
        bpy.data.meshes.remove(mesh)
    for mat in list(bpy.data.materials):
        bpy.data.materials.remove(mat)

    bpy.context.scene.cursor.location = (0, 0, 0)


def get_dome_point_and_frame(u, v, R, H):
    """Computes position and local orthogonal tangent frame on an organic boulder dome."""

    def eval_p(u_val, v_val):
        disp = (
            0.040 * math.sin(3 * u_val + 0.4) * math.sin(2 * v_val)
            + 0.025 * math.cos(5 * u_val - 1.2) * math.sin(3 * v_val)
            + 0.015 * math.sin(7 * u_val) * math.sin(4 * v_val)
        )
        r_eff = R * math.cos(v_val) + disp
        z_val = H * math.sin(v_val)
        return mathutils.Vector(
            (r_eff * math.cos(u_val), r_eff * math.sin(u_val), z_val)
        )

    p = eval_p(u, v)
    du = 1e-4
    dv = 1e-4
    pu = eval_p(u + du, v)
    pv = eval_p(u, v + dv)

    t_u = (pu - p) / du
    t_v = (pv - p) / dv

    norm = t_u.cross(t_v)
    if norm.length < 1e-6:
        norm = mathutils.Vector((0, 0, 1))
    else:
        norm.normalize()

    t_u.normalize()
    binorm = norm.cross(t_u).normalized()

    return p, norm, t_u, binorm


def create_polyp_template_data():
    """Generates local vertex positions and face indices for a high-detail starburst polyp."""
    verts = []
    faces = []

    # 1. Concentric rings for the corallite cup dish (24 radial sectors)
    num_rad = 24
    rings_def = [
        (0.008, -0.024),  # Ring 0: central pit floor
        (0.022, -0.016),  # Ring 1: pit rim
        (0.045, -0.004),  # Ring 2: dish floor
        (0.068, 0.016),  # Ring 3: corallite outer wall rim
        (0.084, -0.002),  # Ring 4: outer skirt (coenosteum boundary)
    ]

    # Center vertex inside pit
    verts.append((0.0, 0.0, -0.026))
    center_idx = 0

    ring_indices = []
    for r, z in rings_def:
        r_verts = []
        for i in range(num_rad):
            ang = i * 2 * math.pi / num_rad
            x = r * math.cos(ang)
            y = r * math.sin(ang)
            r_verts.append(len(verts))
            verts.append((x, y, z))
        ring_indices.append(r_verts)

    # Fan faces connecting center to Ring 0
    for i in range(num_rad):
        i_next = (i + 1) % num_rad
        faces.append((center_idx, ring_indices[0][i], ring_indices[0][i_next]))

    # Quad strips connecting concentric rings
    for r_idx in range(len(rings_def) - 1):
        r_curr = ring_indices[r_idx]
        r_next = ring_indices[r_idx + 1]
        for i in range(num_rad):
            i_next = (i + 1) % num_rad
            faces.append((r_curr[i], r_curr[i_next], r_next[i_next], r_next[i]))

    # 2. 12 Radiating Septa (Star Filaments) in a Chrysanthemum pattern
    num_septa = 12
    for k in range(num_septa):
        angle = k * 2 * math.pi / num_septa
        cos_a = math.cos(angle)
        sin_a = math.sin(angle)

        px = -sin_a
        py = cos_a

        is_primary = k % 2 == 0
        if is_primary:
            # Primary septa extend further outward with pointed tentacle tips
            pts = [
                (0.014, -0.018, 0.008),  # Inner pit start
                (0.045, -0.004, 0.026),  # Mid dish ridge crest
                (0.068, 0.016, 0.016),  # Over-rim crest
                (0.088, -0.002, 0.008),  # Radiating starburst tip
            ]
            w = 0.0030
        else:
            # Secondary septa alternate between primary septa
            pts = [
                (0.024, -0.012, 0.005),
                (0.048, -0.004, 0.018),
                (0.068, 0.016, 0.010),
                (0.078, 0.000, 0.005),
            ]
            w = 0.0020

        crest_idxs = []
        left_idxs = []
        right_idxs = []

        for r_val, z_base, h_ridge in pts:
            cx = r_val * cos_a
            cy = r_val * sin_a
            cz = z_base + h_ridge

            crest_idxs.append(len(verts))
            verts.append((cx, cy, cz))

            left_idxs.append(len(verts))
            verts.append((cx + px * w, cy + py * w, z_base))

            right_idxs.append(len(verts))
            verts.append((cx - px * w, cy - py * w, z_base))

        # Build quad sides and bottom cap for septum blade
        for seg in range(len(pts) - 1):
            c1, c2 = crest_idxs[seg], crest_idxs[seg + 1]
            l1, l2 = left_idxs[seg], left_idxs[seg + 1]
            r1, r2 = right_idxs[seg], right_idxs[seg + 1]

            faces.append((l1, l2, c2, c1))  # Left flank
            faces.append((c1, c2, r2, r1))  # Right flank
            faces.append((l1, r1, r2, l2))  # Bottom seam

        # End cap triangles
        faces.append((left_idxs[0], crest_idxs[0], right_idxs[0]))
        faces.append((left_idxs[-1], right_idxs[-1], crest_idxs[-1]))

    return verts, faces


def generate_star_coral():
    clear_scene()

    # Boulder dome parameters
    R = 1.15  # Radius
    H = 1.25  # Height

    bm_main = bmesh.new()

    # 1. Generate main base dome geometry
    u_steps = 72
    v_steps = 36

    grid_verts = []
    for j in range(v_steps + 1):
        v_val = (j / v_steps) * (math.pi / 2)
        row = []
        for i in range(u_steps):
            u_val = (i / u_steps) * 2 * math.pi
            p, norm, t_u, binorm = get_dome_point_and_frame(u_val, v_val, R, H)
            v = bm_main.verts.new(p)
            row.append(v)
        grid_verts.append(row)

    # Dome grid quad faces
    for j in range(v_steps):
        for i in range(u_steps):
            i_next = (i + 1) % u_steps
            v1 = grid_verts[j][i]
            v2 = grid_verts[j][i_next]
            v3 = grid_verts[j + 1][i_next]
            v4 = grid_verts[j + 1][i]
            bm_main.faces.new([v1, v2, v3, v4])

    # Flat bottom cap at Z=0
    v_bottom_center = bm_main.verts.new((0, 0, 0))
    for i in range(u_steps):
        i_next = (i + 1) % u_steps
        bm_main.faces.new(
            [v_bottom_center, grid_verts[0][i_next], grid_verts[0][i]]
        )

    # 2. Fibonacci distribution of Star Polyps across the dome
    N_polyps = 420
    sin_v_min = 0.06
    golden_ratio = (1 + math.sqrt(5)) / 2
    golden_angle = 2 * math.pi * (1 - 1 / golden_ratio)

    random.seed(42)
    polyp_verts_template, polyp_faces_template = create_polyp_template_data()

    for k in range(N_polyps):
        s_val = sin_v_min + (1.0 - sin_v_min) * (k + 0.5) / N_polyps
        v_val = math.asin(s_val)
        u_val = (k * golden_angle) % (2 * math.pi)

        p_center, norm, t_u, binorm = get_dome_point_and_frame(
            u_val, v_val, R, H
        )

        scale = random.uniform(0.88, 1.15)
        rot_angle = random.uniform(0, 2 * math.pi)

        cos_r = math.cos(rot_angle)
        sin_r = math.sin(rot_angle)

        axis_x = t_u * cos_r + binorm * sin_r
        axis_y = -t_u * sin_r + binorm * cos_r
        axis_z = norm

        # Instance polyp vertices in local frame aligned to dome surface normal
        inst_verts = []
        for vx, vy, vz in polyp_verts_template:
            pos = p_center + (axis_x * vx + axis_y * vy + axis_z * vz) * scale
            inst_verts.append(bm_main.verts.new(pos))

        for f_indices in polyp_faces_template:
            face_v = [inst_verts[idx] for idx in f_indices]
            try:
                bm_main.faces.new(face_v)
            except ValueError:
                pass

    # 3. Finalize mesh into Blender Object
    mesh_data = bpy.data.meshes.new("StarCoral_Mesh")
    bm_main.to_mesh(mesh_data)
    bm_main.free()

    coral_obj = bpy.data.objects.new("StarCoral", mesh_data)
    bpy.context.collection.objects.link(coral_obj)
    bpy.context.view_layer.objects.active = coral_obj
    coral_obj.select_set(True)

    # Apply smooth shading
    bpy.ops.object.shade_smooth()


generate_star_coral()
