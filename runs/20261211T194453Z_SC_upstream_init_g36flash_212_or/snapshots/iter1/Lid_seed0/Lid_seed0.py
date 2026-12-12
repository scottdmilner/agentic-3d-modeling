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

    # Materials setup (calibrated linear sRGB values)
    mat_body = create_material(
        "Lid_BeigePink",
        base_color=(0.72, 0.56, 0.52, 1.0),
        metallic=0.0,
        roughness=0.35,
    )
    mat_rim = create_material(
        "Steel_Rim",
        base_color=(0.75, 0.77, 0.80, 1.0),
        metallic=0.95,
        roughness=0.18,
    )
    mat_pink = create_material(
        "Knob_Pink",
        base_color=(0.78, 0.22, 0.35, 1.0),
        metallic=0.0,
        roughness=0.28,
    )
    mat_dark_blue = create_material(
        "Knob_DarkBlue",
        base_color=(0.02, 0.05, 0.16, 1.0),
        metallic=0.05,
        roughness=0.22,
    )

    # -------------------------------------------------------------
    # 1. Lid Main Body & Metallic Rim (Open Profile Spin)
    # -------------------------------------------------------------
    bm_lid = bmesh.new()

    # Open profile from top center (X=0) down around outer rim to bottom center (X=0)
    profile_lid = [
        (0.000, 0.020),  # Top center
        (0.040, 0.019),  # Shallow dome
        (0.080, 0.016),
        (0.120, 0.011),
        (0.142, 0.005),  # Edge taper
        (0.148, 0.003),  # Rim top edge
        (0.150, 0.000),  # Rim outer edge
        (0.148, -0.003), # Rim bottom edge
        (0.142, -0.002), # Bottom outer lip
        (0.100, 0.002),  # Bottom underside dome
        (0.050, 0.005),
        (0.000, 0.006),  # Bottom center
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

    # Merge center axis vertices together
    bmesh.ops.remove_doubles(bm_lid, verts=bm_lid.verts, dist=0.001)
    bmesh.ops.recalc_face_normals(bm_lid, faces=bm_lid.faces)

    mesh_lid = bpy.data.meshes.new("Lid_Mesh")
    bm_lid.to_mesh(mesh_lid)
    bm_lid.free()

    obj_lid = bpy.data.objects.new("Pot_Lid_Body", mesh_lid)
    bpy.context.collection.objects.link(obj_lid)

    obj_lid.data.materials.append(mat_body)
    obj_lid.data.materials.append(mat_rim)

    # Assign steel material to outer rim faces
    for poly in mesh_lid.polygons:
        poly.use_smooth = True
        r = math.hypot(poly.center.x, poly.center.y)
        if r >= 0.142:
            poly.material_index = 1
        else:
            poly.material_index = 0

    # -------------------------------------------------------------
    # 2. Rounded Cylindrical Knob Handle
    # -------------------------------------------------------------
    bm_knob = bmesh.new()

    # Open profile for central knob
    profile_knob = [
        (0.000, 0.019),  # Seated on top of lid
        (0.016, 0.019),  # Dark blue base flared ring
        (0.014, 0.022),
        (0.011, 0.025),  # Waist
        (0.020, 0.030),  # Main pink cylinder base
        (0.022, 0.038),  # Main cylinder wall
        (0.022, 0.045),
        (0.019, 0.048),  # Rounded top edge
        (0.012, 0.049),  # Dark blue top center inset
        (0.000, 0.0485), # Top center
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

    bmesh.ops.remove_doubles(bm_knob, verts=bm_knob.verts, dist=0.0005)
    bmesh.ops.recalc_face_normals(bm_knob, faces=bm_knob.faces)

    mesh_knob = bpy.data.meshes.new("Knob_Mesh")
    bm_knob.to_mesh(mesh_knob)
    bm_knob.free()

    obj_knob = bpy.data.objects.new("Pot_Lid_Knob", mesh_knob)
    bpy.context.collection.objects.link(obj_knob)

    obj_knob.data.materials.append(mat_pink)
    obj_knob.data.materials.append(mat_dark_blue)

    # Assign contrasting colors: dark blue base ring & top medallion, pink body
    for poly in mesh_knob.polygons:
        poly.use_smooth = True
        z = poly.center.z
        if z <= 0.025 or z >= 0.048:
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