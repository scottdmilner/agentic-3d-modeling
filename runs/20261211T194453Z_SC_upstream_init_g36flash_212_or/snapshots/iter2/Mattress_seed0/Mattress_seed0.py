import bpy
import bmesh
import math
from mathutils import Vector

def reset_scene():
    bpy.ops.object.select_all(action='SELECT')
    bpy.ops.object.delete()

def round_coords(x_raw, y_raw, max_w, max_l, r):
    w = max_w - r
    l = max_l - r
    dx = max(0.0, abs(x_raw) - w)
    dy = max(0.0, abs(y_raw) - l)
    if dx > 0 and dy > 0:
        dist = math.sqrt(dx * dx + dy * dy)
        if dist > 0:
            scale = r / dist
            x = math.copysign(w + dx * scale, x_raw)
            y = math.copysign(l + dy * scale, y_raw)
            return x, y
    return x_raw, y_raw

def calculate_top_z(x, y, H, W, L):
    margin_x = 0.08
    margin_y = 0.08
    fx = max(0.0, min(1.0, (W / 2.0 - margin_x - abs(x)) / 0.12))
    fy = max(0.0, min(1.0, (L / 2.0 - margin_y - abs(y)) / 0.12))
    fade = fx * fy

    # Diamond grid quilt relief
    qx = math.cos(x * math.pi / 0.20)
    qy = math.cos(y * math.pi / 0.20)
    quilt = 0.012 * (qx * qy)

    # Tufting dimples
    tuft_x = [-0.60, -0.30, 0.0, 0.30, 0.60]
    tuft_y = [-0.80, -0.40, 0.0, 0.40, 0.80]

    d_min = 1e6
    for tx in tuft_x:
        for ty in tuft_y:
            d = math.sqrt((x - tx) ** 2 + (y - ty) ** 2)
            if d < d_min:
                d_min = d

    dip = -0.025 * math.exp(-((d_min / 0.05) ** 2))

    return H + fade * (quilt + dip)

def calculate_bot_z(x, y, W, L):
    return 0.0

def get_rounded_rect_path(width, length, r, num_points=120):
    w = width / 2.0 - r
    l = length / 2.0 - r
    points = []
    n_corner = num_points // 4
    corners = [
        (w, l, 0.0, math.pi / 2.0),
        (-w, l, math.pi / 2.0, math.pi),
        (-w, -l, math.pi, 3.0 * math.pi / 2.0),
        (w, -l, 3.0 * math.pi / 2.0, 2.0 * math.pi)
    ]
    for cx, cy, start_a, end_a in corners:
        for i in range(n_corner):
            a = start_a + (end_a - start_a) * (i / n_corner)
            px = cx + r * math.cos(a)
            py = cy + r * math.sin(a)
            points.append(Vector((px, py, 0.0)))
    return points

def create_piping_ring(bm, path_points, cord_radius=0.012, num_seg=10):
    n_pts = len(path_points)
    rings_verts = []
    up_ref = Vector((0, 0, 1))

    for i in range(n_pts):
        p = path_points[i]
        p_prev = path_points[(i - 1) % n_pts]
        p_next = path_points[(i + 1) % n_pts]

        tangent = (p_next - p_prev).normalized()
        normal = tangent.cross(up_ref).normalized()
        if normal.length < 1e-4:
            normal = Vector((1, 0, 0))
        binormal = tangent.cross(normal).normalized()

        ring = []
        for j in range(num_seg):
            angle = 2.0 * math.pi * j / num_seg
            offset = (math.cos(angle) * normal + math.sin(angle) * binormal) * cord_radius
            v = bm.verts.new(p + offset)
            ring.append(v)
        rings_verts.append(ring)

    for i in range(n_pts):
        i_next = (i + 1) % n_pts
        ring1 = rings_verts[i]
        ring2 = rings_verts[i_next]
        for j in range(num_seg):
            j_next = (j + 1) % num_seg
            bm.faces.new([ring1[j], ring2[j], ring2[j_next], ring1[j_next]])

def build_mattress():
    reset_scene()

    W = 1.6
    L = 2.0
    H = 0.28
    R_corner = 0.12

    nx = 80
    ny = 100

    # Rich mint-green fabric material
    mint_mat = bpy.data.materials.new(name="MintGreenFabric")
    mint_mat.use_nodes = True
    bsdf = mint_mat.node_tree.nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs["Base Color"].default_value = (0.22, 0.62, 0.45, 1.0)
        bsdf.inputs["Roughness"].default_value = 0.6

    root_obj = bpy.data.objects.new("Mattress_Assembly", None)
    bpy.context.collection.objects.link(root_obj)

    # 1. Main Slab Mesh
    bm = bmesh.new()
    top_grid = []
    bot_grid = []

    for i in range(nx + 1):
        top_row = []
        bot_row = []
        u = i / nx
        x_raw = -W / 2.0 + u * W
        for j in range(ny + 1):
            v = j / ny
            y_raw = -L / 2.0 + v * L

            x, y = round_coords(x_raw, y_raw, W / 2.0, L / 2.0, R_corner)

            zt = calculate_top_z(x, y, H, W, L)
            zb = calculate_bot_z(x, y, W, L)

            vt = bm.verts.new(Vector((x, y, zt)))
            vb = bm.verts.new(Vector((x, y, zb)))

            top_row.append(vt)
            bot_row.append(vb)
        top_grid.append(top_row)
        bot_grid.append(bot_row)

    # Top grid faces
    for i in range(nx):
        for j in range(ny):
            bm.faces.new([
                top_grid[i][j],
                top_grid[i + 1][j],
                top_grid[i + 1][j + 1],
                top_grid[i][j + 1]
            ])

    # Bottom grid faces
    for i in range(nx):
        for j in range(ny):
            bm.faces.new([
                bot_grid[i][j],
                bot_grid[i][j + 1],
                bot_grid[i + 1][j + 1],
                bot_grid[i + 1][j]
            ])

    # Side walls
    perim_indices = []
    for i in range(nx):
        perim_indices.append((i, 0))
    for j in range(ny):
        perim_indices.append((nx, j))
    for i in range(nx, 0, -1):
        perim_indices.append((i, ny))
    for j in range(ny, 0, -1):
        perim_indices.append((0, j))

    n_perim = len(perim_indices)
    for k in range(n_perim):
        k_next = (k + 1) % n_perim
        i1, j1 = perim_indices[k]
        i2, j2 = perim_indices[k_next]

        v_top1 = top_grid[i1][j1]
        v_top2 = top_grid[i2][j2]
        v_bot1 = bot_grid[i1][j1]
        v_bot2 = bot_grid[i2][j2]

        bm.faces.new([v_top1, v_top2, v_bot2, v_bot1])

    bm.normal_update()

    mesh_slab = bpy.data.meshes.new("MattressSlabMesh")
    bm.to_mesh(mesh_slab)
    bm.free()

    slab_obj = bpy.data.objects.new("Mattress_Slab", mesh_slab)
    bpy.context.collection.objects.link(slab_obj)
    slab_obj.parent = root_obj
    slab_obj.data.materials.append(mint_mat)

    subd = slab_obj.modifiers.new(name="Subsurf", type='SUBSURF')
    subd.levels = 1
    subd.render_levels = 2

    for p in slab_obj.data.polygons:
        p.use_smooth = True

    # 2. Piping Cords (Top and Bottom)
    piping_levels = [
        (H, 0.012, 1.001),
        (0.002, 0.012, 1.001)
    ]

    for idx, (z_lev, r_cord, scale_xy) in enumerate(piping_levels):
        bm_pipe = bmesh.new()
        path = get_rounded_rect_path(W * scale_xy, L * scale_xy, R_corner, num_points=120)
        for p_idx in range(len(path)):
            path[p_idx].z = z_lev

        create_piping_ring(bm_pipe, path, cord_radius=r_cord, num_seg=10)
        bm_pipe.normal_update()

        mesh_pipe = bpy.data.meshes.new(f"PipingMesh_{idx}")
        bm_pipe.to_mesh(mesh_pipe)
        bm_pipe.free()

        pipe_obj = bpy.data.objects.new(f"Mattress_Piping_{idx}", mesh_pipe)
        bpy.context.collection.objects.link(pipe_obj)
        pipe_obj.parent = root_obj
        pipe_obj.data.materials.append(mint_mat)

        for p in pipe_obj.data.polygons:
            p.use_smooth = True

    # 3. Tuft Buttons
    tuft_x = [-0.60, -0.30, 0.0, 0.30, 0.60]
    tuft_y = [-0.80, -0.40, 0.0, 0.40, 0.80]

    for b_idx, tx in enumerate(tuft_x):
        for b_idy, ty in enumerate(tuft_y):
            tz = calculate_top_z(tx, ty, H, W, L) - 0.002
            bpy.ops.mesh.primitive_uv_sphere_add(
                radius=0.014,
                location=(tx, ty, tz),
                segments=12,
                ring_count=8
            )
            btn = bpy.context.active_object
            btn.name = f"TuftButton_{b_idx}_{b_idy}"
            btn.scale = (1.0, 1.0, 0.4)
            btn.parent = root_obj
            btn.data.materials.append(mint_mat)
            for p in btn.data.polygons:
                p.use_smooth = True

    # Balanced lighting to show color and depth without overexposure
    key_light = bpy.data.lights.new(name="KeyLight", type='SUN')
    key_light.energy = 1.2
    key_light_obj = bpy.data.objects.new("KeyLight", key_light)
    bpy.context.collection.objects.link(key_light_obj)
    key_light_obj.location = Vector((3.0, -2.0, 4.0))
    key_light_obj.rotation_euler = (math.radians(45), math.radians(15), math.radians(30))

    fill_light = bpy.data.lights.new(name="FillLight", type='SUN')
    fill_light.energy = 0.5
    fill_light_obj = bpy.data.objects.new("FillLight", fill_light)
    bpy.context.collection.objects.link(fill_light_obj)
    fill_light_obj.location = Vector((-3.0, 2.0, 3.0))
    fill_light_obj.rotation_euler = (math.radians(60), math.radians(-20), math.radians(-120))

build_mattress()