import bpy
import bmesh
import math
import random
from mathutils import Vector, Matrix

def clear_scene():
    """Remove default scene objects and materials cleanly."""
    for obj in list(bpy.data.objects):
        bpy.data.objects.remove(obj, do_unlink=True)
    for mesh in list(bpy.data.meshes):
        bpy.data.meshes.remove(mesh, do_unlink=True)
    for mat in list(bpy.data.materials):
        bpy.data.materials.remove(mat, do_unlink=True)

# ---------------------------------------------------------
# Materials Creation (Light Green Taro Palette)
# ---------------------------------------------------------

def create_leaf_material():
    mat = bpy.data.materials.new(name="TaroLeafMat")
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    bsdf = nodes.get("Principled BSDF")
    if bsdf:
        # Light organic green with subtle translucency
        bsdf.inputs["Base Color"].default_value = (0.34, 0.65, 0.22, 1.0)
        bsdf.inputs["Roughness"].default_value = 0.35
        if "Subsurface Weight" in bsdf.inputs:
            bsdf.inputs["Subsurface Weight"].default_value = 0.18
        if "Subsurface Radius" in bsdf.inputs:
            bsdf.inputs["Subsurface Radius"].default_value = (0.4, 0.7, 0.2)
    return mat

def create_vein_material():
    mat = bpy.data.materials.new(name="TaroVeinMat")
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    bsdf = nodes.get("Principled BSDF")
    if bsdf:
        # Pale yellowish-green for distinct leaf ribs
        bsdf.inputs["Base Color"].default_value = (0.52, 0.78, 0.35, 1.0)
        bsdf.inputs["Roughness"].default_value = 0.4
    return mat

def create_petiole_material():
    mat = bpy.data.materials.new(name="TaroPetioleMat")
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    bsdf = nodes.get("Principled BSDF")
    if bsdf:
        # Smooth stem light green
        bsdf.inputs["Base Color"].default_value = (0.40, 0.70, 0.26, 1.0)
        bsdf.inputs["Roughness"].default_value = 0.3
    return mat

def create_stem_base_material():
    mat = bpy.data.materials.new(name="TaroStemBaseMat")
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    bsdf = nodes.get("Principled BSDF")
    if bsdf:
        # Pale whitish-green for lower sheath cluster
        bsdf.inputs["Base Color"].default_value = (0.60, 0.76, 0.48, 1.0)
        bsdf.inputs["Roughness"].default_value = 0.5
    return mat

# ---------------------------------------------------------
# Procedural Geometry Generators
# ---------------------------------------------------------

def create_leaf_blade(name, length=1.0, width=0.7, curve_tip=0.25, wave_amp=0.025, mat_leaf=None):
    """Creates a heart/arrow-shaped peltate leaf blade mesh."""
    mesh = bpy.data.meshes.new(name + "_mesh")
    obj = bpy.data.objects.new(name, mesh)
    bm = bmesh.new()

    rings = 16
    segments = 36

    # Radial fan center at peltate stem attachment point
    v_center = bm.verts.new((0.0, 0.0, 0.0))
    grid_verts = []

    for r in range(1, rings + 1):
        r_factor = r / rings
        row = []
        for s in range(segments):
            t = (s / segments) * 2 * math.pi
            sin_t = math.sin(t)
            cos_t = math.cos(t)

            # Heart / Peltate leaf silhouette formula
            # t=0 -> Apex (+Y), t=pi -> Basal Sinus (-Y)
            bx = sin_t * (0.62 - 0.22 * cos_t)
            by = cos_t * (0.72 + 0.22 * cos_t) - 0.10

            x = bx * width
            y = by * length

            rf = math.pow(r_factor, 0.85)
            vx = x * rf
            vy = y * rf

            # 3D Droop & Curvature
            norm_y = vy / (length + 1e-5)
            if norm_y > 0:
                vz = -curve_tip * (norm_y ** 2)
            else:
                vz = -curve_tip * 0.45 * (norm_y ** 2)

            # Lateral edge droop
            norm_x = vx / (width * 0.5 + 1e-5)
            vz -= 0.12 * curve_tip * (norm_x ** 2) * rf

            # Edge margin wave undulations
            if r_factor > 0.3:
                edge_f = (r_factor - 0.3) / 0.7
                vz += wave_amp * math.sin(t * 7) * (edge_f ** 1.5)

            v = bm.verts.new((vx, vy, vz))
            row.append(v)
        grid_verts.append(row)

    # Center fan faces
    for s in range(segments):
        s_next = (s + 1) % segments
        bm.faces.new((v_center, grid_verts[0][s], grid_verts[0][s_next]))

    # Quad ring faces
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

    # Solidify for realistic leaf thickness
    mod_sol = obj.modifiers.new(name="Solidify", type='SOLIDIFY')
    mod_sol.thickness = 0.0035

    for poly in mesh.polygons:
        poly.use_smooth = True

    if mat_leaf:
        obj.data.materials.append(mat_leaf)

    return obj

def create_leaf_veins(name, length, width, curve_tip, mat_vein=None):
    """Creates 3D structural veins on the leaf underside, constrained within blade margins."""
    mesh = bpy.data.meshes.new(name + "_mesh")
    obj = bpy.data.objects.new(name, mesh)
    bm = bmesh.new()

    def get_leaf_z(x, y):
        norm_y = y / length
        if norm_y > 0:
            vz = -curve_tip * (norm_y ** 2)
        else:
            vz = -curve_tip * 0.45 * (norm_y ** 2)
        norm_x = x / (width * 0.5 + 1e-5)
        vz -= 0.12 * curve_tip * (norm_x ** 2)
        return vz - 0.0025

    def get_leaf_half_width(y_val):
        """Calculates safe internal boundary width at y coordinate."""
        y_norm = y_val / length
        if y_norm >= 0:
            rel = max(0.0, 1.0 - (y_norm / 0.82) ** 1.4)
            return 0.54 * width * (rel ** 0.5)
        else:
            rel = max(0.0, 1.0 - (abs(y_norm) / 0.58) ** 1.4)
            return 0.56 * width * (rel ** 0.5)

    def add_tube(points, radii, sides=6):
        tube_verts = []
        n_pts = len(points)
        if n_pts < 2:
            return
        for i, (pt, r) in enumerate(zip(points, radii)):
            if i < n_pts - 1:
                tang = (points[i + 1] - pt).normalized()
            else:
                tang = (pt - points[i - 1]).normalized()

            up = Vector((0, 0, 1))
            if abs(tang.dot(up)) > 0.9:
                up = Vector((1, 0, 0))
            right = tang.cross(up).normalized()
            norm = right.cross(tang).normalized()

            ring = []
            for s in range(sides):
                th = (s / sides) * 2 * math.pi
                offset = (right * math.cos(th) + norm * math.sin(th)) * r
                v = bm.verts.new(pt + offset)
                ring.append(v)
            tube_verts.append(ring)

        for i in range(n_pts - 1):
            for s in range(sides):
                s_next = (s + 1) % sides
                bm.faces.new((tube_verts[i][s], tube_verts[i][s_next],
                              tube_verts[i + 1][s_next], tube_verts[i + 1][s]))
        
        # Cap end faces cleanly so tubes don't show open rims
        bm.faces.new(tube_verts[0][::-1])
        bm.faces.new(tube_verts[-1])

    # Main Midrib (runs towards apex, safely inside tip)
    n_pts = 12
    mid_pts = []
    mid_radii = []
    for i in range(n_pts):
        t = i / (n_pts - 1)
        y = t * 0.76 * length
        x = 0.0
        z = get_leaf_z(x, y)
        mid_pts.append(Vector((x, y, z)))
        r = 0.008 * (1.0 - 0.8 * t) * (width / 0.7)
        mid_radii.append(max(r, 0.0006))
    add_tube(mid_pts, mid_radii)

    # Basal Veins (towards top lobes, stay well inside edge boundary)
    for side in [-1, 1]:
        b_pts = []
        b_radii = []
        n_b = 8
        for i in range(n_b):
            t = i / (n_b - 1)
            y = -t * 0.38 * length
            hw = get_leaf_half_width(y)
            x = side * t * 0.65 * hw
            z = get_leaf_z(x, y)
            b_pts.append(Vector((x, y, z)))
            r = 0.0065 * (1.0 - 0.8 * t) * (width / 0.7)
            b_radii.append(max(r, 0.0005))
        add_tube(b_pts, b_radii)

    # Lateral Branching Veins (proportionally scaled to leaf half-width)
    num_side_veins = 5
    for i in range(1, num_side_veins + 1):
        t_start = i / (num_side_veins + 1)
        y_start = t_start * 0.70 * length
        for side in [-1, 1]:
            s_pts = []
            s_radii = []
            n_s = 6
            for j in range(n_s):
                tj = j / (n_s - 1)
                y = y_start + tj * 0.05 * length
                hw = get_leaf_half_width(y)
                x = side * (0.05 + tj * 0.62) * hw
                z = get_leaf_z(x, y)
                s_pts.append(Vector((x, y, z)))
                r = 0.004 * (1.0 - 0.82 * tj) * (width / 0.7)
                s_radii.append(max(r, 0.0004))
            add_tube(s_pts, s_radii)

    bm.to_mesh(mesh)
    bm.free()

    for poly in mesh.polygons:
        poly.use_smooth = True

    if mat_vein:
        obj.data.materials.append(mat_vein)

    return obj

def create_petiole(name, p0, p1, p2, r_start=0.022, r_end=0.011, segments=24, ring_verts=12, mat_petiole=None):
    """Creates a smooth curved petiole stem with D-shaped cross section at base."""
    mesh = bpy.data.meshes.new(name + "_mesh")
    obj = bpy.data.objects.new(name, mesh)
    bm = bmesh.new()

    rings = []
    for i in range(segments + 1):
        t = i / segments
        # Quadratic Bezier curve evaluation
        pt = (1 - t) ** 2 * p0 + 2 * (1 - t) * t * p1 + t ** 2 * p2
        tangent = 2 * (1 - t) * (p1 - p0) + 2 * t * (p2 - p1)
        tangent.normalize()

        r = r_start * (1.0 - t) + r_end * t

        up = Vector((0, 0, 1))
        if abs(tangent.dot(up)) > 0.92:
            up = Vector((1, 0, 0))
        right = tangent.cross(up).normalized()
        norm = right.cross(tangent).normalized()

        ring = []
        for j in range(ring_verts):
            theta = (j / ring_verts) * 2 * math.pi
            rx = math.cos(theta) * r
            ry = math.sin(theta) * r

            # Groove/flatten the inner side near stem base for realism
            if t < 0.45:
                groove_f = (1.0 - t / 0.45)
                if ry < 0:
                    ry *= (1.0 - 0.45 * groove_f)

            offset = right * rx + norm * ry
            v = bm.verts.new(pt + offset)
            ring.append(v)
        rings.append(ring)

    for i in range(segments):
        for j in range(ring_verts):
            j_next = (j + 1) % ring_verts
            v1 = rings[i][j]
            v2 = rings[i][j_next]
            v3 = rings[i + 1][j_next]
            v4 = rings[i + 1][j]
            bm.faces.new((v1, v2, v3, v4))

    bm.to_mesh(mesh)
    bm.free()

    for poly in mesh.polygons:
        poly.use_smooth = True

    if mat_petiole:
        obj.data.materials.append(mat_petiole)

    return obj

def create_base_sheaths(name, count=5, mat_base=None):
    """Creates overlapping basal sheaths around the plant origin."""
    mesh = bpy.data.meshes.new(name + "_mesh")
    obj = bpy.data.objects.new(name, mesh)
    bm = bmesh.new()

    for k in range(count):
        angle = (k / count) * 2 * math.pi + 0.3
        h = 0.18 + 0.04 * (k % 3)
        r_bottom = 0.045 - 0.003 * k
        r_top = 0.025 - 0.002 * k

        segments = 14
        v_bottom = []
        v_top = []
        for s in range(segments):
            th = (s / segments) * math.pi * 1.3 - 0.3 * math.pi + angle
            cos_t, sin_t = math.cos(th), math.sin(th)

            vb = bm.verts.new((cos_t * r_bottom, sin_t * r_bottom, 0.0))
            vt = bm.verts.new((cos_t * r_top, sin_t * r_top, h))
            v_bottom.append(vb)
            v_top.append(vt)

        for s in range(segments - 1):
            bm.faces.new((v_bottom[s], v_bottom[s + 1], v_top[s + 1], v_top[s]))

    bm.to_mesh(mesh)
    bm.free()

    # Solidify sheath shells
    mod = obj.modifiers.new(name="Solidify", type='SOLIDIFY')
    mod.thickness = 0.003

    for poly in mesh.polygons:
        poly.use_smooth = True

    if mat_base:
        obj.data.materials.append(mat_base)

    return obj

def create_rolled_central_shoot(name, mat_leaf=None):
    """Creates an unrolling young leaf spire in the center of the crown."""
    mesh = bpy.data.meshes.new(name + "_mesh")
    obj = bpy.data.objects.new(name, mesh)
    bm = bmesh.new()

    height = 0.48
    segments = 18
    ring_verts = 10
    rings = []

    for i in range(segments + 1):
        t = i / segments
        z = t * height
        r = 0.012 * (1.0 - 0.75 * t)
        curve_x = 0.03 * (t ** 1.8)

        ring = []
        for j in range(ring_verts):
            th = (j / ring_verts) * 2 * math.pi
            # Spiral cross section
            sp_r = r * (1.0 + 0.15 * math.sin(th * 2))
            x = curve_x + math.cos(th) * sp_r
            y = math.sin(th) * sp_r
            v = bm.verts.new((x, y, z + 0.02))
            ring.append(v)
        rings.append(ring)

    for i in range(segments):
        for j in range(ring_verts):
            j_next = (j + 1) % ring_verts
            bm.faces.new((rings[i][j], rings[i][j_next], rings[i + 1][j_next], rings[i + 1][j]))

    bm.to_mesh(mesh)
    bm.free()

    for poly in mesh.polygons:
        poly.use_smooth = True

    if mat_leaf:
        obj.data.materials.append(mat_leaf)

    return obj

# ---------------------------------------------------------
# Main Scene Construction
# ---------------------------------------------------------

def generate_taro_plant():
    clear_scene()

    # Create root object
    root_obj = bpy.data.objects.new("Taro_Plant", None)
    bpy.context.scene.collection.objects.link(root_obj)

    # Initialize materials
    mat_leaf = create_leaf_material()
    mat_vein = create_vein_material()
    mat_petiole = create_petiole_material()
    mat_base = create_stem_base_material()

    # Leaves configuration: (angle_deg, tilt_deg, stem_len, blade_len, blade_width, curve_tip, droop_deg)
    leaf_configs = [
        # Large mature outer leaves (leaning outward, drooping gracefully)
        (0,    46, 1.50, 1.05, 0.74, 0.28, 42),
        (72,   44, 1.45, 1.00, 0.70, 0.26, 40),
        (144,  48, 1.55, 1.08, 0.76, 0.30, 44),
        (216,  45, 1.42, 0.96, 0.68, 0.25, 38),
        (288,  47, 1.48, 1.02, 0.72, 0.27, 41),

        # Intermediate leaves
        (36,   30, 1.18, 0.80, 0.56, 0.20, 30),
        (108,  28, 1.12, 0.76, 0.53, 0.18, 28),
        (180,  32, 1.22, 0.84, 0.58, 0.21, 32),
        (252,  27, 1.08, 0.73, 0.50, 0.17, 26),

        # Young inner leaves (more upright)
        (320,  17, 0.82, 0.55, 0.38, 0.12, 18),
        (160,  15, 0.72, 0.48, 0.33, 0.10, 15),
    ]

    collection = bpy.context.scene.collection

    for idx, (angle_deg, tilt_deg, stem_len, blade_len, blade_width, curve_tip, droop_deg) in enumerate(leaf_configs):
        rad_angle = math.radians(angle_deg)
        rad_tilt = math.radians(tilt_deg)

        # 1. Stem Curve Control Points
        p0 = Vector((0.025 * math.cos(rad_angle), 0.025 * math.sin(rad_angle), 0.04))

        dir_x = math.cos(rad_angle) * math.sin(rad_tilt)
        dir_y = math.sin(rad_angle) * math.sin(rad_tilt)
        dir_z = math.cos(rad_tilt)
        stem_dir = Vector((dir_x, dir_y, dir_z)).normalized()

        p2 = p0 + stem_dir * stem_len

        # Natural arching control point
        arch_up = Vector((0, 0, 0.13 * stem_len))
        arch_out = Vector((math.cos(rad_angle), math.sin(rad_angle), 0.0)) * (0.09 * stem_len)
        p1 = p0 + stem_dir * (0.48 * stem_len) + arch_up + arch_out

        # 2. Build Petiole Stem
        r_start = 0.023 * (blade_len / 1.0) ** 0.5
        r_end = 0.011 * (blade_len / 1.0) ** 0.5
        petiole_obj = create_petiole(f"Petiole_{idx+1}", p0, p1, p2, r_start, r_end,
                                     mat_petiole=mat_petiole)
        collection.objects.link(petiole_obj)
        petiole_obj.parent = root_obj

        # 3. Build Leaf Blade & Veins
        leaf_obj = create_leaf_blade(f"LeafBlade_{idx+1}", blade_len, blade_width,
                                     curve_tip, wave_amp=0.025, mat_leaf=mat_leaf)
        vein_obj = create_leaf_veins(f"LeafVeins_{idx+1}", blade_len, blade_width,
                                     curve_tip, mat_vein=mat_vein)

        collection.objects.link(leaf_obj)
        collection.objects.link(vein_obj)
        leaf_obj.parent = root_obj
        vein_obj.parent = root_obj

        # 4. Orient Leaf Assembly at Petiole Tip
        rad_droop = math.radians(droop_deg)
        horiz_dir = Vector((math.cos(rad_angle), math.sin(rad_angle), 0.0))

        # Local Y: points along leaf length (outward & drooping down)
        Y_axis = (horiz_dir * math.cos(rad_droop) - Vector((0, 0, 1)) * math.sin(rad_droop)).normalized()
        # Local X: across leaf width
        X_axis = Y_axis.cross(Vector((0, 0, 1))).normalized()
        # Local Z: leaf upper surface normal
        Z_axis = X_axis.cross(Y_axis).normalized()

        rot_mat = Matrix((
            (X_axis.x, Y_axis.x, Z_axis.x),
            (X_axis.y, Y_axis.y, Z_axis.y),
            (X_axis.z, Y_axis.z, Z_axis.z)
        )).to_4x4()

        transform_matrix = Matrix.Translation(p2) @ rot_mat

        leaf_obj.matrix_world = transform_matrix
        vein_obj.matrix_world = transform_matrix

    # 5. Add Base Sheaths & Emerging Shoot
    sheaths_obj = create_base_sheaths("BaseSheaths", count=6, mat_base=mat_base)
    collection.objects.link(sheaths_obj)
    sheaths_obj.parent = root_obj

    shoot_obj = create_rolled_central_shoot("CentralShoot", mat_leaf=mat_leaf)
    collection.objects.link(shoot_obj)
    shoot_obj.parent = root_obj

generate_taro_plant()
