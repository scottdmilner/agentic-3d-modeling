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
    """Creates a 6-face rectangular box with pure quad topology."""
    res = bmesh.ops.create_cube(bm, size=1.0)
    verts = res['verts']
    bmesh.ops.scale(bm, vec=size, verts=verts)
    bmesh.ops.translate(bm, vec=center, verts=verts)
    return verts

def add_quad_cylinder(bm, center, radius, height, axis='Z'):
    """
    Creates an 8-sided cylinder capped with 4 quads on each end.
    Total: 16 faces, all quads. Maximum vertex valence = 4.
    Zero triangles, zero n-gons, zero high-valence poles.
    """
    cx, cy, cz = center
    half_h = height / 2.0
    r = radius
    r_diag = radius * 0.7071067811865476

    offsets = [
        (r, 0.0), (r_diag, r_diag), (0.0, r), (-r_diag, r_diag),
        (-r, 0.0), (-r_diag, -r_diag), (0.0, -r), (r_diag, -r_diag)
    ]

    top_ring = []
    bot_ring = []

    for dx, dy in offsets:
        if axis == 'Z':
            pt_top = Vector((cx + dx, cy + dy, cz + half_h))
            pt_bot = Vector((cx + dx, cy + dy, cz - half_h))
        elif axis == 'Y':
            pt_top = Vector((cx + dx, cy + half_h, cz + dy))
            pt_bot = Vector((cx + dx, cy - half_h, cz + dy))
        elif axis == 'X':
            pt_top = Vector((cx + half_h, cy + dx, cz + dy))
            pt_bot = Vector((cx - half_h, cy + dx, cz + dy))

        top_ring.append(bm.verts.new(pt_top))
        bot_ring.append(bm.verts.new(pt_bot))

    if axis == 'Z':
        top_center = bm.verts.new(Vector((cx, cy, cz + half_h)))
        bot_center = bm.verts.new(Vector((cx, cy, cz - half_h)))
    elif axis == 'Y':
        top_center = bm.verts.new(Vector((cx, cy + half_h, cz)))
        bot_center = bm.verts.new(Vector((cx, cy - half_h, cz)))
    elif axis == 'X':
        top_center = bm.verts.new(Vector((cx + half_h, cy, cz)))
        bot_center = bm.verts.new(Vector((cx - half_h, cy, cz)))

    # 8 Side quad faces
    for i in range(8):
        ni = (i + 1) % 8
        f = bm.faces.new([bot_ring[i], bot_ring[ni], top_ring[ni], top_ring[i]])
        f.smooth = True

    # 4 Top cap quads
    bm.faces.new([top_ring[5], top_ring[6], top_center, top_ring[4]])
    bm.faces.new([top_ring[6], top_ring[7], top_ring[0], top_center])
    bm.faces.new([top_center, top_ring[0], top_ring[1], top_ring[2]])
    bm.faces.new([top_ring[4], top_center, top_ring[2], top_ring[3]])

    # 4 Bottom cap quads
    bm.faces.new([bot_ring[5], bot_ring[4], bot_center, bot_ring[6]])
    bm.faces.new([bot_ring[6], bot_center, bot_ring[0], bot_ring[7]])
    bm.faces.new([bot_center, bot_ring[2], bot_ring[1], bot_ring[0]])
    bm.faces.new([bot_ring[4], bot_ring[3], bot_ring[2], bot_center])

    return bot_ring + top_ring + [top_center, bot_center]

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
    add_box(bm_wood, (-0.23, -0.20, 0.045), foot_size)
    add_box(bm_wood, (0.23, -0.20, 0.045), foot_size)
    add_box(bm_wood, (-0.23, 0.20, 0.045), foot_size)
    add_box(bm_wood, (0.23, 0.20, 0.045), foot_size)

    # Plinth Aprons
    add_box(bm_wood, (0, -0.21, 0.06), (0.42, 0.03, 0.06))
    add_box(bm_wood, (0, 0.21, 0.06), (0.42, 0.03, 0.06))
    add_box(bm_wood, (-0.24, 0, 0.06), (0.03, 0.36, 0.06))
    add_box(bm_wood, (0.24, 0, 0.06), (0.03, 0.36, 0.06))

    # Plinth Top Trim Slab
    add_box(bm_wood, (0, 0, 0.0975), (0.54, 0.47, 0.025))

    # 2. Cabinet Carcase Body
    # Side Wall Main Support Boxes
    add_box(bm_wood, (-0.245, 0, 0.9275), (0.03, 0.44, 1.635))
    add_box(bm_wood, (0.245, 0, 0.9275), (0.03, 0.44, 1.635))

    # Bottom & Top Horizontal Frame Planks
    add_box(bm_wood, (0, 0, 0.125), (0.46, 0.44, 0.03))
    add_box(bm_wood, (0, 0, 1.730), (0.46, 0.44, 0.03))

    # Solid Back Panel
    add_box(bm_wood, (0, 0.21, 0.925), (0.49, 0.025, 1.68))

    # Side Wall Outer Framing
    # Left Side Outer Framing
    add_box(bm_wood, (-0.256, -0.19, 0.9275), (0.012, 0.06, 1.635))  # Left Front Stile
    add_box(bm_wood, (-0.256, 0.19, 0.9275), (0.012, 0.06, 1.635))   # Left Back Stile
    add_box(bm_wood, (-0.256, 0, 1.685), (0.012, 0.32, 0.12))       # Left Top Rail
    add_box(bm_wood, (-0.256, 0, 0.9125), (0.012, 0.32, 0.125))     # Left Middle Rail
    add_box(bm_wood, (-0.256, 0, 0.1775), (0.012, 0.32, 0.145))     # Left Bottom Rail
    # Left Recessed Inner Panels
    add_box(bm_wood, (-0.251, 0, 1.30), (0.008, 0.30, 0.63))
    add_box(bm_wood, (-0.251, 0, 0.55), (0.008, 0.30, 0.58))

    # Right Side Outer Framing
    add_box(bm_wood, (0.256, -0.19, 0.9275), (0.012, 0.06, 1.635))   # Right Front Stile
    add_box(bm_wood, (0.256, 0.19, 0.9275), (0.012, 0.06, 1.635))    # Right Back Stile
    add_box(bm_wood, (0.256, 0, 1.685), (0.012, 0.32, 0.12))        # Right Top Rail
    add_box(bm_wood, (0.256, 0, 0.9125), (0.012, 0.32, 0.125))      # Right Middle Rail
    add_box(bm_wood, (0.256, 0, 0.1775), (0.012, 0.32, 0.145))      # Right Bottom Rail
    # Right Recessed Inner Panels
    add_box(bm_wood, (0.251, 0, 1.30), (0.008, 0.30, 0.63))
    add_box(bm_wood, (0.251, 0, 0.55), (0.008, 0.30, 0.58))

    # Internal Shelves
    for z_shelf in [0.52, 0.92, 1.32]:
        add_box(bm_wood, (0, 0.01, z_shelf), (0.45, 0.38, 0.018))

    # 3. Molded Top Crown Cap
    add_box(bm_wood, (0, 0, 1.7550), (0.530, 0.465, 0.020))
    add_box(bm_wood, (0, 0, 1.7800), (0.555, 0.485, 0.030))
    add_box(bm_wood, (0, 0, 1.8050), (0.575, 0.505, 0.020))
    add_box(bm_wood, (0, 0, 1.8225), (0.585, 0.515, 0.015))

    # 4. Single Front Door Assembly
    door_y = -0.231
    # Frame Stiles & Rails
    add_box(bm_wood, (-0.21375, door_y, 0.9275), (0.0625, 0.022, 1.605))
    add_box(bm_wood, (0.21375, door_y, 0.9275), (0.0625, 0.022, 1.605))
    add_box(bm_wood, (0, door_y, 1.70625), (0.365, 0.022, 0.0475))
    add_box(bm_wood, (0, door_y, 0.14875), (0.365, 0.022, 0.0475))
    add_box(bm_wood, (0, door_y, 0.85000), (0.365, 0.022, 0.0550))

    # Recessed Backings
    add_box(bm_wood, (0, door_y + 0.005, 1.278), (0.365, 0.010, 0.800))
    add_box(bm_wood, (0, door_y + 0.005, 0.499), (0.365, 0.010, 0.647))

    # Raised Decorative Inner Door Panels
    add_box(bm_wood, (0, door_y - 0.003, 1.278), (0.315, 0.014, 0.750))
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
    add_quad_cylinder(bm_metal, (handle_x, handle_y - 0.014, handle_z + 0.08), 0.006, 0.020, axis='Y')
    add_quad_cylinder(bm_metal, (handle_x, handle_y - 0.014, handle_z - 0.08), 0.006, 0.020, axis='Y')

    # Handle Bar & End Caps
    add_quad_cylinder(bm_metal, (handle_x, handle_y - 0.025, handle_z), 0.007, 0.21, axis='Z')
    add_quad_cylinder(bm_metal, (handle_x, handle_y - 0.025, handle_z + 0.108), 0.009, 0.006, axis='Z')
    add_quad_cylinder(bm_metal, (handle_x, handle_y - 0.025, handle_z - 0.108), 0.009, 0.006, axis='Z')

    # Cabinet Hinges (Left Edge Seam)
    hinge_x = -0.246
    hinge_y = -0.222
    for h_z in [0.28, 0.925, 1.57]:
        add_quad_cylinder(bm_metal, (hinge_x, hinge_y, h_z), 0.0055, 0.045, axis='Z')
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

build_cabinet()