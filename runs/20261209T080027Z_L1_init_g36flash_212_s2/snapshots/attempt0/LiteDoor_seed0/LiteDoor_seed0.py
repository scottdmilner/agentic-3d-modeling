import bpy
import bmesh
import math
from mathutils import Vector, Matrix

def clear_scene():
    """Clear default scene objects."""
    bpy.ops.object.select_all(action='SELECT')
    bpy.ops.object.delete(use_global=False)

def create_materials():
    """Create materials for dark navy door, brass hardware, glass, and sill."""
    # Dark Navy Material
    mat_navy = bpy.data.materials.new(name="DarkNavy_Satin")
    mat_navy.use_nodes = True
    nodes = mat_navy.node_tree.nodes
    bsdf = nodes.get("Principled BSDF")
    if bsdf:
        # Dark navy blue color hex approx #0A1128 -> Linear sRGB (0.005, 0.015, 0.06)
        bsdf.inputs['Base Color'].default_value = (0.008, 0.022, 0.075, 1.0)
        bsdf.inputs['Roughness'].default_value = 0.3
        if 'Specular IOR Level' in bsdf.inputs:
            bsdf.inputs['Specular IOR Level'].default_value = 0.5

    # Satin Brass Material (Hardware)
    mat_brass = bpy.data.materials.new(name="Satin_Brass")
    mat_brass.use_nodes = True
    nodes = mat_brass.node_tree.nodes
    bsdf = nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs['Base Color'].default_value = (0.85, 0.65, 0.25, 1.0)
        bsdf.inputs['Metallic'].default_value = 0.95
        bsdf.inputs['Roughness'].default_value = 0.25

    # Architectural Glass Material
    mat_glass = bpy.data.materials.new(name="Door_Glass")
    mat_glass.use_nodes = True
    nodes = mat_glass.node_tree.nodes
    bsdf = nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs['Base Color'].default_value = (0.95, 0.98, 1.0, 1.0)
        bsdf.inputs['Roughness'].default_value = 0.05
        if 'Transmission Weight' in bsdf.inputs:
            bsdf.inputs['Transmission Weight'].default_value = 0.9
        elif 'Transmission' in bsdf.inputs:
            bsdf.inputs['Transmission'].default_value = 0.9
        if 'IOR' in bsdf.inputs:
            bsdf.inputs['IOR'].default_value = 1.52

    # Stone Sill Material
    mat_stone = bpy.data.materials.new(name="Dark_Stone")
    mat_stone.use_nodes = True
    nodes = mat_stone.node_tree.nodes
    bsdf = nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs['Base Color'].default_value = (0.05, 0.05, 0.06, 1.0)
        bsdf.inputs['Roughness'].default_value = 0.6

    return mat_navy, mat_brass, mat_glass, mat_stone

def build_arched_profile(width, spring_height, arch_radius, segments=32):
    """Generates 2D profile points for an arched top shape in the X-Z plane."""
    points = []
    # Bottom right to top right spring line
    points.append((width / 2.0, 0.0))
    points.append((width / 2.0, spring_height))
    
    # Arch semi-circle (right to left)
    half_w = width / 2.0
    for i in range(1, segments):
        angle = (i / segments) * math.pi
        x = half_w * math.cos(angle)
        z = spring_height + arch_radius * math.sin(angle)
        points.append((x, z))
        
    # Top left spring line to bottom left
    points.append((-width / 2.0, spring_height))
    points.append((-width / 2.0, 0.0))
    return points

def create_arched_door_leaf(mat_navy):
    """Creates the main dark navy arched door leaf with inset rectangular lite opening."""
    door_w = 0.90
    door_h = 2.10
    door_d = 0.045
    spring_h = door_h - (door_w / 2.0)
    arch_r = door_w / 2.0

    # 1. Base Arched Solid Mesh
    mesh = bpy.data.meshes.new("DoorLeaf_Mesh")
    obj = bpy.data.objects.new("DoorLeaf", mesh)
    bpy.context.collection.objects.link(obj)

    bm = bmesh.new()
    profile_pts = build_arched_profile(door_w, spring_h, arch_r, segments=32)

    # Front face vertices (y = door_d/2)
    front_verts = [bm.verts.new((pt[0], door_d / 2.0, pt[1])) for pt in profile_pts]
    # Back face vertices (y = -door_d/2)
    back_verts = [bm.verts.new((pt[0], -door_d / 2.0, pt[1])) for pt in profile_pts]

    front_face = bm.faces.new(front_verts)
    back_face = bm.faces.new(reversed(back_verts))

    # Connect side faces
    n = len(profile_pts)
    for i in range(n):
        i_next = (i + 1) % n
        bm.faces.new([front_verts[i], front_verts[i_next], back_verts[i_next], back_verts[i]])

    bm.to_mesh(mesh)
    bm.free()

    # 2. Cutout for Upper Rectangular Lite
    lite_w = 0.36
    lite_h = 0.52
    lite_z = 1.32  # Positioned in upper-center

    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0, 0, lite_z))
    cutter = bpy.context.active_object
    cutter.name = "Lite_Cutter"
    cutter.scale = (lite_w, door_d * 3.0, lite_h)

    # Boolean Subtract Lite Opening
    bool_mod = obj.modifiers.new(name="LiteCutout", type='BOOLEAN')
    bool_mod.operation = 'DIFFERENCE'
    bool_mod.object = cutter
    
    bpy.context.view_layer.objects.active = obj
    bpy.ops.object.modifier_apply(modifier="LiteCutout")
    bpy.data.objects.remove(cutter, do_unlink=True)

    # 3. Create Recessed Panel Insets on Lower Door Face for Architectural Realism
    panel_w = 0.46
    panel_h = 0.65
    panel_z = 0.48
    panel_depth = 0.008

    # Create shallow cutters for front & back panel recesses
    for side in [1, -1]:
        bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0, side * (door_d / 2.0), panel_z))
        p_cutter = bpy.context.active_object
        p_cutter.scale = (panel_w, panel_depth * 2, panel_h)
        
        b_mod = obj.modifiers.new(name=f"PanelCut_{side}", type='BOOLEAN')
        b_mod.operation = 'DIFFERENCE'
        b_mod.object = p_cutter
        bpy.context.view_layer.objects.active = obj
        bpy.ops.object.modifier_apply(modifier=f"PanelCut_{side}")
        bpy.data.objects.remove(p_cutter, do_unlink=True)

    # Bevel Modifier for clean crisp edges
    bevel = obj.modifiers.new(name="Bevel", type='BEVEL')
    bevel.width = 0.0025
    bevel.segments = 3
    bevel.limit_method = 'ANGLE'
    bevel.angle_limit = math.radians(35)

    obj.data.materials.append(mat_navy)
    return obj, lite_w, lite_h, lite_z

def create_lite_frame_and_glass(lite_w, lite_h, lite_z, door_d, mat_navy, mat_glass, mat_brass):
    """Creates the inset window frame molding, glass pane, and subtle perimeter brass trim."""
    frame_group = []

    # Glass Pane
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0, 0, lite_z))
    glass = bpy.context.active_object
    glass.name = "Lite_Glass"
    glass.scale = (lite_w - 0.002, 0.008, lite_h - 0.002)
    glass.data.materials.append(mat_glass)
    frame_group.append(glass)

    # Inset Molding Frame (Front and Back)
    molding_thick = 0.018
    molding_depth = 0.015

    for side in [1, -1]:
        # Create outer box
        bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0, side * (door_d / 2.0 - molding_depth / 2.0 + 0.002), lite_z))
        outer = bpy.context.active_object
        outer.scale = (lite_w + molding_thick * 2, molding_depth, lite_h + molding_thick * 2)

        # Create inner box cutter
        bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0, side * (door_d / 2.0 - molding_depth / 2.0 + 0.002), lite_z))
        inner = bpy.context.active_object
        inner.scale = (lite_w, molding_depth * 2, lite_h)

        # Boolean difference for frame loop
        b_mod = outer.modifiers.new(name="FrameHole", type='BOOLEAN')
        b_mod.operation = 'DIFFERENCE'
        b_mod.object = inner
        bpy.context.view_layer.objects.active = outer
        bpy.ops.object.modifier_apply(modifier="FrameHole")
        bpy.data.objects.remove(inner, do_unlink=True)

        # Bevel molding edges
        bev = outer.modifiers.new(name="Bevel", type='BEVEL')
        bev.width = 0.002
        bev.segments = 2

        outer.name = f"Lite_Molding_{'Front' if side > 0 else 'Back'}"
        outer.data.materials.append(mat_navy)
        frame_group.append(outer)

    # Brass stop bead / accent trim along interior lite edge
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0, 0, lite_z))
    bead_outer = bpy.context.active_object
    bead_outer.scale = (lite_w + 0.004, 0.012, lite_h + 0.004)

    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0, 0, lite_z))
    bead_inner = bpy.context.active_object
    bead_inner.scale = (lite_w - 0.004, 0.02, lite_h - 0.004)

    b_mod = bead_outer.modifiers.new(name="BeadHole", type='BOOLEAN')
    b_mod.operation = 'DIFFERENCE'
    b_mod.object = bead_inner
    bpy.context.view_layer.objects.active = bead_outer
    bpy.ops.object.modifier_apply(modifier="BeadHole")
    bpy.data.objects.remove(bead_inner, do_unlink=True)

    bead_outer.name = "Lite_BrassTrim"
    bead_outer.data.materials.append(mat_brass)
    frame_group.append(bead_outer)

    return frame_group

def create_arched_outer_frame(mat_navy, mat_stone):
    """Creates the matching arched door jamb, exterior stepped casing (trim), and threshold sill."""
    door_w = 0.90
    door_h = 2.10
    door_d = 0.045
    clearance = 0.006

    frame_w = door_w + (clearance * 2.0)
    frame_h = door_h + clearance
    spring_h = frame_h - (frame_w / 2.0)
    arch_r = frame_w / 2.0

    jamb_depth = 0.11
    trim_width = 0.075
    trim_depth = 0.030

    # 1. Main Jamb Surround
    mesh = bpy.data.meshes.new("Jamb_Mesh")
    jamb_obj = bpy.data.objects.new("Door_Jamb", mesh)
    bpy.context.collection.objects.link(jamb_obj)

    bm = bmesh.new()
    # Inner profile points
    inner_pts = build_arched_profile(frame_w, spring_h, arch_r, segments=32)
    # Outer profile points (thicker)
    outer_pts = build_arched_profile(frame_w + 0.04*2, spring_h, arch_r + 0.04, segments=32)

    n = len(inner_pts)
    in_verts = [bm.verts.new((pt[0], 0, pt[1])) for pt in inner_pts]
    out_verts = [bm.verts.new((pt[0], 0, pt[1])) for pt in outer_pts]

    # Connect front face strip
    for i in range(n - 1):
        bm.faces.new([in_verts[i], in_verts[i+1], out_verts[i+1], out_verts[i]])

    # Extrude back along Y
    extrude_res = bmesh.ops.extrude_face_region(bm, faces=bm.faces)
    extruded_verts = [v for v in extrude_res['geom'] if isinstance(v, bmesh.types.BMVert)]
    bmesh.ops.translate(bm, vec=(0, -jamb_depth, 0), verts=extruded_verts)

    bm.to_mesh(mesh)
    bm.free()

    # Offset jamb to fit door
    jamb_obj.location.y = jamb_depth / 2.0 - 0.01
    jamb_obj.data.materials.append(mat_navy)

    # 2. Outer Stepped Arch Casing / Trim (Front Casing)
    casing_mesh = bpy.data.meshes.new("Casing_Mesh")
    casing_obj = bpy.data.objects.new("Door_Casing", casing_mesh)
    bpy.context.collection.objects.link(casing_obj)

    bm = bmesh.new()
    c_in_pts = build_arched_profile(frame_w, spring_h, arch_r, segments=32)
    c_out_pts = build_arched_profile(frame_w + trim_width*2, spring_h, arch_r + trim_width, segments=32)

    in_v = [bm.verts.new((pt[0], door_d / 2.0 + clearance, pt[1])) for pt in c_in_pts]
    out_v = [bm.verts.new((pt[0], door_d / 2.0 + clearance, pt[1])) for pt in c_out_pts]

    for i in range(len(c_in_pts) - 1):
        bm.faces.new([in_v[i], in_v[i+1], out_v[i+1], out_v[i]])

    ext_res = bmesh.ops.extrude_face_region(bm, faces=bm.faces)
    ext_v = [v for v in ext_res['geom'] if isinstance(v, bmesh.types.BMVert)]
    bmesh.ops.translate(bm, vec=(0, trim_depth, 0), verts=ext_v)

    bm.to_mesh(casing_mesh)
    bm.free()

    bev_casing = casing_obj.modifiers.new(name="Bevel", type='BEVEL')
    bev_casing.width = 0.004
    bev_casing.segments = 3
    casing_obj.data.materials.append(mat_navy)

    # 3. Threshold Sill at Bottom
    sill_w = frame_w + trim_width * 2 + 0.06
    sill_h = 0.035
    sill_d = jamb_depth + trim_depth + 0.04

    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0, 0.01, -sill_h / 2.0))
    sill = bpy.context.active_object
    sill.name = "Door_Sill"
    sill.scale = (sill_w, sill_d, sill_h)
    
    bev_sill = sill.modifiers.new(name="Bevel", type='BEVEL')
    bev_sill.width = 0.003
    bev_sill.segments = 2
    sill.data.materials.append(mat_stone)

    return [jamb_obj, casing_obj, sill]

def create_hardware(mat_brass):
    """Creates detailed hardware: lever handle, backplate, keyhole, and hinges."""
    hardware_objs = []
    
    # Coordinates for handle on right side of door
    handle_x = 0.36
    handle_z = 0.96
    door_d = 0.045
    front_y = door_d / 2.0

    # 1. Escutcheon Backplate (Front & Back)
    plate_w = 0.045
    plate_h = 0.22
    plate_d = 0.006

    for side in [1, -1]:
        plate_y = side * (front_y + plate_d / 2.0)
        bpy.ops.mesh.primitive_cube_add(size=1.0, location=(handle_x, plate_y, handle_z))
        plate = bpy.context.active_object
        plate.name = f"EscutcheonPlate_{'Front' if side > 0 else 'Back'}"
        plate.scale = (plate_w, plate_d, plate_h)

        bev = plate.modifiers.new(name="Bevel", type='BEVEL')
        bev.width = 0.002
        bev.segments = 2
        plate.data.materials.append(mat_brass)
        hardware_objs.append(plate)

        # Lever Shaft Collar
        collar_y = side * (front_y + plate_d + 0.008)
        bpy.ops.mesh.primitive_cylinder_add(
            radius=0.012, depth=0.016, location=(handle_x, collar_y, handle_z + 0.035)
        )
        collar = bpy.context.active_object
        collar.rotation_euler = (math.radians(90), 0, 0)
        collar.data.materials.append(mat_brass)
        hardware_objs.append(collar)

        # Sleek Architectural Lever Handle
        handle_stem_y = side * (front_y + plate_d + 0.026)
        bpy.ops.mesh.primitive_cylinder_add(
            radius=0.007, depth=0.028, location=(handle_x, handle_stem_y, handle_z + 0.035)
        )
        stem = bpy.context.active_object
        stem.rotation_euler = (math.radians(90), 0, 0)
        stem.data.materials.append(mat_brass)
        hardware_objs.append(stem)

        # Horizontal Lever Bar (pointing towards interior center)
        lever_y = side * (front_y + plate_d + 0.038)
        lever_x = handle_x - 0.055
        bpy.ops.mesh.primitive_cube_add(size=1.0, location=(lever_x, lever_y, handle_z + 0.035))
        lever = bpy.context.active_object
        lever.scale = (0.12, 0.012, 0.018)
        
        bev_lev = lever.modifiers.new(name="Bevel", type='BEVEL')
        bev_lev.width = 0.003
        bev_lev.segments = 3
        lever.data.materials.append(mat_brass)
        hardware_objs.append(lever)

        # Keyhole Notch / Cylinder Lock
        bpy.ops.mesh.primitive_cylinder_add(
            radius=0.006, depth=plate_d * 1.5, location=(handle_x, plate_y, handle_z - 0.045)
        )
        lock = bpy.context.active_object
        lock.rotation_euler = (math.radians(90), 0, 0)
        lock.data.materials.append(mat_brass)
        hardware_objs.append(lock)

    # 2. Barrel Hinges (Left Side, 3 hinges)
    hinge_x = -0.451
    hinge_z_coords = [0.35, 1.05, 1.75]
    
    for z_pos in hinge_z_coords:
        bpy.ops.mesh.primitive_cylinder_add(
            radius=0.009, depth=0.09, location=(hinge_x, 0, z_pos)
        )
        hinge = bpy.context.active_object
        hinge.name = f"DoorHinge_{z_pos}"
        
        # End caps for hinges
        bev_h = hinge.modifiers.new(name="Bevel", type='BEVEL')
        bev_h.width = 0.0015
        bev_h.segments = 2

        hinge.data.materials.append(mat_brass)
        hardware_objs.append(hinge)

    return hardware_objs

def assemble_and_organize():
    """Builds all components and joins them into a unified hierarchy centered at origin."""
    clear_scene()

    # Materials
    mat_navy, mat_brass, mat_glass, mat_stone = create_materials()

    # Main Assemblies
    door_leaf, lite_w, lite_h, lite_z = create_arched_door_leaf(mat_navy)
    lite_components = create_lite_frame_and_glass(lite_w, lite_h, lite_z, 0.045, mat_navy, mat_glass, mat_brass)
    frame_components = create_arched_outer_frame(mat_navy, mat_stone)
    hardware_components = create_hardware(mat_brass)

    # Grouping under a root empty for clean structure
    bpy.ops.object.empty_add(type='PLAIN_AXES', location=(0, 0, 0))
    root_parent = bpy.context.active_object
    root_parent.name = "DarkNavy_ArchedDoor_Assembly"

    all_objects = [door_leaf] + lite_components + frame_components + hardware_components

    for obj in all_objects:
        obj.parent = root_parent

    # Smooth shading setup for all meshes
    for obj in all_objects:
        if obj.type == 'MESH':
            # Enable smooth shading on faces
            for poly in obj.data.polygons:
                poly.use_smooth = True
            obj.data.update()

    # Select root assembly
    root_parent.select_set(True)
    bpy.context.view_layer.objects.active = root_parent

if __name__ == "__main__":
    assemble_and_organize()
