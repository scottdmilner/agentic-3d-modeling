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

def apply_clean_modifiers(obj, bevel_width=0.002, angle_deg=35.0):
    """Applies smooth shading, angle-limited bevel, and weighted normals for smooth curved surfaces."""
    if obj.type != 'MESH':
        return

    # Enable smooth shading on all polygons
    for poly in obj.data.polygons:
        poly.use_smooth = True

    # Crisp edge bevel
    bev = obj.modifiers.new(name="Bevel", type='BEVEL')
    bev.width = bevel_width
    bev.segments = 2
    bev.limit_method = 'ANGLE'
    bev.angle_limit = math.radians(angle_deg)

    # Weighted normal for clean shading across curved/flat transitions
    wn = obj.modifiers.new(name="WeightedNormal", type='WEIGHTED_NORMAL')
    wn.keep_sharp = True

def create_solid_arch_mesh(name, width, height, depth, segments=48):
    """
    Creates a solid 3D arched block (rectangular base + semi-circular arch top)
    using quad grid topology.
    """
    radius = width / 2.0
    z_spring = height - radius

    bm = bmesh.new()
    y_front = -depth / 2.0
    cols = segments + 1

    # Grid of vertices in XZ plane at y_front
    grid_verts = []
    for r in range(3):
        row_verts = []
        for c in range(cols):
            ang = (math.pi * c) / segments
            x = radius * math.cos(ang)
            if r == 0:
                z = 0.0
            elif r == 1:
                z = z_spring
            else:
                z = z_spring + radius * math.sin(ang)

            v = bm.verts.new((x, y_front, z))
            row_verts.append(v)
        grid_verts.append(row_verts)

    bm.verts.ensure_lookup_table()

    # Lower rectangular faces (Row 0 -> Row 1)
    for c in range(cols - 1):
        v1 = grid_verts[0][c]
        v2 = grid_verts[0][c + 1]
        v3 = grid_verts[1][c + 1]
        v4 = grid_verts[1][c]
        bm.faces.new([v1, v2, v3, v4])

    # Upper arch faces (Row 1 -> Row 2)
    for c in range(cols - 1):
        v1 = grid_verts[1][c]
        v2 = grid_verts[1][c + 1]
        v3 = grid_verts[2][c + 1]
        v4 = grid_verts[2][c]
        
        # Deduplicate adjacent identical vertices at corner edges
        face_verts = list(dict.fromkeys([v1, v2, v3, v4]))
        if len(face_verts) >= 3:
            bm.faces.new(face_verts)

    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-4)

    # Extrude 2D front faces by depth along Y to create full 3D solid
    bm.faces.ensure_lookup_table()
    faces_to_extrude = list(bm.faces)
    res = bmesh.ops.extrude_face_region(bm, geom=faces_to_extrude)
    extruded_verts = [elem for elem in res['geom'] if isinstance(elem, bmesh.types.BMVert)]

    bmesh.ops.translate(bm, vec=(0, depth, 0), verts=extruded_verts)

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.normal_update()

    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()

    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    return obj

def create_hollow_arch_mesh(name, outer_w, outer_h, inner_w, inner_h, depth, segments=48):
    """
    Creates a clean hollow 3D arched frame (jamb or casing trim) with pure quad ring topology.
    """
    r_out = outer_w / 2.0
    z_so = outer_h - r_out

    r_in = inner_w / 2.0
    z_si = inner_h - r_in

    bm = bmesh.new()
    y_front = -depth / 2.0

    def get_profile_pts(r, z_s):
        pts = [(r, 0.0)]
        for i in range(segments + 1):
            ang = (math.pi * i) / segments
            x = r * math.cos(ang)
            z = z_s + r * math.sin(ang)
            pts.append((x, z))
        pts.append((-r, 0.0))
        return pts

    outer_pts = get_profile_pts(r_out, z_so)
    inner_pts = get_profile_pts(r_in, z_si)

    outer_verts = [bm.verts.new((p[0], y_front, p[1])) for p in outer_pts]
    inner_verts = [bm.verts.new((p[0], y_front, p[1])) for p in inner_pts]

    bm.verts.ensure_lookup_table()

    # Build quad ring faces between outer and inner arch profiles
    n_pts = len(outer_pts)
    for i in range(n_pts - 1):
        v1 = outer_verts[i]
        v2 = outer_verts[i + 1]
        v3 = inner_verts[i + 1]
        v4 = inner_verts[i]
        bm.faces.new([v1, v2, v3, v4])

    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-4)

    # Extrude 2D ring faces along Y by depth
    bm.faces.ensure_lookup_table()
    faces_to_extrude = list(bm.faces)
    res = bmesh.ops.extrude_face_region(bm, geom=faces_to_extrude)
    extruded_verts = [elem for elem in res['geom'] if isinstance(elem, bmesh.types.BMVert)]

    bmesh.ops.translate(bm, vec=(0, depth, 0), verts=extruded_verts)

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.normal_update()

    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()

    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    return obj

def create_arched_door_leaf(mat_navy):
    """Creates dark navy arched door leaf featuring a single upper inset rectangular lite."""
    door_w = 0.90
    door_h = 2.10
    door_d = 0.045

    door = create_solid_arch_mesh("DoorLeaf", door_w, door_h, door_d, segments=48)

    # Inset Rectangular Lite Cutout in Upper-Center (Single panel opening)
    lite_w = 0.36
    lite_h = 0.54
    lite_z = 1.34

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

    apply_clean_modifiers(door, bevel_width=0.002, angle_deg=35.0)
    door.data.materials.append(mat_navy)
    return door, lite_w, lite_h, lite_z, door_d

def create_lite_components(lite_w, lite_h, lite_z, door_d, mat_navy, mat_glass, mat_brass):
    """Creates window glass pane, perimeter molding frames, and brass stop bead."""
    objs = []

    # Architectural Glass Pane
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0, 0, lite_z))
    glass = bpy.context.active_object
    glass.name = "Lite_Glass"
    glass.scale = (lite_w - 0.004, 0.008, lite_h - 0.004)
    bpy.ops.object.transform_apply(scale=True)
    apply_clean_modifiers(glass, bevel_width=0.001, angle_deg=40.0)
    glass.data.materials.append(mat_glass)
    objs.append(glass)

    # Perimeter Frame Moldings (Front and Back)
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

        apply_clean_modifiers(outer, bevel_width=0.0015, angle_deg=35.0)
        outer.name = f"Lite_Molding_{'Front' if side > 0 else 'Back'}"
        outer.data.materials.append(mat_navy)
        objs.append(outer)

    # Perimeter Brass Stop Bead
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

    apply_clean_modifiers(b_outer, bevel_width=0.001, angle_deg=35.0)
    b_outer.name = "Lite_BrassTrim"
    b_outer.data.materials.append(mat_brass)
    objs.append(b_outer)

    return objs

def create_arched_outer_frame(mat_navy, mat_stone):
    """Creates clean arched door jamb, front casing arch trim, and stone threshold sill."""
    door_w = 0.90
    door_h = 2.10
    door_d = 0.045
    clearance = 0.004

    in_w = door_w + clearance * 2.0
    in_h = door_h + clearance
    jamb_thick = 0.035
    jamb_depth = 0.110

    out_w = in_w + jamb_thick * 2.0
    out_h = in_h + jamb_thick

    # 1. Door Jamb Frame (Hollow Arch)
    jamb = create_hollow_arch_mesh("Door_Jamb", out_w, out_h, in_w, in_h, jamb_depth, segments=48)
    apply_clean_modifiers(jamb, bevel_width=0.002, angle_deg=35.0)
    jamb.data.materials.append(mat_navy)

    # 2. Front Arch Casing Trim (Hollow Arch)
    casing_w = 0.065
    casing_d = 0.025
    c_out_w = in_w + casing_w * 2.0
    c_out_h = in_h + casing_w

    casing = create_hollow_arch_mesh("Door_Casing", c_out_w, c_out_h, in_w, in_h, casing_d, segments=48)
    casing.location.y = door_d / 2.0 + casing_d / 2.0 + clearance
    apply_clean_modifiers(casing, bevel_width=0.002, angle_deg=35.0)
    casing.data.materials.append(mat_navy)

    # 3. Stone Threshold Sill
    sill_w = c_out_w + 0.06
    sill_h = 0.04
    sill_d = jamb_depth + casing_d + 0.04

    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0, 0.01, -sill_h / 2.0))
    sill = bpy.context.active_object
    sill.name = "Door_Sill"
    sill.scale = (sill_w, sill_d, sill_h)
    bpy.ops.object.transform_apply(scale=True)
    apply_clean_modifiers(sill, bevel_width=0.003, angle_deg=40.0)
    sill.data.materials.append(mat_stone)

    return [jamb, casing, sill]

def create_hardware(mat_brass, door_d):
    """Creates escutcheon backplates, lever handles, lock cylinders, and hinges."""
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
        apply_clean_modifiers(plate, bevel_width=0.002, angle_deg=35.0)
        plate.data.materials.append(mat_brass)
        objs.append(plate)

        # Handle Collar
        collar_y = side * (front_y + plate_d + 0.008)
        bpy.ops.mesh.primitive_cylinder_add(
            radius=0.012, depth=0.016, vertices=24, location=(handle_x, collar_y, handle_z + 0.035)
        )
        collar = bpy.context.active_object
        collar.rotation_euler = (math.pi / 2.0, 0, 0)
        bpy.ops.object.transform_apply(rotation=True)
        apply_clean_modifiers(collar, bevel_width=0.001, angle_deg=40.0)
        collar.data.materials.append(mat_brass)
        objs.append(collar)

        # Handle Shaft Stem
        stem_y = side * (front_y + plate_d + 0.024)
        bpy.ops.mesh.primitive_cylinder_add(
            radius=0.007, depth=0.024, vertices=24, location=(handle_x, stem_y, handle_z + 0.035)
        )
        stem = bpy.context.active_object
        stem.rotation_euler = (math.pi / 2.0, 0, 0)
        bpy.ops.object.transform_apply(rotation=True)
        apply_clean_modifiers(stem, bevel_width=0.001, angle_deg=40.0)
        stem.data.materials.append(mat_brass)
        objs.append(stem)

        # Architectural Lever Handle Bar
        lever_y = side * (front_y + plate_d + 0.036)
        lever_x = handle_x - 0.055
        bpy.ops.mesh.primitive_cube_add(size=1.0, location=(lever_x, lever_y, handle_z + 0.035))
        lever = bpy.context.active_object
        lever.scale = (0.12, 0.012, 0.018)
        bpy.ops.object.transform_apply(scale=True)
        apply_clean_modifiers(lever, bevel_width=0.002, angle_deg=35.0)
        lever.data.materials.append(mat_brass)
        objs.append(lever)

        # Lock Cylinder / Keyhole
        lock_y = side * (front_y + plate_d / 2.0 + 0.001)
        bpy.ops.mesh.primitive_cylinder_add(
            radius=0.006, depth=plate_d * 1.5, vertices=24, location=(handle_x, lock_y, handle_z - 0.045)
        )
        lock = bpy.context.active_object
        lock.rotation_euler = (math.pi / 2.0, 0, 0)
        bpy.ops.object.transform_apply(rotation=True)
        apply_clean_modifiers(lock, bevel_width=0.001, angle_deg=40.0)
        lock.data.materials.append(mat_brass)
        objs.append(lock)

    # Barrel Hinges (3 on left side)
    hinge_x = -0.45
    for z_pos in [0.35, 1.05, 1.75]:
        bpy.ops.mesh.primitive_cylinder_add(
            radius=0.009, depth=0.08, vertices=24, location=(hinge_x, 0, z_pos)
        )
        hinge = bpy.context.active_object
        hinge.name = f"DoorHinge_{z_pos}"
        apply_clean_modifiers(hinge, bevel_width=0.001, angle_deg=40.0)
        hinge.data.materials.append(mat_brass)
        objs.append(hinge)

    return objs

def build_arched_door_model():
    """Main routine to clear scene and construct dark navy arched door model with upper lite."""
    clear_scene()

    mat_navy, mat_brass, mat_glass, mat_stone = create_materials()

    door_leaf, lite_w, lite_h, lite_z, door_d = create_arched_door_leaf(mat_navy)
    lite_objs = create_lite_components(lite_w, lite_h, lite_z, door_d, mat_navy, mat_glass, mat_brass)
    frame_objs = create_arched_outer_frame(mat_navy, mat_stone)
    hardware_objs = create_hardware(mat_brass, door_d)

    all_objects = [door_leaf] + lite_objs + frame_objs + hardware_objs

    # Root assembly empty
    bpy.ops.object.empty_add(type='PLAIN_AXES', location=(0, 0, 0))
    root_parent = bpy.context.active_object
    root_parent.name = "DarkNavy_ArchedDoor_Assembly"

    for obj in all_objects:
        obj.parent = root_parent

    # Select root assembly
    bpy.ops.object.select_all(action='DESELECT')
    root_parent.select_set(True)
    bpy.context.view_layer.objects.active = root_parent

if __name__ == "__main__":
    build_arched_door_model()
