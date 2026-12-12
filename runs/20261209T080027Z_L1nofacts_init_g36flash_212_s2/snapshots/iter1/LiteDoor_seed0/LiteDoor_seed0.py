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

def create_arched_solid_bmesh(name, width, height, depth, segments=64):
    """Creates a 3D arched solid mesh using BMesh (flat front/back faces, clean quad sides)."""
    radius = width / 2.0
    spring_h = height - radius

    bm = bmesh.new()

    # Build 2D arch profile boundary in X-Z plane
    verts_2d = []
    verts_2d.append((-radius, 0.0))
    verts_2d.append((radius, 0.0))
    verts_2d.append((radius, spring_h))

    # Upper semi-circular arch curve
    for i in range(1, segments):
        angle = (i / segments) * math.pi
        x = radius * math.cos(angle)
        z = spring_h + radius * math.sin(angle)
        verts_2d.append((x, z))

    half_d = depth / 2.0
    front_verts = [bm.verts.new((x, half_d, z)) for x, z in verts_2d]
    back_verts = [bm.verts.new((x, -half_d, z)) for x, z in verts_2d]

    bm.verts.ensure_lookup_table()

    # Planar front and back cap faces
    bm.faces.new(reversed(front_verts))
    bm.faces.new(back_verts)

    # Side quad faces connecting front and back loops
    n = len(verts_2d)
    for i in range(n):
        next_i = (i + 1) % n
        v1 = front_verts[i]
        v2 = front_verts[next_i]
        v3 = back_verts[next_i]
        v4 = back_verts[i]
        bm.faces.new([v1, v2, v3, v4])

    bm.normal_update()

    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()

    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)

    # Bevel modifier for crisp architectural edges and clean normal splitting
    bev = obj.modifiers.new(name="Bevel", type='BEVEL')
    bev.width = 0.002
    bev.segments = 2
    bev.limit_method = 'ANGLE'
    bev.angle_limit = math.radians(30)

    return obj

def create_arched_door_leaf(mat_navy):
    """Creates the primary dark navy arched door leaf with upper inset lite and lower recessed panel assembly."""
    door_w = 0.90
    door_h = 2.10
    door_d = 0.045

    door = create_arched_solid_bmesh("DoorLeaf_Frame", door_w, door_h, door_d, segments=64)

    # 1. Inset Rectangular Lite Cutout in Upper-Center
    lite_w = 0.36
    lite_h = 0.54
    lite_z = 1.34

    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0, 0, lite_z))
    cutter_lite = bpy.context.active_object
    cutter_lite.scale = (lite_w, door_d * 4.0, lite_h)
    bpy.ops.object.transform_apply(scale=True)

    mod_l = door.modifiers.new(name="LiteCutout", type='BOOLEAN')
    mod_l.operation = 'DIFFERENCE'
    mod_l.object = cutter_lite

    bpy.context.view_layer.objects.active = door
    bpy.ops.object.modifier_apply(modifier="LiteCutout")
    bpy.data.objects.remove(cutter_lite, do_unlink=True)

    # 2. Lower Panel Cutout and Inset Recessed Slab Assembly
    panel_w = 0.44
    panel_h = 0.62
    panel_z = 0.48

    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0, 0, panel_z))
    cutter_panel = bpy.context.active_object
    cutter_panel.scale = (panel_w, door_d * 4.0, panel_h)
    bpy.ops.object.transform_apply(scale=True)

    mod_p = door.modifiers.new(name="PanelCutout", type='BOOLEAN')
    mod_p.operation = 'DIFFERENCE'
    mod_p.object = cutter_panel

    bpy.context.view_layer.objects.active = door
    bpy.ops.object.modifier_apply(modifier="PanelCutout")
    bpy.data.objects.remove(cutter_panel, do_unlink=True)

    door.data.materials.append(mat_navy)

    # Dedicated Flat Recessed Panel Slab (Clean Quad Topology)
    panel_d = door_d - 0.014  # Recessed on front and back
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0, 0, panel_z))
    panel_slab = bpy.context.active_object
    panel_slab.name = "Lower_Panel_Slab"
    panel_slab.scale = (panel_w - 0.002, panel_d, panel_h - 0.002)
    bpy.ops.object.transform_apply(scale=True)

    bev_slab = panel_slab.modifiers.new(name="Bevel", type='BEVEL')
    bev_slab.width = 0.002
    bev_slab.segments = 2
    bev_slab.limit_method = 'ANGLE'
    bev_slab.angle_limit = math.radians(30)
    panel_slab.data.materials.append(mat_navy)

    # Lower Panel Molding Frames (Front and Back)
    molding_objs = []
    molding_w = 0.02
    molding_d = 0.010

    for side in [1, -1]:
        y_pos = side * (door_d / 2.0 - molding_d / 2.0)
        bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0, y_pos, panel_z))
        p_outer = bpy.context.active_object
        p_outer.scale = (panel_w + molding_w * 2, molding_d, panel_h + molding_w * 2)
        bpy.ops.object.transform_apply(scale=True)

        bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0, y_pos, panel_z))
        p_inner = bpy.context.active_object
        p_inner.scale = (panel_w, molding_d * 3.0, panel_h)
        bpy.ops.object.transform_apply(scale=True)

        mod_m = p_outer.modifiers.new(name="MoldingHole", type='BOOLEAN')
        mod_m.operation = 'DIFFERENCE'
        mod_m.object = p_inner

        bpy.context.view_layer.objects.active = p_outer
        bpy.ops.object.modifier_apply(modifier="MoldingHole")
        bpy.data.objects.remove(p_inner, do_unlink=True)

        bev_m = p_outer.modifiers.new(name="Bevel", type='BEVEL')
        bev_m.width = 0.002
        bev_m.segments = 2
        bev_m.limit_method = 'ANGLE'
        bev_m.angle_limit = math.radians(30)

        p_outer.name = f"Lower_Panel_Molding_{'Front' if side > 0 else 'Back'}"
        p_outer.data.materials.append(mat_navy)
        molding_objs.append(p_outer)

    return door, panel_slab, molding_objs, lite_w, lite_h, lite_z, door_d

def create_lite_components(lite_w, lite_h, lite_z, door_d, mat_navy, mat_glass, mat_brass):
    """Creates window glass pane, perimeter molding frames, and brass stop bead."""
    objs = []

    # Architectural Glass Pane
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0, 0, lite_z))
    glass = bpy.context.active_object
    glass.name = "Lite_Glass"
    glass.scale = (lite_w - 0.002, 0.008, lite_h - 0.002)
    bpy.ops.object.transform_apply(scale=True)
    glass.data.materials.append(mat_glass)
    objs.append(glass)

    # Inset Frame Moldings (Front and Back)
    molding_w = 0.022
    molding_d = 0.012

    for side in [1, -1]:
        y_pos = side * (door_d / 2.0 - molding_d / 2.0)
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

        bev = outer.modifiers.new(name="Bevel", type='BEVEL')
        bev.width = 0.002
        bev.segments = 2
        bev.limit_method = 'ANGLE'
        bev.angle_limit = math.radians(30)

        outer.name = f"Lite_Molding_{'Front' if side > 0 else 'Back'}"
        outer.data.materials.append(mat_navy)
        objs.append(outer)

    # Perimeter Brass Accent Bead
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0, 0, lite_z))
    b_outer = bpy.context.active_object
    b_outer.scale = (lite_w + 0.004, 0.012, lite_h + 0.004)
    bpy.ops.object.transform_apply(scale=True)

    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0, 0, lite_z))
    b_inner = bpy.context.active_object
    b_inner.scale = (lite_w - 0.004, 0.02, lite_h - 0.004)
    bpy.ops.object.transform_apply(scale=True)

    mod = b_outer.modifiers.new(name="BeadHole", type='BOOLEAN')
    mod.operation = 'DIFFERENCE'
    mod.object = b_inner

    bpy.context.view_layer.objects.active = b_outer
    bpy.ops.object.modifier_apply(modifier="BeadHole")
    bpy.data.objects.remove(b_inner, do_unlink=True)

    bev_b = b_outer.modifiers.new(name="Bevel", type='BEVEL')
    bev_b.width = 0.001
    bev_b.segments = 2
    bev_b.limit_method = 'ANGLE'
    bev_b.angle_limit = math.radians(30)

    b_outer.name = "Lite_BrassTrim"
    b_outer.data.materials.append(mat_brass)
    objs.append(b_outer)

    return objs

def create_arched_outer_frame(mat_navy, mat_stone):
    """Creates the hollow arched door jamb, front casing arch, and threshold sill."""
    door_w = 0.90
    door_h = 2.10
    door_d = 0.045
    clearance = 0.005

    jamb_thick = 0.035
    jamb_depth = 0.110

    in_w = door_w + clearance * 2.0
    in_h = door_h + clearance
    in_d = jamb_depth * 2.5

    out_w = in_w + jamb_thick * 2.0
    out_h = in_h + jamb_thick
    out_d = jamb_depth

    # Outer jamb solid minus inner cutter yields hollow frame
    outer_jamb = create_arched_solid_bmesh("Door_Jamb", out_w, out_h, out_d, segments=64)
    inner_jamb = create_arched_solid_bmesh("Jamb_Inner", in_w, in_h, in_d, segments=64)

    mod = outer_jamb.modifiers.new(name="JambCut", type='BOOLEAN')
    mod.operation = 'DIFFERENCE'
    mod.object = inner_jamb

    bpy.context.view_layer.objects.active = outer_jamb
    bpy.ops.object.modifier_apply(modifier="JambCut")
    bpy.data.objects.remove(inner_jamb, do_unlink=True)

    outer_jamb.data.materials.append(mat_navy)

    # Front Arch Casing Trim
    casing_w = 0.065
    casing_d = 0.025

    c_in_w = in_w
    c_in_h = in_h
    c_out_w = c_in_w + casing_w * 2.0
    c_out_h = c_in_h + casing_w

    casing_outer = create_arched_solid_bmesh("Door_Casing", c_out_w, c_out_h, casing_d, segments=64)
    casing_inner = create_arched_solid_bmesh("Casing_Inner", c_in_w, c_in_h, casing_d * 3.0, segments=64)

    mod_c = casing_outer.modifiers.new(name="CasingCut", type='BOOLEAN')
    mod_c.operation = 'DIFFERENCE'
    mod_c.object = casing_inner

    bpy.context.view_layer.objects.active = casing_outer
    bpy.ops.object.modifier_apply(modifier="CasingCut")
    bpy.data.objects.remove(casing_inner, do_unlink=True)

    casing_outer.location.y = door_d / 2.0 + casing_d / 2.0 + clearance
    casing_outer.data.materials.append(mat_navy)

    # Stone Threshold Sill
    sill_w = c_out_w + 0.06
    sill_h = 0.04
    sill_d = jamb_depth + casing_d + 0.04

    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0, 0.01, -sill_h / 2.0))
    sill = bpy.context.active_object
    sill.name = "Door_Sill"
    sill.scale = (sill_w, sill_d, sill_h)
    bpy.ops.object.transform_apply(scale=True)

    bev_sill = sill.modifiers.new(name="Bevel", type='BEVEL')
    bev_sill.width = 0.003
    bev_sill.segments = 2
    bev_sill.limit_method = 'ANGLE'
    bev_sill.angle_limit = math.radians(30)
    sill.data.materials.append(mat_stone)

    return [outer_jamb, casing_outer, sill]

def create_hardware(mat_brass, door_d):
    """Creates escutcheon backplates, lever handles, lock cylinders, and barrel hinges."""
    objs = []
    handle_x = 0.36
    handle_z = 0.98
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

        bev = plate.modifiers.new(name="Bevel", type='BEVEL')
        bev.width = 0.002
        bev.segments = 2
        bev.limit_method = 'ANGLE'
        bev.angle_limit = math.radians(30)
        plate.data.materials.append(mat_brass)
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
        objs.append(stem)

        # Architectural Lever Handle Bar
        lever_y = side * (front_y + plate_d + 0.036)
        lever_x = handle_x - 0.055
        bpy.ops.mesh.primitive_cube_add(size=1.0, location=(lever_x, lever_y, handle_z + 0.035))
        lever = bpy.context.active_object
        lever.scale = (0.12, 0.012, 0.018)
        bpy.ops.object.transform_apply(scale=True)

        bev_l = lever.modifiers.new(name="Bevel", type='BEVEL')
        bev_l.width = 0.002
        bev_l.segments = 2
        bev_l.limit_method = 'ANGLE'
        bev_l.angle_limit = math.radians(30)
        lever.data.materials.append(mat_brass)
        objs.append(lever)

        # Lock Cylinder / Keyhole
        lock_y = side * (front_y + plate_d / 2.0 + 0.001)
        bpy.ops.mesh.primitive_cylinder_add(
            radius=0.006, depth=plate_d * 1.5, location=(handle_x, lock_y, handle_z - 0.045)
        )
        lock = bpy.context.active_object
        lock.rotation_euler = (math.pi / 2.0, 0, 0)
        bpy.ops.object.transform_apply(rotation=True)
        lock.data.materials.append(mat_brass)
        objs.append(lock)

    # Barrel Hinges (3 on left side)
    hinge_x = -0.44
    for z_pos in [0.35, 1.05, 1.75]:
        bpy.ops.mesh.primitive_cylinder_add(
            radius=0.009, depth=0.08, location=(hinge_x, 0, z_pos)
        )
        hinge = bpy.context.active_object
        hinge.name = f"DoorHinge_{z_pos}"
        hinge.data.materials.append(mat_brass)
        objs.append(hinge)

    return objs

def build_arched_door_model():
    """Main routine to clear scene and assemble dark navy arched door model."""
    clear_scene()

    # Create materials
    mat_navy, mat_brass, mat_glass, mat_stone = create_materials()

    # Build primary components
    door_frame, panel_slab, panel_moldings, lite_w, lite_h, lite_z, door_d = create_arched_door_leaf(mat_navy)
    lite_objs = create_lite_components(lite_w, lite_h, lite_z, door_d, mat_navy, mat_glass, mat_brass)
    frame_objs = create_arched_outer_frame(mat_navy, mat_stone)
    hardware_objs = create_hardware(mat_brass, door_d)

    all_objects = [door_frame, panel_slab] + panel_moldings + lite_objs + frame_objs + hardware_objs

    # Root assembly empty
    bpy.ops.object.empty_add(type='PLAIN_AXES', location=(0, 0, 0))
    root_parent = bpy.context.active_object
    root_parent.name = "DarkNavy_ArchedDoor_Assembly"

    # Parent all parts and enable smooth shading cleanly
    for obj in all_objects:
        obj.parent = root_parent
        if obj.type == 'MESH':
            bpy.ops.object.select_all(action='DESELECT')
            obj.select_set(True)
            bpy.context.view_layer.objects.active = obj
            bpy.ops.object.shade_smooth()

    # Select root assembly
    bpy.ops.object.select_all(action='DESELECT')
    root_parent.select_set(True)
    bpy.context.view_layer.objects.active = root_parent

if __name__ == "__main__":
    build_arched_door_model()
