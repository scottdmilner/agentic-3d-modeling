import math
import bmesh
import bpy
from mathutils import Euler, Matrix, Vector


def clear_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)


def squircle_map(x, y):
    """Maps square [-1, 1]^2 smoothly to unit disk."""
    u = x * math.sqrt(1.0 - (y * y) / 2.0)
    v = y * math.sqrt(1.0 - (x * x) / 2.0)
    return u, v


def add_quad_cylinder(
    bm,
    r_bottom,
    r_top,
    height,
    location=(0, 0, 0),
    rotation=(0, 0, 0),
    grid_size=4,
    rings=1,
    cap_top=True,
    cap_bottom=True,
):
    """Adds a cylinder with 100% quad topology and quad grid caps to BMesh.

    grid_size=4 produces 16 perimeter segments and 16 cap quads per cap.
    """
    M = grid_size
    N_perim = 4 * M

    boundary_indices = []
    for i in range(M):
        boundary_indices.append((i, 0))
    for j in range(M):
        boundary_indices.append((M, j))
    for i in range(M, 0, -1):
        boundary_indices.append((i, M))
    for j in range(M, 0, -1):
        boundary_indices.append((0, j))

    created_verts = []
    layer_verts = []

    for k in range(rings + 1):
        t = k / float(rings)
        z = height * t
        r = r_bottom + (r_top - r_bottom) * t

        is_bottom_cap = k == 0 and cap_bottom
        is_top_cap = k == rings and cap_top

        if is_bottom_cap or is_top_cap:
            grid_v = {}
            for i in range(M + 1):
                x_g = (2.0 * i / M) - 1.0
                for j in range(M + 1):
                    y_g = (2.0 * j / M) - 1.0
                    u, v = squircle_map(x_g, y_g)
                    vx = u * r
                    vy = v * r
                    vz = z
                    v_obj = bm.verts.new((vx, vy, vz))
                    grid_v[(i, j)] = v_obj
                    created_verts.append(v_obj)
            layer_verts.append(("grid", grid_v))
        else:
            ring_v = []
            for i, j in boundary_indices:
                x_g = (2.0 * i / M) - 1.0
                y_g = (2.0 * j / M) - 1.0
                u, v = squircle_map(x_g, y_g)
                vx = u * r
                vy = v * r
                vz = z
                v_obj = bm.verts.new((vx, vy, vz))
                ring_v.append(v_obj)
                created_verts.append(v_obj)
            layer_verts.append(("ring", ring_v))

    def get_bvert(k, b):
        l_type, l_data = layer_verts[k]
        if l_type == "grid":
            gi, gj = boundary_indices[b]
            return l_data[(gi, gj)]
        else:
            return l_data[b]

    # Bottom cap
    if cap_bottom:
        grid_v = layer_verts[0][1]
        for i in range(M):
            for j in range(M):
                v1 = grid_v[(i, j)]
                v2 = grid_v[(i, j + 1)]
                v3 = grid_v[(i + 1, j + 1)]
                v4 = grid_v[(i + 1, j)]
                bm.faces.new([v1, v2, v3, v4])

    # Top cap
    if cap_top:
        grid_v = layer_verts[rings][1]
        for i in range(M):
            for j in range(M):
                v1 = grid_v[(i, j)]
                v2 = grid_v[(i + 1, j)]
                v3 = grid_v[(i + 1, j + 1)]
                v4 = grid_v[(i, j + 1)]
                bm.faces.new([v1, v2, v3, v4])

    # Side wall
    for k in range(rings):
        for b in range(N_perim):
            nb = (b + 1) % N_perim
            v1 = get_bvert(k, b)
            v2 = get_bvert(k, nb)
            v3 = get_bvert(k + 1, nb)
            v4 = get_bvert(k + 1, b)
            bm.faces.new([v1, v2, v3, v4])

    # Transform
    if rotation != (0, 0, 0) or location != (0, 0, 0):
        rot_mat = Euler(rotation, "XYZ").to_matrix().to_4x4()
        trans_mat = Matrix.Translation(Vector(location))
        mat = trans_mat @ rot_mat
        bmesh.ops.transform(bm, matrix=mat, verts=created_verts)

    return created_verts


def add_quad_tube_path(bm, path_points, radius=0.013, grid_size=4):
    """Extrudes a quad tube along a 3D path with quad grid caps."""
    M = grid_size
    N_perim = 4 * M

    boundary_indices = []
    for i in range(M):
        boundary_indices.append((i, 0))
    for j in range(M):
        boundary_indices.append((M, j))
    for i in range(M, 0, -1):
        boundary_indices.append((i, M))
    for j in range(M, 0, -1):
        boundary_indices.append((0, j))

    circle_offsets = []
    for i, j in boundary_indices:
        x_g = (2.0 * i / M) - 1.0
        y_g = (2.0 * j / M) - 1.0
        u, v = squircle_map(x_g, y_g)
        circle_offsets.append((u, v))

    K = len(path_points)
    rings_verts = []

    for k in range(K):
        P = Vector(path_points[k])
        if k == 0:
            T = (Vector(path_points[1]) - P).normalized()
        elif k == K - 1:
            T = (P - Vector(path_points[K - 2])).normalized()
        else:
            T = (
                Vector(path_points[k + 1]) - Vector(path_points[k - 1])
            ).normalized()

        if abs(T.x) < 0.9:
            N = Vector((1, 0, 0)).cross(T).normalized()
        else:
            N = Vector((0, 1, 0)).cross(T).normalized()
        B = T.cross(N).normalized()

        ring = []
        for u, v in circle_offsets:
            pos = P + (N * u + B * v) * radius
            ring.append(bm.verts.new(pos))
        rings_verts.append(ring)

    # Tube side faces
    for k in range(K - 1):
        for b in range(N_perim):
            nb = (b + 1) % N_perim
            v1 = rings_verts[k][b]
            v2 = rings_verts[k][nb]
            v3 = rings_verts[k + 1][nb]
            v4 = rings_verts[k + 1][b]
            bm.faces.new([v1, v2, v3, v4])

    # Helper for quad grid caps at ends
    def add_end_cap(ring_v, cap_p, N_vec, B_vec, reverse=False):
        grid_v = {}
        for idx, (gi, gj) in enumerate(boundary_indices):
            grid_v[(gi, gj)] = ring_v[idx]

        for i in range(1, M):
            for j in range(1, M):
                x_g = (2.0 * i / M) - 1.0
                y_g = (2.0 * j / M) - 1.0
                u, v = squircle_map(x_g, y_g)
                pos = cap_p + (N_vec * u + B_vec * v) * radius
                grid_v[(i, j)] = bm.verts.new(pos)

        for i in range(M):
            for j in range(M):
                if reverse:
                    v1 = grid_v[(i, j)]
                    v2 = grid_v[(i, j + 1)]
                    v3 = grid_v[(i + 1, j + 1)]
                    v4 = grid_v[(i + 1, j)]
                else:
                    v1 = grid_v[(i, j)]
                    v2 = grid_v[(i + 1, j)]
                    v3 = grid_v[(i + 1, j + 1)]
                    v4 = grid_v[(i, j + 1)]
                bm.faces.new([v1, v2, v3, v4])

    # Start cap
    P0 = Vector(path_points[0])
    T0 = (Vector(path_points[1]) - P0).normalized()
    N0 = (
        Vector((1, 0, 0)).cross(T0).normalized()
        if abs(T0.x) < 0.9
        else Vector((0, 1, 0)).cross(T0).normalized()
    )
    B0 = T0.cross(N0).normalized()
    add_end_cap(rings_verts[0], P0, N0, B0, reverse=True)

    # End cap
    PK = Vector(path_points[-1])
    TK = (PK - Vector(path_points[-2])).normalized()
    NK = (
        Vector((1, 0, 0)).cross(TK).normalized()
        if abs(TK.x) < 0.9
        else Vector((0, 1, 0)).cross(TK).normalized()
    )
    BK = TK.cross(NK).normalized()
    add_end_cap(rings_verts[-1], PK, NK, BK, reverse=False)


def build_integrated_sink_basin(bm):
    """Builds the sink basin with flat top rim deck, deep cavity, and recessed drain

    as a single continuous quad mesh shell.
    """
    grid_size = 4
    M = grid_size
    N_perim = 4 * M

    boundary_indices = []
    for i in range(M):
        boundary_indices.append((i, 0))
    for j in range(M):
        boundary_indices.append((M, j))
    for i in range(M, 0, -1):
        boundary_indices.append((i, M))
    for j in range(M, 0, -1):
        boundary_indices.append((0, j))

    # Key loop 1: Outer rim top edge (Z = 0.0)
    # Rectangle: X in [-0.38, 0.38], Y in [-0.25, 0.25]
    outer_top_verts = []
    for i, j in boundary_indices:
        x = -0.38 + (0.76 * i / M)
        y = -0.25 + (0.50 * j / M)
        outer_top_verts.append(bm.verts.new((x, y, 0.0)))

    # Key loop 2: Outer bottom edge (Z = -0.20)
    outer_bot_verts = []
    for i, j in boundary_indices:
        x = -0.38 + (0.76 * i / M)
        y = -0.25 + (0.50 * j / M)
        outer_bot_verts.append(bm.verts.new((x, y, -0.20)))

    # Key loop 3: Inner rim deck edge (Z = 0.0)
    # Basin cavity opening: X in [-0.32, 0.32], Y in [-0.19, 0.11] (wide back deck)
    inner_rim_verts = []
    for i, j in boundary_indices:
        x = -0.32 + (0.64 * i / M)
        y = -0.19 + (0.30 * j / M)
        inner_rim_verts.append(bm.verts.new((x, y, 0.0)))

    # Key loop 4: Basin cavity floor boundary (Z = -0.175)
    # Tapered draft angle cavity floor: X in [-0.29, 0.29], Y in [-0.17, 0.08]
    floor_boundary_verts = []
    for i, j in boundary_indices:
        x = -0.29 + (0.58 * i / M)
        y = -0.17 + (0.25 * j / M)
        floor_boundary_verts.append(bm.verts.new((x, y, -0.175)))

    # Key loop 5: Drain flange outer ring (Z = -0.175)
    # Radius 0.046m centered at (0.0, -0.045)
    drain_outer_verts = []
    cx, cy = 0.0, -0.045
    for i, j in boundary_indices:
        x_g = (2.0 * i / M) - 1.0
        y_g = (2.0 * j / M) - 1.0
        u, v = squircle_map(x_g, y_g)
        drain_outer_verts.append(
            bm.verts.new((cx + u * 0.046, cy + v * 0.046, -0.175))
        )

    # Key loop 6: Recessed drain cup bottom ring (Z = -0.189)
    # Radius 0.038m centered at (0.0, -0.045)
    drain_cup_grid = {}
    for i in range(M + 1):
        x_g = (2.0 * i / M) - 1.0
        for j in range(M + 1):
            y_g = (2.0 * j / M) - 1.0
            u, v = squircle_map(x_g, y_g)
            drain_cup_grid[(i, j)] = bm.verts.new(
                (cx + u * 0.038, cy + v * 0.038, -0.189)
            )

    # --- FACES CONSTRUCTION (100% QUADS) ---

    # 1. Outer vertical side walls
    for b in range(N_perim):
        nb = (b + 1) % N_perim
        v1 = outer_bot_verts[b]
        v2 = outer_bot_verts[nb]
        v3 = outer_top_verts[nb]
        v4 = outer_top_verts[b]
        bm.faces.new([v1, v2, v3, v4])

    # 2. Outer bottom cap (quad grid)
    bot_grid = {}
    for i in range(M + 1):
        for j in range(M + 1):
            bot_grid[(i, j)] = None
    for idx, (gi, gj) in enumerate(boundary_indices):
        bot_grid[(gi, gj)] = outer_bot_verts[idx]
    for i in range(1, M):
        for j in range(1, M):
            x = -0.38 + (0.76 * i / M)
            y = -0.25 + (0.50 * j / M)
            bot_grid[(i, j)] = bm.verts.new((x, y, -0.20))

    for i in range(M):
        for j in range(M):
            v1 = bot_grid[(i, j)]
            v2 = bot_grid[(i, j + 1)]
            v3 = bot_grid[(i + 1, j + 1)]
            v4 = bot_grid[(i + 1, j)]
            bm.faces.new([v1, v2, v3, v4])

    # 3. Flat top rim deck (between outer top and inner rim)
    for b in range(N_perim):
        nb = (b + 1) % N_perim
        v1 = outer_top_verts[b]
        v2 = outer_top_verts[nb]
        v3 = inner_rim_verts[nb]
        v4 = inner_rim_verts[b]
        bm.faces.new([v1, v2, v3, v4])

    # 4. Basin cavity vertical walls
    for b in range(N_perim):
        nb = (b + 1) % N_perim
        v1 = inner_rim_verts[b]
        v2 = inner_rim_verts[nb]
        v3 = floor_boundary_verts[nb]
        v4 = floor_boundary_verts[b]
        bm.faces.new([v1, v2, v3, v4])

    # 5. Basin floor transition (from floor boundary to drain outer ring)
    for b in range(N_perim):
        nb = (b + 1) % N_perim
        v1 = floor_boundary_verts[b]
        v2 = floor_boundary_verts[nb]
        v3 = drain_outer_verts[nb]
        v4 = drain_outer_verts[b]
        bm.faces.new([v1, v2, v3, v4])

    # 6. Drain flange step down to recessed cup
    drain_cup_boundary = [drain_cup_grid[(gi, gj)] for gi, gj in boundary_indices]
    for b in range(N_perim):
        nb = (b + 1) % N_perim
        v1 = drain_outer_verts[b]
        v2 = drain_outer_verts[nb]
        v3 = drain_cup_boundary[nb]
        v4 = drain_cup_boundary[b]
        bm.faces.new([v1, v2, v3, v4])

    # 7. Recessed drain cup floor (quad grid)
    for i in range(M):
        for j in range(M):
            v1 = drain_cup_grid[(i, j)]
            v2 = drain_cup_grid[(i, j + 1)]
            v3 = drain_cup_grid[(i + 1, j + 1)]
            v4 = drain_cup_grid[(i + 1, j)]
            bm.faces.new([v1, v2, v3, v4])


def create_faucet_gooseneck_path():
    """Generates sample points along a graceful gooseneck curve."""
    pts = []
    # Riser segment
    P0 = Vector((0.0, 0.18, 0.097))
    P1 = Vector((0.0, 0.18, 0.230))
    P2 = Vector((0.0, 0.18, 0.320))
    P3 = Vector((0.0, 0.07, 0.320))

    # Forward arch segment
    Q0 = Vector((0.0, 0.07, 0.320))
    Q1 = Vector((0.0, -0.03, 0.320))
    Q2 = Vector((0.0, -0.03, 0.230))
    Q3 = Vector((0.0, -0.03, 0.180))

    N = 16
    for i in range(N):
        t = i / float(N)
        p = (
            (1 - t) ** 3 * P0
            + 3 * (1 - t) ** 2 * t * P1
            + 3 * (1 - t) * t**2 * P2
            + t**3 * P3
        )
        pts.append(p)

    for i in range(1, N + 1):
        t = i / float(N)
        q = (
            (1 - t) ** 3 * Q0
            + 3 * (1 - t) ** 2 * t * Q1
            + 3 * (1 - t) * t**2 * Q2
            + t**3 * Q3
        )
        pts.append(q)

    return pts


def main():
    clear_scene()

    bm = bmesh.new()

    # 1. Main Sink Basin & Integrated Drain Assembly
    build_integrated_sink_basin(bm)

    # 2. Drain Strainer Pin Stem & Stopper Knob
    cx, cy, cz = 0.0, -0.045, -0.189
    add_quad_cylinder(
        bm,
        0.004,
        0.004,
        0.022,
        location=(cx, cy, cz + 0.002),
        grid_size=4,
    )
    add_quad_cylinder(
        bm,
        0.012,
        0.009,
        0.010,
        location=(cx, cy, cz + 0.024),
        grid_size=4,
    )

    # 3. Faucet Assembly (Base, Hub, Collar, Handle, Spout Tube, Aerator Nozzle)
    fx, fy, fz = 0.0, 0.18, 0.0

    # Base Escutcheon Ring
    add_quad_cylinder(
        bm, 0.034, 0.028, 0.014, location=(fx, fy, fz), grid_size=4
    )

    # Main Faucet Hub Body
    add_quad_cylinder(
        bm, 0.023, 0.023, 0.075, location=(fx, fy, fz + 0.014), grid_size=4
    )

    # Accent Collar Ring
    add_quad_cylinder(
        bm, 0.025, 0.025, 0.008, location=(fx, fy, fz + 0.089), grid_size=4
    )

    # Side Handle Mount Socket & Lever
    hx, hy, hz = fx + 0.021, fy, fz + 0.052
    add_quad_cylinder(
        bm,
        0.013,
        0.013,
        0.020,
        location=(hx, hy, hz),
        rotation=(0, math.pi / 2, 0),
        grid_size=4,
    )

    add_quad_cylinder(
        bm,
        0.007,
        0.004,
        0.095,
        location=(hx + 0.018, hy, hz + 0.035),
        rotation=(math.radians(-12), math.radians(65), 0),
        grid_size=4,
    )

    add_quad_cylinder(
        bm,
        0.007,
        0.003,
        0.010,
        location=(hx + 0.052, hy - 0.010, hz + 0.076),
        grid_size=4,
    )

    # Curved Gooseneck Spout
    spout_path = create_faucet_gooseneck_path()
    add_quad_tube_path(bm, spout_path, radius=0.013, grid_size=4)

    # Aerator Nozzle & Filter Disk at Spout Tip
    nozzle_pos = (fx, fy - 0.21, fz + 0.168)
    add_quad_cylinder(
        bm, 0.015, 0.014, 0.022, location=nozzle_pos, grid_size=4
    )
    add_quad_cylinder(
        bm,
        0.0125,
        0.0125,
        0.003,
        location=(fx, fy - 0.21, fz + 0.158),
        grid_size=4,
    )

    # 4. Soap Dispenser Assembly
    sx, sy, sz = -0.19, 0.18, 0.0
    add_quad_cylinder(
        bm, 0.019, 0.017, 0.008, location=(sx, sy, sz), grid_size=4
    )
    add_quad_cylinder(
        bm, 0.013, 0.013, 0.036, location=(sx, sy, sz + 0.008), grid_size=4
    )
    add_quad_cylinder(
        bm,
        0.0045,
        0.0035,
        0.055,
        location=(sx, sy - 0.024, sz + 0.038),
        rotation=(math.radians(80), 0, 0),
        grid_size=4,
    )

    # Create final mesh object
    mesh = bpy.data.meshes.new("KitchenSinkMesh")
    bm.to_mesh(mesh)
    bm.free()

    sink_obj = bpy.data.objects.new("Kitchen_Sink_Assembly", mesh)
    bpy.context.collection.objects.link(sink_obj)

    # Select and set smooth shading
    bpy.ops.object.select_all(action="DESELECT")
    sink_obj.select_set(True)
    bpy.context.view_layer.objects.active = sink_obj
    bpy.ops.object.shade_smooth()

    # Add Subdivision Surface Modifier for pristine smooth topology
    subsurf = sink_obj.modifiers.new("Subsurf", "SUBSURF")
    subsurf.levels = 2
    subsurf.render_levels = 2

    # Center origin to geometry bounds
    bpy.ops.object.origin_set(type="ORIGIN_GEOMETRY", center="BOUNDS")
    sink_obj.location = (0, 0, 0)


main()
