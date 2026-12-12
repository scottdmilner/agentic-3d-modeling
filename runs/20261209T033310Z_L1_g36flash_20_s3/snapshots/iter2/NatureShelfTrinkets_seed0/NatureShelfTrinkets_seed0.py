import bpy
import bmesh
import math

def clear_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)

def create_material(name, color, roughness=0.4, metallic=0.0):
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    bsdf = nodes.get("Principled BSDF")
    if bsdf:
        if "Base Color" in bsdf.inputs:
            bsdf.inputs["Base Color"].default_value = color
        if "Roughness" in bsdf.inputs:
            bsdf.inputs["Roughness"].default_value = roughness
        if "Metallic" in bsdf.inputs:
            bsdf.inputs["Metallic"].default_value = metallic
    return mat

def build_trinket():
    clear_scene()

    # Materials setup
    cream_mat = create_material("LightCreamBeige", (0.92, 0.87, 0.78, 1.0), roughness=0.35, metallic=0.0)
    charcoal_mat = create_material("DarkCharcoal", (0.07, 0.07, 0.08, 1.0), roughness=0.5, metallic=0.05)

    # ---------------------------------------------------------
    # UPPER DISC (Cream/Beige with Zen Sand / Tree Ring Pattern)
    # ---------------------------------------------------------
    mesh_upper = bpy.data.meshes.new("UpperDiscMesh")
    obj_upper = bpy.data.objects.new("Upper_Disc", mesh_upper)
    bpy.context.collection.objects.link(obj_upper)

    bm_up = bmesh.new()

    a_up = 1.85
    b_up = 1.25
    n_radial = 72
    n_angular = 144
    x_f, y_f = -0.12, 0.06  # Slightly eccentric center for organic tree-ring feel

    grid = []

    # Center top vertex
    r_c = math.sqrt(x_f**2 + y_f**2)
    phi_c = 2 * math.pi * 7.5 * (r_c / a_up)**0.92
    w_c = math.sin(phi_c)
    prof_c = (1.0 if w_c >= 0 else -1.0) * (abs(w_c)**0.7)
    z_c = 0.12 + 0.18 + 0.024 * prof_c
    v_center = bm_up.verts.new((0, 0, z_c))

    # Concentric radial rings for the top surface
    for i in range(1, n_radial + 1):
        u = i / n_radial
        ring_verts = []
        damp = 1.0 - (u ** 3.5)
        z_dome = 0.18 * math.cos(math.pi * 0.5 * u)**0.85

        for j in range(n_angular):
            theta = 2 * math.pi * j / n_angular
            cos_t = math.cos(theta)
            sin_t = math.sin(theta)

            r_ell = (a_up * b_up) / math.sqrt((b_up * cos_t)**2 + (a_up * sin_t)**2)
            x = u * r_ell * cos_t
            y = u * r_ell * sin_t

            dx = x - x_f
            dy = y - y_f
            r_circ = math.sqrt(dx*dx + dy*dy)

            phi = 2 * math.pi * 7.5 * (r_circ / a_up)**0.92
            w = math.sin(phi)
            prof = (1.0 if w >= 0 else -1.0) * (abs(w)**0.7)

            z = 0.12 + z_dome + 0.024 * prof * damp

            v = bm_up.verts.new((x, y, z))
            ring_verts.append(v)

        grid.append(ring_verts)

    # Top surface faces (center fan + quad rings)
    for j in range(n_angular):
        j_next = (j + 1) % n_angular
        bm_up.faces.new((v_center, grid[0][j], grid[0][j_next]))

    for i in range(n_radial - 1):
        for j in range(n_angular):
            j_next = (j + 1) % n_angular
            bm_up.faces.new((grid[i][j], grid[i][j_next], grid[i + 1][j_next], grid[i + 1][j]))

    # Beveled rim and undercut side profile
    outer_ring = grid[n_radial - 1]
    side_profile = [
        (0.095, 1.012),
        (0.065, 1.018),
        (0.035, 1.002),
        (0.018, 0.965),
        (0.010, 0.915),
    ]

    prev_ring = outer_ring
    for z_h, r_s in side_profile:
        next_ring = []
        for j in range(n_angular):
            theta = 2 * math.pi * j / n_angular
            cos_t = math.cos(theta)
            sin_t = math.sin(theta)
            r_ell = (a_up * b_up) / math.sqrt((b_up * cos_t)**2 + (a_up * sin_t)**2)

            x = r_s * r_ell * cos_t
            y = r_s * r_ell * sin_t
            v = bm_up.verts.new((x, y, z_h))
            next_ring.append(v)

        for j in range(n_angular):
            j_next = (j + 1) % n_angular
            bm_up.faces.new((prev_ring[j], prev_ring[j_next], next_ring[j_next], next_ring[j]))
        prev_ring = next_ring

    # Underbody base cap
    v_bot_up = bm_up.verts.new((0, 0, 0.010))
    for j in range(n_angular):
        j_next = (j + 1) % n_angular
        bm_up.faces.new((v_bot_up, prev_ring[j_next], prev_ring[j]))

    bm_up.to_mesh(mesh_upper)
    bm_up.free()

    # ---------------------------------------------------------
    # LOWER BASE DISC (Slightly smaller, dark charcoal)
    # ---------------------------------------------------------
    mesh_lower = bpy.data.meshes.new("LowerDiscMesh")
    obj_lower = bpy.data.objects.new("Lower_Base_Disc", mesh_lower)
    bpy.context.collection.objects.link(obj_lower)

    bm_lo = bmesh.new()

    a_lo = 1.58
    b_lo = 1.06

    bot_profile = [
        (0.028, 0.88),
        (0.022, 0.96),
        (0.000, 1.00),
        (-0.045, 1.00),
        (-0.070, 0.96),
        (-0.080, 0.88),
    ]

    lo_rings = []
    for z_h, r_s in bot_profile:
        ring = []
        for j in range(n_angular):
            theta = 2 * math.pi * j / n_angular
            cos_t = math.cos(theta)
            sin_t = math.sin(theta)
            r_ell = (a_lo * b_lo) / math.sqrt((b_lo * cos_t)**2 + (a_lo * sin_t)**2)

            x = r_s * r_ell * cos_t
            y = r_s * r_ell * sin_t
            v = bm_lo.verts.new((x, y, z_h))
            ring.append(v)
        lo_rings.append(ring)

    # Top contact face
    v_lo_top = bm_lo.verts.new((0, 0, 0.028))
    for j in range(n_angular):
        j_next = (j + 1) % n_angular
        bm_lo.faces.new((v_lo_top, lo_rings[0][j], lo_rings[0][j_next]))

    # Side walls
    for i in range(len(lo_rings) - 1):
        for j in range(n_angular):
            j_next = (j + 1) % n_angular
            bm_lo.faces.new((lo_rings[i][j], lo_rings[i][j_next], lo_rings[i + 1][j_next], lo_rings[i + 1][j]))

    # Bottom face cap
    v_lo_bot = bm_lo.verts.new((0, 0, -0.080))
    last_lo_ring = lo_rings[-1]
    for j in range(n_angular):
        j_next = (j + 1) % n_angular
        bm_lo.faces.new((v_lo_bot, last_lo_ring[j_next], last_lo_ring[j]))

    bm_lo.to_mesh(mesh_lower)
    bm_lo.free()

    # ---------------------------------------------------------
    # MATERIAL ASSIGNMENT & MODIFIERS
    # ---------------------------------------------------------
    for obj, mat in [(obj_upper, cream_mat), (obj_lower, charcoal_mat)]:
        obj.data.materials.append(mat)
        for poly in obj.data.polygons:
            poly.use_smooth = True

        subsurf = obj.modifiers.new(name="Subdivision", type='SUBSURF')
        subsurf.levels = 1
        subsurf.render_levels = 2

build_trinket()
