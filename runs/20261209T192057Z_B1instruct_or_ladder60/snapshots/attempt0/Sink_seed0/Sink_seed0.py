import bpy
import bmesh
import math
from mathutils import Vector


def clear_scene():
    """Removes all default objects from the scene."""
    if bpy.ops.object.select_all.poll():
        bpy.ops.object.select_all(action='SELECT')
        bpy.ops.object.delete(confirm=False)


def generate_rounded_rect_verts(x_rad, y_rad, corner_rad, z=0.0, center_x=0.0, center_y=0.0, num_verts=24):
    """
    Generates num_verts (24) vertices distributed continuously around a 
    rounded rectangle or circle in the XY plane at height z.
    """
    cx = max(0.0001, x_rad - corner_rad)
    cy = max(0.0001, y_rad - corner_rad)
    r = corner_rad

    verts = []
    # 6 vertices per quadrant
    for k in range(4):
        if k == 0:
            ccx, ccy = cx, cy
            start_angle = 0.0
        elif k == 1:
            ccx, ccy = -cx, cy
            start_angle = math.pi / 2
        elif k == 2:
            ccx, ccy = -cx, -cy
            start_angle = math.pi
        else:
            ccx, ccy = cx, -cy
            start_angle = 3 * math.pi / 2

        for i in range(6):
            frac = i / 6.0
            angle = start_angle + frac * (math.pi / 2)
            px = center_x + ccx + r * math.cos(angle)
            py = center_y + ccy + r * math.sin(angle)
            verts.append(Vector((px, py, z)))

    return verts


def create_quad_cap(bm, ring_verts, center_pt, normal_vec):
    """
    Seals an even-vertex ring with clean quad topology (inset ring + quad grid fill).
    """
    n = len(ring_verts)
    if n < 4 or n % 2 != 0:
        return

    inner_verts = []
    for v in ring_verts:
        p = center_pt + (v.co - center_pt) * 0.45
        inner_verts.append(bm.verts.new(p))

    # Outer-to-inner ring quads
    for i in range(n):
        next_i = (i + 1) % n
        bm.faces.new((ring_verts[i], ring_verts[next_i], inner_verts[next_i], inner_verts[i]))

    # Quad grid interior fill
    half = n // 2
    for i in range(half - 1):
        v1 = inner_verts[i]
        v2 = inner_verts[i + 1]
        v3 = inner_verts[n - 2 - i]
        v4 = inner_verts[n - 1 - i]
        bm.faces.new((v1, v2, v3, v4))


def build_sink_basin():
    """Constructs the deep rectangular kitchen sink basin with rounded corners and deck."""
    mesh = bpy.data.meshes.new("Sink_Basin_Mesh")
    obj = bpy.data.objects.new("Kitchen_Sink_Basin", mesh)
    bpy.context.collection.objects.link(obj)

    bm = bmesh.new()

    # Parametric profile stack for the sink body (x_rad, y_rad, corner_rad, z, center_x, center_y)
    loop_configs = [
        # Underside rim flange
        (0.365, 0.245, 0.015, -0.012, 0.0,  0.000),
        # Outer rim bottom corner
        (0.380, 0.260, 0.020, -0.012, 0.0,  0.000),
        # Outer rim top chamfer
        (0.380, 0.260, 0.020,  0.000, 0.0,  0.000),
        # Inner rim deck top edge (extended back deck)
        (0.335, 0.205, 0.035,  0.000, 0.0, -0.015),
        # Basin upper fillet transition
        (0.325, 0.195, 0.040, -0.015, 0.0, -0.015),
        # Deep basin vertical wall upper
        (0.310, 0.180, 0.045, -0.080, 0.0, -0.015),
        # Deep basin vertical wall lower
        (0.290, 0.160, 0.045, -0.170, 0.0, -0.015),
        # Basin bottom outer edge
        (0.270, 0.140, 0.040, -0.200, 0.0, -0.015),
        # Basin bottom slope transition ring
        (0.150, 0.090, 0.035, -0.210, 0.0,  0.010),
        # Drain outer flange
        (0.048, 0.048, 0.048, -0.216, 0.0,  0.030),
        # Drain vertical drop
        (0.048, 0.048, 0.048, -0.224, 0.0,  0.030),
        # Drain shelf step
        (0.038, 0.038, 0.038, -0.224, 0.0,  0.030),
        # Drain pipe bottom
        (0.038, 0.038, 0.038, -0.245, 0.0,  0.030),
    ]

    prev_verts = None
    last_loop_verts = None

    for idx, config in enumerate(loop_configs):
        x_rad, y_rad, corner_rad, z, cx, cy = config
        pts = generate_rounded_rect_verts(x_rad, y_rad, corner_rad, z, cx, cy, num_verts=24)
        curr_verts = [bm.verts.new(p) for p in pts]

        if prev_verts is not None:
            for i in range(24):
                next_i = (i + 1) % 24
                bm.faces.new((prev_verts[i], prev_verts[next_i], curr_verts[next_i], curr_verts[i]))

        prev_verts = curr_verts

    last_loop_verts = prev_verts

    # Close bottom pipe opening
    create_quad_cap(bm, last_loop_verts, Vector((0.0, 0.030, -0.245)), Vector((0, 0, -1)))

    bm.to_mesh(mesh)
    bm.free()

    # Subdivision modifier for smooth basin interior curves
    subsurf = obj.modifiers.new(name="Subsurf", type='SUBSURF')
    subsurf.levels = 2
    subsurf.render_levels = 2

    for p in obj.data.polygons:
        p.use_smooth = True

    return obj


def build_drain_strainer():
    """Constructs the recessed basket strainer assembly at the drain hole."""
    mesh = bpy.data.meshes.new("Strainer_Mesh")
    obj = bpy.data.objects.new("Drain_Strainer", mesh)
    bpy.context.collection.objects.link(obj)

    bm = bmesh.new()
    center = Vector((0.0, 0.030, -0.224))
    num_verts = 16

    ring_configs = [
        (0.044, -0.223), # Outer flange sitting on shelf
        (0.036, -0.225), # Step down
        (0.036, -0.238), # Basket wall bottom
        (0.010, -0.238), # Basket floor
        (0.006, -0.238), # Center post base
        (0.006, -0.200), # Center post top
        (0.012, -0.196), # Pull knob rim
        (0.012, -0.192), # Pull knob top
    ]

    prev_verts = None
    last_verts = None
    for r, z in ring_configs:
        pts = []
        for i in range(num_verts):
            ang = 2 * math.pi * i / num_verts
            px = center.x + r * math.cos(ang)
            py = center.y + r * math.sin(ang)
            pts.append(Vector((px, py, z)))

        curr_verts = [bm.verts.new(p) for p in pts]

        if prev_verts is not None:
            for i in range(num_verts):
                next_i = (i + 1) % num_verts
                bm.faces.new((prev_verts[i], prev_verts[next_i], curr_verts[next_i], curr_verts[i]))

        prev_verts = curr_verts
        last_verts = curr_verts

    create_quad_cap(bm, last_verts, Vector((center.x, center.y, -0.192)), Vector((0, 0, 1)))

    bm.to_mesh(mesh)
    bm.free()

    for p in obj.data.polygons:
        p.use_smooth = True

    return obj


def build_gooseneck_faucet():
    """Constructs the curved gooseneck faucet, base escutcheon, nozzle, and handle."""
    mesh = bpy.data.meshes.new("Faucet_Mesh")
    obj = bpy.data.objects.new("Gooseneck_Faucet", mesh)
    bpy.context.collection.objects.link(obj)

    bm = bmesh.new()

    faucet_base_pos = Vector((0.0, 0.205, 0.000))
    num_verts = 16

    # 1. Base Escutcheon & Lower Faucet Body
    body_configs = [
        (0.028, 0.000),
        (0.028, 0.004),
        (0.023, 0.012),
        (0.018, 0.025),
        (0.018, 0.050),
        (0.016, 0.080),
    ]

    body_rings = []
    prev_verts = None
    for r, z in body_configs:
        pts = []
        for i in range(num_verts):
            ang = 2 * math.pi * i / num_verts
            px = faucet_base_pos.x + r * math.cos(ang)
            py = faucet_base_pos.y + r * math.sin(ang)
            pts.append(Vector((px, py, z)))

        curr_verts = [bm.verts.new(p) for p in pts]
        if prev_verts is not None:
            for i in range(num_verts):
                next_i = (i + 1) % num_verts
                bm.faces.new((prev_verts[i], prev_verts[next_i], curr_verts[next_i], curr_verts[i]))
        prev_verts = curr_verts
        body_rings.append(curr_verts)

    # Bottom flange under deck
    pts_bottom = [
        Vector((
            faucet_base_pos.x + 0.018 * math.cos(2 * math.pi * i / num_verts),
            faucet_base_pos.y + 0.018 * math.sin(2 * math.pi * i / num_verts),
            0.000
        )) for i in range(num_verts)
    ]
    v_bottom = [bm.verts.new(p) for p in pts_bottom]
    for i in range(num_verts):
        next_i = (i + 1) % num_verts
        bm.faces.new((body_rings[0][i], body_rings[0][next_i], v_bottom[next_i], v_bottom[i]))

    # 2. Gooseneck Spout Tube (Cubic Bezier curve sweep)
    p0 = Vector((0.0, 0.205, 0.080))
    p1 = Vector((0.0, 0.205, 0.420))
    p2 = Vector((0.0, 0.040, 0.390))
    p3 = Vector((0.0, 0.040, 0.220))

    num_spout_steps = 24
    spout_pts = []
    spout_tangents = []
    spout_radii = []

    for s in range(num_spout_steps + 1):
        t = s / float(num_spout_steps)
        u = 1.0 - t
        pt = (u**3) * p0 + 3 * (u**2) * t * p1 + 3 * u * (t**2) * p2 + (t**3) * p3

        tang = 3 * (u**2) * (p1 - p0) + 6 * u * t * (p2 - p1) + 3 * (t**2) * (p3 - p2)
        if tang.length > 1e-6:
            tang.normalize()
        else:
            tang = Vector((0, 0, 1))

        rad = 0.016 * (1.0 - t) + 0.012 * t
        spout_pts.append(pt)
        spout_tangents.append(tang)
        spout_radii.append(rad)

    spout_rings = []
    for s in range(num_spout_steps + 1):
        pt = spout_pts[s]
        tang = spout_tangents[s]
        rad = spout_radii[s]

        # Orthonormal cross-section frame (curve lies in YZ plane)
        x_dir = Vector((1.0, 0.0, 0.0))
        y_dir = tang.cross(x_dir).normalized()

        pts = []
        for i in range(num_verts):
            ang = 2 * math.pi * i / num_verts
            offset = rad * (math.cos(ang) * x_dir + math.sin(ang) * y_dir)
            pts.append(pt + offset)

        curr_verts = [bm.verts.new(p) for p in pts]
        spout_rings.append(curr_verts)

    # Connect body top to spout base
    body_top_verts = body_rings[-1]
    spout_start_verts = spout_rings[0]
    for i in range(num_verts):
        next_i = (i + 1) % num_verts
        bm.faces.new((body_top_verts[i], body_top_verts[next_i], spout_start_verts[next_i], spout_start_verts[i]))

    # Connect spout rings
    for s in range(num_spout_steps):
        r1 = spout_rings[s]
        r2 = spout_rings[s + 1]
        for i in range(num_verts):
            next_i = (i + 1) % num_verts
            bm.faces.new((r1[i], r1[next_i], r2[next_i], r2[i]))

    # 3. Aerator Nozzle Tip
    tip_pt = spout_pts[-1]
    tip_tang = spout_tangents[-1]
    x_dir = Vector((1.0, 0.0, 0.0))
    y_dir = tip_tang.cross(x_dir).normalized()

    # Aerator collar
    collar_pt = tip_pt + tip_tang * 0.008
    pts_collar = []
    for i in range(num_verts):
        ang = 2 * math.pi * i / num_verts
        offset = 0.0145 * (math.cos(ang) * x_dir + math.sin(ang) * y_dir)
        pts_collar.append(collar_pt + offset)
    v_collar = [bm.verts.new(p) for p in pts_collar]

    spout_end = spout_rings[-1]
    for i in range(num_verts):
        next_i = (i + 1) % num_verts
        bm.faces.new((spout_end[i], spout_end[next_i], v_collar[next_i], v_collar[i]))

    # Aerator tip bottom
    nozzle_pt = tip_pt + tip_tang * 0.015
    pts_nozzle = []
    for i in range(num_verts):
        ang = 2 * math.pi * i / num_verts
        offset = 0.0135 * (math.cos(ang) * x_dir + math.sin(ang) * y_dir)
        pts_nozzle.append(nozzle_pt + offset)
    v_nozzle = [bm.verts.new(p) for p in pts_nozzle]

    for i in range(num_verts):
        next_i = (i + 1) % num_verts
        bm.faces.new((v_collar[i], v_collar[next_i], v_nozzle[next_i], v_collar[i]))

    create_quad_cap(bm, v_nozzle, nozzle_pt, tip_tang)

    # 4. Side Control Boss & Lever Handle
    boss_dir = Vector((0.966, 0.0, 0.259)).normalized()
    boss_start = faucet_base_pos + Vector((0.012, 0.0, 0.050))
    boss_end = boss_start + boss_dir * 0.022

    num_boss_verts = 12
    b_up = Vector((0, 0, 1)).cross(boss_dir).normalized()
    b_side = boss_dir.cross(b_up).normalized()

    v_boss_1 = []
    v_boss_2 = []
    for i in range(num_boss_verts):
        ang = 2 * math.pi * i / num_boss_verts
        off = 0.010 * (math.cos(ang) * b_up + math.sin(ang) * b_side)
        v_boss_1.append(bm.verts.new(boss_start + off))
        v_boss_2.append(bm.verts.new(boss_end + off))

    for i in range(num_boss_verts):
        next_i = (i + 1) % num_boss_verts
        bm.faces.new((v_boss_1[i], v_boss_1[next_i], v_boss_2[next_i], v_boss_2[i]))

    # Hub Cap
    hub_end = boss_end + boss_dir * 0.012
    v_hub_end = []
    for i in range(num_boss_verts):
        ang = 2 * math.pi * i / num_boss_verts
        off = 0.011 * (math.cos(ang) * b_up + math.sin(ang) * b_side)
        v_hub_end.append(bm.verts.new(hub_end + off))

    for i in range(num_boss_verts):
        next_i = (i + 1) % num_boss_verts
        bm.faces.new((v_boss_2[i], v_boss_2[next_i], v_hub_end[next_i], v_hub_end[i]))

    # Lever Stick
    lever_dir = Vector((0.30, -0.20, 0.93)).normalized()
    lever_start = hub_end
    lever_end = lever_start + lever_dir * 0.085

    num_lever_verts = 8
    l_up = Vector((1, 0, 0)).cross(lever_dir).normalized()
    l_side = lever_dir.cross(l_up).normalized()

    v_lever_start = []
    v_lever_end = []
    for i in range(num_lever_verts):
        ang = 2 * math.pi * i / num_lever_verts
        off_s = 0.006 * (math.cos(ang) * l_up + math.sin(ang) * l_side)
        off_e = 0.004 * (math.cos(ang) * l_up + math.sin(ang) * l_side)
        v_lever_start.append(bm.verts.new(lever_start + off_s))
        v_lever_end.append(bm.verts.new(lever_end + off_e))

    for i in range(num_lever_verts):
        next_i = (i + 1) % num_lever_verts
        bm.faces.new((v_lever_start[i], v_lever_start[next_i], v_lever_end[next_i], v_lever_end[i]))

    create_quad_cap(bm, v_lever_end, lever_end, lever_dir)

    bm.to_mesh(mesh)
    bm.free()

    subsurf = obj.modifiers.new(name="Subsurf", type='SUBSURF')
    subsurf.levels = 1
    subsurf.render_levels = 2

    for p in obj.data.polygons:
        p.use_smooth = True

    return obj


def generate_kitchen_sink():
    """Main function to build and assemble the entire kitchen sink model."""
    clear_scene()

    sink_basin = build_sink_basin()
    drain_strainer = build_drain_strainer()
    gooseneck_faucet = build_gooseneck_faucet()

    # Combine all parts into a single coherent assembly object
    bpy.ops.object.select_all(action='DESELECT')
    sink_basin.select_set(True)
    drain_strainer.select_set(True)
    gooseneck_faucet.select_set(True)

    bpy.context.view_layer.objects.active = sink_basin
    bpy.ops.object.join()

    sink_assembly = bpy.context.active_object
    sink_assembly.name = "Kitchen_Sink_Assembly"
    sink_assembly.location = (0.0, 0.0, 0.0)


if __name__ == "__main__":
    generate_kitchen_sink()