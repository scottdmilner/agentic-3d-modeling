import math
import random
import bmesh
import bpy
from mathutils import Vector


def clear_scene():
    """Clear all existing objects and data blocks from the scene."""
    if bpy.context.object and bpy.context.object.mode != "OBJECT":
        bpy.ops.object.mode_set(mode="OBJECT")
    bpy.ops.object.select_all(action="SELECT")
    bpy.ops.object.delete(use_global=False)
    for col in (
        bpy.data.meshes,
        bpy.data.curves,
        bpy.data.materials,
        bpy.data.lights,
        bpy.data.cameras,
    ):
        for item in list(col):
            col.remove(item)


def set_bsdf_val(bsdf, name, val):
    """Safely set Principled BSDF input values across Blender versions."""
    if name in bsdf.inputs:
        bsdf.inputs[name].default_value = val


def build_materials():
    """Create procedural materials for the dragonfly model."""
    mats = {}

    # 1. Thorax Material (Metallic Blue-Green Teal)
    m_thorax = bpy.data.materials.new(name="Mat_Thorax")
    m_thorax.use_nodes = True
    bsdf = m_thorax.node_tree.nodes.get("Principled BSDF")
    set_bsdf_val(bsdf, "Base Color", (0.02, 0.45, 0.38, 1.0))
    set_bsdf_val(bsdf, "Roughness", 0.18)
    set_bsdf_val(bsdf, "Metallic", 0.45)
    set_bsdf_val(bsdf, "Coat Weight", 0.60)
    mats["thorax"] = m_thorax

    # 2. Abdomen Material (Segmented Emerald Green)
    m_ab = bpy.data.materials.new(name="Mat_Abdomen")
    m_ab.use_nodes = True
    bsdf = m_ab.node_tree.nodes.get("Principled BSDF")
    set_bsdf_val(bsdf, "Base Color", (0.04, 0.52, 0.18, 1.0))
    set_bsdf_val(bsdf, "Roughness", 0.25)
    set_bsdf_val(bsdf, "Metallic", 0.20)
    mats["abdomen"] = m_ab

    # 3. Compound Eye Material (Glossy Deep Burgundy)
    m_eye = bpy.data.materials.new(name="Mat_Eye")
    m_eye.use_nodes = True
    bsdf = m_eye.node_tree.nodes.get("Principled BSDF")
    set_bsdf_val(bsdf, "Base Color", (0.15, 0.02, 0.04, 1.0))
    set_bsdf_val(bsdf, "Roughness", 0.05)
    set_bsdf_val(bsdf, "Specular IOR Level", 0.90)
    mats["eye"] = m_eye

    # 4. Wing Membrane Material (Translucent with Vertex Color tint)
    m_wing = bpy.data.materials.new(name="Mat_WingMembrane")
    m_wing.use_nodes = True
    tree = m_wing.node_tree
    bsdf = tree.nodes.get("Principled BSDF")

    m_wing.blend_method = "BLEND"
    set_bsdf_val(bsdf, "Transmission Weight", 0.80)
    set_bsdf_val(bsdf, "Alpha", 0.50)
    set_bsdf_val(bsdf, "Roughness", 0.08)

    attr_node = tree.nodes.new(type="ShaderNodeAttribute")
    attr_node.attribute_name = "Color"
    tree.links.new(attr_node.outputs["Color"], bsdf.inputs["Base Color"])
    mats["wing_membrane"] = m_wing

    # 5. Vein Material (Dark Chitin)
    m_vein = bpy.data.materials.new(name="Mat_Vein")
    m_vein.use_nodes = True
    bsdf = m_vein.node_tree.nodes.get("Principled BSDF")
    set_bsdf_val(bsdf, "Base Color", (0.08, 0.05, 0.03, 1.0))
    set_bsdf_val(bsdf, "Roughness", 0.30)
    mats["vein"] = m_vein

    # 6. Fine Thorax Hair Material
    m_hair = bpy.data.materials.new(name="Mat_Hair")
    m_hair.use_nodes = True
    bsdf = m_hair.node_tree.nodes.get("Principled BSDF")
    set_bsdf_val(bsdf, "Base Color", (0.12, 0.09, 0.06, 1.0))
    set_bsdf_val(bsdf, "Roughness", 0.90)
    mats["hair"] = m_hair

    return mats


def create_thorax(materials):
    """Build the bulbous blue-green thorax with organic shape."""
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=32, v_segments=24, radius=0.55)

    for v in bm.verts:
        v.co.x *= 0.85
        v.co.y *= 1.30
        v.co.z *= 1.10

    mesh = bpy.data.meshes.new("ThoraxMesh")
    bm.to_mesh(mesh)
    bm.free()

    obj = bpy.data.objects.new("Thorax", mesh)
    obj.location = (0, 0, 0.05)
    bpy.context.collection.objects.link(obj)
    obj.data.materials.append(materials["thorax"])

    subsurf = obj.modifiers.new(name="Subsurf", type="SUBSURF")
    subsurf.render_levels = 2
    subsurf.levels = 2

    for poly in mesh.polygons:
        poly.use_smooth = True

    return obj


def add_thorax_hairs(thorax_obj, hair_material):
    """Generate fine fuzzy hair curve details on the thorax."""
    hairs_group = bpy.data.objects.new("ThoraxHairsGroup", None)
    bpy.context.collection.objects.link(hairs_group)
    hairs_group.parent = thorax_obj

    random.seed(101)
    num_hairs = 180

    for i in range(num_hairs):
        u = random.uniform(-0.35, 0.35)
        v = random.uniform(-0.50, 0.35)
        w = random.uniform(0.10, 0.55)

        norm = Vector((u / 0.35, v / 0.50, w / 0.55)).normalized()
        start = Vector((u * 0.85, v * 1.30, w * 1.10 + 0.05)) + norm * 0.01

        hair_len = random.uniform(0.05, 0.10)
        curve = bpy.data.curves.new(name=f"Hair_{i}", type="CURVE")
        curve.dimensions = "3D"
        curve.bevel_depth = 0.0012
        curve.bevel_resolution = 1

        spline = curve.splines.new("POLY")
        spline.points.add(1)

        p0 = start
        p1 = start + norm * hair_len + Vector((0, -0.01, 0.02))

        spline.points[0].co = (p0.x, p0.y, p0.z, 1.0)
        spline.points[1].co = (p1.x, p1.y, p1.z, 1.0)

        h_obj = bpy.data.objects.new(f"Hair_{i}", curve)
        h_obj.data.materials.append(hair_material)
        h_obj.parent = hairs_group
        bpy.context.collection.objects.link(h_obj)


def create_head_and_eyes(materials):
    """Build head with prominent hemispherical compound eyes."""
    head_group = bpy.data.objects.new("HeadGroup", None)
    head_group.location = (0, 0.70, 0.12)
    bpy.context.collection.objects.link(head_group)

    # Head Capsule
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=24, v_segments=16, radius=0.25)
    for v in bm.verts:
        v.co.x *= 1.1
        v.co.y *= 0.7
        v.co.z *= 0.8

    h_mesh = bpy.data.meshes.new("HeadMesh")
    bm.to_mesh(h_mesh)
    bm.free()

    h_obj = bpy.data.objects.new("HeadCapsule", h_mesh)
    h_obj.data.materials.append(materials["thorax"])
    h_obj.parent = head_group
    bpy.context.collection.objects.link(h_obj)
    for poly in h_mesh.polygons:
        poly.use_smooth = True

    # Compound Eyes
    for side in [-1, 1]:
        bm_eye = bmesh.new()
        bmesh.ops.create_uvsphere(
            bm_eye, u_segments=24, v_segments=20, radius=0.26
        )
        for v in bm_eye.verts:
            v.co.x *= 0.95
            v.co.y *= 1.10
            v.co.z *= 1.05

        e_mesh = bpy.data.meshes.new(f"EyeMesh_{side}")
        bm_eye.to_mesh(e_mesh)
        bm_eye.free()

        e_obj = bpy.data.objects.new(f"Eye_{side}", e_mesh)
        e_obj.location = (side * 0.20, 0.06, 0.04)
        e_obj.data.materials.append(materials["eye"])
        e_obj.parent = head_group
        bpy.context.collection.objects.link(e_obj)
        for poly in e_mesh.polygons:
            poly.use_smooth = True

    return head_group


def create_abdomen(materials):
    """Build long slender 10-segmented green abdomen tapering to tip."""
    bm = bmesh.new()
    seg_lengths = [0.35, 0.40, 0.42, 0.42, 0.42, 0.42, 0.40, 0.38, 0.35, 0.32]
    radii = [0.26, 0.22, 0.18, 0.15, 0.14, 0.13, 0.12, 0.10, 0.08, 0.06]

    cur_y = -0.60
    for s_i in range(10):
        length = seg_lengths[s_i]
        r_start = radii[s_i]
        r_end = radii[s_i + 1] if s_i < 9 else radii[s_i] * 0.70

        rings = 6
        ring_verts = []

        for r_i in range(rings):
            t = r_i / (rings - 1)
            y = cur_y - t * length
            z = -0.02 * s_i * t
            r = r_start * (1 - t) + r_end * t + math.sin(t * math.pi) * 0.015

            curr_ring = []
            num_rad = 16
            for a_i in range(num_rad):
                ang = 2.0 * math.pi * a_i / num_rad
                x = math.cos(ang) * r
                z_p = z + math.sin(ang) * r * 0.88
                v = bm.verts.new((x, y, z_p))
                curr_ring.append(v)
            ring_verts.append(curr_ring)

        for r_i in range(rings - 1):
            r1 = ring_verts[r_i]
            r2 = ring_verts[r_i + 1]
            for a_i in range(num_rad):
                next_a = (a_i + 1) % num_rad
                bm.faces.new([r1[a_i], r1[next_a], r2[next_a], r2[a_i]])

        cur_y -= length

    mesh = bpy.data.meshes.new("AbdomenMesh")
    bm.to_mesh(mesh)
    bm.free()

    ab_obj = bpy.data.objects.new("Abdomen", mesh)
    ab_obj.data.materials.append(materials["abdomen"])
    bpy.context.collection.objects.link(ab_obj)

    for poly in mesh.polygons:
        poly.use_smooth = True

    subsurf = ab_obj.modifiers.new(name="Subsurf", type="SUBSURF")
    subsurf.render_levels = 1
    subsurf.levels = 1

    return ab_obj


def create_legs(materials):
    """Build 6 jointed spiny legs."""
    legs_group = bpy.data.objects.new("LegsGroup", None)
    bpy.context.collection.objects.link(legs_group)

    leg_cfgs = [
        (-1, (-0.18, 0.30, -0.20), (-0.15, 0.15, -0.30), (0.05, 0.10, -0.30)),
        (1, (0.18, 0.30, -0.20), (0.15, 0.15, -0.30), (-0.05, 0.10, -0.30)),
        (-1, (-0.20, 0.05, -0.20), (-0.20, -0.05, -0.30), (0.08, -0.05, -0.30)),
        (1, (0.20, 0.05, -0.20), (0.20, -0.05, -0.30), (-0.08, -0.05, -0.30)),
        (-1, (-0.20, -0.20, -0.20), (-0.18, -0.20, -0.30), (0.06, -0.10, -0.28)),
        (1, (0.20, -0.20, -0.20), (0.18, -0.20, -0.30), (-0.06, -0.10, -0.28)),
    ]

    for idx, (side, p0_raw, f_vec, t_vec) in enumerate(leg_cfgs):
        p0 = Vector(p0_raw)
        p1 = p0 + Vector(f_vec)
        p2 = p1 + Vector(t_vec)

        curve = bpy.data.curves.new(name=f"Leg_{idx}", type="CURVE")
        curve.dimensions = "3D"
        curve.bevel_depth = 0.018
        curve.bevel_resolution = 2

        spline = curve.splines.new("POLY")
        spline.points.add(2)
        for i, pt in enumerate([p0, p1, p2]):
            spline.points[i].co = (pt.x, pt.y, pt.z, 1.0)

        l_obj = bpy.data.objects.new(f"Leg_{idx}", curve)
        l_obj.data.materials.append(materials["vein"])
        l_obj.parent = legs_group
        bpy.context.collection.objects.link(l_obj)


def build_single_wing_mesh(is_hindwing, materials):
    """Build mesh & vein network for a single RIGHT wing extending in +X direction."""
    wing_len = 3.8 if is_hindwing else 4.2
    wing_w = 1.20 if is_hindwing else 0.90

    nu, nv = 20, 8
    grid = []

    for u_i in range(nu):
        u = u_i / (nu - 1)
        x = u * wing_len

        if is_hindwing:
            chord = wing_w * math.sin(math.pi * (u**0.65)) * (1.2 - 0.4 * u)
        else:
            chord = wing_w * math.sin(math.pi * (u**0.60)) * (1.05 - 0.2 * u)

        y_lead = 0.25 * chord
        y_trail = -0.75 * chord

        col = []
        for v_i in range(nv):
            v = (v_i / (nv - 1)) * 2.0 - 1.0
            y = y_lead if v >= 0 else y_trail * (-v)
            z = 0.02 * math.sin(v * math.pi) * math.sin(u * math.pi)
            col.append(Vector((x, y, z)))
        grid.append(col)

    # Membrane Mesh
    bm = bmesh.new()
    bm_verts = []
    for u_i in range(nu):
        col_v = []
        for v_i in range(nv):
            col_v.append(bm.verts.new(grid[u_i][v_i]))
        bm_verts.append(col_v)

    for u_i in range(nu - 1):
        for v_i in range(nv - 1):
            bm.faces.new(
                [
                    bm_verts[u_i][v_i],
                    bm_verts[u_i + 1][v_i],
                    bm_verts[u_i + 1][v_i + 1],
                    bm_verts[u_i][v_i + 1],
                ]
            )

    mesh = bpy.data.meshes.new("WingMembraneMesh")
    bm.to_mesh(mesh)
    bm.free()

    # Vertex Colors for Golden Amber Edges & Pterostigma
    if hasattr(mesh, "color_attributes"):
        col_attr = mesh.color_attributes.new(
            name="Color", type="FLOAT_COLOR", domain="POINT"
        )
        for i, vert in enumerate(mesh.vertices):
            x_norm = vert.co.x / wing_len
            y_norm = vert.co.y / wing_w

            is_ptero = (0.75 <= x_norm <= 0.86) and (y_norm > 0.12)
            is_amber_edge = (abs(y_norm) > 0.20) or (x_norm > 0.70)

            if is_ptero:
                col_attr.data[i].color = (0.05, 0.03, 0.02, 1.0)
            elif is_amber_edge:
                col_attr.data[i].color = (0.85, 0.55, 0.18, 0.90)
            else:
                col_attr.data[i].color = (0.95, 0.92, 0.82, 0.35)

    m_obj = bpy.data.objects.new("WingMembrane", mesh)
    m_obj.data.materials.append(materials["wing_membrane"])
    for poly in mesh.polygons:
        poly.use_smooth = True

    # Vein Overlay (Thin Wireframe)
    bm_v = bmesh.new()
    v_verts = []
    for u_i in range(nu):
        col_v = []
        for v_i in range(nv):
            col_v.append(bm_v.verts.new(grid[u_i][v_i]))
        v_verts.append(col_v)

    faces = []
    for u_i in range(nu - 1):
        for v_i in range(nv - 1):
            f = bm_v.faces.new(
                [
                    v_verts[u_i][v_i],
                    v_verts[u_i + 1][v_i],
                    v_verts[u_i + 1][v_i + 1],
                    v_verts[u_i][v_i + 1],
                ]
            )
            faces.append(f)

    bmesh.ops.poke(bm_v, faces=faces[::2])

    v_mesh = bpy.data.meshes.new("WingVeinMesh")
    bm_v.to_mesh(v_mesh)
    bm_v.free()

    v_obj = bpy.data.objects.new("WingVeinCells", v_mesh)
    v_obj.data.materials.append(materials["vein"])

    wire = v_obj.modifiers.new(name="Wireframe", type="WIREFRAME")
    wire.thickness = 0.0012
    wire.use_replace = True

    # Major Leading Edge Vein
    c_data = bpy.data.curves.new(name="MainVein", type="CURVE")
    c_data.dimensions = "3D"
    c_data.bevel_depth = 0.008
    c_data.bevel_resolution = 2

    spline = c_data.splines.new("POLY")
    spline.points.add(nu - 1)
    for u_i in range(nu):
        pos = grid[u_i][nv - 1]
        spline.points[u_i].co = (pos.x, pos.y, pos.z, 1.0)

    main_v_obj = bpy.data.objects.new("MainVeinObj", c_data)
    main_v_obj.data.materials.append(materials["vein"])

    # Parent Group
    wing_root = bpy.data.objects.new("WingRoot", None)
    bpy.context.collection.objects.link(wing_root)
    bpy.context.collection.objects.link(m_obj)
    bpy.context.collection.objects.link(v_obj)
    bpy.context.collection.objects.link(main_v_obj)

    m_obj.parent = wing_root
    v_obj.parent = wing_root
    main_v_obj.parent = wing_root

    return wing_root


def create_wings(dragonfly_root, materials):
    """Create all four translucent wings properly positioned and mirrored."""
    wing_specs = [
        # (is_hindwing, is_left, pos, rot_euler)
        (
            False,
            False,
            (0.18, 0.22, 0.28),
            (math.radians(-5), math.radians(8), math.radians(-10)),
        ),
        (
            False,
            True,
            (-0.18, 0.22, 0.28),
            (math.radians(-5), math.radians(-8), math.radians(10)),
        ),
        (
            True,
            False,
            (0.18, -0.10, 0.22),
            (math.radians(-8), math.radians(6), math.radians(-22)),
        ),
        (
            True,
            True,
            (-0.18, -0.10, 0.22),
            (math.radians(-8), math.radians(-6), math.radians(22)),
        ),
    ]

    for is_hind, is_left, pos, rot in wing_specs:
        wing_obj = build_single_wing_mesh(is_hind, materials)
        wing_obj.location = pos
        wing_obj.rotation_euler = rot

        if is_left:
            wing_obj.scale.x = -1.0  # Mirror properly across X axis

        wing_obj.parent = dragonfly_root


def assemble_dragonfly():
    """Main function to construct and assemble the full dragonfly model."""
    clear_scene()

    materials = build_materials()

    dragonfly_root = bpy.data.objects.new("Dragonfly", None)
    bpy.context.collection.objects.link(dragonfly_root)

    thorax = create_thorax(materials)
    thorax.parent = dragonfly_root

    add_thorax_hairs(thorax, materials["hair"])

    head = create_head_and_eyes(materials)
    head.parent = dragonfly_root

    abdomen = create_abdomen(materials)
    abdomen.parent = dragonfly_root

    create_legs(materials)
    create_wings(dragonfly_root, materials)

    bpy.context.view_layer.objects.active = dragonfly_root


assemble_dragonfly()