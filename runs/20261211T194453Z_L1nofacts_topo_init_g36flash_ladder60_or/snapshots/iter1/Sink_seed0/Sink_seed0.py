import math
import bpy


def clear_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)


def build_kitchen_sink():
    clear_scene()

    parts = []

    # -------------------------------------------------------------------------
    # 1. Main Sink Basin (Outer Block - Inner Cavity via Boolean)
    # -------------------------------------------------------------------------
    # Outer block: Width X=0.84, Depth Y=0.58, Height Z=0.38
    # Z ranges from -0.38 to 0.0
    bpy.ops.mesh.primitive_cube_add(
        size=1.0, location=(0.0, 0.0, -0.19), scale=(0.84, 0.58, 0.38)
    )
    sink_outer = bpy.context.active_object
    sink_outer.name = "Sink_Outer"
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)

    # Soften outer deck edges with a subtle bevel
    bev_outer = sink_outer.modifiers.new(name="OuterBevel", type="BEVEL")
    bev_outer.width = 0.012
    bev_outer.segments = 3
    bpy.ops.object.modifier_apply(modifier=bev_outer.name)

    # Inner cavity cutter: Width X=0.72, Depth Y=0.42, Height Z=0.45
    # Positioned slightly forward (Y=-0.05) to leave 0.13m deck at the back for faucet mounting
    bpy.ops.mesh.primitive_cube_add(
        size=1.0, location=(0.0, -0.05, -0.125), scale=(0.72, 0.42, 0.45)
    )
    sink_inner = bpy.context.active_object
    sink_inner.name = "Sink_Inner_Cutter"
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)

    # Bevel inner cavity edges to create smooth rounded basin corners
    bev_inner = sink_inner.modifiers.new(name="InnerBevel", type="BEVEL")
    bev_inner.width = 0.05
    bev_inner.segments = 5
    bpy.ops.object.modifier_apply(modifier=bev_inner.name)

    # Perform Boolean Difference
    bool_mod = sink_outer.modifiers.new(name="BasinCavity", type="BOOLEAN")
    bool_mod.operation = "DIFFERENCE"
    bool_mod.object = sink_inner
    bpy.context.view_layer.objects.active = sink_outer
    bpy.ops.object.modifier_apply(modifier=bool_mod.name)

    # Remove cutter object
    bpy.data.objects.remove(sink_inner, do_unlink=True)
    parts.append(sink_outer)

    # -------------------------------------------------------------------------
    # 2. Drain & Strainer Assembly
    # -------------------------------------------------------------------------
    drain_loc = (0.0, -0.05, -0.35)

    # Drain outer bevel flange ring
    bpy.ops.mesh.primitive_cylinder_add(
        radius=0.065, depth=0.006, location=(drain_loc[0], drain_loc[1], -0.347)
    )
    flange = bpy.context.active_object
    flange.name = "Drain_Flange"
    parts.append(flange)

    # Recessed drain cup center
    bpy.ops.mesh.primitive_cylinder_add(
        radius=0.048, depth=0.02, location=(drain_loc[0], drain_loc[1], -0.358)
    )
    drain_cup = bpy.context.active_object
    drain_cup.name = "Drain_Cup"
    parts.append(drain_cup)

    # Strainer basket disk
    bpy.ops.mesh.primitive_cylinder_add(
        radius=0.044, depth=0.004, location=(drain_loc[0], drain_loc[1], -0.352)
    )
    strainer_disk = bpy.context.active_object
    strainer_disk.name = "Strainer_Disk"
    parts.append(strainer_disk)

    # Center post handle for strainer
    bpy.ops.mesh.primitive_cylinder_add(
        radius=0.006, depth=0.03, location=(drain_loc[0], drain_loc[1], -0.335)
    )
    strainer_post = bpy.context.active_object
    strainer_post.name = "Strainer_Post"
    parts.append(strainer_post)

    # Small knob cap on post
    bpy.ops.mesh.primitive_uv_sphere_add(
        radius=0.009, location=(drain_loc[0], drain_loc[1], -0.318)
    )
    strainer_knob = bpy.context.active_object
    strainer_knob.name = "Strainer_Knob"
    parts.append(strainer_knob)

    # -------------------------------------------------------------------------
    # 3. Gooseneck Faucet Assembly
    # -------------------------------------------------------------------------
    faucet_base_pos = (0.0, 0.205, 0.0)

    # Faucet Escutcheon Base Ring
    bpy.ops.mesh.primitive_cylinder_add(
        radius=0.038,
        depth=0.014,
        location=(faucet_base_pos[0], faucet_base_pos[1], 0.007),
    )
    faucet_base = bpy.context.active_object
    faucet_base.name = "Faucet_Base"
    parts.append(faucet_base)

    # Vertical Hub Body
    bpy.ops.mesh.primitive_cylinder_add(
        radius=0.024,
        depth=0.08,
        location=(faucet_base_pos[0], faucet_base_pos[1], 0.045),
    )
    faucet_hub = bpy.context.active_object
    faucet_hub.name = "Faucet_Hub"
    parts.append(faucet_hub)

    # Spout Attachment Collar Ring
    bpy.ops.mesh.primitive_cylinder_add(
        radius=0.027,
        depth=0.016,
        location=(faucet_base_pos[0], faucet_base_pos[1], 0.082),
    )
    spout_ring = bpy.context.active_object
    spout_ring.name = "Spout_Ring"
    parts.append(spout_ring)

    # Gooseneck Curved Pipe (3D Bezier Curve)
    curve_data = bpy.data.curves.new("GooseneckCurve", type="CURVE")
    curve_data.dimensions = "3D"
    curve_data.bevel_depth = 0.013
    curve_data.bevel_resolution = 8
    curve_data.use_fill_caps = True

    spline = curve_data.splines.new("BEZIER")
    spline.bezier_points.add(3)
    pts = spline.bezier_points

    for p in pts:
        p.handle_left_type = "FREE"
        p.handle_right_type = "FREE"

    # Pt 0: Base connection inside hub
    pts[0].co = (0.0, 0.205, 0.085)
    pts[0].handle_left = (0.0, 0.205, 0.04)
    pts[0].handle_right = (0.0, 0.205, 0.18)

    # Pt 1: Top of vertical rise / bend start
    pts[1].co = (0.0, 0.205, 0.31)
    pts[1].handle_left = (0.0, 0.205, 0.25)
    pts[1].handle_right = (0.0, 0.205, 0.37)

    # Pt 2: Highest arch apex curving forward
    pts[2].co = (0.0, 0.04, 0.35)
    pts[2].handle_left = (0.0, 0.14, 0.35)
    pts[2].handle_right = (0.0, -0.04, 0.35)

    # Pt 3: Downward facing spout tip over basin center
    pts[3].co = (0.0, -0.08, 0.21)
    pts[3].handle_left = (0.0, -0.08, 0.27)
    pts[3].handle_right = (0.0, -0.08, 0.17)

    spout_obj = bpy.data.objects.new("GooseneckSpout", curve_data)
    bpy.context.collection.objects.link(spout_obj)

    # Convert spout curve to mesh
    bpy.ops.object.select_all(action="DESELECT")
    spout_obj.select_set(True)
    bpy.context.view_layer.objects.active = spout_obj
    bpy.ops.object.convert(target="MESH")
    parts.append(spout_obj)

    # Aerator / Nozzle tip at spout end
    bpy.ops.mesh.primitive_cylinder_add(
        radius=0.016, depth=0.025, location=(0.0, -0.08, 0.19)
    )
    aerator = bpy.context.active_object
    aerator.name = "Aerator_Nozzle"
    parts.append(aerator)

    # -------------------------------------------------------------------------
    # 4. Faucet Single Lever Handle (Mounted on side of main hub)
    # -------------------------------------------------------------------------
    # Handle Base Socket (Extending sideways +X)
    bpy.ops.mesh.primitive_cylinder_add(
        radius=0.013,
        depth=0.025,
        location=(0.032, 0.205, 0.052),
        rotation=(0, math.pi / 2, 0),
    )
    handle_socket = bpy.context.active_object
    handle_socket.name = "Handle_Socket"
    parts.append(handle_socket)

    # Sleek Lever Rod (Angled upwards and slightly forward)
    bpy.ops.mesh.primitive_cylinder_add(
        radius=0.0055,
        depth=0.09,
        location=(0.048, 0.19, 0.088),
        rotation=(math.radians(-18), math.radians(22), 0),
    )
    handle_lever = bpy.context.active_object
    handle_lever.name = "Handle_Lever"
    parts.append(handle_lever)

    # Decorative Knob Ball at tip of lever
    bpy.ops.mesh.primitive_uv_sphere_add(
        radius=0.008, location=(0.063, 0.174, 0.128)
    )
    handle_knob = bpy.context.active_object
    handle_knob.name = "Handle_Knob"
    parts.append(handle_knob)

    # -------------------------------------------------------------------------
    # 5. Countertop Soap Dispenser Accessory (Mounted on left rear deck)
    # -------------------------------------------------------------------------
    soap_pos = (-0.24, 0.205, 0.0)

    bpy.ops.mesh.primitive_cylinder_add(
        radius=0.02, depth=0.01, location=(soap_pos[0], soap_pos[1], 0.005)
    )
    soap_base = bpy.context.active_object
    parts.append(soap_base)

    bpy.ops.mesh.primitive_cylinder_add(
        radius=0.012, depth=0.035, location=(soap_pos[0], soap_pos[1], 0.0275)
    )
    soap_head = bpy.context.active_object
    parts.append(soap_head)

    # Soap dispenser spout tube pointing forward-right into basin
    bpy.ops.mesh.primitive_cylinder_add(
        radius=0.004,
        depth=0.045,
        location=(-0.24, 0.185, 0.042),
        rotation=(math.radians(75), 0, math.radians(-15)),
    )
    soap_spout = bpy.context.active_object
    parts.append(soap_spout)

    # -------------------------------------------------------------------------
    # 6. Join All Components into One Coherent Model
    # -------------------------------------------------------------------------
    bpy.ops.object.select_all(action="DESELECT")
    for part in parts:
        part.select_set(True)

    bpy.context.view_layer.objects.active = sink_outer
    bpy.ops.object.join()

    final_obj = bpy.context.active_object
    final_obj.name = "Kitchen_Sink_Assembly"

    # Set Smooth Shading
    bpy.ops.object.shade_smooth()

    # Normalize Origin to Center of Geometry Bounds
    bpy.ops.object.origin_set(type="ORIGIN_GEOMETRY", center="BOUNDS")
    final_obj.location = (0, 0, 0)


build_kitchen_sink()