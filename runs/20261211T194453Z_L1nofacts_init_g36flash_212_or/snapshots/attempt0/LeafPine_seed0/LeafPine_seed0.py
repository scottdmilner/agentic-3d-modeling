import bpy
import bmesh
import math
import random
from mathutils import Vector, Matrix, Euler, Quaternion

def build_pine_needle_cluster():
    # Set seed for reproducible natural organic variation
    random.seed(42)

    # 1. Clear existing scene objects
    if bpy.context.object and bpy.context.object.mode != 'OBJECT':
        bpy.ops.object.mode_set(mode='OBJECT')
    bpy.ops.object.select_all(action='SELECT')
    bpy.ops.object.delete(confirm=False)

    # 2. Setup Materials
    branch_mat = bpy.data.materials.new(name="PineBark_Mat")
    branch_mat.use_nodes = True
    bsdf_b = branch_mat.node_tree.nodes.get("Principled BSDF")
    if bsdf_b:
        bsdf_b.inputs['Base Color'].default_value = (0.20, 0.13, 0.07, 1.0)
        bsdf_b.inputs['Roughness'].default_value = 0.85

    sheath_mat = bpy.data.materials.new(name="FascicleSheath_Mat")
    sheath_mat.use_nodes = True
    bsdf_s = sheath_mat.node_tree.nodes.get("Principled BSDF")
    if bsdf_s:
        bsdf_s.inputs['Base Color'].default_value = (0.13, 0.09, 0.05, 1.0)
        bsdf_s.inputs['Roughness'].default_value = 0.90

    needle_mat = bpy.data.materials.new(name="PineNeedle_Mat")
    needle_mat.use_nodes = True
    bsdf_n = needle_mat.node_tree.nodes.get("Principled BSDF")
    if bsdf_n:
        bsdf_n.inputs['Base Color'].default_value = (0.07, 0.26, 0.05, 1.0)
        bsdf_n.inputs['Roughness'].default_value = 0.40

    # Create mesh and object
    mesh = bpy.data.meshes.new("PineBranchMesh")
    obj = bpy.data.objects.new("PineBranchCluster", mesh)
    bpy.context.collection.objects.link(obj)

    # Assign material slots
    obj.data.materials.append(branch_mat)  # Slot 0
    obj.data.materials.append(sheath_mat)  # Slot 1
    obj.data.materials.append(needle_mat)  # Slot 2

    bm = bmesh.new()

    # --- Helper Functions ---
    def get_branch_point(t):
        # Parametric curve for realistic bent branch path
        x = 0.32 * t
        y = 0.035 * math.sin(math.pi * t) + 0.015 * math.sin(2.5 * math.pi * t)
        z = 0.02 * math.sin(0.5 * math.pi * t) - 0.04 * (t ** 1.6)
        return Vector((x, y, z))

    def get_branch_tangent(t):
        eps = 0.001
        p1 = get_branch_point(max(0.0, t - eps))
        p2 = get_branch_point(min(1.0, t + eps))
        return (p2 - p1).normalized()

    def get_orthonormal_frame(tangent):
        up = Vector((0, 0, 1))
        if abs(tangent.dot(up)) > 0.88:
            up = Vector((0, 1, 0))
        normal = tangent.cross(up).normalized()
        binormal = tangent.cross(normal).normalized()
        return normal, binormal

    # --- 1. Main Branch Stem Construction ---
    n_branch_segments = 55
    n_ring_verts = 10
    branch_rings = []

    for i in range(n_branch_segments + 1):
        t = i / n_branch_segments
        pos = get_branch_point(t)
        tangent = get_branch_tangent(t)
        normal, binormal = get_orthonormal_frame(tangent)

        # Radius tapers from 6.5mm at base to 2.2mm near tip
        radius = 0.0065 * (1.0 - 0.66 * t)

        ring = []
        for j in range(n_ring_verts):
            angle = 2.0 * math.pi * j / n_ring_verts
            # Subtle bark roughness noise
            r_noise = radius * (1.0 + 0.07 * math.sin(j * 4.0 + t * 25.0) + random.uniform(-0.02, 0.02))
            offset = (normal * math.cos(angle) + binormal * math.sin(angle)) * r_noise
            v = bm.verts.new(pos + offset)
            ring.append(v)
        branch_rings.append(ring)

    # Quads for main branch stem
    for i in range(n_branch_segments):
        r1 = branch_rings[i]
        r2 = branch_rings[i + 1]
        for j in range(n_ring_verts):
            j_next = (j + 1) % n_ring_verts
            f = bm.faces.new([r1[j], r1[j_next], r2[j_next], r2[j]])
            f.material_index = 0

    # Cap base of branch stem
    bm.faces.new(reversed(branch_rings[0])).material_index = 0

    # --- 2. Side Twigs ---
    side_twigs_config = [
        # (t_attach, angle_rad, length, radius_scale)
        (0.32, math.radians(42), 0.10, 0.62),
        (0.56, math.radians(-48), 0.08, 0.52),
        (0.72, math.radians(35), 0.06, 0.45),
    ]

    side_twig_paths = []

    for t_att, angle_side, twig_len, r_scale in side_twigs_config:
        p_att = get_branch_point(t_att)
        tang_att = get_branch_tangent(t_att)
        norm_att, binorm_att = get_orthonormal_frame(tang_att)

        twig_dir = (tang_att * math.cos(angle_side) + norm_att * math.sin(angle_side)).normalized()

        def make_twig_path(p_start, t_dir, length):
            def twig_p(st):
                return p_start + t_dir * (length * st) + Vector((0, 0, -0.006 * (st ** 2)))
            return twig_p

        twig_p_func = make_twig_path(p_att, twig_dir, twig_len)
        side_twig_paths.append((twig_p_func, twig_len, twig_dir))

        n_sub = 16
        sub_rings = []
        twig_norm, twig_binorm = get_orthonormal_frame(twig_dir)

        for i in range(n_sub + 1):
            st = i / n_sub
            pos = twig_p_func(st)
            r = 0.0045 * r_scale * (1.0 - 0.6 * st)
            ring = []
            for j in range(8):
                angle = 2.0 * math.pi * j / 8
                offset = (twig_norm * math.cos(angle) + twig_binorm * math.sin(angle)) * r
                ring.append(bm.verts.new(pos + offset))
            sub_rings.append(ring)

        for i in range(n_sub):
            r1 = sub_rings[i]
            r2 = sub_rings[i + 1]
            for j in range(8):
                j_next = (j + 1) % 8
                f = bm.faces.new([r1[j], r1[j_next], r2[j_next], r2[j]])
                f.material_index = 0

    # --- 3. Terminal Buds ---
    def add_terminal_bud(tip_pos, direction, radius=0.0038, length=0.013):
        bud_norm, bud_binorm = get_orthonormal_frame(direction)
        n_rings = 7
        bud_rings = []
        for i in range(n_rings + 1):
            bt = i / n_rings
            r_factor = math.sin(math.pi * (bt ** 0.65)) if bt > 0 else 0
            r = radius * r_factor
            pos = tip_pos + direction * (length * bt)
            ring = []
            for j in range(6):
                ang = 2.0 * math.pi * j / 6
                off = (bud_norm * math.cos(ang) + bud_binorm * math.sin(ang)) * r
                ring.append(bm.verts.new(pos + off))
            bud_rings.append(ring)

        for i in range(n_rings):
            r1 = bud_rings[i]
            r2 = bud_rings[i + 1]
            for j in range(6):
                j_next = (j + 1) % 6
                f = bm.faces.new([r1[j], r1[j_next], r2[j_next], r2[j]])
                f.material_index = 0

    # Place terminal buds at tip of main stem and twigs
    add_terminal_bud(get_branch_point(1.0), get_branch_tangent(1.0))
    for twig_p_func, twig_len, twig_dir in side_twig_paths:
        add_terminal_bud(twig_p_func(1.0), twig_dir, radius=0.0028, length=0.0095)

    # --- 4. Fascicles & Needles Generation ---
    def add_fascicle_bundle(bm, base_pos, out_dir, needle_len, num_needles=3):
        out_dir = out_dir.normalized()
        n_up, n_right = get_orthonormal_frame(out_dir)

        # 4a. Fascicle Sheath Base Collar
        sheath_len = 0.0055
        sheath_r = 0.0014
        s_rings = []
        for i in range(3):
            st = i / 2.0
            pos = base_pos + out_dir * (sheath_len * st)
            r = sheath_r * (1.0 - 0.22 * st)
            ring = []
            for j in range(6):
                ang = 2.0 * math.pi * j / 6
                off = (n_up * math.cos(ang) + n_right * math.sin(ang)) * r
                ring.append(bm.verts.new(pos + off))
            s_rings.append(ring)

        for i in range(2):
            r1 = s_rings[i]
            r2 = s_rings[i + 1]
            for j in range(6):
                j_next = (j + 1) % 6
                f = bm.faces.new([r1[j], r1[j_next], r2[j_next], r2[j]])
                f.material_index = 1

        # 4b. Radiating Needles
        needle_root = base_pos + out_dir * sheath_len
        base_step = 2.0 * math.pi / num_needles
        angle_offset = random.uniform(0, 2.0 * math.pi)

        for n_idx in range(num_needles):
            flare_angle = math.radians(random.uniform(11, 26))
            rot_angle = angle_offset + n_idx * base_step + random.uniform(-0.16, 0.16)

            rad_vec = (n_up * math.cos(rot_angle) + n_right * math.sin(rot_angle)).normalized()
            n_dir = (out_dir * math.cos(flare_angle) + rad_vec * math.sin(flare_angle)).normalized()

            n_segments = 9
            actual_len = needle_len * random.uniform(0.88, 1.12)
            droop_amount = random.uniform(0.016, 0.038)
            arch_amount = random.uniform(0.006, 0.018)

            n_side = rad_vec.cross(n_dir).normalized()
            n_norm = n_dir.cross(n_side).normalized()

            w_base = 0.0012
            h_base = 0.00065

            needle_rings = []
            for s_step in range(n_segments + 1):
                s = s_step / n_segments
                
                # Curve position: straight growth + outward arc + downward gravity droop
                p_curr = needle_root + n_dir * (actual_len * s)
                p_curr += rad_vec * (arch_amount * math.sin(math.pi * s))
                p_curr.z -= droop_amount * (s ** 1.75)

                taper = math.pow(1.0 - s, 0.72)
                w = max(w_base * taper, 0.00018)
                h = max(h_base * taper, 0.00012)

                # Diamond profile cross section
                v0 = p_curr + n_side * (w * 0.5)
                v1 = p_curr + n_norm * (h * 0.5)
                v2 = p_curr - n_side * (w * 0.5)
                v3 = p_curr - n_norm * (h * 0.5)

                ring_verts = [bm.verts.new(v0), bm.verts.new(v1), bm.verts.new(v2), bm.verts.new(v3)]
                needle_rings.append(ring_verts)

            for s_step in range(n_segments):
                r1 = needle_rings[s_step]
                r2 = needle_rings[s_step + 1]
                for k in range(4):
                    k_next = (k + 1) % 4
                    f = bm.faces.new([r1[k], r1[k_next], r2[k_next], r2[k]])
                    f.material_index = 2

            # Close needle tip
            bm.faces.new(reversed(needle_rings[-1])).material_index = 2

    # --- 5. Distribute Needle Bundles ---
    golden_angle = 137.5 * (math.pi / 180.0)

    # Main Branch Needle Bundles
    num_main_bundles = 125
    curr_angle = 0.0

    for i in range(num_main_bundles):
        t = 0.10 + 0.87 * (i / num_main_bundles)
        t_jittered = max(0.06, min(0.98, t + random.uniform(-0.012, 0.012)))

        pos = get_branch_point(t_jittered)
        tangent = get_branch_tangent(t_jittered)
        normal, binormal = get_orthonormal_frame(tangent)

        curr_angle += golden_angle + random.uniform(-0.18, 0.18)
        rad_dir = (normal * math.cos(curr_angle) + binormal * math.sin(curr_angle)).normalized()

        # Forward slant toward branch tip
        forward_slant = random.uniform(0.42, 0.75)
        out_dir = (tangent * forward_slant + rad_dir * (1.0 - forward_slant * 0.45)).normalized()

        len_profile = math.sin(math.pi * (0.12 + 0.80 * t_jittered))
        n_len = 0.085 + 0.048 * len_profile

        n_count = 3 if random.random() > 0.22 else 2
        add_fascicle_bundle(bm, pos, out_dir, n_len, num_needles=n_count)

    # Side Twigs Needle Bundles
    for twig_p_func, twig_len, twig_dir in side_twig_paths:
        num_side_bundles = 40
        twig_angle = random.uniform(0, 2.0 * math.pi)

        for i in range(num_side_bundles):
            st = 0.12 + 0.85 * (i / num_side_bundles)
            pos = twig_p_func(st)

            pos_next = twig_p_func(min(1.0, st + 0.01))
            t_dir = (pos_next - pos).normalized() if (pos_next - pos).length > 0 else twig_dir
            t_norm, t_binorm = get_orthonormal_frame(t_dir)

            twig_angle += golden_angle
            rad_dir = (t_norm * math.cos(twig_angle) + t_binorm * math.sin(twig_angle)).normalized()
            out_dir = (t_dir * 0.48 + rad_dir * 0.65).normalized()

            n_len = 0.075 + 0.038 * math.sin(math.pi * st)
            n_count = 3 if random.random() > 0.28 else 2
            add_fascicle_bundle(bm, pos, out_dir, n_len, num_needles=n_count)

    # --- 6. Finalize Mesh & Transforms ---
    bm.to_mesh(mesh)
    bm.free()

    # Enable smooth shading across all polygons
    for p in mesh.polygons:
        p.use_smooth = True

    # Center origin to bounds & position object at world origin
    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)
    bpy.ops.object.origin_set(type='ORIGIN_GEOMETRY', center='BOUNDS')
    obj.location = Vector((0, 0, 0))

    # Apply three-quarter perspective orientation for appealing display
    obj.rotation_euler = Euler((math.radians(18), math.radians(-12), math.radians(28)), 'XYZ')

build_pine_needle_cluster()