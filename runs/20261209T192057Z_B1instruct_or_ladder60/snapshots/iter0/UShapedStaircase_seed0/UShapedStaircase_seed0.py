import bpy
import bmesh
import math

def clear_scene():
    bpy.ops.object.select_all(action='SELECT')
    bpy.ops.object.delete(confirm=False)

def set_bsdf_prop(node, names, value):
    if isinstance(names, str):
        names = [names]
    for name in names:
        if name in node.inputs:
            node.inputs[name].default_value = value
            return

def create_materials():
    # Structural frame material - Dark Navy/Purple metallic finish
    mat_frame = bpy.data.materials.new(name="NavyPurple_Frame_Mat")
    mat_frame.use_nodes = True
    bsdf_frame = mat_frame.node_tree.nodes.get("Principled BSDF")
    if bsdf_frame:
        set_bsdf_prop(bsdf_frame, 'Base Color', (0.05, 0.04, 0.12, 1.0))
        set_bsdf_prop(bsdf_frame, 'Metallic', 0.85)
        set_bsdf_prop(bsdf_frame, 'Roughness', 0.25)

    # Treads material - Dark charcoal/navy finish
    mat_tread = bpy.data.materials.new(name="Dark_Tread_Mat")
    mat_tread.use_nodes = True
    bsdf_tread = mat_tread.node_tree.nodes.get("Principled BSDF")
    if bsdf_tread:
        set_bsdf_prop(bsdf_tread, 'Base Color', (0.07, 0.06, 0.13, 1.0))
        set_bsdf_prop(bsdf_tread, 'Metallic', 0.3)
        set_bsdf_prop(bsdf_tread, 'Roughness', 0.35)

    # Glass balustrade material - Semi-transparent brownish-tinted glass
    mat_glass = bpy.data.materials.new(name="BrownTint_Glass_Mat")
    mat_glass.use_nodes = True
    
    # Safely set material blend modes if supported
    if hasattr(mat_glass, "blend_method"):
        try:
            mat_glass.blend_method = 'BLEND'
        except Exception:
            pass

    bsdf_glass = mat_glass.node_tree.nodes.get("Principled BSDF")
    if bsdf_glass:
        set_bsdf_prop(bsdf_glass, 'Base Color', (0.35, 0.22, 0.12, 1.0))
        set_bsdf_prop(bsdf_glass, ['Transmission Weight', 'Transmission'], 0.85)
        set_bsdf_prop(bsdf_glass, 'Roughness', 0.05)
        set_bsdf_prop(bsdf_glass, 'IOR', 1.52)
        set_bsdf_prop(bsdf_glass, 'Alpha', 0.55)

    return mat_frame, mat_tread, mat_glass

def add_box(bm, x0, y0, z0, x1, y1, z1):
    min_x, max_x = min(x0, x1), max(x0, x1)
    min_y, max_y = min(y0, y1), max(y0, y1)
    min_z, max_z = min(z0, z1), max(z0, z1)
    
    v0 = bm.verts.new((min_x, min_y, min_z))
    v1 = bm.verts.new((max_x, min_y, min_z))
    v2 = bm.verts.new((max_x, max_y, min_z))
    v3 = bm.verts.new((min_x, max_y, min_z))
    
    v4 = bm.verts.new((min_x, min_y, max_z))
    v5 = bm.verts.new((max_x, min_y, max_z))
    v6 = bm.verts.new((max_x, max_y, max_z))
    v7 = bm.verts.new((min_x, max_y, max_z))
    
    bm.faces.new((v0, v3, v2, v1))
    bm.faces.new((v4, v5, v6, v7))
    bm.faces.new((v0, v1, v5, v4))
    bm.faces.new((v1, v2, v6, v5))
    bm.faces.new((v2, v3, v7, v6))
    bm.faces.new((v3, v0, v4, v7))

def add_sloped_beam(bm, x_center, width, y0, z0, y1, z1, depth_z):
    x_min = x_center - width / 2.0
    x_max = x_center + width / 2.0
    
    v0 = bm.verts.new((x_min, y0, z0 - depth_z))
    v1 = bm.verts.new((x_max, y0, z0 - depth_z))
    v2 = bm.verts.new((x_max, y0, z0))
    v3 = bm.verts.new((x_min, y0, z0))
    
    v4 = bm.verts.new((x_min, y1, z1 - depth_z))
    v5 = bm.verts.new((x_max, y1, z1 - depth_z))
    v6 = bm.verts.new((x_max, y1, z1))
    v7 = bm.verts.new((x_min, y1, z1))
    
    bm.faces.new((v0, v3, v2, v1))
    bm.faces.new((v4, v5, v6, v7))
    bm.faces.new((v0, v1, v5, v4))
    bm.faces.new((v3, v7, v6, v2))
    bm.faces.new((v0, v4, v7, v3))
    bm.faces.new((v1, v2, v6, v5))

def add_sloped_panel(bm, x_center, thickness, y0, z0, y1, z1, height_z):
    x_min = x_center - thickness / 2.0
    x_max = x_center + thickness / 2.0
    
    v0 = bm.verts.new((x_min, y0, z0))
    v1 = bm.verts.new((x_max, y0, z0))
    v2 = bm.verts.new((x_max, y0, z0 + height_z))
    v3 = bm.verts.new((x_min, y0, z0 + height_z))
    
    v4 = bm.verts.new((x_min, y1, z1))
    v5 = bm.verts.new((x_max, y1, z1))
    v6 = bm.verts.new((x_max, y1, z1 + height_z))
    v7 = bm.verts.new((x_min, y1, z1 + height_z))
    
    bm.faces.new((v0, v3, v2, v1))
    bm.faces.new((v4, v5, v6, v7))
    bm.faces.new((v0, v1, v5, v4))
    bm.faces.new((v3, v7, v6, v2))
    bm.faces.new((v0, v4, v7, v3))
    bm.faces.new((v1, v2, v6, v5))

def build_u_staircase():
    clear_scene()
    mat_frame, mat_tread, mat_glass = create_materials()

    # Parametric stair dimensions
    N_STEPS = 8
    RUN = 0.28
    RISE = 0.175
    FLIGHT_RUN = N_STEPS * RUN  # 2.24m
    LANDING_HEIGHT = N_STEPS * RISE  # 1.40m
    
    # Coordinates
    # Flight 1: X in [-1.20, -0.10], Y: 0 -> 2.24, Z: 0 -> 1.40
    # Landing: X in [-1.20, 1.20], Y: 2.24 -> 3.44, Z: 1.40
    # Flight 2: X in [0.10, 1.20], Y: 2.24 -> 0, Z: 1.40 -> 2.80

    # ==========================================
    # 1. STRUCTURAL FRAMING MESH
    # ==========================================
    bm_struct = bmesh.new()
    
    # A. Landing Support Columns (4 corner posts)
    col_w = 0.10
    col_z_top = LANDING_HEIGHT - 0.20
    add_box(bm_struct, -1.22, 2.24, 0, -1.22 + col_w, 2.24 + col_w, col_z_top)
    add_box(bm_struct, -1.22, 3.44 - col_w, 0, -1.22 + col_w, 3.44, col_z_top)
    add_box(bm_struct, 1.22 - col_w, 3.44 - col_w, 0, 1.22, 3.44, col_z_top)
    add_box(bm_struct, 1.22 - col_w, 2.24, 0, 1.22, 2.24 + col_w, col_z_top)

    # B. Landing Perimeter Beams & Joists
    add_box(bm_struct, -1.23, 2.24, LANDING_HEIGHT - 0.20, -1.13, 3.44, LANDING_HEIGHT) # Left beam
    add_box(bm_struct, 1.13, 2.24, LANDING_HEIGHT - 0.20, 1.23, 3.44, LANDING_HEIGHT)  # Right beam
    add_box(bm_struct, -1.23, 3.34, LANDING_HEIGHT - 0.20, 1.23, 3.44, LANDING_HEIGHT) # Back beam
    add_box(bm_struct, -1.23, 2.24, LANDING_HEIGHT - 0.20, 1.23, 2.34, LANDING_HEIGHT) # Front beam
    # Transverse support joists
    add_box(bm_struct, -1.13, 2.60, LANDING_HEIGHT - 0.16, 1.13, 2.68, LANDING_HEIGHT - 0.04)
    add_box(bm_struct, -1.13, 3.00, LANDING_HEIGHT - 0.16, 1.13, 3.08, LANDING_HEIGHT - 0.04)

    # C. Stair Stringers
    stringer_w = 0.06
    stringer_depth = 0.22
    # Flight 1 Stringers
    add_sloped_beam(bm_struct, -1.20, stringer_w, 0, 0, FLIGHT_RUN, LANDING_HEIGHT, stringer_depth)
    add_sloped_beam(bm_struct, -0.10, stringer_w, 0, 0, FLIGHT_RUN, LANDING_HEIGHT, stringer_depth)
    # Flight 2 Stringers
    add_sloped_beam(bm_struct, 1.20, stringer_w, FLIGHT_RUN, LANDING_HEIGHT, 0, LANDING_HEIGHT * 2, stringer_depth)
    add_sloped_beam(bm_struct, 0.10, stringer_w, FLIGHT_RUN, LANDING_HEIGHT, 0, LANDING_HEIGHT * 2, stringer_depth)

    # D. Balustrade Base Shoes (Metal channels holding glass bottom)
    shoe_w = 0.04
    shoe_h = 0.08
    shoe_z_base = 0.02
    # Flight 1 Base Shoes
    add_sloped_beam(bm_struct, -1.24, shoe_w, 0, shoe_z_base + shoe_h, FLIGHT_RUN, LANDING_HEIGHT + shoe_z_base + shoe_h, shoe_h)
    add_sloped_beam(bm_struct, -0.06, shoe_w, 0, shoe_z_base + shoe_h, FLIGHT_RUN, LANDING_HEIGHT + shoe_z_base + shoe_h, shoe_h)
    # Flight 2 Base Shoes
    add_sloped_beam(bm_struct, 1.24, shoe_w, FLIGHT_RUN, LANDING_HEIGHT + shoe_z_base + shoe_h, 0, LANDING_HEIGHT * 2 + shoe_z_base + shoe_h, shoe_h)
    add_sloped_beam(bm_struct, 0.06, shoe_w, FLIGHT_RUN, LANDING_HEIGHT + shoe_z_base + shoe_h, 0, LANDING_HEIGHT * 2 + shoe_z_base + shoe_h, shoe_h)
    # Landing Base Shoes
    add_box(bm_struct, -1.26, 2.24, LANDING_HEIGHT + shoe_z_base, -1.22, 3.44, LANDING_HEIGHT + shoe_z_base + shoe_h) # Landing Outer Left
    add_box(bm_struct, -1.26, 3.40, LANDING_HEIGHT + shoe_z_base, 1.26, 3.44, LANDING_HEIGHT + shoe_z_base + shoe_h)  # Landing Back
    add_box(bm_struct, 1.22, 2.24, LANDING_HEIGHT + shoe_z_base, 1.26, 3.44, LANDING_HEIGHT + shoe_z_base + shoe_h)   # Landing Outer Right
    add_box(bm_struct, -0.08, 2.22, LANDING_HEIGHT + shoe_z_base, 0.08, 2.26, LANDING_HEIGHT + shoe_z_base + shoe_h)   # Landing Inner Well

    # E. Handrails (Top Capping Rails over glass)
    rail_w = 0.05
    rail_h = 0.04
    glass_top = 1.02 # Height of handrail above tread/shoe line
    # Outer Flight 1 Handrail
    add_sloped_beam(bm_struct, -1.24, rail_w, 0, glass_top + rail_h, FLIGHT_RUN, LANDING_HEIGHT + glass_top + rail_h, rail_h)
    # Inner Flight 1 Handrail
    add_sloped_beam(bm_struct, -0.06, rail_w, 0, glass_top + rail_h, FLIGHT_RUN, LANDING_HEIGHT + glass_top + rail_h, rail_h)
    # Outer Flight 2 Handrail
    add_sloped_beam(bm_struct, 1.24, rail_w, FLIGHT_RUN, LANDING_HEIGHT + glass_top + rail_h, 0, LANDING_HEIGHT * 2 + glass_top + rail_h, rail_h)
    # Inner Flight 2 Handrail
    add_sloped_beam(bm_struct, 0.06, rail_w, FLIGHT_RUN, LANDING_HEIGHT + glass_top + rail_h, 0, LANDING_HEIGHT * 2 + glass_top + rail_h, rail_h)
    # Landing Handrails
    add_box(bm_struct, -1.265, 2.24, LANDING_HEIGHT + glass_top, -1.215, 3.44, LANDING_HEIGHT + glass_top + rail_h) # Left
    add_box(bm_struct, -1.265, 3.415, LANDING_HEIGHT + glass_top, 1.265, 3.465, LANDING_HEIGHT + glass_top + rail_h) # Back
    add_box(bm_struct, 1.215, 2.24, LANDING_HEIGHT + glass_top, 1.265, 3.44, LANDING_HEIGHT + glass_top + rail_h)   # Right
    add_box(bm_struct, -0.085, 2.215, LANDING_HEIGHT + glass_top, 0.085, 2.265, LANDING_HEIGHT + glass_top + rail_h) # Inner gap back

    # Finalize Structural Mesh
    mesh_struct = bpy.data.meshes.new("Staircase_Structure_Mesh")
    bm_struct.to_mesh(mesh_struct)
    bm_struct.free()
    obj_struct = bpy.data.objects.new("Staircase_Structure", mesh_struct)
    bpy.context.collection.objects.link(obj_struct)
    obj_struct.data.materials.append(mat_frame)

    # ==========================================
    # 2. TREADS & LANDING DECK MESH
    # ==========================================
    bm_treads = bmesh.new()
    tread_thick = 0.045
    
    # Flight 1 Treads
    for i in range(N_STEPS):
        y0 = i * RUN
        y1 = (i + 1) * RUN + 0.02 # Slight overlap
        z1 = (i + 1) * RISE
        z0 = z1 - tread_thick
        add_box(bm_treads, -1.17, y0, z0, -0.13, y1, z1)

    # Intermediate Landing Deck Floor
    add_box(bm_treads, -1.18, 2.24, LANDING_HEIGHT - tread_thick, 1.18, 3.42, LANDING_HEIGHT)

    # Flight 2 Treads
    for i in range(N_STEPS):
        y0 = FLIGHT_RUN - i * RUN
        y1 = FLIGHT_RUN - (i + 1) * RUN - 0.02
        z1 = LANDING_HEIGHT + (i + 1) * RISE
        z0 = z1 - tread_thick
        add_box(bm_treads, 0.13, y1, z0, 1.17, y0, z1)

    mesh_treads = bpy.data.meshes.new("Staircase_Treads_Mesh")
    bm_treads.to_mesh(mesh_treads)
    bm_treads.free()
    obj_treads = bpy.data.objects.new("Staircase_Treads", mesh_treads)
    bpy.context.collection.objects.link(obj_treads)
    obj_treads.data.materials.append(mat_tread)

    # ==========================================
    # 3. GLASS BALUSTRADES MESH
    # ==========================================
    bm_glass = bmesh.new()
    glass_thick = 0.015
    glass_h = 1.00
    g_z_start = 0.02

    # A. Flight Glass Panels
    # Outer Flight 1 Glass
    add_sloped_panel(bm_glass, -1.24, glass_thick, 0, g_z_start, FLIGHT_RUN, LANDING_HEIGHT + g_z_start, glass_h)
    # Inner Flight 1 Glass
    add_sloped_panel(bm_glass, -0.06, glass_thick, 0, g_z_start, FLIGHT_RUN, LANDING_HEIGHT + g_z_start, glass_h)
    # Outer Flight 2 Glass
    add_sloped_panel(bm_glass, 1.24, glass_thick, FLIGHT_RUN, LANDING_HEIGHT + g_z_start, 0, LANDING_HEIGHT * 2 + g_z_start, glass_h)
    # Inner Flight 2 Glass
    add_sloped_panel(bm_glass, 0.06, glass_thick, FLIGHT_RUN, LANDING_HEIGHT + g_z_start, 0, LANDING_HEIGHT * 2 + g_z_start, glass_h)

    # B. Landing Glass Panels
    z_land_g = LANDING_HEIGHT + g_z_start
    # Landing Outer Left
    add_box(bm_glass, -1.24 - glass_thick/2, 2.24, z_land_g, -1.24 + glass_thick/2, 3.44, z_land_g + glass_h)
    # Landing Back Perimeter
    add_box(bm_glass, -1.24, 3.44 - glass_thick/2, z_land_g, 1.24, 3.44 + glass_thick/2, z_land_g + glass_h)
    # Landing Outer Right
    add_box(bm_glass, 1.24 - glass_thick/2, 2.24, z_land_g, 1.24 + glass_thick/2, 3.44, z_land_g + glass_h)
    # Landing Inner Well Glass
    add_box(bm_glass, -0.06, 2.24 - glass_thick/2, z_land_g, 0.06, 2.24 + glass_thick/2, z_land_g + glass_h)

    mesh_glass = bpy.data.meshes.new("Staircase_Glass_Mesh")
    bm_glass.to_mesh(mesh_glass)
    bm_glass.free()
    obj_glass = bpy.data.objects.new("Staircase_Glass", mesh_glass)
    bpy.context.collection.objects.link(obj_glass)
    obj_glass.data.materials.append(mat_glass)

    # Add Bevel modifiers to structure and treads for realistic quad highlight edges
    for obj in [obj_struct, obj_treads]:
        bevel = obj.modifiers.new(name="Bevel", type='BEVEL')
        bevel.width = 0.003
        bevel.segments = 2
        bevel.limit_method = 'ANGLE'
        bevel.angle_limit = math.radians(35)

    # Ensure clean smooth shading on polygon faces
    for obj in [obj_struct, obj_treads, obj_glass]:
        for poly in obj.data.polygons:
            poly.use_smooth = True

if __name__ == "__main__":
    build_u_staircase()