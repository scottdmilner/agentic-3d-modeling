import math
import bmesh
import bpy


def set_bsdf_input(bsdf, name, val):
    if name in bsdf.inputs:
        bsdf.inputs[name].default_value = val


def clear_scene():
    for obj in list(bpy.data.objects):
        bpy.data.objects.remove(obj, do_unlink=True)
    for mesh in list(bpy.data.meshes):
        bpy.data.meshes.remove(mesh)
    for mat in list(bpy.data.materials):
        bpy.data.materials.remove(mat)


def create_dinner_plate():
    clear_scene()

    # Materials setup
    mat_plate = bpy.data.materials.new(name="Mint_Porcelain_Glaze")
    mat_plate.use_nodes = True
    bsdf = mat_plate.node_tree.nodes.get("Principled BSDF")
    if bsdf:
        set_bsdf_input(bsdf, "Base Color", (0.62, 0.76, 0.72, 1.0))
        set_bsdf_input(bsdf, "Roughness", 0.12)
        set_bsdf_input(bsdf, "IOR", 1.52)
        set_bsdf_input(bsdf, "Specular IOR Level", 0.5)

    mat_ring = bpy.data.materials.new(name="Dark_Base_Ring")
    mat_ring.use_nodes = True
    bsdf_ring = mat_ring.node_tree.nodes.get("Principled BSDF")
    if bsdf_ring:
        set_bsdf_input(bsdf_ring, "Base Color", (0.14, 0.13, 0.12, 1.0))
        set_bsdf_input(bsdf_ring, "Roughness", 0.85)

    bm = bmesh.new()

    # Detailed 2D profile cross-section (radius X, height Z in meters)
    # 27 cm diameter dinner plate with recessed central well, sloped cavetto wall,
    # flared outer rim with rounded lip, and a distinct base foot ring underneath.
    profile_pts = [
        # --- RECESSED CENTRAL WELL (TOP EATING SURFACE) ---
        (0.0000, 0.0080),  # Top center axis
        (0.0250, 0.0081),  # Inner well floor
        (0.0500, 0.0084),  # Mid well floor
        (0.0720, 0.0090),  # Outer well floor edge
        (0.0780, 0.0096),  # Well floor transition curve
        # --- CAVETTO (SLOPING SIDE WALL) ---
        (0.0850, 0.0120),  # Lower cavetto slope
        (0.0940, 0.0165),  # Mid cavetto steep wall slope
        (0.1010, 0.0205),  # High cavetto transition
        (0.1060, 0.0222),  # Junction to flared rim
        # --- FLARED OUTER RIM ---
        (0.1150, 0.0238),  # Inner rim flared surface
        (0.1260, 0.0252),  # Outer rim flared surface
        (0.1325, 0.0260),  # Top rim outer edge
        # --- SMOOTH ROUNDED OUTER LIP ---
        (0.1345, 0.0256),  # Upper lip curve
        (0.1350, 0.0240),  # Outer lip apex (Max radius = 13.5 cm)
        (0.1340, 0.0220),  # Lower lip curve
        (0.1310, 0.0205),  # Underside rim outer edge
        # --- UNDERSIDE BODY ---
        (0.1200, 0.0188),  # Underside rim slope
        (0.1000, 0.0145),  # Underside cavetto slope
        (0.0840, 0.0070),  # Underside bottom transition
        # --- PROTRUDING BASE FOOT RING ---
        (0.0800, 0.0050),  # Foot ring outer top junction
        (0.0785, 0.0015),  # Foot ring outer sloped wall
        (0.0775, 0.0002),  # Foot ring outer bottom corner
        (0.0765, 0.0000),  # Foot ring flat contact base (outer)
        (0.0715, 0.0000),  # Foot ring flat contact base (inner)
        (0.0705, 0.0002),  # Foot ring inner bottom corner
        (0.0695, 0.0015),  # Foot ring inner sloped wall
        (0.0680, 0.0050),  # Foot ring inner top junction
        # --- RECESSED CENTRAL UNDERSIDE ---
        (0.0620, 0.0058),  # Central bottom recess outer slope
        (0.0350, 0.0062),  # Central bottom recess mid
        (0.0000, 0.0064),  # Bottom center axis
    ]

    STEPS = 64
    ring_verts = []

    # Generate 3D vertex rings from 2D profile
    for r, z in profile_pts:
        if r == 0.0:
            v = bm.verts.new((0.0, 0.0, z))
            ring_verts.append([v])
        else:
            ring = []
            for s in range(STEPS):
                angle = (2.0 * math.pi * s) / STEPS
                x = r * math.cos(angle)
                y = r * math.sin(angle)
                v = bm.verts.new((x, y, z))
                ring.append(v)
            ring_verts.append(ring)

    # Build clean quad geometry between consecutive rings
    for i in range(len(profile_pts) - 1):
        ring_a = ring_verts[i]
        ring_b = ring_verts[i + 1]

        if len(ring_a) == 1 and len(ring_b) > 1:
            # Top center pole cap
            v_center = ring_a[0]
            for s in range(STEPS):
                v1 = ring_b[s]
                v2 = ring_b[(s + 1) % STEPS]
                bm.faces.new((v_center, v2, v1))

        elif len(ring_a) > 1 and len(ring_b) == 1:
            # Bottom center pole cap
            v_center = ring_b[0]
            for s in range(STEPS):
                v1 = ring_a[s]
                v2 = ring_a[(s + 1) % STEPS]
                bm.faces.new((v_center, v1, v2))

        elif len(ring_a) > 1 and len(ring_b) > 1:
            # Quad strip between two rings
            for s in range(STEPS):
                v1 = ring_a[s]
                v2 = ring_a[(s + 1) % STEPS]
                v3 = ring_b[(s + 1) % STEPS]
                v4 = ring_b[s]
                bm.faces.new((v1, v4, v3, v2))

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)

    for f in bm.faces:
        f.smooth = True

    # Assign materials (Dark unglazed base ring underneath, mint glaze elsewhere)
    for f in bm.faces:
        center = f.calc_center_median()
        radius = math.sqrt(center.x**2 + center.y**2)
        if 0.068 <= radius <= 0.080 and center.z <= 0.004:
            f.material_index = 1
        else:
            f.material_index = 0

    bm.normal_update()

    mesh = bpy.data.meshes.new("DinnerPlate_Mesh")
    bm.to_mesh(mesh)
    bm.free()

    plate_obj = bpy.data.objects.new("DinnerPlate", mesh)
    bpy.context.collection.objects.link(plate_obj)

    plate_obj.data.materials.append(mat_plate)
    plate_obj.data.materials.append(mat_ring)

    # Subdivision Surface modifier for smooth ceramic curvature
    subsurf = plate_obj.modifiers.new(name="Subdivision", type="SUBSURF")
    subsurf.levels = 2
    subsurf.render_levels = 2

    bpy.context.view_layer.objects.active = plate_obj
    plate_obj.select_set(True)


create_dinner_plate()
