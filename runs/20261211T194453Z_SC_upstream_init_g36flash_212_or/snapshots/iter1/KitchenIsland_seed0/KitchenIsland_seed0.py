import bpy
import bmesh
import math
from mathutils import Vector, Euler, Matrix

def clear_scene():
    if bpy.context.active_object and bpy.context.active_object.mode != 'OBJECT':
        bpy.ops.object.mode_set(mode='OBJECT')
    for obj in list(bpy.data.objects):
        bpy.data.objects.remove(obj, do_unlink=True)
    for mesh in list(bpy.data.meshes):
        bpy.data.meshes.remove(mesh, do_unlink=True)
    for mat in list(bpy.data.materials):
        bpy.data.materials.remove(mat, do_unlink=True)

def create_material(name, color, roughness=0.3, metallic=0.0):
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs["Base Color"].default_value = color
        bsdf.inputs["Roughness"].default_value = roughness
        bsdf.inputs["Metallic"].default_value = metallic
    return mat

def add_bevel(obj, width=0.003, segments=2):
    mod = obj.modifiers.new(name="Bevel", type='BEVEL')
    mod.width = width
    mod.segments = segments
    mod.limit_method = 'ANGLE'
    mod.angle_limit = math.radians(30)
    return mod

def mark_smooth(obj):
    if obj.data and hasattr(obj.data, "polygons"):
        for poly in obj.data.polygons:
            poly.use_smooth = True

def add_box(bm, center, size):
    ret = bmesh.ops.create_cube(bm, size=1.0)
    verts = ret['verts']
    bmesh.ops.scale(bm, vec=size, verts=verts)
    bmesh.ops.translate(bm, vec=center, verts=verts)
    return verts

def create_shaker_panel(name, width, height, thickness=0.02, frame_w=0.045, inset_d=0.008, mat=None):
    bm = bmesh.new()
    
    sw = frame_w
    rw = max(0.01, width - 2 * sw)
    rh = frame_w
    ph = max(0.01, height - 2 * rh)
    pt = max(0.004, thickness - inset_d)

    # Left stile
    add_box(bm, (-width/2 + sw/2, 0, 0), (sw, thickness, height))
    # Right stile
    add_box(bm, (width/2 - sw/2, 0, 0), (sw, thickness, height))
    # Top rail
    add_box(bm, (0, 0, height/2 - rh/2), (rw, thickness, rh))
    # Bottom rail
    add_box(bm, (0, 0, -height/2 + rh/2), (rw, thickness, rh))
    # Center recessed panel
    add_box(bm, (0, inset_d / 2, 0), (rw, pt, ph))

    mesh = bpy.data.meshes.new(name + "_mesh")
    bm.to_mesh(mesh)
    bm.free()

    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)

    if mat:
        obj.data.materials.append(mat)

    add_bevel(obj, width=0.0015, segments=2)
    mark_smooth(obj)
    return obj

def create_bar_handle(name, length=0.16, radius=0.006, standoff_len=0.025, mat=None):
    bm = bmesh.new()
    
    # Main horizontal bar along X-axis
    m_bar = Euler((0, math.pi/2, 0)).to_matrix().to_4x4()
    bar = bmesh.ops.create_cone(
        bm, cap_ends=True, segments=16,
        radius1=radius, radius2=radius, depth=length,
        matrix=m_bar
    )
    
    # Standoff legs extending back along +Y axis
    m_st = Euler((math.pi/2, 0, 0)).to_matrix().to_4x4()
    st1 = bmesh.ops.create_cone(
        bm, cap_ends=True, segments=12,
        radius1=radius*0.75, radius2=radius*0.75, depth=standoff_len,
        matrix=m_st
    )
    bmesh.ops.translate(bm, vec=(-length*0.3, standoff_len/2, 0), verts=st1['verts'])

    st2 = bmesh.ops.create_cone(
        bm, cap_ends=True, segments=12,
        radius1=radius*0.75, radius2=radius*0.75, depth=standoff_len,
        matrix=m_st
    )
    bmesh.ops.translate(bm, vec=(length*0.3, standoff_len/2, 0), verts=st2['verts'])

    mesh = bpy.data.meshes.new(name + "_mesh")
    bm.to_mesh(mesh)
    bm.free()

    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)

    if mat:
        obj.data.materials.append(mat)

    add_bevel(obj, width=0.0008, segments=2)
    mark_smooth(obj)
    return obj

def create_sink_and_faucet(parent, sink_x, sink_y, counter_z, mat_sink, mat_brass):
    # Flush undermount sink rim & basin cavity
    bm_sink = bmesh.new()
    # Outer thin lip frame flush with countertop
    add_box(bm_sink, (0, 0, 0.002), (0.56, 0.42, 0.004))
    # Interior cavity walls
    wall_t = 0.015
    add_box(bm_sink, (-0.26, 0, -0.07), (wall_t, 0.38, 0.14))
    add_box(bm_sink, (0.26, 0, -0.07), (wall_t, 0.38, 0.14))
    add_box(bm_sink, (0, -0.19, -0.07), (0.52, wall_t, 0.14))
    add_box(bm_sink, (0, 0.19, -0.07), (0.52, wall_t, 0.14))
    add_box(bm_sink, (0, 0, -0.135), (0.52, 0.38, wall_t))
    # Drain outlet
    bmesh.ops.create_cone(
        bm_sink, cap_ends=True, segments=16,
        radius1=0.04, radius2=0.04, depth=0.005,
        matrix=Matrix.Translation((0, 0, -0.125))
    )
    
    mesh_sink = bpy.data.meshes.new("Sink_Basin_Mesh")
    bm_sink.to_mesh(mesh_sink)
    bm_sink.free()

    sink_obj = bpy.data.objects.new("Sink_Basin", mesh_sink)
    sink_obj.location = (sink_x, sink_y, counter_z)
    sink_obj.parent = parent
    sink_obj.data.materials.append(mat_sink)
    bpy.context.collection.objects.link(sink_obj)
    add_bevel(sink_obj, width=0.002, segments=2)

    # Gooseneck Faucet
    bm_f = bmesh.new()
    
    # Base ring
    bmesh.ops.create_cone(
        bm_f, cap_ends=True, segments=20,
        radius1=0.022, radius2=0.024, depth=0.02,
        matrix=Matrix.Identity(4)
    )

    # Vertical stem
    stem = bmesh.ops.create_cone(
        bm_f, cap_ends=True, segments=16,
        radius1=0.010, radius2=0.010, depth=0.20,
        matrix=Matrix.Identity(4)
    )
    bmesh.ops.translate(bm_f, vec=(0, 0, 0.10), verts=stem['verts'])

    # Curved spout upper angled arm
    arm1 = bmesh.ops.create_cone(
        bm_f, cap_ends=True, segments=16,
        radius1=0.010, radius2=0.009, depth=0.14,
        matrix=Euler((math.radians(60), 0, 0)).to_matrix().to_4x4()
    )
    bmesh.ops.translate(bm_f, vec=(0, -0.045, 0.23), verts=arm1['verts'])

    # Downward spout tip
    arm2 = bmesh.ops.create_cone(
        bm_f, cap_ends=True, segments=16,
        radius1=0.009, radius2=0.011, depth=0.06,
        matrix=Matrix.Identity(4)
    )
    bmesh.ops.translate(bm_f, vec=(0, -0.10, 0.19), verts=arm2['verts'])

    # Side lever handle
    lev = bmesh.ops.create_cone(
        bm_f, cap_ends=True, segments=12,
        radius1=0.005, radius2=0.004, depth=0.08,
        matrix=Euler((0, math.radians(45), 0)).to_matrix().to_4x4()
    )
    bmesh.ops.translate(bm_f, vec=(0.04, 0.0, 0.07), verts=lev['verts'])

    mesh_faucet = bpy.data.meshes.new("Faucet_Mesh")
    bm_f.to_mesh(mesh_faucet)
    bm_f.free()

    faucet_obj = bpy.data.objects.new("Faucet", mesh_faucet)
    faucet_obj.location = (sink_x, sink_y + 0.16, counter_z + 0.02)
    faucet_obj.parent = parent
    faucet_obj.data.materials.append(mat_brass)
    bpy.context.collection.objects.link(faucet_obj)
    add_bevel(faucet_obj, width=0.001, segments=2)
    mark_smooth(faucet_obj)

def build_kitchen_island():
    clear_scene()

    # Materials
    mat_countertop = create_material("Countertop_Quartz", (0.92, 0.91, 0.89, 1.0), roughness=0.15)
    mat_carcass = create_material("Cabinet_Carcass", (0.15, 0.16, 0.18, 1.0), roughness=0.4)
    mat_toe_kick = create_material("Toe_Kick", (0.08, 0.08, 0.09, 1.0), roughness=0.6)
    mat_brass = create_material("Hardware_Brass", (0.86, 0.69, 0.30, 1.0), roughness=0.22, metallic=0.9)
    mat_sink = create_material("Sink_Steel", (0.75, 0.77, 0.79, 1.0), roughness=0.25, metallic=0.9)

    # Distinct multi-tone section finishes
    mat_tone_navy = create_material("Section_Navy", (0.10, 0.15, 0.24, 1.0), roughness=0.35)
    mat_tone_wood = create_material("Section_WarmOak", (0.42, 0.26, 0.14, 1.0), roughness=0.45)
    mat_tone_sage = create_material("Section_SageGreen", (0.28, 0.36, 0.30, 1.0), roughness=0.38)
    mat_tone_cream = create_material("Section_WarmCream", (0.85, 0.82, 0.76, 1.0), roughness=0.35)

    island_root = bpy.data.objects.new("Kitchen_Island", None)
    bpy.context.collection.objects.link(island_root)

    island_length = 2.40
    island_depth = 0.90
    cabinet_height = 0.74
    toe_kick_h = 0.10
    counter_thickness = 0.04
    counter_overhang = 0.04

    # 1. Recessed Toe Kick Base
    bm_tk = bmesh.new()
    add_box(bm_tk, (0, 0, 0), (island_length - 0.14, island_depth - 0.14, toe_kick_h))
    mesh_tk = bpy.data.meshes.new("Toe_Kick_Mesh")
    bm_tk.to_mesh(mesh_tk)
    bm_tk.free()
    
    toe_kick = bpy.data.objects.new("Toe_Kick", mesh_tk)
    toe_kick.location = (0, 0, toe_kick_h / 2)
    toe_kick.parent = island_root
    toe_kick.data.materials.append(mat_toe_kick)
    bpy.context.collection.objects.link(toe_kick)
    add_bevel(toe_kick, width=0.003)

    # 2. Cabinet Main Carcass
    body_z_center = toe_kick_h + (cabinet_height / 2)
    bm_body = bmesh.new()
    add_box(bm_body, (0, 0, 0), (island_length, island_depth, cabinet_height))
    mesh_body = bpy.data.meshes.new("Cabinet_Body_Mesh")
    bm_body.to_mesh(mesh_body)
    bm_body.free()
    
    carcass = bpy.data.objects.new("Cabinet_Body", mesh_body)
    carcass.location = (0, 0, body_z_center)
    carcass.parent = island_root
    carcass.data.materials.append(mat_carcass)
    bpy.context.collection.objects.link(carcass)
    add_bevel(carcass, width=0.003)

    # Side End Panels
    for side_x in [-island_length/2 - 0.005, island_length/2 + 0.005]:
        end_panel = create_shaker_panel(
            "End_Panel", width=island_depth - 0.04, height=cabinet_height - 0.02,
            thickness=0.015, frame_w=0.05, mat=mat_carcass
        )
        end_panel.rotation_euler = (0, 0, math.radians(90 if side_x > 0 else -90))
        end_panel.location = (side_x, 0, body_z_center)
        end_panel.parent = island_root

    # 3. Front Cabinet Sections in Varying Tones
    num_bays = 4
    bay_width = (island_length - 0.08) / num_bays
    start_x = -island_length / 2 + 0.04 + bay_width / 2
    front_y = -island_depth / 2 - 0.01

    bay_materials = [mat_tone_navy, mat_tone_wood, mat_tone_sage, mat_tone_cream]

    for i in range(num_bays):
        bay_x = start_x + i * bay_width
        bay_mat = bay_materials[i]

        if i == 0:
            # Bay 0: Stack of 3 Drawers (Navy)
            drawer_heights = [0.18, 0.24, 0.24]
            z_curr = toe_kick_h + 0.025
            for d_idx, dh in enumerate(drawer_heights):
                z_pos = z_curr + dh / 2
                panel = create_shaker_panel(
                    f"Bay0_Drawer_{d_idx}", width=bay_width - 0.015, height=dh - 0.01,
                    thickness=0.02, frame_w=0.04, mat=bay_mat
                )
                panel.location = (bay_x, front_y, z_pos)
                panel.parent = island_root

                # Horizontal bar handle
                handle = create_bar_handle(f"Bay0_Handle_{d_idx}", length=0.16, mat=mat_brass)
                handle.location = (bay_x, front_y - 0.025, z_pos)
                handle.parent = island_root
                z_curr += dh + 0.01

        elif i == 1:
            # Bay 1: Double Cabinet Doors (Warm Oak Wood)
            door_w = (bay_width - 0.02) / 2
            door_h = cabinet_height - 0.03
            z_pos = toe_kick_h + cabinet_height / 2

            for d_side in [-1, 1]:
                dx = bay_x + d_side * (door_w / 2 + 0.003)
                panel = create_shaker_panel(
                    f"Bay1_Door_{'L' if d_side < 0 else 'R'}", width=door_w - 0.005,
                    height=door_h, thickness=0.02, frame_w=0.045, mat=bay_mat
                )
                panel.location = (dx, front_y, z_pos)
                panel.parent = island_root

                # Vertical bar handle on door edge (rotate around Y axis by 90 deg)
                handle = create_bar_handle(f"Bay1_Handle_{d_side}", length=0.14, mat=mat_brass)
                handle.rotation_euler = (0, math.radians(90), 0)
                handle.location = (dx - d_side * (door_w * 0.32), front_y - 0.025, z_pos + door_h * 0.22)
                handle.parent = island_root

        elif i == 2:
            # Bay 2: Two Deep Drawers (Sage Green)
            drawer_h = (cabinet_height - 0.04) / 2
            z_positions = [toe_kick_h + 0.02 + drawer_h / 2, toe_kick_h + 0.03 + drawer_h * 1.5]

            for d_idx, z_pos in enumerate(z_positions):
                panel = create_shaker_panel(
                    f"Bay2_DeepDrawer_{d_idx}", width=bay_width - 0.015, height=drawer_h - 0.01,
                    thickness=0.02, frame_w=0.045, mat=bay_mat
                )
                panel.location = (bay_x, front_y, z_pos)
                panel.parent = island_root

                # Horizontal bar handle
                handle = create_bar_handle(f"Bay2_Handle_{d_idx}", length=0.22, mat=mat_brass)
                handle.location = (bay_x, front_y - 0.025, z_pos)
                handle.parent = island_root

        elif i == 3:
            # Bay 3: Single Large Door (Warm Cream)
            door_w = bay_width - 0.015
            door_h = cabinet_height - 0.03
            z_pos = toe_kick_h + cabinet_height / 2

            panel = create_shaker_panel(
                "Bay3_Door", width=door_w, height=door_h,
                thickness=0.02, frame_w=0.045, mat=bay_mat
            )
            panel.location = (bay_x, front_y, z_pos)
            panel.parent = island_root

            # Vertical bar handle (rotate around Y axis by 90 deg)
            handle = create_bar_handle("Bay3_Handle", length=0.16, mat=mat_brass)
            handle.rotation_euler = (0, math.radians(90), 0)
            handle.location = (bay_x - door_w * 0.35, front_y - 0.025, z_pos + door_h * 0.22)
            handle.parent = island_root

    # 4. Back Side Decorative Panel Divisions
    back_y = island_depth / 2 + 0.01
    for i in range(num_bays):
        bay_x = start_x + i * bay_width
        panel = create_shaker_panel(
            f"Back_Panel_{i}", width=bay_width - 0.015, height=cabinet_height - 0.03,
            thickness=0.015, frame_w=0.045, mat=mat_carcass
        )
        panel.rotation_euler = (0, 0, math.radians(180))
        panel.location = (bay_x, back_y, toe_kick_h + cabinet_height / 2)
        panel.parent = island_root

    # 5. Countertop Surface Slab
    counter_z = toe_kick_h + cabinet_height + counter_thickness / 2

    bm_ct = bmesh.new()
    add_box(
        bm_ct, (0, 0, 0),
        (island_length + counter_overhang * 2, island_depth + counter_overhang * 2, counter_thickness)
    )
    mesh_ct = bpy.data.meshes.new("Countertop_Mesh")
    bm_ct.to_mesh(mesh_ct)
    bm_ct.free()

    countertop = bpy.data.objects.new("Countertop", mesh_ct)
    countertop.location = (0, 0, counter_z)
    countertop.parent = island_root
    countertop.data.materials.append(mat_countertop)
    bpy.context.collection.objects.link(countertop)
    add_bevel(countertop, width=0.005, segments=3)
    mark_smooth(countertop)

    # 6. Integrated Sink & Faucet
    create_sink_and_faucet(island_root, -0.45, 0.02, counter_z + counter_thickness / 2, mat_sink, mat_brass)

build_kitchen_island()