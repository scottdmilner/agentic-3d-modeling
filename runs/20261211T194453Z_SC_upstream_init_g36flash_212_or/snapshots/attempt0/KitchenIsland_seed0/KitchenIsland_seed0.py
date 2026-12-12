import bpy
import bmesh
import math
from mathutils import Vector, Euler

def clear_scene():
    bpy.ops.wm.select_all(action='SELECT')
    bpy.ops.object.delete(use_global=False)
    for block in bpy.data.meshes:
        bpy.data.meshes.remove(block)
    for block in bpy.data.materials:
        bpy.data.materials.remove(block)

def create_material(name, color, roughness=0.3, metallic=0.0):
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs["Base Color"].default_value = color
        bsdf.inputs["Roughness"].default_value = roughness
        bsdf.inputs["Metallic"].default_value = metallic
    return mat

def add_bevel_modifier(obj, width=0.003, segments=2):
    mod = obj.modifiers.new(name="Bevel", type='BEVEL')
    mod.width = width
    mod.segments = segments
    mod.limit_method = 'ANGLE'
    mod.angle_limit = math.radians(30)
    return mod

def set_smooth(obj):
    if obj.data and hasattr(obj.data, "polygons"):
        for poly in obj.data.polygons:
            poly.use_smooth = True

def create_shaker_panel(name, width, height, thickness=0.02, frame_w=0.05, inset_d=0.008, mat=None):
    mesh = bpy.data.meshes.new(name + "_mesh")
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)

    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    bmesh.ops.scale(bm, vec=(width, thickness, height), verts=bm.verts)

    bm.faces.ensure_lookup_table()
    front_face = max(bm.faces, key=lambda f: f.calc_center_median().y)

    res = bmesh.ops.inset_individual(bm, faces=[front_face], thickness=frame_w, depth=0)
    if res['faces']:
        inset_face = res['faces'][0]
        bmesh.ops.translate(bm, vec=(0, -inset_d, 0), verts=inset_face.verts)

    bm.to_mesh(mesh)
    bm.free()

    if mat:
        obj.data.materials.append(mat)

    add_bevel_modifier(obj, width=0.002, segments=2)
    set_smooth(obj)
    return obj

def create_bar_handle(name, length=0.14, radius=0.006, standoff_len=0.025, mat=None):
    mesh = bpy.data.meshes.new(name + "_mesh")
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)

    bm = bmesh.new()
    
    # Main bar (oriented horizontally by default)
    bar = bmesh.ops.create_cone(
        bm, cap_ends=True, cap_subdiv=16,
        radius1=radius, radius2=radius, depth=length,
        matrix=Euler((0, math.pi/2, 0)).to_matrix().to_4x4()
    )
    
    # Standoffs connecting handle to door
    st1 = bmesh.ops.create_cone(
        bm, cap_ends=True, cap_subdiv=12,
        radius1=radius*0.7, radius2=radius*0.7, depth=standoff_len,
        matrix=Euler((math.pi/2, 0, 0)).to_matrix().to_4x4()
    )
    bmesh.ops.translate(bm, vec=(-length*0.3, -standoff_len/2, 0), verts=st1['verts'])

    st2 = bmesh.ops.create_cone(
        bm, cap_ends=True, cap_subdiv=12,
        radius1=radius*0.7, radius2=radius*0.7, depth=standoff_len,
        matrix=Euler((math.pi/2, 0, 0)).to_matrix().to_4x4()
    )
    bmesh.ops.translate(bm, vec=(length*0.3, -standoff_len/2, 0), verts=st2['verts'])

    bm.to_mesh(mesh)
    bm.free()

    if mat:
        obj.data.materials.append(mat)

    add_bevel_modifier(obj, width=0.001, segments=2)
    set_smooth(obj)
    return obj

def build_kitchen_island():
    clear_scene()

    # Materials for distinct tones and surface realism
    mat_countertop = create_material("Countertop_Quartz", (0.92, 0.91, 0.89, 1.0), roughness=0.12)
    mat_carcass = create_material("Cabinet_Carcass", (0.15, 0.17, 0.20, 1.0), roughness=0.4)
    mat_toe_kick = create_material("Toe_Kick", (0.08, 0.09, 0.10, 1.0), roughness=0.6)
    mat_brass = create_material("Hardware_Brass", (0.85, 0.68, 0.32, 1.0), roughness=0.25, metallic=0.9)
    mat_sink = create_material("Sink_Steel", (0.75, 0.76, 0.78, 1.0), roughness=0.2, metallic=0.9)

    # Varying tones for front cabinet sections
    mat_tone_navy = create_material("Section_Navy", (0.12, 0.16, 0.22, 1.0), roughness=0.35)
    mat_tone_wood = create_material("Section_WarmWood", (0.42, 0.26, 0.15, 1.0), roughness=0.45)
    mat_tone_sage = create_material("Section_Sage", (0.32, 0.38, 0.33, 1.0), roughness=0.38)
    mat_tone_cream = create_material("Section_Cream", (0.82, 0.80, 0.75, 1.0), roughness=0.35)

    island_group = bpy.data.objects.new("Kitchen_Island", None)
    bpy.context.collection.objects.link(island_group)

    # Main Dimensions
    island_length = 2.40  # X
    island_depth = 0.92   # Y
    cabinet_height = 0.76 # Z (from 0.10 to 0.86)
    toe_kick_h = 0.10

    # 1. Toe Kick Base
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0, 0, toe_kick_h / 2))
    toe_kick = bpy.context.active_object
    toe_kick.name = "Toe_Kick"
    toe_kick.scale = (island_length - 0.12, island_depth - 0.12, toe_kick_h)
    toe_kick.parent = island_group
    toe_kick.data.materials.append(mat_toe_kick)
    add_bevel_modifier(toe_kick, width=0.003)

    # 2. Cabinet Main Body Carcass
    body_z_center = toe_kick_h + (cabinet_height / 2)
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0, 0, body_z_center))
    carcass = bpy.context.active_object
    carcass.name = "Cabinet_Body"
    carcass.scale = (island_length, island_depth, cabinet_height)
    carcass.parent = island_group
    carcass.data.materials.append(mat_carcass)
    add_bevel_modifier(carcass, width=0.003)

    # Side Decorative End Panels
    for side_x in [-island_length/2 - 0.005, island_length/2 + 0.005]:
        end_panel = create_shaker_panel(
            "End_Panel", width=island_depth - 0.04, height=cabinet_height - 0.02,
            thickness=0.015, frame_w=0.06, mat=mat_carcass
        )
        end_panel.rotation_euler = (0, 0, math.radians(90 if side_x > 0 else -90))
        end_panel.location = (side_x, 0, body_z_center)
        end_panel.parent = island_group

    # 3. Front Cabinets / Drawers (4 Distinct Sections with Varying Tones)
    num_bays = 4
    bay_width = (island_length - 0.08) / num_bays
    start_x = -island_length / 2 + 0.04 + bay_width / 2
    front_y = -island_depth / 2 - 0.01

    # Tone mapping for the 4 bays
    bay_materials = [mat_tone_navy, mat_tone_wood, mat_tone_sage, mat_tone_cream]

    for i in range(num_bays):
        bay_x = start_x + i * bay_width
        bay_mat = bay_materials[i]

        if i == 0:
            # Bay 0: 3 Drawers (Navy tone)
            drawer_heights = [0.18, 0.25, 0.25]
            z_curr = toe_kick_h + 0.02
            for d_idx, dh in enumerate(drawer_heights):
                z_pos = z_curr + dh / 2
                panel = create_shaker_panel(
                    f"Bay0_Drawer_{d_idx}", width=bay_width - 0.015, height=dh - 0.01,
                    thickness=0.02, frame_w=0.04, mat=bay_mat
                )
                panel.location = (bay_x, front_y, z_pos)
                panel.parent = island_group

                # Handle
                handle = create_bar_handle(f"Bay0_Handle_{d_idx}", length=0.16, mat=mat_brass)
                handle.location = (bay_x, front_y - 0.025, z_pos)
                handle.parent = island_group
                z_curr += dh + 0.01

        elif i == 1:
            # Bay 1: Double Cabinet Doors (Warm Wood tone)
            door_w = (bay_width - 0.02) / 2
            door_h = cabinet_height - 0.03
            z_pos = toe_kick_h + cabinet_height / 2

            for d_side in [-1, 1]:
                dx = bay_x + d_side * (door_w / 2 + 0.003)
                panel = create_shaker_panel(
                    f"Bay1_Door_{'L' if d_side < 0 else 'R'}", width=door_w - 0.005,
                    height=door_h, thickness=0.02, frame_w=0.05, mat=bay_mat
                )
                panel.location = (dx, front_y, z_pos)
                panel.parent = island_group

                # Vertical Handles mounted near top center gap
                handle = create_bar_handle(f"Bay1_Handle_{d_side}", length=0.14, mat=mat_brass)
                handle.rotation_euler = (0, 0, math.radians(90))
                handle.location = (dx - d_side * (door_w * 0.3), front_y - 0.025, z_pos + door_h * 0.3)
                handle.parent = island_group

        elif i == 2:
            # Bay 2: 2 Deep Pull-out Drawers (Sage Green tone)
            drawer_h = (cabinet_height - 0.04) / 2
            z_positions = [toe_kick_h + 0.02 + drawer_h / 2, toe_kick_h + 0.03 + drawer_h * 1.5]

            for d_idx, z_pos in enumerate(z_positions):
                panel = create_shaker_panel(
                    f"Bay2_DeepDrawer_{d_idx}", width=bay_width - 0.015, height=drawer_h - 0.01,
                    thickness=0.02, frame_w=0.05, mat=bay_mat
                )
                panel.location = (bay_x, front_y, z_pos)
                panel.parent = island_group

                handle = create_bar_handle(f"Bay2_Handle_{d_idx}", length=0.22, mat=mat_brass)
                handle.location = (bay_x, front_y - 0.025, z_pos)
                handle.parent = island_group

        elif i == 3:
            # Bay 3: Single Large Cabinet Door (Cream tone)
            door_w = bay_width - 0.015
            door_h = cabinet_height - 0.03
            z_pos = toe_kick_h + cabinet_height / 2

            panel = create_shaker_panel(
                "Bay3_Door", width=door_w, height=door_h,
                thickness=0.02, frame_w=0.05, mat=bay_mat
            )
            panel.location = (bay_x, front_y, z_pos)
            panel.parent = island_group

            handle = create_bar_handle("Bay3_Handle", length=0.16, mat=mat_brass)
            handle.rotation_euler = (0, 0, math.radians(90))
            handle.location = (bay_x - door_w * 0.35, front_y - 0.025, z_pos + door_h * 0.25)
            handle.parent = island_group

    # 4. Back Side Decorative Wainscoting Panels
    back_y = island_depth / 2 + 0.01
    for i in range(num_bays):
        bay_x = start_x + i * bay_width
        panel = create_shaker_panel(
            f"Back_Panel_{i}", width=bay_width - 0.015, height=cabinet_height - 0.03,
            thickness=0.015, frame_w=0.05, mat=mat_carcass
        )
        panel.rotation_euler = (0, 0, math.radians(180))
        panel.location = (bay_x, back_y, toe_kick_h + cabinet_height / 2)
        panel.parent = island_group

    # 5. Countertop Slab with Bevel & Overhang
    counter_thickness = 0.04
    counter_overhang = 0.04
    counter_z = toe_kick_h + cabinet_height + counter_thickness / 2

    bpy.ops.mesh.primitive_cube_add(
        size=1.0,
        location=(0, 0, counter_z)
    )
    countertop = bpy.context.active_object
    countertop.name = "Countertop"
    countertop.scale = (
        island_length + counter_overhang * 2,
        island_depth + counter_overhang * 2,
        counter_thickness
    )
    countertop.parent = island_group
    countertop.data.materials.append(mat_countertop)
    add_bevel_modifier(countertop, width=0.005, segments=3)
    set_smooth(countertop)

    # 6. Integrated Undermount Sink & Gooseneck Faucet Detail
    sink_x, sink_y = -0.45, 0.0
    sink_z = counter_z + counter_thickness / 2

    # Sink Basin Rim Cutout detail
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(sink_x, sink_y, sink_z - 0.05))
    sink_basin = bpy.context.active_object
    sink_basin.name = "Sink_Basin"
    sink_basin.scale = (0.50, 0.38, 0.16)
    sink_basin.parent = island_group
    sink_basin.data.materials.append(mat_sink)
    add_bevel_modifier(sink_basin, width=0.01, segments=3)

    # Faucet Base
    faucet_base_z = sink_z
    bpy.ops.mesh.primitive_cylinder_add(
        radius=0.024, depth=0.03,
        location=(sink_x, sink_y + 0.23, faucet_base_z + 0.015)
    )
    faucet_base = bpy.context.active_object
    faucet_base.name = "Faucet_Base"
    faucet_base.parent = island_group
    faucet_base.data.materials.append(mat_brass)

    # Faucet Curved Spout (Bezier Curve converted to mesh for high quality)
    curve_data = bpy.data.curves.new('FaucetSpoutCurve', type='CURVE')
    curve_data.dimensions = '3D'
    curve_data.bevel_depth = 0.011
    curve_data.bevel_resolution = 8

    spline = curve_data.splines.new('BEZIER')
    spline.bezier_points.add(3)

    pts = spline.bezier_points
    pts[0].co = (sink_x, sink_y + 0.23, faucet_base_z + 0.03)
    pts[0].handle_left = (sink_x, sink_y + 0.23, faucet_base_z + 0.03)
    pts[0].handle_right = (sink_x, sink_y + 0.23, faucet_base_z + 0.20)

    pts[1].co = (sink_x, sink_y + 0.21, faucet_base_z + 0.32)
    pts[1].handle_left = (sink_x, sink_y + 0.23, faucet_base_z + 0.28)
    pts[1].handle_right = (sink_x, sink_y + 0.12, faucet_base_z + 0.35)

    pts[2].co = (sink_x, sink_y + 0.03, faucet_base_z + 0.25)
    pts[2].handle_left = (sink_x, sink_y + 0.07, faucet_base_z + 0.32)
    pts[2].handle_right = (sink_x, sink_y + 0.03, faucet_base_z + 0.20)

    pts[3].co = (sink_x, sink_y + 0.03, faucet_base_z + 0.18)
    pts[3].handle_left = (sink_x, sink_y + 0.03, faucet_base_z + 0.20)
    pts[3].handle_right = (sink_x, sink_y + 0.03, faucet_base_z + 0.18)

    spout_obj = bpy.data.objects.new('Faucet_Spout', curve_data)
    bpy.context.collection.objects.link(spout_obj)
    spout_obj.parent = island_group
    spout_obj.data.materials.append(mat_brass)

    # Faucet Lever Handle
    bpy.ops.mesh.primitive_cylinder_add(
        radius=0.005, depth=0.08,
        location=(sink_x + 0.045, sink_y + 0.23, faucet_base_z + 0.06),
        rotation=(0, math.radians(40), 0)
    )
    lever = bpy.context.active_object
    lever.name = "Faucet_Lever"
    lever.parent = island_group
    lever.data.materials.append(mat_brass)
    set_smooth(lever)

build_kitchen_island()
