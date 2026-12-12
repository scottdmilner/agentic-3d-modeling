import bpy
import bmesh
import math
import random
from mathutils import Vector, Matrix

def clear_scene():
    """Remove existing mesh objects and materials cleanly."""
    for obj in list(bpy.data.objects):
        bpy.data.objects.remove(obj, do_unlink=True)
    for mesh in list(bpy.data.meshes):
        bpy.data.meshes.remove(mesh, do_unlink=True)
    for mat in list(bpy.data.materials):
        bpy.data.materials.remove(mat, do_unlink=True)

# ---------------------------------------------------------
# Materials Creation (Vibrant Light-Green Taro Palette)
# ---------------------------------------------------------

def create_leaf_material():
    mat = bpy.data.materials.new(name="TaroLeafMat")
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    bsdf = nodes.get("Principled BSDF")
    if bsdf:
        # Light green color with soft translucency
        bsdf.inputs["Base Color"].default_value = (0.32, 0.62, 0.18, 1.0)
        bsdf.inputs["Roughness"].default_value = 0.32
        if "Subsurface Weight" in bsdf.inputs:
            bsdf.inputs["Subsurface Weight"].default_value = 0.25
        if "Subsurface Radius" in bsdf.inputs:
            bsdf.inputs["Subsurface Radius"].default_value = (0.3, 0.6, 0.2)
    return mat

def create_vein_material():
    mat = bpy.data.materials.new(name="TaroVeinMat")
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    bsdf = nodes.get("Principled BSDF")
    if bsdf:
        # Pale yellowish green for prominent underside ribs
        bsdf.inputs["Base Color"].default_value = (0.48, 0.75, 0.30, 1.0)
        bsdf.inputs["Roughness"].default_value = 0.4
    return mat

def create_petiole_material():
    mat = bpy.data.materials.new(name="TaroPetioleMat")
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    bsdf = nodes.get("Principled BSDF")
    if bsdf:
        # Smooth stem light green
        bsdf.inputs["Base Color"].default_value = (0.38, 0.68, 0.24, 1.0)
        bsdf.inputs["Roughness"].default_value = 0.35
    return mat

def create_base_material():
    mat = bpy.data.materials.new(name="TaroBaseMat")
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    bsdf = nodes.get("Principled BSDF")
    if bsdf:
        # Paler sheath base
        bsdf.inputs["Base Color"].default_value = (0.55, 0.72, 0.40, 1.0)
        bsdf.inputs["Roughness"].default_value = 0.5
    return mat

# ---------------------------------------------------------
# Leaf & Plant Procedural Geometry
# ---------------------------------------------------------

def create_leaf_blade(name, length=0.6, width=0.45, mat_leaf=None):
    """Creates a natural peltate heart-shaped taro leaf blade mesh."""
    mesh = bpy.data.meshes.new(name + "_mesh")
    obj = bpy.data.objects.new(name, mesh)
    bm = bmesh.new()

    rings = 18
    segments = 40

    v_center = bm.verts.new((0.0, 0.0, 0.0))
    grid_verts = []

    for r in range(1, rings + 1):
        r_factor = r / rings
        row = []
        for s in range(segments):
            t = (s / segments) * 2 * math.pi
            
            # Heart / Peltate silhouette: t=0 -> Apex (+Y), t=pi -> Basal Notch (-Y)
            r_shape = 1.0 + 0.28 * math.cos(t) - 0.32 * math.cos(2 * t)
            
            # Sharpen apex tip near t=0
            if abs(t) < 0.6:
                r_shape += 0.16 * (math.cos(t / 0.6 * math.pi / 2) ** 2)

            x = r_factor * r_shape * (width * 0.5) * math.sin(t)
            y = r_factor * r_shape * (length * 0.5) * math.cos(t)

            # 3D Curvature & Droop
            # Transverse cupping (slight downward curve away from Y-axis)
            z = -0.14 * (abs(x) ** 1.35) / max(width * 0.5, 0.01)

            # Longitudinal arching (tip droops down)
            if y > 0:
                z -= 0.16 * ((y / (length * 0.5)) ** 1.7) * length
            else:
                z -= 0.07 * ((abs(y) / (length * 0.5)) ** 1.3) * length

            # Margin wave undulation
            if r_factor > 0.5:
                w_fac = (r_factor - 0.5) / 0.5
                z += 0.012 * length * math.sin(t * 7) * (w_fac ** 1.5)

            v = bm.verts.new((x, y, z))
            row.append(v)
        grid_verts.append(row)

    # Fan center faces
    for s in range(segments):
        s_next = (s + 1) % segments
        bm.faces.new((v_center, grid_verts[0][s], grid_verts[0][s_next]))

    # Quad rings
    for r in range(rings - 1):
        for s in range(segments):
            s_next = (s + 1) % segments
            v1 = grid_verts[r][s]
            v2 = grid_verts[r][s_next]
            v3 = grid_verts[r + 1][s_next]
            v4 = grid_verts[r + 1][s]
            bm.faces.new((v1, v2, v3, v4))

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(mesh)
    bm.free()

    # Solidify leaf thickness
    mod = obj.modifiers.new(name="Solidify", type='SOLIDIFY')
    mod.thickness = 0.0025

    for poly in mesh.polygons:
        poly.use_smooth = True

    if mat_leaf:
        obj.data.materials.append(mat_leaf)

    return obj

def create_leaf_veins(name, length=0.6, width=0.45, mat_vein=None):
    """Creates raised primary veins on the leaf underside, neatly trimmed inside margin."""
    mesh = bpy.data.meshes.new(name + "_mesh")
    obj = bpy.data.objects.new(name, mesh)
    bm = bmesh.new()

    def get_leaf_z(x, y):
        z = -0.14 * (abs(x) ** 1.35) / max(width * 0.5, 0.01)
        if y > 0:
            z -= 0.16 * ((y / (length * 0.5)) ** 1.7) * length
        else:
            z -= 0.07 * ((abs(y) / (length * 0.5)) ** 1.3) * length
        return z - 0.002

    def add_rib(start_pt, end_pt, r_start, r_end, num_steps=8, sides=5):
        pts = []
        for i in range(num_steps):
            t = i / (num_steps - 1)
            pos_xy = start_pt.lerp(end_pt, t)
            z = get_leaf_z(pos_xy.x, pos_xy.y)
            pts.append(Vector((pos_xy.x, pos_xy.y, z)))

        rings = []
        for i, pt in enumerate(pts):
            t = i / (num_steps - 1)
            r = r_start * (1.0 - t) + r_end * t
            if i < num_steps - 1:
                tang = (pts[i + 1] - pt).normalized()
            else:
                tang = (pt - pts[i - 1]).normalized()

            up = Vector((0, 0, 1))
            if abs(tang.dot(up)) > 0.9:
                up = Vector((1, 0, 0))
            right = tang.cross(up).normalized()
            norm = right.cross(tang).normalized()

            ring = []
            for s in range(sides):
                th = (s / sides) * 2 * math.pi
                off = (right * math.cos(th) + norm * math.sin(th)) * r
                ring.append(bm.verts.new(pt + off))
            rings.append(ring)

        for i in range(num_steps - 1):
            for s in range(sides):
                sn = (s + 1) % sides
                bm.faces.new((rings[i][s], rings[i][sn], rings[i + 1][sn], rings[i + 1][s]))

    # Main Midrib towards apex (stops at 75% length)
    add_rib(Vector((0, 0)), Vector((0, length * 0.38)), 0.0055, 0.0018)

    # Basal Veins towards lobes (stops safely inside lobes)
    add_rib(Vector((0, 0)), Vector((-width * 0.28, -length * 0.26)), 0.0045, 0.0015)
    add_rib(Vector((0, 0)), Vector((width * 0.28, -length * 0.26)), 0.0045, 0.0015)

    # Side Lateral Veins
    for i in range(1, 4):
        y_start = i * 0.09 * length
        w_fac = 1.0 - (i / 4.0) * 0.4
        add_rib(Vector((0, y_start)), Vector((-width * 0.26 * w_fac, y_start + 0.04 * length)), 0.003, 0.001)
        add_rib(Vector((0, y_start)), Vector((width * 0.26 * w_fac, y_start + 0.04 * length)), 0.003, 0.001)

    bm.to_mesh(mesh)
    bm.free()

    for poly in mesh.polygons:
        poly.use_smooth = True

    if mat_vein:
        obj.data.materials.append(mat_vein)

    return obj

def create_petiole(name, p0, p1, p2, r_start=0.016, r_end=0.007, segments=20, sides=10, mat_petiole=None):
    """Creates a smooth arching petiole stem using quadratic Bezier curve."""
    mesh = bpy.data.meshes.new(name + "_mesh")
    obj = bpy.data.objects.new(name, mesh)
    bm = bmesh.new()

    rings = []
    for i in range(segments + 1):
        t = i / segments
        # Quadratic Bezier equation
        pt = ((1 - t) ** 2) * p0 + 2 * (1 - t) * t * p1 + (t ** 2) * p2
        tangent = 2 * (1 - t) * (p1 - p0) + 2 * t * (p2 - p1)
        tangent.normalize()

        r = r_start * (1.0 - t) + r_end * t

        up = Vector((0, 0, 1))
        if abs(tangent.dot(up)) > 0.9:
            up = Vector((1, 0, 0))
        right = tangent.cross(up).normalized()
        norm = right.cross(tangent).normalized()

        ring = []
        for j in range(sides):
            th = (j / sides) * 2 * math.pi
            rx = math.cos(th) * r
            ry = math.sin(th) * r

            # Flatten inner side slightly at base for natural petiole sheath cross-section
            if t < 0.35 and ry < 0:
                ry *= (1.0 - 0.35 * (1.0 - t / 0.35))

            offset = right * rx + norm * ry
            v = bm.verts.new(pt + offset)
            ring.append(v)
        rings.append(ring)

    for i in range(segments):
        for j in range(sides):
            j_next = (j + 1) % sides
            bm.faces.new((rings[i][j], rings[i][j_next], rings[i + 1][j_next], rings[i + 1][j]))

    bm.to_mesh(mesh)
    bm.free()

    for poly in mesh.polygons:
        poly.use_smooth = True

    if mat_petiole:
        obj.data.materials.append(mat_petiole)

    return obj

def create_stem_base(name, mat_base=None):
    """Creates a central sheath bundle at origin where petioles cluster."""
    mesh = bpy.data.meshes.new(name + "_mesh")
    obj = bpy.data.objects.new(name, mesh)
    bm = bmesh.new()

    height = 0.16
    segments = 12
    sides = 12
    rings = []

    for i in range(segments + 1):
        t = i / segments
        z = t * height
        r = 0.045 * (1.0 - 0.45 * t)

        ring = []
        for j in range(sides):
            th = (j / sides) * 2 * math.pi
            x = math.cos(th) * r
            y = math.sin(th) * r
            ring.append(bm.verts.new((x, y, z)))
        rings.append(ring)

    for i in range(segments):
        for j in range(sides):
            j_next = (j + 1) % sides
            bm.faces.new((rings[i][j], rings[i][j_next], rings[i + 1][j_next], rings[i + 1][j]))

    bm.to_mesh(mesh)
    bm.free()

    for poly in mesh.polygons:
        poly.use_smooth = True

    if mat_base:
        obj.data.materials.append(mat_base)

    return obj

# ---------------------------------------------------------
# Scene Assembly
# ---------------------------------------------------------

def build_taro_plant():
    clear_scene()

    # Root object container
    root_obj = bpy.data.objects.new("Taro_Plant", None)
    bpy.context.scene.collection.objects.link(root_obj)

    # Materials
    mat_leaf = create_leaf_material()
    mat_vein = create_vein_material()
    mat_petiole = create_petiole_material()
    mat_base = create_base_material()

    collection = bpy.context.scene.collection

    # Central sheath base
    base_obj = create_stem_base("StemBase", mat_base=mat_base)
    collection.objects.link(base_obj)
    base_obj.parent = root_obj

    # Leaf Configuration: (azimuth_deg, petiole_height, petiole_spread, blade_len, blade_width, leaf_tilt_deg)
    leaf_configs = [
        # Main outer mature leaves (tall, wide spread, drooping outward)
        (0,    0.85, 0.45, 0.65, 0.48, 55),
        (55,   0.88, 0.48, 0.68, 0.50, 58),
        (115,  0.82, 0.44, 0.62, 0.45, 52),
        (170,  0.90, 0.50, 0.70, 0.52, 60),
        (225,  0.84, 0.46, 0.64, 0.46, 54),
        (285,  0.86, 0.47, 0.66, 0.48, 56),

        # Intermediate inner leaves (more upright, medium height)
        (30,   0.65, 0.28, 0.50, 0.36, 42),
        (140,  0.62, 0.26, 0.48, 0.34, 40),
        (255,  0.68, 0.30, 0.52, 0.38, 44),

        # Young central emerging leaf (steep, fresh)
        (320,  0.45, 0.14, 0.35, 0.24, 25),
    ]

    for idx, (angle_deg, height, spread, blade_len, blade_width, tilt_deg) in enumerate(leaf_configs):
        rad = math.radians(angle_deg)
        dir_xy = Vector((math.cos(rad), math.sin(rad), 0.0))

        # Petiole Bezier Control Points
        # p0: near central bundle base
        p0 = dir_xy * 0.025 + Vector((0, 0, 0.04))
        # p1: middle control point (mostly vertical with subtle outward curve)
        p1 = dir_xy * (spread * 0.35) + Vector((0, 0, height * 0.72))
        # p2: petiole tip (attached to leaf peltate point)
        p2 = dir_xy * spread + Vector((0, 0, height))

        # 1. Create Petiole Stem
        r_start = 0.018 * (height / 0.85) ** 0.5
        r_end = 0.008 * (height / 0.85) ** 0.5
        petiole_obj = create_petiole(f"Petiole_{idx+1}", p0, p1, p2, r_start, r_end, mat_petiole=mat_petiole)
        collection.objects.link(petiole_obj)
        petiole_obj.parent = root_obj

        # 2. Create Leaf Blade & Veins
        leaf_obj = create_leaf_blade(f"LeafBlade_{idx+1}", blade_len, blade_width, mat_leaf=mat_leaf)
        vein_obj = create_leaf_veins(f"LeafVeins_{idx+1}", blade_len, blade_width, mat_vein=mat_vein)
        collection.objects.link(leaf_obj)
        collection.objects.link(vein_obj)
        leaf_obj.parent = root_obj
        vein_obj.parent = root_obj

        # 3. Orient Leaf Assembly at Petiole Tip
        rad_tilt = math.radians(tilt_deg)
        
        # Leaf Y axis (points forward along leaf length, outward & down)
        leaf_y = (dir_xy * math.cos(rad_tilt) - Vector((0, 0, 1)) * math.sin(rad_tilt)).normalized()
        # Leaf X axis (horizontal lateral)
        leaf_x = Vector((0, 0, 1)).cross(dir_xy).normalized()
        # Leaf Z axis (upper surface normal)
        leaf_z = leaf_x.cross(leaf_y).normalized()

        rot_mat = Matrix((
            (leaf_x.x, leaf_y.x, leaf_z.x),
            (leaf_x.y, leaf_y.y, leaf_z.y),
            (leaf_x.z, leaf_y.z, leaf_z.z)
        )).to_4x4()

        transform = Matrix.Translation(p2) @ rot_mat
        leaf_obj.matrix_world = transform
        vein_obj.matrix_world = transform

build_taro_plant()