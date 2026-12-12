import math
import bmesh
import bpy
from mathutils import Vector, Matrix

# ==========================================
# 1. SCENE CLEANUP
# ==========================================
bpy.ops.object.select_all(action='SELECT')
bpy.ops.object.delete()

for m in list(bpy.data.materials):
    bpy.data.materials.remove(m)
for m in list(bpy.data.meshes):
    bpy.data.meshes.remove(m)


# ==========================================
# 2. MATERIALS
# ==========================================
def create_dark_wood_material():
    mat = bpy.data.materials.new(name="Rich_Dark_Wood")
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs['Base Color'].default_value = (0.075, 0.040, 0.020, 1.0)
        bsdf.inputs['Roughness'].default_value = 0.35
    return mat


def create_metal_hardware_material():
    mat = bpy.data.materials.new(name="Dark_Bronze_Hardware")
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs['Base Color'].default_value = (0.08, 0.075, 0.07, 1.0)
        bsdf.inputs['Metallic'].default_value = 0.92
        bsdf.inputs['Roughness'].default_value = 0.28
    return mat


def create_steel_slide_material():
    mat = bpy.data.materials.new(name="Zinc_Steel_Slide")
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs['Base Color'].default_value = (0.55, 0.58, 0.62, 1.0)
        bsdf.inputs['Metallic'].default_value = 0.95
        bsdf.inputs['Roughness'].default_value = 0.22
    return mat


dark_wood_mat = create_dark_wood_material()
metal_mat = create_metal_hardware_material()
steel_mat = create_steel_slide_material()


# ==========================================
# 3. HELPER FUNCTIONS FOR MESH GENERATION
# ==========================================
def add_solid_box(bm, x_min, x_max, y_min, y_max, z_min, z_max):
    """Creates a clean 6-sided solid block in bmesh."""
    v0 = bm.verts.new((x_min, y_min, z_min))
    v1 = bm.verts.new((x_max, y_min, z_min))
    v2 = bm.verts.new((x_max, y_max, z_min))
    v3 = bm.verts.new((x_min, y_max, z_min))
    v4 = bm.verts.new((x_min, y_min, z_max))
    v5 = bm.verts.new((x_max, y_min, z_max))
    v6 = bm.verts.new((x_max, y_max, z_max))
    v7 = bm.verts.new((x_min, y_max, z_max))

    faces = [
        (v3, v2, v1, v0),  # Bottom
        (v4, v5, v6, v7),  # Top
        (v0, v1, v5, v4),  # Front (-Y)
        (v1, v2, v6, v5),  # Right (+X)
        (v2, v3, v7, v6),  # Back (+Y)
        (v3, v0, v4, v7),  # Left (-X)
    ]
    created = []
    for f in faces:
        try:
            created.append(bm.faces.new(f))
        except ValueError:
            pass
    return created


def add_sloped_side_wall(bm, x_outer, x_inner, y_min, y_max, z_front, z_back, steps=16):
    """Creates a smooth sloped side wall panel with clean manifold geometry."""
    top_pts_outer = []
    top_pts_inner = []
    bot_pts_outer = []
    bot_pts_inner = []

    for i in range(steps + 1):
        u = i / steps
        y = y_min + u * (y_max - y_min)
        u_smooth = 3 * u**2 - 2 * u**3
        z = z_front + (z_back - z_front) * u_smooth

        top_pts_outer.append(bm.verts.new((x_outer, y, z)))
        top_pts_inner.append(bm.verts.new((x_inner, y, z)))
        bot_pts_outer.append(bm.verts.new((x_outer, y, 0)))
        bot_pts_inner.append(bm.verts.new((x_inner, y, 0)))

    is_left = (x_outer < x_inner)

    for i in range(steps):
        if is_left:
            bm.faces.new((bot_pts_outer[i], bot_pts_outer[i+1], top_pts_outer[i+1], top_pts_outer[i]))
            bm.faces.new((bot_pts_inner[i+1], bot_pts_inner[i], top_pts_inner[i], top_pts_inner[i+1]))
            bm.faces.new((top_pts_outer[i], top_pts_outer[i+1], top_pts_inner[i+1], top_pts_inner[i]))
            bm.faces.new((bot_pts_inner[i], bot_pts_inner[i+1], bot_pts_outer[i+1], bot_pts_outer[i]))
        else:
            bm.faces.new((bot_pts_outer[i+1], bot_pts_outer[i], top_pts_outer[i], top_pts_outer[i+1]))
            bm.faces.new((bot_pts_inner[i], bot_pts_inner[i+1], top_pts_inner[i+1], top_pts_inner[i]))
            bm.faces.new((top_pts_inner[i], top_pts_inner[i+1], top_pts_outer[i+1], top_pts_outer[i]))
            bm.faces.new((bot_pts_outer[i], bot_pts_outer[i+1], bot_pts_inner[i+1], bot_pts_inner[i]))

    if is_left:
        bm.faces.new((bot_pts_outer[0], top_pts_outer[0], top_pts_inner[0], bot_pts_inner[0]))
        bm.faces.new((bot_pts_inner[steps], top_pts_inner[steps], top_pts_outer[steps], bot_pts_outer[steps]))
    else:
        bm.faces.new((bot_pts_inner[0], top_pts_inner[0], top_pts_outer[0], bot_pts_outer[0]))
        bm.faces.new((bot_pts_outer[steps], top_pts_outer[steps], top_pts_inner[steps], bot_pts_inner[steps]))


# ==========================================
# 4. DRAWER BOX GEOMETRY
# ==========================================
def build_drawer_box():
    w = 0.44       # Total width (X)
    d = 0.50       # Total depth (Y)
    hb = 0.22      # Back panel height (Z)
    hf = 0.11      # Front panel height (Z)
    t = 0.016      # Panel thickness (1.6cm)

    n_front = 5    # Box joint pins at front
    n_back = 9     # Box joint pins at back

    bm = bmesh.new()

    # --- FRONT WALL ---
    add_solid_box(bm, -w/2 + t, w/2 - t, -d/2, -d/2 + t, 0, hf)
    fh_f = hf / n_front
    for k in range(n_front):
        if k % 2 == 0:
            z0, z1 = k * fh_f, (k + 1) * fh_f
            add_solid_box(bm, -w/2, -w/2 + t, -d/2, -d/2 + t, z0, z1)
            add_solid_box(bm, w/2 - t, w/2, -d/2, -d/2 + t, z0, z1)

    # --- BACK PANEL ---
    add_solid_box(bm, -w/2 + t, w/2 - t, d/2 - t, d/2, 0, hb)
    fh_b = hb / n_back
    for k in range(n_back):
        if k % 2 == 0:
            z0, z1 = k * fh_b, (k + 1) * fh_b
            add_solid_box(bm, -w/2, -w/2 + t, d/2 - t, d/2, z0, z1)
            add_solid_box(bm, w/2 - t, w/2, d/2 - t, d/2, z0, z1)

    # --- LEFT & RIGHT SLOPED SIDE WALLS ---
    add_sloped_side_wall(bm, -w/2, -w/2 + t, -d/2 + t, d/2 - t, hf, hb, steps=16)
    add_sloped_side_wall(bm, w/2, w/2 - t, -d/2 + t, d/2 - t, hf, hb, steps=16)

    # Side wall box joint pins at front corner
    for k in range(n_front):
        if k % 2 == 1:
            z0, z1 = k * fh_f, (k + 1) * fh_f
            add_solid_box(bm, -w/2, -w/2 + t, -d/2, -d/2 + t, z0, z1)
            add_solid_box(bm, w/2 - t, w/2, -d/2, -d/2 + t, z0, z1)

    # Side wall box joint pins at back corner
    for k in range(n_back):
        if k % 2 == 1:
            z0, z1 = k * fh_b, (k + 1) * fh_b
            add_solid_box(bm, -w/2, -w/2 + t, d/2 - t, d/2, z0, z1)
            add_solid_box(bm, w/2 - t, w/2, d/2 - t, d/2, z0, z1)

    # --- BOTTOM PANEL ---
    bot_z_min = 0.012
    bot_z_max = 0.020
    add_solid_box(bm, -w/2 + t, w/2 - t, -d/2 + t, d/2 - t, bot_z_min, bot_z_max)

    # Perimeter support strips beneath bottom panel
    trim_w = 0.008
    add_solid_box(bm, -w/2 + t, w/2 - t, -d/2 + t, -d/2 + t + trim_w, 0.004, bot_z_min)
    add_solid_box(bm, -w/2 + t, w/2 - t, d/2 - t - trim_w, d/2 - t, 0.004, bot_z_min)
    add_solid_box(bm, -w/2 + t, -w/2 + t + trim_w, -d/2 + t, d/2 - t, 0.004, bot_z_min)
    add_solid_box(bm, w/2 - t - trim_w, w/2 - t, -d/2 + t, d/2 - t, 0.004, bot_z_min)

    # --- INTERNAL DIVIDERS ---
    div_t = 0.006
    div_h = 0.065
    for div_x in [-w/6, w/6]:
        d_x0 = div_x - div_t / 2
        d_x1 = div_x + div_t / 2
        d_y0 = -d/2 + t + 0.002
        d_y1 = d/2 - t - 0.002
        add_solid_box(bm, d_x0, d_x1, d_y0, d_y1, bot_z_max, bot_z_max + div_h)

    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=0.0002)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)

    mesh = bpy.data.meshes.new("Drawer_Box_Mesh")
    bm.to_mesh(mesh)
    bm.free()

    obj = bpy.data.objects.new("Drawer_Box", mesh)
    obj.data.materials.append(dark_wood_mat)
    bpy.context.collection.objects.link(obj)

    bevel = obj.modifiers.new(name="Bevel", type='BEVEL')
    bevel.width = 0.0015
    bevel.segments = 2
    bevel.limit_method = 'ANGLE'
    bevel.angle_limit = math.radians(35)

    return obj


# ==========================================
# 5. METALLIC CUP PULL HANDLE
# ==========================================
def build_handle(parent_obj):
    bm = bmesh.new()

    bp_w = 0.09
    bp_h = 0.035
    bp_t = 0.003
    hf = 0.11
    d = 0.50

    y_pos = -d/2 - bp_t
    z_pos = hf * 0.52

    # Backplate
    add_solid_box(bm, -bp_w/2, bp_w/2, y_pos, -d/2, z_pos - bp_h/2, z_pos + bp_h/2)

    # Curved Cup Shell
    cup_res_u = 12
    cup_res_v = 8
    radius = 0.028
    projection = 0.022

    for i in range(cup_res_u):
        u0 = math.pi * (i / cup_res_u)
        u1 = math.pi * ((i + 1) / cup_res_u)

        for j in range(cup_res_v):
            v0 = (math.pi / 2) * (j / cup_res_v)
            v1 = (math.pi / 2) * ((j + 1) / cup_res_v)

            x0 = -radius * math.cos(u0) * math.sin(v0)
            y0 = y_pos - projection * math.sin(u0) * math.sin(v0)
            z0 = z_pos + radius * math.cos(v0) * 0.65

            x1 = -radius * math.cos(u1) * math.sin(v0)
            y1 = y_pos - projection * math.sin(u1) * math.sin(v0)
            z1 = z_pos + radius * math.cos(v0) * 0.65

            x2 = -radius * math.cos(u1) * math.sin(v1)
            y2 = y_pos - projection * math.sin(u1) * math.sin(v1)
            z2 = z_pos + radius * math.cos(v1) * 0.65

            x3 = -radius * math.cos(u0) * math.sin(v1)
            y3 = y_pos - projection * math.sin(u0) * math.sin(v1)
            z3 = z_pos + radius * math.cos(v1) * 0.65

            p0 = bm.verts.new((x0, y0, z0))
            p1 = bm.verts.new((x1, y1, z1))
            p2 = bm.verts.new((x2, y2, z2))
            p3 = bm.verts.new((x3, y3, z3))
            try:
                bm.faces.new((p0, p1, p2, p3))
            except ValueError:
                pass

    # Bolt accents
    bolt_r = 0.0035
    bolt_h = 0.003
    for bx in [-bp_w * 0.38, bp_w * 0.38]:
        add_solid_box(bm, bx - bolt_r, bx + bolt_r, y_pos - bolt_h, y_pos, z_pos - bolt_r, z_pos + bolt_r)

    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=0.0005)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)

    mesh = bpy.data.meshes.new("Drawer_Handle_Mesh")
    bm.to_mesh(mesh)
    bm.free()

    obj = bpy.data.objects.new("Drawer_Handle", mesh)
    obj.data.materials.append(metal_mat)
    bpy.context.collection.objects.link(obj)
    obj.parent = parent_obj

    for poly in obj.data.polygons:
        poly.use_smooth = True

    bevel = obj.modifiers.new(name="Bevel", type='BEVEL')
    bevel.width = 0.0006
    bevel.segments = 2

    return obj


# ==========================================
# 6. UNDER-MOUNT DRAWER SLIDES
# ==========================================
def build_under_mount_slides(parent_obj):
    bm = bmesh.new()

    w = 0.44
    d = 0.50
    t = 0.016
    rail_w = 0.024
    rail_h = 0.012

    for side in [-1, 1]:
        rx_center = side * (w/2 - t - rail_w/2 - 0.004)
        rx0 = rx_center - rail_w/2
        rx1 = rx_center + rail_w/2
        ry0 = -d/2 + 0.02
        ry1 = d/2 - 0.02
        rz0 = -rail_h
        rz1 = 0.0

        add_solid_box(bm, rx0, rx1, ry0, ry1, rz0, rz1)
        inner_w = rail_w * 0.5
        add_solid_box(bm, rx_center - inner_w/2, rx_center + inner_w/2, ry0, ry1, rz0 - 0.002, rz0 + 0.004)

    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=0.0005)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)

    mesh = bpy.data.meshes.new("Drawer_Slides_Mesh")
    bm.to_mesh(mesh)
    bm.free()

    obj = bpy.data.objects.new("Drawer_Slides", mesh)
    obj.data.materials.append(steel_mat)
    bpy.context.collection.objects.link(obj)
    obj.parent = parent_obj

    return obj


# ==========================================
# 7. GENERATE ASSEMBLY
# ==========================================
drawer_main = build_drawer_box()
drawer_handle = build_handle(drawer_main)
drawer_slides = build_under_mount_slides(drawer_main)

bpy.ops.object.select_all(action='DESELECT')
drawer_main.select_set(True)
bpy.context.view_layer.objects.active = drawer_main
drawer_main.location = (0, 0, 0)
