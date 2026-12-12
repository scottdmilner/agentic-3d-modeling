import math
import bmesh
import mathutils
import bpy

# Clear scene objects and meshes
for obj in list(bpy.data.objects):
    bpy.data.objects.remove(obj, do_unlink=True)

for mesh in list(bpy.data.meshes):
    bpy.data.meshes.remove(mesh, do_unlink=True)

bpy.context.scene.cursor.location = (0, 0, 0)

# Book Dimensions & Parameters
cover_half_len = 0.115      # Book length Y: -0.115 to +0.115 (23 cm)
spine_center_x = -0.064
spine_rx = 0.018            # Spine curvature radius X
spine_rz = 0.016            # Spine height radius Z
cover_z = 0.016             # Half-height of page block area
hinge_x = -0.054            # X position of cover hinge/crease
front_x = 0.085             # X position of cover front edge
z_lift = cover_z + 0.003    # Lift so book rests flat on Z = 0 plane

# ==========================================
# 1. HARDCOVER SHELL
# ==========================================
profile_pts = []

# Top plate: front edge to hinge
top_steps = 12
for i in range(top_steps + 1):
    t = i / top_steps
    x = front_x * (1 - t) + hinge_x * t
    z = cover_z + z_lift
    profile_pts.append((x, z))

# Top hinge indentation
profile_pts.append((hinge_x - 0.003, cover_z - 0.0015 + z_lift))
profile_pts.append((hinge_x - 0.006, cover_z - 0.0015 + z_lift))
profile_pts.append((hinge_x - 0.009, cover_z + z_lift))

# Spine curve (semi-ellipse around spine_center_x)
spine_steps = 24
for i in range(spine_steps + 1):
    angle = math.pi / 2 - (i / spine_steps) * math.pi
    x = spine_center_x - spine_rx * math.cos(angle)
    z = spine_rz * math.sin(angle) + z_lift
    profile_pts.append((x, z))

# Bottom hinge indentation
profile_pts.append((hinge_x - 0.009, -cover_z + z_lift))
profile_pts.append((hinge_x - 0.006, -cover_z + 0.0015 + z_lift))
profile_pts.append((hinge_x - 0.003, -cover_z + 0.0015 + z_lift))

# Bottom plate: hinge to front edge
for i in range(top_steps + 1):
    t = i / top_steps
    x = hinge_x * (1 - t) + front_x * t
    z = -cover_z + z_lift
    profile_pts.append((x, z))

bm_cover = bmesh.new()
y_steps = 40
y_coords = [-cover_half_len + (2 * cover_half_len) * (i / y_steps) for i in range(y_steps + 1)]
profile_count = len(profile_pts)

grid_verts = []
for y in y_coords:
    row = []
    for x, z in profile_pts:
        v = bm_cover.verts.new((x, y, z))
        row.append(v)
    grid_verts.append(row)

for i in range(y_steps):
    for j in range(profile_count - 1):
        v1 = grid_verts[i][j]
        v2 = grid_verts[i][j + 1]
        v3 = grid_verts[i + 1][j + 1]
        v4 = grid_verts[i + 1][j]
        bm_cover.faces.new((v1, v2, v3, v4))

bmesh.ops.recalc_face_normals(bm_cover, faces=bm_cover.faces[:])

cover_mesh_data = bpy.data.meshes.new("CoverMesh")
bm_cover.to_mesh(cover_mesh_data)
bm_cover.free()

cover_obj = bpy.data.objects.new("BookCover", cover_mesh_data)
bpy.context.collection.objects.link(cover_obj)

# Solidify cover sheet to 3mm board thickness
bpy.context.view_layer.objects.active = cover_obj
cover_obj.select_set(True)

mod_sol = cover_obj.modifiers.new(name="Solidify", type="SOLIDIFY")
mod_sol.thickness = 0.003
mod_sol.offset = 1.0
mod_sol.use_rim = True
bpy.ops.object.modifier_apply(modifier="Solidify")

# Bevel cover edges
mod_bev = cover_obj.modifiers.new(name="Bevel", type="BEVEL")
mod_bev.width = 0.0008
mod_bev.segments = 2
bpy.ops.object.modifier_apply(modifier="Bevel")


# ==========================================
# 2. SPINE RAISED BANDS (RIBS)
# ==========================================
bm_ribs = bmesh.new()
y_rib_positions = [-0.075, -0.038, 0.0, 0.038, 0.075]
rib_width = 0.0055
rib_height = 0.0018

for y_pos in y_rib_positions:
    y_back = y_pos - rib_width / 2
    y_front = y_pos + rib_width / 2
    spine_rib_steps = 20

    prev_verts = None
    for i in range(spine_rib_steps + 1):
        angle = math.pi / 2 - (i / spine_rib_steps) * math.pi
        nx = -math.cos(angle)
        nz = math.sin(angle)

        r_x = spine_rx + 0.003
        r_z = spine_rz + 0.003
        x_base = spine_center_x + nx * r_x
        z_base = nz * r_z + z_lift

        x_out = spine_center_x + nx * (r_x + rib_height)
        z_out = nz * (r_z + rib_height) + z_lift

        v_in_b = bm_ribs.verts.new((x_base, y_back, z_base))
        v_in_f = bm_ribs.verts.new((x_base, y_front, z_base))
        v_out_f = bm_ribs.verts.new((x_out, y_front, z_out))
        v_out_b = bm_ribs.verts.new((x_out, y_back, z_out))

        curr_verts = (v_in_b, v_in_f, v_out_f, v_out_b)

        if i == 0:
            # End cap top
            bm_ribs.faces.new((v_in_b, v_in_f, v_out_f, v_out_b))

        if prev_verts:
            p_in_b, p_in_f, p_out_f, p_out_b = prev_verts
            # Outer face
            bm_ribs.faces.new((p_out_b, p_out_f, v_out_f, v_out_b))
            # Front face (+Y)
            bm_ribs.faces.new((p_out_f, p_in_f, v_in_f, v_out_f))
            # Back face (-Y)
            bm_ribs.faces.new((p_in_b, p_out_b, v_out_b, v_in_b))
            # Inner face
            bm_ribs.faces.new((p_in_f, p_in_b, v_in_b, v_in_f))

        if i == spine_rib_steps:
            # End cap bottom
            bm_ribs.faces.new((v_out_b, v_out_f, v_in_f, v_in_b))

        prev_verts = curr_verts

bmesh.ops.recalc_face_normals(bm_ribs, faces=bm_ribs.faces[:])

ribs_mesh_data = bpy.data.meshes.new("RibsMesh")
bm_ribs.to_mesh(ribs_mesh_data)
bm_ribs.free()

ribs_obj = bpy.data.objects.new("SpineRibs", ribs_mesh_data)
bpy.context.collection.objects.link(ribs_obj)


# ==========================================
# 3. PAGE BLOCK WITH MICRO PAGE LINES
# ==========================================
bm_pages = bmesh.new()

nx, ny, nz = 16, 36, 72
x_min, x_max = -0.061, 0.081
y_min, y_max = -0.110, 0.110
z_min, z_max = -cover_z + 0.001 + z_lift, cover_z - 0.001 + z_lift
z_center = z_lift
z_half_h = cover_z - 0.001

page_verts = [[[None for _ in range(nz + 1)] for _ in range(ny + 1)] for _ in range(nx + 1)]

for ix in range(nx + 1):
    tx = ix / nx
    x_base = x_min + (x_max - x_min) * tx
    for iy in range(ny + 1):
        ty = iy / ny
        y_base = y_min + (y_max - y_min) * ty
        for iz in range(nz + 1):
            tz = iz / nz
            z_base = z_min + (z_max - z_min) * tz

            # Parabolic concave indent on front page edge (+X)
            norm_z = (z_base - z_center) / z_half_h
            concavity = 0.003 * (1.0 - max(-1.0, min(1.0, norm_z)) ** 2)
            x_disp = x_base - concavity * (tx**1.5)

            # Micro page lines on 3 exposed sides
            y_disp = y_base
            is_front = (ix == nx)
            is_top = (iy == ny)
            is_bottom = (iy == 0)

            if (is_front or is_top or is_bottom) and (0 < iz < nz):
                if iz % 2 == 1:
                    inset = 0.00025
                    if is_front:
                        x_disp -= inset
                    if is_bottom:
                        y_disp += inset
                    elif is_top:
                        y_disp -= inset

            v = bm_pages.verts.new((x_disp, y_disp, z_base))
            page_verts[ix][iy][iz] = v

for ix in range(nx):
    for iy in range(ny):
        for iz in range(nz):
            v000 = page_verts[ix][iy][iz]
            v100 = page_verts[ix + 1][iy][iz]
            v010 = page_verts[ix][iy + 1][iz]
            v110 = page_verts[ix + 1][iy + 1][iz]
            v001 = page_verts[ix][iy][iz + 1]
            v101 = page_verts[ix + 1][iy][iz + 1]
            v011 = page_verts[ix][iy + 1][iz + 1]
            v111 = page_verts[ix + 1][iy + 1][iz + 1]

            if iz == 0:
                bm_pages.faces.new((v000, v100, v110, v010))
            if iz == nz - 1:
                bm_pages.faces.new((v001, v011, v111, v101))
            if ix == 0:
                bm_pages.faces.new((v000, v010, v011, v001))
            if ix == nx - 1:
                bm_pages.faces.new((v100, v101, v111, v110))
            if iy == 0:
                bm_pages.faces.new((v000, v001, v101, v100))
            if iy == ny - 1:
                bm_pages.faces.new((v010, v110, v111, v011))

bmesh.ops.recalc_face_normals(bm_pages, faces=bm_pages.faces[:])

pages_mesh_data = bpy.data.meshes.new("PagesMesh")
bm_pages.to_mesh(pages_mesh_data)
bm_pages.free()

pages_obj = bpy.data.objects.new("BookPages", pages_mesh_data)
bpy.context.collection.objects.link(pages_obj)


# ==========================================
# 4. RIBBON BOOKMARK
# ==========================================
bm_ribbon = bmesh.new()

steps = 30
ribbon_half_w = 0.004

p0 = mathutils.Vector((-0.02, -0.105, z_center))
p1 = mathutils.Vector((-0.01, -0.125, z_lift - 0.012))
p2 = mathutils.Vector((0.02, -0.150, 0.001))
p3 = mathutils.Vector((0.045, -0.180, 0.0005))

ribbon_verts = []

for i in range(steps + 1):
    t = i / steps
    # Cubic Bezier curve
    pt = (
        (1 - t) ** 3 * p0
        + 3 * (1 - t) ** 2 * t * p1
        + 3 * (1 - t) * t**2 * p2
        + t**3 * p3
    )

    # Tangent vector
    tangent = (
        3 * (1 - t) ** 2 * (p1 - p0)
        + 6 * (1 - t) * t * (p2 - p1)
        + 3 * t**2 * (p3 - p2)
    )
    if tangent.length > 0:
        tangent.normalize()
    else:
        tangent = mathutils.Vector((0, -1, 0))

    side_dir = tangent.cross(mathutils.Vector((0, 0, 1)))
    if side_dir.length > 0:
        side_dir.normalize()
    else:
        side_dir = mathutils.Vector((1, 0, 0))

    w = ribbon_half_w * (1.0 - 0.2 * (t**2))

    vl = bm_ribbon.verts.new(pt - side_dir * w)
    vr = bm_ribbon.verts.new(pt + side_dir * w)
    ribbon_verts.append((vl, vr))

for i in range(steps):
    vl1, vr1 = ribbon_verts[i]
    vl2, vr2 = ribbon_verts[i + 1]
    bm_ribbon.faces.new((vl1, vr1, vr2, vl2))

bmesh.ops.recalc_face_normals(bm_ribbon, faces=bm_ribbon.faces[:])

ribbon_mesh_data = bpy.data.meshes.new("RibbonMesh")
bm_ribbon.to_mesh(ribbon_mesh_data)
bm_ribbon.free()

ribbon_obj = bpy.data.objects.new("BookRibbon", ribbon_mesh_data)
bpy.context.collection.objects.link(ribbon_obj)

# Add physical thickness to ribbon
bpy.context.view_layer.objects.active = ribbon_obj
ribbon_obj.select_set(True)
mod_rib = ribbon_obj.modifiers.new(name="Solidify", type="SOLIDIFY")
mod_rib.thickness = 0.0005
mod_rib.offset = 0.0
bpy.ops.object.modifier_apply(modifier="Solidify")


# ==========================================
# 5. JOIN INTO SINGLE CLOSED BOOK OBJECT
# ==========================================
for o in bpy.context.selected_objects:
    o.select_set(False)

cover_obj.select_set(True)
ribs_obj.select_set(True)
pages_obj.select_set(True)
ribbon_obj.select_set(True)

bpy.context.view_layer.objects.active = cover_obj
bpy.ops.object.join()

final_book = cover_obj
final_book.name = "ClosedBook"

# Apply shade auto smooth for clean display
bpy.ops.object.shade_auto_smooth(angle=math.radians(35))