import bpy
import math

def clear_scene():
    """Clear all objects in the scene."""
    bpy.ops.object.select_all(action='SELECT')
    bpy.ops.object.delete(use_global=False)

def set_bsdf_prop(bsdf, prop_name, value):
    """Safely set Principled BSDF property."""
    if prop_name in bsdf.inputs:
        bsdf.inputs[prop_name].default_value = value

def create_materials():
    """Create PBR materials for dark navy door, satin brass, glass, and stone sill."""
    # Dark Navy Satin Paint
    mat_navy = bpy.data.materials.new(name="DarkNavy_Satin")
    mat_navy.use_nodes = True
    bsdf = mat_navy.node_tree.nodes.get("Principled BSDF")
    if bsdf:
        set_bsdf_prop(bsdf, 'Base Color', (0.01, 0.025, 0.08, 1.0))
        set_bsdf_prop(bsdf, 'Roughness', 0.25)
        set_bsdf_prop(bsdf, 'Specular IOR Level', 0.5)

    # Satin Brass Hardware & Trim
    mat_brass = bpy.data.materials.new(name="Satin_Brass")
    mat_brass.use_nodes = True
    bsdf = mat_brass.node_tree.nodes.get("Principled BSDF")
    if bsdf:
        set_bsdf_prop(bsdf, 'Base Color', (0.85, 0.65, 0.22, 1.0))
        set_bsdf_prop(bsdf, 'Metallic', 0.95)
        set_bsdf_prop(bsdf, 'Roughness', 0.22)

    # Architectural Glass
    mat_glass = bpy.data.materials.new(name="Door_Glass")
    mat_glass.use_nodes = True
    bsdf = mat_glass.node_tree.nodes.get("Principled BSDF")
    if bsdf:
        set_bsdf_prop(bsdf, 'Base Color', (0.9, 0.95, 1.0, 1.0))
        set_bsdf_prop(bsdf, 'Roughness', 0.03)
        set_bsdf_prop(bsdf, 'Transmission Weight', 0.92)
        set_bsdf_prop(bsdf, 'IOR', 1.52)

    # Dark Stone Sill
    mat_stone = bpy.data.materials.new(name="Dark_Stone")
    mat_stone.use_nodes = True
    bsdf = mat_stone.node_tree.nodes.get("Principled BSDF")
    if bsdf:
        set_bsdf_prop(bsdf, 'Base Color', (0.06, 0.06, 0.07, 1.0))
        set_bsdf_prop(bsdf, 'Roughness', 0.65)

    return mat_navy, mat_brass, mat_glass, mat_stone

def create_arched_solid(name, width, height, depth, z_bottom, segments=64):
    """Creates a clean 3D arched solid (rectangular base + semicircular arch top)."""
    radius = width / 2.0
    spring_z = z_bottom + (height - radius)

    # Lower box portion
    box_h = height - radius
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0, 0, z_bottom + box_h / 2.0))
    box = bpy.context.active_object
    box.scale = (width, depth, box_h)
    bpy.ops.object.transform_apply(scale=True)

    # Upper arch cylinder
    bpy.ops.mesh.primitive_cylinder_add(
        radius=radius, depth=depth, vertices=segments, location=(0, 0, spring_z)
    )
    cyl = bpy.context.active_object
    cyl.rotation_euler = (math.pi / 2.0, 0, 0)
    bpy.ops.object.transform_apply(rotation=True, scale=True)

    # Union
    mod = box.modifiers.new(name="ArchUnion", type='BOOLEAN')
    mod.operation = 'UNION'
    mod.object = cyl

    bpy.context.view_layer.objects.active = box
    bpy.ops.object.modifier_apply(modifier="ArchUnion")
    bpy.data.objects.remove(cyl, do_unlink=True)

    box.name = name
    return box

def add_clean_shading_modifiers(obj, bevel_width=0.002):
    """Applies Bevel and Weighted Normal modifiers for shading without artifacts."""
    bev = obj.modifiers.new(name="Bevel", type='BEVEL')
    bev.width = bevel_width
    bev.segments = 2
    bev.limit_method = 'ANGLE'
    bev.angle_limit = math.radians(35)

    wn = obj.modifiers.new(name="WeightedNormal", type='WEIGHTED_NORMAL')
    wn.keep_sharp = True

def build_arched_door():
    clear_scene()
    mat_navy, mat_brass, mat_glass, mat_stone = create_materials()

    all_objects = []

    # Dimensions centered around Z=0 so the top arch is fully in frame
    # Total assembly height ~ 2.1m, spanning roughly Z = -1.05 to +1.05
    z_bottom = -0.98
    door_w = 0.86
    door_h = 1.96
    door_d = 0.045

    # 1. Door Leaf
    door = create_arched_solid("DoorLeaf", door_w, door_h, door_d, z_bottom, segments=64)

    # Rectangular Lite Opening (Upper Center)
    lite_w = 0.36
    lite_h = 0.52
    lite_z = 0.22  # Positioned in upper center

    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0, 0, lite_z))
    lite_cutter = bpy.context.active_object
    lite_cutter.scale = (lite_w, door_d * 3.0, lite_h)
    bpy.ops.object.transform_apply(scale=True)

    mod = door.modifiers.new(name="LiteCutout", type='BOOLEAN')
    mod.operation = 'DIFFERENCE'
    mod.object = lite_cutter

    bpy.context.view_layer.objects.active = door
    bpy.ops.object.modifier_apply(modifier="LiteCutout")
    bpy.data.objects.remove(lite_cutter, do_unlink=True)

    # Lower Raised Panel Trim (Clean geometry without destructive booleans)
    panel_w = 0.46
    panel_h = 0.58
    panel_z = -0.42
    panel_trim_d = 0.006

    for side in [1, -1]:
        p_y = side * (door_d / 2.0 + panel_trim_d / 2.0)
        # Outer trim box
        bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0, p_y, panel_z))
        trim = bpy.context.active_object
        trim.name = f"LowerPanelTrim_{'F' if side > 0 else 'B'}"
        trim.scale = (panel_w, panel_trim_d, panel_h)
        bpy.ops.object.transform_apply(scale=True)

        # Inner inset box
        bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0, p_y, panel_z))
        inner = bpy.context.active_object
        inner.scale = (panel_w - 0.06, panel_trim_d * 3.0, panel_h - 0.06)
        bpy.ops.object.transform_apply(scale=True)

        mod_p = trim.modifiers.new(name="TrimHole", type='BOOLEAN')
        mod_p.operation = 'DIFFERENCE'
        mod_p.object = inner

        bpy.context.view_layer.objects.active = trim
        bpy.ops.object.modifier_apply(modifier="TrimHole")
        bpy.data.objects.remove(inner, do_unlink=True)

        add_clean_shading_modifiers(trim, bevel_width=0.0015)
        trim.data.materials.append(mat_navy)
        all_objects.append(trim)

    add_clean_shading_modifiers(door, bevel_width=0.002)
    door.data.materials.append(mat_navy)
    all_objects.append(door)

    # 2. Glass Pane and Lite Molding Frame
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0, 0, lite_z))
    glass = bpy.context.active_object
    glass.name = "Lite_Glass"
    glass.scale = (lite_w - 0.002, 0.008, lite_h - 0.002)
    bpy.ops.object.transform_apply(scale=True)
    glass.data.materials.append(mat_glass)
    all_objects.append(glass)

    # Lite Frame Molding Trim (Front & Back)
    mould_w = 0.022
    mould_d = 0.012
    for side in [1, -1]:
        m_y = side * (door_d / 2.0 + mould_d / 2.0 - 0.002)
        bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0, m_y, lite_z))
        f_outer = bpy.context.active_object
        f_outer.scale = (lite_w + mould_w * 2, mould_d, lite_h + mould_w * 2)
        bpy.ops.object.transform_apply(scale=True)

        bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0, m_y, lite_z))
        f_inner = bpy.context.active_object
        f_inner.scale = (lite_w, mould_d * 3.0, lite_h)
        bpy.ops.object.transform_apply(scale=True)

        mod_f = f_outer.modifiers.new(name="MouldHole", type='BOOLEAN')
        mod_f.operation = 'DIFFERENCE'
        mod_f.object = f_inner

        bpy.context.view_layer.objects.active = f_outer
        bpy.ops.object.modifier_apply(modifier="MouldHole")
        bpy.data.objects.remove(f_inner, do_unlink=True)

        add_clean_shading_modifiers(f_outer, bevel_width=0.0015)
        f_outer.name = f"LiteMolding_{'Front' if side > 0 else 'Back'}"
        f_outer.data.materials.append(mat_navy)
        all_objects.append(f_outer)

    # Brass Accent Trim around Glass Inside Lite Opening
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0, 0, lite_z))
    b_out = bpy.context.active_object
    b_out.scale = (lite_w + 0.004, 0.014, lite_h + 0.004)
    bpy.ops.object.transform_apply(scale=True)

    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0, 0, lite_z))
    b_in = bpy.context.active_object
    b_in.scale = (lite_w - 0.004, 0.025, lite_h - 0.004)
    bpy.ops.object.transform_apply(scale=True)

    mod_b = b_out.modifiers.new(name="BeadHole", type='BOOLEAN')
    mod_b.operation = 'DIFFERENCE'
    mod_b.object = b_in

    bpy.context.view_layer.objects.active = b_out
    bpy.ops.object.modifier_apply(modifier="BeadHole")
    bpy.data.objects.remove(b_in, do_unlink=True)

    add_clean_shading_modifiers(b_out, bevel_width=0.001)
    b_out.name = "Lite_BrassTrim"
    b_out.data.materials.append(mat_brass)
    all_objects.append(b_out)

    # 3. Outer Jamb Frame & Arch Casing
    jamb_thick = 0.035
    jamb_depth = 0.100
    clearance = 0.004

    in_w = door_w + clearance * 2.0
    in_h = door_h + clearance
    out_w = in_w + jamb_thick * 2.0
    out_h = in_h + jamb_thick

    outer_jamb = create_arched_solid("Jamb_Outer", out_w, out_h, jamb_depth, z_bottom, segments=64)
    inner_jamb = create_arched_solid("Jamb_Inner", in_w, in_h, jamb_depth * 3.0, z_bottom - 0.01, segments=64)

    mod_j = outer_jamb.modifiers.new(name="JambCut", type='BOOLEAN')
    mod_j.operation = 'DIFFERENCE'
    mod_j.object = inner_jamb

    bpy.context.view_layer.objects.active = outer_jamb
    bpy.ops.object.modifier_apply(modifier="JambCut")
    bpy.data.objects.remove(inner_jamb, do_unlink=True)

    add_clean_shading_modifiers(outer_jamb, bevel_width=0.002)
    outer_jamb.data.materials.append(mat_navy)
    all_objects.append(outer_jamb)

    # Front Casing Arch Trim
    casing_w = 0.060
    casing_d = 0.022
    c_out_w = in_w + casing_w * 2.0
    c_out_h = in_h + casing_w

    casing_outer = create_arched_solid("Casing_Outer", c_out_w, c_out_h, casing_d, z_bottom, segments=64)
    casing_inner = create_arched_solid("Casing_Inner", in_w, in_h, casing_d * 3.0, z_bottom - 0.01, segments=64)

    mod_c = casing_outer.modifiers.new(name="CasingCut", type='BOOLEAN')
    mod_c.operation = 'DIFFERENCE'
    mod_c.object = casing_inner

    bpy.context.view_layer.objects.active = casing_outer
    bpy.ops.object.modifier_apply(modifier="CasingCut")
    bpy.data.objects.remove(casing_inner, do_unlink=True)

    casing_outer.location.y = door_d / 2.0 + casing_d / 2.0 + clearance
    add_clean_shading_modifiers(casing_outer, bevel_width=0.002)
    casing_outer.data.materials.append(mat_navy)
    all_objects.append(casing_outer)

    # 4. Dark Stone Threshold Sill
    sill_w = c_out_w + 0.08
    sill_h = 0.05
    sill_d = jamb_depth + casing_d + 0.05
    sill_z = z_bottom - sill_h / 2.0

    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0, 0.01, sill_z))
    sill = bpy.context.active_object
    sill.name = "Door_Sill"
    sill.scale = (sill_w, sill_d, sill_h)
    bpy.ops.object.transform_apply(scale=True)
    add_clean_shading_modifiers(sill, bevel_width=0.003)
    sill.data.materials.append(mat_stone)
    all_objects.append(sill)

    # 5. Brass Hardware (Escutcheon & Lever Handle)
    handle_x = 0.34
    handle_z = -0.10
    front_y = door_d / 2.0

    plate_w, plate_h, plate_d = 0.042, 0.20, 0.006

    for side in [1, -1]:
        plate_y = side * (front_y + plate_d / 2.0)
        bpy.ops.mesh.primitive_cube_add(size=1.0, location=(handle_x, plate_y, handle_z))
        plate = bpy.context.active_object
        plate.name = f"Escutcheon_{'Front' if side > 0 else 'Back'}"
        plate.scale = (plate_w, plate_d, plate_h)
        bpy.ops.object.transform_apply(scale=True)
        add_clean_shading_modifiers(plate, bevel_width=0.0015)
        plate.data.materials.append(mat_brass)
        all_objects.append(plate)

        # Handle Collar Stem
        stem_y = side * (front_y + plate_d + 0.015)
        bpy.ops.mesh.primitive_cylinder_add(
            radius=0.008, depth=0.022, location=(handle_x, stem_y, handle_z + 0.03)
        )
        stem = bpy.context.active_object
        stem.rotation_euler = (math.pi / 2.0, 0, 0)
        bpy.ops.object.transform_apply(rotation=True)
        stem.data.materials.append(mat_brass)
        all_objects.append(stem)

        # Lever Handle
        lever_y = side * (front_y + plate_d + 0.026)
        lever_x = handle_x - 0.05
        bpy.ops.mesh.primitive_cube_add(size=1.0, location=(lever_x, lever_y, handle_z + 0.03))
        lever = bpy.context.active_object
        lever.scale = (0.11, 0.012, 0.016)
        bpy.ops.object.transform_apply(scale=True)
        add_clean_shading_modifiers(lever, bevel_width=0.0015)
        lever.data.materials.append(mat_brass)
        all_objects.append(lever)

        # Keyhole Lock
        lock_y = side * (front_y + plate_d / 2.0 + 0.001)
        bpy.ops.mesh.primitive_cylinder_add(
            radius=0.005, depth=plate_d * 1.5, location=(handle_x, lock_y, handle_z - 0.04)
        )
        lock = bpy.context.active_object
        lock.rotation_euler = (math.pi / 2.0, 0, 0)
        bpy.ops.object.transform_apply(rotation=True)
        lock.data.materials.append(mat_brass)
        all_objects.append(lock)

    # Barrel Hinges
    hinge_x = -door_w / 2.0 + 0.008
    for hz in [z_bottom + 0.30, 0.0, z_bottom + door_h - 0.35]:
        bpy.ops.mesh.primitive_cylinder_add(
            radius=0.008, depth=0.07, location=(hinge_x, 0, hz)
        )
        hinge = bpy.context.active_object
        hinge.name = f"Hinge_{hz:.2f}"
        hinge.data.materials.append(mat_brass)
        all_objects.append(hinge)

    # Assembly Root
    bpy.ops.object.empty_add(type='PLAIN_AXES', location=(0, 0, 0))
    root_parent = bpy.context.active_object
    root_parent.name = "DarkNavy_ArchedDoor_Assembly"

    for obj in all_objects:
        obj.parent = root_parent
        if obj.type == 'MESH':
            bpy.context.view_layer.objects.active = obj
            obj.select_set(True)
            bpy.ops.object.shade_smooth()
            obj.select_set(False)

    root_parent.select_set(True)
    bpy.context.view_layer.objects.active = root_parent

if __name__ == "__main__":
    build_arched_door()