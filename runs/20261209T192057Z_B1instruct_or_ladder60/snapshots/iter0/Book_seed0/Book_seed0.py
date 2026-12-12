import bpy
import bmesh
import math
from mathutils import Vector

# Clear default scene
bpy.ops.object.select_all(action='SELECT')
bpy.ops.object.delete(confirm=False)

def build_cover_mesh():
    mesh = bpy.data.meshes.new("BookCoverMesh")
    obj = bpy.data.objects.new("Book_Cover", mesh)
    bpy.context.collection.objects.link(obj)

    bm = bmesh.new()

    profile_outer = []
    profile_inner = []

    # 1. Top Board (X from 0.070 to -0.046)
    top_x_steps = [0.070, 0.050, 0.030, 0.010, -0.010, -0.030, -0.046]
    for x in top_x_steps:
        profile_outer.append((x, 0.0350))
        profile_inner.append((x, 0.0320))

    # 2. Top Groove (Hinge crease)
    groove_top = [(-0.049, 0.0338), (-0.052, 0.0332), (-0.055, 0.0345)]
    groove_top_in = [(-0.049, 0.0315), (-0.052, 0.0310), (-0.055, 0.0320)]
    for xo, zo in groove_top:
        profile_outer.append((xo, zo))
    for xi, zi in groove_top_in:
        profile_inner.append((xi, zi))

    # 3. Spine Arc (center X = -0.052, Z = 0.0175)
    r_out = 0.0170
    r_in = 0.0145
    cx, cz = -0.052, 0.0175
    n_spine_pts = 11
    spine_indices = []

    for k in range(n_spine_pts):
        angle = (math.pi * 0.46) - k * (math.pi * 0.92 / (n_spine_pts - 1))
        xo = cx - r_out * math.cos(angle)
        zo = cz + r_out * math.sin(angle)
        xi = cx - r_in * math.cos(angle)
        zi = cz + r_in * math.sin(angle)
        spine_indices.append(len(profile_outer))
        profile_outer.append((xo, zo))
        profile_inner.append((xi, zi))

    # 4. Bottom Groove
    groove_bot = [(-0.055, 0.0005), (-0.052, 0.0018), (-0.049, 0.0012)]
    groove_bot_in = [(-0.055, 0.0030), (-0.052, 0.0040), (-0.049, 0.0035)]
    for xo, zo in groove_bot:
        profile_outer.append((xo, zo))
    for xi, zi in groove_bot_in:
        profile_inner.append((xi, zi))

    # 5. Bottom Board
    bot_x_steps = [-0.046, -0.030, -0.010, 0.010, 0.030, 0.050, 0.070]
    for x in bot_x_steps:
        profile_outer.append((x, 0.0000))
        profile_inner.append((x, 0.0030))

    n_prof = len(profile_outer)

    # Y distribution along length of book
    n_y = 35
    y_min, y_max = -0.120, 0.120
    y_coords = [y_min + i * (y_max - y_min) / (n_y - 1) for i in range(n_y)]
    rib_y_centers = [-0.075, -0.025, 0.025, 0.075]

    verts_out = []
    verts_in = []

    for iy, y in enumerate(y_coords):
        row_o = []
        row_i = []
        for ip in range(n_prof):
            xo, zo = profile_outer[ip]
            xi, zi = profile_inner[ip]

            # Raised horizontal spine ribs
            if ip in spine_indices:
                min_dy = min(abs(y - ry) for ry in rib_y_centers)
                if min_dy < 0.0045:
                    rf = 0.5 * (1.0 + math.cos(math.pi * min_dy / 0.0045))
                    dx = xo - cx
                    dz = zo - cz
                    dist = math.hypot(dx, dz)
                    if dist > 1e-6:
                        xo += (dx / dist) * (0.0022 * rf)
                        zo += (dz / dist) * (0.0022 * rf)

            vo = bm.verts.new((xo, y, zo))
            vi = bm.verts.new((xi, y, zi))
            row_o.append(vo)
            row_i.append(vi)
        verts_out.append(row_o)
        verts_in.append(row_i)

    # Faces generation
    for iy in range(n_y - 1):
        for ip in range(n_prof - 1):
            # Outer surface quad
            bm.faces.new((verts_out[iy][ip], verts_out[iy + 1][ip], verts_out[iy + 1][ip + 1], verts_out[iy][ip + 1]))
            # Inner surface quad
            bm.faces.new((verts_in[iy][ip], verts_in[iy][ip + 1], verts_in[iy + 1][ip + 1], verts_in[iy + 1][ip]))

    # Front edge closures
    for iy in range(n_y - 1):
        # Top front edge
        bm.faces.new((verts_out[iy][0], verts_in[iy][0], verts_in[iy + 1][0], verts_out[iy + 1][0]))
        # Bottom front edge
        bm.faces.new((verts_out[iy][n_prof - 1], verts_out[iy + 1][n_prof - 1], verts_in[iy + 1][n_prof - 1], verts_in[iy][n_prof - 1]))

    # Y-end caps
    for ip in range(n_prof - 1):
        bm.faces.new((verts_out[0][ip], verts_out[0][ip + 1], verts_in[0][ip + 1], verts_in[0][ip]))
        bm.faces.new((verts_out[-1][ip], verts_in[-1][ip], verts_in[-1][ip + 1], verts_out[-1][ip + 1]))

    bm.to_mesh(mesh)
    bm.free()
    return obj

def build_pages_mesh():
    mesh = bpy.data.meshes.new("BookPagesMesh")
    obj = bpy.data.objects.new("Book_Pages", mesh)
    bpy.context.collection.objects.link(obj)

    bm = bmesh.new()

    nx, ny, nz = 16, 24, 24
    verts = [[[None for _ in range(nz + 1)] for _ in range(ny + 1)] for _ in range(nx + 1)]

    z_bottom, z_top = 0.0035, 0.0315
    y_min, y_max = -0.1150, 0.1150

    for iz in range(nz + 1):
        zr = iz / nz
        z = z_bottom + zr * (z_top - z_bottom)
        z_curve = math.sin(zr * math.pi)

        ridge = 0.0003 if (iz % 2 == 1 and 0 < iz < nz) else 0.0

        for iy in range(ny + 1):
            yr = iy / ny
            y = y_min + yr * (y_max - y_min)

            if iy == 0:
                y += ridge
            elif iy == ny:
                y -= ridge

            for ix in range(nx + 1):
                xr = ix / nx
                x_spine = -0.052 + 0.003 * z_curve
                x_front = 0.0650 - 0.0025 * z_curve
                x = x_spine + xr * (x_front - x_spine)

                if ix == nx:
                    x -= ridge

                verts[ix][iy][iz] = bm.verts.new((x, y, z))

    # Boundary faces only
    for ix in range(nx):
        for iy in range(ny):
            # Top (+Z)
            bm.faces.new((verts[ix][iy][nz], verts[ix + 1][iy][nz], verts[ix + 1][iy + 1][nz], verts[ix][iy + 1][nz]))
            # Bottom (-Z)
            bm.faces.new((verts[ix][iy][0], verts[ix][iy + 1][0], verts[ix + 1][iy + 1][0], verts[ix + 1][0][0]))

    for iy in range(ny):
        for iz in range(nz):
            # Front (+X)
            bm.faces.new((verts[nx][iy][iz], verts[nx][iy + 1][iz], verts[nx][iy + 1][iz + 1], verts[nx][iy][iz + 1]))
            # Back (-X)
            bm.faces.new((verts[0][iy][iz], verts[0][iy][iz + 1], verts[0][iy + 1][iz + 1], verts[0][iy + 1][iz]))

    for ix in range(nx):
        for iz in range(nz):
            # Top Y (+Y)
            bm.faces.new((verts[ix][ny][iz], verts[ix][ny][iz + 1], verts[ix + 1][ny][iz + 1], verts[ix + 1][ny][iz]))
            # Bottom Y (-Y)
            bm.faces.new((verts[ix][0][iz], verts[ix + 1][0][iz], verts[ix + 1][0][iz + 1], verts[ix][0][iz + 1]))

    bm.to_mesh(mesh)
    bm.free()
    return obj

def build_bookmark_mesh():
    mesh = bpy.data.meshes.new("BookmarkMesh")
    obj = bpy.data.objects.new("Book_Bookmark", mesh)
    bpy.context.collection.objects.link(obj)

    bm = bmesh.new()

    ctrl_pts = [
        Vector((0.005, 0.090, 0.020)),
        Vector((0.012, 0.115, 0.033)),
        Vector((0.015, 0.124, 0.037)),
        Vector((0.005, 0.118, 0.037)),
        Vector((-0.015, 0.070, 0.0362)),
        Vector((-0.025, 0.000, 0.0362)),
        Vector((-0.020, -0.070, 0.0360)),
        Vector((-0.005, -0.118, 0.0355)),
        Vector((0.012, -0.132, 0.018)),
        Vector((0.025, -0.142, 0.004)),
        Vector((0.038, -0.150, 0.0004))
    ]

    n_samples = 40
    path = []
    n_cp = len(ctrl_pts)
    for i in range(n_samples):
        t = i / (n_samples - 1) * (n_cp - 1)
        idx = int(t)
        frac = t - idx
        if idx >= n_cp - 1:
            idx = n_cp - 2
            frac = 1.0

        p0 = ctrl_pts[max(0, idx - 1)]
        p1 = ctrl_pts[idx]
        p2 = ctrl_pts[min(n_cp - 1, idx + 1)]
        p3 = ctrl_pts[min(n_cp - 1, idx + 2)]

        tt = frac * frac
        ttt = tt * frac
        pt = 0.5 * ((2 * p1) +
                    (-p0 + p2) * frac +
                    (2 * p0 - 5 * p1 + 4 * p2 - p3) * tt +
                    (-p0 + 3 * p1 - 3 * p2 + p3) * ttt)
        path.append(pt)

    width = 0.0075
    thick = 0.0006

    slices = []
    for i in range(n_samples):
        p = path[i]
        tangent = (path[i + 1] - p).normalized() if i < n_samples - 1 else (p - path[i - 1]).normalized()

        up = Vector((0, 0, 1))
        binormal = tangent.cross(up)
        if binormal.length < 1e-4:
            binormal = Vector((1, 0, 0))
        else:
            binormal = binormal.normalized()

        normal = binormal.cross(tangent).normalized()

        hw = width * 0.5
        ht = thick * 0.5

        v0 = bm.verts.new(p + binormal * hw + normal * ht)
        v1 = bm.verts.new(p - binormal * hw + normal * ht)
        v2 = bm.verts.new(p - binormal * hw - normal * ht)
        v3 = bm.verts.new(p + binormal * hw - normal * ht)

        slices.append((v0, v1, v2, v3))

    for i in range(n_samples - 1):
        s1 = slices[i]
        s2 = slices[i + 1]
        for k in range(4):
            k_next = (k + 1) % 4
            bm.faces.new((s1[k], s1[k_next], s2[k_next], s2[k]))

    bm.faces.new((slices[0][3], slices[0][2], slices[0][1], slices[0][0]))
    bm.faces.new((slices[-1][0], slices[-1][1], slices[-1][2], slices[-1][3]))

    bm.to_mesh(mesh)
    bm.free()
    return obj

def build_headbands_mesh():
    mesh = bpy.data.meshes.new("HeadbandsMesh")
    obj = bpy.data.objects.new("Book_Headbands", mesh)
    bpy.context.collection.objects.link(obj)

    bm = bmesh.new()

    for y_sign in [1.0, -1.0]:
        y_center = y_sign * 0.1152
        n_arc = 12
        r_outer = 0.0022

        for i in range(n_arc):
            t1 = i / n_arc
            t2 = (i + 1) / n_arc

            z1 = 0.0040 + t1 * (0.0310 - 0.0040)
            z2 = 0.0040 + t2 * (0.0310 - 0.0040)

            z_curve1 = math.sin(t1 * math.pi)
            z_curve2 = math.sin(t2 * math.pi)

            x1 = -0.052 + 0.003 * z_curve1
            x2 = -0.052 + 0.003 * z_curve2

            y1 = y_center
            y2 = y_center + y_sign * 0.0025

            v0 = bm.verts.new((x1 - r_outer, y1, z1))
            v1 = bm.verts.new((x1, y1, z1))
            v2 = bm.verts.new((x2, y1, z2))
            v3 = bm.verts.new((x2 - r_outer, y1, z2))

            v0_b = bm.verts.new((x1 - r_outer, y2, z1))
            v1_b = bm.verts.new((x1, y2, z1))
            v2_b = bm.verts.new((x2, y2, z2))
            v3_b = bm.verts.new((x2 - r_outer, y2, z2))

            bm.faces.new((v0, v1, v2, v3))
            bm.faces.new((v3_b, v2_b, v1_b, v0_b))
            bm.faces.new((v0, v3, v3_b, v0_b))
            bm.faces.new((v1, v1_b, v2_b, v2))

    bm.to_mesh(mesh)
    bm.free()
    return obj

# Build components
cover_obj = build_cover_mesh()
pages_obj = build_pages_mesh()
bookmark_obj = build_bookmark_mesh()
headbands_obj = build_headbands_mesh()

# Join components into one final mesh
parts = [cover_obj, pages_obj, bookmark_obj, headbands_obj]
bpy.ops.object.select_all(action='DESELECT')
for p in parts:
    p.select_set(True)

bpy.context.view_layer.objects.active = cover_obj
bpy.ops.object.join()

book_obj = bpy.context.active_object
book_obj.name = "Hardcover_Book"

# Smooth shading for faces
for poly in book_obj.data.polygons:
    poly.use_smooth = True
