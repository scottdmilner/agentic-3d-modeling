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


def build_lid_object(mat_body, mat_rim):
    bm = bmesh.new()

    # Outer profile curve points (r, z) from center to outer rim
    lid_profile = [
        (0.0000, 0.0180),
        (0.0120, 0.0180),
        (0.0150, 0.0172),
        (0.0180, 0.0180),
        (0.0400, 0.0175),
        (0.0700, 0.0155),
        (0.1000, 0.0120),
        (0.1250, 0.0070),
        (0.1380, 0.0030),
        (0.1420, 0.0020),
        (0.1440, 0.0050),
        (0.1450, 0.0035),
        (0.1430, 0.0000),
    ]

    verts = [bm.verts.new((p[0], 0, p[1])) for p in lid_profile]
    for i in range(len(verts) - 1):
        bm.edges.new((verts[i], verts[i + 1]))

    bmesh.ops.spin(
        bm,
        geom=bm.edges[:] + bm.verts[:],
        axis=(0, 0, 1),
        cent=(0, 0, 0),
        angle=2 * math.pi,
        steps=96,
        weld=True,
    )

    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=0.0002)
    bmesh.ops.normal_update_normals(bm)

    mesh = bpy.data.meshes.new("Lid_Mesh")
    bm.to_mesh(mesh)
    bm.free()

    obj = bpy.data.objects.new("Lid_Body", mesh)
    bpy.context.collection.objects.link(obj)

    obj.data.materials.append(mat_body)
    obj.data.materials.append(mat_rim)

    for poly in mesh.polygons:
        poly.use_smooth = True
        center_r = math.hypot(poly.center.x, poly.center.y)
        if center_r > 0.141:
            poly.material_index = 1
        else:
            poly.material_index = 0

    solid = obj.modifiers.new(name="Solidify", type="SOLIDIFY")
    solid.thickness = 0.002
    solid.offset = -1.0
    solid.use_rim = True

    bevel = obj.modifiers.new(name="Bevel", type="BEVEL")
    bevel.width = 0.0004
    bevel.segments = 2
    bevel.limit_method = "ANGLE"
    bevel.angle_limit = math.radians(40)

    return obj


def build_knob_object(mat_pink, mat_dark_blue):
    bm = bmesh.new()

    # Multi-section knob profile (r, z)
    knob_profile = [
        # Base Dark Blue Accent Ring
        (0.0000, 0.0180),
        (0.0170, 0.0180),
        (0.0180, 0.0195),
        (0.0160, 0.0220),
        (0.0120, 0.0225),
        (0.0110, 0.0270),
        # Pink Main Knob Body
        (0.0115, 0.0272),
        (0.0150, 0.0300),
        (0.0210, 0.0350),
        (0.0240, 0.0410),
        (0.0245, 0.0460),
        (0.0230, 0.0495),
        (0.0180, 0.0515),
        (0.0150, 0.0520),
        # Dark Blue Top Medallion Inset
        (0.0145, 0.0508),
        (0.0120, 0.0505),
        (0.0000, 0.0505),
    ]

    verts = [bm.verts.new((p[0], 0, p[1])) for p in knob_profile]
    for i in range(len(verts) - 1):
        bm.edges.new((verts[i], verts[i + 1]))

    bmesh.ops.spin(
        bm,
        geom=bm.edges[:] + bm.verts[:],
        axis=(0, 0, 1),
        cent=(0, 0, 0),
        angle=2 * math.pi,
        steps=64,
        weld=True,
    )

    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=0.0002)
    bmesh.ops.normal_update_normals(bm)

    mesh = bpy.data.meshes.new("Knob_Mesh")
    bm.to_mesh(mesh)
    bm.free()

    obj = bpy.data.objects.new("Knob", mesh)
    bpy.context.collection.objects.link(obj)

    obj.data.materials.append(mat_pink)
    obj.data.materials.append(mat_dark_blue)

    for poly in mesh.polygons:
        poly.use_smooth = True
        z = poly.center.z
        r = math.hypot(poly.center.x, poly.center.y)

        # Base ring & top inset -> Dark Blue (Slot 1), Main body -> Pink (Slot 0)
        if z < 0.0271 or (z > 0.0498 and r < 0.0148):
            poly.material_index = 1
        else:
            poly.material_index = 0

    bevel = obj.modifiers.new(name="Bevel", type="BEVEL")
    bevel.width = 0.0003
    bevel.segments = 2
    bevel.limit_method = "ANGLE"
    bevel.angle_limit = math.radians(40)

    return obj


def build_screw_object(mat_metal):
    bm = bmesh.new()

    screw_profile = [
        (0.0000, 0.0100),
        (0.0060, 0.0100),
        (0.0070, 0.0110),
        (0.0070, 0.0135),
        (0.0120, 0.0135),
        (0.0120, 0.0155),
        (0.0000, 0.0160),
    ]

    verts = [bm.verts.new((p[0], 0, p[1])) for p in screw_profile]
    for i in range(len(verts) - 1):
        bm.edges.new((verts[i], verts[i + 1]))

    bmesh.ops.spin(
        bm,
        geom=bm.edges[:] + bm.verts[:],
        axis=(0, 0, 1),
        cent=(0, 0, 0),
        angle=2 * math.pi,
        steps=32,
        weld=True,
    )

    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=0.0002)
    bmesh.ops.normal_update_normals(bm)

    mesh = bpy.data.meshes.new("Screw_Mesh")
    bm.to_mesh(mesh)
    bm.free()

    obj = bpy.data.objects.new("Screw", mesh)
    bpy.context.collection.objects.link(obj)

    obj.data.materials.append(mat_metal)

    for poly in mesh.polygons:
        poly.use_smooth = True

    return obj


def generate_pot_lid():
    clear_scene()

    # Create procedural materials
    mat_body = create_material(
        "Lid_BeigePink",
        base_color=(0.92, 0.81, 0.77, 1.0),
        metallic=0.0,
        roughness=0.18,
    )
    mat_rim = create_material(
        "Steel_Rim",
        base_color=(0.85, 0.86, 0.88, 1.0),
        metallic=0.92,
        roughness=0.15,
    )
    mat_pink = create_material(
        "Knob_Pink",
        base_color=(0.91, 0.38, 0.50, 1.0),
        metallic=0.0,
        roughness=0.22,
    )
    mat_dark_blue = create_material(
        "Knob_DarkBlue",
        base_color=(0.04, 0.09, 0.25, 1.0),
        metallic=0.05,
        roughness=0.18,
    )

    # Build component objects
    obj_lid = build_lid_object(mat_body, mat_rim)
    obj_knob = build_knob_object(mat_pink, mat_dark_blue)
    obj_screw = build_screw_object(mat_rim)

    parts = [obj_lid, obj_knob, obj_screw]

    # Apply modifiers before joining
    for obj in parts:
        bpy.ops.object.select_all(action="DESELECT")
        obj.select_set(True)
        bpy.context.view_layer.objects.active = obj
        for mod in list(obj.modifiers):
            bpy.ops.object.modifier_apply(modifier=mod.name)

    # Join components into one unified object
    bpy.ops.object.select_all(action="DESELECT")
    for obj in parts:
        obj.select_set(True)
    bpy.context.view_layer.objects.active = obj_lid
    bpy.ops.object.join()

    final_obj = obj_lid
    final_obj.name = "Pot_Lid"
    final_obj.location = (0, 0, 0)


generate_pot_lid()
