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
# 2. PROCEDURAL MATERIALS
# ==========================================
def create_dark_wood_material():
    mat = bpy.data.materials.new(name="Rich_Dark_Wood")
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    links = mat.node_tree.links
    nodes.clear()

    output = nodes.new(type='ShaderNodeOutputMaterial')
    bsdf = nodes.new(type='ShaderNodeBsdfPrincipled')

    tex_coord = nodes.new(type='ShaderNodeTexCoord')
    mapping = nodes.new(type='ShaderNodeMapping')
    mapping.inputs['Scale'].default_value = (1.2, 7.5, 1.2)

    wave = nodes.new(type='ShaderNodeTexWave')
    wave.wave_type = 'RINGS'
    wave.rings_direction = 'Y'
    wave.inputs['Scale'].default_value = 3.5
    wave.inputs['Distortion'].default_value = 2.2
    wave.inputs['Detail'].default_value = 4.0
    wave.inputs['Detail Scale'].default_value = 1.0
    wave.inputs['Detail Roughness'].default_value = 0.7

    color_ramp = nodes.new(type='ShaderNodeValToRGB')
    color_ramp.color_ramp.elements[0].position = 0.25
    color_ramp.color_ramp.elements[0].color = (0.055, 0.032, 0.016, 1.0)  # Deep walnut
    color_ramp.color_ramp.elements[1].position = 0.75
    color_ramp.color_ramp.elements[1].color = (0.16, 0.09, 0.045, 1.0)   # Rich warm grain

    noise = nodes.new(type='ShaderNodeTexNoise')
    noise.inputs['Scale'].default_value = 140.0
    noise.inputs['Detail'].default_value = 3.0

    bump = nodes.new(type='ShaderNodeBump')
    bump.inputs['Strength'].default_value = 0.035
    bump.inputs['Distance'].default_value = 0.003

    links.new(tex_coord.outputs['Object'], mapping.inputs['Vector'])
    links.new(mapping.outputs['Vector'], wave.inputs['Vector'])
    links.new(wave.outputs['Color'], color_ramp.inputs['Factor'])
    links.new(color_ramp.outputs['Color'], bsdf.inputs['Base Color'])

    links.new(mapping.outputs['Vector'], noise.inputs['Vector'])
    links.new(noise.outputs['Fac'], bump.inputs['Height'])
    links.new(bump.outputs['Normal'], bsdf.inputs['Normal'])

    bsdf.inputs['Roughness'].default_value = 0.36

    links.new(bsdf.outputs['BSDF'], output.inputs['Surface'])
    return mat


def create_metal_hardware_material():
    mat = bpy.data.materials.new(name="Dark_Bronze_Hardware")
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    links = mat.node_tree.links
    nodes.clear()

    output = nodes.new(type='ShaderNodeOutputMaterial')
    bsdf = nodes.new(type='ShaderNodeBsdfPrincipled')
    bsdf.inputs['Base Color'].default_value = (0.08, 0.075, 0.07, 1.0)
    bsdf.inputs['Metallic'].default_value = 0.92
    bsdf.inputs['Roughness'].default_value = 0.28

    links.new(bsdf.outputs['BSDF'], output.inputs['Surface'])
    return mat


def create_steel_slide_material():
    mat = bpy.data.materials.new(name="Zinc_Steel_Slide")
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    links = mat.node_tree.links
    nodes.clear()

    output = nodes.new(type='ShaderNodeOutputMaterial')
    bsdf = nodes.new(type='ShaderNodeBsdfPrincipled')
    bsdf.inputs['Base Color'].default_value = (0.55, 0.58, 0.62, 1.0)
    bsdf.inputs['Metallic'].default_value = 0.95
    bsdf.inputs['Roughness'].default_value = 0.22

    links.new(bsdf.outputs['BSDF'], output.inputs['Surface'])
    return mat


dark_wood_mat = create_dark_wood_material()
metal_mat = create_metal_hardware_material()
steel_mat = create_steel_slide_material()


# ==========================================
# 3. HELPER FUNCTIONS FOR MESH GENERATION
# ==========================================
def add_solid_box(bm, x_min, x_max, y_min, y_max, z_min, z_max):
    """Helper to create an axis-aligned 6-sided solid block in bmesh."""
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


# ==========================================
# 4. DRAWER BOX GEOMETRY (MAIN ASSEMBLY)
# ==========================================
def build_drawer_box():
    # Dimensions
    w = 0.44       # Width (X)
    d = 0.50       # Depth (Y)
    hb = 0.21      # Back panel height (Z)
    hf = 0.11      # Front wall height (Z)
    t = 0.016      # Panel thickness (1.6cm)

    n_front = 5    # Finger joints count at front
    n_back = 9     # Finger joints count at back

    bm = bmesh.new()

    # --- A. FRONT WALL ---
    # Central wall body
    add_solid_box(bm, -w/2 + t, w/2 - t, -d/2, -d/2 + t, 0, hf)
    # Front finger joint pins (even indices belong to front wall)
    fh_f = hf / n_front
    for k in range(n_front):
        if k % 2 == 0:
            z0, z1 = k * fh_f, (k + 1) * fh_f
            add_solid_box(bm, -w/2, -w/2 + t, -d/2, -d/2 + t, z0, z1)
            add_solid_box(bm, w/2 - t, w/2, -d/2, -d/2 + t, z0, z1)

    # --- B. BACK PANEL ---
    # Central wall body
    add_solid_box(bm, -w/2 + t, w/2 - t, d/2 - t, d/2, 0, hb)
    # Back finger joint pins (even indices belong to back wall)
    fh_b = hb / n_back
    for k in range(n_back):
        if k % 2 == 0:
            z0, z1 = k * fh_b, (k + 1) * fh_b
            add_solid_box(bm, -w/2, -w/2 + t, d/2 - t, d/2, z0, z1)
            add_solid_box(bm, w/2 - t, w/2, d/2 - t, d/2, z0, z1)

    # --- C. LEFT & RIGHT SIDE WALLS (SLOPED EDGES & FINGER JOINTS) ---
    def side_top_z(y):
        """Smooth s-curve tapering top edge from front height hf to back height hb."""
        u = (y - (-d/2 + t)) / (d - 2 * t)
        u = max(0.0, min(1.0, u))
        return hf + (hb - hf) * (3 * u**2 - 2 * u**3)

    # Main sloped side wall bodies (Left & Right)
    steps = 20
    y_min, y_max = -d/2 + t, d/2 - t
    dy = (y_max - y_min) / steps

    for i in range(steps):
        ya = y_min + i * dy
        yb = y_min + (i + 1) * dy
        za = side_top_z(ya)
        zb = side_top_z(yb)

        # Left side segment
        v0 = bm.verts.new((-w/2, ya, 0))
        v1 = bm.verts.new((-w/2 + t, ya, 0))
        v2 = bm.verts.new((-w/2 + t, yb, 0))
        v3 = bm.verts.new((-w/2, yb, 0))
        v4 = bm.verts.new((-w/2, ya, za))
        v5 = bm.verts.new((-w/2 + t, ya, za))
        v6 = bm.verts.new((-w/2 + t, yb, zb))
        v7 = bm.verts.new((-w/2, yb, zb))

        bm.faces.new((v3, v2, v1, v0))
        bm.faces.new((v4, v5, v6, v7))
        bm.faces.new((v0, v1, v5, v4))
        bm.faces.new((v1, v2, v6, v5))
        bm.faces.new((v2, v3, v7, v6))
        bm.faces.new((v3, v0, v4, v7))

        # Right side segment
        rv0 = bm.verts.new((w/2 - t, ya, 0))
        rv1 = bm.verts.new((w/2, ya, 0))
        rv2 = bm.verts.new((w/2, yb, 0))
        rv3 = bm.verts.new((w/2 - t, yb, 0))
        rv4 = bm.verts.new((w/2 - t, ya, za))
        rv5 = bm.verts.new((w/2, ya, za))
        rv6 = bm.verts.new((w/2, yb, zb))
        rv7 = bm.verts.new((w/2 - t, yb, zb))

        bm.faces.new((rv3, rv2, rv1, rv0))
        bm.faces.new((rv4, rv5, rv6, rv7))
        bm.faces.new((rv0, rv1, rv5, rv4))
        bm.faces.new((rv1, rv2, rv6, rv5))
        bm.faces.new((rv2, rv3, rv7, rv6))
        bm.faces.new((rv3, rv0, rv4, rv7))

    # Side wall interlocking fingers (odd indices belong to side walls)
    # Front corner fingers
    for k in range(n_front):
        if k % 2 == 1:
            z0, z1 = k * fh_f, (k + 1) * fh_f
            add_solid_box(bm, -w/2, -w/2 + t, -d/2, -d/2 + t, z0, z1)
            add_solid_box(bm, w/2 - t, w/2, -d/2, -d/2 + t, z0, z1)

    # Back corner fingers
    for k in range(n_back):
        if k % 2 == 1:
            z0, z1 = k * fh_b, (k + 1) * fh_b
            add_solid_box(bm, -w/2, -w/2 + t, d/2 - t, d/2, z0, z1)
            add_solid_box(bm, w/2 - t, w/2, d/2 - t, d/2, z0, z1)

    # --- D. BOTTOM PANEL ---
    bot_z_min = 0.012
    bot_z_max = 0.020
    # Recessed bottom plate fitting inside inner frame
    add_solid_box(bm, -w/2 + t, w/2 - t, -d/2 + t, d/2 - t, bot_z_min, bot_z_max)

    # Bottom edge support trim strips under interior perimeter
    trim_w = 0.008
    add_solid_box(bm, -w/2 + t, w/2 - t, -d/2 + t, -d/2 + t + trim_w, 0.004, bot_z_min)
    add_solid_box(bm, -w/2 + t, w/2 - t, d/2 - t - trim_w, d/2 - t, 0.004, bot_z_min)
    add_solid_box(bm, -w/2 + t, -w/2 + t + trim_w, -d/2 + t, d/2 - t, 0.004, bot_z_min)
    add_solid_box(bm, w/2 - t - trim_w, w/2 - t, -d/2 + t, d/2 - t, 0.004, bot_z_min)

    # --- E. INTERNAL ORGANIZER DIVIDERS ---
    # Two longitudinal dividers splitting box into 3 compartments
    div_t = 0.006
    div_h = 0.065
    for div_x in [-w/6, w/6]:
        d_x0 = div_x - div_t / 2
        d_x1 = div_x + div_t / 2
        d_y0 = -d/2 + t + 0.002
        d_y1 = d/2 - t - 0.002
        add_solid_box(bm, d_x0, d_x1, d_y0, d_y1, bot_z_max, bot_z_max + div_h)

    # Clean up double vertices and recalculate normals
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=0.0001)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)

    mesh = bpy.data.meshes.new("Drawer_Box_Mesh")
    bm.to_mesh(mesh)
    bm.free()

    obj = bpy.data.objects.new("Drawer_Box", mesh)
    obj.data.materials.append(dark_wood_mat)
    bpy.context.collection.objects.link(obj)

    # Soft bevel modifier for natural finished wood edges
    bevel = obj.modifiers.new(name="Bevel", type='BEVEL')
    bevel.width = 0.0014
    bevel.segments = 2
    bevel.limit_method = 'ANGLE'
    bevel.angle_limit = math.radians(35)

    return obj


# ==========================================
# 5. METALLIC CUP PULL HANDLE
# ==========================================
def build_handle(parent_obj):
    bm = bmesh.new()

    # Base Backplate dimensions
    bp_w = 0.09
    bp_h = 0.035
    bp_t = 0.003
    hf = 0.11
    d = 0.50

    y_pos = -d/2 - bp_t
    z_pos = hf * 0.52

    # Backplate
    add_solid_box(bm, -bp_w/2, bp_w/2, y_pos, -d/2, z_pos - bp_h/2, z_pos + bp_h/2)

    # Curved Cup Shell Hood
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

            # Compute spherical cup shell patch coordinates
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

    # Mounting Fastener Bolts (Left & Right)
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

    # Smooth shading & bevel modifier for handle
    for poly in obj.data.polygons:
        poly.use_smooth = True

    bevel = obj.modifiers.new(name="Bevel", type='BEVEL')
    bevel.width = 0.0006
    bevel.segments = 2

    return obj


# ==========================================
# 6. UNDER-MOUNT DRAWER SLIDES (RAILS)
# ==========================================
def build_under_mount_slides(parent_obj):
    bm = bmesh.new()

    w = 0.44
    d = 0.50
    t = 0.016
    rail_w = 0.024
    rail_h = 0.012
    rail_length = d - 0.04

    # Left and Right C-Channel slide rails underneath box
    for side in [-1, 1]:
        rx_center = side * (w/2 - t - rail_w/2 - 0.004)
        rx0 = rx_center - rail_w/2
        rx1 = rx_center + rail_w/2
        ry0 = -d/2 + 0.02
        ry1 = d/2 - 0.02
        rz0 = -rail_h
        rz1 = 0.0

        # Outer C-rail block
        add_solid_box(bm, rx0, rx1, ry0, ry1, rz0, rz1)
        # Inner accent runner strip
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
# 7. GENERATE ASSEMBLY & FINAL ORIENTATION
# ==========================================
drawer_main = build_drawer_box()
drawer_handle = build_handle(drawer_main)
drawer_slides = build_under_mount_slides(drawer_main)

# Center assembly origin nicely at origin
bpy.context.view_layer.objects.active = drawer_main
drawer_main.select_set(True)

# Three-quarter perspective presentation tilt/rotation (Model sitting gracefully at origin)
drawer_main.location = (0, 0, 0)

# Set smooth shading auto-smooth angle for clean rendering of wooden panels
drawer_main.data.use_auto_smooth = True
drawer_main.data.auto_smooth_angle = math.radians(40)

# Ensure final selection state is clean
bpy.ops.object.select_all(action='DESELECT')
drawer_main.select_set(True)
bpy.context.view_layer.objects.active = drawer_main
