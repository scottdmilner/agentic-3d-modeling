import bpy
import bmesh
import math
import random
from mathutils import Vector

# Clear existing default scene
if bpy.context.object:
    bpy.ops.object.mode_set(mode='OBJECT')
bpy.ops.object.select_all(action='SELECT')
bpy.ops.object.delete(do_scale_recursive=True)


def build_starfruit_body():
    mesh = bpy.data.meshes.new("StarfruitMesh")
    obj = bpy.data.objects.new("Starfruit", mesh)
    bpy.context.collection.objects.link(obj)

    bm = bmesh.new()

    n_rings = 72
    n_lobes = 5
    verts_per_lobe = 24
    n_radial = n_lobes * verts_per_lobe

    rng = random.Random(101)
    lobe_offsets = [rng.uniform(-0.015, 0.015) for _ in range(n_lobes)]
    lobe_height_mult = [rng.uniform(0.97, 1.03) for _ in range(n_lobes)]

    grid_verts = []
    vert_colors = []
    length = 2.2

    for ring_i in range(n_rings + 1):
        v = ring_i / n_rings
        z_base = (v - 0.5) * length

        if v < 0.02:
            env_main = (v / 0.02) ** 0.5 * 0.12
        elif v > 0.96:
            env_main = ((1.0 - v) / 0.04) ** 0.5 * 0.78 + 0.22
        else:
            env_main = math.sin(math.pi * v) ** 0.42

        bend_x = 0.03 * math.sin(math.pi * v)
        bend_y = 0.015 * math.sin(2.0 * math.pi * v)

        r_core = 0.32 * env_main
        r_wing_max = 0.58 * env_main * (1.0 + 0.08 * (v - 0.5))

        ring_row = []
        lobe_angle_step = 2.0 * math.pi / n_lobes

        for rad_i in range(n_radial):
            angle = (rad_i / n_radial) * 2.0 * math.pi
            exact_lobe = angle / lobe_angle_step
            closest_lobe_idx = int(round(exact_lobe)) % n_lobes

            center_angle = closest_lobe_idx * lobe_angle_step + lobe_offsets[closest_lobe_idx]
            d_angle = angle - center_angle
            d_angle = (d_angle + math.pi) % (2.0 * math.pi) - math.pi

            half_lobe_angle = lobe_angle_step / 2.0
            t = abs(d_angle) / half_lobe_angle
            t = min(1.0, max(0.0, t))

            wing_factor = (math.cos(0.5 * math.pi * (t ** 1.15))) ** 1.7
            w_mult = lobe_height_mult[closest_lobe_idx]
            r = r_core + (r_wing_max * w_mult - r_core) * wing_factor

            z_pos = z_base
            if v > 0.90:
                top_factor = (v - 0.90) / 0.10
                core_proximity = 1.0 - wing_factor
                z_pos -= top_factor * 0.12 * core_proximity

            twist = 0.12 * (v - 0.5)
            curr_angle = angle + twist

            x = bend_x + r * math.cos(curr_angle)
            y = bend_y + r * math.sin(curr_angle)

            vert = bm.verts.new((x, y, z_pos))
            ring_row.append(vert)

            # Procedural vertex color mapping
            c_r, c_g, c_b = 0.96, 0.88, 0.42

            # Green highlights on ridge edges
            g_str = max(0.0, 1.0 - (t / 0.28) ** 1.3)
            c_r = c_r * (1.0 - g_str * 0.26)
            c_g = c_g * (1.0 + g_str * 0.05)
            c_b = c_b * (1.0 - g_str * 0.35)

            # Warm shadow in valley grooves
            v_str = max(0.0, (t - 0.45) / 0.55) ** 1.2
            c_r = c_r * (1.0 - v_str * 0.10)
            c_g = c_g * (1.0 - v_str * 0.14)
            c_b = c_b * (1.0 - v_str * 0.28)

            # Olive-brown tinting near tips
            end_str = 0.0
            if v < 0.05:
                end_str = (0.05 - v) / 0.05
            elif v > 0.92:
                end_str = (v - 0.92) / 0.08

            c_r = c_r * (1.0 - end_str * 0.35)
            c_g = c_g * (1.0 - end_str * 0.38)
            c_b = c_b * (1.0 - end_str * 0.45)

            vert_colors.append((c_r, c_g, c_b, 1.0))

        grid_verts.append(ring_row)

    # Quad faces
    for ring_i in range(n_rings):
        r1 = grid_verts[ring_i]
        r2 = grid_verts[ring_i + 1]
        for rad_i in range(n_radial):
            next_rad = (rad_i + 1) % n_radial
            bm.faces.new((r1[rad_i], r1[next_rad], r2[next_rad], r2[rad_i]))

    # Bottom cap (blossom end)
    bottom_z = (0.0 - 0.5) * length - 0.02
    bottom_center = bm.verts.new((0.0, 0.0, bottom_z))
    vert_colors.append((0.55, 0.48, 0.22, 1.0))
    for rad_i in range(n_radial):
        next_rad = (rad_i + 1) % n_radial
        bm.faces.new((bottom_center, grid_verts[0][next_rad], grid_verts[0][rad_i]))

    # Top cap (stem cavity)
    top_z = (1.0 - 0.5) * length - 0.12
    top_center_pos = Vector((0.03, 0.015, top_z))
    top_center = bm.verts.new(top_center_pos)
    vert_colors.append((0.55, 0.48, 0.22, 1.0))
    for rad_i in range(n_radial):
        next_rad = (rad_i + 1) % n_radial
        bm.faces.new((top_center, grid_verts[n_rings][rad_i], grid_verts[n_rings][next_rad]))

    bm.to_mesh(mesh)
    bm.free()

    # Assign color attributes
    color_layer = mesh.color_attributes.new(name="FruitColor", type='FLOAT_COLOR', domain='POINT')
    for i, col in enumerate(vert_colors):
        color_layer.data[i].color = col

    for poly in mesh.polygons:
        poly.use_smooth = True

    subsurf = obj.modifiers.new(name="Subsurf", type='SUBSURF')
    subsurf.render_levels = 2
    subsurf.levels = 2

    return obj, top_center_pos


def build_stem(start_pos):
    mesh = bpy.data.meshes.new("StemMesh")
    obj = bpy.data.objects.new("Stem", mesh)
    bpy.context.collection.objects.link(obj)

    bm = bmesh.new()

    n_stem_rings = 18
    n_stem_radial = 12
    stem_verts = []

    for i in range(n_stem_rings + 1):
        t = i / n_stem_rings
        p_x = start_pos.x + 0.06 * (t ** 1.3) + 0.015 * math.sin(t * math.pi * 1.5)
        p_y = start_pos.y + 0.04 * (t ** 1.1) - 0.02 * (1.0 - math.cos(t * math.pi))
        p_z = start_pos.z + 0.32 * t

        center = Vector((p_x, p_y, p_z))

        if i < n_stem_rings:
            t_next = (i + 1) / n_stem_rings
            p_next = Vector((
                start_pos.x + 0.06 * (t_next ** 1.3) + 0.015 * math.sin(t_next * math.pi * 1.5),
                start_pos.y + 0.04 * (t_next ** 1.1) - 0.02 * (1.0 - math.cos(t_next * math.pi)),
                start_pos.z + 0.32 * t_next
            ))
            tangent = (p_next - center).normalized()
        else:
            tangent = Vector((0.15, 0.1, 1.0)).normalized()

        up = Vector((0, 0, 1))
        if abs(tangent.dot(up)) > 0.9:
            up = Vector((1, 0, 0))
        normal = tangent.cross(up).normalized()
        binormal = tangent.cross(normal).normalized()

        r_base = 0.048
        r_top = 0.032
        r = r_base + (r_top - r_base) * t
        if t < 0.2:
            r += ((0.2 - t) / 0.2) ** 2 * 0.02

        ring = []
        for j in range(n_stem_radial):
            angle = (j / n_stem_radial) * 2.0 * math.pi
            r_det = r * (1.0 + 0.04 * math.sin(angle * 4.0) + 0.02 * math.cos(angle * 2.0 + t * 5.0))
            offset = normal * (r_det * math.cos(angle)) + binormal * (r_det * math.sin(angle))
            v_pos = center + offset
            vert = bm.verts.new(v_pos)
            ring.append(vert)

        stem_verts.append(ring)

    for i in range(n_stem_rings):
        r1 = stem_verts[i]
        r2 = stem_verts[i + 1]
        for j in range(n_stem_radial):
            nj = (j + 1) % n_stem_radial
            bm.faces.new((r1[j], r1[nj], r2[nj], r2[j]))

    top_center_pos = Vector((
        start_pos.x + 0.06 + 0.015 * math.sin(math.pi * 1.5),
        start_pos.y + 0.04 - 0.04,
        start_pos.z + 0.32
    ))
    top_v = bm.verts.new(top_center_pos)
    for j in range(n_stem_radial):
        nj = (j + 1) % n_stem_radial
        bm.faces.new((top_v, stem_verts[n_stem_rings][nj], stem_verts[n_stem_rings][j]))

    bm.to_mesh(mesh)
    bm.free()

    for poly in mesh.polygons:
        poly.use_smooth = True

    subsurf = obj.modifiers.new(name="Subsurf", type='SUBSURF')
    subsurf.render_levels = 1
    subsurf.levels = 1

    return obj


def create_starfruit_material():
    mat = bpy.data.materials.new(name="StarfruitMaterial")
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    links = mat.node_tree.links
    nodes.clear()

    node_out = nodes.new(type='ShaderNodeOutputMaterial')
    node_out.location = (400, 0)

    node_bsdf = nodes.new(type='ShaderNodeBsdfPrincipled')
    node_bsdf.location = (0, 0)

    node_attr = nodes.new(type='ShaderNodeAttribute')
    node_attr.attribute_name = "FruitColor"
    node_attr.location = (-600, 100)

    node_tex_coord = nodes.new(type='ShaderNodeTexCoord')
    node_tex_coord.location = (-1000, -200)

    node_noise = nodes.new(type='ShaderNodeTexNoise')
    node_noise.inputs['Scale'].default_value = 35.0
    node_noise.inputs['Detail'].default_value = 3.0
    node_noise.inputs['Roughness'].default_value = 0.5
    node_noise.location = (-750, -200)

    node_bump = nodes.new(type='ShaderNodeBump')
    node_bump.inputs['Strength'].default_value = 0.025
    node_bump.location = (-350, -200)

    links.new(node_attr.outputs['Color'], node_bsdf.inputs['Base Color'])
    links.new(node_tex_coord.outputs['Object'], node_noise.inputs['Vector'])
    links.new(node_noise.outputs['Factor'], node_bump.inputs['Height'])
    links.new(node_bump.outputs['Normal'], node_bsdf.inputs['Normal'])

    node_bsdf.inputs['Roughness'].default_value = 0.28
    if 'Subsurface Weight' in node_bsdf.inputs:
        node_bsdf.inputs['Subsurface Weight'].default_value = 0.15
        if 'Subsurface Radius' in node_bsdf.inputs:
            node_bsdf.inputs['Subsurface Radius'].default_value = (1.0, 0.9, 0.4)
    elif 'Subsurface' in node_bsdf.inputs:
        node_bsdf.inputs['Subsurface'].default_value = 0.15

    links.new(node_bsdf.outputs['BSDF'], node_out.inputs['Surface'])
    return mat


def create_stem_material():
    mat = bpy.data.materials.new(name="StemMaterial")
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    links = mat.node_tree.links
    nodes.clear()

    node_out = nodes.new(type='ShaderNodeOutputMaterial')
    node_out.location = (400, 0)

    node_bsdf = nodes.new(type='ShaderNodeBsdfPrincipled')
    node_bsdf.location = (0, 0)

    node_tex_coord = nodes.new(type='ShaderNodeTexCoord')
    node_tex_coord.location = (-800, 0)

    node_noise = nodes.new(type='ShaderNodeTexNoise')
    node_noise.inputs['Scale'].default_value = 50.0
    node_noise.inputs['Detail'].default_value = 4.0
    node_noise.location = (-600, 0)

    node_color_ramp = nodes.new(type='ShaderNodeValToRGB')
    node_color_ramp.location = (-300, 0)
    node_color_ramp.color_ramp.elements[0].position = 0.0
    node_color_ramp.color_ramp.elements[0].color = (0.22, 0.14, 0.08, 1.0)
    node_color_ramp.color_ramp.elements[1].position = 1.0
    node_color_ramp.color_ramp.elements[1].color = (0.38, 0.26, 0.15, 1.0)

    node_bump = nodes.new(type='ShaderNodeBump')
    node_bump.inputs['Strength'].default_value = 0.08
    node_bump.location = (-300, -200)

    links.new(node_tex_coord.outputs['Object'], node_noise.inputs['Vector'])
    links.new(node_noise.outputs['Factor'], node_color_ramp.inputs['Fac'])
    links.new(node_color_ramp.outputs['Color'], node_bsdf.inputs['Base Color'])
    links.new(node_noise.outputs['Factor'], node_bump.inputs['Height'])
    links.new(node_bump.outputs['Normal'], node_bsdf.inputs['Normal'])

    node_bsdf.inputs['Roughness'].default_value = 0.75

    links.new(node_bsdf.outputs['BSDF'], node_out.inputs['Surface'])
    return mat


# Construct complete Starfruit assembly
fruit_obj, stem_start_pos = build_starfruit_body()
stem_obj = build_stem(stem_start_pos)

mat_fruit = create_starfruit_material()
mat_stem = create_stem_material()

fruit_obj.data.materials.append(mat_fruit)
stem_obj.data.materials.append(mat_stem)

# Join into a single unified object at origin
bpy.ops.object.select_all(action='DESELECT')
fruit_obj.select_set(True)
stem_obj.select_set(True)
bpy.context.view_layer.objects.active = fruit_obj
bpy.ops.object.join()
fruit_obj.name = "Starfruit"
fruit_obj.location = (0, 0, 0)
