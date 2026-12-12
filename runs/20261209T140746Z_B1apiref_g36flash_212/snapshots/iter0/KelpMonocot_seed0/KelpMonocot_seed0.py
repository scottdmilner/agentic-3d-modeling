import math
import random
import bmesh
import bpy
from mathutils import Vector, Quaternion

# Set seed for reproducible organic variation
random.seed(42)


def create_kelp_frond():
    # Clear existing scene geometry
    for obj in list(bpy.data.objects):
        bpy.data.objects.remove(obj, do_unlink=True)
    for mesh in list(bpy.data.meshes):
        bpy.data.meshes.remove(mesh)
    for mat in list(bpy.data.materials):
        bpy.data.materials.remove(mat)

    bpy.context.scene.cursor.location = (0, 0, 0)

    bm = bmesh.new()

    # --- 1. Stipe (Central Vertical Stem) Parameters ---
    height = 5.2
    stipe_rings = 95
    stipe_segments = 14

    def stipe_point(t):
        # Parametric curve for stipe path with graceful organic sway
        z = t * height
        x = 0.26 * math.sin(math.pi * t) + 0.10 * math.sin(2.4 * math.pi * t)
        y = 0.16 * (1.0 - math.cos(math.pi * t)) + 0.07 * math.sin(
            1.7 * math.pi * t
        )
        return Vector((x, y, z))

    def stipe_radius(t):
        # Smooth taper from bottom base to slender tip
        return 0.046 * (1.0 - 0.74 * (t**0.8)) + 0.011

    # Compute stipe skeleton nodes
    stipe_nodes = []
    for i in range(stipe_rings + 1):
        t = i / stipe_rings
        p = stipe_point(t)
        stipe_nodes.append((t, p))

    # Build stipe mesh rings
    stipe_ring_verts = []
    for i in range(stipe_rings + 1):
        t, p = stipe_nodes[i]

        # Tangent vector along curve
        if i < stipe_rings:
            p_next = stipe_nodes[i + 1][1]
            tangent = (p_next - p).normalized()
        else:
            p_prev = stipe_nodes[i - 1][1]
            tangent = (p - p_prev).normalized()

        # Coordinate frame orthogonal to tangent
        up = Vector((0, 0, 1))
        if abs(tangent.dot(up)) > 0.95:
            up = Vector((1, 0, 0))
        side = tangent.cross(up).normalized()
        normal = side.cross(tangent).normalized()

        r = stipe_radius(t)
        ring = []
        for s in range(stipe_segments):
            angle = 2.0 * math.pi * s / stipe_segments
            v_dir = side * math.cos(angle) + normal * math.sin(angle)
            v_pos = p + v_dir * r
            bv = bm.verts.new(v_pos)
            ring.append(bv)
        stipe_ring_verts.append((t, p, tangent, side, normal, ring))

    # Connect stipe rings into cylindrical body
    for i in range(stipe_rings):
        ring1 = stipe_ring_verts[i][5]
        ring2 = stipe_ring_verts[i + 1][5]
        for s in range(stipe_segments):
            s_next = (s + 1) % stipe_segments
            bm.faces.new(
                [ring1[s], ring1[s_next], ring2[s_next], ring2[s]]
            )

    # Caps for bottom and top of stipe
    bm.faces.new(stipe_ring_verts[0][5])
    bm.faces.new(reversed(stipe_ring_verts[-1][5]))

    # --- 2. Holdfast (Root-like Haptera Anchor Base) ---
    num_roots = 14
    for r_idx in range(num_roots):
        angle = (
            2.0 * math.pi * r_idx / num_roots + random.uniform(-0.12, 0.12)
        )
        root_t_start = random.uniform(0.01, 0.05)
        p_start = stipe_point(root_t_start)

        dir_out = Vector(
            (
                math.cos(angle),
                math.sin(angle),
                -0.45 + random.uniform(-0.1, 0.1),
            )
        ).normalized()
        root_len = random.uniform(0.28, 0.44)
        root_steps = 7
        root_segs = 6

        root_rings = []
        for r_step in range(root_steps + 1):
            s_frac = r_step / root_steps
            curr_pos = (
                p_start
                + dir_out * (s_frac * root_len)
                + Vector((0, 0, -0.16 * (s_frac**2)))
            )
            if curr_pos.z < 0.005:
                curr_pos.z = 0.005

            r_rad = 0.022 * (1.0 - 0.78 * s_frac) + 0.003

            tang = dir_out.copy()
            up_r = Vector((0, 0, 1))
            if abs(tang.dot(up_r)) > 0.9:
                up_r = Vector((1, 0, 0))
            side_r = tang.cross(up_r).normalized()
            norm_r = side_r.cross(tang).normalized()

            ring_v = []
            for k in range(root_segs):
                a_k = 2.0 * math.pi * k / root_segs
                pos_k = curr_pos + (
                    side_r * math.cos(a_k) + norm_r * math.sin(a_k)
                ) * r_rad
                ring_v.append(bm.verts.new(pos_k))
            root_rings.append(ring_v)

        for r_step in range(root_steps):
            rg1 = root_rings[r_step]
            rg2 = root_rings[r_step + 1]
            for k in range(root_segs):
                k_next = (k + 1) % root_segs
                bm.faces.new([rg1[k], rg1[k_next], rg2[k_next], rg2[k]])
        bm.faces.new(reversed(root_rings[-1]))

    # --- 3. Radiating Blade-Like Leaves ---
    num_blades = 310

    for b_idx in range(num_blades):
        frac = b_idx / float(num_blades)
        # Height position along stipe (dense coverage from near base to top)
        t_b = 0.035 + 0.95 * (frac**0.92) + random.uniform(-0.002, 0.002)
        t_b = max(0.02, min(0.985, t_b))

        # Retrieve nearest stipe frame
        frame_idx = int(t_b * stipe_rings)
        frame_idx = max(0, min(stipe_rings - 1, frame_idx))
        _, p_stipe, tangent, side, normal, _ = stipe_ring_verts[frame_idx]

        # Phyllotaxis helical distribution (golden ratio angle + slight jitter)
        azimuth = b_idx * 137.5077 * (math.pi / 180.0) + random.uniform(
            -0.12, 0.12
        )

        rad_dir = (side * math.cos(azimuth) + normal * math.sin(azimuth)).normalized()

        # Upward buoyancy angle (kelp blades float slightly upward)
        up_tilt = random.uniform(0.2, 0.52)
        blade_dir = (rad_dir + Vector((0, 0, up_tilt))).normalized()

        # Local orientation frame for blade cross-section
        b_side = blade_dir.cross(Vector((0, 0, 1)))
        if b_side.length < 1e-4:
            b_side = blade_dir.cross(Vector((1, 0, 0)))
        b_side.normalize()
        b_up = b_side.cross(blade_dir).normalized()

        # Slight random twist along blade axis for organic flow
        twist_angle = random.uniform(-0.28, 0.28)
        rot_q = Quaternion(blade_dir, twist_angle)
        b_side = rot_q @ b_side
        b_up = rot_q @ b_up

        # Scale envelope: smaller near base, longest in middle-upper body, tapering near top tip
        if t_b < 0.12:
            size_factor = 0.35 + 0.65 * (t_b / 0.12)
        elif t_b > 0.82:
            size_factor = 1.0 - 0.72 * ((t_b - 0.82) / 0.165)
        else:
            size_factor = 1.0

        blade_len = random.uniform(0.40, 0.65) * size_factor
        max_width = random.uniform(0.045, 0.075) * size_factor
        stem_offset = stipe_radius(t_b) * 0.85

        blade_start = p_stipe + rad_dir * stem_offset

        # --- 3a. Small Air Bladders (Pneumatocysts) near blade base ---
        has_bladder = (0.08 < t_b < 0.88) and (random.random() < 0.82)
        if has_bladder:
            b_center = blade_start + blade_dir * (0.055 * blade_len)
            b_rad_x = random.uniform(0.015, 0.025) * size_factor
            b_rad_y = b_rad_x * random.uniform(0.85, 1.1)
            b_rad_z = b_rad_x * random.uniform(1.25, 1.65)

            b_u_segs = 8
            b_v_segs = 6
            bladder_rings = []
            for v_i in range(b_v_segs + 1):
                v_frac = v_i / b_v_segs
                v_ang = math.pi * v_frac
                z_off = math.cos(v_ang) * b_rad_z
                ring_r = math.sin(v_ang)
                b_ring = []
                for u_i in range(b_u_segs):
                    u_ang = 2.0 * math.pi * u_i / b_u_segs
                    x_off = math.cos(u_ang) * ring_r * b_rad_x
                    y_off = math.sin(u_ang) * ring_r * b_rad_y
                    pos_b = (
                        b_center + b_side * x_off + b_up * y_off + blade_dir * z_off
                    )
                    b_ring.append(bm.verts.new(pos_b))
                bladder_rings.append(b_ring)

            for v_i in range(b_v_segs):
                r1 = bladder_rings[v_i]
                r2 = bladder_rings[v_i + 1]
                for u_i in range(b_u_segs):
                    u_next = (u_i + 1) % b_u_segs
                    bm.faces.new([r1[u_i], r1[u_next], r2[u_next], r2[u_i]])

        # --- 3b. 3D Blade Ribbon Mesh with Midrib ---
        blade_steps = 11
        phase_ruffle = random.uniform(0, 2.0 * math.pi)
        cross_sections = []

        for s_i in range(blade_steps + 1):
            s_frac = s_i / blade_steps

            # Hydrodynamic wave curvature along blade length
            wave_side = (
                0.038
                * blade_len
                * math.sin(2.3 * math.pi * s_frac + phase_ruffle)
                * (s_frac**0.7)
            )
            wave_up = 0.075 * blade_len * math.sin(math.pi * s_frac)

            pos_center = (
                blade_start
                + blade_dir * (s_frac * blade_len)
                + b_side * wave_side
                + b_up * wave_up
            )

            # Width profile: narrow attachment -> expanding blade -> sharp tip
            if s_frac < 0.12:
                w_base = 0.007 + (s_frac / 0.12) * 0.016
            elif s_frac < 0.42:
                w_base = 0.023 + ((s_frac - 0.12) / 0.30) * (
                    max_width - 0.023
                )
            else:
                w_base = max_width * (1.0 - ((s_frac - 0.42) / 0.58) ** 1.35)

            w_base = max(0.001, w_base)

            # Undulating feathery leaf margins
            margin_ruffle = 1.0 + 0.16 * math.sin(
                5.8 * math.pi * s_frac + phase_ruffle
            )
            width = w_base * margin_ruffle

            # Thickness: subtle central midrib taper to paper-thin edges
            thick = (0.13 * width + 0.001) * (1.0 - 0.7 * s_frac)

            v_left = bm.verts.new(pos_center - b_side * (width * 0.5))
            v_right = bm.verts.new(pos_center + b_side * (width * 0.5))
            v_top = bm.verts.new(pos_center + b_up * (thick * 0.5))
            v_bot = bm.verts.new(pos_center - b_up * (thick * 0.5))

            cross_sections.append((v_left, v_top, v_right, v_bot))

        # Stitch quad faces along blade length
        for s_i in range(blade_steps):
            cs1 = cross_sections[s_i]
            cs2 = cross_sections[s_i + 1]

            bm.faces.new([cs1[0], cs1[1], cs2[1], cs2[0]])  # Left-Top
            bm.faces.new([cs1[1], cs1[2], cs2[2], cs2[1]])  # Top-Right
            bm.faces.new([cs1[2], cs1[3], cs2[3], cs2[2]])  # Right-Bottom
            bm.faces.new([cs1[3], cs1[0], cs2[0], cs2[3]])  # Bottom-Left

        # Cap blade tip
        bm.faces.new(
            [
                cross_sections[-1][0],
                cross_sections[-1][1],
                cross_sections[-1][2],
                cross_sections[-1][3],
            ]
        )

    # Clean up duplicate overlapping verts & compute normals
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=0.0004)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)

    # Set smooth shading for all faces
    for f in bm.faces:
        f.smooth = True

    # Build final mesh object
    mesh = bpy.data.meshes.new("KelpFrondMesh")
    bm.to_mesh(mesh)
    bm.free()

    obj = bpy.data.objects.new("KelpFrond", mesh)
    bpy.context.collection.objects.link(obj)

    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)

    mesh.update()

    return obj


if __name__ == "__main__":
    create_kelp_frond()
