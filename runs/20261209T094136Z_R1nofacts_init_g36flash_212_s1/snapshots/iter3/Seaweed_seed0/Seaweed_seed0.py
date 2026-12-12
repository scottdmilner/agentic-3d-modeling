import math
import random
import bmesh
import bpy
from mathutils import Matrix, Quaternion, Vector

# Clear existing objects in scene
bpy.ops.wm.read_factory_settings(use_empty=True)

# Create materials for procedural seaweed preview
mat_leaf = bpy.data.materials.new(name="Seaweed_Leaf_Mat")
mat_leaf.use_nodes = True
nodes = mat_leaf.node_tree.nodes
bsdf = nodes.get("Principled BSDF")
if bsdf:
    bsdf.inputs["Base Color"].default_value = (0.04, 0.20, 0.07, 1.0)
    bsdf.inputs["Roughness"].default_value = 0.25

def build_seaweed():
    bm_master = bmesh.new()

    # 1. Generate Holdfast Base (intertwined finger-like root cluster)
    random.seed(42)
    num_roots = 32
    for r in range(num_roots):
        angle = (r / num_roots) * math.pi * 2 + random.uniform(-0.12, 0.12)
        dist = random.uniform(0.08, 0.22)
        height = random.uniform(0.10, 0.25)

        p0 = Vector((0, 0, height))
        p1 = Vector((math.cos(angle) * dist * 0.5, math.sin(angle) * dist * 0.5, height * 0.35))
        p2 = Vector((math.cos(angle) * dist, math.sin(angle) * dist, random.uniform(0.0, 0.02)))

        segments = 10
        ring_sides = 6
        prev_verts = []
        p_prev_pos = p0

        for i in range(segments + 1):
            t = i / segments
            p = (1 - t)**2 * p0 + 2 * (1 - t) * t * p1 + t**2 * p2
            radius = (1.0 - t * 0.55) * random.uniform(0.016, 0.026)

            if i < segments:
                t_next = (i + 1) / segments
                p_next = (1 - t_next)**2 * p0 + 2 * (1 - t_next) * t_next * p1 + t_next**2 * p2
                tangent = (p_next - p).normalized()
            else:
                tangent = (p - p_prev_pos).normalized()
            p_prev_pos = p

            up = Vector((0, 0, 1)) if abs(tangent.z) < 0.85 else Vector((0, 1, 0))
            binormal = tangent.cross(up).normalized()
            normal = binormal.cross(tangent).normalized()

            ring_verts = []
            for s in range(ring_sides):
                a = (s / ring_sides) * math.pi * 2
                offset = (math.cos(a) * binormal + math.sin(a) * normal) * radius
                v = bm_master.verts.new(p + offset)
                ring_verts.append(v)

            if prev_verts:
                for s in range(ring_sides):
                    s_next = (s + 1) % ring_sides
                    bm_master.faces.new([prev_verts[s], prev_verts[s_next], ring_verts[s_next], ring_verts[s]])
            prev_verts = ring_verts

    # 2. Generate Seaweed Blades / Fronds
    # Config format: (length, max_width, ruffle_freq, ruffle_amp, bend_curve, twist_total, rot_z, offset_z)
    blade_configs = [
        # Inner tall core cluster
        (2.30, 0.34, 16.0, 0.045, 0.32,  0.4, 0.0, 0.08),
        (2.45, 0.36, 18.0, 0.052, 0.26, -0.5, 0.9, 0.10),
        (2.15, 0.32, 15.0, 0.042, 0.36,  0.6, 2.1, 0.07),
        (2.10, 0.35, 17.0, 0.048, 0.30, -0.3, 3.5, 0.09),
        (2.35, 0.30, 19.0, 0.044, 0.35,  0.5, 4.8, 0.08),
        # Middle ring blades (leaning outward)
        (1.75, 0.30, 20.0, 0.058, 0.48, -0.7, 0.4, 0.06),
        (1.85, 0.33, 22.0, 0.062, 0.42,  0.8, 1.5, 0.05),
        (1.65, 0.28, 18.0, 0.052, 0.52, -0.4, 2.7, 0.06),
        (1.80, 0.31, 21.0, 0.060, 0.46,  0.6, 4.1, 0.05),
        (1.55, 0.29, 19.0, 0.054, 0.50, -0.8, 5.3, 0.06),
        # Outer spreading ruffled blades
        (1.25, 0.26, 24.0, 0.068, 0.62,  1.0, 0.2, 0.03),
        (1.15, 0.24, 22.0, 0.062, 0.68, -0.9, 1.8, 0.02),
        (1.35, 0.27, 25.0, 0.072, 0.58,  0.7, 3.1, 0.03),
        (1.10, 0.23, 23.0, 0.060, 0.70, -0.8, 4.5, 0.02),
        (1.30, 0.25, 26.0, 0.070, 0.65,  0.9, 5.8, 0.03),
    ]

    for idx, cfg in enumerate(blade_configs):
        length, max_w, ruffle_f, ruffle_a, bend_c, twist_t, rot_z, offset_z = cfg
        u_steps = 16
        v_steps = 52
        seed = idx * 101 + 13

        random.seed(seed)
        phase1 = random.uniform(0, math.pi * 2)
        phase2 = random.uniform(0, math.pi * 2)
        ruffle_f2 = ruffle_f * random.uniform(1.7, 2.2)
        bend_side = random.uniform(-0.16, 0.16)
        lobe_freq = random.uniform(3.5, 6.5)

        rot_mat = Matrix.Rotation(rot_z, 4, 'Z')
        grid_verts = []

        for i in range(v_steps + 1):
            v = i / v_steps

            # Spine backbone trajectory
            z_sp = v * length + offset_z
            y_sp = math.sin(v * math.pi * 0.65) * bend_c + (v**2.2) * 0.28
            x_sp = math.sin(v * math.pi * 0.85) * bend_side
            p_curr = Vector((x_sp, y_sp, z_sp))

            # Tangent vector along backbone curve
            dz = length
            dy = math.cos(v * math.pi * 0.65) * math.pi * 0.65 * bend_c + 2.2 * (v**1.2) * 0.28
            dx = math.cos(v * math.pi * 0.85) * math.pi * 0.85 * bend_side
            tangent = Vector((dx, dy, dz)).normalized()

            up_ref = Vector((0, 1, 0)) if abs(tangent.z) > 0.85 else Vector((0, 0, 1))
            binormal = tangent.cross(up_ref).normalized()
            normal = binormal.cross(tangent).normalized()

            # Dynamic twisting along length
            twist_angle = (v - 0.08) * twist_t if v > 0.08 else 0
            rot_t = Quaternion(tangent, twist_angle)
            binormal = rot_t @ binormal
            normal = rot_t @ normal

            # Width profile: narrow stipe base -> broad ruffled blade -> lobed top Taper
            if v < 0.12:
                w_factor = (v / 0.12)**1.8 * 0.35 + 0.04
            else:
                vb = (v - 0.12) / 0.88
                w_factor = math.sin(vb * math.pi)**0.55 * (1.0 + 0.18 * math.sin(vb * math.pi * lobe_freq + phase1))

            width = max_w * w_factor

            row = []
            for j in range(u_steps + 1):
                u = (j / u_steps) - 0.5
                x_loc = u * width

                # Curved cross section (cupping)
                cup = (1.0 - (2.0 * u)**2) * (0.014 * width / max_w)

                # Edge ruffling (amplitude increases towards outer leaf edges)
                margin = max(0.0, (abs(u) - 0.12) / 0.38)**1.5
                r1 = math.sin(v * ruffle_f + phase1 + u * 4.2) * ruffle_a * margin
                r2 = math.cos(v * ruffle_f2 + phase2) * (ruffle_a * 0.45) * margin

                y_loc = cup + r1 + r2

                pos_local = p_curr + (x_loc * binormal) + (y_loc * normal)
                pos_world = rot_mat @ pos_local

                v_mesh = bm_master.verts.new(pos_world)
                row.append(v_mesh)
            grid_verts.append(row)

        for i in range(v_steps):
            for j in range(u_steps):
                bm_master.faces.new([
                    grid_verts[i][j],
                    grid_verts[i][j + 1],
                    grid_verts[i + 1][j + 1],
                    grid_verts[i + 1][j]
                ])

    # Recalculate face normals
    bmesh.ops.recalc_face_normals(bm_master, faces=bm_master.faces)

    # Convert BMesh to Mesh Object
    mesh_data = bpy.data.meshes.new("Seaweed_Mesh")
    bm_master.to_mesh(mesh_data)
    bm_master.free()

    obj = bpy.data.objects.new("Seaweed_Plant", mesh_data)
    bpy.context.collection.objects.link(obj)
    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)

    # Material assignment
    mesh_data.materials.append(mat_leaf)

    # Smooth shading
    for poly in mesh_data.polygons:
        poly.use_smooth = True

    # Geometry Modifiers for double-sided volume and smooth curves
    sol_mod = obj.modifiers.new(name="Solidify", type='SOLIDIFY')
    sol_mod.thickness = 0.0035
    sol_mod.offset = 0.0

    sub_mod = obj.modifiers.new(name="Subdivision", type='SUBSURF')
    sub_mod.levels = 1
    sub_mod.render_levels = 2

    return obj

# Run model generation
build_seaweed()