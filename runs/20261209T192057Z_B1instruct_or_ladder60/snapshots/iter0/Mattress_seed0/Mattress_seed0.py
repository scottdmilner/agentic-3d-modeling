import math
import bmesh
import bpy


def clear_scene():
    """Clear default scene objects and orphan mesh data."""
    bpy.ops.object.select_all(action="SELECT")
    bpy.ops.object.delete(use_global=False)
    for mesh in bpy.data.meshes:
        bpy.data.meshes.remove(mesh)
    for material in bpy.data.materials:
        bpy.data.materials.remove(material)


def map_to_rounded_rect(u, v, width, length, r_corner):
    """Map normalized coordinates (u, v) in [-1, 1] to a rounded rectangle domain."""
    x_base = u * (width / 2.0)
    y_base = v * (length / 2.0)

    i_x = width / 2.0 - r_corner
    i_y = length / 2.0 - r_corner

    s_x = min(i_x, max(-i_x, x_base))
    s_y = min(i_y, max(-i_y, y_base))

    d_x = x_base - s_x
    d_y = y_base - s_y

    dist = math.hypot(d_x, d_y)
    if dist > 1e-7:
        angle = math.atan2(abs(d_y), abs(d_x))
        radial_square = r_corner / max(math.cos(angle), math.sin(angle))
        scale = r_corner / radial_square
        return s_x + d_x * scale, s_y + d_y * scale
    else:
        return s_x, s_y


def build_tuft_points(width, length, pitch_x, pitch_y):
    """Generate staggered grid points for mattress surface tufting."""
    tuft_points = []
    x_min, x_max = -width / 2.0 + 0.12, width / 2.0 - 0.12
    y_min, y_max = -length / 2.0 + 0.12, length / 2.0 - 0.12

    for k in range(-10, 11):
        for m in range(-20, 21):
            if (k + m) % 2 == 0:
                tx = k * pitch_x
                ty = m * (pitch_y / 2.0)
                if x_min <= tx <= x_max and y_min <= ty <= y_max:
                    tuft_points.append((tx, ty))
    return tuft_points


def get_surface_displacement(x, y, width, length, tuft_points, pitch_x, pitch_y):
    """Calculate Z-displacement for quilted padding, crown, and tuft indents."""
    margin_x, margin_y = 0.12, 0.12
    dist_edge_x = (width / 2.0) - abs(x)
    dist_edge_y = (length / 2.0) - abs(y)

    mask_x = min(1.0, max(0.0, dist_edge_x / margin_x))
    mask_y = min(1.0, max(0.0, dist_edge_y / margin_y))
    mask_x = mask_x * mask_x * (3.0 - 2.0 * mask_x)
    mask_y = mask_y * mask_y * (3.0 - 2.0 * mask_y)
    mask = mask_x * mask_y

    # Crown convexity
    z_crown = 0.012 * (1.0 - (x / (width / 2.0)) ** 2) * (1.0 - (y / (length / 2.0)) ** 2)

    # Diamond quilted pillow puffs
    kx = math.pi / pitch_x
    ky = math.pi / (pitch_y / 2.0)
    w1 = 0.5 + 0.5 * math.cos(kx * x + ky * y)
    w2 = 0.5 + 0.5 * math.cos(kx * x - ky * y)
    z_puff = 0.016 * ((w1 * w2) ** 0.8)

    # Localized tuft depressions
    z_tuft = 0.0
    r_tuft = 0.045
    depth_tuft = 0.024

    for tx, ty in tuft_points:
        d2 = (x - tx) ** 2 + (y - ty) ** 2
        if d2 < 0.04:
            d = math.sqrt(d2)
            w = math.exp(-((d / r_tuft) ** 2))
            z_tuft -= depth_tuft * w

    return mask * (z_crown + z_puff + z_tuft)


def add_tuft_button(bm, cx, cy, cz, radius=0.011, height=0.005, segments=10):
    """Create a tuft button cap inside the mattress indent."""
    v_center = bm.verts.new((cx, cy, cz + height))
    inner_ring = []
    outer_ring = []

    for s in range(segments):
        angle = 2.0 * math.pi * s / segments
        rx_in = cx + (radius * 0.5) * math.cos(angle)
        ry_in = cy + (radius * 0.5) * math.sin(angle)
        inner_ring.append(bm.verts.new((rx_in, ry_in, cz + height * 0.75)))

        rx_out = cx + radius * math.cos(angle)
        ry_out = cy + radius * math.sin(angle)
        outer_ring.append(bm.verts.new((rx_out, ry_out, cz)))

    for s in range(segments):
        s_next = (s + 1) % segments
        bm.faces.new((v_center, inner_ring[s], inner_ring[s_next]))
        bm.faces.new((inner_ring[s], outer_ring[s], outer_ring[s_next], inner_ring[s_next]))


def add_side_handle(bm, x_side, center_y, sign_x, strap_len=0.20, strap_h=0.036, arch_out=0.016):
    """Create a side fabric handle with end rivets on the long sides."""
    y_start = center_y - strap_len / 2.0
    steps_y = 10
    verts_top, verts_bot = [], []

    for i in range(steps_y + 1):
        t = i / steps_y
        y = y_start + t * strap_len
        x_offset = math.sin(t * math.pi) * arch_out
        x = x_side + sign_x * x_offset

        verts_top.append(bm.verts.new((x, y, strap_h / 2.0)))
        verts_bot.append(bm.verts.new((x, y, -strap_h / 2.0)))

    for i in range(steps_y):
        bm.faces.new((verts_top[i], verts_bot[i], verts_bot[i + 1], verts_top[i + 1]))

    # End rivets
    for y_rivet in [y_start + 0.014, y_start + strap_len - 0.014]:
        add_side_rivet(bm, x_side + sign_x * 0.002, y_rivet, 0.0, sign_x)


def add_side_rivet(bm, cx, cy, cz, sign_x, radius=0.009, height=0.004, segments=10):
    """Create a rivet cap for the side handles."""
    v_center = bm.verts.new((cx + sign_x * height, cy, cz))
    inner_ring, outer_ring = [], []

    for s in range(segments):
        angle = 2.0 * math.pi * s / segments
        ry_in = cy + (radius * 0.5) * math.cos(angle)
        rz_in = cz + (radius * 0.5) * math.sin(angle)
        inner_ring.append(bm.verts.new((cx + sign_x * height * 0.8, ry_in, rz_in)))

        ry_out = cy + radius * math.cos(angle)
        rz_out = cz + radius * math.sin(angle)
        outer_ring.append(bm.verts.new((cx, ry_out, rz_out)))

    for s in range(segments):
        s_next = (s + 1) % segments
        bm.faces.new((v_center, inner_ring[s], inner_ring[s_next]))
        bm.faces.new((inner_ring[s], outer_ring[s], outer_ring[s_next], inner_ring[s_next]))


def create_mattress():
    """Build the complete rectangular mattress model with clean quad topology."""
    clear_scene()

    width = 1.50
    length = 2.00
    height = 0.28
    r_corner = 0.08

    nx, ny = 36, 48
    pitch_x, pitch_y = 0.26, 0.26

    tuft_points = build_tuft_points(width, length, pitch_x, pitch_y)

    bm = bmesh.new()

    # 1. Top Cap Grid
    top_verts = {}
    for i in range(nx + 1):
        u = -1.0 + 2.0 * i / nx
        for j in range(ny + 1):
            v = -1.0 + 2.0 * j / ny
            x, y = map_to_rounded_rect(u, v, width, length, r_corner)
            dz = get_surface_displacement(x, y, width, length, tuft_points, pitch_x, pitch_y)
            top_verts[(i, j)] = bm.verts.new((x, y, height / 2.0 + dz))

    for i in range(nx):
        for j in range(ny):
            bm.faces.new((top_verts[(i, j)], top_verts[(i + 1, j)], top_verts[(i + 1, j + 1)], top_verts[(i, j + 1)]))

    # 2. Bottom Cap Grid
    bot_verts = {}
    for i in range(nx + 1):
        u = -1.0 + 2.0 * i / nx
        for j in range(ny + 1):
            v = -1.0 + 2.0 * j / ny
            x, y = map_to_rounded_rect(u, v, width, length, r_corner)
            dz = 0.4 * get_surface_displacement(x, y, width, length, tuft_points, pitch_x, pitch_y)
            bot_verts[(i, j)] = bm.verts.new((x, y, -height / 2.0 - dz))

    for i in range(nx):
        for j in range(ny):
            bm.faces.new((bot_verts[(i, j)], bot_verts[(i, j + 1)], bot_verts[(i + 1, j + 1)], bot_verts[(i + 1, j)]))

    # 3. Perimeter Order for Side Wall and Piping Rings
    perimeter_indices = []
    for i in range(nx):
        perimeter_indices.append((i, 0))
    for j in range(ny):
        perimeter_indices.append((nx, j))
    for i in range(nx, 0, -1):
        perimeter_indices.append((i, ny))
    for j in range(ny, 0, -1):
        perimeter_indices.append((0, j))

    num_p = len(perimeter_indices)

    # Precalculate outward 2D normals around perimeter
    perim_info = []
    for idx in range(num_p):
        ij = perimeter_indices[idx]
        ij_prev = perimeter_indices[(idx - 1) % num_p]
        ij_next = perimeter_indices[(idx + 1) % num_p]

        v_curr = top_verts[ij]
        v_prev = top_verts[ij_prev]
        v_next = top_verts[ij_next]

        x, y = v_curr.co.x, v_curr.co.y
        dx = v_next.co.x - v_prev.co.x
        dy = v_next.co.y - v_prev.co.y

        length_v = math.hypot(dx, dy)
        nx_val = dy / length_v if length_v > 1e-6 else 0.0
        ny_val = -dx / length_v if length_v > 1e-6 else 0.0

        perim_info.append((ij, x, y, nx_val, ny_val))

    # Side profile height and extrusion offset rings
    side_profile = [
        (+0.140, 0.000),  # Top perimeter edge
        (+0.142, 0.003),  # Top piping upper crease
        (+0.135, 0.014),  # Top piping peak roll
        (+0.128, 0.003),  # Top piping lower crease
        (+0.070, 0.001),  # Upper side panel
        (0.000, -0.003),  # Mid panel accent seam
        (-0.070, 0.001),  # Lower side panel
        (-0.128, 0.003),  # Bottom piping upper crease
        (-0.135, 0.014),  # Bottom piping peak roll
        (-0.142, 0.003),  # Bottom piping lower crease
        (-0.140, 0.000),  # Bottom perimeter edge
    ]

    ring_verts = []
    ring_verts.append([top_verts[ij] for (ij, x, y, nx_v, ny_v) in perim_info])

    for r_idx in range(1, len(side_profile) - 1):
        z_level, xy_off = side_profile[r_idx]
        curr_ring = []
        for idx in range(num_p):
            ij, x, y, nx_v, ny_v = perim_info[idx]
            v_new = bm.verts.new((x + nx_v * xy_off, y + ny_v * xy_off, z_level))
            curr_ring.append(v_new)
        ring_verts.append(curr_ring)

    ring_verts.append([bot_verts[ij] for (ij, x, y, nx_v, ny_v) in perim_info])

    # Stitch side wall rings
    for r_idx in range(len(side_profile) - 1):
        r_upper = ring_verts[r_idx]
        r_lower = ring_verts[r_idx + 1]

        for p in range(num_p):
            p_next = (p + 1) % num_p
            bm.faces.new((r_upper[p], r_lower[p], r_lower[p_next], r_upper[p_next]))

    # 4. Add Tuft Buttons on Top Surface
    for tx, ty in tuft_points:
        dz = get_surface_displacement(tx, ty, width, length, tuft_points, pitch_x, pitch_y)
        cz = height / 2.0 + dz - 0.002
        add_tuft_button(bm, tx, ty, cz)

    # 5. Add Side Handles on Long Sides
    for sign_x, x_pos in [(1.0, width / 2.0), (-1.0, -width / 2.0)]:
        for y_pos in [-0.45, 0.45]:
            add_side_handle(bm, x_pos, y_pos, sign_x)

    # Finalize BMesh geometry
    bm.normal_update()
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)

    mesh = bpy.data.meshes.new("MattressMesh")
    bm.to_mesh(mesh)
    bm.free()

    obj = bpy.data.objects.new("Mattress", mesh)
    bpy.context.collection.objects.link(obj)

    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)

    # Smooth shading
    bpy.ops.object.shade_smooth()

    # Subdivision surface modifier for organic soft cushions
    subsurf = obj.modifiers.new(name="Subdivision", type="SUBSURF")
    subsurf.levels = 2
    subsurf.render_levels = 2

    # 6. Light Mint-Green Material
    mat = bpy.data.materials.new(name="LightMintGreen")
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    principled = nodes.get("Principled BSDF")

    if principled:
        # Mint green hue in linear RGB
        principled.inputs["Base Color"].default_value = (0.40, 0.82, 0.70, 1.0)
        principled.inputs["Roughness"].default_value = 0.65

        if "Subsurface Weight" in principled.inputs:
            principled.inputs["Subsurface Weight"].default_value = 0.15
        elif "Subsurface" in principled.inputs:
            principled.inputs["Subsurface"].default_value = 0.15

        if "Subsurface Color" in principled.inputs:
            principled.inputs["Subsurface Color"].default_value = (0.48, 0.88, 0.76, 1.0)

        if "Sheen Weight" in principled.inputs:
            principled.inputs["Sheen Weight"].default_value = 0.4
        elif "Sheen" in principled.inputs:
            principled.inputs["Sheen"].default_value = 0.4

    obj.data.materials.append(mat)


create_mattress()
