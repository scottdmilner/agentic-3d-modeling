import math
import bmesh
import bpy
from mathutils import Matrix, Vector


def clear_scene():
    bpy.ops.object.select_all(action="SELECT")
    bpy.ops.object.delete(use_global=False)


def create_patchwork_materials():
    mats = {}

    # 1. Peach-Pink Base (Dominant Background)
    m_peach = bpy.data.materials.new(name="Mat_PeachPink")
    m_peach.use_nodes = True
    bsdf = m_peach.node_tree.nodes.get("Principled BSDF")
    bsdf.inputs["Base Color"].default_value = (0.94, 0.54, 0.48, 1.0)
    bsdf.inputs["Roughness"].default_value = 0.65
    if "Subsurface Weight" in bsdf.inputs:
        bsdf.inputs["Subsurface Weight"].default_value = 0.05
    if "Sheen Weight" in bsdf.inputs:
        bsdf.inputs["Sheen Weight"].default_value = 0.4
    mats[0] = m_peach

    # Helper for procedural dot materials
    def build_dot_material(name, base_color, dot_color, scale, dot_radius):
        mat = bpy.data.materials.new(name=name)
        mat.use_nodes = True
        nt = mat.node_tree
        nt.nodes.clear()

        out_node = nt.nodes.new("ShaderNodeOutputMaterial")
        bsdf_node = nt.nodes.new("ShaderNodeBsdfPrincipled")
        bsdf_node.inputs["Roughness"].default_value = 0.65
        if "Sheen Weight" in bsdf_node.inputs:
            bsdf_node.inputs["Sheen Weight"].default_value = 0.3

        tex_coord = nt.nodes.new("ShaderNodeTexCoord")
        mapping = nt.nodes.new("ShaderNodeMapping")
        mapping.inputs["Scale"].default_value = (scale, scale, scale)

        vec_frac = nt.nodes.new("ShaderNodeVectorMath")
        vec_frac.operation = "FRACTION"

        vec_sub = nt.nodes.new("ShaderNodeVectorMath")
        vec_sub.operation = "SUBTRACT"
        vec_sub.inputs[1].default_value = (0.5, 0.5, 0.5)

        vec_len = nt.nodes.new("ShaderNodeVectorMath")
        vec_len.operation = "LENGTH"

        math_less = nt.nodes.new("ShaderNodeMath")
        math_less.operation = "LESS_THAN"
        math_less.inputs[1].default_value = dot_radius

        mix_col = nt.nodes.new("ShaderNodeMix")
        try:
            mix_col.data_type = "RGBA"
        except AttributeError:
            pass

        # Set mix color inputs safely across Blender versions
        if "A" in mix_col.inputs:
            mix_col.inputs["A"].default_value = base_color
            mix_col.inputs["B"].default_value = dot_color
        elif "Color1" in mix_col.inputs:
            mix_col.inputs["Color1"].default_value = base_color
            mix_col.inputs["Color2"].default_value = dot_color
        else:
            mix_col.inputs[6].default_value = base_color
            mix_col.inputs[7].default_value = dot_color

        fac_socket = (
            mix_col.inputs["Factor"]
            if "Factor" in mix_col.inputs
            else mix_col.inputs[0]
        )
        res_socket = (
            mix_col.outputs["Result"]
            if "Result" in mix_col.outputs
            else mix_col.outputs[0]
        )

        nt.links.new(tex_coord.outputs["UV"], mapping.inputs["Vector"])
        nt.links.new(mapping.outputs["Vector"], vec_frac.inputs[0])
        nt.links.new(vec_frac.outputs["Vector"], vec_sub.inputs[0])
        nt.links.new(vec_sub.outputs["Vector"], vec_len.inputs[0])
        nt.links.new(vec_len.outputs["Value"], math_less.inputs[0])
        nt.links.new(math_less.outputs["Value"], fac_socket)
        nt.links.new(res_socket, bsdf_node.inputs["Base Color"])
        nt.links.new(bsdf_node.outputs["BSDF"], out_node.inputs["Surface"])
        return mat

    # 2. Lavender Polka Dot Print
    mats[1] = build_dot_material(
        "Mat_Lavender_Dot",
        base_color=(0.71, 0.59, 0.82, 1.0),
        dot_color=(0.96, 0.94, 0.90, 1.0),
        scale=20.0,
        dot_radius=0.22,
    )

    # 3. Blue Dotted Block
    mats[2] = build_dot_material(
        "Mat_Blue_Dot",
        base_color=(0.48, 0.68, 0.82, 1.0),
        dot_color=(0.95, 0.96, 0.98, 1.0),
        scale=28.0,
        dot_radius=0.18,
    )

    # 4. Cream Square
    m_cream = bpy.data.materials.new(name="Mat_Cream")
    m_cream.use_nodes = True
    bsdf_c = m_cream.node_tree.nodes.get("Principled BSDF")
    bsdf_c.inputs["Base Color"].default_value = (0.95, 0.91, 0.83, 1.0)
    bsdf_c.inputs["Roughness"].default_value = 0.7
    mats[3] = m_cream

    # 5. Pale Pink Solid
    m_palepink = bpy.data.materials.new(name="Mat_PalePink")
    m_palepink.use_nodes = True
    bsdf_p = m_palepink.node_tree.nodes.get("Principled BSDF")
    bsdf_p.inputs["Base Color"].default_value = (0.93, 0.72, 0.76, 1.0)
    bsdf_p.inputs["Roughness"].default_value = 0.65
    mats[4] = m_palepink

    # 6. Piping / Border Accent Trim
    m_piping = bpy.data.materials.new(name="Mat_Piping")
    m_piping.use_nodes = True
    bsdf_trim = m_piping.node_tree.nodes.get("Principled BSDF")
    bsdf_trim.inputs["Base Color"].default_value = (0.96, 0.93, 0.86, 1.0)
    bsdf_trim.inputs["Roughness"].default_value = 0.45
    mats[5] = m_piping

    return mats


def get_surf_data(cx, cy, u, v, COLS=6, ROWS=8, layer="top"):
    """Calculates 3D position and normal for the comforter surface, including folded cuff and padding puffiness."""
    x_local = -0.90 + (cx + u) * 0.30
    y_unrolled = -1.12 + (cy + v) * 0.28

    # Folded border strip logic along top short end (Rows 6 & 7 turn over)
    y_fold_start = 0.56
    if y_unrolled <= y_fold_start:
        base_y = y_unrolled
        base_z = 0.0
        normal = Vector((0.0, 0.0, 1.0))
    else:
        s = y_unrolled - y_fold_start
        s_bend = 0.14
        R = 0.042
        if s <= s_bend:
            theta = (s / s_bend) * math.pi
            base_y = y_fold_start + R * math.sin(theta)
            base_z = R * (1.0 - math.cos(theta))
            normal = Vector((0.0, math.sin(theta), -math.cos(theta)))
        else:
            d = s - s_bend
            base_y = y_fold_start - d
            base_z = 2.0 * R
            normal = Vector((0.0, 0.0, 1.0))

    # Pillow padding profile per quilt patch cell
    pu = math.sin(math.pi * u)
    pv = math.sin(math.pi * v)
    puff = ((pu * pv) ** 1.3) * 0.026

    # Soft organic bed surface waves/folds
    wave = 0.007 * math.sin(3.2 * x_local) * math.cos(2.4 * base_y)
    wave += 0.004 * math.sin(6.0 * x_local + 3.5 * base_y)

    if layer == "top":
        pos = (
            Vector((x_local, base_y, base_z))
            + normal * (puff + wave)
            + Vector((0.0, 0.0, 0.016))
        )
    else:
        pos = Vector((x_local, base_y, base_z)) - normal * (
            0.016 + puff * 0.25
        ) + Vector((0.0, 0.0, wave))

    return pos, normal


def create_piping_border(mats):
    COLS, ROWS = 6, 8
    SUB_X, SUB_Y = 6, 6
    tot_u = COLS * SUB_X
    tot_v = ROWS * SUB_Y

    points = []
    # Bottom edge
    for ix in range(tot_u):
        cx = min(ix // SUB_X, COLS - 1)
        u = (ix - cx * SUB_X) / float(SUB_X)
        pos, _ = get_surf_data(cx, 0, u, 0.0, COLS, ROWS, layer="top")
        points.append(pos)

    # Right edge
    for iy in range(tot_v):
        cy = min(iy // SUB_Y, ROWS - 1)
        v = (iy - cy * SUB_Y) / float(SUB_Y)
        pos, _ = get_surf_data(COLS - 1, cy, 1.0, v, COLS, ROWS, layer="top")
        points.append(pos)

    # Top edge
    for ix in range(tot_u, 0, -1):
        cx = min((ix - 1) // SUB_X, COLS - 1)
        u = (ix - cx * SUB_X) / float(SUB_X)
        pos, _ = get_surf_data(cx, ROWS - 1, u, 1.0, COLS, ROWS, layer="top")
        points.append(pos)

    # Left edge
    for iy in range(tot_v, 0, -1):
        cy = min((iy - 1) // SUB_Y, ROWS - 1)
        v = (iy - cy * SUB_Y) / float(SUB_Y)
        pos, _ = get_surf_data(0, cy, 0.0, v, COLS, ROWS, layer="top")
        points.append(pos)

    curve_data = bpy.data.curves.new(name="PipingCurve", type="CURVE")
    curve_data.dimensions = "3D"
    curve_data.bevel_depth = 0.007
    curve_data.bevel_resolution = 3

    spline = curve_data.splines.new("POLY")
    spline.use_cyclic_u = True
    spline.points.add(len(points) - 1)

    for i, p in enumerate(points):
        spline.points[i].co = (p.x, p.y, p.z, 1.0)

    piping_obj = bpy.data.objects.new("PipingTrim", curve_data)
    bpy.context.collection.objects.link(piping_obj)
    piping_obj.data.materials.append(mats[5])
    return piping_obj


def create_quilt_stitches(mats):
    COLS, ROWS = 6, 8
    bm = bmesh.new()
    stitch_len = 0.010
    stitch_rad = 0.0012

    def add_dash(p1, p2):
        mid = (p1 + p2) * 0.5
        dir_v = p2 - p1
        if dir_v.length < 1e-5:
            return
        dir_v.normalize()

        rot = Vector((0, 0, 1)).rotation_difference(dir_v)
        mat = (
            Matrix.Translation(mid + Vector((0, 0, 0.0012)))
            @ rot.to_matrix().to_4x4()
        )

        v_pairs = []
        n_sides = 4
        for i in range(n_sides):
            angle = i * (2.0 * math.pi / n_sides) + math.pi / 4.0
            x = math.cos(angle) * stitch_rad
            y = math.sin(angle) * stitch_rad
            vb = mat @ Vector((x, y, -stitch_len * 0.5))
            vt = mat @ Vector((x, y, stitch_len * 0.5))
            v_pairs.append((bm.verts.new(vb), bm.verts.new(vt)))

        for i in range(n_sides):
            ni = (i + 1) % n_sides
            v0b, v0t = v_pairs[i]
            v1b, v1t = v_pairs[ni]
            bm.faces.new((v0b, v1b, v1t, v0t))

    # Seam lines along X grid
    for cx in range(1, COLS):
        for cy in range(ROWS):
            steps = 10
            for s in range(steps):
                v0 = s / float(steps)
                v1 = min((s + 0.55) / float(steps), 1.0)
                p1, _ = get_surf_data(cx, cy, 0.0, v0, COLS, ROWS, layer="top")
                p2, _ = get_surf_data(cx, cy, 0.0, v1, COLS, ROWS, layer="top")
                add_dash(p1, p2)

    # Seam lines along Y grid
    for cy in range(1, ROWS):
        for cx in range(COLS):
            steps = 10
            for s in range(steps):
                u0 = s / float(steps)
                u1 = min((s + 0.55) / float(steps), 1.0)
                p1, _ = get_surf_data(cx, cy, u0, 0.0, COLS, ROWS, layer="top")
                p2, _ = get_surf_data(cx, cy, u1, 0.0, COLS, ROWS, layer="top")
                add_dash(p1, p2)

    mesh = bpy.data.meshes.new("StitchesMesh")
    bm.to_mesh(mesh)
    bm.free()

    stitch_obj = bpy.data.objects.new("QuiltStitches", mesh)
    bpy.context.collection.objects.link(stitch_obj)
    stitch_obj.data.materials.append(mats[3])
    return stitch_obj


def main():
    clear_scene()

    mats = create_patchwork_materials()

    COLS, ROWS = 6, 8
    SUB_X, SUB_Y = 6, 6

    # Patchwork layout: 0=Peach-Pink (Dominant), 1=Lavender Dot, 2=Blue Dot, 3=Cream, 4=Pale Pink
    layout = [
        [0, 1, 0, 3, 2, 0],  # Row 0
        [3, 0, 4, 0, 1, 4],  # Row 1
        [0, 2, 0, 1, 0, 3],  # Row 2
        [1, 0, 3, 4, 2, 0],  # Row 3
        [0, 4, 1, 0, 0, 1],  # Row 4
        [2, 0, 0, 3, 4, 0],  # Row 5
        [1, 3, 0, 2, 1, 3],  # Row 6 (Folded Cuff)
        [0, 2, 4, 0, 3, 0],  # Row 7 (Folded Cuff)
    ]

    mesh = bpy.data.meshes.new("ComforterMesh")
    comforter_obj = bpy.data.objects.new("Comforter", mesh)
    bpy.context.collection.objects.link(comforter_obj)

    for i in range(len(mats)):
        comforter_obj.data.materials.append(mats[i])

    bm = bmesh.new()
    uv_layer = bm.loops.layers.uv.new("UVMap")

    tot_u = COLS * SUB_X
    tot_v = ROWS * SUB_Y

    top_grid = {}
    bot_grid = {}

    for ix in range(tot_u + 1):
        cx = min(ix // SUB_X, COLS - 1)
        u_cell = (ix - cx * SUB_X) / float(SUB_X)
        if ix == tot_u:
            cx = COLS - 1
            u_cell = 1.0

        for iy in range(tot_v + 1):
            cy = min(iy // SUB_Y, ROWS - 1)
            v_cell = (iy - cy * SUB_Y) / float(SUB_Y)
            if iy == tot_v:
                cy = ROWS - 1
                v_cell = 1.0

            pos_t, _ = get_surf_data(
                cx, cy, u_cell, v_cell, COLS, ROWS, layer="top"
            )
            pos_b, _ = get_surf_data(
                cx, cy, u_cell, v_cell, COLS, ROWS, layer="bottom"
            )

            top_grid[(ix, iy)] = bm.verts.new(pos_t)
            bot_grid[(ix, iy)] = bm.verts.new(pos_b)

    # Build Top Faces with patchwork material assignment & UV mapping
    for ix in range(tot_u):
        cx = min(ix // SUB_X, COLS - 1)
        for iy in range(tot_v):
            cy = min(iy // SUB_Y, ROWS - 1)
            mat_idx = layout[cy][cx]

            v0 = top_grid[(ix, iy)]
            v1 = top_grid[(ix + 1, iy)]
            v2 = top_grid[(ix + 1, iy + 1)]
            v3 = top_grid[(ix, iy + 1)]

            face = bm.faces.new((v0, v1, v2, v3))
            face.material_index = mat_idx

            u0 = (ix % SUB_X) / float(SUB_X)
            u1 = ((ix % SUB_X) + 1) / float(SUB_X)
            v0_u = (iy % SUB_Y) / float(SUB_Y)
            v1_u = ((iy % SUB_Y) + 1) / float(SUB_Y)

            for loop in face.loops:
                if loop.vert == v0:
                    loop[uv_layer].uv = (u0, v0_u)
                elif loop.vert == v1:
                    loop[uv_layer].uv = (u1, v0_u)
                elif loop.vert == v2:
                    loop[uv_layer].uv = (u1, v1_u)
                elif loop.vert == v3:
                    loop[uv_layer].uv = (u0, v1_u)

    # Build Bottom Faces
    for ix in range(tot_u):
        for iy in range(tot_v):
            v0 = bot_grid[(ix, iy)]
            v1 = bot_grid[(ix + 1, iy)]
            v2 = bot_grid[(ix + 1, iy + 1)]
            v3 = bot_grid[(ix, iy + 1)]

            face = bm.faces.new((v0, v3, v2, v1))
            face.material_index = 0

    # Build Rim / Side Faces
    for ix in range(tot_u):
        f1 = bm.faces.new(
            (
                top_grid[(ix, 0)],
                bot_grid[(ix, 0)],
                bot_grid[(ix + 1, 0)],
                top_grid[(ix + 1, 0)],
            )
        )
        f1.material_index = 5
        f2 = bm.faces.new(
            (
                top_grid[(ix, tot_v)],
                top_grid[(ix + 1, tot_v)],
                bot_grid[(ix + 1, tot_v)],
                bot_grid[(ix, tot_v)],
            )
        )
        f2.material_index = 5

    for iy in range(tot_v):
        f1 = bm.faces.new(
            (
                top_grid[(0, iy)],
                top_grid[(0, iy + 1)],
                bot_grid[(0, iy + 1)],
                bot_grid[(0, iy)],
            )
        )
        f1.material_index = 5
        f2 = bm.faces.new(
            (
                top_grid[(tot_u, iy)],
                bot_grid[(tot_u, iy)],
                bot_grid[(tot_u, iy + 1)],
                top_grid[(tot_u, iy + 1)],
            )
        )
        f2.material_index = 5

    bm.to_mesh(mesh)
    bm.free()

    for p in mesh.polygons:
        p.use_smooth = True

    # Soft padded subdivision modifier
    subsurf = comforter_obj.modifiers.new(name="Subsurf", type="SUBSURF")
    subsurf.levels = 2
    subsurf.render_levels = 2

    # Attach Piping Trim & Quilt Stitching Assembly
    piping_obj = create_piping_border(mats)
    piping_obj.parent = comforter_obj

    stitches_obj = create_quilt_stitches(mats)
    stitches_obj.parent = comforter_obj

    # Studio Lights & Top-Down Camera framing
    cam_data = bpy.data.cameras.new("TopDownCam")
    cam_obj = bpy.data.objects.new("MainCamera", cam_data)
    bpy.context.collection.objects.link(cam_obj)
    cam_obj.location = (0.0, -1.35, 2.35)
    cam_obj.rotation_euler = (math.radians(32.0), 0.0, 0.0)

    light_data = bpy.data.lights.new(name="MainLight", type="SUN")
    light_data.energy = 3.5
    light_data.color = (1.0, 0.96, 0.92)
    light_obj = bpy.data.objects.new("MainLight", light_data)
    bpy.context.collection.objects.link(light_obj)
    light_obj.location = (2.0, -2.0, 4.0)
    light_obj.rotation_euler = (
        math.radians(35.0),
        math.radians(15.0),
        math.radians(-10.0),
    )

    fill_light_data = bpy.data.lights.new(name="FillLight", type="SUN")
    fill_light_data.energy = 1.5
    fill_light_data.color = (0.90, 0.94, 1.0)
    fill_light_obj = bpy.data.objects.new("FillLight", fill_light_data)
    bpy.context.collection.objects.link(fill_light_obj)
    fill_light_obj.location = (-2.0, 1.0, 3.0)


main()
