import bpy
import bmesh
import math
import random
from mathutils import Vector, Matrix, Euler

def build_pine_branch():
    # 1. Clear scene
    if bpy.context.object and bpy.context.object.mode != 'OBJECT':
        bpy.ops.object.mode_set(mode='OBJECT')
    bpy.ops.object.select_all(action='SELECT')
    bpy.ops.object.delete(confirm=False)

    random.seed(42)

    # 2. Helper for robust material creation (Blender 5.0 compliant)
    def create_mat(name, color_rgba, roughness=0.75, specular=0.1):
        mat = bpy.data.materials.new(name=name)
        mat.use_nodes = True
        mat.diffuse_color = color_rgba
        nodes = mat.node_tree.nodes
        bsdf = nodes.get("Principled BSDF")
        if bsdf:
            bsdf.inputs["Base Color"].default_value = color_rgba
            bsdf.inputs["Roughness"].default_value = roughness
            if "Specular IOR Level" in bsdf.inputs:
                bsdf.inputs["Specular IOR Level"].default_value = specular
            elif "Specular" in bsdf.inputs:
                bsdf.inputs["Specular"].default_value = specular
        return mat

    bark_mat = create_mat("PineBark", (0.07, 0.035, 0.015, 1.0), roughness=0.9, specular=0.05)
    sheath_mat = create_mat("PineSheath", (0.04, 0.025, 0.012, 1.0), roughness=0.85, specular=0.05)
    needle_mat = create_mat("PineNeedle", (0.015, 0.09, 0.012, 1.0), roughness=0.5, specular=0.15)

    # 3. Create single Mesh object
    mesh = bpy.data.meshes.new("PineBranchMesh")
    obj = bpy.data.objects.new("PineBranch", mesh)
    bpy.context.collection.objects.link(obj)

    obj.data.materials.append(bark_mat)    # Slot 0
    obj.data.materials.append(sheath_mat)  # Slot 1
    obj.data.materials.append(needle_mat)  # Slot 2

    bm = bmesh.new()

    # Twig centerline curve
    def branch_pos(t):
        x = 0.26 * (t - 0.5)
        y = 0.015 * math.sin(math.pi * t)
        z = -0.012 * (t ** 1.5)
        return Vector((x, y, z))

    def branch_dir(t):
        eps = 0.001
        p1 = branch_pos(max(0.0, t - eps))
        p2 = branch_pos(min(1.0, t + eps))
        return (p2 - p1).normalized()

    def get_ortho_frame(v_dir):
        up = Vector((0, 0, 1))
        if abs(v_dir.dot(up)) > 0.85:
            up = Vector((0, 1, 0))
        side = v_dir.cross(up).normalized()
        norm = side.cross(v_dir).normalized()
        return side, norm

    # --- Build Main Twig Branch ---
    n_branch_seg = 24
    n_ring = 8
    branch_rings = []

    for i in range(n_branch_seg + 1):
        t = i / n_branch_seg
        pos = branch_pos(t)
        b_dir = branch_dir(t)
        side, norm = get_ortho_frame(b_dir)

        radius = 0.0075 * (1.0 - 0.55 * t)  # Taper from 7.5mm to 3.4mm

        ring_verts = []
        for j in range(n_ring):
            ang = 2.0 * math.pi * j / n_ring
            r_var = radius * (1.0 + 0.06 * math.sin(j * 3.0 + t * 15.0))
            offset = (side * math.cos(ang) + norm * math.sin(ang)) * r_var
            v = bm.verts.new(pos + offset)
            ring_verts.append(v)
        branch_rings.append(ring_verts)

    # Branch side faces
    for i in range(n_branch_seg):
        r1 = branch_rings[i]
        r2 = branch_rings[i + 1]
        for j in range(n_ring):
            jn = (j + 1) % n_ring
            f = bm.faces.new([r1[j], r1[jn], r2[jn], r2[j]])
            f.material_index = 0

    # Branch cap bases
    bm.faces.new(reversed(branch_rings[0])).material_index = 0

    # Terminal Bud at tip
    tip_p = branch_pos(1.0)
    tip_d = branch_dir(1.0)
    s_t, n_t = get_ortho_frame(tip_d)
    bud_rings = []
    for i in range(4):
        bt = i / 3.0
        br = 0.004 * math.sin(math.pi * bt) if bt > 0 else 0.003
        bp = tip_p + tip_d * (0.01 * bt)
        ring = [bm.verts.new(bp + (s_t * math.cos(a) + n_t * math.sin(a)) * br) 
                for a in [2.0 * math.pi * j / 6 for j in range(6)]]
        bud_rings.append(ring)
    for i in range(3):
        for j in range(6):
            jn = (j + 1) % 6
            f = bm.faces.new([bud_rings[i][j], bud_rings[i][jn], bud_rings[i+1][jn], bud_rings[i+1][j]])
            f.material_index = 0

    # --- Build Needle Bundles (Fascicles) ---
    def add_needle(base_p, grow_dir, length, width=0.0038, thick=0.0022):
        side, norm = get_ortho_frame(grow_dir)
        n_seg = 6
        arch = random.uniform(0.006, 0.015)
        droop = random.uniform(0.015, 0.03)

        rings = []
        for s_i in range(n_seg + 1):
            s = s_i / n_seg
            p = base_p + grow_dir * (length * s)
            p += norm * (arch * math.sin(math.pi * s))
            p.z -= droop * (s ** 1.5)

            taper = (1.0 - s * 0.95) if s < 1.0 else 0.05
            w = max(width * taper, 0.0006)
            h = max(thick * taper, 0.0004)

            v0 = p + side * (w * 0.5)
            v1 = p + norm * (h * 0.5)
            v2 = p - side * (w * 0.5)
            v3 = p - norm * (h * 0.4)

            ring = [bm.verts.new(v0), bm.verts.new(v1), bm.verts.new(v2), bm.verts.new(v3)]
            rings.append(ring)

        for s_i in range(n_seg):
            r1 = rings[s_i]
            r2 = rings[s_i + 1]
            for k in range(4):
                kn = (k + 1) % 4
                f = bm.faces.new([r1[k], r1[kn], r2[kn], r2[k]])
                f.material_index = 2
        bm.faces.new(reversed(rings[-1])).material_index = 2

    # Distribute bundles along branch
    num_bundles = 45
    golden_angle = 137.5 * (math.pi / 180.0)
    angle_acc = 0.0

    for i in range(num_bundles):
        t = 0.1 + 0.85 * (i / num_bundles)
        pos = branch_pos(t)
        b_dir = branch_dir(t)
        side, norm = get_ortho_frame(b_dir)

        angle_acc += golden_angle + random.uniform(-0.1, 0.1)
        radial_dir = (side * math.cos(angle_acc) + norm * math.sin(angle_acc)).normalized()

        # Slant needles forward towards twig tip
        forward_bias = random.uniform(0.5, 0.7)
        out_dir = (b_dir * forward_bias + radial_dir * (1.0 - forward_bias * 0.5)).normalized()

        # Fascicle Sheath Base
        sheath_len = 0.007
        sheath_r = 0.003
        s_side, s_norm = get_ortho_frame(out_dir)
        r_bottom = [bm.verts.new(pos + (s_side * math.cos(a) + s_norm * math.sin(a)) * sheath_r) 
                    for a in [2.0*math.pi*j/6 for j in range(6)]]
        r_top = [bm.verts.new((pos + out_dir * sheath_len) + (s_side * math.cos(a) + s_norm * math.sin(a)) * (sheath_r * 0.8)) 
                 for a in [2.0*math.pi*j/6 for j in range(6)]]
        for j in range(6):
            jn = (j + 1) % 6
            f = bm.faces.new([r_bottom[j], r_bottom[jn], r_top[jn], r_top[j]])
            f.material_index = 1

        needle_base = pos + out_dir * sheath_len
        num_needles = random.choice([2, 2, 3])
        n_len = random.uniform(0.08, 0.11)

        for n_idx in range(num_needles):
            flare = math.radians(random.uniform(8, 20))
            sub_angle = (2.0 * math.pi / num_needles) * n_idx + random.uniform(-0.15, 0.15)
            spread_vec = (s_side * math.cos(sub_angle) + s_norm * math.sin(sub_angle)).normalized()
            n_dir = (out_dir * math.cos(flare) + spread_vec * math.sin(flare)).normalized()
            add_needle(needle_base, n_dir, n_len)

    # 4. Finalize
    bm.to_mesh(mesh)
    bm.free()

    for p in mesh.polygons:
        p.use_smooth = True

    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)
    bpy.ops.object.origin_set(type='ORIGIN_GEOMETRY', center='BOUNDS')
    obj.location = Vector((0, 0, 0))

    # Three-quarter perspective tilt
    obj.rotation_euler = Euler((math.radians(25), math.radians(-20), math.radians(40)), 'XYZ')

build_pine_branch()