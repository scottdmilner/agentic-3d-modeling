import bpy
import bmesh
import math
from mathutils import Vector

def clear_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    if not bpy.data.collections:
        col = bpy.data.collections.new("Collection")
        bpy.context.scene.collection.children.link(col)
    bpy.context.scene.cursor.location = (0, 0, 0)

def fabric_z(x, y):
    """Procedural soft drape and gathering displacement for fabric laid flat."""
    # Elastic gathering height displacement near top waistband
    w_elastic = max(0.0, (y - 0.25) / 0.15) if y > 0.25 else 0.0
    z_gather = 0.003 * math.sin(x * 80.0) * w_elastic

    # Stress fold lines radiating near crotch apex (0.0, -0.05)
    dx = x
    dy = y - (-0.05)
    dist_crotch = math.sqrt(dx * dx + dy * dy)
    angle_crotch = math.atan2(dy, dx)
    z_crotch = 0.003 * math.exp(-dist_crotch * 4.0) * math.cos(angle_crotch * 4.0)

    # Soft ambient fabric ripples
    z_drape = (
        0.006 * math.sin(x * 9.0) * math.cos(y * 7.0) +
        0.003 * math.sin((x + y) * 16.0) +
        0.002 * math.cos(x * 22.0 - y * 12.0)
    )

    return z_drape + z_gather + z_crotch

def create_shorts_main_body():
    """Generates the primary shorts body with inverted-V crotch cutout."""
    mesh = bpy.data.meshes.new("Shorts_Body_Mesh")
    obj = bpy.data.objects.new("Shorts_Body", mesh)
    bpy.context.collection.objects.link(obj)
    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)

    bm = bmesh.new()

    Nx = 16          # Quad grid columns per leg half
    Ny_leg = 18      # Vertical rows from bottom hem to crotch apex
    Ny_torso = 22    # Vertical rows from crotch apex to top waist

    y_hem = -0.40
    y_crotch = -0.05
    y_waist = 0.38

    # --- 1. LEFT LEG GRID ---
    grid_left = []
    for iv in range(Ny_leg + 1):
        t_leg = iv / Ny_leg
        y = y_hem + t_leg * (y_crotch - y_hem)

        # Outer edge to inner inverted-V contour
        x_out = 0.33 + 0.03 * t_leg
        x_in = 0.11 * ((1.0 - t_leg) ** 1.3) + 0.004

        row = []
        for iu in range(Nx + 1):
            t_u = iu / Nx
            # Spans outer (-x_out) to inner (-x_in)
            x = - (x_out + t_u * (x_in - x_out))
            z = fabric_z(x, y)
            row.append(bm.verts.new((x, y, z)))
        grid_left.append(row)

    # --- 2. RIGHT LEG GRID ---
    grid_right = []
    for iv in range(Ny_leg + 1):
        t_leg = iv / Ny_leg
        y = y_hem + t_leg * (y_crotch - y_hem)

        x_out = 0.33 + 0.03 * t_leg
        x_in = 0.11 * ((1.0 - t_leg) ** 1.3) + 0.004

        row = []
        for iu in range(Nx + 1):
            t_u = iu / Nx
            # Spans inner (+x_in) to outer (+x_out)
            x = x_in + t_u * (x_out - x_in)
            z = fabric_z(x, y)
            row.append(bm.verts.new((x, y, z)))
        grid_right.append(row)

    # Construct quad faces for both legs
    for iv in range(Ny_leg):
        for iu in range(Nx):
            # Left leg quad
            v1 = grid_left[iv][iu]
            v2 = grid_left[iv][iu + 1]
            v3 = grid_left[iv + 1][iu + 1]
            v4 = grid_left[iv + 1][iu]
            bm.faces.new((v1, v2, v3, v4))

            # Right leg quad
            w1 = grid_right[iv][iu]
            w2 = grid_right[iv + 1][iu]
            w3 = grid_right[iv + 1][iu + 1]
            w4 = grid_right[iv][iu + 1]
            bm.faces.new((w1, w2, w3, w4))

    # --- 3. TORSO SECTION GRID ---
    grid_torso = []
    for iv in range(Ny_torso + 1):
        t_torso = iv / Ny_torso
        y = y_crotch + t_torso * (y_waist - y_crotch)

        # Hip flare contour tapering to waist
        x_out = 0.36 + 0.03 * math.sin(t_torso * math.pi * 0.7) - 0.07 * (t_torso ** 1.6)

        row = []
        N_total = 2 * Nx
        for ik in range(N_total + 1):
            t_k = ik / N_total
            x = -x_out + t_k * (2.0 * x_out)
            z = fabric_z(x, y)
            row.append(bm.verts.new((x, y, z)))
        grid_torso.append(row)

    # Construct torso quad faces
    for iv in range(Ny_torso):
        for ik in range(2 * Nx):
            v1 = grid_torso[iv][ik]
            v2 = grid_torso[iv][ik + 1]
            v3 = grid_torso[iv + 1][ik + 1]
            v4 = grid_torso[iv + 1][ik]
            bm.faces.new((v1, v2, v3, v4))

    # Weld overlapping crotch seam vertices
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=0.015)
    bm.verts.ensure_lookup_table()
    bm.faces.ensure_lookup_table()
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)

    bm.to_mesh(mesh)
    bm.free()

    # Physical fabric modifiers
    solid_mod = obj.modifiers.new(name="Solidify", type='SOLIDIFY')
    solid_mod.thickness = 0.004
    solid_mod.offset = 0.0

    subsurf_mod = obj.modifiers.new(name="Subdivision", type='SUBSURF')
    subsurf_mod.levels = 2
    subsurf_mod.render_levels = 2

    bpy.ops.object.shade_smooth()
    return obj

def create_waistband():
    """Generates a detailed elastic waistband panel across the top."""
    mesh = bpy.data.meshes.new("Waistband_Mesh")
    obj = bpy.data.objects.new("Waistband", mesh)
    bpy.context.collection.objects.link(obj)

    bm = bmesh.new()
    Nx = 24
    Ny = 4
    y_bot = 0.27
    y_top = 0.38

    grid = []
    for iv in range(Ny + 1):
        t_v = iv / Ny
        y = y_bot + t_v * (y_top - y_bot)
        x_out = 0.31 - 0.015 * t_v

        row = []
        for iu in range(Nx + 1):
            t_u = iu / Nx
            x = -x_out + t_u * (2.0 * x_out)
            # Fine vertical elastic ribbing texture
            rib = 0.002 * math.sin(x * 90.0)
            z = fabric_z(x, y) + 0.003 + rib
            row.append(bm.verts.new((x, y, z)))
        grid.append(row)

    for iv in range(Ny):
        for iu in range(Nx):
            bm.faces.new((grid[iv][iu], grid[iv][iu + 1], grid[iv + 1][iu + 1], grid[iv + 1][iu]))

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(mesh)
    bm.free()

    solid = obj.modifiers.new(name="Solidify", type='SOLIDIFY')
    solid.thickness = 0.004
    sub = obj.modifiers.new(name="Subdiv", type='SUBSURF')
    sub.levels = 1

    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)
    bpy.ops.object.shade_smooth()
    return obj

def create_hem_bands():
    """Creates folded bottom hem trims on left and right leg openings."""
    hem_objs = []
    for side in [-1, 1]:
        mesh = bpy.data.meshes.new(f"Hem_{'L' if side==-1 else 'R'}_Mesh")
        obj = bpy.data.objects.new(f"Hem_{'L' if side==-1 else 'R'}", mesh)
        bpy.context.collection.objects.link(obj)

        bm = bmesh.new()
        Nx = 12
        y_bot = -0.40
        y_top = -0.365
        x_out = 0.33
        x_in = 0.11

        verts_bot = []
        verts_top = []

        for iu in range(Nx + 1):
            t = iu / Nx
            if side == -1:
                x = - (x_out + t * (x_in - x_out))
            else:
                x = x_in + t * (x_out - x_in)

            z_b = fabric_z(x, y_bot) + 0.002
            z_t = fabric_z(x, y_top) + 0.002

            v_b = bm.verts.new((x, y_bot, z_b))
            v_t = bm.verts.new((x, y_top, z_t))
            verts_bot.append(v_b)
            verts_top.append(v_t)

        for iu in range(Nx):
            bm.faces.new((verts_bot[iu], verts_bot[iu + 1], verts_top[iu + 1], verts_top[iu]))

        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        bm.to_mesh(mesh)
        bm.free()

        solid = obj.modifiers.new(name="Solidify", type='SOLIDIFY')
        solid.thickness = 0.003
        sub = obj.modifiers.new(name="Subdiv", type='SUBSURF')
        sub.levels = 1

        bpy.context.view_layer.objects.active = obj
        obj.select_set(True)
        bpy.ops.object.shade_smooth()
        hem_objs.append(obj)
    return hem_objs

def create_pocket_seams():
    """Generates curved hip slash pocket seam details."""
    pocket_objs = []
    for side in [-1, 1]:
        curve_data = bpy.data.curves.new(name=f"Pocket_Seam_{side}", type='CURVE')
        curve_data.dimensions = '3D'
        curve_data.bevel_depth = 0.0025
        curve_data.bevel_resolution = 3

        spline = curve_data.splines.new('BEZIER')
        pts = [
            (side * 0.28, 0.27, 0.005),
            (side * 0.23, 0.19, 0.006),
            (side * 0.16, 0.11, 0.005)
        ]
        spline.bezier_points.add(len(pts) - 1)
        for i, pt in enumerate(pts):
            bp = spline.bezier_points[i]
            bp.co = Vector(pt)
            bp.handle_left_type = 'AUTO'
            bp.handle_right_type = 'AUTO'

        c_obj = bpy.data.objects.new(f"Pocket_Seam_{side}_Curve", curve_data)
        bpy.context.collection.objects.link(c_obj)

        # Convert curve to mesh object via depsgraph
        dg = bpy.context.evaluated_depsgraph_get()
        m_data = bpy.data.meshes.new_from_object(c_obj.evaluated_get(dg))
        m_obj = bpy.data.objects.new(f"Pocket_Seam_{'L' if side==-1 else 'R'}", m_data)
        bpy.context.collection.objects.link(m_obj)
        bpy.data.objects.remove(c_obj, do_unlink=True)
        
        bpy.context.view_layer.objects.active = m_obj
        m_obj.select_set(True)
        bpy.ops.object.shade_smooth()
        pocket_objs.append(m_obj)
    return pocket_objs

def create_grommets():
    """Creates metallic drawstring eyelets on the waistband."""
    grommet_objs = []
    for side in [-1, 1]:
        gx = side * 0.03
        gy = 0.325
        gz = 0.0075

        bpy.ops.mesh.primitive_torus_add(
            major_radius=0.008,
            minor_radius=0.0025,
            location=(gx, gy, gz),
            rotation=(0, 0, 0)
        )
        g = bpy.context.active_object
        g.name = f"Grommet_{'L' if side==-1 else 'R'}"
        bpy.ops.object.shade_smooth()
        grommet_objs.append(g)
    return grommet_objs

def create_drawstring():
    """Constructs a drawstring cord tied at the waist center with hanging ends."""
    curve_data = bpy.data.curves.new(name="Drawstring_Curve", type='CURVE')
    curve_data.dimensions = '3D'
    curve_data.bevel_depth = 0.0035
    curve_data.bevel_resolution = 4

    # Left cord end
    spline_L = curve_data.splines.new('BEZIER')
    pts_L = [
        (-0.030, 0.325, 0.008),
        (-0.020, 0.270, 0.012),
        (-0.045, 0.190, 0.014),
        (-0.060, 0.100, 0.005)
    ]
    spline_L.bezier_points.add(len(pts_L) - 1)
    for i, pt in enumerate(pts_L):
        bp = spline_L.bezier_points[i]
        bp.co = Vector(pt)
        bp.handle_left_type = 'AUTO'
        bp.handle_right_type = 'AUTO'

    # Right cord end
    spline_R = curve_data.splines.new('BEZIER')
    pts_R = [
        (0.030, 0.325, 0.008),
        (0.015, 0.260, 0.014),
        (0.040, 0.170, 0.012),
        (0.025, 0.080, 0.004)
    ]
    spline_R.bezier_points.add(len(pts_R) - 1)
    for i, pt in enumerate(pts_R):
        bp = spline_R.bezier_points[i]
        bp.co = Vector(pt)
        bp.handle_left_type = 'AUTO'
        bp.handle_right_type = 'AUTO'

    # Central bow knot loop
    spline_knot = curve_data.splines.new('BEZIER')
    pts_knot = [
        (-0.025, 0.325, 0.008),
        (-0.050, 0.350, 0.016),
        (0.000, 0.360, 0.018),
        (0.050, 0.350, 0.016),
        (0.025, 0.325, 0.008)
    ]
    spline_knot.bezier_points.add(len(pts_knot) - 1)
    for i, pt in enumerate(pts_knot):
        bp = spline_knot.bezier_points[i]
        bp.co = Vector(pt)
        bp.handle_left_type = 'AUTO'
        bp.handle_right_type = 'AUTO'

    c_obj = bpy.data.objects.new("Drawstring_Curve_Obj", curve_data)
    bpy.context.collection.objects.link(c_obj)

    # Convert curve to solid mesh
    dg = bpy.context.evaluated_depsgraph_get()
    m_data = bpy.data.meshes.new_from_object(c_obj.evaluated_get(dg))
    m_obj = bpy.data.objects.new("Drawstring", m_data)
    bpy.context.collection.objects.link(m_obj)

    bpy.data.objects.remove(c_obj, do_unlink=True)
    bpy.context.view_layer.objects.active = m_obj
    m_obj.select_set(True)
    bpy.ops.object.shade_smooth()

    return m_obj

def build_flat_shorts_model():
    """Assembles all components into a coherent 3D garment model laid flat."""
    clear_scene()
    create_shorts_main_body()
    create_waistband()
    create_hem_bands()
    create_pocket_seams()
    create_grommets()
    create_drawstring()

build_flat_shorts_model()
