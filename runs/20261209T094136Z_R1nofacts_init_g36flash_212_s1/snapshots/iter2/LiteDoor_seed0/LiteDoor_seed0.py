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
        set_bsdf_prop(bsdf, 'Transmission', 0.92)
        set_bsdf_prop(bsdf, 'IOR', 1.52)

    # Dark Stone Sill Material
    mat_stone = bpy.data.materials.new(name="Dark_Stone")
    mat_stone.use_nodes = True
    bsdf = mat_stone.node_tree.nodes.get("Principled BSDF")
    if bsdf:
        set_bsdf_prop(bsdf, 'Base Color', (0.05, 0.05, 0.06, 1.0))
        set_bsdf_prop(bsdf, 'Roughness', 0.6)

    return mat_navy, mat_brass, mat_glass, mat_stone

def create_arched_solid(name, width, height, depth, segments=64):
    """Creates a clean 3D arched solid mesh using BMesh (rectangular base + semi-circular arch top)."""
    radius = width / 2.0
    spring_h = height - radius
    half_d = depth / 2.0

    bm = bmesh.new()

    # Define 2D perimeter contour (counter-clockwise)
    profile = [(-radius, 0.0), (radius, 0.0)]
    for i in range(segments + 1):
        angle = (i / segments) * math.pi
        x = radius * math.cos(angle)
        z = spring_h + radius * math.sin(angle)
        profile.append((x, z))

    # Create front (+Y) and back (-Y) vertex loops
    front_verts = [bm.verts.new((x, half_d, z)) for x, z in profile]
    back_verts = [bm.verts.new((x, -half_d, z)) for x, z in profile]

    # Front and back planar cap faces
    bm.faces.new(front_verts)
    bm.faces.new(list(reversed(back_verts)))

    # Side quad faces connecting perimeter loops
    n = len(profile)
    for i in range(n):
        next_i = (i + 1) % n
        bm.faces.new([front_verts[i], front_verts[next_i], back_verts[next_i], back_verts[i]])

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)

    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()

    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    return obj

def create_arched_door_leaf(mat_navy):
    """Creates primary dark navy arched door leaf with single upper inset rectangular lite and solid flat lower body."""
    door_w = 0.90
    door_h = 2.10
    door_d = 0.045

    door = create_arched_solid("DoorLeaf", door_w, door_h, door_d, segments=64)

    # Inset Rectangular Lite Cutout in Upper-Center
    lite_w = 0.36
    lite_h = 0.54
    lite_z = 1.34  # Upper-center positioning

    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0, 0, lite_z))
    cutter = bpy.context.active_object
    cutter.scale = (lite_w, door_d * 3.0, lite_h)
    bpy.ops.object.transform_apply(scale=True)

    mod = door.modifiers.new(name="LiteCutout", type='BOOLEAN')
    mod.operation = 'DIFFERENCE'
    mod.object = cutter

    bpy.context.view_layer.objects.active = door
    bpy.ops.object.modifier_apply(modifier="LiteCutout")
    bpy.data.objects.remove(cutter, do_unlink=True)

    # Architectural edge bevel with hardened face normals to prevent shading pinching
    bev = door.modifiers.new(name="Bevel", type='BEVEL')
    bev.width = 0.002
    bev.segments = 2
    bev.limit_method = 'ANGLE'
    bev.angle_limit = math.radians(35)
    bev.harden_normals = True

    # Weighted Normal modifier guarantees flat face normals across cutouts and arch
    wn = door.modifiers.new(name="WeightedNormal", type='WEIGHTED_NORMAL')
    wn.keep_sharp = True

    door.data.materials.append(mat_navy)
    return door, lite_w, lite_h, lite_z, door_d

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

        bev = outer.modifiers.new(name="Bevel", type='BEVEL')
        bev.width = 0.002
        bev.segments = 2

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

    b_outer.name = "Lite_BrassTrim"
    b_outer.data.materials.append(mat_brass)
    objs.append(b_outer)

    return objs

def create_arched_outer_frame(mat_navy, mat_stone):
    """Creates hollow arched door jamb, front casing arch, and stone threshold sill."""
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

    # Outer jamb solid minus inner cutter yields hollow arched frame
    outer_jamb = create_arched_solid("Jamb_Outer", out_w, out_h, out_d, segments=64)
    inner_jamb = create_arched_solid("Jamb_Inner", in_w, in_h, in_d, segments=64)

    mod = outer_jamb.modifiers.new(name="JambCut", type='BOOLEAN')
    mod.operation = 'DIFFERENCE'
    mod.object = inner_jamb

    bpy.context.view_layer.objects.active = outer_jamb
    bpy.ops.object.modifier_apply(modifier="JambCut")
    bpy.data.objects.remove(inner_jamb, do_unlink=True)

    outer_jamb.name = "Door_Jamb"
    outer_jamb.data.materials.append(mat_navy)

    bev_j = outer_jamb.modifiers.new(name="Bevel", type='BEVEL')
    bev_j.width = 0.002
    bev_j.segments = 2
    bev_j.limit_method = 'ANGLE'
    bev_j.angle_limit = math.radians(35)
    bev_j.harden_normals = True

    # Front Arch Casing Trim
    casing_w = 0.065
    casing_d = 0.025

    c_in_w = in_w
    c_in_h = in_h
    c_out_w = c_in_w + casing_w * 2.0
    c_out_h = c_in_h + casing_w

    casing_outer = create_arched_solid("Casing_Outer", c_out_w, c_out_h, casing_d, segments=64)
    casing_inner = create_arched_solid("Casing_Inner", c_in_w, c_in_h, casing_d * 3.0, segments=64)

    mod_c = casing_outer.modifiers.new(name="CasingCut", type='BOOLEAN')
    mod_c.operation = 'DIFFERENCE'
    mod_c.object = casing_inner

    bpy.context.view_layer.objects.active = casing_outer
    bpy.ops.object.modifier_apply(modifier="CasingCut")
    bpy.data.objects.remove(casing_inner, do_unlink=True)

    casing_outer.name = "Door_Casing"
    casing_outer.location.y = door_d / 2.0 + casing_d / 2.0 + clearance
    casing_outer.data.materials.append(mat_navy)

    bev_c = casing_outer.modifiers.new(name="Bevel", type='BEVEL')
    bev_c.width = 0.002
    bev_c.segments = 2
    bev_c.limit_method = 'ANGLE'
    bev_c.angle_limit = math.radians(35)
    bev_c.harden_normals = True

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
        lever_x = handle_x - 0.055  # Extends towards interior center
        bpy.ops.mesh.primitive_cube_add(size=1.0, location=(lever_x, lever_y, handle_z + 0.035))
        lever = bpy.context.active_object
        lever.scale = (0.12, 0.012, 0.018)
        bpy.ops.object.transform_apply(scale=True)

        bev_l = lever.modifiers.new(name="Bevel", type='BEVEL')
        bev_l.width = 0.002
        bev_l.segments = 2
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

    # Create materials
    mat_navy, mat_brass, mat_glass, mat_stone = create_materials()

    # Build primary components
    door_leaf, lite_w, lite_h, lite_z, door_d = create_arched_door_leaf(mat_navy)
    lite_objs = create_lite_components(lite_w, lite_h, lite_z, door_d, mat_navy, mat_glass, mat_brass)
    frame_objs = create_arched_outer_frame(mat_navy, mat_stone)
    hardware_objs = create_hardware(mat_brass, door_d)

    all_objects = [door_leaf] + lite_objs + frame_objs + hardware_objs

    # Root assembly empty
    bpy.ops.object.empty_add(type='PLAIN_AXES', location=(0, 0, 0))
    root_parent = bpy.context.active_object
    root_parent.name = "DarkNavy_ArchedDoor_Assembly"

    # Parent all parts, set smooth shading, and attach Weighted Normal modifiers
    for obj in all_objects:
        obj.parent = root_parent
        if obj.type == 'MESH':
            # Set smooth shading on mesh faces
            for poly in obj.data.polygons:
                poly.use_smooth = True

            # Add Weighted Normal modifier if not already attached to keep flat faces perfectly planar
            if not any(m.type == 'WEIGHTED_NORMAL' for m in obj.modifiers):
                wn = obj.modifiers.new(name="WeightedNormal", type='WEIGHTED_NORMAL')
                wn.keep_sharp = True

    # Select root assembly
    bpy.ops.object.select_all(action='DESELECT')
    root_parent.select_set(True)
    bpy.context.view_layer.objects.active = root_parent

if __name__ == "__main__":
    build_arched_door_model()
