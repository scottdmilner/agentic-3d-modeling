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

def apply_shading_helpers(obj, bevel_width=0.002, angle_deg=35):
    """Applies Bevel and Weighted Normal modifiers to eliminate shading distortion on flat faces."""
    bev = obj.modifiers.new(name="Bevel", type='BEVEL')
    bev.width = bevel_width
    bev.segments = 2
    bev.limit_method = 'ANGLE'
    bev.angle_limit = math.radians(angle_deg)
    bev.harden_normals = True

    wn = obj.modifiers.new(name="WeightedNormal", type='WEIGHTED_NORMAL')
    wn.keep_sharp = True

def create_arched_solid(name, width, height, depth, segments=32):
    """Creates a manifold 3D arched solid mesh using bmesh (rectangular base + semi-circular arch top)."""
    radius = width / 2.0
    spring_h = height - radius

    bm = bmesh.new()

    # Perimeter 2D profile points for front face (+Y)
    pts_front = []
    pts_front.append((radius, depth / 2.0, 0.0))
    pts_front.append((radius, depth / 2.0, spring_h))

    for i in range(1, segments):
        angle = (math.pi * i) / segments
        x = radius * math.cos(angle)
        z = spring_h + radius * math.sin(angle)
        pts_front.append((x, depth / 2.0, z))

    pts_front.append((-radius, depth / 2.0, spring_h))
    pts_front.append((-radius, depth / 2.0, 0.0))

    # Back face points (-Y)
    pts_back = [(x, -depth / 2.0, z) for (x, y, z) in pts_front]

    v_front = [bm.verts.new(p) for p in pts_front]
    v_back = [bm.verts.new(p) for p in pts_back]

    bm.verts.ensure_lookup_table()

    # Cap faces
    bm.faces.new(v_front)
    bm.faces.new(list(reversed(v_back)))

    # Side quad faces
    n_pts = len(pts_front)
    for i in range(n_pts):
        i_next = (i + 1) % n_pts
        bm.faces.new([v_front[i], v_front[i_next], v_back[i_next], v_back[i]])

    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()

    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    return obj

def create_rectangular_panel(name, width, height, thickness, inset_depth, bevel_w, mat):
    """Creates a pristine planar lower recessed panel with clean quad topology."""
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0, 0, 0))
    panel = bpy.context.active_object
    panel.name = name
    panel.scale = (width, thickness, height)
    bpy.ops.object.transform_apply(scale=True)

    bm = bmesh.new()
    bm.from_mesh(panel.data)
    bm.faces.ensure_lookup_table()

    front_back = [f for f in bm.faces if abs(f.normal.y) > 0.9]
    for f in front_back:
        res = bmesh.ops.inset_individual(bm, faces=[f], thickness=bevel_w, depth=0.0)
        inset_f = res['faces'][0]
        y_dir = -1.0 if f.normal.y > 0 else 1.0
        bmesh.ops.translate(bm, vec=(0, y_dir * inset_depth, 0), verts=inset_f.verts)

    bm.to_mesh(panel.data)
    bm.free()

    apply_shading_helpers(panel, bevel_width=0.002, angle_deg=35)
    panel.data.materials.append(mat)
    return panel

def create_arched_panel(name, width, height, thickness, inset_depth, bevel_w, mat, segments=32):
    """Creates a pristine arched recessed panel with flat planar geometry for the upper arch."""
    panel = create_arched_solid(name, width, height, thickness, segments=segments)

    bm = bmesh.new()
    bm.from_mesh(panel.data)
    bm.faces.ensure_lookup_table()

    front_back = [f for f in bm.faces if abs(f.normal.y) > 0.9]
    for f in front_back:
        res = bmesh.ops.inset_individual(bm, faces=[f], thickness=bevel_w, depth=0.0)
        inset_f = res['faces'][0]
        y_dir = -1.0 if f.normal.y > 0 else 1.0
        bmesh.ops.translate(bm, vec=(0, y_dir * inset_depth, 0), verts=inset_f.verts)

    bm.to_mesh(panel.data)
    bm.free()

    apply_shading_helpers(panel, bevel_width=0.002, angle_deg=35)
    panel.data.materials.append(mat)
    return panel

def create_arched_door_leaf(mat_navy):
    """Creates the primary dark navy arched door leaf with upper rectangular lite, upper arch panel, and lower panel."""
    door_w = 0.90
    door_h = 2.10
    door_d = 0.045

    door = create_arched_solid("DoorLeaf_Body", door_w, door_h, door_d, segments=32)

    # Cutout dimensions
    lite_w = 0.38
    lite_h = 0.52
    lite_z = 1.34

    panel_w = 0.48
    panel_h = 0.68
    panel_z = 0.54

    arch_panel_w = 0.60
    arch_panel_h = 0.30
    arch_panel_z = 1.68

    # 1. Inset Rectangular Lite Cutout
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

    # 2. Lower Panel Cutout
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

    # 3. Upper Arch Panel Cutout
    arch_cutter = create_arched_solid("ArchCutter", arch_panel_w, arch_panel_h, door_d * 3.0, segments=32)
    arch_cutter.location.z = arch_panel_z

    mod_a = door.modifiers.new(name="ArchPanelCutout", type='BOOLEAN')
    mod_a.operation = 'DIFFERENCE'
    mod_a.object = arch_cutter

    bpy.context.view_layer.objects.active = door
    bpy.ops.object.modifier_apply(modifier="ArchPanelCutout")
    bpy.data.objects.remove(arch_cutter, do_unlink=True)

    apply_shading_helpers(door, bevel_width=0.002, angle_deg=35)
    door.data.materials.append(mat_navy)

    # Create & place the flat planar inset panels
    lower_panel = create_rectangular_panel(
        "Lower_Recessed_Panel",
        width=panel_w - 0.004,
        height=panel_h - 0.004,
        thickness=0.032,
        inset_depth=0.006,
        bevel_w=0.035,
        mat=mat_navy
    )
    lower_panel.location = (0, 0, panel_z)

    upper_arch_panel = create_arched_panel(
        "Upper_Arch_Recessed_Panel",
        width=arch_panel_w - 0.004,
        height=arch_panel_h - 0.002,
        thickness=0.032,
        inset_depth=0.006,
        bevel_w=0.035,
        mat=mat_navy,
        segments=32
    )
    upper_arch_panel.location = (0, 0, arch_panel_z)

    return door, lower_panel, upper_arch_panel, lite_w, lite_h, lite_z, door_d

def create_lite_components(lite_w, lite_h, lite_z, door_d, mat_navy, mat_glass, mat_brass):
    """Creates window glass pane, perimeter molding frames, and brass stop bead."""
    objs = []

    # Architectural Glass Pane
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0, 0, lite_z))
    glass = bpy.context.active_object
    glass.name = "Lite_Glass"
    glass.scale = (lite_w - 0.004, 0.008, lite_h - 0.004)
    bpy.ops.object.transform_apply(scale=True)
    glass.data.materials.append(mat_glass)
    objs.append(glass)

    # Inset Frame Moldings (Front and Back)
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

        apply_shading_helpers(outer, bevel_width=0.002, angle_deg=35)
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

    apply_shading_helpers(b_outer, bevel_width=0.0015, angle_deg=35)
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

    outer_jamb = create_arched_solid("Door_Jamb", out_w, out_h, out_d, segments=32)
    inner_jamb = create_arched_solid("Jamb_Inner", in_w, in_h, in_d, segments=32)

    mod = outer_jamb.modifiers.new(name="JambCut", type='BOOLEAN')
    mod.operation = 'DIFFERENCE'
    mod.object = inner_jamb

    bpy.context.view_layer.objects.active = outer_jamb
    bpy.ops.object.modifier_apply(modifier="JambCut")
    bpy.data.objects.remove(inner_jamb, do_unlink=True)

    apply_shading_helpers(outer_jamb, bevel_width=0.003, angle_deg=35)
    outer_jamb.data.materials.append(mat_navy)

    # Front Arch Casing Trim
    casing_w = 0.065
    casing_d = 0.025

    c_in_w = in_w
    c_in_h = in_h
    c_out_w = c_in_w + casing_w * 2.0
    c_out_h = c_in_h + casing_w

    casing_outer = create_arched_solid("Door_Casing", c_out_w, c_out_h, casing_d, segments=32)
    casing_inner = create_arched_solid("Casing_Inner", c_in_w, c_in_h, casing_d * 3.0, segments=32)

    mod_c = casing_outer.modifiers.new(name="CasingCut", type='BOOLEAN')
    mod_c.operation = 'DIFFERENCE'
    mod_c.object = casing_inner

    bpy.context.view_layer.objects.active = casing_outer
    bpy.ops.object.modifier_apply(modifier="CasingCut")
    bpy.data.objects.remove(casing_inner, do_unlink=True)

    casing_outer.location.y = door_d / 2.0 + casing_d / 2.0 + clearance
    apply_shading_helpers(casing_outer, bevel_width=0.003, angle_deg=35)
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

    apply_shading_helpers(sill, bevel_width=0.003, angle_deg=35)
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

        apply_shading_helpers(plate, bevel_width=0.002, angle_deg=35)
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

        # Lever Handle Bar
        lever_y = side * (front_y + plate_d + 0.036)
        lever_x = handle_x - 0.055
        bpy.ops.mesh.primitive_cube_add(size=1.0, location=(lever_x, lever_y, handle_z + 0.035))
        lever = bpy.context.active_object
        lever.scale = (0.12, 0.012, 0.018)
        bpy.ops.object.transform_apply(scale=True)

        apply_shading_helpers(lever, bevel_width=0.002, angle_deg=35)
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
    hinge_x = -0.45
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

    mat_navy, mat_brass, mat_glass, mat_stone = create_materials()

    door_body, lower_panel, upper_arch_panel, lite_w, lite_h, lite_z, door_d = create_arched_door_leaf(mat_navy)
    lite_objs = create_lite_components(lite_w, lite_h, lite_z, door_d, mat_navy, mat_glass, mat_brass)
    frame_objs = create_arched_outer_frame(mat_navy, mat_stone)
    hardware_objs = create_hardware(mat_brass, door_d)

    all_objects = [door_body, lower_panel, upper_arch_panel] + lite_objs + frame_objs + hardware_objs

    # Root assembly empty
    bpy.ops.object.empty_add(type='PLAIN_AXES', location=(0, 0, 0))
    root_parent = bpy.context.active_object
    root_parent.name = "DarkNavy_ArchedDoor_Assembly"

    # Parent all parts and enable smooth shading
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