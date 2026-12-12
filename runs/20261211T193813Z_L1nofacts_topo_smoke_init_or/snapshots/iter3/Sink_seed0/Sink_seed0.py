import math
import bmesh
import bpy
from mathutils import Vector, Matrix, Euler


def clear_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)


def make_rounded_rect_ring(bm, x_min, x_max, y_min, y_max, r, z, num_verts=24):
    """Generates a list of 24 BMVerts forming a rounded rectangle loop at height z with quad alignment."""
    verts = []
    r_x = min(r, (x_max - x_min) / 2.0 - 0.001)
    r_y = min(r, (y_max - y_min) / 2.0 - 0.001)

    centers = [
        (x_max - r_x, y_max - r_y),
        (x_min + r_x, y_max - r_y),
        (x_min + r_x, y_min + r_y),
        (x_max - r_x, y_min + r_y),
    ]

    for q in range(4):
        cx, cy = centers[q]
        for i in range(6):
            t = i / 5.0
            angle = (q + t) * (math.pi / 2.0)
            x = cx + r_x * math.cos(angle)
            y = cy + r_y * math.sin(angle)
            v = bm.verts.new((x, y, z))
            verts.append(v)
    return verts


def bridge_rings(bm, ring1, ring2):
    """Bridges two rings of equal vertex count with 100% quad faces."""
    faces = []
    n = len(ring1)
    for i in range(n):
        i_next = (i + 1) % n
        f = bm.faces.new((ring1[i], ring1[i_next], ring2[i_next], ring2[i]))
        faces.append(f)
    return faces


def cap_4N_ring_with_quads(bm, ring_verts, N=4, reverse_normal=False):
    """Fills a 4N-vertex perimeter loop with an N x N quad grid using Coons patch interpolation."""
    if len(ring_verts) != 4 * N:
        return

    grid = [[None for _ in range(N + 1)] for _ in range(N + 1)]

    idx = 0
    for u in range(N):
        grid[u][0] = ring_verts[idx]
        idx += 1
    for v in range(N):
        grid[N][v] = ring_verts[idx]
        idx += 1
    for u in range(N, 0, -1):
        grid[u][N] = ring_verts[idx]
        idx += 1
    for v in range(N, 0, -1):
        grid[0][v] = ring_verts[idx]
        idx += 1

    for u in range(1, N):
        for v in range(1, N):
            tu = u / float(N)
            tv = v / float(N)

            p_bot = grid[u][0].co
            p_top = grid[u][N].co
            p_left = grid[0][v].co
            p_right = grid[N][v].co

            c00 = grid[0][0].co
            c10 = grid[N][0].co
            c01 = grid[0][N].co
            c11 = grid[N][N].co

            x = (
                (1 - tv) * p_bot.x
                + tv * p_top.x
                + (1 - tu) * p_left.x
                + tu * p_right.x
                - (
                    (1 - tu) * (1 - tv) * c00.x
                    + tu * (1 - tv) * c10.x
                    + (1 - tu) * tv * c01.x
                    + tu * tv * c11.x
                )
            )

            y = (
                (1 - tv) * p_bot.y
                + tv * p_top.y
                + (1 - tu) * p_left.y
                + tu * p_right.y
                - (
                    (1 - tu) * (1 - tv) * c00.y
                    + tu * (1 - tv) * c10.y
                    + (1 - tu) * tv * c01.y
                    + tu * tv * c11.y
                )
            )

            z = (
                (1 - tv) * p_bot.z
                + tv * p_top.z
                + (1 - tu) * p_left.z
                + tu * p_right.z
                - (
                    (1 - tu) * (1 - tv) * c00.z
                    + tu * (1 - tv) * c10.z
                    + (1 - tu) * tv * c01.z
                    + tu * tv * c11.z
                )
            )

            grid[u][v] = bm.verts.new((x, y, z))

    for u in range(N):
        for v in range(N):
            if reverse_normal:
                bm.faces.new(
                    (
                        grid[u][v],
                        grid[u][v + 1],
                        grid[u + 1][v + 1],
                        grid[u + 1][v],
                    )
                )
            else:
                bm.faces.new(
                    (
                        grid[u][v],
                        grid[u + 1][v],
                        grid[u + 1][v + 1],
                        grid[u][v + 1],
                    )
                )


def add_quad_cylinder(
    bm,
    radius1,
    radius2,
    height,
    location=(0, 0, 0),
    rotation=(0, 0, 0),
    N=4,
    capped=True,
):
    """Creates a 100% quad-topology cylinder with exact N x N quad grid caps."""
    verts_before = set(bm.verts)

    def make_cap_verts(z_val, rad):
        grid_verts = {}
        for u in range(N + 1):
            for v in range(N + 1):
                m = 2.0 * (u / float(N)) - 1.0
                n = 2.0 * (v / float(N)) - 1.0
                d = max(abs(m), abs(n))
                if d > 0:
                    angle = math.atan2(n, m)
                    r = rad * d
                    x = r * math.cos(angle)
                    y = r * math.sin(angle)
                else:
                    x, y = 0.0, 0.0
                grid_verts[(u, v)] = bm.verts.new((x, y, z_val))
        return grid_verts

    bot_grid = make_cap_verts(0.0, radius1)
    top_grid = make_cap_verts(height, radius2)

    if capped:
        for u in range(N):
            for v in range(N):
                bm.faces.new(
                    (
                        bot_grid[(u, v)],
                        bot_grid[(u, v + 1)],
                        bot_grid[(u + 1, v + 1)],
                        bot_grid[(u + 1, v)],
                    )
                )

        for u in range(N):
            for v in range(N):
                bm.faces.new(
                    (
                        top_grid[(u, v)],
                        top_grid[(u + 1, v)],
                        top_grid[(u + 1, v + 1)],
                        top_grid[(u, v + 1)],
                    )
                )

    def get_perimeter_loop(grid):
        loop = []
        for u in range(N):
            loop.append(grid[(u, 0)])
        for v in range(N):
            loop.append(grid[(N, v)])
        for u in range(N, 0, -1):
            loop.append(grid[(u, N)])
        for v in range(N, 0, -1):
            loop.append(grid[(0, v)])
        return loop

    bot_loop = get_perimeter_loop(bot_grid)
    top_loop = get_perimeter_loop(top_grid)

    num_perimeter = 4 * N
    for i in range(num_perimeter):
        i_next = (i + 1) % num_perimeter
        bm.faces.new(
            (
                bot_loop[i],
                bot_loop[i_next],
                top_loop[i_next],
                top_loop[i],
            )
        )

    new_verts = [v for v in bm.verts if v not in verts_before]
    mat_rot = Euler(rotation, "XYZ").to_matrix().to_4x4()
    mat_loc = Matrix.Translation(Vector(location))
    mat_trans = mat_loc @ mat_rot

    for v in new_verts:
        v.co = mat_trans @ v.co


def create_object_from_bm(name, bm):
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)

    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    bpy.ops.object.shade_smooth()
    return obj


def create_sink_basin():
    bm = bmesh.new()

    r1_in = make_rounded_rect_ring(
        bm,
        -0.37,
        0.37,
        -0.25,
        0.25,
        0.035,
        -0.21,
    )
    r1 = make_rounded_rect_ring(
        bm,
        -0.38,
        0.38,
        -0.26,
        0.26,
        0.04,
        -0.21,
    )
    r2 = make_rounded_rect_ring(
        bm,
        -0.38,
        0.38,
        -0.26,
        0.26,
        0.04,
        0.0,
    )
    r3 = make_rounded_rect_ring(
        bm,
        -0.32,
        0.32,
        -0.20,
        0.13,
        0.04,
        0.0,
    )
    r4 = make_rounded_rect_ring(
        bm,
        -0.315,
        0.315,
        -0.195,
        0.125,
        0.04,
        -0.015,
    )
    r5 = make_rounded_rect_ring(
        bm,
        -0.29,
        0.29,
        -0.17,
        0.10,
        0.045,
        -0.10,
    )
    r6 = make_rounded_rect_ring(
        bm,
        -0.27,
        0.27,
        -0.15,
        0.08,
        0.05,
        -0.185,
    )
    r7 = make_rounded_rect_ring(
        bm,
        -0.14,
        0.14,
        -0.12,
        0.05,
        0.08,
        -0.192,
    )
    r8 = make_rounded_rect_ring(
        bm,
        -0.055,
        0.055,
        -0.09,
        0.02,
        0.055,
        -0.198,
    )
    r9 = make_rounded_rect_ring(
        bm,
        -0.045,
        0.045,
        -0.08,
        0.01,
        0.045,
        -0.205,
    )
    r10 = make_rounded_rect_ring(
        bm,
        -0.04,
        0.04,
        -0.075,
        0.005,
        0.04,
        -0.22,
    )

    bridge_rings(bm, r1_in, r1)
    bridge_rings(bm, r1, r2)
    bridge_rings(bm, r2, r3)
    bridge_rings(bm, r3, r4)
    bridge_rings(bm, r4, r5)
    bridge_rings(bm, r5, r6)
    bridge_rings(bm, r6, r7)
    bridge_rings(bm, r7, r8)
    bridge_rings(bm, r8, r9)
    bridge_rings(bm, r9, r10)

    cap_4N_ring_with_quads(bm, r10, N=6)

    basin_obj = create_object_from_bm("SinkBasin", bm)

    subsurf = basin_obj.modifiers.new("Subsurf", "SUBSURF")
    subsurf.levels = 2
    subsurf.render_levels = 2
    bpy.ops.object.modifier_apply(modifier="Subsurf")

    return basin_obj


def create_drain_assembly():
    parts = []
    cx, cy, cz = 0.0, -0.035, -0.198

    bm = bmesh.new()
    add_quad_cylinder(
        bm,
        0.048,
        0.048,
        0.004,
        location=(cx, cy, cz + 0.001),
        N=6,
    )
    parts.append(create_object_from_bm("DrainFlange", bm))

    bm = bmesh.new()
    add_quad_cylinder(
        bm,
        0.038,
        0.038,
        0.003,
        location=(cx, cy, cz - 0.008),
        N=6,
    )
    parts.append(create_object_from_bm("DrainGrate", bm))

    bm = bmesh.new()
    add_quad_cylinder(
        bm,
        0.004,
        0.004,
        0.022,
        location=(cx, cy, cz - 0.005),
        N=4,
    )
    parts.append(create_object_from_bm("DrainPinStem", bm))

    bm = bmesh.new()
    add_quad_cylinder(
        bm,
        0.012,
        0.009,
        0.010,
        location=(cx, cy, cz + 0.014),
        N=4,
    )
    parts.append(create_object_from_bm("DrainPinKnob", bm))

    return parts


def create_faucet():
    fx, fy, fz = 0.0, 0.18, 0.0
    parts = []

    bm = bmesh.new()
    add_quad_cylinder(
        bm,
        0.034,
        0.028,
        0.014,
        location=(fx, fy, fz),
        N=6,
    )
    parts.append(create_object_from_bm("FaucetBaseRing", bm))

    bm = bmesh.new()
    add_quad_cylinder(
        bm,
        0.023,
        0.023,
        0.075,
        location=(fx, fy, fz + 0.014),
        N=6,
    )
    parts.append(create_object_from_bm("FaucetHub", bm))

    bm = bmesh.new()
    add_quad_cylinder(
        bm,
        0.025,
        0.025,
        0.008,
        location=(fx, fy, fz + 0.089),
        N=6,
    )
    parts.append(create_object_from_bm("FaucetCollar", bm))

    hx, hy, hz = fx + 0.021, fy, fz + 0.052

    bm = bmesh.new()
    add_quad_cylinder(
        bm,
        0.013,
        0.013,
        0.020,
        location=(hx, hy, hz),
        rotation=(0, math.pi / 2, 0),
        N=4,
    )
    parts.append(create_object_from_bm("HandleSocket", bm))

    bm = bmesh.new()
    add_quad_cylinder(
        bm,
        0.007,
        0.004,
        0.095,
        location=(hx + 0.018, hy, hz + 0.035),
        rotation=(math.radians(-12), math.radians(65), 0),
        N=4,
    )
    parts.append(create_object_from_bm("HandleLever", bm))

    bm = bmesh.new()
    add_quad_cylinder(
        bm,
        0.007,
        0.003,
        0.012,
        location=(hx + 0.052, hy - 0.010, hz + 0.076),
        N=4,
    )
    parts.append(create_object_from_bm("HandleCap", bm))

    curve_data = bpy.data.curves.new("GooseneckCurve", type="CURVE")
    curve_data.dimensions = "3D"
    curve_data.bevel_depth = 0.013
    curve_data.bevel_resolution = 4
    curve_data.use_fill_caps = False

    spline = curve_data.splines.new("BEZIER")
    spline.bezier_points.add(3)

    pts = spline.bezier_points

    pts[0].co = (fx, fy, fz + 0.097)
    pts[0].handle_left = (fx, fy, fz + 0.06)
    pts[0].handle_right = (fx, fy, fz + 0.16)

    pts[1].co = (fx, fy, fz + 0.23)
    pts[1].handle_left = (fx, fy, fz + 0.18)
    pts[1].handle_right = (fx, fy, fz + 0.30)

    pts[2].co = (fx, fy - 0.11, fz + 0.32)
    pts[2].handle_left = (fx, fy - 0.04, fz + 0.32)
    pts[2].handle_right = (fx, fy - 0.17, fz + 0.32)

    pts[3].co = (fx, fy - 0.20, fz + 0.18)
    pts[3].handle_left = (fx, fy - 0.20, fz + 0.23)
    pts[3].handle_right = (fx, fy - 0.20, fz + 0.13)

    spout_obj = bpy.data.objects.new("GooseneckSpout", curve_data)
    bpy.context.collection.objects.link(spout_obj)

    bpy.ops.object.select_all(action="DESELECT")
    spout_obj.select_set(True)
    bpy.context.view_layer.objects.active = spout_obj
    bpy.ops.object.convert(target="MESH")

    bm_spout = bmesh.new()
    bm_spout.from_mesh(spout_obj.data)
    boundary_edges = set(e for e in bm_spout.edges if e.is_boundary)
    while boundary_edges:
        e0 = boundary_edges.pop()
        v_start = e0.verts[0]
        v_curr = e0.verts[1]
        ring = [v_start, v_curr]
        curr_e = e0
        while v_curr != v_start:
            next_e = None
            for e in v_curr.link_edges:
                if e in boundary_edges and e != curr_e:
                    next_e = e
                    break
            if not next_e:
                break
            boundary_edges.remove(next_e)
            v_curr = next_e.other_vert(v_curr)
            if v_curr != v_start:
                ring.append(v_curr)
            curr_e = next_e
        if len(ring) % 4 == 0 and len(ring) >= 4:
            cap_4N_ring_with_quads(bm_spout, ring, N=len(ring) // 4)

    bm_spout.to_mesh(spout_obj.data)
    bm_spout.free()

    bpy.ops.object.shade_smooth()
    parts.append(spout_obj)

    nozzle_pos = (fx, fy - 0.20, fz + 0.168)
    bm = bmesh.new()
    add_quad_cylinder(
        bm,
        0.015,
        0.014,
        0.022,
        location=nozzle_pos,
        N=4,
    )
    parts.append(create_object_from_bm("AeratorNozzle", bm))

    bm = bmesh.new()
    add_quad_cylinder(
        bm,
        0.0125,
        0.0125,
        0.003,
        location=(fx, fy - 0.20, fz + 0.158),
        N=4,
    )
    parts.append(create_object_from_bm("AeratorFilter", bm))

    return parts


def create_soap_dispenser():
    sx, sy, sz = -0.19, 0.18, 0.0
    parts = []

    bm = bmesh.new()
    add_quad_cylinder(
        bm,
        0.019,
        0.017,
        0.008,
        location=(sx, sy, sz),
        N=4,
    )
    parts.append(create_object_from_bm("SoapFlange", bm))

    bm = bmesh.new()
    add_quad_cylinder(
        bm,
        0.013,
        0.013,
        0.036,
        location=(sx, sy, sz + 0.008),
        N=4,
    )
    parts.append(create_object_from_bm("SoapHead", bm))

    bm = bmesh.new()
    add_quad_cylinder(
        bm,
        0.0045,
        0.0035,
        0.055,
        location=(sx, sy - 0.024, sz + 0.038),
        rotation=(math.radians(80), 0, 0),
        N=4,
    )
    parts.append(create_object_from_bm("SoapSpout", bm))

    return parts


def main():
    clear_scene()

    basin = create_sink_basin()
    drain_parts = create_drain_assembly()
    faucet_parts = create_faucet()
    soap_parts = create_soap_dispenser()

    all_objs = [basin] + drain_parts + faucet_parts + soap_parts

    bpy.ops.object.select_all(action="DESELECT")
    for obj in all_objs:
        obj.select_set(True)

    bpy.context.view_layer.objects.active = basin
    bpy.ops.object.join()

    final_sink = bpy.context.active_object
    final_sink.name = "Kitchen_Sink_Assembly"

    bpy.ops.object.origin_set(type="ORIGIN_GEOMETRY", center="BOUNDS")
    final_sink.location = (0, 0, 0)
    bpy.ops.object.shade_smooth()


main()
