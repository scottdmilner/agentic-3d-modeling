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
        set_bsdf_input(bsdf, "Base Color", (0.58, 0.74, 0.70, 1.0))
        set_bsdf_input(bsdf, "Roughness", 0.14)
        set_bsdf_input(bsdf, "IOR", 1.52)
        set_bsdf_input(bsdf, "Specular IOR Level", 0.5)

    mat_ring = bpy.data.materials.new(name="Dark_Base_Ring")
    mat_ring.use_nodes = True
    bsdf_ring = mat_ring.node_tree.nodes.get("Principled BSDF")
    if bsdf_ring:
        set_bsdf_input(bsdf_ring, "Base Color", (0.12, 0.11, 0.10, 1.0))
        set_bsdf_input(bsdf_ring, "Roughness", 0.82)

    bm = bmesh.new()

    # Cross-section profile points (radius X, height Z)
    # Standard dinner plate (~27.5 cm diameter, ~2.5 cm height)
    # Features a deep recessed well, curved cavetto, flared rim, and dark foot ring
    profile_pts = [
        (0.0000, 0.0080),  # Top center (recessed well floor)
        (0.0300, 0.0082),  # Inner well floor
        (0.0600, 0.0088),  # Outer well floor
        (0.0820, 0.0100),  # Well transition / cavetto start
        (0.0960, 0.0140),  # Cavetto wall slope
        (0.1080, 0.0190),  # Cavetto top transition
        (0.1220, 0.0230),  # Flared rim surface
        (0.1340, 0.0250),  # Rim outer top edge
        (0.1370, 0.0245),  # Outer lip top curve
        (0.1385, 0.0230),  # Lip apex (outermost diameter)
        (0.1370, 0.0210),  # Outer lip bottom curve
        (0.1340, 0.0195),  # Underside rim edge
        (0.1220, 0.0175),  # Underside rim slope
        (0.1080, 0.0135),  # Underside cavetto slope
        (0.0920, 0.0085),  # Underside body curve
        (0.0840, 0.0060),  # Base foot ring outer top junction
        (0.0815, 0.0020),  # Foot ring outer slope
        (0.0802, 0.0002),  # Foot ring outer bottom corner support
        (0.0800, 0.0000),  # Foot ring outer bottom edge (rests on table)
        (0.0750, 0.0000),  # Foot ring inner bottom edge
        (0.0748, 0.0002),  # Foot ring inner bottom corner support
        (0.0735, 0.0020),  # Foot ring inner slope
        (0.0710, 0.0065),  # Foot ring inner top junction
        (0.0400, 0.0070),  # Recessed central underside
        (0.0000, 0.0072),  # Bottom center axis
    ]

    # Create 2D profile vertices in XZ plane
    verts = [bm.verts.new((px, 0.0, pz)) for px, pz in profile_pts]

    # Create connected edge strip along profile
    edges = [
        bm.edges.new((verts[i], verts[i + 1])) for i in range(len(verts) - 1)
    ]

    # Revolve profile 360 degrees around Z-axis (64 radial divisions)
    bmesh.ops.spin(
        bm,
        geom=verts + edges,
        angle=math.pi * 2.0,
        steps=64,
        axis=(0, 0, 1),
        cent=(0, 0, 0),
    )

    # Weld vertices at revolution seam and central pole axis
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=0.0002)

    # Smooth shading on all faces
    for f in bm.faces:
        f.smooth = True

    # Assign material slots based on face median position
    for f in bm.faces:
        center = f.calc_center_median()
        radius = math.sqrt(center.x**2 + center.y**2)
        # Assign dark unglazed material to the base foot ring area underneath
        if 0.074 <= radius <= 0.081 and center.z < 0.004:
            f.material_index = 1
        else:
            f.material_index = 0

    # Recalculate mesh normals outward
    bm.normal_update()

    # Create final Mesh and Object
    mesh = bpy.data.meshes.new("DinnerPlate_Mesh")
    bm.to_mesh(mesh)
    bm.free()

    plate_obj = bpy.data.objects.new("DinnerPlate", mesh)
    bpy.context.collection.objects.link(plate_obj)

    plate_obj.data.materials.append(mat_plate)
    plate_obj.data.materials.append(mat_ring)

    # Add Subdivision Surface modifier for smooth ceramic curvature
    subsurf = plate_obj.modifiers.new(name="Subdivision", type="SUBSURF")
    subsurf.levels = 2
    subsurf.render_levels = 2

    # Make plate active and selected
    bpy.context.view_layer.objects.active = plate_obj
    plate_obj.select_set(True)


create_dinner_plate()