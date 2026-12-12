import bpy
import bmesh
import math

def clear_scene():
    """Clear default scene objects."""
    bpy.ops.object.select_all(action='SELECT')
    bpy.ops.object.delete(use_global=False)

def set_bsdf_prop(bsdf, prop_name, value):
    """Safely set a BSDF node property if it exists in the inputs dictionary."""
    if prop_name in bsdf.inputs:
        bsdf.inputs[prop_name].default_value = value

def create_materials():
    """Create materials for dark navy door, brass hardware, glass, and stone sill."""
    # Dark Navy Material
    mat_navy = bpy.data.materials.new(name="DarkNavy_Satin")
    mat_navy.use_nodes = True
    bsdf = mat_navy.node_tree.nodes.get("Principled BSDF")
    if bsdf:
        set_bsdf_prop(bsdf, 'Base Color', (0.008, 0.022, 0.075, 1.0))
        set_bsdf_prop(bsdf, 'Roughness', 0.28)
        set_bsdf_prop(bsdf, 'Specular IOR Level', 0.5)

    # Satin Brass Material (Hardware & Trim)
    mat_brass = bpy.data.materials.new(name="Satin_Brass")
    mat_brass.use_nodes = True
    bsdf = mat_brass.node_tree.nodes.get("Principled BSDF")
    if bsdf:
        set_bsdf_prop(bsdf, 'Base Color', (0.85, 0.64, 0.22, 1.0))
        set_bsdf_prop(bsdf, 'Metallic', 0.95)
        set_bsdf_prop(bsdf, 'Roughness', 0.22)

    # Architectural Glass Material
    mat_glass = bpy.data.materials.new(name="Door_Glass")
    mat_glass.use_nodes = True
    bsdf = mat_glass.node_tree.nodes.get("Principled BSDF")
    if bsdf:
        set_bsdf_prop(bsdf, 'Base Color', (0.92, 0.96, 1.0, 1.0))
        set_bsdf_prop(bsdf, 'Roughness', 0.04)
        set_bsdf_prop(bsdf, 'Transmission Weight', 0.92)
        set_bsdf_prop(bsdf, 'IOR', 1.52)

    # Dark Stone Sill Material
    mat_stone = bpy.data.materials.new(name="Dark_Stone")
    mat_stone.use_nodes = True
    bsdf = mat_stone.node_tree.nodes.get("Principled BSDF")
    if bsdf:
        set_bsdf_prop(bsdf, 'Base Color', (0.05, 0.05, 0.06, 1.0))
        set_bsdf_prop(bsdf, 'Roughness', 0.6)

    return mat_navy, mat_brass, mat_glass, mat_stone

def setup_smooth_and_sharp(obj, angle_deg=35.0):
    """Sets up clean smooth shading with angle-limited bevel and hardened normals to prevent shading distortions."""
    if not obj or obj.type != 'MESH':
        return

    bev = obj.modifiers.get("Bevel")
    if not bev:
        bev = obj.modifiers.new(name="Bevel", type='BEVEL')
    bev.width = 0.002
    bev.segments = 2
    bev.limit_method = 'ANGLE'
    bev.angle_limit = math.radians(angle_deg)
    bev.harden_normals = True

    bm = bmesh.new()
    bm.from_mesh(obj.data)
    threshold = math.radians(angle_deg)

    bm.edges.ensure_lookup_table()
    for edge in bm.edges:
        if len(edge.link_faces) == 2:
            f1, f2 = edge.link_faces
            if f1.normal.angle(f2.normal) > threshold:
                edge.smooth = False
        elif len(edge.link_faces) != 2:
            edge.smooth = False

    bm.to_mesh(obj.data)
    bm.free()

    for poly in obj.data.polygons:
        poly.use_smooth = True

def create_arched_mesh(name, width, height, depth, segments=48):
    """Creates a 3D arched solid mesh with perfectly planar front and back faces using BMesh."""
    radius = width / 2.0
    spring_h = height - radius
    half_d = depth / 2.0

    bm = bmesh.new()

    # Generate 2D profile coordinates (X, Z)
    profile = []
    profile.append((-radius, 0.0))
    profile.append((radius, 0.0))
    profile.append((radius, spring_h))

    for i in range(1, segments):
        angle = (i / segments) * math.pi
        x = radius * math.cos(angle)
        z = spring_h + radius * math.sin(angle)
        profile.append((x, z))

    profile.append((-radius, spring_h))

    # Front (+Y) and Back (-Y) vertices
    front_verts = [bm.verts.new((x, half_d, z)) for x, z in profile]
    back_verts = [bm.verts.new((x, -half_d, z)) for x, z in profile]

    # Front face (single planar polygon or clean cap)
    bm.faces.new(front_verts)

    # Back face (reversed order for correct outward normal)
    bm.faces.new(list(reversed(back_verts)))

    # Perimeter side faces connecting front and back rings
    n = len(profile)
    for i in range(n):
        next_i = (i + 1) % n
        v1 = front_verts[i]
        v2 = front_verts[next_i]
        v3 = back_verts[next_i]
        v4 = back_verts[i]
        bm.faces.new([v1, v2, v3, v4])

    bm.verts.ensure_lookup_table()
    bm.edges.ensure_lookup_table()
    bm.faces.ensure_lookup_table()
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)

    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()

    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    return obj

def create_arched_door_leaf(mat_navy):
    """Creates dark navy arched door leaf with upper lite opening and lower recessed panel opening."""
    door_w = 0.90
    door_h = 2.10
    door_d = 0.045

    # Base arched door solid
    door = create_arched_mesh("DoorLeaf", door_w, door_h, door_d, segments=48)

    # 1. Upper Inset Rectangular Lite Cutout
    lite_w = 0.36
    lite_h = 0.54
    lite_z = 1.34

    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0, 0, lite_z))
    lite_cutter = bpy.context.active_object
    lite_cutter.scale = (lite_w, door_d * 3.0, lite_h)
    bpy.ops.object.transform_apply(scale=True)

    mod_l = door.modifiers.new(name="LiteCutout", type='BOOLEAN')
    mod_l.operation = 'DIFFERENCE'
    mod_l.object = lite_cutter

    bpy.context.view_layer.objects.active = door
    bpy.ops.object.modifier_apply(modifier="LiteCutout")
    bpy.data.objects.remove(lite_cutter, do_unlink=True)

    # 2. Lower Panel Opening Cutout
    panel_w = 0.44
    panel_h = 0.62
    panel_z = 0.50

    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0, 0, panel_z))
    panel_cutter = bpy.context.active_object
    panel_cutter.scale = (panel_w, door_d * 3.0, panel_h)
    bpy.ops.object.transform_apply(scale=True)

    mod_p = door.modifiers.new(name="PanelCutout", type='BOOLEAN')
    mod_p.operation = 'DIFFERENCE'
    mod_p.object = panel_cutter

    bpy.context.view_layer.objects.active = door
    bpy.ops.object.modifier_apply(modifier="PanelCutout")
    bpy.data.objects.remove(panel_cutter, do_unlink=True)

    door.data.materials.append(mat_navy)
    setup_smooth_and_sharp(door)

    return door, lite_w, lite_h, lite_z, panel_w, panel_h, panel_z, door_d

def create_lower_panel_insert(panel_w, panel_h, panel_z, door_d, mat_navy):
    """Creates a flat, distortion-free recessed rectangular panel plate inside the lower door opening."""
    objs = []
    recess = 0.008  # 8mm inset from front/back door faces
    panel_d = door_d - (recess * 2.0)  # 0.029m thick

    # Flat Recessed Central Panel Slab
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0, 0, panel_z))
    panel_plate = bpy.context.active_object
    panel_plate.name = "LowerPanel_Plate"
    panel_plate.scale = (panel_w, panel_d, panel_h)
    bpy.ops.object.transform_apply(scale=True)
    panel_plate.data.materials.append(mat_navy)
    setup_smooth_and_sharp(panel_plate)
    objs.append(panel_plate)

    # Perimeter Decorative Transition Moldings (Front and Back)
    molding_w = 0.022
    molding_d = 0.010

    for side in [1, -1]:
        y_pos = side * (door_d / 2.0 - molding_d / 2.0)
        bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0, y_pos, panel_z))
        m_outer = bpy.context.active_object
        m_outer.scale = (panel_w, molding_d, panel_h)
        bpy.ops.object.transform_apply(scale=True)

        bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0, y_pos, panel_z))
        m_inner = bpy.context.active_object
        m_inner.scale = (panel_w - molding_w * 2, molding_d * 3.0, panel_h - molding_w * 2)
        bpy.ops.object.transform_apply(scale=True)

        mod = m_outer.modifiers.new(name="TrimHole", type='BOOLEAN')
        mod.operation = 'DIFFERENCE'
        mod.object = m_inner

        bpy.context.view_layer.objects.active = m_outer
        bpy.ops.object.modifier_apply(modifier="TrimHole")
        bpy.data.objects.remove(m_inner, do_unlink=True)

        m_outer.name = f"LowerPanel_Molding_{'Front' if side > 0 else 'Back'}"
        m_outer.data.materials.append(mat_navy)
        setup_smooth_and_sharp(m_outer)
        objs.append(m_outer)

    return objs

def create_lite_components(lite_w, lite_h, lite_z, door_d, mat_navy, mat_glass, mat_brass):
    """Creates upper glass pane, perimeter frame moldings, and brass stop bead."""
    objs = []

    # Architectural Glass Pane
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0, 0, lite_z))
    glass = bpy.context.active_object
    glass.name = "Lite_Glass"
    glass.scale = (lite_w - 0.002, 0.008, lite_h - 0.002)
    bpy.ops.object.transform_apply(scale=True)
    glass.data.materials.append(mat_glass)
    setup_smooth_and_sharp(glass)
    objs.append(glass)

    # Front and Back Decorative Frame Moldings
    molding_w = 0.024
    molding_d = 0.012

    for side in [1, -1]:
        y_pos = side * (door_d / 2.0 + molding_d / 2.0 - 0.002)
        bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0, y_pos, lite_z))
        outer = bpy.context.active_object
        outer.scale = (lite_w + molding_w * 2, molding_d, lite_h + molding_w * 2)
        bpy.ops.object.transform_apply(scale=True)

        bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0, y_pos, lite_z))
        inner = bpy.context.active_object
        inner.scale = (lite_w, molding_d * 3.0, lite_h)
        bpy.ops.object.transform_apply(scale=True)

        mod = outer.modifiers.new(name="FrameHole", type='BOOLEAN')
        mod.operation = 'DIFFERENCE'
        mod.object = inner

        bpy.context.view_layer.objects.active = outer
        bpy.ops.object.modifier_apply(modifier="FrameHole")
        bpy.data.objects.remove(inner, do_unlink=True)

        outer.name = f"Lite_Molding_{'Front' if side > 0 else 'Back'}"
        outer.data.materials.append(mat_navy)
        setup_smooth_and_sharp(outer)
        objs.append(outer)

    # Perimeter Brass Accent Bead
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0, 0, lite_z))
    b_outer = bpy.context.active_object
    b_outer.scale = (lite_w + 0.004, 0.010, lite_h + 0.004)
    bpy.ops.object.transform_apply(scale=True)

    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0, 0, lite_z))
    b_inner = bpy.context.active_object
    b_inner.scale = (lite_w - 0.006, 0.020, lite_h - 0.006)
    bpy.ops.object.transform_apply(scale=True)

    mod = b_outer.modifiers.new(name="BeadHole", type='BOOLEAN')
    mod.operation = 'DIFFERENCE'
    mod.object = b_inner

    bpy.context.view_layer.objects.active = b_outer
    bpy.ops.object.modifier_apply(modifier="BeadHole")
    bpy.data.objects.remove(b_inner, do_unlink=True)

    b_outer.name = "Lite_BrassTrim"
    b_outer.data.materials.append(mat_brass)
    setup_smooth_and_sharp(b_outer)
    objs.append(b_outer)

    return objs

def create_arched_outer_frame(mat_navy, mat_stone):
    """Creates outer arched door jamb, front casing arch trim, and stone threshold sill."""
    door_w = 0.90
    door_h = 2.10
    door_d = 0.045
    clearance = 0.004

    jamb_thick = 0.035
    jamb_depth = 0.110

    in_w = door_w + clearance * 2.0
    in_h = door_h + clearance
    in_d = jamb_depth * 2.5

    out_w = in_w + jamb_thick * 2.0
    out_h = in_h + jamb_thick
    out_d = jamb_depth

    # Outer jamb solid minus inner cutter
    outer_jamb = create_arched_mesh("Jamb_Outer", out_w, out_h, out_d, segments=48)
    inner_jamb = create_arched_mesh("Jamb_Inner", in_w, in_h, in_d, segments=48)

    mod = outer_jamb.modifiers.new(name="JambCut", type='BOOLEAN')
    mod.operation = 'DIFFERENCE'
    mod.object = inner_jamb

    bpy.context.view_layer.objects.active = outer_jamb
    bpy.ops.object.modifier_apply(modifier="JambCut")
    bpy.data.objects.remove(inner_jamb, do_unlink=True)

    outer_jamb.name = "Door_Jamb"
    outer_jamb.data.materials.append(mat_navy)
    setup_smooth_and_sharp(outer_jamb)

    # Front Decorative Arch Casing
    casing_w = 0.065
    casing_d = 0.025

    c_in_w = in_w
    c_in_h = in_h
    c_out_w = c_in_w + casing_w * 2.0
    c_out_h = c_in_h + casing_w

    casing_outer = create_arched_mesh("Casing_Outer", c_out_w, c_out_h, casing_d, segments=48)
    casing_inner = create_arched_mesh("Casing_Inner", c_in_w, c_in_h, casing_d * 3.0, segments=48)

    mod_c = casing_outer.modifiers.new(name="CasingCut", type='BOOLEAN')
    mod_c.operation = 'DIFFERENCE'
    mod_c.object = casing_inner

    bpy.context.view_layer.objects.active = casing_outer
    bpy.ops.object.modifier_apply(modifier="CasingCut")
    bpy.data.objects.remove(casing_inner, do_unlink=True)

    casing_outer.name = "Door_Casing"
    casing_outer.location.y = door_d / 2.0 + casing_d / 2.0 + clearance
    casing_outer.data.materials.append(mat_navy)
    setup_smooth_and_sharp(casing_outer)

    # Stone Threshold Sill
    sill_w = c_out_w + 0.06
    sill_h = 0.04
    sill_d = jamb_depth + casing_d + 0.04

    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0, 0.01, -sill_h / 2.0))
    sill = bpy.context.active_object
    sill.name = "Door_Sill"
    sill.scale = (sill_w, sill_d, sill_h)
    bpy.ops.object.transform_apply(scale=True)
    sill.data.materials.append(mat_stone)
    setup_smooth_and_sharp(sill)

    return [outer_jamb, casing_outer, sill]

def create_hardware(mat_brass, door_d):
    """Creates brass backplates, lever handles, lock cylinders, and barrel hinges."""
    objs = []
    handle_x = 0.36
    handle_z = 0.96
    front_y = door_d / 2.0

    plate_w = 0.045
    plate_h = 0.22
    plate_d = 0.006

    for side in [1, -1]:
        plate_y = side * (front_y + plate_d / 2.0)
        bpy.ops.mesh.primitive_cube_add(size=1.0, location=(handle_x, plate_y, handle_z))
        plate = bpy.context.active_object
        plate.name = f"EscutcheonPlate_{'Front' if side > 0 else 'Back'}"
        plate.scale = (plate_w, plate_d, plate_h)
        bpy.ops.object.transform_apply(scale=True)
        plate.data.materials.append(mat_brass)
        setup_smooth_and_sharp(plate)
        objs.append(plate)

        # Handle Collar
        collar_y = side * (front_y + plate_d + 0.008)
        bpy.ops.mesh.primitive_cylinder_add(
            radius=0.012, depth=0.016, location=(handle_x, collar_y, handle_z + 0.035)
        )
        collar = bpy.context.active_object
        collar.rotation_euler = (math.pi / 2.0, 0, 0)
        bpy.ops.object.transform_apply(rotation=True)
        collar.data.materials.append(mat_brass)
        setup_smooth_and_sharp(collar)
        objs.append(collar)

        # Handle Shaft Stem
        stem_y = side * (front_y + plate_d + 0.024)
        bpy.ops.mesh.primitive_cylinder_add(
            radius=0.007, depth=0.024, location=(handle_x, stem_y, handle_z + 0.035)
        )
        stem = bpy.context.active_object
        stem.rotation_euler = (math.pi / 2.0, 0, 0)
        bpy.ops.object.transform_apply(rotation=True)
        stem.data.materials.append(mat_brass)
        setup_smooth_and_sharp(stem)
        objs.append(stem)

        # Architectural Lever Handle Bar
        lever_y = side * (front_y + plate_d + 0.036)
        lever_x = handle_x - 0.055
        bpy.ops.mesh.primitive_cube_add(size=1.0, location=(lever_x, lever_y, handle_z + 0.035))
        lever = bpy.context.active_object
        lever.scale = (0.12, 0.012, 0.018)
        bpy.ops.object.transform_apply(scale=True)
        lever.data.materials.append(mat_brass)
        setup_smooth_and_sharp(lever)
        objs.append(lever)

        # Lock Cylinder
        lock_y = side * (front_y + plate_d / 2.0 + 0.001)
        bpy.ops.mesh.primitive_cylinder_add(
            radius=0.006, depth=plate_d * 1.5, location=(handle_x, lock_y, handle_z - 0.045)
        )
        lock = bpy.context.active_object
        lock.rotation_euler = (math.pi / 2.0, 0, 0)
        bpy.ops.object.transform_apply(rotation=True)
        lock.data.materials.append(mat_brass)
        setup_smooth_and_sharp(lock)
        objs.append(lock)

    # Barrel Hinges
    hinge_x = -0.45
    for z_pos in [0.35, 1.00, 1.65]:
        bpy.ops.mesh.primitive_cylinder_add(
            radius=0.009, depth=0.08, location=(hinge_x, 0, z_pos)
        )
        hinge = bpy.context.active_object
        hinge.name = f"DoorHinge_{z_pos}"
        hinge.data.materials.append(mat_brass)
        setup_smooth_and_sharp(hinge)
        objs.append(hinge)

    return objs

def build_arched_door_model():
    """Main execution routine to build the dark navy arched door model."""
    clear_scene()

    mat_navy, mat_brass, mat_glass, mat_stone = create_materials()

    door_leaf, lite_w, lite_h, lite_z, panel_w, panel_h, panel_z, door_d = create_arched_door_leaf(mat_navy)
    panel_objs = create_lower_panel_insert(panel_w, panel_h, panel_z, door_d, mat_navy)
    lite_objs = create_lite_components(lite_w, lite_h, lite_z, door_d, mat_navy, mat_glass, mat_brass)
    frame_objs = create_arched_outer_frame(mat_navy, mat_stone)
    hardware_objs = create_hardware(mat_brass, door_d)

    all_objects = [door_leaf] + panel_objs + lite_objs + frame_objs + hardware_objs

    # Root assembly container
    bpy.ops.object.empty_add(type='PLAIN_AXES', location=(0, 0, 0))
    root_parent = bpy.context.active_object
    root_parent.name = "DarkNavy_ArchedDoor_Assembly"

    for obj in all_objects:
        obj.parent = root_parent

    # Select root assembly object
    bpy.ops.object.select_all(action='DESELECT')
    root_parent.select_set(True)
    bpy.context.view_layer.objects.active = root_parent

if __name__ == "__main__":
    build_arched_door_model()
