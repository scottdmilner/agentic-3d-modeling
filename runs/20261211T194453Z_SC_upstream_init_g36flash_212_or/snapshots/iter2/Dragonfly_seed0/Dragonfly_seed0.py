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

    # 1. Metallic Teal Thorax
    m_thor = bpy.data.materials.new(name="Mat_Thorax")
    m_thor.use_nodes = True
    b = m_thor.node_tree.nodes.get("Principled BSDF")
    set_bsdf_val(b, "Base Color", (0.02, 0.38, 0.32, 1.0))
    set_bsdf_val(b, "Roughness", 0.15)
    set_bsdf_val(b, "Metallic", 0.5)
    set_bsdf_val(b, "Coat Weight", 0.8)
    mats["thorax"] = m_thor

    # 2. Segmented Green Abdomen
    m_ab = bpy.data.materials.new(name="Mat_Abdomen")
    m_ab.use_nodes = True
    b = m_ab.node_tree.nodes.get("Principled BSDF")
    set_bsdf_val(b, "Base Color", (0.03, 0.48, 0.14, 1.0))
    set_bsdf_val(b, "Roughness", 0.25)
    set_bsdf_val(b, "Metallic", 0.2)
    mats["abdomen"] = m_ab

    # 3. Compound Eye
    m_eye = bpy.data.materials.new(name="Mat_Eye")
    m_eye.use_nodes = True
    b = m_eye.node_tree.nodes.get("Principled BSDF")
    set_bsdf_val(b, "Base Color", (0.15, 0.02, 0.04, 1.0))
    set_bsdf_val(b, "Roughness", 0.05)
    set_bsdf_val(b, "Specular IOR Level", 0.9)
    mats["eye"] = m_eye

    # 4. Translucent Wing Membrane with Amber Edges
    m_wing = bpy.data.materials.new(name="Mat_WingMembrane")
    m_wing.use_nodes = True
    m_wing.blend_method = "BLEND"
    b = m_wing.node_tree.nodes.get("Principled BSDF")
    set_bsdf_val(b, "Base Color", (0.95, 0.88, 0.72, 1.0))
    set_bsdf_val(b, "Transmission Weight", 0.85)
    set_bsdf_val(b, "Alpha", 0.45)
    set_bsdf_val(b, "Roughness", 0.05)
    mats["wing_membrane"] = m_wing

    # 5. Veins
    m_vein = bpy.data.materials.new(name="Mat_Vein")
    m_vein.use_nodes = True
    b = m_vein.node_tree.nodes.get("Principled BSDF")
    set_bsdf_val(b, "Base Color", (0.05, 0.03, 0.02, 1.0))
    set_bsdf_val(b, "Roughness", 0.3)
    mats["vein"] = m_vein

    # 6. Pterostigma Spot
    m_ptero = bpy.data.materials.new(name="Mat_Pterostigma")
    m_ptero.use_nodes = True
    b = m_ptero.node_tree.nodes.get("Principled BSDF")
    set_bsdf_val(b, "Base Color", (0.10, 0.04, 0.02, 1.0))
    set_bsdf_val(b, "Roughness", 0.4)
    mats["ptero"] = m_ptero

    # 7. Thorax Hair
    m_hair = bpy.data.materials.new(name="Mat_Hair")
    m_hair.use_nodes = True
    b = m_hair.node_tree.nodes.get("Principled BSDF")
    set_bsdf_val(b, "Base Color", (0.18, 0.14, 0.09, 1.0))
    set_bsdf_val(b, "Roughness", 0.9)
    mats["hair"] = m_hair

    return mats


def create_thorax(mats):
    """Build organic thorax shape."""
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=32, v_segments=24, radius=0.5)

    for v in bm.verts:
        v.co.x *= 0.85
        v.co.y *= 1.25
        v.co.z *= 1.10
        # Forward slant
        y = v.co.y
        z = v.co.z
        v.co.y = y * math.cos(0.2) - z * math.sin(0.2)
        v.co.z = y * math.sin(0.2) + z * math.cos(0.2)

    mesh = bpy.data.meshes.new("ThoraxMesh")
    bm.to_mesh(mesh)
    bm.free()

    obj = bpy.data.objects.new("Thorax", mesh)
    obj.location = (0, 0, 0.05)
    obj.data.materials.append(mats["thorax"])
    for p in mesh.polygons:
        p.use_smooth = True

    subsurf = obj.modifiers.new(name="Subsurf", type="SUBSURF")
    subsurf.levels = 2
    subsurf.render_levels = 2
    return obj


def create_head_and_eyes(mats):
    """Build dragonfly head capsule and large compound eyes."""
    head_group = bpy.data.objects.new("HeadGroup", None)
    head_group.location = (0, 0.62, 0.15)

    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=24, v_segments=16, radius=0.22)
    for v in bm.verts:
        v.co.x *= 1.1
        v.co.y *= 0.7
        v.co.z *= 0.8
    h_mesh = bpy.data.meshes.new("HeadMesh")
    bm.to_mesh(h_mesh)
    bm.free()
    h_obj = bpy.data.objects.new("HeadCapsule", h_mesh)
    h_obj.data.materials.append(mats["thorax"])
    h_obj.parent = head_group
    for p in h_mesh.polygons:
        p.use_smooth = True

    # Large hemiglobular compound eyes meeting near top center
    for side in [-1, 1]:
        bm_e = bmesh.new()
        bmesh.ops.create_uvsphere(bm_e, u_segments=28, v_segments=20, radius=0.25)
        for v in bm_e.verts:
            v.co.x *= 0.95
            v.co.y *= 1.15
            v.co.z *= 1.05
        e_mesh = bpy.data.meshes.new(f"EyeMesh_{side}")
        bm_e.to_mesh(e_mesh)
        bm_e.free()

        e_obj = bpy.data.objects.new(f"Eye_{side}", e_mesh)
        e_obj.location = (side * 0.16, 0.05, 0.06)
        e_obj.data.materials.append(mats["eye"])
        e_obj.parent = head_group
        for p in e_mesh.polygons:
            p.use_smooth = True

    return head_group


def create_abdomen(mats):
    """Build smoothly tapering 10-segmented green abdomen."""
    bm = bmesh.new()
    num_segs = 10
    total_len = 3.6
    seg_len = total_len / num_segs
    rings_per_seg = 4
    num_rad = 20

    all_rings = []
    y_curr = -0.55

    for s in range(num_segs):
        t_seg_start = s / num_segs
        t_seg_end = (s + 1) / num_segs

        r_start = 0.22 * (1.0 - 0.75 * (t_seg_start**0.8))
        r_end = 0.22 * (1.0 - 0.75 * (t_seg_end**0.8))

        for r_i in range(rings_per_seg):
            t_r = r_i / (rings_per_seg - 1)
            y = y_curr - t_r * seg_len

            r_base = r_start * (1 - t_r) + r_end * t_r
            bulge = math.sin(t_r * math.pi) * 0.015
            if r_i == 0 and s > 0:
                r_base *= 0.92

            r = r_base + bulge
            ring_verts = []
            for a in range(num_rad):
                ang = 2 * math.pi * a / num_rad
                x = math.cos(ang) * r
                z = math.sin(ang) * r * 0.85 - (s * 0.01)
                v = bm.verts.new((x, y, z))
                ring_verts.append(v)
            all_rings.append(ring_verts)

        y_curr -= seg_len

    for i in range(len(all_rings) - 1):
        r1 = all_rings[i]
        r2 = all_rings[i + 1]
        for a in range(num_rad):
            a_next = (a + 1) % num_rad
            bm.faces.new([r1[a], r1[a_next], r2[a_next], r2[a]])

    mesh = bpy.data.meshes.new("AbdomenMesh")
    bm.to_mesh(mesh)
    bm.free()

    ab_obj = bpy.data.objects.new("Abdomen", mesh)
    ab_obj.data.materials.append(mats["abdomen"])
    for p in mesh.polygons:
        p.use_smooth = True

    subsurf = ab_obj.modifiers.new(name="Subsurf", type="SUBSURF")
    subsurf.levels = 1
    subsurf.render_levels = 1
    return ab_obj


def create_legs(mats):
    """Build 6 jointed insect legs in hovering basket position."""
    legs_group = bpy.data.objects.new("LegsGroup", None)

    leg_configs = [
        # Front
        [Vector((0.15, 0.35, -0.15)), Vector((0.28, 0.42, -0.35)), Vector((0.18, 0.50, -0.50))],
        [Vector((-0.15, 0.35, -0.15)), Vector((-0.28, 0.42, -0.35)), Vector((-0.18, 0.50, -0.50))],
        # Mid
        [Vector((0.18, 0.10, -0.18)), Vector((0.32, 0.12, -0.40)), Vector((0.22, 0.20, -0.55))],
        [Vector((-0.18, 0.10, -0.18)), Vector((-0.32, 0.12, -0.40)), Vector((-0.22, 0.20, -0.55))],
        # Hind
        [Vector((0.18, -0.15, -0.18)), Vector((0.30, -0.18, -0.42)), Vector((0.20, -0.08, -0.58))],
        [Vector((-0.18, -0.15, -0.18)), Vector((-0.30, -0.18, -0.42)), Vector((-0.20, -0.08, -0.58))],
    ]

    for idx, pts in enumerate(leg_configs):
        curve = bpy.data.curves.new(name=f"Leg_{idx}", type="CURVE")
        curve.dimensions = "3D"
        curve.bevel_depth = 0.014
        curve.bevel_resolution = 2

        spline = curve.splines.new("POLY")
        spline.points.add(len(pts) - 1)
        for i, pt in enumerate(pts):
            spline.points[i].co = (pt.x, pt.y, pt.z, 1.0)

        l_obj = bpy.data.objects.new(f"Leg_{idx}", curve)
        l_obj.data.materials.append(mats["vein"])
        l_obj.parent = legs_group

    return legs_group


def build_single_wing(is_hindwing, mats):
    """Build wing with realistic organic silhouette and cross-braced vein lattice."""
    wing_root = bpy.data.objects.new("WingRoot", None)

    length = 3.9 if is_hindwing else 4.3
    max_width = 1.25 if is_hindwing else 0.95
    nu, nv = 28, 10
    random.seed(42 if is_hindwing else 24)

    grid_pts = []
    for u_i in range(nu):
        u = u_i / (nu - 1)
        x = u * length

        if is_hindwing:
            width = max_width * math.sin(math.pi * (u**0.55)) * (1.15 - 0.35 * u)
        else:
            width = max_width * math.sin(math.pi * (u**0.65)) * (1.05 - 0.15 * u)

        y_lead = 0.18 * width
        y_trail = -0.82 * width

        col = []
        for v_i in range(nv):
            v = v_i / (nv - 1)
            y = y_trail * (1 - v) + y_lead * v
            z = 0.025 * math.sin(v * math.pi) * math.sin(u * math.pi)

            if 0 < u_i < nu - 1 and 0 < v_i < nv - 1:
                x += random.uniform(-0.02, 0.02) * length / nu
                y += random.uniform(-0.02, 0.02) * width / nv

            col.append(Vector((x, y, z)))
        grid_pts.append(col)

    # Membrane
    bm_mem = bmesh.new()
    mem_verts = []
    for u_i in range(nu):
        col_v = []
        for v_i in range(nv):
            col_v.append(bm_mem.verts.new(grid_pts[u_i][v_i]))
        mem_verts.append(col_v)

    for u_i in range(nu - 1):
        for v_i in range(nv - 1):
            bm_mem.faces.new(
                [
                    mem_verts[u_i][v_i],
                    mem_verts[u_i + 1][v_i],
                    mem_verts[u_i + 1][v_i + 1],
                    mem_verts[u_i][v_i + 1],
                ]
            )

    mem_mesh = bpy.data.meshes.new("WingMembraneMesh")
    bm_mem.to_mesh(mem_mesh)
    bm_mem.free()

    mem_obj = bpy.data.objects.new("WingMembrane", mem_mesh)
    mem_obj.data.materials.append(mats["wing_membrane"])
    mem_obj.parent = wing_root
    for p in mem_mesh.polygons:
        p.use_smooth = True

    # Veins Network Mesh
    bm_v = bmesh.new()
    v_verts = []
    for u_i in range(nu):
        col_v = []
        for v_i in range(nv):
            col_v.append(bm_v.verts.new(grid_pts[u_i][v_i]))
        v_verts.append(col_v)

    faces_to_poke = []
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
            if (u_i + v_i) % 2 == 0:
                faces_to_poke.append(f)

    bmesh.ops.poke(bm_v, faces=faces_to_poke)

    vein_mesh = bpy.data.meshes.new("WingVeinMesh")
    bm_v.to_mesh(vein_mesh)
    bm_v.free()

    vein_obj = bpy.data.objects.new("WingVeins", vein_mesh)
    vein_obj.data.materials.append(mats["vein"])
    vein_obj.parent = wing_root

    wire = vein_obj.modifiers.new(name="Wireframe", type="WIREFRAME")
    wire.thickness = 0.0025
    wire.use_replace = True

    # Leading Costa Vein Tube
    c_data = bpy.data.curves.new(name="CostaVein", type="CURVE")
    c_data.dimensions = "3D"
    c_data.bevel_depth = 0.008
    c_data.bevel_resolution = 2
    spline = c_data.splines.new("POLY")
    spline.points.add(nu - 1)
    for u_i in range(nu):
        pos = grid_pts[u_i][nv - 1]
        spline.points[u_i].co = (pos.x, pos.y, pos.z, 1.0)

    costa_obj = bpy.data.objects.new("CostaVeinObj", c_data)
    costa_obj.data.materials.append(mats["vein"])
    costa_obj.parent = wing_root

    # Dark Pterostigma Spot
    u_p0, u_p1 = int(nu * 0.76), int(nu * 0.88)
    p_v0, p_v1 = grid_pts[u_p0][nv - 1], grid_pts[u_p1][nv - 1]
    p_v2, p_v3 = grid_pts[u_p1][nv - 3], grid_pts[u_p0][nv - 3]

    bm_p = bmesh.new()
    pv = [bm_p.verts.new(pt + Vector((0, 0, 0.001))) for pt in [p_v0, p_v1, p_v2, p_v3]]
    bm_p.faces.new(pv)
    p_mesh = bpy.data.meshes.new("PterostigmaMesh")
    bm_p.to_mesh(p_mesh)
    bm_p.free()

    p_obj = bpy.data.objects.new("Pterostigma", p_mesh)
    p_obj.data.materials.append(mats["ptero"])
    p_obj.parent = wing_root

    return wing_root


def add_thorax_hairs(thorax_obj, hair_mat):
    """Add fine fuzzy hair strands on the thorax."""
    hairs_group = bpy.data.objects.new("ThoraxHairs", None)
    hairs_group.parent = thorax_obj

    random.seed(77)
    for i in range(250):
        u = random.uniform(-0.35, 0.35)
        v = random.uniform(-0.4, 0.3)
        w = random.uniform(0.1, 0.5)

        norm = Vector((u / 0.35, v / 0.4, w / 0.5)).normalized()
        start = Vector((u * 0.85, v * 1.25, w * 1.1)) + norm * 0.01

        hair_len = random.uniform(0.06, 0.12)
        curve = bpy.data.curves.new(name=f"Hair_{i}", type="CURVE")
        curve.dimensions = "3D"
        curve.bevel_depth = 0.0018
        curve.bevel_resolution = 1

        spline = curve.splines.new("POLY")
        spline.points.add(1)
        p0 = start
        p1 = start + norm * hair_len + Vector((0, -0.01, 0.03))
        spline.points[0].co = (p0.x, p0.y, p0.z, 1.0)
        spline.points[1].co = (p1.x, p1.y, p1.z, 1.0)

        h_obj = bpy.data.objects.new(f"Hair_{i}", curve)
        h_obj.data.materials.append(hair_mat)
        h_obj.parent = hairs_group


def build_dragonfly():
    """Main assembly function."""
    clear_scene()
    mats = build_materials()

    dragonfly_root = bpy.data.objects.new("Dragonfly", None)
    bpy.context.collection.objects.link(dragonfly_root)

    thorax = create_thorax(mats)
    thorax.parent = dragonfly_root

    add_thorax_hairs(thorax, mats["hair"])

    head = create_head_and_eyes(mats)
    head.parent = dragonfly_root

    abdomen = create_abdomen(mats)
    abdomen.parent = dragonfly_root

    legs = create_legs(mats)
    legs.parent = dragonfly_root

    wing_configs = [
        (False, False, (0.15, 0.18, 0.22), (math.radians(-4), math.radians(5), math.radians(-5))),
        (False, True, (-0.15, 0.18, 0.22), (math.radians(-4), math.radians(-5), math.radians(5))),
        (True, False, (0.15, -0.08, 0.18), (math.radians(-6), math.radians(3), math.radians(-18))),
        (True, True, (-0.15, -0.08, 0.18), (math.radians(-6), math.radians(-3), math.radians(18))),
    ]

    for is_hind, is_left, pos, rot in wing_configs:
        w_obj = build_single_wing(is_hind, mats)
        w_obj.location = pos
        w_obj.rotation_euler = rot
        if is_left:
            w_obj.scale.x = -1.0
        w_obj.parent = dragonfly_root

    def link_hierarchy(obj):
        if obj.name not in bpy.context.collection.objects:
            bpy.context.collection.objects.link(obj)
        for child in list(obj.children):
            link_hierarchy(child)

    link_hierarchy(dragonfly_root)
    bpy.context.view_layer.objects.active = dragonfly_root


build_dragonfly()