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


def create_thorax(materials):
    """Build the bulbous blue-green thorax with organic contours."""
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=32, v_segments=24, radius=0.6)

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
        curve_data.bevel_resolution = 2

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
    """Build detailed dragonfly head capsule with large wrap-around compound eyes, frons, and mouthparts."""
    head_group = bpy.data.objects.new("HeadGroup", None)
    head_group.location = (0, 0.72, 0.20)
    bpy.context.collection.objects.link(head_group)

    # 1. Central Head Base / Epicranium Capsule
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=24, v_segments=16, radius=0.28)
    for v in bm.verts:
        v.co.x *= 0.90
        v.co.y *= 0.85
        v.co.z *= 0.95

    head_mesh = bpy.data.meshes.new("HeadCapsuleMesh")
    bm.to_mesh(head_mesh)
    bm.free()

    head_obj = bpy.data.objects.new("HeadCapsule", head_mesh)
    head_obj.data.materials.append(materials["thorax"])
    head_obj.parent = head_group
    bpy.context.collection.objects.link(head_obj)

    for poly in head_mesh.polygons:
        poly.use_smooth = True

    # 2. Large Compound Eyes (Wrap-around hemispherical domes touching dorsally)
    for side in [-1, 1]:
        eye_bm = bmesh.new()
        bmesh.ops.create_uvsphere(eye_bm, u_segments=32, v_segments=24, radius=0.36)
        for v in eye_bm.verts:
            if v.co.y < 0:
                v.co.y *= 0.65
            v.co.x *= 1.05
            v.co.z *= 1.15
            if v.co.z > 0:
                v.co.x -= side * 0.05 * (v.co.z / 0.36)

        eye_mesh = bpy.data.meshes.new(f"EyeMesh_{'L' if side == -1 else 'R'}")
        eye_bm.to_mesh(eye_mesh)
        eye_bm.free()

        eye_obj = bpy.data.objects.new(f"Eye_{'L' if side == -1 else 'R'}", eye_mesh)
        eye_obj.location = (side * 0.26, 0.04, 0.08)
        eye_obj.rotation_euler = (
            math.radians(12),
            math.radians(side * 18),
            math.radians(side * -8),
        )
        eye_obj.data.materials.append(materials["eye"])
        eye_obj.parent = head_group
        bpy.context.collection.objects.link(eye_obj)

        for poly in eye_mesh.polygons:
            poly.use_smooth = True

    # 3. Frons (Bulbous forehead shield between compound eyes)
    frons_bm = bmesh.new()
    bmesh.ops.create_uvsphere(frons_bm, u_segments=20, v_segments=14, radius=0.20)
    for v in frons_bm.verts:
        v.co.x *= 1.25
        v.co.y *= 0.70
        v.co.z *= 0.85
    frons_mesh = bpy.data.meshes.new("FronsMesh")
    frons_bm.to_mesh(frons_mesh)
    frons_bm.free()

    frons_obj = bpy.data.objects.new("Frons", frons_mesh)
    frons_obj.location = (0, 0.24, -0.02)
    frons_obj.rotation_euler = (math.radians(-15), 0, 0)
    frons_obj.data.materials.append(materials["thorax"])
    frons_obj.parent = head_group
    bpy.context.collection.objects.link(frons_obj)
    for poly in frons_mesh.polygons:
        poly.use_smooth = True

    # 4. Short Antennae
    for side in [-1, 1]:
        ant_curve = bpy.data.curves.new(
            name=f"Antenna_{'L' if side == -1 else 'R'}", type="CURVE"
        )
        ant_curve.dimensions = "3D"
        ant_curve.bevel_depth = 0.007
        ant_curve.bevel_resolution = 2

        spline = ant_curve.splines.new("POLY")
        spline.points.add(2)

        p0 = Vector((side * 0.10, 0.32, 0.08))
        p1 = Vector((side * 0.15, 0.42, 0.16))
        p2 = Vector((side * 0.18, 0.50, 0.22))

        spline.points[0].co = (p0.x, p0.y, p0.z, 1.0)
        spline.points[1].co = (p1.x, p1.y, p1.z, 1.0)
        spline.points[2].co = (p2.x, p2.y, p2.z, 1.0)

        ant_obj = bpy.data.objects.new(
            f"Antenna_{'L' if side == -1 else 'R'}", ant_curve
        )
        ant_obj.data.materials.append(materials["vein"])
        ant_obj.parent = head_group
        bpy.context.collection.objects.link(ant_obj)

    # 5. Mouthparts (Clypeus, Labrum & Mandibles assembly)
    mouth_bm = bmesh.new()
    bmesh.ops.create_cone(
        mouth_bm,
        cap_ends=True,
        cap_tris=False,
        segments=16,
        radius1=0.16,
        radius2=0.06,
        depth=0.22,
    )
    for v in mouth_bm.verts:
        v.co.x *= 1.2
    mouth_mesh = bpy.data.meshes.new("MouthMesh")
    mouth_bm.to_mesh(mouth_mesh)
    mouth_bm.free()

    mouth_obj = bpy.data.objects.new("Mouthparts", mouth_mesh)
    mouth_obj.location = (0, 0.20, -0.18)
    mouth_obj.rotation_euler = (math.radians(25), 0, 0)
    mouth_obj.data.materials.append(materials["vein"])
    mouth_obj.parent = head_group
    bpy.context.collection.objects.link(mouth_obj)

    for poly in mouth_mesh.polygons:
        poly.use_smooth = True

    return head_group


def create_abdomen(materials):
    """Build long, slender, 10-segmented green abdomen with distinct segmented armor ridges and dorsal keel."""
    bm = bmesh.new()

    num_segments = 10
    segment_lengths = [0.34, 0.40, 0.48, 0.52, 0.52, 0.50, 0.46, 0.42, 0.36, 0.30]
    radii_x = [0.30, 0.27, 0.21, 0.17, 0.16, 0.15, 0.14, 0.14, 0.12, 0.10, 0.07]
    radii_z = [0.28, 0.25, 0.19, 0.15, 0.14, 0.14, 0.13, 0.13, 0.11, 0.09, 0.06]

    total_len = sum(segment_lengths)
    y_start = -0.55
    z_start = 0.05

    def get_centerline(t):
        y = y_start - t * total_len
        z = (
            z_start
            + 0.12 * math.sin(t * math.pi * 0.95)
            - 0.25 * math.pow(t, 1.5)
            + 0.05 * math.pow(t, 3)
        )
        return y, z

    def get_tangent(t):
        dt = 0.001
        y1, z1 = get_centerline(max(0.0, t - dt))
        y2, z2 = get_centerline(min(1.0, t + dt))
        dy = y2 - y1
        dz = z2 - z1
        length = math.hypot(dy, dz)
        return dy / length, dz / length

    curr_dist = 0.0
    all_rings = []

    # Segment profile template: inset sleeve start -> expansion -> main body -> flared ridge -> step down
    seg_profile = [
        (0.00, 0.88),
        (0.10, 0.98),
        (0.75, 1.00),
        (0.94, 1.12),
        (1.00, 1.08),
    ]

    num_radial = 24

    for seg_idx in range(num_segments):
        seg_len = segment_lengths[seg_idx]
        rx0, rx1 = radii_x[seg_idx], radii_x[seg_idx + 1]
        rz0, rz1 = radii_z[seg_idx], radii_z[seg_idx + 1]

        for p_idx, (rel_u, scale_mult) in enumerate(seg_profile):
            dist = curr_dist + rel_u * seg_len
            t = dist / total_len

            y_center, z_center = get_centerline(t)
            dy, dz = get_tangent(t)
            ny, nz = -dz, dy

            base_rx = (rx0 * (1.0 - rel_u) + rx1 * rel_u) * scale_mult
            base_rz = (rz0 * (1.0 - rel_u) + rz1 * rel_u) * scale_mult

            ring_verts = []
            for rad_i in range(num_radial):
                angle = 2.0 * math.pi * rad_i / num_radial
                cos_a = math.cos(angle)
                sin_a = math.sin(angle)

                dorsal_keel = 1.0
                if sin_a > 0:
                    dorsal_keel = 1.0 + 0.12 * math.pow(sin_a, 3)

                lat_keel = 1.0 + 0.08 * math.pow(abs(cos_a), 4)

                lx = cos_a * base_rx * lat_keel
                lz = sin_a * base_rz * dorsal_keel

                vx = lx
                vy = y_center + lz * ny
                vz = z_center + lz * nz

                vert = bm.verts.new((vx, vy, vz))
                ring_verts.append(vert)

            all_rings.append(ring_verts)

        curr_dist += seg_len

    for r_i in range(len(all_rings) - 1):
        r1 = all_rings[r_i]
        r2 = all_rings[r_i + 1]
        n_rad = len(r1)
        for rad_i in range(n_rad):
            next_rad = (rad_i + 1) % n_rad
            bm.faces.new([r1[rad_i], r1[next_rad], r2[next_rad], r2[rad_i]])

    # Terminal appendages (cerci)
    tip_y, tip_z = get_centerline(1.0)
    dy, dz = get_tangent(1.0)
    ny, nz = -dz, dy

    for side in [-1, 1]:
        cercis_rings = []
        num_c_pts = 6
        for i in range(num_c_pts):
            ct = i / (num_c_pts - 1)
            c_len = 0.30
            c_y = tip_y - ct * c_len * dy + (0.02 * math.sin(ct * math.pi)) * ny
            c_z = tip_z - ct * c_len * dz + (0.02 * math.sin(ct * math.pi)) * nz
            c_x = side * (0.04 + 0.05 * ct - 0.02 * ct * ct)
            c_r = 0.022 * (1.0 - 0.75 * ct)

            c_ring = []
            for a_i in range(8):
                ang = 2.0 * math.pi * a_i / 8
                cx = c_x + math.cos(ang) * c_r
                cy = c_y + math.sin(ang) * c_r * ny
                cz = c_z + math.sin(ang) * c_r * nz
                c_ring.append(bm.verts.new((cx, cy, cz)))
            cercis_rings.append(c_ring)

        for i in range(num_c_pts - 1):
            cr1 = cercis_rings[i]
            cr2 = cercis_rings[i + 1]
            for a_i in range(8):
                next_a = (a_i + 1) % 8
                bm.faces.new([cr1[a_i], cr1[next_a], cr2[next_a], cr2[a_i]])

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
        curve_data.bevel_resolution = 3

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


def create_wing(is_hindwing=False, materials=None):
    """Generates a complete single dragonfly wing assembly with thin planar surface and natural curves."""
    wing_length = 3.9 if is_hindwing else 4.3
    wing_width = 1.25 if is_hindwing else 0.92

    nu = 36
    nv = 14

    grid_coords = []

    for u_i in range(nu):
        u = u_i / (nu - 1)
        x = u * wing_length

        if is_hindwing:
            chord = wing_width * math.sin(math.pi * math.pow(u, 0.45)) * (1.15 - 0.3 * u)
            y_lead = 0.18 * chord
            y_trail = -0.82 * chord
        else:
            chord = wing_width * math.sin(math.pi * math.pow(u, 0.62)) * (1.05 - 0.15 * u)
            nodus_dip = 0.025 * wing_width * math.exp(-((u - 0.52) / 0.04) ** 2)
            y_lead = 0.22 * chord - nodus_dip
            y_trail = -0.78 * chord

        col_coords = []
        for v_i in range(nv):
            v_factor = v_i / (nv - 1)
            v = v_factor * 2.0 - 1.0

            if v >= 0:
                y = v * y_lead
            else:
                y = (-v) * y_trail

            z = 0.008 * math.sin(u * math.pi) * (1.0 - v * v)
            col_coords.append(Vector((x, y, z)))
        grid_coords.append(col_coords)

    # 1. Wing Membrane Surface Mesh
    bm = bmesh.new()
    grid_bmverts = []
    for u_i in range(nu):
        col_bmverts = []
        for v_i in range(nv):
            vert = bm.verts.new(grid_coords[u_i][v_i])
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

            is_edge = (abs(y_norm) > 0.32) or (x_norm > 0.82)
            is_pterostigma = (0.76 <= x_norm <= 0.86) and (y_norm > 0.08)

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

    # 2. Micro-Vein Cell Network (Delicate Wireframe Overlay)
    bm_cell = bmesh.new()
    cell_bmverts = []
    for u_i in range(nu):
        col = []
        for v_i in range(nv):
            col.append(bm_cell.verts.new(grid_coords[u_i][v_i]))
        cell_bmverts.append(col)

    for u_i in range(nu - 1):
        for v_i in range(nv - 1):
            bm_cell.faces.new(
                [
                    cell_bmverts[u_i][v_i],
                    cell_bmverts[u_i + 1][v_i],
                    cell_bmverts[u_i + 1][v_i + 1],
                    cell_bmverts[u_i][v_i + 1],
                ]
            )

    cell_mesh = bpy.data.meshes.new("WingCellMesh")
    bm_cell.to_mesh(cell_mesh)
    bm_cell.free()

    cell_obj = bpy.data.objects.new("WingVeinCells", cell_mesh)
    cell_obj.data.materials.append(materials["vein"])
    bpy.context.collection.objects.link(cell_obj)

    wire_mod = cell_obj.modifiers.new(name="Wireframe", type="WIREFRAME")
    wire_mod.thickness = 0.002
    wire_mod.use_replace = True

    # 3. Major Structural Veins
    major_veins_group = bpy.data.objects.new("MajorVeins", None)
    bpy.context.collection.objects.link(major_veins_group)

    v_tracks = [nv - 1, int(nv * 0.78), int(nv * 0.55), int(nv * 0.32), 0]
    thicknesses = [0.009, 0.007, 0.007, 0.006, 0.005]

    for track_idx, v_target in enumerate(v_tracks):
        c_data = bpy.data.curves.new(name=f"MajorVein_{track_idx}", type="CURVE")
        c_data.dimensions = "3D"
        c_data.bevel_depth = thicknesses[track_idx]
        c_data.bevel_resolution = 2

        spline = c_data.splines.new("POLY")
        spline.points.add(nu - 1)

        for u_i in range(nu):
            pos = grid_coords[u_i][v_target]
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
