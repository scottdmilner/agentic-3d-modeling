import math
import bpy
import bmesh
import mathutils


def clear_scene():
    """Clear default objects and reset 3D cursor."""
    for obj in list(bpy.data.objects):
        bpy.data.objects.remove(obj, do_unlink=True)
    for mesh in list(bpy.data.meshes):
        bpy.data.meshes.remove(mesh)
    for mat in list(bpy.data.materials):
        bpy.data.materials.remove(mat)
    if hasattr(bpy.context.scene, "cursor"):
        bpy.context.scene.cursor.location = (0.0, 0.0, 0.0)


def build_scallop_valve(name="ScallopValve", is_upper=True):
    """Procedurally construct a detailed fan-shaped scallop valve with radiating ribs,
    concentric growth rings, scalloped outer margin, and textured auricles (ears).
    """
    mesh = bpy.data.meshes.new(name + "_mesh")
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)

    bm = bmesh.new()

    # Geometry parameters
    R0 = 1.75
    theta_max = math.radians(52.0)  # Total half-angle of the main fan
    nu_fan = 60  # Radial resolution
    num_ribs = 17  # Number of prominent costae/ribs
    nv_fan = num_ribs * 6 + 1  # Angular resolution (smooth quad flow per rib)

    # Convexity dome height and rib amplitude
    H_dome = 0.28 if is_upper else 0.42
    rib_amp = 0.048 if is_upper else 0.040
    nu_ear = 16  # Lateral resolution for ears

    # --- 1. Construct Main Fan Grid ---
    fan_grid = []

    for i in range(nu_fan):
        u = i / (nu_fan - 1)
        u_warped = u**0.92  # Slight radial distribution warp

        row = []
        for j in range(nv_fan):
            v = j / (nv_fan - 1)
            theta = (v - 0.5) * 2.0 * theta_max

            # Primary radiating rib cross-section (squarish-rounded wave)
            rib_phase = v * num_ribs * 2.0 * math.pi
            cos_p = math.cos(rib_phase)
            w_main = math.copysign(abs(cos_p) ** 0.75, cos_p)

            # Secondary fine riblets between main ribs
            w_sub = 0.16 * math.cos(rib_phase * 3.0)
            rib_total = w_main + w_sub

            # Concentric growth rings and major growth pause steps
            g_fine = math.sin(u * 24.0 * 2.0 * math.pi) * 0.35
            g_coarse = math.sin(u * 6.0 * 2.0 * math.pi) * 0.5
            g_steps = math.sin(u * 3.0 * 2.0 * math.pi) * 0.4
            growth_total = g_fine + g_coarse + g_steps

            # Fan outer radius profile with scalloped boundary fluting
            r_max = R0 * (
                1.0
                - 0.15 * (theta / theta_max) ** 2
                - 0.04 * (theta / theta_max) ** 4
            )
            r_max *= 1.0 + 0.018 * rib_total * (u**1.4)

            r = u_warped * r_max

            # Main dome curvature
            z_dome = (
                H_dome
                * math.sin(math.pi * (u**0.68))
                * (1.0 - 0.32 * (theta / theta_max) ** 2)
            )

            # Normal-like displacement for radiating ribs
            z_rib = (
                rib_amp
                * (u**1.1)
                * rib_total
                * (0.25 + 0.75 * math.sin(math.pi * u))
            )

            # Concentric growth line height
            z_growth = 0.0065 * u * growth_total

            x = r * math.sin(theta)
            y = r * math.cos(theta)
            z = z_dome + z_rib + z_growth

            vert = bm.verts.new((x, y, z))
            row.append(vert)

        fan_grid.append(row)

    # Connect main fan faces
    for i in range(nu_fan - 1):
        for j in range(nv_fan - 1):
            v0 = fan_grid[i][j]
            v1 = fan_grid[i][j + 1]
            v2 = fan_grid[i + 1][j + 1]
            v3 = fan_grid[i + 1][j]
            bm.faces.new((v0, v1, v2, v3))

    # --- 2. Construct Right Ear (Auricle) ---
    right_ear_grid = []
    X_hinge_r = 0.68
    X_notch_r = 0.62
    Y_notch_r = 0.36

    for k in range(nu_ear):
        u_e = (k + 1) / nu_ear
        row = []
        for i in range(nu_fan):
            v_e = i / (nu_fan - 1)
            P_inner = fan_grid[i][nv_fan - 1].co

            if v_e <= 0.6:
                t_e = v_e / 0.6
                x_out = (1.0 - t_e) * X_hinge_r + t_e * X_notch_r
                y_out = (1.0 - t_e) * 0.01 + t_e * Y_notch_r
                z_out = P_inner.z * 0.25
            else:
                t_e = (v_e - 0.6) / 0.4
                x_out = (1.0 - t_e) * X_notch_r + t_e * P_inner.x
                y_out = (1.0 - t_e) * Y_notch_r + t_e * P_inner.y
                z_out = P_inner.z

            x = (1.0 - u_e) * P_inner.x + u_e * x_out
            y = (1.0 - u_e) * P_inner.y + u_e * y_out
            z_base = (1.0 - u_e) * P_inner.z + u_e * z_out
            z_striation = 0.0035 * (1.0 - u_e) * math.sin(v_e * 20.0 * math.pi)
            z = z_base + z_striation

            if k == 0:
                vert = fan_grid[i][nv_fan - 1]
            else:
                vert = bm.verts.new((x, y, z))
            row.append(vert)
        right_ear_grid.append(row)

    full_right_grid = [fan_grid[i][nv_fan - 1] for i in range(nu_fan)]
    ear_rows_r = [full_right_grid] + right_ear_grid[1:]

    for k in range(len(ear_rows_r) - 1):
        for i in range(nu_fan - 1):
            v0 = ear_rows_r[k][i]
            v1 = ear_rows_r[k + 1][i]
            v2 = ear_rows_r[k + 1][i + 1]
            v3 = ear_rows_r[k][i + 1]
            bm.faces.new((v0, v1, v2, v3))

    # --- 3. Construct Left Ear (Auricle) ---
    left_ear_grid = []
    X_hinge_l = -0.68
    X_notch_l = -0.62
    Y_notch_l = 0.36

    for k in range(nu_ear):
        u_e = (k + 1) / nu_ear
        row = []
        for i in range(nu_fan):
            v_e = i / (nu_fan - 1)
            P_inner = fan_grid[i][0].co

            if v_e <= 0.6:
                t_e = v_e / 0.6
                x_out = (1.0 - t_e) * X_hinge_l + t_e * X_notch_l
                y_out = (1.0 - t_e) * 0.01 + t_e * Y_notch_l
                z_out = P_inner.z * 0.25
            else:
                t_e = (v_e - 0.6) / 0.4
                x_out = (1.0 - t_e) * X_notch_l + t_e * P_inner.x
                y_out = (1.0 - t_e) * Y_notch_l + t_e * P_inner.y
                z_out = P_inner.z

            x = (1.0 - u_e) * P_inner.x + u_e * x_out
            y = (1.0 - u_e) * P_inner.y + u_e * y_out
            z_base = (1.0 - u_e) * P_inner.z + u_e * z_out
            z_striation = 0.0035 * (1.0 - u_e) * math.sin(v_e * 20.0 * math.pi)
            z = z_base + z_striation

            if k == 0:
                vert = fan_grid[i][0]
            else:
                vert = bm.verts.new((x, y, z))
            row.append(vert)
        left_ear_grid.append(row)

    full_left_grid = [fan_grid[i][0] for i in range(nu_fan)]
    ear_rows_l = [full_left_grid] + left_ear_grid[1:]

    for k in range(len(ear_rows_l) - 1):
        for i in range(nu_fan - 1):
            v0 = ear_rows_l[k][i]
            v1 = ear_rows_l[k][i + 1]
            v2 = ear_rows_l[k + 1][i + 1]
            v3 = ear_rows_l[k + 1][i]
            bm.faces.new((v0, v1, v2, v3))

    # Clean topology and smooth normals
    bmesh.ops.remove_doubles(bm, verts=list(bm.verts), dist=0.001)
    bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))

    for f in bm.faces:
        f.smooth = True

    bm.to_mesh(mesh)
    bm.free()

    # Modifiers: Solidify for physical shell wall thickness & Subsurf for organic smoothness
    mod_solid = obj.modifiers.new(name="Solidify", type="SOLIDIFY")
    mod_solid.thickness = 0.025
    mod_solid.offset = -1.0
    mod_solid.use_rim = True

    mod_sub = obj.modifiers.new(name="Subsurf", type="SUBSURF")
    mod_sub.levels = 2
    mod_sub.render_levels = 2

    return obj


def create_hinge_ligament():
    """Create central hinge ligament pad connecting the two shell halves."""
    mesh = bpy.data.meshes.new("HingeLigament_mesh")
    obj = bpy.data.objects.new("HingeLigament", mesh)
    bpy.context.collection.objects.link(obj)

    bm = bmesh.new()
    bmesh.ops.create_cone(
        bm,
        cap_ends=True,
        segments=16,
        radius1=0.032,
        radius2=0.032,
        depth=0.72,
        matrix=mathutils.Matrix.Rotation(math.radians(90), 4, "Y"),
    )
    for f in bm.faces:
        f.smooth = True

    bm.to_mesh(mesh)
    bm.free()
    obj.location = (0.0, 0.0, 0.0)
    return obj


def generate_scallop_assembly():
    clear_scene()

    # Build individual components
    upper_valve = build_scallop_valve("UpperValve", is_upper=True)
    lower_valve = build_scallop_valve("LowerValve", is_upper=False)
    hinge_pad = create_hinge_ligament()

    # Position and articulate valves around hinge line (Y=0)
    # Lower valve: flipped 180 degrees around X so bowl cavity faces upwards
    lower_valve.rotation_euler = (math.radians(180 + 5.0), 0.0, 0.0)
    lower_valve.location = (0.0, 0.0, -0.035)

    # Upper valve: tilted back by 26 degrees to show partially open interior
    upper_valve.rotation_euler = (math.radians(26.0), 0.0, 0.0)
    upper_valve.location = (0.0, 0.0, 0.035)

    # Force update evaluated dependency graph to capture subdivision & solidify geometry
    dg = bpy.context.evaluated_depsgraph_get()

    parts = [upper_valve, lower_valve, hinge_pad]
    bm_final = bmesh.new()

    for part in parts:
        part_eval = part.evaluated_get(dg)
        mesh_eval = bpy.data.meshes.new_from_object(part_eval)
        mesh_eval.transform(part.matrix_world)
        bm_final.from_mesh(mesh_eval)
        bpy.data.meshes.remove(mesh_eval)

    # Unlink individual procedural parts
    for part in parts:
        bpy.data.objects.remove(part, do_unlink=True)

    # Create final unified object
    scallop_mesh = bpy.data.meshes.new("ScallopShell_Mesh")
    bm_final.to_mesh(scallop_mesh)
    bm_final.free()

    scallop_obj = bpy.data.objects.new("ScallopShell", scallop_mesh)
    bpy.context.collection.objects.link(scallop_obj)

    # Set active object context
    bpy.context.view_layer.objects.active = scallop_obj
    scallop_obj.select_set(True)

    # Orient assembly into a clear three-quarter perspective view
    scallop_obj.rotation_euler = (
        math.radians(18.0),
        math.radians(-14.0),
        math.radians(32.0),
    )


generate_scallop_assembly()
