import bpy
import bmesh
from mathutils import Vector
import math

def clean_scene():
    bpy.ops.object.select_all(action='SELECT')
    bpy.ops.object.delete(confirm=False)

def create_materials():
    wood_mat = bpy.data.materials.new(name="Dark_Wood")
    wood_mat.use_nodes = True
    nodes = wood_mat.node_tree.nodes
    bsdf_w = nodes.get("Principled BSDF")
    if bsdf_w:
        bsdf_w.inputs['Base Color'].default_value = (0.07, 0.038, 0.02, 1.0)
        bsdf_w.inputs['Roughness'].default_value = 0.35

    metal_mat = bpy.data.materials.new(name="Antique_Brass")
    metal_mat.use_nodes = True
    nodes_m = metal_mat.node_tree.nodes
    bsdf_m = nodes_m.get("Principled BSDF")
    if bsdf_m:
        bsdf_m.inputs['Base Color'].default_value = (0.28, 0.22, 0.12, 1.0)
        bsdf_m.inputs['Metallic'].default_value = 0.85
        bsdf_m.inputs['Roughness'].default_value = 0.30

    return wood_mat, metal_mat

def add_box(bm, center, size):
    res = bmesh.ops.create_cube(bm, size=1.0)
    verts = res['verts']
    bmesh.ops.scale(bm, vec=size, verts=verts)
    bmesh.ops.translate(bm, vec=center, verts=verts)
    return verts

def add_cylinder(bm, center, radius, height, axis='Z', segments=16):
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

    f_bot = bm.faces.new(reversed(bot_verts))
    f_top = bm.faces.new(top_verts)
    f_bot.smooth = False
    f_top.smooth = False

    return bot_verts + top_verts

def build_cabinet():
    clean_scene()
    wood_mat, metal_mat = create_materials()

    # Create Primary Wood Structure Mesh
    wood_mesh = bpy.data.meshes.new("Cabinet_Wood_Mesh")
    wood_obj = bpy.data.objects.new("Tall_Single_Door_Cabinet", wood_mesh)
    bpy.context.collection.objects.link(wood_obj)
    wood_obj.data.materials.append(wood_mat)

    bm_wood = bmesh.new()

    # 1. Base / Plinth Assembly
    foot_size = (0.06, 0.06, 0.09)
    add_box(bm_wood, (-0.23, -0.19, 0.045), foot_size)
    add_box(bm_wood, (0.23, -0.19, 0.045), foot_size)
    add_box(bm_wood, (-0.23, 0.19, 0.045), foot_size)
    add_box(bm_wood, (0.23, 0.19, 0.045), foot_size)

    # Plinth Aprons (aligned flush with back plane Y = +0.22)
    add_box(bm_wood, (0, -0.205, 0.06), (0.42, 0.03, 0.06))
    add_box(bm_wood, (0, 0.205, 0.06), (0.42, 0.03, 0.06))
    add_box(bm_wood, (-0.24, 0, 0.06), (0.03, 0.38, 0.06))
    add_box(bm_wood, (0.24, 0, 0.06), (0.03, 0.38, 0.06))

    # Plinth Top Trim Slab (front overhang, back flush at Y = +0.22)
    add_box(bm_wood, (0, -0.015, 0.095), (0.54, 0.47, 0.02))

    # 2. Cabinet Carcase Body
    # Side Walls
    add_box(bm_wood, (-0.245, 0, 0.925), (0.03, 0.44, 1.64))
    add_box(bm_wood, (0.245, 0, 0.925), (0.03, 0.44, 1.64))
    # Bottom & Top Horizontal Frames
    add_box(bm_wood, (0, 0, 0.12), (0.46, 0.44, 0.03))
    add_box(bm_wood, (0, 0, 1.73), (0.46, 0.44, 0.03))

    # Back Panel - full height coverage connecting flush from plinth trim slab (Z=0.085) to crown molding (Z=1.745)
    add_box(bm_wood, (0, 0.21, 0.915), (0.46, 0.02, 1.66))

    # Side Inset Panels Details
    add_box(bm_wood, (-0.262, 0, 1.30), (0.008, 0.32, 0.65))
    add_box(bm_wood, (-0.262, 0, 0.55), (0.008, 0.32, 0.60))
    add_box(bm_wood, (0.262, 0, 1.30), (0.008, 0.32, 0.65))
    add_box(bm_wood, (0.262, 0, 0.55), (0.008, 0.32, 0.60))

    # Internal Shelves
    for z_shelf in [0.52, 0.92, 1.32]:
        add_box(bm_wood, (0, 0.01, z_shelf), (0.45, 0.38, 0.018))

    # 3. Molded Top Crown Cap (front & side overhangs, flat/flush back face at Y = +0.22)
    add_box(bm_wood, (0, -0.0125, 1.755), (0.53, 0.465, 0.02))
    add_box(bm_wood, (0, -0.0225, 1.780), (0.555, 0.485, 0.03))
    add_box(bm_wood, (0, -0.0325, 1.805), (0.575, 0.505, 0.02))
    add_box(bm_wood, (0, -0.0375, 1.820), (0.585, 0.515, 0.01))

    # 4. Single Front Door Assembly
    door_y = -0.231
    # Frame Stiles & Rails
    add_box(bm_wood, (-0.21375, door_y, 0.925), (0.0625, 0.022, 1.60))
    add_box(bm_wood, (0.21375, door_y, 0.925), (0.0625, 0.022, 1.60))
    add_box(bm_wood, (0, door_y, 1.70125), (0.365, 0.022, 0.0475))
    add_box(bm_wood, (0, door_y, 0.14875), (0.365, 0.022, 0.0475))
    add_box(bm_wood, (0, door_y, 0.85000), (0.365, 0.022, 0.0550))

    # Recessed Backings
    add_box(bm_wood, (0, door_y + 0.005, 1.275), (0.365, 0.010, 0.795))
    add_box(bm_wood, (0, door_y + 0.005, 0.499), (0.365, 0.010, 0.647))

    # Raised Decorative Inner Door Panels
    add_box(bm_wood, (0, door_y - 0.003, 1.275), (0.315, 0.014, 0.745))
    add_box(bm_wood, (0, door_y - 0.003, 0.499), (0.315, 0.014, 0.597))

    bm_wood.to_mesh(wood_mesh)
    bm_wood.free()

    # Create Metal Hardware Mesh (Handle & Hinges)
    metal_mesh = bpy.data.meshes.new("Cabinet_Metal_Mesh")
    metal_obj = bpy.data.objects.new("Cabinet_Hardware", metal_mesh)
    bpy.context.collection.objects.link(metal_obj)
    metal_obj.data.materials.append(metal_mat)

    bm_metal = bmesh.new()

    # Door Handle
    handle_x = 0.18
    handle_y = door_y - 0.012
    handle_z = 0.925

    # Escutcheon Backplate
    add_box(bm_metal, (handle_x, handle_y - 0.002, handle_z), (0.024, 0.004, 0.22))

    # Standoff Mounts
    add_cylinder(bm_metal, (handle_x, handle_y - 0.014, handle_z + 0.08), 0.006, 0.020, axis='Y', segments=12)
    add_cylinder(bm_metal, (handle_x, handle_y - 0.014, handle_z - 0.08), 0.006, 0.020, axis='Y', segments=12)

    # Handle Bar & End Caps
    add_cylinder(bm_metal, (handle_x, handle_y - 0.025, handle_z), 0.007, 0.21, axis='Z', segments=16)
    add_cylinder(bm_metal, (handle_x, handle_y - 0.025, handle_z + 0.108), 0.009, 0.006, axis='Z', segments=12)
    add_cylinder(bm_metal, (handle_x, handle_y - 0.025, handle_z - 0.108), 0.009, 0.006, axis='Z', segments=12)

    # Cabinet Hinges (Left Edge Seam)
    hinge_x = -0.246
    hinge_y = -0.222
    for h_z in [0.28, 0.925, 1.57]:
        add_cylinder(bm_metal, (hinge_x, hinge_y, h_z), 0.0055, 0.045, axis='Z', segments=12)
        add_box(bm_metal, (hinge_x + 0.006, hinge_y + 0.005, h_z), (0.010, 0.012, 0.035))
        add_box(bm_metal, (hinge_x - 0.006, hinge_y + 0.005, h_z), (0.010, 0.012, 0.035))

    bm_metal.to_mesh(metal_mesh)
    bm_metal.free()

    # Join into single cohesive Cabinet Object
    bpy.ops.object.select_all(action='DESELECT')
    wood_obj.select_set(True)
    metal_obj.select_set(True)
    bpy.context.view_layer.objects.active = wood_obj
    bpy.ops.object.join()

    # Apply Bevel Modifier for clean edge highlights
    bevel_mod = wood_obj.modifiers.new(name="Bevel", type='BEVEL')
    bevel_mod.width = 0.0015
    bevel_mod.segments = 2

build_cabinet()