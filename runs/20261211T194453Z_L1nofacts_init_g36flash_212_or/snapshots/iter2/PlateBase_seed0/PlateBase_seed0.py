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
    # Pale blue-gray mint porcelain glaze
    mat_plate = bpy.data.materials.new(name="Mint_Porcelain_Glaze")
    mat_plate.use_nodes = True
    bsdf = mat_plate.node_tree.nodes.get("Principled BSDF")
    if bsdf:
        set_bsdf_input(bsdf, "Base Color", (0.62, 0.76, 0.72, 1.0))
        set_bsdf_input(bsdf, "Roughness", 0.12)
        set_bsdf_input(bsdf, "IOR", 1.52)
        set_bsdf_input(bsdf, "Specular IOR Level", 0.5)

    # Dark unglazed ceramic base ring
    mat_ring = bpy.data.materials.new(name="Dark_Base_Ring")
    mat_ring.use_nodes = True
    bsdf_ring = mat_ring.node_tree.nodes.get("Principled BSDF")
    if bsdf_ring:
        set_bsdf_input(bsdf_ring, "Base Color", (0.14, 0.13, 0.12, 1.0))
        set_bsdf_input(bsdf_ring, "Roughness", 0.85)

    bm = bmesh.new()

    # Precise cross-section profile points (radius X in meters, height Z in meters)
    # Standard dinner plate (~27.3 cm diameter, ~2.8 cm overall height)
    # Features a deep recessed eating well, sloped cavetto, flared outer rim,
    # rounded outer lip, and a distinct protruding foot ring underneath.
    profile_pts = [
        # --- TOP EATING SURFACE (RECESSED WELL & RIM) ---
        (0.0000, 0.0100),  # Top center axis
        (0.0350, 0.0100),  # Inner well floor
        (0.0700, 0.0101),  # Outer well floor
        (0.0780, 0.0104),  # Well floor edge transition
        (0.0810, 0.0112),  # Cavetto bottom curve
        (0.0900, 0.0155),  # Cavetto steep wall slope
        (0.0990, 0.0215),  # Cavetto top transition
        (0.1040, 0.0238),  # Rim start junction
        (0.1150, 0.0255),  # Flared rim surface
        (0.1280, 0.0272),  # Flared rim outer slope
        (0.1340, 0.0279),  # Rim outer top edge support loop
        # --- OUTER LIP / PROFILE CURVE ---
        (0.1360, 0.0270),  # Outer lip upper curvature
        (0.1365, 0.0250),  # Outer lip apex (maximum radius = 13.65 cm)
        (0.1360, 0.0230),  # Outer lip lower curvature
        (0.1340, 0.0218),  # Underside rim outer edge support loop
        # --- UNDERSIDE BODY ---
        (0.1280, 0.0205),  # Underside rim slope
        (0.1040, 0.0175),  # Underside cavetto transition
        (0.0900, 0.0110),  # Underside body curve
        (0.0845, 0.0068),  # Underside body junction near foot ring
        # --- PROTRUDING BASE FOOT RING ---
        (0.0830, 0.0065),  # Foot ring outer top corner
        (0.0825, 0.0030),  # Foot ring outer sloped wall
        (0.0820, 0.0003),  # Foot ring outer bottom corner support loop
        (0.0815, 0.0000),  # Foot ring outer bottom contact surface (rests on table)
        (0.0745, 0.0000),  # Foot ring inner bottom contact surface
        (0.0740, 0.0003),  # Foot ring inner bottom corner support loop
        (0.0735, 0.0030),  # Foot ring inner sloped wall
        (0.0730, 0.0065),  # Foot ring inner top corner
        # --- RECESSED CENTRAL UNDERSIDE ---
        (0.0650, 0.0068),  # Central bottom recessed floor outer
        (0.0350, 0.0066),  # Central bottom recessed floor inner
        (0.0000, 0.0065),  # Bottom center axis
    ]

    # Create profile vertices
    verts = [bm.verts.new((px, 0.0, pz)) for px, pz in profile_pts]

    # Connect vertices sequentially with edges
    edges = [
        bm.edges.new((verts[i], verts[i + 1])) for i in range(len(verts) - 1)
    ]

    # Revolve 2D profile 360 degrees around Z axis (64 radial divisions)
    bmesh.ops.spin(
        bm,
        geom=verts + edges,
        angle=math.pi * 2.0,
        steps=64,
        axis=(0, 0, 1),
        cent=(0, 0, 0),
    )

    # Weld vertices at revolution seam and central pole axis
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=0.0001)

    # Recalculate face normals outward
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)

    # Enable smooth shading across the mesh
    for f in bm.faces:
        f.smooth = True

    # Assign material slots based on face median geometry
    # Dark unglazed material for the foot ring underneath, mint glaze elsewhere
    for f in bm.faces:
        center = f.calc_center_median()
        radius = math.sqrt(center.x**2 + center.y**2)
        if 0.072 <= radius <= 0.084 and center.z <= 0.005:
            f.material_index = 1
        else:
            f.material_index = 0

    bm.normal_update()

    # Create final Mesh and Object
    mesh = bpy.data.meshes.new("DinnerPlate_Mesh")
    bm.to_mesh(mesh)
    bm.free()

    plate_obj = bpy.data.objects.new("DinnerPlate", mesh)
    bpy.context.collection.objects.link(plate_obj)

    plate_obj.data.materials.append(mat_plate)
    plate_obj.data.materials.append(mat_ring)

    # Add Subdivision Surface modifier for smooth porcelain curvature
    subsurf = plate_obj.modifiers.new(name="Subdivision", type="SUBSURF")
    subsurf.levels = 2
    subsurf.render_levels = 2

    # Make plate active and selected
    bpy.context.view_layer.objects.active = plate_obj
    plate_obj.select_set(True)


create_dinner_plate()
