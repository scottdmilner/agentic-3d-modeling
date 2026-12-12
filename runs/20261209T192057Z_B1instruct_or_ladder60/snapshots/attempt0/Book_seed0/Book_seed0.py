import bpy
import bmesh
import math
from mathutils import Vector

# Clear existing scene
bpy.ops.object.select_all(action='SELECT')
bpy.ops.object.delete(confirm=False)


def build_cover():
    mesh = bpy.data.meshes.new("BookCoverMesh")
    obj = bpy.data.objects.new("Book_Cover", mesh)
    bpy.context.collection.objects.link(obj)

    bm = bmesh.new()

    # 2D cross-section profile pairs (outer_xz, inner_xz)
    profile_pairs = [
        # Top board
        ((0.080, 0.0360), (0.080, 0.0330)),
        ((0.060, 0.0360), (0.060, 0.0330)),
        ((0.030, 0.0360), (0.030, 0.0330)),
        ((0.000, 0.0360), (0.000, 0.0330)),
        ((-0.030, 0.0360), (-0.030, 0.0330)),
        ((-0.050, 0.0360), (-0.050, 0.0330)),
        ((-0.060, 0.0360), (-0.060, 0.0330)),
        # Top groove
        ((-0.063, 0.0345), (-0.063, 0.0320)),
        ((-0.066, 0.0340), (-0.066, 0.0315)),
        ((-0.069, 0.0360), (-0.069, 0.0330)),
        # Spine curve
        ((-0.074, 0.0348), (-0.072, 0.0320)),
        ((-0.079, 0.0270), (-0.076, 0.0255)),
        ((-0.082, 0.0180), (-0.078, 0.0180)),
        ((-0.079, 0.0090), (-0.076, 0.0105)),
        ((-0.074, 0.0012), (-0.072, 0.0040)),
        # Bottom groove
        ((-0.069, 0.0000), (-0.069, 0.0030)),
        ((-0.066, 0.0020), (-0.066, 0.0045)),
        ((-0.063, 0.0015), (-0.063, 0.0040)),
        # Bottom board
        ((-0.060, 0.0000), (-0.060, 0.0030)),
        ((-0.050, 0.0000), (-0.050, 0.0030)),
        ((-0.030, 0.0000), (-0.030, 0.0030)),
        ((0.000, 0.0000), (0.000, 0.0030)),
        ((0.030, 0.0000), (0.030, 0.0030)),
        ((0.060, 0.0000), (0.060, 0.0030)),
        ((0.080, 0.0000), (0.080, 0.0030)),
    ]

    num_y = 41
    y_coords = [-0.120 + i * (0.240 / (num_y - 1)) for i in range(num_y)]
    y_bands = [-0.070, -0.023, 0.023, 0.070]

    verts_out = []
    verts_in = []

    for y in y_coords:
        row_out = []
        row_in = []
        for p_idx, (out_xz, in_xz) in enumerate(profile_pairs):
            xo, zo = out_xz
            xi, zi = in_xz

            # Raised bands on spine outer surface
            if 10 <= p_idx <= 14:
                min_dy = min(abs(y - y_b) for y_b in y_bands)
                if min_dy < 0.004:
                    factor = 0.5 * (1.0 + math.cos(math.pi * min_dy / 0.004))
                    dir_vec = Vector((xo - (-0.066), 0.0, zo - 0.018)).normalized()
                    offset = dir_vec * (0.0022 * factor)
                    xo += offset.x
                    zo += offset.z

            vo = bm.verts.new((xo, y, zo))
            vi = bm.verts.new((xi, y, zi))
            row_out.append(vo)
            row_in.append(vi)
        verts_out.append(row_out)
        verts_in.append(row_in)

    num_p = len(profile_pairs)

    # Create quad faces along Y and cross section profile
    for y in range(num_y - 1):
        for p in range(num_p - 1):
            # Outer surface
            bm.faces.new((verts_out[y][p], verts_out[y + 1][p], verts_out[y + 1][p + 1], verts_out[y][p + 1]))
            # Inner surface
            bm.faces.new((verts_in[y][p], verts_in[y][p + 1], verts_in[y + 1][p + 1], verts_in[y + 1][p]))

    # Front lip edge closures
    for y in range(num_y - 1):
        # Top front edge
        bm.faces.new((verts_out[y][0], verts_in[y][0], verts_in[y + 1][0], verts_out[y + 1][0]))
        # Bottom front edge
        bm.faces.new((verts_out[y][num_p - 1], verts_out[y + 1][num_p - 1], verts_in[y + 1][num_p - 1], verts_in[y][num_p - 1]))

    # Caps for board top/bottom edges (Y bounds)
    for p in range(6):
        bm.faces.new((verts_out[0][p], verts_out[0][p + 1], verts_in[0][p + 1], verts_in[0][p]))
        bm.faces.new((verts_out[-1][p], verts_in[-1][p], verts_in[-1][p + 1], verts_out[-1][p + 1]))

    for p in range(18, num_p - 1):
        bm.faces.new((verts_out[0][p], verts_out[0][p + 1], verts_in[0][p + 1], verts_in[0][p]))
        bm.faces.new((verts_out[-1][p], verts_in[-1][p], verts_in[-1][p + 1], verts_out[-1][p + 1]))

    # Debossed border frame on top cover
    bm.faces.ensure_lookup_table()
    frame_faces = []
    for f in bm.faces:
        if f.normal.z > 0.8:
            center = f.calc_center()
            if -0.045 <= center.x <= 0.055 and -0.085 <= center.y <= 0.085:
                frame_faces.append(f)

    if frame_faces:
        res = bmesh.ops.inset_region(bm, faces=frame_faces, thickness=0.005, use_boundary=True)
        inner_faces = [f for f in res['faces'] if f.normal.z > 0.8]
        if inner_faces:
            bmesh.ops.extrude_face_region(bm, faces=inner_faces)
            extruded_verts = list(set(v for f in inner_faces for v in f.verts))
            bmesh.ops.translate(bm, vec=(0, 0, -0.0008), verts=extruded_verts)

    bm.to_mesh(mesh)
    bm.free()
    return obj


def build_pages():
    mesh = bpy.data.meshes.new("BookPagesMesh")
    obj = bpy.data.objects.new("Book_Pages", mesh)
    bpy.context.collection.objects.link(obj)

    bm = bmesh.new()

    nx, ny, nz = 16, 24, 28
    verts = [[[None for _ in range(nz + 1)] for _ in range(ny + 1)] for _ in range(nx + 1)]

    for iz in range(nz + 1):
        z_ratio = iz / nz
        z = 0.0035 + z_ratio * 0.0290
        z_factor = math.sin(z_ratio * math.pi)

        is_ridge = (iz % 2 == 1) and (0 < iz < nz)
        ridge = 0.0004 if is_ridge else 0.0

        for iy in range(ny + 1):
            y_ratio = iy / ny
            y = -0.1160 + y_ratio * 0.2320

            if iy == 0:
                y += ridge
            elif iy == ny:
                y -= ridge

            for ix in range(nx + 1):
                x_ratio = ix / nx
                x_min = -0.064 - 0.002 * z_factor
                x_max = 0.075 - 0.004 * z_factor
                x = x_min + x_ratio * (x_max - x_min)

                if ix == nx:
                    x -= ridge

                verts[ix][iy][iz] = bm.verts.new((x, y, z))

    # Boundary faces for solid page block
    for ix in range(nx):
        for iy in range(ny):
            bm.faces.new((verts[ix][iy][nz], verts[ix + 1][iy][nz], verts[ix + 1][iy + 1][nz], verts[ix][iy + 1][nz]))
            bm.faces.new((verts[ix][iy][0], verts[ix][iy + 1][0], verts[ix + 1][iy + 1][0], verts[ix + 1][0][0]))

    for iy in range(ny):
        for iz in range(nz):
            bm.faces.new((verts[nx][iy][iz], verts[nx][iy + 1][iz], verts[nx][iy + 1][iz + 1], verts[nx][iy][iz + 1]))
            bm.faces.new((verts[0][iy][iz], verts[0][iy][iz + 1], verts[0][iy + 1][iz + 1], verts[0][iy + 1][iz]))

    for ix in range(nx):
        for iz in range(nz):
            bm.faces.new((verts[ix][ny][iz], verts[ix][ny][iz + 1], verts[ix + 1][ny][iz + 1], verts[ix + 1][ny][iz]))
            bm.faces.new((verts[ix][0][iz], verts[ix + 1][0][iz], verts[ix + 1][0][iz + 1], verts[ix][0][iz + 1]))

    bm.to_mesh(mesh)
    bm.free()
    return obj


def build_headband(y_pos):
    mesh = bpy.data.meshes.new("HeadbandMesh")
    obj = bpy.data.objects.new("Book_Headband", mesh)
    bpy.context.collection.objects.link(obj)

    bm = bmesh.new()

    n_arc = 12
    width = 0.0025

    for i in range(n_arc):
        t1 = i / n_arc
        t2 = (i + 1) / n_arc

        z1 = 0.0035 + t1 * 0.0290
        z2 = 0.0035 + t2 * 0.0290

        zf1 = math.sin(t1 * math.pi)
        zf2 = math.sin(t2 * math.pi)

        x1 = -0.064 - 0.002 * zf1
        x2 = -0.064 - 0.002 * zf2

        v1 = bm.verts.new((x1, y_pos, z1))
        v2 = bm.verts.new((x2, y_pos, z2))

        y_end = y_pos + (width if y_pos > 0 else -width)
        v3 = bm.verts.new((x2, y_end, z2))
        v4 = bm.verts.new((x1, y_end, z1))

        bm.faces.new((v1, v2, v3, v4))

    # Add thickness to headband
    res = bmesh.ops.extrude_face_region(bm, faces=bm.faces[:])
    extruded_verts = [v for v in res['geom'] if isinstance(v, bmesh.types.BMVert)]
    bmesh.ops.translate(bm, vec=(-0.0015, 0, 0), verts=extruded_verts)

    bm.to_mesh(mesh)
    bm.free()
    return obj


def build_bookmark():
    mesh = bpy.data.meshes.new("BookmarkMesh")
    obj = bpy.data.objects.new("Book_Bookmark", mesh)
    bpy.context.collection.objects.link(obj)

    bm = bmesh.new()

    ctrl_pts = [
        Vector((-0.060, 0.115, 0.028)),
        Vector((-0.040, 0.123, 0.035)),
        Vector((-0.010, 0.118, 0.0375)),
        Vector((0.012, 0.075, 0.0365)),
        Vector((0.038, 0.000, 0.0365)),
        Vector((0.060, -0.075, 0.0365)),
        Vector((0.076, -0.115, 0.034)),
        Vector((0.086, -0.126, 0.015)),
        Vector((0.090, -0.132, -0.002))
    ]

    n_samples = 32
    path = []
    num_cp = len(ctrl_pts)
    for i in range(n_samples):
        t = i / (n_samples - 1) * (num_cp - 1)
        idx = int(t)
        frac = 1.0 if idx >= num_cp - 1 else t - idx
        idx = min(idx, num_cp - 2)

        p0 = ctrl_pts[max(0, idx - 1)]
        p1 = ctrl_pts[idx]
        p2 = ctrl_pts[min(num_cp - 1, idx + 1)]
        p3 = ctrl_pts[min(num_cp - 1, idx + 2)]

        tt = frac * frac
        ttt = tt * frac
        pt = 0.5 * ((2 * p1) +
                    (-p0 + p2) * frac +
                    (2 * p0 - 5 * p1 + 4 * p2 - p3) * tt +
                    (-p0 + 3 * p1 - 3 * p2 + p3) * ttt)
        path.append(pt)

    ribbon_w = 0.007
    ribbon_t = 0.0005

    prev_v_left = None
    prev_v_right = None

    for i, p in enumerate(path):
        tangent = (path[i + 1] - p).normalized() if i < len(path) - 1 else (p - path[i - 1]).normalized()
        up = Vector((0, 0, 1)) if p.z > 0.020 else Vector((1, 0, 0))

        binormal = tangent.cross(up).normalized()
        if binormal.length == 0:
            binormal = Vector((0, 1, 0))

        v_left = bm.verts.new(p - binormal * (ribbon_w * 0.5))
        v_right = bm.verts.new(p + binormal * (ribbon_w * 0.5))

        if prev_v_left and prev_v_right:
            bm.faces.new((prev_v_left, prev_v_right, v_right, v_left))

        prev_v_left = v_left
        prev_v_right = v_right

    res = bmesh.ops.extrude_face_region(bm, faces=bm.faces[:])
    extruded_verts = [v for v in res['geom'] if isinstance(v, bmesh.types.BMVert)]
    bmesh.ops.translate(bm, vec=(0, 0, ribbon_t), verts=extruded_verts)

    bm.to_mesh(mesh)
    bm.free()
    return obj


# Generate all parts
cover_obj = build_cover()
pages_obj = build_pages()
hb1_obj = build_headband(0.1162)
hb2_obj = build_headband(-0.1162)
bookmark_obj = build_bookmark()

# Join parts into a single coherent book object
parts = [cover_obj, pages_obj, hb1_obj, hb2_obj, bookmark_obj]
bpy.ops.object.select_all(action='DESELECT')
for p in parts:
    if p:
        p.select_set(True)

bpy.context.view_layer.objects.active = cover_obj
bpy.ops.object.join()

final_book = bpy.context.active_object
final_book.name = "Book"

# Apply smooth shading to polygons
for poly in final_book.data.polygons:
    poly.use_smooth = True
