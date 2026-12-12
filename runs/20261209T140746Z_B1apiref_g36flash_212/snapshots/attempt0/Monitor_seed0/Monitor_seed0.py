import math
import bmesh
import bpy
from mathutils import Matrix, Vector


def reset_scene():
    """Clear default scene objects and reset cursor."""
    if bpy.context.mode != "OBJECT":
        bpy.ops.object.mode_set(mode="OBJECT")

    bpy.ops.object.select_all(action="SELECT")
    bpy.ops.object.delete(confirm=False)

    for mesh in list(bpy.data.meshes):
        bpy.data.meshes.remove(mesh)
    for curve in list(bpy.data.curves):
        bpy.data.curves.remove(curve)

    bpy.context.scene.cursor.location = (0, 0, 0)


def build_monitor():
    reset_scene()

    # Core Parameters (in meters)
    center_z = 0.38
    w, h, d = 0.61, 0.36, 0.016  # Screen width, height, panel thickness
    chin_h = 0.024
    bezel_w = 0.007

    created_objects = []

    # ---------------------------------------------------------
    # 1. SCREEN FRAME (Outer Bezel Housing)
    # ---------------------------------------------------------
    bpy.ops.mesh.primitive_cube_add(
        size=1.0, location=(0, -d / 2, center_z), scale=(w, d, h)
    )
    frame_obj = bpy.context.active_object
    frame_obj.name = "Monitor_Frame"
    created_objects.append(frame_obj)

    # ---------------------------------------------------------
    # 2. REAR HOUSING BLOCK (Engine Casing)
    # ---------------------------------------------------------
    bw, bh, bd = 0.34, 0.22, 0.026
    rear_y = -d - bd / 2 + 0.002
    rear_z = center_z + 0.01

    bpy.ops.mesh.primitive_cube_add(
        size=1.0, location=(0, rear_y, rear_z), scale=(bw, bd, bh)
    )
    rear_obj = bpy.context.active_object
    rear_obj.name = "Rear_Housing"
    created_objects.append(rear_obj)

    # Bevel rear block edges
    bm = bmesh.new()
    bm.from_mesh(rear_obj.data)
    bmesh.ops.bevel(
        bm, geom=list(bm.edges), offset=0.006, segments=3, profile=0.5
    )
    bm.to_mesh(rear_obj.data)
    bm.free()
    rear_obj.data.update()

    # ---------------------------------------------------------
    # 3. VESA MOUNT & SCREWS
    # ---------------------------------------------------------
    vw, vh, vd = 0.12, 0.12, 0.004
    vesa_y = -d - bd + 0.002
    bpy.ops.mesh.primitive_cube_add(
        size=1.0, location=(0, vesa_y, rear_z), scale=(vw, vd, vh)
    )
    vesa_obj = bpy.context.active_object
    vesa_obj.name = "VESA_Mount"
    created_objects.append(vesa_obj)

    screw_offsets = [(-0.05, 0.05), (0.05, 0.05), (-0.05, -0.05), (0.05, -0.05)]
    for idx, (sx, sz) in enumerate(screw_offsets):
        bpy.ops.mesh.primitive_cylinder_add(
            radius=0.004,
            depth=0.006,
            location=(sx, vesa_y - 0.002, rear_z + sz),
            rotation=(math.pi / 2, 0, 0),
        )
        sc = bpy.context.active_object
        sc.name = f"VESA_Screw_{idx}"
        created_objects.append(sc)

    # ---------------------------------------------------------
    # 4. REAR HEAT VENTILATION SLATS
    # ---------------------------------------------------------
    num_slats = 18
    slat_w = 0.010
    slat_h = 0.003
    slat_spacing = 0.015
    start_x = -((num_slats - 1) * slat_spacing) / 2.0
    vent_z = rear_z + bh / 2.0 - 0.02

    for i in range(num_slats):
        x_pos = start_x + i * slat_spacing
        bpy.ops.mesh.primitive_cube_add(
            size=1.0,
            location=(x_pos, rear_y - bd / 4, vent_z),
            scale=(slat_w, bd * 0.6, slat_h),
        )
        vent = bpy.context.active_object
        vent.name = f"Vent_Slat_{i}"
        created_objects.append(vent)

    # ---------------------------------------------------------
    # 5. I/O PORT RECESS & CONNECTORS
    # ---------------------------------------------------------
    port_z = rear_z - bh / 2.0 + 0.015
    bpy.ops.mesh.primitive_cube_add(
        size=1.0,
        location=(0, rear_y, port_z),
        scale=(0.20, bd * 0.85, 0.022),
    )
    port_bay = bpy.context.active_object
    port_bay.name = "Port_Bay"
    created_objects.append(port_bay)

    # HDMI & DisplayPort connectors
    for i, offset_x in enumerate([-0.05, -0.025]):
        bpy.ops.mesh.primitive_cube_add(
            size=1.0,
            location=(offset_x, rear_y, port_z - 0.004),
            scale=(0.015, 0.012, 0.008),
        )
        p = bpy.context.active_object
        p.name = f"Port_HDMI_{i}"
        created_objects.append(p)

    bpy.ops.mesh.primitive_cube_add(
        size=1.0,
        location=(0.005, rear_y, port_z - 0.004),
        scale=(0.016, 0.012, 0.009),
    )
    dp = bpy.context.active_object
    dp.name = "Port_DP"
    created_objects.append(dp)

    bpy.ops.mesh.primitive_cylinder_add(
        radius=0.005,
        depth=0.014,
        location=(0.045, rear_y, port_z - 0.004),
        rotation=(math.pi / 2, 0, 0),
    )
    pj = bpy.context.active_object
    pj.name = "Port_Power"
    created_objects.append(pj)

    # Rear OSD Joystick Controller
    bpy.ops.mesh.primitive_cylinder_add(
        radius=0.006,
        depth=0.008,
        location=(bw / 2 - 0.03, rear_y - bd / 2 - 0.002, rear_z - 0.04),
        rotation=(math.pi / 2, 0, 0),
    )
    joy = bpy.context.active_object
    joy.name = "OSD_Joystick"
    created_objects.append(joy)

    # ---------------------------------------------------------
    # 6. DISPLAY SCREEN PANEL (Inset Surface)
    # ---------------------------------------------------------
    sw = w - 2 * bezel_w
    sh = h - (bezel_w + chin_h)
    sz_center = center_z + (chin_h - bezel_w) / 2.0

    bpy.ops.mesh.primitive_plane_add(
        size=1.0, location=(0, 0.0005, sz_center), rotation=(math.pi / 2, 0, 0)
    )
    screen = bpy.context.active_object
    screen.name = "Display_Screen_Surface"
    screen.scale = (sw, sh, 1.0)
    created_objects.append(screen)

    # ---------------------------------------------------------
    # 7. LOWER CHIN ACCENT & BRANDING
    # ---------------------------------------------------------
    chin_z = center_z - h / 2 + chin_h / 2
    bpy.ops.mesh.primitive_cube_add(
        size=1.0,
        location=(0, 0.001, chin_z),
        scale=(w - 0.002, 0.0025, chin_h),
    )
    chin = bpy.context.active_object
    chin.name = "Chin_Accent_Trim"
    created_objects.append(chin)

    # Metallic Brand Badge Plaque
    bpy.ops.mesh.primitive_cube_add(
        size=1.0,
        location=(0, 0.0025, chin_z),
        scale=(0.042, 0.0015, 0.007),
    )
    badge = bpy.context.active_object
    badge.name = "Brand_Badge"
    created_objects.append(badge)

    # Status LED Light
    bpy.ops.mesh.primitive_cylinder_add(
        radius=0.0015,
        depth=0.004,
        location=(w / 2 - 0.03, 0.002, chin_z - 0.004),
        rotation=(math.pi / 2, 0, 0),
    )
    led = bpy.context.active_object
    led.name = "Status_LED"
    created_objects.append(led)

    # ---------------------------------------------------------
    # 8. ARTICULATED HINGE ASSEMBLY
    # ---------------------------------------------------------
    hinge_y = -d - bd - 0.005
    hinge_z = rear_z

    # Mount Plate
    bpy.ops.mesh.primitive_cube_add(
        size=1.0,
        location=(0, hinge_y + 0.008, hinge_z),
        scale=(0.085, 0.008, 0.085),
    )
    h_plate = bpy.context.active_object
    h_plate.name = "Hinge_Mount_Plate"
    created_objects.append(h_plate)

    # Pivot Axis Pin
    bpy.ops.mesh.primitive_cylinder_add(
        radius=0.013,
        depth=0.065,
        location=(0, hinge_y - 0.01, hinge_z),
        rotation=(0, math.pi / 2, 0),
    )
    h_pivot = bpy.context.active_object
    h_pivot.name = "Hinge_Pivot_Axis"
    created_objects.append(h_pivot)

    # Knuckle Housing
    bpy.ops.mesh.primitive_cube_add(
        size=1.0,
        location=(0, hinge_y - 0.02, hinge_z),
        scale=(0.052, 0.032, 0.042),
    )
    h_knuckle = bpy.context.active_object
    h_knuckle.name = "Hinge_Knuckle"
    created_objects.append(h_knuckle)

    # ---------------------------------------------------------
    # 9. PEDESTAL ARM COLUMN (Lofted Neck with Cable Pass-Through)
    # ---------------------------------------------------------
    mesh_arm = bpy.data.meshes.new("Pedestal_Arm")
    arm_obj = bpy.data.objects.new("Pedestal_Arm", mesh_arm)
    bpy.context.collection.objects.link(arm_obj)
    created_objects.append(arm_obj)

    bm_arm = bmesh.new()

    p_bottom = Vector((0, -0.012, 0.010))
    p_top = Vector((0, hinge_y - 0.022, hinge_z - 0.015))

    num_layers = 14
    segments = 16
    layers_verts = []

    for i in range(num_layers):
        t = i / (num_layers - 1)
        curr_pos = p_bottom.lerp(p_top, t)
        curr_pos.y += math.sin(t * math.pi) * -0.012

        rx = 0.025 * (1.0 - 0.38 * t)
        ry = 0.018 * (1.0 - 0.30 * t)

        layer = []
        for s in range(segments):
            angle = (2.0 * math.pi * s) / segments
            vx = math.cos(angle) * rx
            vy = math.sin(angle) * ry
            v = bm_arm.verts.new(curr_pos + Vector((vx, vy, 0)))
            layer.append(v)
        layers_verts.append(layer)

    for l in range(num_layers - 1):
        r1 = layers_verts[l]
        r2 = layers_verts[l + 1]
        for s in range(segments):
            s_next = (s + 1) % segments
            bm_arm.faces.new([r1[s], r1[s_next], r2[s_next], r2[s]])

    bm_arm.faces.new(layers_verts[0])
    bm_arm.faces.new(list(reversed(layers_verts[-1])))

    bm_arm.to_mesh(mesh_arm)
    bm_arm.free()
    mesh_arm.update()

    # Cable Management Hole Grommet
    hole_z = (p_bottom.z + p_top.z) * 0.45
    hole_y = (p_bottom.y + p_top.y) * 0.45 - 0.006

    bpy.ops.mesh.primitive_cylinder_add(
        radius=0.015,
        depth=0.045,
        location=(0, hole_y, hole_z),
        rotation=(math.pi / 2, 0, 0),
    )
    grommet = bpy.context.active_object
    grommet.name = "Cable_Grommet_Border"
    created_objects.append(grommet)

    # ---------------------------------------------------------
    # 10. RECTANGULAR BASE STAND
    # ---------------------------------------------------------
    bw_base, bd_base, bh_base = 0.28, 0.20, 0.010
    base_y = -0.02

    bpy.ops.mesh.primitive_cube_add(
        size=1.0,
        location=(0, base_y, bh_base / 2.0),
        scale=(bw_base, bd_base, bh_base),
    )
    base_obj = bpy.context.active_object
    base_obj.name = "Stand_Base_Plate"
    created_objects.append(base_obj)

    # Bevel base edges
    bm_b = bmesh.new()
    bm_b.from_mesh(base_obj.data)
    bmesh.ops.bevel(
        bm_b, geom=list(bm_b.edges), offset=0.003, segments=3, profile=0.5
    )
    bm_b.to_mesh(base_obj.data)
    bm_b.free()
    base_obj.data.update()

    # Base Attachment Neck Collar
    bpy.ops.mesh.primitive_cylinder_add(
        radius=0.028, depth=0.005, location=(0, -0.01, bh_base + 0.0025)
    )
    collar = bpy.context.active_object
    collar.name = "Base_Neck_Collar"
    created_objects.append(collar)

    # Rubber Support Feet (Bottom of Base)
    fx = bw_base / 2.0 - 0.025
    fy = bd_base / 2.0 - 0.025
    feet_coords = [
        (-fx, base_y - fy),
        (fx, base_y - fy),
        (-fx, base_y + fy),
        (fx, base_y + fy),
    ]

    for idx, (x, y) in enumerate(feet_coords):
        bpy.ops.mesh.primitive_cylinder_add(
            radius=0.008, depth=0.002, location=(x, y, 0.001)
        )
        foot = bpy.context.active_object
        foot.name = f"Rubber_Foot_{idx}"
        created_objects.append(foot)

    # ---------------------------------------------------------
    # 11. COMBINE INTO SINGLE COHERENT MESH OBJECT
    # ---------------------------------------------------------
    bpy.ops.object.select_all(action="DESELECT")
    for obj in created_objects:
        obj.select_set(True)

    bpy.context.view_layer.objects.active = frame_obj
    bpy.ops.object.join()

    final_monitor = bpy.context.active_object
    final_monitor.name = "Flat_Panel_Computer_Monitor"

    # Set smooth shading on final combined model
    bpy.ops.object.shade_smooth()


if __name__ == "__main__":
    build_monitor()
