import math
import bmesh
import bpy
from mathutils import Vector


def clear_scene():
    for obj in list(bpy.data.objects):
        bpy.data.objects.remove(obj, do_unlink=True)
    for mesh in list(bpy.data.meshes):
        bpy.data.meshes.remove(mesh)
    for mat in list(bpy.data.materials):
        bpy.data.materials.remove(mat)
    for cam in list(bpy.data.cameras):
        bpy.data.cameras.remove(cam)
    for light in list(bpy.data.lights):
        bpy.data.lights.remove(light)


def create_materials():
    # Plate Glaze Material (Pale Mint Blue-Gray Ceramic)
    mat_plate = bpy.data.materials.new(name="Mint_Porcelain_Glaze")
    mat_plate.use_nodes = True
    nodes = mat_plate.node_tree.nodes
    bsdf = nodes.get("Principled BSDF")

    if bsdf:
        # Uniform pale blue-gray (mint-tinted)
        bsdf.inputs["Base Color"].default_value = (0.64, 0.76, 0.73, 1.0)
        bsdf.inputs["Roughness"].default_value = 0.12  # Smooth glossy porcelain

        if "IOR" in bsdf.inputs:
            bsdf.inputs["IOR"].default_value = 1.51
        if "Specular IOR Level" in bsdf.inputs:
            bsdf.inputs["Specular IOR Level"].default_value = 0.5
        elif "Specular" in bsdf.inputs:
            bsdf.inputs["Specular"].default_value = 0.5

        if "Subsurface Weight" in bsdf.inputs:
            bsdf.inputs["Subsurface Weight"].default_value = 0.05
            if "Subsurface Color" in bsdf.inputs:
                bsdf.inputs["Subsurface Color"].default_value = (
                    0.68,
                    0.79,
                    0.76,
                    1.0,
                )

    # Base Ring Material (Dark Unglazed Ceramic Foot)
    mat_ring = bpy.data.materials.new(name="Dark_Base_Ring")
    mat_ring.use_nodes = True
    nodes_ring = mat_ring.node_tree.nodes
    bsdf_ring = nodes_ring.get("Principled BSDF")

    if bsdf_ring:
        # Dark gray/charcoal unglazed foot ring
        bsdf_ring.inputs["Base Color"].default_value = (0.12, 0.11, 0.10, 1.0)
        bsdf_ring.inputs["Roughness"].default_value = 0.75  # Rough, matte ceramic

    return mat_plate, mat_ring


def create_dinner_plate():
    # Clear default scene items
    clear_scene()

    # Materials
    mat_plate, mat_ring = create_materials()

    # Create bmesh for plate generation
    bm = bmesh.new()

    # Half cross-section profile coordinates: (Radius/X, Height/Z)
    # Defines the top surface, curved outer rim, bottom profile, and bottom base ring
    profile_pts = [
        # Top Surface (Center to Outer Rim)
        (0.0000, 0.0035),
        (0.0200, 0.0032),
        (0.0450, 0.0026),
        (0.0700, 0.0020),
        (0.0850, 0.0018),  # Cavetto inner transition
        (0.0980, 0.0038),  # Rising well wall
        (0.1100, 0.0075),  # Rim (Marli) slope
        (0.1250, 0.0125),  # Outer rim surface
        (0.1340, 0.0155),  # Lip top curve
        (0.1350, 0.0150),  # Lip edge tip
        (0.1348, 0.0135),  # Lip bottom curve
        (0.1320, 0.0115),  # Outer underside curve
        (0.1150, 0.0070),  # Underside slope
        (0.0980, 0.0035),  # Lower body curve
        (0.0750, 0.0012),  # Base ring outer junction
        (0.0725, -0.0020),  # Base ring outer wall
        (0.0690, -0.0030),  # Base ring lowest point (foot)
        (0.0655, -0.0020),  # Base ring inner wall
        (0.0630, 0.0010),  # Base ring inner junction
        (0.0450, 0.0013),  # Bottom center surface
        (0.0200, 0.0015),
        (0.0000, 0.0015),  # Bottom center axis
    ]

    # Create 2D profile vertices in XZ plane
    verts = [bm.verts.new((px, 0.0, pz)) for px, pz in profile_pts]

    # Connect profile vertices with edges
    edges = [
        bm.edges.new((verts[i], verts[i + 1])) for i in range(len(verts) - 1)
    ]

    # Revolve profile 360 degrees around Z axis (64 radial steps for high smooth detail)
    spin_result = bmesh.ops.spin(
        bm,
        geom=verts + edges,
        angle=math.pi * 2,
        steps=64,
        axis=(0, 0, 1),
        cent=(0, 0, 0),
    )

    # Weld vertices at revolution seam and center axis poles
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=0.0002)

    # Recalculate face orientation
    bmesh.ops.reorient_faces(bm, faces=bm.faces)

    # Assign materials based on geometry position
    # The base ring faces are located around radius [0.063, 0.073] and height Z < 0.0005
    for f in bm.faces:
        center = f.calc_center()
        radius = math.sqrt(center.x**2 + center.y**2)
        if 0.063 <= radius <= 0.073 and center.z < 0.0005:
            f.material_index = 1  # Dark Base Ring Material
        else:
            f.material_index = 0  # Mint Blue-Gray Glaze Material

    # Create Mesh Object
    mesh = bpy.data.meshes.new("DinnerPlate_Mesh")
    bm.to_mesh(mesh)
    bm.free()

    plate_obj = bpy.data.objects.new("DinnerPlate", mesh)
    bpy.context.collection.objects.link(plate_obj)

    # Add materials to object
    plate_obj.data.materials.append(mat_plate)
    plate_obj.data.materials.append(mat_ring)

    # Set Smooth Shading
    for poly in plate_obj.data.polygons:
        poly.use_smooth = True

    # Add Subdivision Surface Modifier for pristine curvature
    subsurf = plate_obj.modifiers.new(name="Subdivision", type="SUBSURF")
    subsurf.levels = 2
    subsurf.render_levels = 2

    # Set active object
    bpy.context.view_layer.objects.active = plate_obj
    plate_obj.select_set(True)

    # Camera setup (Three-Quarter Perspective View)
    cam_data = bpy.data.cameras.new("3Q_Camera")
    cam_data.lens = 50
    cam_obj = bpy.data.objects.new("3Q_Camera", cam_data)
    bpy.context.collection.objects.link(cam_obj)
    bpy.context.scene.camera = cam_obj

    # Position camera for high quality 3/4 perspective looking down at plate
    cam_obj.location = (0.26, -0.26, 0.22)
    target = Vector((0.0, 0.0, 0.003))
    direction = target - cam_obj.location
    cam_obj.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()

    # Lighting setup to highlight plate form and base ring shadow
    # Key Light
    key_light_data = bpy.data.lights.new(name="Key_Light", type="AREA")
    key_light_data.energy = 45.0
    key_light_data.size = 0.4
    key_light_data.color = (1.0, 0.98, 0.95)
    key_light = bpy.data.objects.new("Key_Light", key_light_data)
    key_light.location = (0.3, -0.2, 0.35)
    key_light.rotation_euler = (
        (Vector((0, 0, 0)) - key_light.location).to_track_quat("-Z", "Y").to_euler()
    )
    bpy.context.collection.objects.link(key_light)

    # Soft Fill Light
    fill_light_data = bpy.data.lights.new(name="Fill_Light", type="AREA")
    fill_light_data.energy = 18.0
    fill_light_data.size = 0.6
    fill_light_data.color = (0.9, 0.95, 1.0)
    fill_light = bpy.data.objects.new("Fill_Light", fill_light_data)
    fill_light.location = (-0.35, -0.15, 0.25)
    fill_light.rotation_euler = (
        (Vector((0, 0, 0)) - fill_light.location).to_track_quat("-Z", "Y").to_euler()
    )
    bpy.context.collection.objects.link(fill_light)

    # Rim / Rim Accent Light
    rim_light_data = bpy.data.lights.new(name="Rim_Light", type="POINT")
    rim_light_data.energy = 15.0
    rim_light = bpy.data.objects.new("Rim_Light", rim_light_data)
    rim_light.location = (-0.1, 0.3, 0.25)
    bpy.context.collection.objects.link(rim_light)


create_dinner_plate()
