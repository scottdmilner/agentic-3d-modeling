import bpy
import bmesh
import math
import random
from mathutils import Vector, Matrix, Euler

def create_pine_branch():
    # Set seed for reproducible natural variation
    random.seed(101)

    # 1. Clear existing scene objects
    if bpy.context.object and bpy.context.object.mode != 'OBJECT':
        bpy.ops.object.mode_set(mode='OBJECT')
    bpy.ops.object.select_all(action='SELECT')
    bpy.ops.object.delete(confirm=False)

    # 2. Materials
    # Bark Material
    bark_mat = bpy.data.materials.new(name="PineBark_Mat")
    bark_mat.use_nodes = True
    bsdf_b = bark_mat.node_tree.nodes.get("Principled BSDF")
    if bsdf_b:
        bsdf_b.inputs['Base Color'].default_value = (0.12, 0.07, 0.04, 1.0)
        bsdf_b.inputs['Roughness'].default_value = 0.9

    # Sheath Material (Fascicle base)
    sheath_mat = bpy.data.materials.new(name="FascicleSheath_Mat")
    sheath_mat.use_nodes = True
    bsdf_s = sheath_mat.node_tree.nodes.get("Principled BSDF")
    if bsdf_s:
        bsdf_s.inputs['Base Color'].default_value = (0.08, 0.05, 0.03, 1.0)
        bsdf_s.inputs['Roughness'].default_value = 0.85

    # Pine Needle Material
    needle_mat = bpy.data.materials.new(name="PineNeedle_Mat")
    needle_mat.use_nodes = True
    bsdf_n = needle_mat.node_tree.nodes.get("Principled BSDF")
    if bsdf_n:
        bsdf_n.inputs['Base Color'].default_value = (0.04, 0.16, 0.03, 1.0)
        bsdf_n.inputs['Roughness'].default_value = 0.45
        bsdf_n.inputs['Metallic'].default_value = 0.0

    # 3. Create Mesh & Object
    mesh = bpy.data.meshes.new("PineBranchMesh")
    obj = bpy.data.objects.new("PineBranch", mesh)
    bpy.context.collection.objects.link(obj)

    obj.data.materials.append(bark_mat)    # Slot 0
    obj.data.materials.append(sheath_mat)  # Slot 1
    obj.data.materials.append(needle_mat)  # Slot 2

    bm = bmesh.new()

    # --- Helper math routines ---
    def branch_path(t):
        # Slightly curved twig path, length ~0.28m
        x = 0.28 * (t - 0.5)
        y = 0.02 * math.sin(math.pi * t)
        z = -0.015 * (t ** 1.8) + 0.01 * math.cos(math.pi * t)
        return Vector((x, y, z))

    def branch_tangent(t):
        eps = 0.001
        p1 = branch_path(max(0.0, t - eps))
        p2 = branch_path(min(1.0, t + eps))
        return (p2 - p1).normalized()

    def get_frame(tangent):
        up = Vector((0, 0, 1))
        if abs(tangent.dot(up)) > 0.85:
            up = Vector((0, 1, 0))
        norm = tangent.cross(up).normalized()
        binorm = tangent.cross(norm).normalized()
        return norm, binorm

    # --- Build Main Twig Branch ---
    n_branch_seg = 32
    n_ring_v = 8
    branch_rings = []

    for i in range(n_branch_seg + 1):
        t = i / n_branch_seg
        pos = branch_path(t)
        tang = branch_tangent(t)
        norm, binorm = get_frame(tang)

        # Radius tapers from 6mm at base to 2.5mm at tip
        r = 0.006 * (1.0 - 0.58 * t)

        ring = []
        for j in range(n_ring_v):
            ang = 2.0 * math.pi * j / n_ring_v
            # Subtle bark texture irregularity
            r_var = r * (1.0 + 0.05 * math.sin(j * 3.0 + t * 20.0))
            offset = (norm * math.cos(ang) + binorm * math.sin(ang)) * r_var
            v = bm.verts.new(pos + offset)
            ring.append(v)
        branch_rings.append(ring)

    # Faces for main branch
    for i in range(n_branch_seg):
        r1 = branch_rings[i]
        r2 = branch_rings[i + 1]
        for j in range(n_ring_v):
            jn = (j + 1) % n_ring_v
            f = bm.faces.new([r1[j], r1[jn], r2[jn], r2[j]])
            f.material_index = 0

    # Cap branch ends
    bm.faces.new(reversed(branch_rings[0])).material_index = 0
    bm.faces.new(branch_rings[-1]).material_index = 0

    # --- Terminal Bud at Tip ---
    tip_pos = branch_path(1.0)
    tip_tang = branch_tangent(1.0)
    tip_norm, tip_binorm = get_frame(tip_tang)
    
    bud_rings = []
    bud_segs = 5
    for i in range(bud_segs + 1):
        bt = i / bud_segs
        br = 0.0035 * math.sin(math.pi * (bt ** 0.6)) if bt > 0 else 0.002
        bpos = tip_pos + tip_tang * (0.012 * bt)
        ring = []
        for j in range(6):
            ang = 2.0 * math.pi * j / 6
            off = (tip_norm * math.cos(ang) + tip_binorm * math.sin(ang)) * br
            ring.append(bm.verts.new(bpos + off))
        bud_rings.append(ring)

    for i in range(bud_segs):
        r1 = bud_rings[i]
        r2 = bud_rings[i + 1]
        for j in range(6):
            jn = (j + 1) % 6
            f = bm.faces.new([r1[j], r1[jn], r2[jn], r2[j]])
            f.material_index = 0

    # --- Build Needle Bundles (Fascicles) ---
    def add_needle_bundle(base_pos, out_dir, length, num_needles=2):
        out_dir = out_dir.normalized()
        n_up, n_right = get_frame(out_dir)

        # Fascicle Sheath Base
        sheath_l = 0.006
        sheath_r = 0.0022
        s_rings = []
        for i in range(3):
            st = i / 2.0
            spos = base_pos + out_dir * (sheath_l * st)
            sr = sheath_r * (1.0 - 0.2 * st)
            ring = []
            for j in range(6):
                ang = 2.0 * math.pi * j / 6
                off = (n_up * math.cos(ang) + n_right * math.sin(ang)) * sr
                ring.append(bm.verts.new(spos + off))
            s_rings.append(ring)

        for i in range(2):
            r1 = s_rings[i]
            r2 = s_rings[i + 1]
            for j in range(6):
                jn = (j + 1) % 6
                f = bm.faces.new([r1[j], r1[jn], r2[jn], r2[j]])
                f.material_index = 1

        # Individual Needles
        needle_base_pos = base_pos + out_dir * sheath_l
        base_step = 2.0 * math.pi / num_needles
        start_angle = random.uniform(0, 2.0 * math.pi)

        for n_i in range(num_needles):
            flare_angle = math.radians(random.uniform(10, 22))
            rot_angle = start_angle + n_i * base_step + random.uniform(-0.15, 0.15)

            rad_vec = (n_up * math.cos(rot_angle) + n_right * math.sin(rot_angle)).normalized()
            n_dir = (out_dir * math.cos(flare_angle) + rad_vec * math.sin(flare_angle)).normalized()

            n_side = rad_vec.cross(n_dir).normalized()
            n_norm = n_dir.cross(n_side).normalized()

            # Needles are thicker & robust: width ~ 2.4mm, thickness ~ 1.4mm tapering to tip
            w_base = 0.0024
            h_base = 0.0014
            actual_len = length * random.uniform(0.92, 1.08)
            droop = random.uniform(0.012, 0.025)
            arch = random.uniform(0.008, 0.018)

            n_segs = 8
            needle_rings = []

            for s_i in range(n_segs + 1):
                s = s_i / n_segs
                p_curr = needle_base_pos + n_dir * (actual_len * s)
                p_curr += rad_vec * (arch * math.sin(math.pi * s))
                p_curr.z -= droop * (s ** 1.6)

                taper = math.pow(1.0 - s, 0.65) if s < 1.0 else 0.02
                w = max(w_base * taper, 0.0003)
                h = max(h_base * taper, 0.0002)

                # Triangular / half-round cross section for realistic pine needle
                v0 = p_curr + n_side * (w * 0.5)
                v1 = p_curr + n_norm * (h * 0.6)
                v2 = p_curr - n_side * (w * 0.5)
                v3 = p_curr - n_norm * (h * 0.4)

                ring_verts = [bm.verts.new(v0), bm.verts.new(v1), bm.verts.new(v2), bm.verts.new(v3)]
                needle_rings.append(ring_verts)

            for s_i in range(n_segs):
                r1 = needle_rings[s_i]
                r2 = needle_rings[s_i + 1]
                for k in range(4):
                    kn = (k + 1) % 4
                    f = bm.faces.new([r1[k], r1[kn], r2[kn], r2[k]])
                    f.material_index = 2

            # Needle tip cap
            bm.faces.new(reversed(needle_rings[-1])).material_index = 2

    # --- Distribute Needle Bundles Along Branch ---
    # ~36 bundles total along main branch for realistic natural density
    num_bundles = 38
    golden_angle = 137.5 * (math.pi / 180.0)
    curr_angle = 0.0

    for i in range(num_bundles):
        t = 0.12 + 0.83 * (i / num_bundles)
        t_jit = max(0.08, min(0.96, t + random.uniform(-0.015, 0.015)))

        pos = branch_path(t_jit)
        tang = branch_tangent(t_jit)
        norm, binorm = get_frame(tang)

        curr_angle += golden_angle + random.uniform(-0.15, 0.15)
        rad_dir = (norm * math.cos(curr_angle) + binorm * math.sin(curr_angle)).normalized()

        # Slant forward toward the branch tip
        forward_slant = random.uniform(0.55, 0.75)
        out_dir = (tang * forward_slant + rad_dir * (1.0 - forward_slant * 0.5)).normalized()

        # Needle length: 9 - 13 cm long needles
        n_len = 0.095 + 0.035 * math.sin(math.pi * t_jit)
        
        # 2 or 3 needles per fascicle
        n_count = 3 if (i % 3 == 0) else 2

        add_needle_bundle(pos, out_dir, n_len, num_needles=n_count)

    # 4. Finalize Mesh
    bm.to_mesh(mesh)
    bm.free()

    for p in mesh.polygons:
        p.use_smooth = True

    # Center object origin
    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)
    bpy.ops.object.origin_set(type='ORIGIN_GEOMETRY', center='BOUNDS')
    obj.location = Vector((0, 0, 0))

    # Three-quarter perspective presentation angle
    obj.rotation_euler = Euler((math.radians(20), math.radians(-15), math.radians(35)), 'XYZ')

create_pine_branch()