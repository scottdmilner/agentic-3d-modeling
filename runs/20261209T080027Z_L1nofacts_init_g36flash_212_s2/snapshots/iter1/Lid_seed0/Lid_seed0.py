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


def create_material(name, base_color, metallic=0.0, roughness=0.3):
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

    # Materials setup
    mat_body = create_material(
        "Lid_BeigePink",
        base_color=(0.92, 0.81, 0.77, 1.0),
        metallic=0.0,
        roughness=0.22,
    )
    mat_rim = create_material(
        "Steel_Rim",
        base_color=(0.85, 0.86, 0.88, 1.0),
        metallic=0.92,
        roughness=0.18,
    )
    mat_pink = create_material(
        "Knob_Pink",
        base_color=(0.91, 0.38, 0.50, 1.0),
        metallic=0.0,
        roughness=0.25,
    )
    mat_dark_blue = create_material(
        "Knob_DarkBlue",
        base_color=(0.04, 0.09, 0.25, 1.0),
        metallic=0.05,
        roughness=0.2,
    )

    # -------------------------------------------------------------
    # 1. Lid Main Body & Metallic Rim (Manifold 3D Spin Mesh)
    # -------------------------------------------------------------
    bm_lid = bmesh.new()

    profile_lid = [
        # Center top
        (0.000, 0.018),
        # Flat slight dome upper surface
        (0.030, 0.0175),
        (0.060, 0.0160),
        (0.090, 0.0135),
        (0.120, 0.0095),
        (0.140, 0.0055),
        # Outer steel rim profile
        (0.146, 0.0040),
        (0.149, 0.0025),
        (0.150, 0.0000),
        (0.149, -0.0025),
        (0.146, -0.0035),
        # Inner bottom surface return profile
        (0.140, -0.0010),
        (0.120, 0.0030),
        (0.090, 0.0070),
        (0.060, 0.0095),
        (0.030, 0.0110),
        # Center bottom
        (0.000, 0.0115),
    ]

    verts_lid = [bm_lid.verts.new((p[0], 0, p[1])) for p in profile_lid]
    for i in range(len(verts_lid) - 1):
        bm_lid.edges.new((verts_lid[i], verts_lid[i + 1]))
    bm_lid.edges.new((verts_lid[-1], verts_lid[0]))

    bmesh.ops.spin(
        bm_lid,
        geom=bm_lid.edges[:] + bm_lid.verts[:],
        axis=(0, 0, 1),
        cent=(0, 0, 0),
        angle=2 * math.pi,
        steps=96,
    )

    bmesh.ops.remove_doubles(bm_lid, verts=bm_lid.verts, dist=0.0005)
    bmesh.ops.recalc_face_normals(bm_lid, faces=bm_lid.faces)
    bm_lid.normal_update()

    mesh_lid = bpy.data.meshes.new("Lid_Mesh")
    bm_lid.to_mesh(mesh_lid)
    bm_lid.free()

    obj_lid = bpy.data.objects.new("Pot_Lid_Body", mesh_lid)
    bpy.context.collection.objects.link(obj_lid)

    obj_lid.data.materials.append(mat_body)
    obj_lid.data.materials.append(mat_rim)

    # Assign metallic rim material to outer radius faces
    for poly in mesh_lid.polygons:
        poly.use_smooth = True
        r = math.hypot(poly.center.x, poly.center.y)
        if r > 0.144:
            poly.material_index = 1
        else:
            poly.material_index = 0

    # -------------------------------------------------------------
    # 2. Rounded Cylindrical Knob Handle (Pink & Dark Blue accent)
    # -------------------------------------------------------------
    bm_knob = bmesh.new()

    profile_knob = [
        # Center base (seated on top of lid)
        (0.000, 0.018),
        # Dark Blue base ring profile
        (0.014, 0.018),
        (0.016, 0.019),
        (0.015, 0.021),
        (0.011, 0.0225),
        # Main Pink knob cylinder & rounded cap
        (0.011, 0.0240),
        (0.015, 0.0270),
        (0.021, 0.0330),
        (0.023, 0.0400),
        (0.023, 0.0440),
        (0.021, 0.0470),
        (0.016, 0.0485),
        # Dark Blue top accent medallion inset
        (0.013, 0.0475),
        (0.008, 0.0470),
        (0.000, 0.0470),
    ]

    verts_knob = [bm_knob.verts.new((p[0], 0, p[1])) for p in profile_knob]
    for i in range(len(verts_knob) - 1):
        bm_knob.edges.new((verts_knob[i], verts_knob[i + 1]))
    bm_knob.edges.new((verts_knob[-1], verts_knob[0]))

    bmesh.ops.spin(
        bm_knob,
        geom=bm_knob.edges[:] + bm_knob.verts[:],
        axis=(0, 0, 1),
        cent=(0, 0, 0),
        angle=2 * math.pi,
        steps=64,
    )

    bmesh.ops.remove_doubles(bm_knob, verts=bm_knob.verts, dist=0.0003)
    bmesh.ops.recalc_face_normals(bm_knob, faces=bm_knob.faces)
    bm_knob.normal_update()

    mesh_knob = bpy.data.meshes.new("Knob_Mesh")
    bm_knob.to_mesh(mesh_knob)
    bm_knob.free()

    obj_knob = bpy.data.objects.new("Pot_Lid_Knob", mesh_knob)
    bpy.context.collection.objects.link(obj_knob)

    obj_knob.data.materials.append(mat_pink)
    obj_knob.data.materials.append(mat_dark_blue)

    # Assign contrasting colors to knob parts
    for poly in mesh_knob.polygons:
        poly.use_smooth = True
        z = poly.center.z
        r = math.hypot(poly.center.x, poly.center.y)
        # Base ring (z <= 0.0225) or Top medallion inset (z >= 0.0465, r <= 0.014)
        if z <= 0.0225 or (z >= 0.0465 and r <= 0.014):
            poly.material_index = 1
        else:
            poly.material_index = 0

    # -------------------------------------------------------------
    # 3. Combine parts into final single Pot Lid object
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