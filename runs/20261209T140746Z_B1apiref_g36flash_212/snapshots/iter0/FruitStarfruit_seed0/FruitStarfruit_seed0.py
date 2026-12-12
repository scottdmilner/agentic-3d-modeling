import math
import bmesh
import bpy


def safe_set_socket(node, socket_name, value):
    """Safely sets default_value of a node input if it exists."""
    if socket_name in node.inputs:
        node.inputs[socket_name].default_value = value


def reset_scene():
    """Clear default scene objects and reset 3D cursor."""
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.scene.cursor.location = (0, 0, 0)


def create_fruit_material():
    """Creates procedural waxy fruit skin material with vertex color drive."""
    mat = bpy.data.materials.new(name="Starfruit_Skin")
    nodes = mat.node_tree.nodes
    links = mat.node_tree.links
    nodes.clear()

    out_node = nodes.new(type="ShaderNodeOutputMaterial")
    out_node.location = (400, 0)

    bsdf = nodes.new(type="ShaderNodeBsdfPrincipled")
    bsdf.location = (100, 0)

    safe_set_socket(bsdf, "Roughness", 0.22)
    safe_set_socket(bsdf, "Subsurface Weight", 0.25)
    safe_set_socket(bsdf, "Subsurface Radius", (0.08, 0.12, 0.03))
    safe_set_socket(bsdf, "Coat Weight", 0.15)
    safe_set_socket(bsdf, "Coat Roughness", 0.10)
    safe_set_socket(bsdf, "Specular IOR Level", 0.5)

    attr_node = nodes.new(type="ShaderNodeAttribute")
    attr_node.attribute_name = "RidgeColor"
    attr_node.location = (-500, 0)

    ramp = nodes.new(type="ShaderNodeValToRGB")
    ramp.location = (-220, 0)

    # Groove shading: soft green-yellow tint in deep valleys
    ramp.color_ramp.elements[0].position = 0.0
    ramp.color_ramp.elements[0].color = (0.66, 0.74, 0.20, 1.0)

    # Main fruit flank: warm pale yellow
    e1 = ramp.color_ramp.elements.new(0.30)
    e1.color = (0.91, 0.84, 0.32, 1.0)

    # Upper body: pale cream-yellow
    e2 = ramp.color_ramp.elements.new(0.72)
    e2.color = (0.94, 0.88, 0.40, 1.0)

    # Ridge crest edge: subtle green highlight
    ramp.color_ramp.elements[-1].position = 1.0
    ramp.color_ramp.elements[-1].color = (0.44, 0.62, 0.18, 1.0)

    links.new(attr_node.outputs["Color"], ramp.inputs["Fac"])
    links.new(ramp.outputs["Color"], bsdf.inputs["Base Color"])
    links.new(bsdf.outputs["BSDF"], out_node.inputs["Surface"])

    return mat


def create_stem_material():
    """Creates woody stem material."""
    mat = bpy.data.materials.new(name="Starfruit_Stem")
    nodes = mat.node_tree.nodes
    links = mat.node_tree.links
    nodes.clear()

    out_node = nodes.new(type="ShaderNodeOutputMaterial")
    out_node.location = (300, 0)

    bsdf = nodes.new(type="ShaderNodeBsdfPrincipled")
    bsdf.location = (0, 0)

    safe_set_socket(bsdf, "Base Color", (0.24, 0.15, 0.08, 1.0))
    safe_set_socket(bsdf, "Roughness", 0.68)
    safe_set_socket(bsdf, "Subsurface Weight", 0.04)

    links.new(bsdf.outputs["BSDF"], out_node.inputs["Surface"])
    return mat


def generate_starfruit_body():
    """Generates the 5-lobed carambola body mesh with bmesh."""
    NUM_LOBES = 5
    NUM_Z = 54
    VERTS_PER_LOBE = 20
    TOTAL_RADIAL = NUM_LOBES * VERTS_PER_LOBE
    HEIGHT = 0.135
    R_TIP_BASE = 0.046
    R_VALLEY_BASE = 0.020

    bm = bmesh.new()
    color_layer = bm.loops.layers.color.new("RidgeColor")

    vert_grid = []

    for i_z in range(NUM_Z):
        v = i_z / (NUM_Z - 1)
        t = (v - 0.5) * 2.0

        t_clamped = max(-0.97, min(0.97, t))
        body_scale = math.pow(max(0.0, 1.0 - t_clamped**2), 0.42)

        top_factor = max(0.0, (t - 0.55) / 0.45) if t > 0.55 else 0.0
        bot_factor = max(0.0, (-0.6 - t) / 0.4) if t < -0.6 else 0.0

        z_base = t * (HEIGHT / 2.0)

        ring_verts = []

        for i_r in range(TOTAL_RADIAL):
            angle = (i_r / TOTAL_RADIAL) * 2.0 * math.pi
            twist = 0.14 * t + 0.04 * math.sin(math.pi * t)
            angle_twisted = angle + twist

            lobe_angle = (
                (angle_twisted * NUM_LOBES / (2.0 * math.pi)) % 1.0
            ) * 2.0 * math.pi - math.pi
            lobe_idx = int(
                (angle_twisted * NUM_LOBES / (2.0 * math.pi)) % NUM_LOBES
            )

            lobe_var = 1.0 + 0.035 * math.cos(lobe_idx * 2.5 + 0.7)

            cos_a = math.cos(lobe_angle)
            w = math.pow((1.0 + cos_a) / 2.0, 2.2)
            ridge_accent = 0.05 * math.sin(math.pi * w)
            w_final = w + ridge_accent

            r_tip = R_TIP_BASE * body_scale * lobe_var
            r_valley = R_VALLEY_BASE * body_scale
            radius = r_valley + (r_tip - r_valley) * w_final

            r_norm = radius / max(0.001, r_tip)
            z_indent = (
                -0.011 * math.pow(max(0.0, 1.0 - r_norm), 1.4) * (top_factor**2)
            )
            z_bot = -0.003 * (1.0 - r_norm) * (bot_factor**2)

            x = radius * math.cos(angle_twisted)
            y = radius * math.sin(angle_twisted)
            z = z_base + z_indent + z_bot

            vert = bm.verts.new((x, y, z))
            ring_verts.append((vert, w_final, r_norm, t))

        vert_grid.append(ring_verts)

    # Grid faces
    for i_z in range(NUM_Z - 1):
        r1 = vert_grid[i_z]
        r2 = vert_grid[i_z + 1]
        n_r = len(r1)

        for i_r in range(n_r):
            next_r = (i_r + 1) % n_r
            v1 = r1[i_r][0]
            v2 = r1[next_r][0]
            v3 = r2[next_r][0]
            v4 = r2[i_r][0]

            face = bm.faces.new((v1, v2, v3, v4))

            for loop in face.loops:
                for v_item in (r1[i_r], r1[next_r], r2[next_r], r2[i_r]):
                    if loop.vert == v_item[0]:
                        w_fin = v_item[1]
                        loop[color_layer] = (w_fin, 0.0, 0.0, 1.0)
                        break

    # Bottom star cap
    bottom_ring = vert_grid[0]
    b_center_z = bottom_ring[0][0].co.z - 0.003
    b_center = bm.verts.new((0.0, 0.0, b_center_z))
    n_r = len(bottom_ring)
    for i_r in range(n_r):
        next_r = (i_r + 1) % n_r
        v1 = bottom_ring[i_r][0]
        v2 = bottom_ring[next_r][0]
        face = bm.faces.new((b_center, v2, v1))
        for loop in face.loops:
            loop[color_layer] = (0.2, 0.0, 0.0, 1.0)

    # Top basin floor attachment ring
    top_ring = vert_grid[-1]
    t_center_z = top_ring[0][0].co.z - 0.0015
    basin_verts = []
    for i_r in range(n_r):
        angle = (i_r / n_r) * 2.0 * math.pi
        bx = 0.0035 * math.cos(angle)
        by = 0.0035 * math.sin(angle)
        bv = bm.verts.new((bx, by, t_center_z))
        basin_verts.append(bv)

    for i_r in range(n_r):
        next_r = (i_r + 1) % n_r
        v_outer1 = top_ring[i_r][0]
        v_outer2 = top_ring[next_r][0]
        v_inner2 = basin_verts[next_r]
        v_inner1 = basin_verts[i_r]

        face = bm.faces.new((v_outer1, v_outer2, v_inner2, v_inner1))
        for loop in face.loops:
            loop[color_layer] = (0.1, 0.0, 0.0, 1.0)

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)

    mesh = bpy.data.meshes.new("Starfruit_Body_Mesh")
    bm.to_mesh(mesh)
    bm.free()

    obj = bpy.data.objects.new("Starfruit_Body", mesh)
    bpy.context.collection.objects.link(obj)
    return obj, t_center_z


def generate_stem(basin_z):
    """Generates the twisted stem and sepals mesh."""
    bm = bmesh.new()

    # Sepals (calyx cap at stem base)
    num_sepals = 5
    for s in range(num_sepals):
        s_angle = s * (2.0 * math.pi / num_sepals) + 0.2
        tip_r = 0.007
        tip_x = tip_r * math.cos(s_angle)
        tip_y = tip_r * math.sin(s_angle)
        v_tip = bm.verts.new((tip_x, tip_y, basin_z + 0.0006))

        ang1 = s_angle - 0.35
        ang2 = s_angle + 0.35
        base_r = 0.0028
        v_b1 = bm.verts.new(
            (
                base_r * math.cos(ang1),
                base_r * math.sin(ang1),
                basin_z + 0.001,
            )
        )
        v_b2 = bm.verts.new(
            (
                base_r * math.cos(ang2),
                base_r * math.sin(ang2),
                basin_z + 0.001,
            )
        )

        bm.faces.new((v_b1, v_tip, v_b2))

    # Twisted Stem Tube
    stem_rings = 16
    verts_per_ring = 14
    stem_height = 0.024
    stem_base_z = basin_z + 0.0005

    stem_grid = []
    for sr in range(stem_rings):
        st = sr / (stem_rings - 1)

        bend_x = 0.0032 * math.sin(st * math.pi * 0.75)
        bend_y = 0.0018 * (1.0 - math.cos(st * math.pi * 0.65))
        twist_s = 0.35 * st
        stem_r = 0.0030 * (1.0 - 0.28 * st)
        sz = stem_base_z + st * stem_height

        ring_v = []
        for sv in range(verts_per_ring):
            sa = (sv / verts_per_ring) * 2.0 * math.pi + twist_s
            bark_rib = 1.0 + 0.05 * math.cos(5.0 * sa)
            r_actual = stem_r * bark_rib

            sx = bend_x + r_actual * math.cos(sa)
            sy = bend_y + r_actual * math.sin(sa)
            sz_cut = sz + (0.0008 * (sx - bend_x) / stem_r if st > 0.88 else 0.0)

            vert = bm.verts.new((sx, sy, sz_cut))
            ring_v.append(vert)
        stem_grid.append(ring_v)

    for sr in range(stem_rings - 1):
        r1 = stem_grid[sr]
        r2 = stem_grid[sr + 1]
        nv = len(r1)
        for sv in range(nv):
            next_sv = (sv + 1) % nv
            bm.faces.new((r1[sv], r1[next_sv], r2[next_sv], r2[sv]))

    # Stem top cut face
    top_ring = stem_grid[-1]
    top_center = bm.verts.new(
        (
            sum(v.co.x for v in top_ring) / len(top_ring),
            sum(v.co.y for v in top_ring) / len(top_ring),
            sum(v.co.z for v in top_ring) / len(top_ring),
        )
    )
    for sv in range(len(top_ring)):
        next_sv = (sv + 1) % len(top_ring)
        bm.faces.new((top_center, top_ring[sv], top_ring[next_sv]))

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)

    mesh = bpy.data.meshes.new("Stem_Mesh")
    bm.to_mesh(mesh)
    bm.free()

    obj = bpy.data.objects.new("Stem", mesh)
    bpy.context.collection.objects.link(obj)
    return obj


def build_starfruit():
    """Main execution function to construct complete starfruit model."""
    reset_scene()

    # Generate fruit body and stem
    fruit_obj, basin_z = generate_starfruit_body()
    stem_obj = generate_stem(basin_z)

    # Assign materials
    fruit_mat = create_fruit_material()
    stem_mat = create_stem_material()

    fruit_obj.data.materials.append(fruit_mat)
    stem_obj.data.materials.append(stem_mat)

    # Combine into one object
    bpy.context.view_layer.objects.active = fruit_obj
    fruit_obj.select_set(True)
    stem_obj.select_set(True)
    bpy.ops.object.join()

    fruit_obj.name = "Starfruit"

    # Smooth subdivision modifier
    subsurf = fruit_obj.modifiers.new(name="Subsurf", type="SUBSURF")
    subsurf.levels = 2
    subsurf.render_levels = 2

    bpy.ops.object.shade_smooth()


build_starfruit()
