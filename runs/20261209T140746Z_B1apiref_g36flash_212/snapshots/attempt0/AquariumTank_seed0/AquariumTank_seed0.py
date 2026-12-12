import bpy
import bmesh
import math
from mathutils import Vector, Matrix
import random

def clear_scene():
    """Clear default scene objects and materials, reset 3D cursor."""
    if bpy.context.object and bpy.context.object.mode != 'OBJECT':
        bpy.ops.object.mode_set(mode='OBJECT')
    bpy.ops.object.select_all(action='SELECT')
    bpy.ops.object.delete()
    
    for datablock in (bpy.data.meshes, bpy.data.materials, bpy.data.textures, bpy.data.images):
        for item in datablock:
            datablock.remove(item)
            
    bpy.context.scene.cursor.location = (0, 0, 0)

def make_transform(pos, scale):
    """Utility to generate a 4x4 matrix from translation and scale vectors."""
    T = Matrix.Translation(pos)
    S = Matrix.Identity(4)
    S[0][0] = scale[0]
    S[1][1] = scale[1]
    S[2][2] = scale[2]
    return T @ S

def create_aquarium_frame(W, D, H, FW, TH):
    """Creates dark navy metallic frame structure with L-bracket corners and edge rails."""
    bm = bmesh.new()
    
    # 1. Four Vertical Corner L-Posts
    corners = [
        ( W/2,  D/2,  1,  1),
        (-W/2,  D/2, -1,  1),
        (-W/2, -D/2, -1, -1),
        ( W/2, -D/2,  1, -1)
    ]
    
    z_min = FW * 0.7
    z_max = H - FW * 0.7
    
    for cx, cy, sx, sy in corners:
        # L-profile 2D vertices relative to quadrant orientation
        p1 = (cx, cy)
        p2 = (cx - sx * FW, cy)
        p3 = (cx - sx * FW, cy - sy * TH)
        p4 = (cx - sx * TH, cy - sy * TH)
        p5 = (cx - sx * TH, cy - sy * FW)
        p6 = (cx, cy - sy * FW)
        
        poly_2d = [p1, p2, p3, p4, p5, p6]
        
        top_verts = [bm.verts.new((px, py, z_max)) for px, py in poly_2d]
        bot_verts = [bm.verts.new((px, py, z_min)) for px, py in poly_2d]
        
        n = len(poly_2d)
        for i in range(n):
            ni = (i + 1) % n
            bm.faces.new([bot_verts[i], bot_verts[ni], top_verts[ni], top_verts[i]])
            
        bm.faces.new(reversed(top_verts))
        bm.faces.new(bot_verts)
        
        # Rivets along the corner posts
        for z_factor in [0.25, 0.5, 0.75]:
            rz = z_min + z_factor * (z_max - z_min)
            # Rivet on X-facing flange
            rx = cx - sx * (FW * 0.5)
            ry = cy + sy * 0.001
            bmesh.ops.create_icosphere(
                bm, subdivisions=1, radius=0.0045,
                matrix=Matrix.Translation((rx, ry, rz))
            )
            # Rivet on Y-facing flange
            rx2 = cx + sx * 0.001
            ry2 = cy - sy * (FW * 0.5)
            bmesh.ops.create_icosphere(
                bm, subdivisions=1, radius=0.0045,
                matrix=Matrix.Translation((rx2, ry2, rz))
            )

    # 2. Horizontal Top and Bottom Perimeter Bars
    def add_horizontal_rim(z_bottom, bar_h):
        # Long bars (X axis)
        for sy in [-1, 1]:
            y_pos = sy * (D/2 - FW/2)
            mat_x = make_transform((0, y_pos, z_bottom + bar_h/2), (W, FW, bar_h))
            bmesh.ops.create_cube(bm, size=1.0, matrix=mat_x)
            
        # Short bars (Y axis)
        for sx in [-1, 1]:
            x_pos = sx * (W/2 - FW/2)
            mat_y = make_transform((x_pos, 0, z_bottom + bar_h/2), (FW, D - 2*FW, bar_h))
            bmesh.ops.create_cube(bm, size=1.0, matrix=mat_y)

    add_horizontal_rim(0.0, FW)
    add_horizontal_rim(H - FW, FW)

    mesh = bpy.data.meshes.new("FrameMesh")
    bm.to_mesh(mesh)
    bm.free()
    
    obj = bpy.data.objects.new("TankFrame", mesh)
    bpy.context.collection.objects.link(obj)
    
    bev = obj.modifiers.new("Bevel", 'BEVEL')
    bev.width = 0.002
    bev.segments = 2
    
    return obj

def create_glass_panels(W, D, H, FW, glass_t=0.012):
    """Creates the 5 glass panels (4 sides + 1 bottom)."""
    bm = bmesh.new()
    margin = 0.002
    
    # 1. Base Glass Panel
    bw = W - 2 * margin
    bd = D - 2 * margin
    mat_base = make_transform((0, 0, FW * 0.5), (bw, bd, glass_t))
    bmesh.ops.create_cube(bm, size=1.0, matrix=mat_base)
    
    # 2. Front and Back Panels
    pw = W - 2 * margin
    ph = H - FW * 0.8
    for sy in [-1, 1]:
        py = sy * (D/2 - FW/2)
        mat_side = make_transform((0, py, ph/2 + FW*0.4), (pw, glass_t, ph))
        bmesh.ops.create_cube(bm, size=1.0, matrix=mat_side)
        
    # 3. Left and Right Panels
    pd = D - FW - 2 * margin
    for sx in [-1, 1]:
        px = sx * (W/2 - FW/2)
        mat_side = make_transform((px, 0, ph/2 + FW*0.4), (glass_t, pd, ph))
        bmesh.ops.create_cube(bm, size=1.0, matrix=mat_side)

    mesh = bpy.data.meshes.new("GlassPanelsMesh")
    bm.to_mesh(mesh)
    bm.free()
    
    obj = bpy.data.objects.new("GlassPanels", mesh)
    bpy.context.collection.objects.link(obj)
    
    bev = obj.modifiers.new("Bevel", 'BEVEL')
    bev.width = 0.001
    bev.segments = 2
    
    return obj

def create_cactus_plant(base_pos):
    """Generates terracotta pot, soil, pebbles, and ribbed cactus plant."""
    pot_x, pot_y, pot_z = base_pos
    
    # --- Pot ---
    bm_pot = bmesh.new()
    pot_r_bot = 0.12
    pot_r_top = 0.16
    pot_h = 0.24
    lip_h = 0.035
    lip_r = 0.175
    wall_t = 0.014
    
    profile = [
        (0.0, 0.0),
        (pot_r_bot, 0.0),
        (pot_r_top, pot_h - lip_h),
        (lip_r, pot_h - lip_h),
        (lip_r, pot_h),
        (pot_r_top - wall_t, pot_h),
        (pot_r_top - wall_t, pot_h - lip_h - 0.015),
        (pot_r_bot - wall_t, wall_t),
        (0.0, wall_t)
    ]
    
    segs = 32
    pot_grid = []
    for r, z in profile:
        row = []
        if r == 0.0:
            v = bm_pot.verts.new((pot_x, pot_y, pot_z + z))
            row = [v] * segs
        else:
            for i in range(segs):
                angle = i * (2 * math.pi / segs)
                vx = pot_x + r * math.cos(angle)
                vy = pot_y + r * math.sin(angle)
                row.append(bm_pot.verts.new((vx, vy, pot_z + z)))
        pot_grid.append(row)
        
    for j in range(len(profile) - 1):
        r1, _ = profile[j]
        r2, _ = profile[j+1]
        row1 = pot_grid[j]
        row2 = pot_grid[j+1]
        
        if r1 == 0.0:
            for i in range(segs):
                ni = (i + 1) % segs
                bm_pot.faces.new([row1[0], row2[i], row2[ni]])
        elif r2 == 0.0:
            for i in range(segs):
                ni = (i + 1) % segs
                bm_pot.faces.new([row2[0], row1[ni], row1[i]])
        else:
            for i in range(segs):
                ni = (i + 1) % segs
                bm_pot.faces.new([row1[i], row1[ni], row2[ni], row2[i]])

    mesh_pot = bpy.data.meshes.new("PotMesh")
    bm_pot.to_mesh(mesh_pot)
    bm_pot.free()
    pot_obj = bpy.data.objects.new("CactusPot", mesh_pot)
    bpy.context.collection.objects.link(pot_obj)
    
    # --- Soil ---
    bm_soil = bmesh.new()
    soil_z = pot_z + pot_h - lip_h
    soil_r = pot_r_top - wall_t - 0.002
    
    soil_center = bm_soil.verts.new((pot_x, pot_y, soil_z))
    soil_ring = []
    for i in range(segs):
        angle = i * (2 * math.pi / segs)
        vx = pot_x + soil_r * math.cos(angle)
        vy = pot_y + soil_r * math.sin(angle)
        soil_ring.append(bm_soil.verts.new((vx, vy, soil_z)))
    for i in range(segs):
        ni = (i + 1) % segs
        bm_soil.faces.new([soil_center, soil_ring[i], soil_ring[ni]])
        
    random.seed(42)
    for _ in range(40):
        pr = random.uniform(0.01, soil_r * 0.88)
        pangle = random.uniform(0, 2 * math.pi)
        px = pot_x + pr * math.cos(pangle)
        py = pot_y + pr * math.sin(pangle)
        pz = soil_z + 0.003
        psz = random.uniform(0.003, 0.008)
        bmesh.ops.create_icosphere(
            bm_soil, subdivisions=1, radius=psz,
            matrix=Matrix.Translation((px, py, pz))
        )
        
    mesh_soil = bpy.data.meshes.new("SoilMesh")
    bm_soil.to_mesh(mesh_soil)
    bm_soil.free()
    soil_obj = bpy.data.objects.new("CactusSoil", mesh_soil)
    bpy.context.collection.objects.link(soil_obj)

    # --- Cactus Stems and Spines ---
    bm_cac = bmesh.new()
    
    def add_ribbed_stem(cx, cy, sz, height, radius, num_ribs=10, rib_depth=0.015, taper_start=0.72):
        z_steps = 22
        tot_pts = num_ribs * 4
        stem_grid = []
        
        for step in range(z_steps + 1):
            t = step / z_steps
            cz = sz + t * height
            
            if t > taper_start:
                dt = (t - taper_start) / (1.0 - taper_start)
                r_factor = math.sqrt(max(0.0, 1.0 - dt**2))
            else:
                r_factor = 0.9 + 0.1 * (t / taper_start)
                
            cur_r = radius * r_factor
            row = []
            
            for i in range(tot_pts):
                angle = i * (2 * math.pi / tot_pts)
                rib_phase = (i % 4)
                if rib_phase == 0:
                    r_mod = cur_r + rib_depth * r_factor
                elif rib_phase == 2:
                    r_mod = cur_r - rib_depth * 0.4 * r_factor
                else:
                    r_mod = cur_r
                    
                vx = cx + r_mod * math.cos(angle)
                vy = cy + r_mod * math.sin(angle)
                row.append(bm_cac.verts.new((vx, vy, cz)))
            stem_grid.append(row)
            
        for step in range(z_steps):
            row1 = stem_grid[step]
            row2 = stem_grid[step+1]
            for i in range(tot_pts):
                ni = (i + 1) % tot_pts
                bm_cac.faces.new([row1[i], row1[ni], row2[ni], row2[i]])
                
        # Spines on rib ridges
        for step in range(2, z_steps - 1, 2):
            t = step / z_steps
            cz = sz + t * height
            if t > taper_start:
                dt = (t - taper_start) / (1.0 - taper_start)
                r_factor = math.sqrt(max(0.0, 1.0 - dt**2))
            else:
                r_factor = 0.9 + 0.1 * (t / taper_start)
            cur_r = radius * r_factor
            
            for r_idx in range(num_ribs):
                angle = (r_idx * 4) * (2 * math.pi / tot_pts)
                rx = cx + (cur_r + rib_depth * r_factor) * math.cos(angle)
                ry = cy + (cur_r + rib_depth * r_factor) * math.sin(angle)
                
                bmesh.ops.create_icosphere(
                    bm_cac, subdivisions=1, radius=0.003,
                    matrix=Matrix.Translation((rx, ry, cz))
                )
                
                normal = Vector((math.cos(angle), math.sin(angle), 0.15)).normalized()
                for spine_angle in [-0.35, 0.0, 0.35]:
                    sp_dir = Matrix.Rotation(spine_angle, 3, Vector((0, 0, 1))) @ normal
                    sp_dir.z += random.uniform(-0.05, 0.15)
                    sp_dir.normalize()
                    
                    p1 = Vector((rx, ry, cz))
                    p2 = p1 + sp_dir * 0.014
                    
                    v1 = bm_cac.verts.new(p1 + Vector((0, 0, 0.001)))
                    v2 = bm_cac.verts.new(p1 - Vector((0, 0, 0.001)))
                    v_tip = bm_cac.verts.new(p2)
                    bm_cac.faces.new([v1, v2, v_tip])

    # Main stem
    add_ribbed_stem(pot_x, pot_y, soil_z, height=0.34, radius=0.06, num_ribs=10, rib_depth=0.014)
    # Side branch
    add_ribbed_stem(pot_x + 0.08, pot_y + 0.01, soil_z + 0.14, height=0.17, radius=0.038, num_ribs=8, rib_depth=0.01)
    # Small base cactus
    add_ribbed_stem(pot_x - 0.06, pot_y - 0.02, soil_z, height=0.11, radius=0.042, num_ribs=8, rib_depth=0.009)

    mesh_cac = bpy.data.meshes.new("CactusMesh")
    bm_cac.to_mesh(mesh_cac)
    bm_cac.free()
    cac_obj = bpy.data.objects.new("CactusPlant", mesh_cac)
    bpy.context.collection.objects.link(cac_obj)
    
    for poly in cac_obj.data.polygons:
        poly.use_smooth = True
    for poly in pot_obj.data.polygons:
        poly.use_smooth = True

    return pot_obj, soil_obj, cac_obj

def setup_materials(frame_obj, glass_obj, pot_obj, soil_obj, cac_obj):
    """Assigns procedural materials for dark navy frame, tinted glass, pot, and cactus."""
    # 1. Dark Navy Blue Metallic Frame Material
    mat_frame = bpy.data.materials.new(name="DarkNavyMetallic")
    mat_frame.use_nodes = True
    bsdf_f = mat_frame.node_tree.nodes.get("Principled BSDF")
    if bsdf_f:
        bsdf_f.inputs['Base Color'].default_value = (0.01, 0.025, 0.07, 1.0)
        bsdf_f.inputs['Metallic'].default_value = 0.92
        bsdf_f.inputs['Roughness'].default_value = 0.22
    frame_obj.data.materials.append(mat_frame)
    
    # 2. Dark Tinted Transparent Glass Material
    mat_glass = bpy.data.materials.new(name="DarkTintedGlass")
    mat_glass.use_nodes = True
    bsdf_g = mat_glass.node_tree.nodes.get("Principled BSDF")
    if bsdf_g:
        bsdf_g.inputs['Base Color'].default_value = (0.04, 0.07, 0.09, 1.0)
        bsdf_g.inputs['Roughness'].default_value = 0.04
        bsdf_g.inputs['IOR'].default_value = 1.52
        if 'Transmission Weight' in bsdf_g.inputs:
            bsdf_g.inputs['Transmission Weight'].default_value = 0.85
        elif 'Transmission' in bsdf_g.inputs:
            bsdf_g.inputs['Transmission'].default_value = 0.85
    glass_obj.data.materials.append(mat_glass)
    
    # 3. Terracotta Pot Material
    mat_pot = bpy.data.materials.new(name="Terracotta")
    mat_pot.use_nodes = True
    bsdf_p = mat_pot.node_tree.nodes.get("Principled BSDF")
    if bsdf_p:
        bsdf_p.inputs['Base Color'].default_value = (0.42, 0.16, 0.08, 1.0)
        bsdf_p.inputs['Roughness'].default_value = 0.78
    pot_obj.data.materials.append(mat_pot)
    
    # 4. Soil Material
    mat_soil = bpy.data.materials.new(name="DarkSoil")
    mat_soil.use_nodes = True
    bsdf_s = mat_soil.node_tree.nodes.get("Principled BSDF")
    if bsdf_s:
        bsdf_s.inputs['Base Color'].default_value = (0.07, 0.04, 0.03, 1.0)
        bsdf_s.inputs['Roughness'].default_value = 0.9
    soil_obj.data.materials.append(mat_soil)
    
    # 5. Cactus Green Material
    mat_cac = bpy.data.materials.new(name="CactusGreen")
    mat_cac.use_nodes = True
    bsdf_c = mat_cac.node_tree.nodes.get("Principled BSDF")
    if bsdf_c:
        bsdf_c.inputs['Base Color'].default_value = (0.05, 0.22, 0.07, 1.0)
        bsdf_c.inputs['Roughness'].default_value = 0.55
    cac_obj.data.materials.append(mat_cac)

def build_aquarium_scene():
    clear_scene()
    
    # Tank Dimensions
    W = 1.4   # Width (X)
    D = 0.8   # Depth (Y)
    H = 0.85  # Height (Z)
    FW = 0.04 # Frame edge width
    TH = 0.007 # Frame metal thickness
    
    # Build Geometry
    frame_obj = create_aquarium_frame(W, D, H, FW, TH)
    glass_obj = create_glass_panels(W, D, H, FW, glass_t=0.012)
    
    # Cactus Position (Inside near left side)
    cactus_base = (-0.35, 0.0, FW * 0.5 + 0.006)
    pot_obj, soil_obj, cac_obj = create_cactus_plant(cactus_base)
    
    # Apply Shaders
    setup_materials(frame_obj, glass_obj, pot_obj, soil_obj, cac_obj)

build_aquarium_scene()
