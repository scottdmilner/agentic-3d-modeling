import bpy
import bmesh
from mathutils import Vector
import math

def clean_scene():
    bpy.ops.object.select_all(action='SELECT')
    bpy.ops.object.delete(confirm=False)

def add_box(bm, center, size):
    res = bmesh.ops.create_cube(bm, size=1.0)
    verts = res['verts']
    bmesh.ops.scale(bm, vec=size, verts=verts)
    bmesh.ops.translate(bm, vec=center, verts=verts)
    return verts

def add_cylinder(bm, center, radius, height, axis='Z'):
    segments = 8
    top_verts = []
    bot_verts = []
    half_h = height / 2.0
    cx, cy, cz = center

    for i in range(segments):
        angle = 2.0 * math.pi * i / segments
        ca, sa = math.cos(angle) * radius, math.sin(angle) * radius

        if axis == 'Z':
            p_bot = Vector((cx + ca, cy + sa, cz - half_h))
            p_top = Vector((cx + ca, cy + sa, cz + half_h))
        elif axis == 'Y':
            p_bot = Vector((cx + ca, cy - half_h, cz + sa))
            p_top = Vector((cx + ca, cy + half_h, cz + sa))
        elif axis == 'X':
            p_bot = Vector((cx - half_h, cy + ca, cz + sa))
            p_top = Vector((cx + half_h, cy + ca, cz + sa))

        bot_verts.append(bm.verts.new(p_bot))
        top_verts.append(bm.verts.new(p_top))

    for i in range(segments):
        ni = (i + 1) % segments
        f = bm.faces.new([bot_verts[i], bot_verts[ni], top_verts[ni], top_verts[i]])
        f.smooth = True

    # Quad grid cap for top (3 quads covering 8 boundary vertices)
    t = top_verts
    f_t1 = bm.faces.new([t[0], t[1], t[6], t[7]])
    f_t2 = bm.faces.new([t[1], t[2], t[5], t[6]])
    f_t3 = bm.faces.new([t[2], t[3], t[4], t[5]])

    # Quad grid cap for bottom (3 quads with inverted winding for outward normal)
    b = bot_verts
    f_b1 = bm.faces.new([b[7], b[6], b[1], b[0]])
    f_b2 = bm.faces.new([b[6], b[5], b[2], b[1]])
    f_b3 = bm.faces.new([b[5], b[4], b[3], b[2]])

    for f in (f_t1, f_t2, f_t3, f_b1, f_b2, f_b3):
        f.smooth = False

    return bot_verts + top_verts

def build_cabinet():
    clean_scene()

    mesh = bpy.data.meshes.new("Cabinet_Mesh")
    obj = bpy.data.objects.new("Tall_Single_Door_Cabinet", mesh)
    bpy.context.collection.objects.link(obj)

    bm = bmesh.new()

    # 1. Base / Plinth Assembly
    foot_size = (0.06, 0.06, 0.09)
    add_box(bm, (-0.23, -0.20, 0.045), foot_size)
    add_box(bm, (0.23, -0.20, 0.045), foot_size)
    add_box(bm, (-0.23, 0.20, 0.045), foot_size)
    add_box(bm, (0.23, 0.20, 0.045), foot_size)

    # Plinth Aprons
    add_box(bm, (0, -0.21, 0.06), (0.42, 0.03, 0.06))
    add_box(bm, (0, 0.21, 0.06), (0.42, 0.03, 0.06))
    add_box(bm, (-0.24, 0, 0.06), (0.03, 0.36, 0.06))
    add_box(bm, (0.24, 0, 0.06), (0.03, 0.36, 0.06))

    # Plinth Top Trim Slab
    add_box(bm, (0, 0, 0.095), (0.54, 0.47, 0.02))

    # 2. Cabinet Carcase Body
    # Side Walls
    add_box(bm, (-0.245, 0, 0.925), (0.03, 0.44, 1.64))
    add_box(bm, (0.245, 0, 0.925), (0.03, 0.44, 1.64))
    # Bottom & Top Horizontal Frames
    add_box(bm, (0, 0, 0.12), (0.46, 0.44, 0.03))
    add_box(bm, (0, 0, 1.73), (0.46, 0.44, 0.03))
    # Back Panel
    add_box(bm, (0, 0.21, 0.925), (0.46, 0.02, 1.64))

    # Side Inset Panels Details
    add_box(bm, (-0.262, 0, 1.30), (0.008, 0.32, 0.65))
    add_box(bm, (-0.262, 0, 0.55), (0.008, 0.32, 0.60))
    add_box(bm, (0.262, 0, 1.30), (0.008, 0.32, 0.65))
    add_box(bm, (0.262, 0, 0.55), (0.008, 0.32, 0.60))

    # Internal Shelves
    for z_shelf in [0.52, 0.92, 1.32]:
        add_box(bm, (0, 0.01, z_shelf), (0.45, 0.38, 0.018))

    # 3. Molded Top Crown Cap
    add_box(bm, (0, 0, 1.755), (0.53, 0.465, 0.02))
    add_box(bm, (0, 0, 1.780), (0.555, 0.485, 0.03))
    add_box(bm, (0, 0, 1.805), (0.575, 0.505, 0.02))
    add_box(bm, (0, 0, 1.820), (0.585, 0.515, 0.01))

    # 4. Single Front Door Assembly
    door_y = -0.231
    # Frame Stiles & Rails
    add_box(bm, (-0.21375, door_y, 0.925), (0.0625, 0.022, 1.60))
    add_box(bm, (0.21375, door_y, 0.925), (0.0625, 0.022, 1.60))
    add_box(bm, (0, door_y, 1.70125), (0.365, 0.022, 0.0475))
    add_box(bm, (0, door_y, 0.14875), (0.365, 0.022, 0.0475))
    add_box(bm, (0, door_y, 0.85000), (0.365, 0.022, 0.0550))

    # Recessed Backings
    add_box(bm, (0, door_y + 0.005, 1.275), (0.365, 0.010, 0.795))
    add_box(bm, (0, door_y + 0.005, 0.499), (0.365, 0.010, 0.647))

    # Raised Decorative Inner Door Panels
    add_box(bm, (0, door_y - 0.003, 1.275), (0.315, 0.014, 0.745))
    add_box(bm, (0, door_y - 0.003, 0.499), (0.315, 0.014, 0.597))

    # 5. Metal Hardware (Door Handle & Hinges)
    handle_x = 0.18
    handle_y = door_y - 0.012
    handle_z = 0.925

    # Escutcheon Backplate
    add_box(bm, (handle_x, handle_y - 0.002, handle_z), (0.024, 0.004, 0.22))

    # Standoff Mounts
    add_cylinder(bm, (handle_x, handle_y - 0.014, handle_z + 0.08), 0.006, 0.020, axis='Y')
    add_cylinder(bm, (handle_x, handle_y - 0.014, handle_z - 0.08), 0.006, 0.020, axis='Y')

    # Handle Bar & End Caps
    add_cylinder(bm, (handle_x, handle_y - 0.025, handle_z), 0.007, 0.21, axis='Z')
    add_cylinder(bm, (handle_x, handle_y - 0.025, handle_z + 0.108), 0.009, 0.006, axis='Z')
    add_cylinder(bm, (handle_x, handle_y - 0.025, handle_z - 0.108), 0.009, 0.006, axis='Z')

    # Cabinet Hinges
    hinge_x = -0.246
    hinge_y = -0.222
    for h_z in [0.28, 0.925, 1.57]:
        add_cylinder(bm, (hinge_x, hinge_y, h_z), 0.0055, 0.045, axis='Z')
        add_box(bm, (hinge_x + 0.006, hinge_y + 0.005, h_z), (0.010, 0.012, 0.035))
        add_box(bm, (hinge_x - 0.006, hinge_y + 0.005, h_z), (0.010, 0.012, 0.035))

    bm.to_mesh(mesh)
    bm.free()

    # Bevel Modifier for clean edge highlights
    bevel_mod = obj.modifiers.new(name="Bevel", type='BEVEL')
    bevel_mod.width = 0.0015
    bevel_mod.segments = 2

build_cabinet()