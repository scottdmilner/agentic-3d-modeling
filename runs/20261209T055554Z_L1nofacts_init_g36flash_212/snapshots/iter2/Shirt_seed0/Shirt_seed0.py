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

    # 1. Torso Base Grid Parameters
    nx = 20
    ny = 26

    x_min, x_max = -0.24, 0.24
    y_min, y_max = -0.38, 0.32

    grid_verts = {}

    # Build Torso Grid Vertices
    for j in range(ny + 1):
        v_y = j / ny
        y = y_min + v_y * (y_max - y_min)
        # Natural waist taper around mid-torso
        waist_factor = 1.0 - 0.035 * math.sin(v_y * math.pi)
        
        for i in range(nx + 1):
            v_x = i / nx
            x = (x_min + v_x * (x_max - x_min)) * waist_factor
            grid_verts[(i, j)] = bm.verts.new((x, y, 0.0))

    # Build Torso Grid Faces
    for j in range(ny):
        for i in range(nx):
            v00 = grid_verts[(i, j)]
            v10 = grid_verts[(i + 1, j)]
            v11 = grid_verts[(i + 1, j + 1)]
            v01 = grid_verts[(i, j + 1)]
            bm.faces.new((v00, v10, v11, v01))

    bm.verts.ensure_lookup_table()
    bm.faces.ensure_lookup_table()

    # 2. Cutout Neck Opening (Crew Neck Curve)
    cx, cy = 0.0, 0.24
    rx, ry = 0.095, 0.075

    faces_to_delete = []
    for f in bm.faces:
        c = f.calc_center_median()
        if (((c.x - cx) / rx) ** 2 + ((c.y - cy) / ry) ** 2) < 1.0:
            faces_to_delete.append(f)

    bmesh.ops.delete(bm, geom=faces_to_delete, context='FACES')

    # Remove orphaned vertices from neck hole
    orphan_verts = [v for v in bm.verts if len(v.link_faces) == 0]
    bmesh.ops.delete(bm, geom=orphan_verts, context='VERTS')

    bm.verts.ensure_lookup_table()
    bm.faces.ensure_lookup_table()

    # Smooth & shape neck boundary vertices into a smooth elliptical cutout
    neck_verts = [
        v for v in bm.verts
        if v.is_boundary and abs(v.co.x) < 0.14 and v.co.y > 0.12
    ]
    for v in neck_verts:
        angle = math.atan2(v.co.y - cy, v.co.x - cx)
        v.co.x = cx + rx * math.cos(angle)
        v.co.y = cy + ry * math.sin(angle)

    # 3. Create Raised Collar Rim / Neck Trim Band
    neck_edges = [
        e for e in bm.edges
        if e.is_boundary and all(abs(v.co.x) < 0.14 and v.co.y > 0.12 for v in e.verts)
    ]
    if neck_edges:
        res = bmesh.ops.extrude_edge_only(bm, edges=neck_edges)
        extruded_verts = [elem for elem in res['geom'] if isinstance(elem, bmesh.types.BMVert)]
        for v in extruded_verts:
            dx = v.co.x - cx
            dy = v.co.y - cy
            v.co.x = cx + dx * 0.84
            v.co.y = cy + dy * 0.84
            v.co.z += 0.014

    bm.verts.ensure_lookup_table()
    bm.edges.ensure_lookup_table()

    # 4. Attach Distinct Tapered Sleeve Panels (Left & Right)
    left_arm_verts = sorted(
        [v for v in bm.verts if v.is_boundary and v.co.x < -0.20 and v.co.y >= 0.06],
        key=lambda v: v.co.y
    )
    right_arm_verts = sorted(
        [v for v in bm.verts if v.is_boundary and v.co.x > 0.20 and v.co.y >= 0.06],
        key=lambda v: v.co.y
    )

    n_sleeve_steps = 10

    # Build Left Sleeve
    if left_arm_verts:
        prev_row = left_arm_verts
        n_pts = len(left_arm_verts)
        for k in range(1, n_sleeve_steps + 1):
            t = k / n_sleeve_steps
            curr_row = []
            for idx, v_base in enumerate(left_arm_verts):
                v_frac = idx / max(1, n_pts - 1)
                x_cuff = -0.64
                y_cuff = 0.02 + v_frac * (0.20 - 0.02)
                x = v_base.co.x * (1.0 - t) + x_cuff * t
                y = v_base.co.y * (1.0 - t) + y_cuff * t
                v_new = bm.verts.new((x, y, 0.0))
                curr_row.append(v_new)

            for idx in range(n_pts - 1):
                bm.faces.new((prev_row[idx], prev_row[idx + 1], curr_row[idx + 1], curr_row[idx]))
            prev_row = curr_row

        # Left Cuff Ribbed Band
        cuff_edges_L = [e for e in bm.edges if e.is_boundary and all(v.co.x < -0.60 for v in e.verts)]
        if cuff_edges_L:
            res_cuff = bmesh.ops.extrude_edge_only(bm, edges=cuff_edges_L)
            cuff_v = [elem for elem in res_cuff['geom'] if isinstance(elem, bmesh.types.BMVert)]
            for v in cuff_v:
                v.co.x -= 0.025
                v.co.z += 0.004

    # Build Right Sleeve
    if right_arm_verts:
        prev_row = right_arm_verts
        n_pts = len(right_arm_verts)
        for k in range(1, n_sleeve_steps + 1):
            t = k / n_sleeve_steps
            curr_row = []
            for idx, v_base in enumerate(right_arm_verts):
                v_frac = idx / max(1, n_pts - 1)
                x_cuff = 0.64
                y_cuff = 0.02 + v_frac * (0.20 - 0.02)
                x = v_base.co.x * (1.0 - t) + x_cuff * t
                y = v_base.co.y * (1.0 - t) + y_cuff * t
                v_new = bm.verts.new((x, y, 0.0))
                curr_row.append(v_new)

            for idx in range(n_pts - 1):
                bm.faces.new((prev_row[idx], prev_row[idx + 1], curr_row[idx + 1], curr_row[idx]))
            prev_row = curr_row

        # Right Cuff Ribbed Band
        cuff_edges_R = [e for e in bm.edges if e.is_boundary and all(v.co.x > 0.60 for v in e.verts)]
        if cuff_edges_R:
            res_cuff = bmesh.ops.extrude_edge_only(bm, edges=cuff_edges_R)
            cuff_v = [elem for elem in res_cuff['geom'] if isinstance(elem, bmesh.types.BMVert)]
            for v in cuff_v:
                v.co.x += 0.025
                v.co.z += 0.004

    # 5. Bottom Hem Trim Band
    hem_edges = [e for e in bm.edges if e.is_boundary and all(v.co.y < -0.37 for v in e.verts)]
    if hem_edges:
        res_hem = bmesh.ops.extrude_edge_only(bm, edges=hem_edges)
        hem_v = [elem for elem in res_hem['geom'] if isinstance(elem, bmesh.types.BMVert)]
        for v in hem_v:
            v.co.y -= 0.02
            v.co.z += 0.002

    bm.verts.ensure_lookup_table()
    bm.faces.ensure_lookup_table()

    # 6. Apply 3D Surface Shaping, Raised Arms, and Cloth Tension Wrinkles
    for v in bm.verts:
        x, y = v.co.x, v.co.y
        abs_x = abs(x)

        # Torso resting chest fullness
        if abs_x <= 0.24 and -0.38 <= y <= 0.32:
            z_torso = 0.016 * math.cos((x / 0.24) * (math.pi / 2.2)) * math.cos(((y + 0.05) / 0.37) * (math.pi / 2.2))
            v.co.z += max(0.0, z_torso)

        # Raised Arms Effect (Sleeves slightly elevated above surface)
        if abs_x > 0.23:
            arm_t = min(1.0, (abs_x - 0.23) / (0.64 - 0.23))
            # Smooth upward arch lifting sleeves up to ~4cm
            z_lift = 0.040 * math.sin(arm_t * math.pi * 0.85)

            # Sleeve cross-sectional 3D volume arch
            y_mid = 0.11 * (1.0 - arm_t) + 0.11 * arm_t
            y_span = 0.24 * (1.0 - arm_t) + 0.18 * arm_t
            v_arm = (y - (y_mid - y_span / 2.0)) / max(0.001, y_span)
            v_arm_clamped = max(0.0, min(1.0, v_arm))
            z_cross = 0.015 * math.sin(v_arm_clamped * math.pi)

            v.co.z += z_lift + z_cross

        # Shoulder Seam Transition Elevation
        if 0.18 <= abs_x <= 0.26 and y > 0.18:
            v.co.z += 0.008 * math.exp(-((abs_x - 0.24) ** 2) / 0.002)

        # Underarm tension wrinkles radiating from armpits
        d_pit_L = math.hypot(x + 0.24, y - 0.08)
        d_pit_R = math.hypot(x - 0.24, y - 0.08)
        w_tension = (
            0.0035 * math.sin(d_pit_L * 42.0) * math.exp(-d_pit_L * 4.0) +
            0.0035 * math.sin(d_pit_R * 42.0) * math.exp(-d_pit_R * 4.0)
        )
        v.co.z += w_tension

        # Fabric subtle stomach wave folds
        if abs_x <= 0.22 and -0.35 < y < 0.05:
            v.co.z += 0.0025 * math.sin(y * 26.0 + x * 5.0) * (1.0 - abs_x / 0.22)

    # Convert BMesh to standard Object Mesh
    mesh = bpy.data.meshes.new("ShirtMesh")
    bm.to_mesh(mesh)
    bm.free()

    shirt_obj = bpy.data.objects.new("Shirt", mesh)
    bpy.context.collection.objects.link(shirt_obj)
    bpy.context.view_layer.objects.active = shirt_obj
    shirt_obj.select_set(True)

    # Enable Smooth Shading across polygons
    for poly in shirt_obj.data.polygons:
        poly.use_smooth = True

    # Modifiers: Solidify for physical fabric thickness + Subsurf for organic cloth smoothness
    mod_solid = shirt_obj.modifiers.new(name="Solidify", type='SOLIDIFY')
    mod_solid.thickness = 0.003
    mod_solid.offset = 0.0

    mod_sub = shirt_obj.modifiers.new(name="Subsurf", type='SUBSURF')
    mod_sub.levels = 2
    mod_sub.render_levels = 3

build_shirt_mesh()
