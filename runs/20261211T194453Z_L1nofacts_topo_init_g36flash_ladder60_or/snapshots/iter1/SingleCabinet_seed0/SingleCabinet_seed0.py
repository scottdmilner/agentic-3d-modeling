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

def add_quad_cylinder(bm, center, radius, height, axis='Z', m=3):
    """Creates a cylinder capped entirely with quads (no n-gons or triangle fans)."""
    segments = 4 * m
    half_h = height / 2.0
    cx, cy, cz = center

    bot_ring = []
    top_ring = []

    for i in range(segments):
        angle = 2.0 * math.pi * i / segments - math.pi / 4.0
        ca = math.cos(angle) * radius
        sa = math.sin(angle) * radius

        if axis == 'Z':
            p_bot = Vector((cx + ca, cy + sa, cz - half_h))
            p_top = Vector((cx + ca, cy + sa, cz + half_h))
        elif axis == 'Y':
            p_bot = Vector((cx + ca, cy - half_h, cz + sa))
            p_top = Vector((cx + ca, cy + half_h, cz + sa))
        elif axis == 'X':
            p_bot = Vector((cx - half_h, cy + ca, cz + sa))
            p_top = Vector((cx + half_h, cy + ca, cz + sa))

        bot_ring.append(bm.verts.new(p_bot))
        top_ring.append(bm.verts.new(p_top))

    # Side quad faces
    for i in range(segments):
        ni = (i + 1) % segments
        f = bm.faces.new([bot_ring[i], bot_ring[ni], top_ring[ni], top_ring[i]])
        f.smooth = True

    # Helper function to grid-fill the top and bottom caps with pure quads
    def cap_ring(ring_verts, is_top):
        r_in = radius * 0.55
        grid_verts = [[None for _ in range(m + 1)] for _ in range(m + 1)]

        for u in range(m + 1):
            for v in range(m + 1):
                lx = -r_in + (2.0 * r_in * u / m)
                ly = -r_in + (2.0 * r_in * v / m)

                if is_top:
                    h_val = cz + half_h if axis == 'Z' else (cy + half_h if axis == 'Y' else cx + half_h)
                else:
                    h_val = cz - half_h if axis == 'Z' else (cy - half_h if axis == 'Y' else cx - half_h)

                if axis == 'Z':
                    pos = Vector((cx + lx, cy + ly, h_val))
                elif axis == 'Y':
                    pos = Vector((cx + lx, h_val, cz + ly))
                elif axis == 'X':
                    pos = Vector((h_val, cy + lx, cz + ly))

                grid_verts[u][v] = bm.verts.new(pos)

        # Inner m x m quads
        for u in range(m):
            for v in range(m):
                v00 = grid_verts[u][v]
                v10 = grid_verts[u + 1][v]
                v11 = grid_verts[u + 1][v + 1]
                v01 = grid_verts[u][v + 1]
                if is_top:
                    bm.faces.new([v00, v10, v11, v01])
                else:
                    bm.faces.new([v00, v01, v11, v10])

        # Outer connecting ring of quads
        perim = []
        for v in range(m):
            perim.append(grid_verts[m][v])
        for u in range(m, 0, -1):
            perim.append(grid_verts[u][m])
        for v in range(m, 0, -1):
            perim.append(grid_verts[0][v])
        for u in range(m):
            perim.append(grid_verts[u][0])

        for k in range(segments):
            nk = (k + 1) % segments
            g_curr = perim[k]
            g_next = perim[nk]
            r_curr = ring_verts[k]
            r_next = ring_verts[nk]

            if is_top:
                bm.faces.new([r_curr, r_next, g_next, g_curr])
            else:
                bm.faces.new([r_curr, g_curr, g_next, r_next])

    cap_ring(top_ring, is_top=True)
    cap_ring(bot_ring, is_top=False)

    return bot_ring + top_ring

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

    # Plinth Top Trim Slab (Z: 0.085 to 0.110)
    add_box(bm_wood, (0, 0, 0.0975), (0.54, 0.47, 0.025))

    # 2. Cabinet Carcase Body
    # Side Wall Main Support Boxes (Z: 0.110 to 1.745)
    add_box(bm_wood, (-0.245, 0, 0.9275), (0.03, 0.44, 1.635))
    add_box(bm_wood, (0.245, 0, 0.9275), (0.03, 0.44, 1.635))

    # Bottom & Top Horizontal Frame Planks
    add_box(bm_wood, (0, 0, 0.125), (0.46, 0.44, 0.03))
    add_box(bm_wood, (0, 0, 1.730), (0.46, 0.44, 0.03))

    # Back Panel
    add_box(bm_wood, (0, 0.21, 0.9275), (0.46, 0.02, 1.635))

    # Side Wall Outer Framing (Flush outer surfaces meeting top molding and base trim cleanly without open slits)
    # Left Side Outer Framing (X centered at -0.256, width 0.012 -> outer surface at X = -0.262)
    add_box(bm_wood, (-0.256, -0.19, 0.9275), (0.012, 0.06, 1.635))  # Left Front Stile (Z: 0.110..1.745)
    add_box(bm_wood, (-0.256, 0.19, 0.9275), (0.012, 0.06, 1.635))   # Left Back Stile (Z: 0.110..1.745)
    add_box(bm_wood, (-0.256, 0, 1.685), (0.012, 0.32, 0.12))       # Left Top Rail (flush with crown)
    add_box(bm_wood, (-0.256, 0, 0.9125), (0.012, 0.32, 0.125))     # Left Middle Rail
    add_box(bm_wood, (-0.256, 0, 0.1775), (0.012, 0.32, 0.145))     # Left Bottom Rail (flush with plinth slab)
    # Left Recessed Inner Panels
    add_box(bm_wood, (-0.251, 0, 1.30), (0.008, 0.30, 0.63))
    add_box(bm_wood, (-0.251, 0, 0.55), (0.008, 0.30, 0.58))

    # Right Side Outer Framing (X centered at +0.256)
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

    # 3. Molded Top Crown Cap (Z: 1.745 to 1.830)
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
    add_quad_cylinder(bm_metal, (handle_x, handle_y - 0.014, handle_z + 0.08), 0.006, 0.020, axis='Y', m=3)
    add_quad_cylinder(bm_metal, (handle_x, handle_y - 0.014, handle_z - 0.08), 0.006, 0.020, axis='Y', m=3)

    # Handle Bar & End Caps
    add_quad_cylinder(bm_metal, (handle_x, handle_y - 0.025, handle_z), 0.007, 0.21, axis='Z', m=3)
    add_quad_cylinder(bm_metal, (handle_x, handle_y - 0.025, handle_z + 0.108), 0.009, 0.006, axis='Z', m=3)
    add_quad_cylinder(bm_metal, (handle_x, handle_y - 0.025, handle_z - 0.108), 0.009, 0.006, axis='Z', m=3)

    # Cabinet Hinges (Left Edge Seam)
    hinge_x = -0.246
    hinge_y = -0.222
    for h_z in [0.28, 0.925, 1.57]:
        add_quad_cylinder(bm_metal, (hinge_x, hinge_y, h_z), 0.0055, 0.045, axis='Z', m=3)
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
