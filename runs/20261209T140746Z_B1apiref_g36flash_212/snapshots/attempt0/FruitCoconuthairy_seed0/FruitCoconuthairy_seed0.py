import bpy
import bmesh
import math
import random
from mathutils import Vector

def reset_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    for obj in list(bpy.data.objects):
        bpy.data.objects.remove(obj, do_unlink=True)
    for mesh in list(bpy.data.meshes):
        bpy.data.meshes.remove(mesh)
    for mat in list(bpy.data.materials):
        bpy.data.materials.remove(mat)
    bpy.context.scene.cursor.location = (0, 0, 0)

def fibonacci_sphere_samples(num_samples):
    points = []
    golden_ratio = (1.0 + 5.0**0.5) / 2.0
    for i in range(num_samples):
        theta = 2.0 * math.pi * i / golden_ratio
        phi = math.acos(1.0 - 2.0 * (i + 0.5) / num_samples)
        x = math.sin(phi) * math.cos(theta)
        y = math.sin(phi) * math.sin(theta)
        z = math.cos(phi)
        points.append(Vector((x, y, z)))
    return points

def get_fiber_color(z_val):
    # Normalized height Z from approx -1.1 to +1.1
    t = (z_val + 1.1) / 2.2
    t = max(0.0, min(1.0, t))

    c_bottom = Vector((0.90, 0.82, 0.54))  # Cream-yellow
    c_mid    = Vector((0.70, 0.44, 0.18))  # Warm golden tan
    c_top    = Vector((0.52, 0.22, 0.06))  # Reddish-orange brown

    if t < 0.5:
        factor = t / 0.5
        col = c_bottom.lerp(c_mid, factor)
    else:
        factor = (t - 0.5) / 0.5
        col = c_mid.lerp(c_top, factor)

    r_var = random.uniform(-0.035, 0.035)
    g_var = random.uniform(-0.025, 0.025)
    b_var = random.uniform(-0.02, 0.02)

    r = max(0.0, min(1.0, col.x + r_var))
    g = max(0.0, min(1.0, col.y + g_var))
    b = max(0.0, min(1.0, col.z + b_var))

    return (r, g, b, 1.0)

def generate_fiber_points(p_start, normal, length, steps=8, fiber_type='outer'):
    points = [p_start.copy()]
    curr_p = p_start.copy()

    up = Vector((0, 0, 1))
    if abs(normal.z) > 0.85:
        up = Vector((1, 0, 0))
    tangent1 = normal.cross(up).normalized()
    tangent2 = normal.cross(tangent1).normalized()

    freq1 = random.uniform(7.0, 16.0)
    freq2 = random.uniform(7.0, 16.0)
    phase1 = random.uniform(0.0, 2.0 * math.pi)
    phase2 = random.uniform(0.0, 2.0 * math.pi)

    if fiber_type == 'inner':
        amplitude = random.uniform(0.015, 0.035)
        outward_bias = random.uniform(0.2, 0.4)
    elif fiber_type == 'apex':
        amplitude = random.uniform(0.01, 0.025)
        outward_bias = random.uniform(0.65, 0.85)
    else:
        amplitude = random.uniform(0.02, 0.045)
        outward_bias = random.uniform(0.35, 0.65)

    swirl_dir = Vector((-p_start.y, p_start.x, 0.25 * p_start.z))
    if swirl_dir.length > 1e-5:
        swirl_dir.normalize()
    else:
        swirl_dir = tangent1

    dir_vec = (normal * outward_bias + swirl_dir * (1.0 - outward_bias)).normalized()
    step_len = length / steps

    for i in range(1, steps + 1):
        t = i / steps
        wave_u = math.sin(t * freq1 + phase1) * amplitude * (1.0 + 0.5 * t)
        wave_v = math.cos(t * freq2 + phase2) * amplitude * (1.0 + 0.5 * t)
        sag = Vector((0, 0, -0.012 * t * t))

        step_dir = (dir_vec + tangent1 * wave_u + tangent2 * wave_v + sag).normalized()
        curr_p = curr_p + step_dir * step_len
        points.append(curr_p.copy())

        dir_vec = (dir_vec * 0.65 + step_dir * 0.35).normalized()

    return points

def add_strand_to_bmesh(bm, points, radii, strand_color, color_layer, sides=3):
    n_pts = len(points)
    if n_pts < 2:
        return

    rings = []
    for k in range(n_pts):
        pt = points[k]
        r = radii[k]

        if k == 0:
            tangent = (points[1] - points[0]).normalized()
        elif k == n_pts - 1:
            tangent = (points[-1] - points[-2]).normalized()
        else:
            tangent = (points[k+1] - points[k-1]).normalized()

        if tangent.length < 1e-6:
            tangent = Vector((0, 0, 1))

        up = Vector((0, 0, 1))
        if abs(tangent.z) > 0.85:
            up = Vector((1, 0, 0))
        u = tangent.cross(up).normalized()
        v = tangent.cross(u).normalized()

        ring_verts = []
        for s in range(sides):
            angle = 2.0 * math.pi * s / sides
            off = u * (math.cos(angle) * r) + v * (math.sin(angle) * r)
            v_mesh = bm.verts.new(pt + off)
            ring_verts.append(v_mesh)
        rings.append(ring_verts)

    tangent_end = (points[-1] - points[-2]).normalized()
    tip_pt = points[-1] + tangent_end * (radii[-1] * 0.7)
    v_tip = bm.verts.new(tip_pt)

    for k in range(n_pts - 1):
        r1 = rings[k]
        r2 = rings[k+1]
        for s in range(sides):
            s_next = (s + 1) % sides
            face = bm.faces.new([r1[s], r1[s_next], r2[s_next], r2[s]])
            for loop in face.loops:
                loop[color_layer] = strand_color

    r_last = rings[-1]
    for s in range(sides):
        s_next = (s + 1) % sides
        face = bm.faces.new([r_last[s], r_last[s_next], v_tip])
        for loop in face.loops:
            loop[color_layer] = strand_color

def create_coconut_core(bm, color_layer):
    bmesh.ops.create_uvsphere(
        bm,
        u_segments=32,
        v_segments=24,
        radius=0.90
    )

    eye_radius = 0.15
    eye_centers = [
        Vector((0.14, 0.0, 0.86)),
        Vector((-0.07, 0.12, 0.86)),
        Vector((-0.07, -0.12, 0.86))
    ]

    for v in bm.verts:
        v.co.z *= 1.05

        angle = math.atan2(v.co.y, v.co.x)
        lobe = 0.02 * math.cos(3.0 * angle)
        v.co.x *= (1.0 + lobe)
        v.co.y *= (1.0 + lobe)

        is_eye = False
        for eye_c in eye_centers:
            dist = (v.co - eye_c).length
            if dist < eye_radius:
                indent = (1.0 - (dist / eye_radius)) ** 2 * 0.065
                v.co -= v.co.normalized() * indent
                is_eye = True
                break

        base_col = get_fiber_color(v.co.z)
        dark_col = (base_col[0] * 0.35, base_col[1] * 0.30, base_col[2] * 0.25, 1.0)
        if is_eye:
            dark_col = (0.12, 0.07, 0.04, 1.0)

        for loop in v.link_loops:
            loop[color_layer] = dark_col

def create_hairy_coconut():
    random.seed(42)
    reset_scene()

    bm = bmesh.new()
    color_layer = bm.loops.layers.color.new("Color")

    # 1. Core coconut sphere surface
    create_coconut_core(bm, color_layer)

    # 2. Fibonacci sphere distributions for hair strands
    samples_outer = fibonacci_sphere_samples(1800)
    samples_inner = fibonacci_sphere_samples(2200)

    # A) Inner matted fuzz (short, dense layer covering surface)
    for sample_pt in samples_inner:
        p_start = sample_pt * 0.89
        p_start.z *= 1.05
        normal = sample_pt.normalized()

        length = random.uniform(0.10, 0.22)
        steps = 5
        radii = [0.0055 * (1.0 - 0.85 * (i / steps)) for i in range(steps + 1)]

        points = generate_fiber_points(p_start, normal, length, steps=steps, fiber_type='inner')
        strand_color = get_fiber_color(p_start.z)
        add_strand_to_bmesh(bm, points, radii, strand_color, color_layer, sides=3)

    # B) Outer long fibrous strands (sweeping, tangled coat)
    for sample_pt in samples_outer:
        p_start = sample_pt * 0.895
        p_start.z *= 1.05
        normal = sample_pt.normalized()

        length = random.uniform(0.32, 0.52)
        steps = 8
        radii = [0.0075 * (1.0 - 0.88 * (i / steps)) for i in range(steps + 1)]

        points = generate_fiber_points(p_start, normal, length, steps=steps, fiber_type='outer')
        strand_color = get_fiber_color(p_start.z)
        add_strand_to_bmesh(bm, points, radii, strand_color, color_layer, sides=3)

    # C) Crown tuft near upper apex pole (+Z)
    apex_samples = [p for p in fibonacci_sphere_samples(500) if p.z > 0.60]
    for sample_pt in apex_samples:
        p_start = sample_pt * 0.90
        p_start.z *= 1.05
        normal = sample_pt.normalized()

        length = random.uniform(0.28, 0.46)
        steps = 7
        radii = [0.0085 * (1.0 - 0.85 * (i / steps)) for i in range(steps + 1)]

        points = generate_fiber_points(p_start, normal, length, steps=steps, fiber_type='apex')
        strand_color = get_fiber_color(p_start.z)
        add_strand_to_bmesh(bm, points, radii, strand_color, color_layer, sides=3)

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])

    # Convert BMesh to Mesh Object
    mesh = bpy.data.meshes.new("HairyCoconutMesh")
    bm.to_mesh(mesh)
    bm.free()

    obj = bpy.data.objects.new("HairyCoconut", mesh)
    bpy.context.collection.objects.link(obj)

    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)

    bpy.ops.object.shade_smooth()

    # Material setup connecting vertex color attribute
    mat = bpy.data.materials.new(name="CoconutCoirMaterial")
    nodes = mat.node_tree.nodes
    links = mat.node_tree.links
    nodes.clear()

    out_node = nodes.new('ShaderNodeOutputMaterial')
    bsdf_node = nodes.new('ShaderNodeBsdfPrincipled')
    attr_node = nodes.new('ShaderNodeAttribute')
    attr_node.attribute_name = "Color"

    bsdf_node.inputs['Roughness'].default_value = 0.90

    links.new(attr_node.outputs['Color'], bsdf_node.inputs['Base Color'])
    links.new(bsdf_node.outputs['BSDF'], out_node.inputs['Surface'])

    obj.data.materials.append(mat)

create_hairy_coconut()
