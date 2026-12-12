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

    # Detailed 2D profile points in XZ plane (Radius X, Height Z)
    # Defines a classic dinner plate cross-section: recessed well, sloped rim, smooth lip, and a distinct foot ring base.
    profile_pts = [
        # --- Top Surface (Central recessed well floor -> Cavetto curve -> Sloped outer rim) ---
        (0.0000, 0.0080),  # Top center axis
        (0.0350, 0.0080),  # Flat well basin floor
        (0.0700, 0.0085),  # Well floor outer edge
        (0.0820, 0.0105),  # Cavetto start (curved rise from well)
        (0.0950, 0.0145),  # Cavetto upper transition
        (0.1100, 0.0195),  # Sloped rim surface
        (0.1250, 0.0245),  # Upper rim
        (0.1330, 0.0265),  # Rim outer top edge
        # --- Outer Rim Lip (Smooth rounded edge) ---
        (0.1355, 0.0260),  # Lip top curve
        (0.1370, 0.0240),  # Lip apex tip
        (0.1360, 0.0210),  # Lip lower curve
        (0.1320, 0.0190),  # Lip underside transition
        # --- Underside Rim (Slope back towards central foot ring) ---
        (0.1150, 0.0150),  # Outer underside slope
        (0.0950, 0.0105),  # Mid underside slope
        (0.0840, 0.0070),  # Underside junction above base ring
        # --- Foot Ring Base (Extruded circular ring sticking downward) ---
        (0.0780, 0.0060),  # Base ring outer top fillet
        (0.0760, 0.0000),  # Base ring foot outer edge (touches ground at Z=0)
        (0.0680, 0.0000),  # Base ring foot inner edge (touches ground at Z=0)
        (0.0660, 0.0060),  # Base ring inner top fillet
        # --- Underside Central Recess ---
        (0.0600, 0.0050),  # Recessed bottom outer floor
        (0.0350, 0.0045),  # Recessed bottom floor
        (0.0000, 0.0045),  # Bottom center axis
    ]

    # Create 2D profile vertices in XZ plane
    verts = [bm.verts.new((px, 0.0, pz)) for px, pz in profile_pts]

    # Create connected edge strip along the profile
    edges = [bm.edges.new((verts[i], verts[i + 1])) for i in range(len(verts) - 1)]

    # Revolve profile 360 degrees around Z-axis (64 radial divisions for circular smoothness)
    bmesh.ops.spin(
        bm,
        geom=verts + edges,
        angle=math.pi * 2.0,
        steps=64,
        axis=(0, 0, 1),
        cent=(0, 0, 0),
    )

    # Weld duplicate vertices along the spin seam and central pole axis
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=0.0001)

    # Ensure clean mesh updates
    bm.normal_update()

    for f in bm.faces:
        f.smooth = True

    # Assign material slots based on face median position (dark base ring underneath)
    for f in bm.faces:
        center = f.calc_center_median()
        radius = math.sqrt(center.x**2 + center.y**2)
        # Assign dark unglazed ceramic material to the bottom surface of the foot ring
        if 0.067 <= radius <= 0.077 and center.z < 0.003:
            f.material_index = 1
        else:
            f.material_index = 0

    # Create final Mesh and Object
    mesh = bpy.data.meshes.new("DinnerPlate_Mesh")
    bm.to_mesh(mesh)
    bm.free()

    plate_obj = bpy.data.objects.new("DinnerPlate", mesh)
    bpy.context.collection.objects.link(plate_obj)

    plate_obj.data.materials.append(mat_plate)
    plate_obj.data.materials.append(mat_ring)

    # Add Subdivision Surface modifier for high-quality ceramic curvature
    subsurf = plate_obj.modifiers.new(name="Subdivision", type="SUBSURF")
    subsurf.levels = 2
    subsurf.render_levels = 2

    # Set smooth shading on polygons
    for poly in plate_obj.data.polygons:
        poly.use_smooth = True

    # Make plate the active selected object
    bpy.context.view_layer.objects.active = plate_obj
    plate_obj.select_set(True)


create_dinner_plate()