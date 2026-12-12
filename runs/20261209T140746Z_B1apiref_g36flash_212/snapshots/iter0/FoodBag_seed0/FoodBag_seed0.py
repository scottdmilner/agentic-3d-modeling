import bpy
import math

def clear_scene():
    if bpy.context.object and bpy.context.object.mode != 'OBJECT':
        bpy.ops.object.mode_set(mode='OBJECT')
    bpy.ops.object.select_all(action='SELECT')
    bpy.ops.object.delete(use_global=False)
    for block in (bpy.data.meshes, bpy.data.materials, bpy.data.textures, bpy.data.images):
        for item in block:
            block.remove(item)
    bpy.context.scene.cursor.location = (0, 0, 0)

def get_pouch_color(t, v, x, y, z):
    dist_left = abs(t - 0.0) if t < 0.5 else abs(t - 1.0)
    dist_right = abs(t - 0.5)
    min_seam_dist = min(dist_left, dist_right)
    is_seam = min_seam_dist < 0.048

    if is_seam:
        stripe_freq = math.sin(t * 360.0 + x * 90.0)
        if stripe_freq > 0.1:
            return (0.92, 0.86, 0.72, 1.0)
        else:
            return (0.75, 0.64, 0.48, 1.0)

    if v < 0.05 or v > 0.95:
        crimp = 0.82 + 0.18 * math.cos(x * 130.0)
        base = (0.08, 0.06, 0.05, 1.0) if v < 0.05 else (0.12, 0.65, 0.26, 1.0)
        return (base[0] * crimp, base[1] * crimp, base[2] * crimp, 1.0)

    if v < 0.28:
        val = 0.07 + 0.02 * (v / 0.28)
        return (val, val * 0.8, val * 0.7, 1.0)
    elif v < 0.33:
        stripe_phase = (v - 0.28) / 0.05
        stripe_val = math.sin(stripe_phase * math.pi * 8.0 + t * math.pi * 4.0)
        if stripe_val > 0.0:
            return (0.95, 0.95, 0.95, 1.0)
        else:
            return (0.06, 0.06, 0.06, 1.0)
    elif v < 0.67:
        r = 0.96
        g = 0.38 + 0.04 * math.sin(v * 24.0)
        b = 0.18
        return (r, g, b, 1.0)
    elif v < 0.72:
        stripe_phase = (v - 0.67) / 0.05
        stripe_val = math.sin(stripe_phase * math.pi * 8.0 - t * math.pi * 4.0)
        if stripe_val > 0.0:
            return (0.95, 0.95, 0.95, 1.0)
        else:
            return (0.06, 0.06, 0.06, 1.0)
    else:
        u_pattern = t * 16.0
        v_pattern = (v - 0.72) / 0.23 * 10.0
        v_cell = math.floor(v_pattern)
        u_offset = 0.5 if (int(v_cell) % 2 == 1) else 0.0
        u_cell_frac = (u_pattern + u_offset) % 1.0 - 0.5
        v_cell_frac = v_pattern % 1.0 - 0.5
        dist_sq = u_cell_frac**2 + v_cell_frac**2
        if dist_sq < 0.22**2:
            return (0.96, 0.96, 0.88, 1.0)
        else:
            return (0.12, 0.68, 0.28, 1.0)

def generate_pouch():
    clear_scene()

    ring_count = 110
    radial_count = 84
    vertices = []
    vert_params = []
    faces = []

    width_base = 0.65

    for r in range(ring_count):
        v = r / (ring_count - 1)
        z = -1.25 + v * 2.5

        if v < 0.07:
            depth_env = ((v / 0.07) ** 1.8) * 0.28
        elif v > 0.93:
            depth_env = (((1.0 - v) / 0.07) ** 1.8) * 0.28
        else:
            depth_env = 0.28 * (math.sin((v - 0.07) / 0.86 * math.pi) ** 0.55)

        for i in range(radial_count):
            t = i / radial_count
            angle = t * 2.0 * math.pi
            sin_a = math.sin(angle)
            cos_a = math.cos(angle)

            is_front = sin_a >= 0
            y_factor = (abs(sin_a) ** 0.62) * (1.0 if is_front else -1.0)
            y = y_factor * depth_env
            x = -cos_a * width_base

            dist_l = abs(t - 0.0) if t < 0.5 else abs(t - 1.0)
            dist_r = abs(t - 0.5)
            seam_dist = min(dist_l, dist_r)
            seam_factor = max(0.0, 1.0 - seam_dist / 0.055)

            if seam_factor > 0:
                x_dir = -1.0 if (t < 0.25 or t > 0.75) else 1.0
                x += x_dir * 0.075 * seam_factor
                y *= (1.0 - seam_factor * 0.90)

            if v < 0.07 or v > 0.93:
                y *= 0.12
                z += 0.0025 * math.sin(x * 130.0)

            if 0.85 < v < 0.91 and seam_factor > 0.35:
                notch_depth = 1.0 - abs(v - 0.88) / 0.03
                if notch_depth > 0:
                    x_dir = -1.0 if (t < 0.25 or t > 0.75) else 1.0
                    x -= x_dir * 0.045 * notch_depth * seam_factor

            fin_dist = abs(t - 0.75)
            if fin_dist < 0.032 and 0.07 <= v <= 0.93:
                fin_factor = 1.0 - fin_dist / 0.032
                y -= 0.038 * (fin_factor ** 0.5)

            if 0.07 < v < 0.93:
                crinkle = 0.004 * math.sin(x * 14.0 + z * 10.0) * math.cos(z * 16.0)
                crinkle += 0.0025 * math.sin(x * 28.0 - z * 14.0)
                y += crinkle * (1.0 - seam_factor * 0.6)

            vertices.append((x, y, z))
            vert_params.append((t, v, x, y, z))

    for r in range(ring_count - 1):
        for i in range(radial_count):
            next_i = (i + 1) % radial_count
            v0 = r * radial_count + i
            v1 = r * radial_count + next_i
            v2 = (r + 1) * radial_count + next_i
            v3 = (r + 1) * radial_count + i
            faces.append((v0, v1, v2, v3))

    mesh = bpy.data.meshes.new("FlexiblePouchMesh")
    mesh.from_pydata(vertices, [], faces)
    mesh.update()

    obj = bpy.data.objects.new("FlexibleFoodPouch", mesh)
    bpy.context.collection.objects.link(obj)
    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)

    for poly in mesh.polygons:
        poly.use_smooth = True

    color_attr = mesh.color_attributes.new(name="Color", type='FLOAT_COLOR', domain='POINT')
    for idx, (t, v, x, y, z) in enumerate(vert_params):
        color_attr.data[idx].color = get_pouch_color(t, v, x, y, z)

    subsurf = obj.modifiers.new(name="Subsurf", type='SUBSURF')
    subsurf.levels = 2
    subsurf.render_levels = 2

    mat = bpy.data.materials.new(name="PouchMaterial")
    nodes = mat.node_tree.nodes
    links = mat.node_tree.links
    nodes.clear()

    node_attr = nodes.new('ShaderNodeAttribute')
    node_attr.attribute_name = "Color"

    node_bsdf = nodes.new('ShaderNodeBsdfPrincipled')
    node_bsdf.inputs['Roughness'].default_value = 0.22
    if 'Coat Weight' in node_bsdf.inputs:
        node_bsdf.inputs['Coat Weight'].default_value = 0.45
    elif 'Coat' in node_bsdf.inputs:
        node_bsdf.inputs['Coat'].default_value = 0.45

    node_out = nodes.new('ShaderNodeOutputMaterial')

    links.new(node_attr.outputs['Color'], node_bsdf.inputs['Base Color'])
    links.new(node_bsdf.outputs['BSDF'], node_out.inputs['Surface'])

    obj.data.materials.append(mat)

generate_pouch()