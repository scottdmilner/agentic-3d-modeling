import math
import bmesh
import bpy
from mathutils import Vector


def clear_scene():
    bpy.ops.object.select_all(action="SELECT")
    bpy.ops.object.delete(confirm=False)


def create_page_block():
    w = 0.142
    d = 0.220
    h = 0.024

    x_min = -0.050
    x_max = x_min + w
    y_min = -d / 2
    y_max = d / 2
    z_min = -h / 2
    z_max = h / 2

    mesh = bpy.data.meshes.new("PageBlockMesh")
    obj = bpy.data.objects.new("PageBlock", mesh)
    bpy.context.collection.objects.link(obj)

    bm = bmesh.new()

    z_segments = 24
    y_segments = 4
    x_segments = 12

    for iz in range(z_segments + 1):
        z_frac = iz / z_segments
        z = z_min + z_frac * h
        zn = z / (h / 2)
        curve_factor = 1.0 - zn * zn

        for iy in range(y_segments + 1):
            y_frac = iy / y_segments
            y = y_min + y_frac * d

            for ix in range(x_segments + 1):
                x_frac = ix / x_segments
                x = x_min + x_frac * (x_max - x_min)

                if ix == x_segments:
                    x -= 0.004 * curve_factor
                elif ix == 0:
                    x -= 0.005 * curve_factor

                bm.verts.new((x, y, z))

    bm.verts.ensure_lookup_table()

    nx = x_segments + 1
    ny = y_segments + 1

    def get_vert(ix, iy, iz):
        return bm.verts[iz * (nx * ny) + iy * nx + ix]

    for iz in range(z_segments):
        for iy in range(y_segments):
            for ix in range(x_segments):
                v000 = get_vert(ix, iy, iz)
                v100 = get_vert(ix + 1, iy, iz)
                v010 = get_vert(ix, iy + 1, iz)
                v110 = get_vert(ix + 1, iy + 1, iz)
                v001 = get_vert(ix, iy, iz + 1)
                v101 = get_vert(ix + 1, iy, iz + 1)
                v011 = get_vert(ix, iy + 1, iz + 1)
                v111 = get_vert(ix + 1, iy + 1, iz + 1)

                if iz == 0:
                    bm.faces.new((v000, v010, v110, v100))
                if iz == z_segments - 1:
                    bm.faces.new((v001, v101, v111, v011))
                if ix == 0:
                    bm.faces.new((v000, v001, v011, v010))
                if ix == x_segments - 1:
                    bm.faces.new((v100, v110, v111, v101))
                if iy == 0:
                    bm.faces.new((v000, v100, v101, v001))
                if iy == y_segments - 1:
                    bm.faces.new((v010, v011, v111, v110))

    bm.to_mesh(mesh)
    bm.free()
    return obj


def generate_cover_profile():
    pts = []
    pts.append((0.097, 0.0155))
    pts.append((-0.044, 0.0155))
    pts.append((-0.048, 0.0138))
    pts.append((-0.052, 0.0155))

    cx, cz = -0.052, 0.0
    rx_out, rz_out = 0.021, 0.0155
    steps = 10
    for i in range(1, steps):
        angle = (i / steps) * math.pi
        x = cx - rx_out * math.sin(angle)
        z = cz + rz_out * math.cos(angle)
        pts.append((x, z))

    pts.append((-0.052, -0.0155))
    pts.append((-0.048, -0.0138))
    pts.append((-0.044, -0.0155))
    pts.append((0.097, -0.0155))

    pts.append((0.098, -0.0145))
    pts.append((0.098, -0.0125))
    pts.append((0.097, -0.0120))

    pts.append((-0.044, -0.0120))

    rx_in, rz_in = 0.015, 0.0120
    for i in range(steps):
        angle = math.pi - (i / steps) * math.pi
        x = cx - rx_in * math.sin(angle)
        z = cz + rz_in * math.cos(angle)
        pts.append((x, z))

    pts.append((-0.044, 0.0120))
    pts.append((0.097, 0.0120))
    pts.append((0.098, 0.0125))
    pts.append((0.098, 0.0145))

    return pts


def create_cover():
    profile = generate_cover_profile()

    mesh = bpy.data.meshes.new("CoverMesh")
    obj = bpy.data.objects.new("Cover", mesh)
    bpy.context.collection.objects.link(obj)

    bm = bmesh.new()

    y_min = -0.114
    y_max = 0.114
    y_steps = 16
    n_prof = len(profile)

    vert_grid = []
    for iy in range(y_steps + 1):
        y_frac = iy / y_steps
        y = y_min + y_frac * (y_max - y_min)
        row = []
        for x, z in profile:
            v = bm.verts.new((x, y, z))
            row.append(v)
        vert_grid.append(row)

    bm.verts.ensure_lookup_table()

    for iy in range(y_steps):
        row1 = vert_grid[iy]
        row2 = vert_grid[iy + 1]
        for ip in range(n_prof):
            ip_next = (ip + 1) % n_prof
            v1 = row1[ip]
            v2 = row1[ip_next]
            v3 = row2[ip_next]
            v4 = row2[ip]
            bm.faces.new((v1, v2, v3, v4))

    bm.faces.new(vert_grid[0])
    bm.faces.new(list(reversed(vert_grid[-1])))

    bm.to_mesh(mesh)
    bm.free()

    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.mesh.normals_make_consistent(inside=False)
    bpy.ops.object.mode_set(mode="OBJECT")

    return obj


def create_spine_ribs():
    mesh = bpy.data.meshes.new("SpineRibsMesh")
    obj = bpy.data.objects.new("SpineRibs", mesh)
    bpy.context.collection.objects.link(obj)

    bm = bmesh.new()

    y_positions = [-0.07, -0.023, 0.023, 0.07]
    rib_width = 0.007
    rib_height = 0.0018

    cx, cz = -0.052, 0.0
    rx_out, rz_out = 0.021, 0.0155
    steps = 12

    for y_center in y_positions:
        y1 = y_center - rib_width / 2
        y2 = y_center + rib_width / 2

        arc_base = []
        arc_top = []

        for i in range(steps + 1):
            angle = (i / steps) * math.pi
            xb = cx - rx_out * math.sin(angle)
            zb = cz + rz_out * math.cos(angle)

            nx = -math.sin(angle)
            nz = math.cos(angle)
            length = math.sqrt(nx * nx + nz * nz)
            nx /= length
            nz /= length

            xt = xb + nx * rib_height
            zt = zb + nz * rib_height

            arc_base.append((xb, zb))
            arc_top.append((xt, zt))

        v_b1 = [bm.verts.new((x, y1, z)) for x, z in arc_base]
        v_t1 = [bm.verts.new((x, y1, z)) for x, z in arc_top]
        v_t2 = [bm.verts.new((x, y2, z)) for x, z in arc_top]
        v_b2 = [bm.verts.new((x, y2, z)) for x, z in arc_base]

        for i in range(steps):
            bm.faces.new((v_t1[i], v_t1[i + 1], v_t2[i + 1], v_t2[i]))
            bm.faces.new((v_b1[i], v_b1[i + 1], v_t1[i + 1], v_t1[i]))
            bm.faces.new((v_t2[i], v_t2[i + 1], v_b2[i + 1], v_b2[i]))
            if i == 0:
                bm.faces.new((v_b1[0], v_t1[0], v_t2[0], v_b2[0]))
            if i == steps - 1:
                bm.faces.new(
                    (v_b1[steps], v_b2[steps], v_t2[steps], v_t1[steps])
                )

    bm.to_mesh(mesh)
    bm.free()
    return obj


def create_headbands():
    mesh = bpy.data.meshes.new("HeadbandsMesh")
    obj = bpy.data.objects.new("Headbands", mesh)
    bpy.context.collection.objects.link(obj)

    bm = bmesh.new()

    y_locs = [-0.111, 0.111]
    r_tube = 0.0022
    cx, cz = -0.051, 0.0
    rx_in, rz_in = 0.014, 0.0115
    steps = 10
    tube_steps = 8

    for y_pos in y_locs:
        for i in range(steps):
            a1 = (i / steps) * math.pi
            a2 = ((i + 1) / steps) * math.pi

            x1, z1 = cx - rx_in * math.sin(a1), cz + rz_in * math.cos(a1)
            x2, z2 = cx - rx_in * math.sin(a2), cz + rz_in * math.cos(a2)

            xm, zm = (x1 + x2) / 2, (z1 + z2) / 2

            ring = []
            for j in range(tube_steps):
                ta = (j / tube_steps) * 2 * math.pi
                dx = r_tube * math.cos(ta)
                dy = r_tube * math.sin(ta)
                ring.append((xm + dx, y_pos + dy, zm))

            v_ring = [bm.verts.new(p) for p in ring]
            bm.faces.new(v_ring)

    bm.to_mesh(mesh)
    bm.free()
    return obj


def create_embossed_cover_details():
    mesh = bpy.data.meshes.new("EmbossMesh")
    obj = bpy.data.objects.new("Emboss", mesh)
    bpy.context.collection.objects.link(obj)

    bm = bmesh.new()

    z_top = 0.0156
    emboss_h = 0.0006
    line_w = 0.0025

    fx_min, fx_max = -0.035, 0.082
    fy_min, fy_max = -0.092, 0.092

    strips = [
        (fx_min, fy_min, fx_max, fy_min + line_w),
        (fx_min, fy_max - line_w, fx_max, fy_max),
        (fx_min, fy_min, fx_min + line_w, fy_max),
        (fx_max - line_w, fy_min, fx_max, fy_max),
    ]

    for x1, y1, x2, y2 in strips:
        v0 = bm.verts.new((x1, y1, z_top))
        v1 = bm.verts.new((x2, y1, z_top))
        v2 = bm.verts.new((x2, y2, z_top))
        v3 = bm.verts.new((x1, y2, z_top))

        v4 = bm.verts.new((x1, y1, z_top + emboss_h))
        v5 = bm.verts.new((x2, y1, z_top + emboss_h))
        v6 = bm.verts.new((x2, y2, z_top + emboss_h))
        v7 = bm.verts.new((x1, y2, z_top + emboss_h))

        bm.faces.new((v4, v5, v6, v7))
        bm.faces.new((v0, v1, v5, v4))
        bm.faces.new((v1, v2, v6, v5))
        bm.faces.new((v2, v3, v7, v6))
        bm.faces.new((v3, v0, v4, v7))

    corners = [
        (fx_min + 0.008, fy_min + 0.008),
        (fx_max - 0.008, fy_min + 0.008),
        (fx_min + 0.008, fy_max - 0.008),
        (fx_max - 0.008, fy_max - 0.008),
    ]
    for cx, cy in corners:
        s = 0.004
        v0 = bm.verts.new((cx - s, cy, z_top + emboss_h))
        v1 = bm.verts.new((cx, cy - s, z_top + emboss_h))
        v2 = bm.verts.new((cx + s, cy, z_top + emboss_h))
        v3 = bm.verts.new((cx, cy + s, z_top + emboss_h))
        bm.faces.new((v0, v1, v2, v3))

    bm.to_mesh(mesh)
    bm.free()
    return obj


def create_bookmark_ribbon():
    mesh = bpy.data.meshes.new("RibbonMesh")
    obj = bpy.data.objects.new("Ribbon", mesh)
    bpy.context.collection.objects.link(obj)

    bm = bmesh.new()

    width = 0.009
    thick = 0.0004

    path_pts = [
        (-0.020, 0.100, 0.010),
        (-0.020, 0.112, 0.013),
        (-0.015, 0.119, 0.017),
        (-0.005, 0.120, 0.018),
        (0.008, 0.116, 0.0165),
        (0.015, 0.105, 0.0161),
        (0.025, 0.070, 0.0160),
        (0.038, 0.020, 0.0160),
        (0.052, -0.030, 0.0160),
        (0.065, -0.085, 0.0162),
        (0.072, -0.115, 0.0140),
        (0.075, -0.125, 0.0020),
    ]

    steps = len(path_pts)
    verts_left = []
    verts_right = []

    for i in range(steps):
        p = Vector(path_pts[i])

        if i < steps - 1:
            tangent = (Vector(path_pts[i + 1]) - p).normalized()
        else:
            tangent = (p - Vector(path_pts[i - 1])).normalized()

        up = Vector((0, 0, 1))
        side = tangent.cross(up)
        if side.length < 0.001:
            side = Vector((1, 0, 0))
        else:
            side.normalize()

        p_left = p - side * (width / 2)
        p_right = p + side * (width / 2)

        vl = bm.verts.new((p_left.x, p_left.y, p_left.z))
        vr = bm.verts.new((p_right.x, p_right.y, p_right.z))

        verts_left.append(vl)
        verts_right.append(vr)

    bm.verts.ensure_lookup_table()

    for i in range(steps - 1):
        v1 = verts_left[i]
        v2 = verts_right[i]
        v3 = verts_right[i + 1]
        v4 = verts_left[i + 1]
        bm.faces.new((v1, v2, v3, v4))

    bm.to_mesh(mesh)
    bm.free()

    bpy.context.view_layer.objects.active = obj
    mod = obj.modifiers.new(name="Solidify", type="SOLIDIFY")
    mod.thickness = thick
    mod.offset = 0
    bpy.ops.object.modifier_apply(modifier="Solidify")

    return obj


def main():
    clear_scene()

    page_block = create_page_block()
    cover = create_cover()
    ribs = create_spine_ribs()
    headbands = create_headbands()
    emboss = create_embossed_cover_details()
    ribbon = create_bookmark_ribbon()

    objs = [page_block, cover, ribs, headbands, emboss, ribbon]

    if bpy.context.object and bpy.context.object.mode != "OBJECT":
        bpy.ops.object.mode_set(mode="OBJECT")

    bpy.ops.object.select_all(action="DESELECT")
    for o in objs:
        o.select_set(True)

    bpy.context.view_layer.objects.active = cover
    bpy.ops.object.join()

    book = bpy.context.view_layer.objects.active
    book.name = "ClosedBook"

    book.location.z += 0.0155
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)

    for poly in book.data.polygons:
        poly.use_smooth = True

    bev = book.modifiers.new(name="Bevel", type="BEVEL")
    bev.width = 0.0008
    bev.segments = 2
    bev.limit_method = "ANGLE"
    bev.angle_limit = math.radians(40)


main()
