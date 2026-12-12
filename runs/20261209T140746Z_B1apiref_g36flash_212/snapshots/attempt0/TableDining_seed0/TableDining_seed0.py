import bpy
import bmesh
import mathutils
from mathutils import Vector, Matrix
import math

def clear_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    for block in [bpy.data.objects, bpy.data.meshes, bpy.data.materials, bpy.data.lights, bpy.data.cameras]:
        for item in block:
            block.remove(item)
    bpy.context.scene.cursor.location = (0, 0, 0)

def add_box(bm, center, size, bevel=0.0, segments=2):
    dx, dy, dz = size
    transform = Matrix.Translation(center) @ Matrix.Scale(dx, 4, (1,0,0)) @ Matrix.Scale(dy, 4, (0,1,0)) @ Matrix.Scale(dz, 4, (0,0,1))
    res = bmesh.ops.create_cube(bm, size=1.0, matrix=transform)
    verts = res['verts']
    if bevel > 0:
        edges = list({e for v in verts for e in v.link_edges})
        try:
            bmesh.ops.bevel(bm, geom=edges, offset=bevel, segments=segments, profile=0.5, affect='EDGES')
        except Exception:
            pass
    return verts

def add_cylinder(bm, center, radius, height, axis='Z', segments=16):
    if axis == 'Z':
        rot = Matrix.Identity(4)
    elif axis == 'Y':
        rot = Matrix.Rotation(math.pi/2, 4, 'X')
    elif axis == 'X':
        rot = Matrix.Rotation(math.pi/2, 4, 'Y')
        
    transform = Matrix.Translation(center) @ rot @ Matrix.Scale(radius, 4, (1,0,0)) @ Matrix.Scale(radius, 4, (0,1,0)) @ Matrix.Scale(height, 4, (0,0,1))
    
    res = bmesh.ops.create_cone(
        bm,
        cap_ends=True,
        cap_tris=False,
        segments=segments,
        radius1=1.0,
        radius2=1.0,
        depth=1.0,
        matrix=transform
    )
    return res['verts']

def add_wood_plank(bm, x_center, width, length, thickness, z_center):
    nx = 8
    ny = 48
    
    hw = width / 2.0 - 0.0012
    hl = length / 2.0
    hz = thickness / 2.0
    
    grid_verts = []
    for ix in range(nx + 1):
        tx = ix / nx
        x = x_center - hw + tx * (2 * hw)
        row = []
        for iy in range(ny + 1):
            ty = iy / ny
            y = -hl + ty * (2 * hl)
            
            lx = x - x_center
            grain1 = math.sin(lx * 190.0 + 3.2 * math.sin(y * 6.5 + lx * 28.0))
            grain2 = math.sin(lx * 400.0 + y * 12.0)
            disp = -0.00065 * max(0.0, grain1 ** 3) - 0.00015 * max(0.0, grain2)
            
            margin_x = hw - abs(lx)
            margin_y = hl - abs(y)
            damp = max(0.0, min(1.0, margin_x / 0.006)) * max(0.0, min(1.0, margin_y / 0.006))
            
            z = (z_center + hz) + disp * damp
            v = bm.verts.new((x, y, z))
            row.append(v)
        grid_verts.append(row)
        
    for ix in range(nx):
        for iy in range(ny):
            v1 = grid_verts[ix][iy]
            v2 = grid_verts[ix+1][iy]
            v3 = grid_verts[ix+1][iy+1]
            v4 = grid_verts[ix][iy+1]
            bm.faces.new((v1, v2, v3, v4))
            
    perim_top = []
    for ix in range(nx):
        perim_top.append((grid_verts[ix][0], grid_verts[ix+1][0]))
    for iy in range(ny):
        perim_top.append((grid_verts[nx][iy], grid_verts[nx][iy+1]))
    for ix in range(nx, 0, -1):
        perim_top.append((grid_verts[ix][ny], grid_verts[ix-1][ny]))
    for iy in range(ny, 0, -1):
        perim_top.append((grid_verts[0][iy], grid_verts[0][iy-1]))
        
    perim_bot_verts = {}
    def get_bot_vert(v_top):
        if v_top not in perim_bot_verts:
            perim_bot_verts[v_top] = bm.verts.new((v_top.co.x, v_top.co.y, z_center - hz))
        return perim_bot_verts[v_top]

    for v1_t, v2_t in perim_top:
        v1_b = get_bot_vert(v1_t)
        v2_b = get_bot_vert(v2_t)
        bm.faces.new((v1_t, v1_b, v2_b, v2_t))
        
    bot_ring = [get_bot_vert(pair[0]) for pair in perim_top]
    bm.faces.new(reversed(bot_ring))

def create_dining_table():
    clear_scene()
    
    mesh = bpy.data.meshes.new("SledDiningTableMesh")
    obj = bpy.data.objects.new("SledDiningTable", mesh)
    bpy.context.collection.objects.link(obj)
    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)
    
    bm = bmesh.new()
    
    # 1. SQUARE TABLETOP WITH WOOD-GRAIN SURFACE PATTERN
    table_w = 1.30
    table_l = 1.30
    table_t = 0.04
    z_top_center = 0.73
    n_planks = 8
    plank_w = table_w / n_planks
    
    for i in range(n_planks):
        x_c = -table_w/2.0 + (i + 0.5) * plank_w
        add_wood_plank(bm, x_c, plank_w, table_l, table_t, z_top_center)
        
    # 2. APRON & MOUNTING FRAME UNDER TABLETOP
    # Side apron rails
    add_box(bm, (-0.48, 0, 0.685), (0.03, 1.08, 0.04), bevel=0.003)
    add_box(bm, (0.48, 0, 0.685), (0.03, 1.08, 0.04), bevel=0.003)
    # Front/Back apron rails
    add_box(bm, (0, -0.48, 0.685), (0.93, 0.03, 0.04), bevel=0.003)
    add_box(bm, (0, 0.48, 0.685), (0.93, 0.03, 0.04), bevel=0.003)
    
    # Corner mounting angle plates with fasteners
    for cx in [-0.48, 0.48]:
        for cy in [-0.48, 0.48]:
            add_box(bm, (cx, cy, 0.66), (0.05, 0.05, 0.01), bevel=0.002)
            add_cylinder(bm, (cx, cy, 0.652), radius=0.006, height=0.008, axis='Z', segments=6)

    # 3. SLED-STYLE RECTANGULAR FRAME BASE (Two Inverted-U Legs)
    leg_x_positions = [-0.52, 0.52]
    leg_y_span = 1.08
    leg_z_top = 0.655
    leg_z_bot = 0.035
    leg_thick_x = 0.03
    leg_thick_y = 0.03
    
    for lx in leg_x_positions:
        # Top attachment rail
        add_box(bm, (lx, 0, leg_z_top), (leg_thick_x, leg_y_span, 0.03), bevel=0.003)
        # Bottom sled runner rail
        add_box(bm, (lx, 0, leg_z_bot), (leg_thick_x, leg_y_span, 0.03), bevel=0.003)
        # Front vertical post
        add_box(bm, (lx, -0.525, 0.345), (leg_thick_x, leg_thick_y, 0.59), bevel=0.003)
        # Back vertical post
        add_box(bm, (lx, 0.525, 0.345), (leg_thick_x, leg_thick_y, 0.59), bevel=0.003)
        
        # Protective floor levelling glides/feet
        add_cylinder(bm, (lx, -0.45, 0.01), radius=0.018, height=0.02, axis='Z', segments=16)
        add_cylinder(bm, (lx, 0.45, 0.01), radius=0.018, height=0.02, axis='Z', segments=16)

    # 4. LOWER CROSSBARS AND SHELF STRUCTURE UNDERNEATH
    y_crossbars = [-0.38, 0.38]
    z_crossbar = 0.20
    
    for cy in y_crossbars:
        # Main crossbar spanning between sled frames
        add_box(bm, (0, cy, z_crossbar), (1.04, 0.03, 0.03), bevel=0.003)
        # Structural connection brackets & bolt details
        for lx in leg_x_positions:
            add_box(bm, (lx * 0.97, cy, z_crossbar), (0.006, 0.045, 0.045), bevel=0.001)
            add_cylinder(bm, (lx * 0.96, cy, z_crossbar), radius=0.005, height=0.006, axis='X', segments=6)

    # Slatted Storage Shelf Structure
    n_slats = 11
    slat_y_start = -0.32
    slat_y_end = 0.32
    slat_z = 0.222
    slat_len_x = 0.98
    slat_w_y = 0.032
    slat_h_z = 0.014
    
    for s in range(n_slats):
        factor = s / (n_slats - 1)
        sy = slat_y_start + factor * (slat_y_end - slat_y_start)
        add_box(bm, (0, sy, slat_z), (slat_len_x, slat_w_y, slat_h_z), bevel=0.002)
        
    # Longitudinal Support Ribs beneath the shelf slats
    add_box(bm, (-0.25, 0, 0.208), (0.012, 0.68, 0.01), bevel=0.001)
    add_box(bm, (0.25, 0, 0.208), (0.012, 0.68, 0.01), bevel=0.001)

    # Convert BMesh to Mesh Object
    bm.to_mesh(mesh)
    bm.free()
    
    # Recalculate face normals and enable smooth shading
    bmesh.ops.recalc_face_normals
    mesh.update()
    
    for poly in mesh.polygons:
        poly.use_smooth = True
        
    bpy.ops.object.shade_auto_smooth()

create_dining_table()