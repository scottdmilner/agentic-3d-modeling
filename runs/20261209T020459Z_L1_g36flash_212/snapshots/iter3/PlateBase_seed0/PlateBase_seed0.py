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
        # Uniform pale blue-gray (mint-tinted) surface color
        set_bsdf_input(bsdf, "Base Color", (0.58, 0.74, 0.70, 1.0))
        set_bsdf_input(bsdf, "Roughness", 0.14)
        set_bsdf_input(bsdf, "IOR", 1.52)
        set_bsdf_input(bsdf, "Specular IOR Level", 0.5)

    mat_ring = bpy.data.materials.new(name="Dark_Base_Ring")
    mat_ring.use_nodes = True
    bsdf_ring = mat_ring.node_tree.nodes.get("Principled BSDF")
    if bsdf_ring:
        # Dark matte unglazed ceramic base ring
        set_bsdf_input(bsdf_ring, "Base Color", (0.12, 0.11, 0.10, 1.0))
        set_bsdf_input(bsdf_ring, "Roughness", 0.82)

    bm = bmesh.new()

    # Open cross-section profile points: from top center (0, Z) to outer rim down to bottom center (0, Z)
    profile_pts = [
        (0.000, 0.0055),   # Top center axis
        (0.030, 0.0052),   # Inner well
        (0.060, 0.0048),
        (0.085, 0.0045),   # Cavetto start
        (0.098, 0.0070),   # Well transition
        (0.112, 0.0115),   # Rim slope
        (0.128, 0.0155),   # Outer rim surface
        (0.134, 0.0162),   # Lip top curve
        (0.136, 0.0150),   # Lip outer upper edge
        (0.137, 0.0135),   # Lip outer tip
        (0.136, 0.0120),   # Lip outer lower edge
        (0.132, 0.0110),   # Outer underside
        (0.115, 0.0080),   # Underside rim slope
        (0.098, 0.0045),   # Underside body curve
        (0.076, 0.0030),   # Base ring outer junction
        (0.074, 0.0005),   # Base ring outer slope
        (0.072, 0.0000),   # Base ring foot outer edge (lowest point)
        (0.066, 0.0000),   # Base ring foot inner edge
        (0.064, 0.0005),   # Base ring inner slope
        (0.062, 0.0030),   # Base ring inner junction
        (0.040, 0.0033),   # Recessed underside center
        (0.000, 0.0035),   # Bottom center axis
    ]

    # Create 2D profile vertices in XZ plane
    verts = [bm.verts.new((px, 0.0, pz)) for px, pz in profile_pts]

    # Create connected edge strip along the profile
    edges = [bm.edges.new((verts[i], verts[i + 1])) for i in range(len(verts) - 1)]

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
        if 0.063 <= radius <= 0.075 and center.z < 0.0018:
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

    # Make plate the active selected object
    bpy.context.view_layer.objects.active = plate_obj
    plate_obj.select_set(True)


create_dinner_plate()
