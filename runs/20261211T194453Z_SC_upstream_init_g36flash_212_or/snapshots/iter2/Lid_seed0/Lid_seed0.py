import math
import bmesh
import bpy


def clear_scene():
    if bpy.context.object and bpy.context.object.mode != "OBJECT":
        bpy.ops.object.mode_set(mode="OBJECT")
    bpy.ops.object.select_all(action="SELECT")
    bpy.ops.object.delete(use_global=False)

    for mesh in list(bpy.data.meshes):
        bpy.data.meshes.remove(mesh)
    for mat in list(bpy.data.materials):
        bpy.data.materials.remove(mat)


def create_material(name, base_color, metallic=0.0, roughness=0.5):
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    bsdf = nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs["Base Color"].default_value = base_color
        bsdf.inputs["Metallic"].default_value = metallic
        bsdf.inputs["Roughness"].default_value = roughness
    return mat


def build_pot_lid():
    clear_scene()

    # Richer materials calibrated to prevent blown-out highlights under bright light
    mat_body = create_material(
        "Lid_BeigePink",
        base_color=(0.48, 0.32, 0.28, 1.0),
        metallic=0.0,
        roughness=0.5,
    )
    mat_rim = create_material(
        "Steel_Rim",
        base_color=(0.35, 0.37, 0.40, 1.0),
        metallic=0.85,
        roughness=0.3,
    )
    mat_pink = create_material(
        "Knob_Pink",
        base_color=(0.55, 0.12, 0.22, 1.0),
        metallic=0.0,
        roughness=0.4,
    )
    mat_dark_blue = create_material(
        "Knob_DarkBlue",
        base_color=(0.01, 0.03, 0.12, 1.0),
        metallic=0.0,
        roughness=0.4,
    )

    # -------------------------------------------------------------
    # 1. Main Lid Geometry (Domed profile with metallic outer rim)
    # -------------------------------------------------------------
    bm_lid = bmesh.new()

    # R, Z coordinates relative to unit scale (radius ~ 1.0)
    profile_lid = [
        (0.00, 0.22),   # Apex center under knob
        (0.25, 0.21),
        (0.50, 0.18),
        (0.75, 0.13),
        (0.92, 0.07),   # Edge curve
        (0.97, 0.04),   # Inner rim border
        (1.00, 0.03),   # Rim top outer
        (1.00, 0.00),   # Rim bottom outer
        (0.96, -0.01),  # Bottom lip edge
        (0.90, 0.03),   # Underside curve
        (0.50, 0.12),
        (0.00, 0.15),   # Underside center
    ]

    verts_lid = [bm_lid.verts.new((p[0], 0, p[1])) for p in profile_lid]
    for i in range(len(verts_lid) - 1):
        bm_lid.edges.new((verts_lid[i], verts_lid[i + 1]))

    bmesh.ops.spin(
        bm_lid,
        geom=bm_lid.edges[:] + bm_lid.verts[:],
        axis=(0, 0, 1),
        cent=(0, 0, 0),
        angle=2 * math.pi,
        steps=96,
    )

    bmesh.ops.remove_doubles(bm_lid, verts=bm_lid.verts, dist=0.005)
    bmesh.ops.recalc_face_normals(bm_lid, faces=bm_lid.faces)

    mesh_lid = bpy.data.meshes.new("Lid_Mesh")
    bm_lid.to_mesh(mesh_lid)
    bm_lid.free()

    obj_lid = bpy.data.objects.new("Pot_Lid_Body", mesh_lid)
    bpy.context.collection.objects.link(obj_lid)

    obj_lid.data.materials.append(mat_body)
    obj_lid.data.materials.append(mat_rim)

    for poly in mesh_lid.polygons:
        poly.use_smooth = True
        r = math.hypot(poly.center.x, poly.center.y)
        if r >= 0.95:
            poly.material_index = 1
        else:
            poly.material_index = 0

    # -------------------------------------------------------------
    # 2. Cylindrical Knob Handle
    # -------------------------------------------------------------
    bm_knob = bmesh.new()

    profile_knob = [
        (0.00, 0.215),  # Seated on dome surface
        (0.12, 0.215),  # Dark blue base ring
        (0.11, 0.245),  # Base inset waist
        (0.08, 0.270),  # Cylinder neck transition
        (0.14, 0.290),  # Main pink cylindrical body bottom
        (0.15, 0.370),  # Main body wall
        (0.15, 0.420),  # Top shoulder
        (0.13, 0.450),  # Rounded top edge
        (0.09, 0.460),  # Dark blue top inlay rim
        (0.00, 0.455),  # Top center
    ]

    verts_knob = [bm_knob.verts.new((p[0], 0, p[1])) for p in profile_knob]
    for i in range(len(verts_knob) - 1):
        bm_knob.edges.new((verts_knob[i], verts_knob[i + 1]))

    bmesh.ops.spin(
        bm_knob,
        geom=bm_knob.edges[:] + bm_knob.verts[:],
        axis=(0, 0, 1),
        cent=(0, 0, 0),
        angle=2 * math.pi,
        steps=64,
    )

    bmesh.ops.remove_doubles(bm_knob, verts=bm_knob.verts, dist=0.002)
    bmesh.ops.recalc_face_normals(bm_knob, faces=bm_knob.faces)

    mesh_knob = bpy.data.meshes.new("Knob_Mesh")
    bm_knob.to_mesh(mesh_knob)
    bm_knob.free()

    obj_knob = bpy.data.objects.new("Pot_Lid_Knob", mesh_knob)
    bpy.context.collection.objects.link(obj_knob)

    obj_knob.data.materials.append(mat_pink)
    obj_knob.data.materials.append(mat_dark_blue)

    # Assign contrasting colors: dark blue for base collar & top ring, pink for main knob body
    for poly in mesh_knob.polygons:
        poly.use_smooth = True
        z = poly.center.z
        if z <= 0.27 or z >= 0.45:
            poly.material_index = 1
        else:
            poly.material_index = 0

    # -------------------------------------------------------------
    # 3. Combine into single object
    # -------------------------------------------------------------
    bpy.ops.object.select_all(action="DESELECT")
    obj_lid.select_set(True)
    obj_knob.select_set(True)
    bpy.context.view_layer.objects.active = obj_lid
    bpy.ops.object.join()

    final_obj = obj_lid
    final_obj.name = "Flat_Circular_Pot_Lid"
    final_obj.location = (0, 0, 0)


build_pot_lid()