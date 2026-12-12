import math
import bpy
import bmesh

def clear_scene():
    if bpy.context.object and bpy.context.object.mode != 'OBJECT':
        bpy.ops.object.mode_set(mode='OBJECT')
    bpy.ops.object.select_all(action='SELECT')
    bpy.ops.object.delete(use_global=False)

def build_shirt_mesh():
    clear_scene()

    bm = bmesh.new()

    # Grid specifications for structured, continuous garment topology
    nx_sleeve = 10
    nx_torso = 18  # Even number for symmetry
    nx_total = 2 * nx_sleeve + nx_torso

    ny_lower = 12  # Torso hem to underarm
    ny_upper = 14  # Underarm to shoulder
    ny_total = ny_lower + ny_upper

    # Key dimensional coordinates (in meters)
    x_cuff_L = -0.62
    x_armhole_L = -0.23
    x_armhole_R = 0.23
    x_cuff_R = 0.62

    y_hem = -0.42
    y_underarm = -0.05
    y_shoulder = 0.32

    y_cuff_bot = 0.02
    y_cuff_top = 0.22

    # Vertex map: (col, row) -> BMVert
    vert_map = {}

    for row in range(ny_total + 1):
        # Lower rows cover torso only; upper rows cover sleeves + upper torso
        if row < ny_lower:
            col_min = nx_sleeve
            col_max = nx_sleeve + nx_torso
        else:
            col_min = 0
            col_max = nx_total

        v_lower = row / ny_lower if row <= ny_lower else 1.0
        v_upper = (row - ny_lower) / ny_upper if row >= ny_lower else 0.0

        for col in range(col_min, col_max + 1):
            if col < nx_sleeve:
                # Left Sleeve
                u = col / nx_sleeve  # 0 at cuff, 1 at armhole
                v = v_upper
                x = x_cuff_L + u * (x_armhole_L - x_cuff_L)

                y_top_here = y_cuff_top * (1 - u) + y_shoulder * u
                y_bot_here = y_cuff_bot * (1 - u) + y_underarm * u
                y = y_bot_here + v * (y_top_here - y_bot_here)

            elif col <= nx_sleeve + nx_torso:
                # Main Torso Body
                u_torso = (col - nx_sleeve) / nx_torso  # 0 at L armhole, 1 at R armhole
                x_base = x_armhole_L + u_torso * (x_armhole_R - x_armhole_L)

                if row <= ny_lower:
                    # Lower torso
                    y = y_hem + v_lower * (y_underarm - y_hem)
                    # Natural waist taper
                    waist_taper = 1.0 - 0.04 * math.sin(v_lower * math.pi)
                    x = x_base * waist_taper
                else:
                    # Upper torso
                    y = y_underarm + v_upper * (y_shoulder - y_underarm)
                    # Gentle shoulder slope towards sleeve attachment
                    shoulder_dip = 0.03 * (abs(u_torso - 0.5) * 2.0)**1.5
                    y -= shoulder_dip * v_upper
                    x = x_base

            else:
                # Right Sleeve
                u = (col - (nx_sleeve + nx_torso)) / nx_sleeve  # 0 at armhole, 1 at cuff
                v = v_upper
                x = x_armhole_R + u * (x_cuff_R - x_armhole_R)

                y_top_here = y_shoulder * (1 - u) + y_cuff_top * u
                y_bot_here = y_underarm * (1 - u) + y_cuff_bot * u
                y = y_bot_here + v * (y_top_here - y_bot_here)

            vert = bm.verts.new((x, y, 0.0))
            vert_map[(col, row)] = vert

    # Generate Quad Faces across the topology
    for row in range(ny_total):
        if row < ny_lower:
            c_min = nx_sleeve
            c_max = nx_sleeve + nx_torso
        else:
            c_min = 0
            c_max = nx_total

        for col in range(c_min, c_max):
            v00 = vert_map.get((col, row))
            v10 = vert_map.get((col + 1, row))
            v11 = vert_map.get((col + 1, row + 1))
            v01 = vert_map.get((col, row + 1))

            if v00 and v10 and v11 and v01:
                bm.faces.new((v00, v10, v11, v01))

    bm.verts.ensure_lookup_table()
    bm.faces.ensure_lookup_table()

    # Form collar / neck cutout hole
    faces_to_delete = []
    for face in bm.faces:
        center = face.calc_center_median()
        cx, cy = center.x, center.y
        dx = cx / 0.105
        dy = (cy - 0.24) / 0.105
        if (dx * dx + dy * dy < 1.0) and cy > 0.14:
            faces_to_delete.append(face)

    bmesh.ops.delete(bm, geom=faces_to_delete, context='FACES')

    # Remove unreferenced vertices after neck hole creation
    unused_verts = [v for v in bm.verts if not v.link_faces]
    bmesh.ops.delete(bm, geom=unused_verts, context='VERTS')

    bm.verts.ensure_lookup_table()
    bm.faces.ensure_lookup_table()

    # Apply 3D shape, raised arms elevation, draping, and cloth wrinkles
    for v in bm.verts:
        x, y = v.co.x, v.co.y
        abs_x = abs(x)

        # 1. Torso chest & stomach resting fullness
        if abs_x <= 0.23:
            torso_fullness = 0.015 * (1.0 - (x / 0.23)**2) * (1.0 - ((y + 0.05) / 0.38)**2)
            v.co.z += max(0.0, torso_fullness)

        # 2. Raised arms effect (arms elevated above body surface)
        if abs_x > 0.21:
            arm_ratio = min(1.0, (abs_x - 0.21) / (0.62 - 0.21))
            # Upward arch lifting sleeves slightly from ground plane (up to 4.2 cm)
            arm_lift = 0.042 * math.sin(arm_ratio * math.pi * 0.9)

            # Sleeve cross-sectional curvature (3D sleeve volume)
            y_top_loc = y_shoulder * (1 - arm_ratio) + y_cuff_top * arm_ratio
            y_bot_loc = y_underarm * (1 - arm_ratio) + y_cuff_bot * arm_ratio
            if y_top_loc > y_bot_loc:
                v_arm = (y - y_bot_loc) / (y_top_loc - y_bot_loc)
                cross_arch = 0.016 * math.sin(v_arm * math.pi)
            else:
                cross_arch = 0.0

            v.co.z += arm_lift + cross_arch

        # 3. Shoulder seam transition smooth lift
        if 0.16 < abs_x <= 0.26 and y > 0.10:
            shoulder_lift = 0.02 * math.exp(-((abs_x - 0.22)**2) / 0.003)
            v.co.z += shoulder_lift

        # 4. Realistic tension folds & fabric wrinkles
        # Underarm radiating tension
        d_armpit_L = math.hypot(x + 0.23, y - (-0.05))
        d_armpit_R = math.hypot(x - 0.23, y - (-0.05))
        w_tension = (
            0.004 * math.sin(d_armpit_L * 38.0) * math.exp(-d_armpit_L * 3.0) +
            0.004 * math.sin(d_armpit_R * 38.0) * math.exp(-d_armpit_R * 3.0)
        )
        v.co.z += w_tension

        # Soft stomach horizontal folds
        if abs_x <= 0.22 and -0.38 < y < 0.10:
            w_body = 0.003 * math.sin(y * 28.0 + x * 4.0) * (1.0 - abs_x / 0.22)
            v.co.z += w_body

        # Sleeve ripples
        if abs_x > 0.23:
            w_sleeve = 0.0035 * math.sin(abs_x * 35.0 + y * 12.0)
            v.co.z += w_sleeve

    # Extrude collar trim band along neck boundary
    neck_edges = [
        e for e in bm.edges
        if e.is_boundary and all(abs(v.co.x) < 0.16 and v.co.y > 0.10 for v in e.verts)
    ]
    if neck_edges:
        extruded = bmesh.ops.extrude_edge_only(bm, edges=neck_edges)
        extruded_verts = [elem for elem in extruded['geom'] if isinstance(elem, bmesh.types.BMVert)]
        for v in extruded_verts:
            v.co.z += 0.008
            v.co.x *= 0.94
            v.co.y = 0.24 + (v.co.y - 0.24) * 0.94

    # Build Object Mesh
    mesh = bpy.data.meshes.new("ShirtMesh")
    bm.to_mesh(mesh)
    bm.free()

    shirt_obj = bpy.data.objects.new("Shirt", mesh)
    bpy.context.collection.objects.link(shirt_obj)
    bpy.context.view_layer.objects.active = shirt_obj
    shirt_obj.select_set(True)

    # Enable Smooth Shading
    for poly in shirt_obj.data.polygons:
        poly.use_smooth = True

    # Solidify Modifier for physical fabric thickness
    mod_solid = shirt_obj.modifiers.new(name="Solidify", type='SOLIDIFY')
    mod_solid.thickness = 0.003
    mod_solid.offset = 0.0

    # Subdivision Surface Modifier for smooth organic cloth curvature
    mod_sub = shirt_obj.modifiers.new(name="Subsurf", type='SUBSURF')
    mod_sub.levels = 2
    mod_sub.render_levels = 3

build_shirt_mesh()
