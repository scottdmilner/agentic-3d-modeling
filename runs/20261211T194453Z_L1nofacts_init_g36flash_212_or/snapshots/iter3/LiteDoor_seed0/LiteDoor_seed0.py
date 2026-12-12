import bpy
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
    """Create materials for dark navy door, satin brass hardware, glass, and stone sill."""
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

def build_arch_spline_points(width, height, segments=64):
    """Returns 2D curve points forming an arched polyline in local 2D space (X=width, Y=height)."""
    radius = width / 2.0
    spring_h = height - radius

    pts = []
    # Bottom right
    pts.append((radius, 0.0, 0.0))
    # Right spring line
    pts.append((radius, spring_h, 0.0))
    # Semi-circular arc from theta = 0 to pi
    for i in range(1, segments):
        angle = (i / segments) * math.pi
        x = radius * math.cos(angle)
        y = spring_h + radius * math.sin(angle)
        pts.append((x, y, 0.0))
    # Left spring line
    pts.append((-radius, spring_h, 0.0))
    # Bottom left
    pts.append((-radius, 0.0, 0.0))
    return pts

def create_arched_mesh(name, outer_w, outer_h, thickness, inner_arch=None, rect_hole=None, segments=64):
    """
    Creates a 3D upright arched mesh standing in the XZ plane (width on X, height on Z, thickness on Y).
    Rotates 2D planar curve extrusion 90 degrees upright so it aligns with 3D space.
    """
    curve_data = bpy.data.curves.new(name=f"{name}_Curve", type='CURVE')
    curve_data.dimensions = '2D'
    curve_data.fill_mode = 'BOTH'

    # Outer arch boundary spline
    spline_outer = curve_data.splines.new(type='POLY')
    outer_pts = build_arch_spline_points(outer_w, outer_h, segments)
    spline_outer.points.add(len(outer_pts) - 1)
    for i, pt in enumerate(outer_pts):
        spline_outer.points[i].co = (pt[0], pt[1], pt[2], 1.0)
    spline_outer.use_cyclic_u = True

    # Inner arch spline (used for hollow frame jambs / casings)
    if inner_arch:
        in_w, in_h = inner_arch
        spline_inner = curve_data.splines.new(type='POLY')
        inner_pts = build_arch_spline_points(in_w, in_h, segments)
        spline_inner.points.add(len(inner_pts) - 1)
        for i, pt in enumerate(inner_pts):
            spline_inner.points[i].co = (pt[0], pt[1], pt[2], 1.0)
        spline_inner.use_cyclic_u = True

    # Rectangular hole spline (used for upper inset lite cutout)
    if rect_hole:
        hw, hh, hz = rect_hole[0] / 2.0, rect_hole[1] / 2.0, rect_hole[2]
        spline_rect = curve_data.splines.new(type='POLY')
        r_pts = [
            (-hw, hz - hh, 0.0),
            (hw, hz - hh, 0.0),
            (hw, hz + hh, 0.0),
            (-hw, hz + hh, 0.0),
        ]
        spline_rect.points.add(len(r_pts) - 1)
        for i, pt in enumerate(r_pts):
            spline_rect.points[i].co = (pt[0], pt[1], pt[2], 1.0)
        spline_rect.use_cyclic_u = True

    # Instantiate object and convert 2D planar tessellation to mesh
    obj = bpy.data.objects.new(name, curve_data)
    bpy.context.collection.objects.link(obj)

    bpy.ops.object.select_all(action='DESELECT')
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    bpy.ops.object.convert(target='MESH')

    # Solidify along local depth axis
    solid = obj.modifiers.new(name="Solidify", type='SOLIDIFY')
    solid.thickness = thickness
    solid.offset = 0
    solid.use_even_offset = True
    bpy.ops.object.modifier_apply(modifier="Solidify")

    # Rotate 90 degrees around X-axis so 2D Y (height) becomes 3D Z (upright)
    obj.rotation_euler = (math.pi / 2.0, 0, 0)
    bpy.ops.object.transform_apply(rotation=True)

    # Hardened-normal bevel to maintain crisp flat surfaces
    bev = obj.modifiers.new(name="Bevel", type='BEVEL')
    bev.width = 0.002
    bev.segments = 2
    bev.limit_method = 'ANGLE'
    bev.angle_limit = math.radians(35)
    bev.harden_normals = True

    return obj

def create_rect_frame(name, outer_w, outer_h, inner_w, inner_h, thickness, center_z):
    """Creates an upright hollow 3D rectangular frame for window moldings."""
    curve_data = bpy.data.curves.new(name=f"{name}_Curve", type='CURVE')
    curve_data.dimensions = '2D'
    curve_data.fill_mode = 'BOTH'

    # Outer rectangle
    ow, oh = outer_w / 2.0, outer_h / 2.0
    spline_out = curve_data.splines.new(type='POLY')
    o_pts = [(-ow, center_z - oh, 0.0), (ow, center_z - oh, 0.0), (ow, center_z + oh, 0.0), (-ow, center_z + oh, 0.0)]
    spline_out.points.add(len(o_pts) - 1)
    for i, pt in enumerate(o_pts):
        spline_out.points[i].co = (pt[0], pt[1], pt[2], 1.0)
    spline_out.use_cyclic_u = True

    # Inner rectangle
    iw, ih = inner_w / 2.0, inner_h / 2.0
    spline_in = curve_data.splines.new(type='POLY')
    i_pts = [(-iw, center_z - ih, 0.0), (iw, center_z - ih, 0.0), (iw, center_z + ih, 0.0), (-iw, center_z + ih, 0.0)]
    spline_in.points.add(len(i_pts) - 1)
    for i, pt in enumerate(i_pts):
        spline_in.points[i].co = (pt[0], pt[1], pt[2], 1.0)
    spline_in.use_cyclic_u = True

    obj = bpy.data.objects.new(name, curve_data)
    bpy.context.collection.objects.link(obj)

    bpy.ops.object.select_all(action='DESELECT')
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    bpy.ops.object.convert(target='MESH')

    solid = obj.modifiers.new(name="Solidify", type='SOLIDIFY')
    solid.thickness = thickness
    solid.offset = 0
    solid.use_even_offset = True
    bpy.ops.object.modifier_apply(modifier="Solidify")

    # Rotate 90 degrees around X-axis upright into 3D space
    obj.rotation_euler = (math.pi / 2.0, 0, 0)
    bpy.ops.object.transform_apply(rotation=True)

    bev = obj.modifiers.new(name="Bevel", type='BEVEL')
    bev.width = 0.0015
    bev.segments = 2
    bev.harden_normals = True

    return obj

def create_arched_door_leaf(mat_navy):
    """Creates the dark navy arched door leaf with upper inset rectangular lite."""
    door_w = 0.90
    door_h = 2.10
    door_d = 0.045

    lite_w = 0.36
    lite_h = 0.54
    lite_z = 1.34  # Upper-center position

    door = create_arched_mesh(
        name="DoorLeaf",
        outer_w=door_w,
        outer_h=door_h,
        thickness=door_d,
        rect_hole=(lite_w, lite_h, lite_z),
        segments=64
    )
    door.data.materials.append(mat_navy)

    return door, lite_w, lite_h, lite_z, door_d

def create_lite_components(lite_w, lite_h, lite_z, door_d, mat_navy, mat_glass, mat_brass):
    """Creates architectural glass pane, perimeter moldings, and satin brass accent bead."""
    objs = []

    # Glass Pane inside rectangular lite opening
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0, 0, lite_z))
    glass = bpy.context.active_object
    glass.name = "Lite_Glass"
    glass.scale = (lite_w - 0.002, 0.008, lite_h - 0.002)
    bpy.ops.object.transform_apply(scale=True)
    glass.data.materials.append(mat_glass)
    objs.append(glass)

    # Perimeter Molding Frames (Front & Back)
    molding_w = 0.024
    molding_d = 0.012

    for side in [1, -1]:
        y_pos = side * (door_d / 2.0 + molding_d / 2.0 - 0.001)
        molding = create_rect_frame(
            name=f"Lite_Molding_{'Front' if side > 0 else 'Back'}",
            outer_w=lite_w + molding_w * 2.0,
            outer_h=lite_h + molding_w * 2.0,
            inner_w=lite_w,
            inner_h=lite_h,
            thickness=molding_d,
            center_z=lite_z
        )
        molding.location.y = y_pos
        molding.data.materials.append(mat_navy)
        objs.append(molding)

    # Brass Accent Trim Bead around the inner lite glass edge
    brass_trim = create_rect_frame(
        name="Lite_BrassTrim",
        outer_w=lite_w + 0.004,
        outer_h=lite_h + 0.004,
        inner_w=lite_w - 0.004,
        inner_h=lite_h - 0.004,
        thickness=0.010,
        center_z=lite_z
    )
    brass_trim.location.y = 0.0
    brass_trim.data.materials.append(mat_brass)
    objs.append(brass_trim)

    return objs

def create_arched_outer_frame(mat_navy, mat_stone):
    """Creates the arched door jamb frame, front arch casing, and stone sill threshold."""
    door_w = 0.90
    door_h = 2.10
    clearance = 0.004

    jamb_thick = 0.035
    jamb_depth = 0.110

    in_w = door_w + clearance * 2.0
    in_h = door_h + clearance
    out_w = in_w + jamb_thick * 2.0
    out_h = in_h + jamb_thick

    # Hollow Arched Door Jamb
    jamb = create_arched_mesh(
        name="Door_Jamb",
        outer_w=out_w,
        outer_h=out_h,
        thickness=jamb_depth,
        inner_arch=(in_w, in_h),
        segments=64
    )
    jamb.data.materials.append(mat_navy)

    # Arched Front Trim Casing
    casing_w = 0.065
    casing_d = 0.025
    c_out_w = in_w + casing_w * 2.0
    c_out_h = in_h + casing_w

    casing = create_arched_mesh(
        name="Door_Casing",
        outer_w=c_out_w,
        outer_h=c_out_h,
        thickness=casing_d,
        inner_arch=(in_w, in_h),
        segments=64
    )
    casing.location.y = jamb_depth / 2.0 + casing_d / 2.0
    casing.data.materials.append(mat_navy)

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
    bev_sill.harden_normals = True
    sill.data.materials.append(mat_stone)

    return [jamb, casing, sill]

def create_hardware(mat_brass, door_d):
    """Creates brass escutcheon plates, architectural lever handles, lock cylinders, and hinges."""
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
        bev.harden_normals = True
        plate.data.materials.append(mat_brass)
        objs.append(plate)

        # Handle Collar Mount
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
        lever_x = handle_x - 0.055  # Extends horizontally toward center
        bpy.ops.mesh.primitive_cube_add(size=1.0, location=(lever_x, lever_y, handle_z + 0.035))
        lever = bpy.context.active_object
        lever.scale = (0.12, 0.012, 0.018)
        bpy.ops.object.transform_apply(scale=True)

        bev_l = lever.modifiers.new(name="Bevel", type='BEVEL')
        bev_l.width = 0.002
        bev_l.segments = 2
        bev_l.harden_normals = True
        lever.data.materials.append(mat_brass)
        objs.append(lever)

        # Lock Cylinder / Keyhole Insert
        lock_y = side * (front_y + plate_d / 2.0 + 0.001)
        bpy.ops.mesh.primitive_cylinder_add(
            radius=0.006, depth=plate_d * 1.5, location=(handle_x, lock_y, handle_z - 0.045)
        )
        lock = bpy.context.active_object
        lock.rotation_euler = (math.pi / 2.0, 0, 0)
        bpy.ops.object.transform_apply(rotation=True)
        lock.data.materials.append(mat_brass)
        objs.append(lock)

    # Barrel Hinges (3 on left side of frame)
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

    # Materials setup
    mat_navy, mat_brass, mat_glass, mat_stone = create_materials()

    # Construct primary door components
    door_leaf, lite_w, lite_h, lite_z, door_d = create_arched_door_leaf(mat_navy)
    lite_objs = create_lite_components(lite_w, lite_h, lite_z, door_d, mat_navy, mat_glass, mat_brass)
    frame_objs = create_arched_outer_frame(mat_navy, mat_stone)
    hardware_objs = create_hardware(mat_brass, door_d)

    all_objects = [door_leaf] + lite_objs + frame_objs + hardware_objs

    # Root assembly empty
    bpy.ops.object.empty_add(type='PLAIN_AXES', location=(0, 0, 0))
    root_parent = bpy.context.active_object
    root_parent.name = "DarkNavy_ArchedDoor_Assembly"

    # Parent all components to root and enable smooth shading with auto-normal preservation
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