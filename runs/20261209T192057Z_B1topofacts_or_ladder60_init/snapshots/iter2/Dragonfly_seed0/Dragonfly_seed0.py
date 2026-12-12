import math
import random
import bmesh
import bpy
from mathutils import Euler, Matrix, Vector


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
    """Create and return procedural materials for the dragonfly model."""
    mats = {}

    # 1. Thorax Material (Metallic Blue-Green Teal with sheen)
    m_thorax = bpy.data.materials.new(name="Mat_Thorax")
    m_thorax.use_nodes = True
    bsdf = m_thorax.node_tree.nodes.get("Principled BSDF")
    set_bsdf_val(bsdf, "Base Color", (0.02, 0.44, 0.38, 1.0))
    set_bsdf_val(bsdf, "Roughness", 0.22)
    set_bsdf_val(bsdf, "Metallic", 0.40)
    set_bsdf_val(bsdf, "Coat Weight", 0.50)
    mats["thorax"] = m_thorax

    # 2. Abdomen Material (Emerald Green)
    m_ab = bpy.data.materials.new(name="Mat_Abdomen")
    m_ab.use_nodes = True
    bsdf = m_ab.node_tree.nodes.get("Principled BSDF")
    set_bsdf_val(bsdf, "Base Color", (0.05, 0.50, 0.18, 1.0))
    set_bsdf_val(bsdf, "Roughness", 0.28)
    set_bsdf_val(bsdf, "Metallic", 0.15)
    mats["abdomen"] = m_ab

    # 3. Compound Eye Material (Dark Glossy Burgundy / Black)
    m_eye = bpy.data.materials.new(name="Mat_Eye")
    m_eye.use_nodes = True
    bsdf = m_eye.node_tree.nodes.get("Principled BSDF")
    set_bsdf_val(bsdf, "Base Color", (0.07, 0.02, 0.03, 1.0))
    set_bsdf_val(bsdf, "Roughness", 0.06)
    set_bsdf_val(bsdf, "Specular IOR Level", 0.85)
    mats["eye"] = m_eye

    # 4. Wing Membrane Material (Translucent with Vertex Color tinting)
    m_wing = bpy.data.materials.new(name="Mat_WingMembrane")
    m_wing.use_nodes = True
    tree = m_wing.node_tree
    bsdf = tree.nodes.get("Principled BSDF")

    m_wing.blend_method = "BLEND"
    set_bsdf_val(bsdf, "Transmission Weight", 0.85)
    set_bsdf_val(bsdf, "Alpha", 0.60)
    set_bsdf_val(bsdf, "Roughness", 0.12)
    set_bsdf_val(bsdf, "Base Color", (0.88, 0.82, 0.72, 1.0))

    attr_node = tree.nodes.new(type="ShaderNodeAttribute")
    attr_node.attribute_name = "Color"
    tree.links.new(attr_node.outputs["Color"], bsdf.inputs["Base Color"])
    mats["wing_membrane"] = m_wing

    # 5. Vein & Leg Material (Dark Brown/Black Chitin)
    m_vein = bpy.data.materials.new(name="Mat_Vein")
    m_vein.use_nodes = True
    bsdf = m_vein.node_tree.nodes.get("Principled BSDF")
    set_bsdf_val(bsdf, "Base Color", (0.05, 0.04, 0.03, 1.0))
    set_bsdf_val(bsdf, "Roughness", 0.35)
    mats["vein"] = m_vein

    # 6. Thorax Hair Material
    m_hair = bpy.data.materials.new(name="Mat_Hair")
    m_hair.use_nodes = True
    bsdf = m_hair.node_tree.nodes.get("Principled BSDF")
    set_bsdf_val(bsdf, "Base Color", (0.04, 0.03, 0.02, 1.0))
    set_bsdf_val(bsdf, "Roughness", 0.85)
    mats["hair"] = m_hair

    return mats


def create_quad_sphere(bm, radius=1.0, cuts=4):
    """Generates a perfectly round sphere with 100% clean quad topology (no triangle poles)."""
    bmesh.ops.create_cube(bm, size=2.0)
    bmesh.ops.subdivide_edges(bm, edges=list(bm.edges), cuts=cuts, use_grid_fill=True)
    for v in bm.verts:
        if v.co.length_squared > 0:
            v.co = v.co.normalized() * radius


def create_thorax(materials):
    """Build the bulbous blue-green thorax with organic contours using quad topology."""
    bm = bmesh.new()
    create_quad_sphere(bm, radius=0.6, cuts=4)

    for v in bm.verts:
        v.co.x *= 0.85
        v.co.y *= 1.25
        v.co.z *= 1.15

        y, z = v.co.y, v.co.z
        angle = math.radians(12)
        v.co.y = y * math.cos(angle) - z * math.sin(angle)
        v.co.z = y * math.sin(angle) + z * math.cos(angle)

    mesh = bpy.data.meshes.new("ThoraxMesh")
    bm.to_mesh(mesh)
    bm.free()

    obj = bpy.data.objects.new("Thorax", mesh)
    obj.location = (0, 0, 0.1)
    bpy.context.collection.objects.link(obj)

    obj.data.materials.append(materials["thorax"])

    subsurf = obj.modifiers.new(name="Subsurf", type="SUBSURF")
    subsurf.render_levels = 2
    subsurf.levels = 2

    for poly in mesh.polygons:
        poly.use_smooth = True

    return obj


def add_thorax_hairs(thorax_obj, hair_material):
    """Generate fine hair-like geometry curves on the thorax surface."""
    hairs_group = bpy.data.objects.new("ThoraxHairsGroup", None)
    bpy.context.collection.objects.link(hairs_group)
    hairs_group.parent = thorax_obj

    random.seed(42)
    num_hairs = 200

    for i in range(num_hairs):
        u = random.uniform(-0.40, 0.40)
        v = random.uniform(-0.50, 0.40)
        w = random.uniform(0.15, 0.60)

        normal = Vector((u / 0.40, v / 0.50, w / 0.60)).normalized()
        start_pt = Vector(
            (u * 0.85, v * 1.25 + 0.05, w * 1.15 + 0.10)
        ) + normal * 0.02

        hair_len = random.uniform(0.08, 0.16)
        curve_data = bpy.data.curves.new(name=f"HairCurve_{i}", type="CURVE")
        curve_data.dimensions = "3D"
        curve_data.bevel_depth = 0.003
        curve_data.bevel_resolution = 1

        spline = curve_data.splines.new("POLY")
        spline.points.add(2)

        p0 = start_pt
        p1 = start_pt + (normal + Vector((0, -0.2, 0.3))).normalized() * (
            hair_len * 0.5
        )
        p2 = start_pt + (normal + Vector((0, -0.4, 0.1))).normalized() * hair_len

        spline.points[0].co = (p0.x, p0.y, p0.z, 1.0)
        spline.points[1].co = (p1.x, p1.y, p1.z, 1.0)
        spline.points[2].co = (p2.x, p2.y, p2.z, 1.0)

        hair_obj = bpy.data.objects.new(f"Hair_{i}", curve_data)
        hair_obj.data.materials.append(hair_material)
        hair_obj.parent = hairs_group
        bpy.context.collection.objects.link(hair_obj)

    return hairs_group


def create_head_and_eyes(materials):
    """Build head capsule, large compound eyes, antennae, and mouthparts using quad topology."""
    head_group = bpy.data.objects.new("HeadGroup", None)
    head_group.location = (0, 0.72, 0.20)
    bpy.context.collection.objects.link(head_group)

    # 1. Head Capsule Base (Quad Sphere)
    bm = bmesh.new()
    create_quad_sphere(bm, radius=0.30, cuts=4)
    for v in bm.verts:
        v.co.x *= 1.10
        v.co.y *= 0.75
        v.co.z *= 0.85

    head_mesh = bpy.data.meshes.new("HeadMesh")
    bm.to_mesh(head_mesh)
    bm.free()

    head_obj = bpy.data.objects.new("HeadCapsule", head_mesh)
    head_obj.data.materials.append(materials["thorax"])
    head_obj.parent = head_group
    bpy.context.collection.objects.link(head_obj)

    for poly in head_mesh.polygons:
        poly.use_smooth = True

    # 2. Large Compound Eyes (Left & Right - Quad Spheres)
    for side in [-1, 1]:
        eye_bm = bmesh.new()
        create_quad_sphere(eye_bm, radius=0.28, cuts=4)
        for v in eye_bm.verts:
            v.co.x *= 0.95
            v.co.y *= 1.15
            v.co.z *= 1.10

        eye_mesh = bpy.data.meshes.new(f"EyeMesh_{'L' if side == -1 else 'R'}")
        eye_bm.to_mesh(eye_mesh)
        eye_bm.free()

        eye_obj = bpy.data.objects.new(
            f"Eye_{'L' if side == -1 else 'R'}", eye_mesh
        )
        eye_obj.location = (side * 0.22, 0.05, 0.05)
        eye_obj.rotation_euler = (
            math.radians(10),
            math.radians(side * 15),
            math.radians(side * -10),
        )
        eye_obj.data.materials.append(materials["eye"])
        eye_obj.parent = head_group
        bpy.context.collection.objects.link(eye_obj)

        for poly in eye_mesh.polygons:
            poly.use_smooth = True

    # 3. Short Antennae
    for side in [-1, 1]:
        ant_curve = bpy.data.curves.new(
            name=f"Antenna_{'L' if side == -1 else 'R'}", type="CURVE"
        )
        ant_curve.dimensions = "3D"
        ant_curve.bevel_depth = 0.006
        ant_curve.bevel_resolution = 1

        spline = ant_curve.splines.new("POLY")
        spline.points.add(2)

        p0 = Vector((side * 0.08, 0.22, 0.12))
        p1 = Vector((side * 0.12, 0.32, 0.22))
        p2 = Vector((side * 0.15, 0.40, 0.28))

        spline.points[0].co = (p0.x, p0.y, p0.z, 1.0)
        spline.points[1].co = (p1.x, p1.y, p1.z, 1.0)
        spline.points[2].co = (p2.x, p2.y, p2.z, 1.0)

        ant_obj = bpy.data.objects.new(
            f"Antenna_{'L' if side == -1 else 'R'}", ant_curve
        )
        ant_obj.data.materials.append(materials["vein"])
        ant_obj.parent = head_group
        bpy.context.collection.objects.link(ant_obj)

    # 4. Mouthparts (Quad-based Tapered Box)
    mouth_bm = bmesh.new()
    bmesh.ops.create_cube(mouth_bm, size=1.0)
    bmesh.ops.subdivide_edges(mouth_bm, edges=list(mouth_bm.edges), cuts=1, use_grid_fill=True)
    for v in mouth_bm.verts:
        t = (v.co.z + 0.5)  # 0 at bottom, 1 at top
        r = 0.12 * t + 0.04 * (1.0 - t)
        v.co.x *= r
        v.co.y *= r
        v.co.z = (v.co.z - 0.5) * 0.18

    mouth_mesh = bpy.data.meshes.new("MouthMesh")
    mouth_bm.to_mesh(mouth_mesh)
    mouth_bm.free()

    mouth_obj = bpy.data.objects.new("Mouthparts", mouth_mesh)
    mouth_obj.location = (0, 0.12, -0.20)
    mouth_obj.rotation_euler = (math.radians(30), 0, 0)
    mouth_obj.data.materials.append(materials["vein"])
    mouth_obj.parent = head_group
    bpy.context.collection.objects.link(mouth_obj)

    for poly in mouth_mesh.polygons:
        poly.use_smooth = True

    return head_group


def create_abdomen(materials):
    """Build long, slender, 10-segmented green abdomen tapering to terminal cerci using quad rings."""
    bm = bmesh.new()

    segment_lengths = [0.35, 0.42, 0.45, 0.45, 0.45, 0.45, 0.42, 0.40, 0.38, 0.35]
    radii = [0.30, 0.25, 0.21, 0.18, 0.16, 0.15, 0.14, 0.13, 0.11, 0.09]

    current_y = -0.55
    z_offset = 0.02

    for seg_idx in range(10):
        length = segment_lengths[seg_idx]
        r_start = radii[seg_idx]
        r_end = radii[seg_idx + 1] if seg_idx < 9 else radii[seg_idx] * 0.75

        n_rings = 8
        seg_verts = []

        for ring_i in range(n_rings):
            t = ring_i / (n_rings - 1)
            y_pos = current_y - t * length
            z_pos = z_offset + math.sin(seg_idx * 0.35) * 0.03

            base_r = r_start * (1 - t) + r_end * t
            bulge = math.sin(t * math.pi) * 0.08 * base_r
            joint_rim = 0.12 * base_r if (ring_i == 0 and seg_idx > 0) else 0.0

            r = base_r + bulge + joint_rim

            ring_verts = []
            num_radial = 20
            for rad_i in range(num_radial):
                angle = 2.0 * math.pi * rad_i / num_radial
                x = math.cos(angle) * r
                z = z_pos + math.sin(angle) * r * 0.9

                if abs(math.cos(angle)) > 0.7:
                    x *= 1.08

                vert = bm.verts.new((x, y_pos, z))
                ring_verts.append(vert)

            seg_verts.append(ring_verts)

        for ring_i in range(n_rings - 1):
            r1 = seg_verts[ring_i]
            r2 = seg_verts[ring_i + 1]
            num_radial = len(r1)
            for rad_i in range(num_radial):
                next_rad = (rad_i + 1) % num_radial
                bm.faces.new([r1[rad_i], r1[next_rad], r2[next_rad], r2[rad_i]])

        current_y -= length

    # Terminal Claspers / Cerci
    tip_y = current_y
    for side in [-1, 1]:
        cercis_verts = []
        for i in range(6):
            t = i / 5.0
            x = side * (0.05 + 0.04 * t * (1 - t))
            y = tip_y - t * 0.25
            z = z_offset - 0.02 + math.sin(t * math.pi) * 0.04
            r = 0.025 * (1.0 - t * 0.7)

            c_verts = []
            for a_i in range(6):
                ang = 2 * math.pi * a_i / 6
                cv = bm.verts.new(
                    (x + math.cos(ang) * r, y, z + math.sin(ang) * r)
                )
                c_verts.append(cv)
            cercis_verts.append(c_verts)

        for i in range(5):
            r1 = cercis_verts[i]
            r2 = cercis_verts[i + 1]
            for rad_i in range(6):
                next_rad = (rad_i + 1) % 6
                bm.faces.new([r1[rad_i], r1[next_rad], r2[next_rad], r2[rad_i]])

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
    """Build 6 jointed spiny legs positioned in a hovering stance."""
    legs_group = bpy.data.objects.new("LegsGroup", None)
    bpy.context.collection.objects.link(legs_group)

    leg_configs = [
        {
            "side": -1,
            "origin": (-0.22, 0.35, -0.20),
            "femur_vec": (-0.20, 0.25, -0.40),
            "tibia_vec": (0.05, 0.15, -0.45),
        },
        {
            "side": 1,
            "origin": (0.22, 0.35, -0.20),
            "femur_vec": (0.20, 0.25, -0.40),
            "tibia_vec": (-0.05, 0.15, -0.45),
        },
        {
            "side": -1,
            "origin": (-0.25, 0.05, -0.25),
            "femur_vec": (-0.35, -0.05, -0.45),
            "tibia_vec": (0.10, -0.10, -0.50),
        },
        {
            "side": 1,
            "origin": (0.25, 0.05, -0.25),
            "femur_vec": (0.35, -0.05, -0.45),
            "tibia_vec": (-0.10, -0.10, -0.50),
        },
        {
            "side": -1,
            "origin": (-0.25, -0.30, -0.25),
            "femur_vec": (-0.30, -0.30, -0.45),
            "tibia_vec": (0.08, -0.20, -0.45),
        },
        {
            "side": 1,
            "origin": (0.25, -0.30, -0.25),
            "femur_vec": (0.30, -0.30, -0.45),
            "tibia_vec": (-0.08, -0.20, -0.45),
        },
    ]

    for idx, cfg in enumerate(leg_configs):
        p0 = Vector(cfg["origin"])
        p1 = p0 + Vector(cfg["femur_vec"])
        p2 = p1 + Vector(cfg["tibia_vec"])
        p3 = p2 + Vector((cfg["side"] * 0.05, -0.08, -0.15))

        curve_data = bpy.data.curves.new(name=f"LegCurve_{idx}", type="CURVE")
        curve_data.dimensions = "3D"
        curve_data.bevel_depth = 0.025
        curve_data.bevel_resolution = 1

        spline = curve_data.splines.new("POLY")
        pts = [p0, p1, p2, p3]
        spline.points.add(len(pts) - 1)
        for i, pt in enumerate(pts):
            spline.points[i].co = (pt.x, pt.y, pt.z, 1.0)

        leg_obj = bpy.data.objects.new(f"Leg_{idx}", curve_data)
        leg_obj.data.materials.append(materials["vein"])
        leg_obj.parent = legs_group
        bpy.context.collection.objects.link(leg_obj)

        num_spines = 5
        spine_out = Vector((cfg["side"] * 0.7, -0.3, -0.6)).normalized()

        for s_i in range(num_spines):
            t = (s_i + 1) / (num_spines + 1)
            spine_base = p1.lerp(p2, t)

            spine_curve = bpy.data.curves.new(
                name=f"Spine_{idx}_{s_i}", type="CURVE"
            )
            spine_curve.dimensions = "3D"
            spine_curve.bevel_depth = 0.008
            spine_curve.bevel_resolution = 1

            sp_spline = spine_curve.splines.new("POLY")
            sp_spline.points.add(1)
            sp_tip = spine_base + spine_out * 0.09
            sp_spline.points[0].co = (
                spine_base.x,
                spine_base.y,
                spine_base.z,
                1.0,
            )
            sp_spline.points[1].co = (sp_tip.x, sp_tip.y, sp_tip.z, 1.0)

            spine_obj = bpy.data.objects.new(
                f"SpineObj_{idx}_{s_i}", spine_curve
            )
            spine_obj.data.materials.append(materials["vein"])
            spine_obj.parent = legs_group
            bpy.context.collection.objects.link(spine_obj)

    return legs_group


def get_wing_point(u, v, is_hindwing, wing_length, wing_width):
    """Calculates 3D surface point on wing surface for given parametric (u, v) parameters."""
    x = u * wing_length

    # Ensure chord width stays non-zero everywhere to maintain perfect quad topology
    if is_hindwing:
        profile = math.sin(math.pi * math.pow(u, 0.7)) * (
            1.35 * math.exp(-u * 2.2) + 0.65 * (1.0 - u)
        )
        chord = wing_width * (0.12 + 0.88 * profile)
    else:
        profile = math.sin(math.pi * math.pow(u, 0.65)) * (1.1 - 0.25 * u)
        chord = wing_width * (0.12 + 0.88 * profile)

    y_lead = 0.22 * chord
    y_trail = -0.78 * chord

    y = y_lead if v >= 0 else y_trail * (-v)
    z = 0.03 * math.sin(v * 3.5 * math.pi) * math.sin(u * math.pi)
    return Vector((x, y, z))


def create_wing_veins(is_hindwing, wing_length, wing_width, materials):
    """Generates dragonfly wing vein cell network using clean quad curve splines."""
    c_data = bpy.data.curves.new(
        name="HindwingVeins" if is_hindwing else "ForewingVeins", type="CURVE"
    )
    c_data.dimensions = "3D"
    c_data.bevel_depth = 0.0022
    c_data.bevel_resolution = 1  # 4-sided tubular quad topology per segment

    # 1. Longitudinal vein tracks
    v_tracks = [-0.96, -0.80, -0.62, -0.42, -0.22, -0.05, 0.12, 0.32, 0.52, 0.72, 0.88, 0.98]
    nu_pts = 30

    for v_val in v_tracks:
        spline = c_data.splines.new("POLY")
        spline.points.add(nu_pts - 1)
        for i in range(nu_pts):
            u = i / (nu_pts - 1)
            pt = get_wing_point(u, v_val, is_hindwing, wing_length, wing_width)
            spline.points[i].co = (pt.x, pt.y, pt.z, 1.0)

    # 2. Transverse / Cross-vein lattice
    num_cross_sections = 28
    random.seed(101 if is_hindwing else 202)

    for c_i in range(num_cross_sections):
        u_base = 0.05 + (c_i / num_cross_sections) * 0.90
        for t_i in range(len(v_tracks) - 1):
            v0 = v_tracks[t_i]
            v1 = v_tracks[t_i + 1]

            u_offset = random.uniform(-0.012, 0.012)
            u_curr = max(0.03, min(0.97, u_base + u_offset))

            p0 = get_wing_point(u_curr, v0, is_hindwing, wing_length, wing_width)
            p1 = get_wing_point(u_curr, v1, is_hindwing, wing_length, wing_width)

            spline = c_data.splines.new("POLY")
            spline.points.add(1)
            spline.points[0].co = (p0.x, p0.y, p0.z, 1.0)
            spline.points[1].co = (p1.x, p1.y, p1.z, 1.0)

    # 3. Pterostigma accents
    for p_u in [0.78, 0.88]:
        p0 = get_wing_point(p_u, 0.68, is_hindwing, wing_length, wing_width)
        p1 = get_wing_point(p_u, 0.98, is_hindwing, wing_length, wing_width)
        spline = c_data.splines.new("POLY")
        spline.points.add(1)
        spline.points[0].co = (p0.x, p0.y, p0.z, 1.0)
        spline.points[1].co = (p1.x, p1.y, p1.z, 1.0)

    vein_obj = bpy.data.objects.new("WingVeinCells", c_data)
    vein_obj.data.materials.append(materials["vein"])
    return vein_obj


def create_wing(is_hindwing=False, materials=None):
    """Generates a complete single dragonfly wing assembly with clean quad topology."""
    wing_length = 3.9 if is_hindwing else 4.4
    wing_width = 1.25 if is_hindwing else 0.95

    # 1. Wing Membrane Surface Mesh (Pure Quad Grid)
    nu = 28
    nv = 12

    bm = bmesh.new()
    grid_bmverts = []
    for u_i in range(nu):
        u = u_i / (nu - 1)
        col_bmverts = []
        for v_i in range(nv):
            v = (v_i / (nv - 1)) * 2.0 - 1.0
            pt = get_wing_point(u, v, is_hindwing, wing_length, wing_width)
            vert = bm.verts.new(pt)
            col_bmverts.append(vert)
        grid_bmverts.append(col_bmverts)

    for u_i in range(nu - 1):
        for v_i in range(nv - 1):
            bm.faces.new(
                [
                    grid_bmverts[u_i][v_i],
                    grid_bmverts[u_i + 1][v_i],
                    grid_bmverts[u_i + 1][v_i + 1],
                    grid_bmverts[u_i][v_i + 1],
                ]
            )

    membrane_mesh = bpy.data.meshes.new("WingMembraneMesh")
    bm.to_mesh(membrane_mesh)
    bm.free()

    if hasattr(membrane_mesh, "color_attributes"):
        color_layer = membrane_mesh.color_attributes.new(
            name="Color", type="FLOAT_COLOR", domain="POINT"
        )
        for i, vert in enumerate(membrane_mesh.vertices):
            x_norm = vert.co.x / wing_length
            y_norm = vert.co.y / wing_width

            is_edge = (abs(y_norm) > 0.35) or (x_norm > 0.85)
            is_pterostigma = (0.78 <= x_norm <= 0.88) and (y_norm > 0.10)

            if is_pterostigma:
                color_layer.data[i].color = (0.08, 0.05, 0.04, 1.0)
            elif is_edge:
                color_layer.data[i].color = (0.75, 0.48, 0.16, 0.85)
            else:
                color_layer.data[i].color = (0.92, 0.88, 0.78, 0.45)

    membrane_obj = bpy.data.objects.new("WingMembrane", membrane_mesh)
    membrane_obj.data.materials.append(materials["wing_membrane"])
    bpy.context.collection.objects.link(membrane_obj)

    for poly in membrane_mesh.polygons:
        poly.use_smooth = True

    # 2. Vein Network Cells (Curve Splines)
    cell_obj = create_wing_veins(is_hindwing, wing_length, wing_width, materials)
    bpy.context.collection.objects.link(cell_obj)

    # 3. Major Structural Veins
    major_veins_group = bpy.data.objects.new("MajorVeins", None)
    bpy.context.collection.objects.link(major_veins_group)

    v_ratios = [1.0, 0.5, 0.1, -0.3, -1.0]
    thicknesses = [0.016, 0.012, 0.013, 0.011, 0.010]

    for track_idx, v_rat in enumerate(v_ratios):
        c_data = bpy.data.curves.new(name=f"MajorVein_{track_idx}", type="CURVE")
        c_data.dimensions = "3D"
        c_data.bevel_depth = thicknesses[track_idx]
        c_data.bevel_resolution = 1

        spline = c_data.splines.new("POLY")
        spline.points.add(nu - 1)

        for u_i in range(nu):
            u = u_i / (nu - 1)
            pos = get_wing_point(u, v_rat, is_hindwing, wing_length, wing_width)
            spline.points[u_i].co = (pos.x, pos.y, pos.z, 1.0)

        v_obj = bpy.data.objects.new(f"VeinTrack_{track_idx}", c_data)
        v_obj.data.materials.append(materials["vein"])
        v_obj.parent = major_veins_group
        bpy.context.collection.objects.link(v_obj)

    wing_parent = bpy.data.objects.new(
        "Hindwing" if is_hindwing else "Forewing", None
    )
    bpy.context.collection.objects.link(wing_parent)

    membrane_obj.parent = wing_parent
    cell_obj.parent = wing_parent
    major_veins_group.parent = wing_parent

    return wing_parent


def assemble_dragonfly():
    """Main setup function to construct materials and assemble full dragonfly model."""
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

    legs = create_legs(materials)
    legs.parent = dragonfly_root

    wing_transforms = [
        # Left Forewing
        {
            "type": "fore",
            "pos": (-0.22, 0.25, 0.35),
            "rot": (math.radians(10), math.radians(-6), math.radians(165)),
        },
        # Right Forewing
        {
            "type": "fore",
            "pos": (0.22, 0.25, 0.35),
            "rot": (math.radians(-10), math.radians(-6), math.radians(15)),
        },
        # Left Hindwing
        {
            "type": "hind",
            "pos": (-0.22, -0.15, 0.28),
            "rot": (math.radians(14), math.radians(-2), math.radians(195)),
        },
        # Right Hindwing
        {
            "type": "hind",
            "pos": (0.22, -0.15, 0.28),
            "rot": (math.radians(-14), math.radians(-2), math.radians(-15)),
        },
    ]

    for wt in wing_transforms:
        is_hind = wt["type"] == "hind"
        wing_obj = create_wing(is_hindwing=is_hind, materials=materials)
        wing_obj.location = wt["pos"]
        wing_obj.rotation_euler = wt["rot"]
        wing_obj.parent = dragonfly_root

    bpy.context.view_layer.objects.active = dragonfly_root


assemble_dragonfly()