import bpy
import bmesh
import math
from mathutils import Vector, Euler, Matrix

def clear_scene():
    bpy.ops.object.select_all(action='SELECT')
    bpy.ops.object.delete(confirm=False)
    for block in bpy.data.meshes:
        bpy.data.meshes.remove(block)
    for block in bpy.data.materials:
        bpy.data.materials.remove(block)

def create_material(name, color, roughness=0.5, metallic=0.0):
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    bsdf = nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs['Base Color'].default_value = color
        bsdf.inputs['Roughness'].default_value = roughness
        bsdf.inputs['Metallic'].default_value = metallic
    return mat

def add_smooth_and_bevel(obj, bevel_width=0.008, segments=2, subsurf_levels=1):
    for poly in obj.data.polygons:
        poly.use_smooth = True
    if bevel_width > 0:
        bevel = obj.modifiers.new(name="Bevel", type='BEVEL')
        bevel.width = bevel_width
        bevel.segments = segments
        bevel.limit_method = 'ANGLE'
        bevel.angle_limit = math.radians(40)
    if subsurf_levels > 0:
        sub = obj.modifiers.new(name="Subsurf", type='SUBSURF')
        sub.levels = subsurf_levels
        sub.render_levels = subsurf_levels

# --- MATERIALS ---
wood_mat = create_material("Wood_Oak", (0.32, 0.18, 0.09, 1.0), roughness=0.35)
wood_dark_mat = create_material("Wood_Dark", (0.22, 0.12, 0.06, 1.0), roughness=0.4)
brass_mat = create_material("Brass_Caps", (0.80, 0.62, 0.22, 1.0), roughness=0.25, metallic=0.85)
mattress_mat = create_material("Mattress_Green", (0.24, 0.42, 0.28, 1.0), roughness=0.7)
blanket_mat = create_material("Blanket_Pink", (0.90, 0.64, 0.68, 1.0), roughness=0.8)
comforter_mat = create_material("Comforter_Cream", (0.93, 0.91, 0.86, 1.0), roughness=0.85)
pillow_white_mat = create_material("Pillow_White", (0.95, 0.94, 0.92, 1.0), roughness=0.9)
pillow_accent_mat = create_material("Pillow_Rose", (0.82, 0.48, 0.54, 1.0), roughness=0.85)

# --- PROCEDURAL GEOMETRY BUILDERS ---

def build_tapered_leg(name, location, height=0.28, top_w=0.06, bot_w=0.035, cap_height=0.04):
    bm = bmesh.new()
    
    # Wooden upper part of leg
    wood_h = height - cap_height
    v1 = bm.verts.new((-top_w/2, -top_w/2, height))
    v2 = bm.verts.new(( top_w/2, -top_w/2, height))
    v3 = bm.verts.new(( top_w/2,  top_w/2, height))
    v4 = bm.verts.new((-top_w/2,  top_w/2, height))
    
    mid_w = top_w - (top_w - bot_w) * (wood_h / height)
    v5 = bm.verts.new((-mid_w/2, -mid_w/2, cap_height))
    v6 = bm.verts.new(( mid_w/2, -mid_w/2, cap_height))
    v7 = bm.verts.new(( mid_w/2,  mid_w/2, cap_height))
    v8 = bm.verts.new((-mid_w/2,  mid_w/2, cap_height))
    
    bm.faces.new((v4, v3, v2, v1))
    bm.faces.new((v1, v2, v6, v5))
    bm.faces.new((v2, v3, v7, v6))
    bm.faces.new((v3, v4, v8, v7))
    bm.faces.new((v4, v1, v5, v8))
    bm.faces.new((v5, v6, v7, v8))
    
    mesh = bpy.data.meshes.new(name + "_mesh")
    bm.to_mesh(mesh)
    bm.free()
    
    leg_obj = bpy.data.objects.new(name, mesh)
    leg_obj.location = location
    leg_obj.data.materials.append(wood_mat)
    bpy.context.scene.collection.objects.link(leg_obj)
    add_smooth_and_bevel(leg_obj, bevel_width=0.003, segments=2, subsurf_levels=0)
    
    # Brass cap at foot
    bm_cap = bmesh.new()
    cv1 = bm_cap.verts.new((-mid_w/2, -mid_w/2, cap_height))
    cv2 = bm_cap.verts.new(( mid_w/2, -mid_w/2, cap_height))
    cv3 = bm_cap.verts.new(( mid_w/2,  mid_w/2, cap_height))
    cv4 = bm_cap.verts.new((-mid_w/2,  mid_w/2, cap_height))
    
    cv5 = bm_cap.verts.new((-bot_w/2, -bot_w/2, 0.0))
    cv6 = bm_cap.verts.new(( bot_w/2, -bot_w/2, 0.0))
    cv7 = bm_cap.verts.new(( bot_w/2,  bot_w/2, 0.0))
    cv8 = bm_cap.verts.new((-bot_w/2,  bot_w/2, 0.0))
    
    bm_cap.faces.new((cv4, cv3, cv2, cv1))
    bm_cap.faces.new((cv1, cv2, cv6, cv5))
    bm_cap.faces.new((cv2, cv3, cv7, cv6))
    bm_cap.faces.new((cv3, cv4, cv8, cv7))
    bm_cap.faces.new((cv4, cv1, cv5, cv8))
    bm_cap.faces.new((cv5, cv6, cv7, cv8))
    
    cap_mesh = bpy.data.meshes.new(name + "_cap_mesh")
    bm_cap.to_mesh(cap_mesh)
    bm_cap.free()
    
    cap_obj = bpy.data.objects.new(name + "_cap", cap_mesh)
    cap_obj.location = location
    cap_obj.data.materials.append(brass_mat)
    bpy.context.scene.collection.objects.link(cap_obj)
    add_smooth_and_bevel(cap_obj, bevel_width=0.002, segments=2, subsurf_levels=0)

def create_board_panel(name, center, size, num_panels=3, is_headboard=True):
    # Outer frame
    w, th, h = size
    post_w = 0.07
    rail_h = 0.08
    
    # Assembly parent node
    parent_obj = bpy.data.objects.new(name, None)
    parent_obj.location = center
    bpy.context.scene.collection.objects.link(parent_obj)
    
    # Left & Right posts
    for side in (-1, 1):
        post_x = side * (w/2 - post_w/2)
        post_h = h
        bpy.ops.mesh.primitive_cube_add(size=1.0, location=(center[0] + post_x, center[1], center[2] + post_h/2))
        post = bpy.context.active_object
        post.name = f"{name}_Post_{'R' if side>0 else 'L'}"
        post.scale = (post_w, th, post_h)
        post.data.materials.append(wood_mat)
        post.parent = parent_obj
        add_smooth_and_bevel(post, bevel_width=0.005, segments=2, subsurf_levels=0)
        
        # Pyramidal post cap
        cap_h = 0.04
        bm = bmesh.new()
        v1 = bm.verts.new((-post_w/2*1.1, -th/2*1.1, 0))
        v2 = bm.verts.new(( post_w/2*1.1, -th/2*1.1, 0))
        v3 = bm.verts.new(( post_w/2*1.1,  th/2*1.1, 0))
        v4 = bm.verts.new((-post_w/2*1.1,  th/2*1.1, 0))
        top_v = bm.verts.new((0, 0, cap_h))
        bm.faces.new((v4, v3, v2, v1))
        bm.faces.new((v1, v2, top_v))
        bm.faces.new((v2, v3, top_v))
        bm.faces.new((v3, v4, top_v))
        bm.faces.new((v4, v1, top_v))
        cap_mesh = bpy.data.meshes.new("PostCap")
        bm.to_mesh(cap_mesh)
        bm.free()
        cap_obj = bpy.data.objects.new(f"{name}_PostCap_{'R' if side>0 else 'L'}", cap_mesh)
        cap_obj.location = (center[0] + post_x, center[1], center[2] + post_h)
        cap_obj.data.materials.append(wood_mat)
        cap_obj.parent = parent_obj
        bpy.context.scene.collection.objects.link(cap_obj)
        add_smooth_and_bevel(cap_obj, bevel_width=0.003, segments=2, subsurf_levels=0)

    # Top & Bottom Rails
    inner_w = w - 2*post_w
    rail_y = center[1]
    
    # Bottom Rail
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(center[0], rail_y, center[2] + rail_h/2 + 0.05))
    bot_rail = bpy.context.active_object
    bot_rail.scale = (inner_w, th * 0.85, rail_h)
    bot_rail.data.materials.append(wood_mat)
    bot_rail.parent = parent_obj
    add_smooth_and_bevel(bot_rail, bevel_width=0.004, segments=2, subsurf_levels=0)
    
    # Top Rail / Decorative Cap Rail
    top_rail_z = center[2] + h - rail_h/2
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(center[0], rail_y, top_rail_z))
    top_rail = bpy.context.active_object
    top_rail.scale = (inner_w + 0.04, th * 1.25, rail_h * 1.1)
    top_rail.data.materials.append(wood_mat)
    top_rail.parent = parent_obj
    add_smooth_and_bevel(top_rail, bevel_width=0.006, segments=2, subsurf_levels=0)

    # Curved Crown Cap for Headboard
    if is_headboard:
        bm = bmesh.new()
        crown_w = inner_w + 0.06
        crown_h = 0.12
        crown_th = th * 1.1
        segments = 32
        for i in range(segments + 1):
            t = i / segments
            x = (t - 0.5) * crown_w
            z = math.sin(t * math.pi) * crown_h
            bm.verts.new((x, -crown_th/2, z))
            bm.verts.new((x,  crown_th/2, z))
        bm.verts.ensure_lookup_table()
        for i in range(segments):
            v1 = bm.verts[i*2]
            v2 = bm.verts[i*2 + 1]
            v3 = bm.verts[(i+1)*2 + 1]
            v4 = bm.verts[(i+1)*2]
            bm.faces.new((v1, v2, v3, v4))
        
        crown_mesh = bpy.data.meshes.new("CrownMesh")
        bm.to_mesh(crown_mesh)
        bm.free()
        
        crown_obj = bpy.data.objects.new(f"{name}_Crown", crown_mesh)
        crown_obj.location = (center[0], rail_y, top_rail_z + rail_h/2)
        
        # Solidify crown profile
        sol = crown_obj.modifiers.new(name="Solidify", type='SOLIDIFY')
        sol.thickness = 0.04
        sol.offset = 1.0
        
        crown_obj.data.materials.append(wood_mat)
        crown_obj.parent = parent_obj
        bpy.context.scene.collection.objects.link(crown_obj)
        add_smooth_and_bevel(crown_obj, bevel_width=0.004, segments=2, subsurf_levels=1)

    # Inset Recessed Panels
    panel_area_z_start = center[2] + 0.05 + rail_h
    panel_area_z_end = top_rail_z - rail_h/2
    panel_h = panel_area_z_end - panel_area_z_start
    panel_z_center = panel_area_z_start + panel_h/2
    
    total_panel_w = inner_w - 0.04
    single_panel_w = total_panel_w / num_panels
    
    for i in range(num_panels):
        px = center[0] - total_panel_w/2 + (i + 0.5) * single_panel_w
        # Main recessed panel backing
        bpy.ops.mesh.primitive_cube_add(size=1.0, location=(px, rail_y, panel_z_center))
        panel = bpy.context.active_object
        panel.scale = (single_panel_w - 0.03, th * 0.4, panel_h - 0.03)
        panel.data.materials.append(wood_dark_mat)
        panel.parent = parent_obj
        add_smooth_and_bevel(panel, bevel_width=0.003, segments=2, subsurf_levels=0)
        
        # Decorative inner moulding frame around panel
        bpy.ops.mesh.primitive_cube_add(size=1.0, location=(px, rail_y, panel_z_center))
        mould = bpy.context.active_object
        mould.scale = (single_panel_w - 0.015, th * 0.65, panel_h - 0.015)
        mould.data.materials.append(wood_mat)
        mould.parent = parent_obj
        add_smooth_and_bevel(mould, bevel_width=0.004, segments=2, subsurf_levels=0)

def build_bed_frame():
    clear_scene()
    
    # Bed Base Dimensions
    bed_w = 1.60  # Width (X)
    bed_l = 2.05  # Length (Y)
    leg_h = 0.26  # Clearance from floor
    rail_h = 0.16
    rail_th = 0.04
    
    # 4 Corner Tapered Legs
    leg_x = bed_w/2 - 0.045
    leg_y = bed_l/2 - 0.045
    build_tapered_leg("Leg_FL", (-leg_x, -leg_y, 0), height=leg_h)
    build_tapered_leg("Leg_FR", ( leg_x, -leg_y, 0), height=leg_h)
    build_tapered_leg("Leg_BL", (-leg_x,  leg_y, 0), height=leg_h)
    build_tapered_leg("Leg_BR", ( leg_x,  leg_y, 0), height=leg_h)

    # Side Rails
    for side in (-1, 1):
        rx = side * (bed_w/2 - rail_th/2)
        bpy.ops.mesh.primitive_cube_add(size=1.0, location=(rx, 0, leg_h + rail_h/2))
        srail = bpy.context.active_object
        srail.name = f"SideRail_{'R' if side>0 else 'L'}"
        srail.scale = (rail_th, bed_l - 0.1, rail_h)
        srail.data.materials.append(wood_mat)
        add_smooth_and_bevel(srail, bevel_width=0.004, segments=2, subsurf_levels=0)

    # Wooden Slats inside
    num_slats = 10
    slat_w = bed_w - 2 * rail_th - 0.02
    for i in range(num_slats):
        sy = -bed_l/2 + 0.15 + i * ((bed_l - 0.3) / (num_slats - 1))
        bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0, sy, leg_h + 0.02))
        slat = bpy.context.active_object
        slat.scale = (slat_w, 0.07, 0.018)
        slat.data.materials.append(wood_dark_mat)

    # Headboard (Back)
    create_board_panel(
        name="Headboard",
        center=(0, bed_l/2 - 0.03, leg_h),
        size=(bed_w + 0.06, 0.06, 1.05),
        num_panels=3,
        is_headboard=True
    )

    # Footboard (Front)
    create_board_panel(
        name="Footboard",
        center=(0, -bed_l/2 + 0.03, leg_h),
        size=(bed_w + 0.06, 0.06, 0.48),
        num_panels=3,
        is_headboard=False
    )
    
    return bed_w, bed_l, leg_h, rail_h

def build_mattress(bed_w, bed_l, leg_h, rail_h):
    mat_w = bed_w - 0.08
    mat_l = bed_l - 0.12
    mat_h = 0.24
    mat_z = leg_h + 0.05 + mat_h/2

    bm = bmesh.new()
    res_x, res_y, res_z = 16, 24, 6
    bmesh.ops.create_cube(bm, size=1.0)
    
    # Deform box to pillow/mattress soft curve shape
    for v in bm.verts:
        nx, ny, nz = v.co.x * 2.0, v.co.y * 2.0, v.co.z * 2.0
        
        # Soft crown inflation on top and sides
        bulge_z = (1.0 - (nx**4) * 0.15) * (1.0 - (ny**4) * 0.15)
        bulge_xy = 1.0 + 0.04 * (1.0 - nz**2)
        
        v.co.x = v.co.x * mat_w * bulge_xy
        v.co.y = v.co.y * mat_l * bulge_xy
        v.co.z = v.co.z * mat_h * (bulge_z if v.co.z > 0 else 1.0)
        
    mesh = bpy.data.meshes.new("Mattress_Mesh")
    bm.to_mesh(mesh)
    bm.free()

    mattress = bpy.data.objects.new("Mattress", mesh)
    mattress.location = (0, 0, mat_z)
    mattress.data.materials.append(mattress_mat)
    bpy.context.scene.collection.objects.link(mattress)
    
    add_smooth_and_bevel(mattress, bevel_width=0.015, segments=3, subsurf_levels=2)
    return mat_w, mat_l, mat_h, mat_z

def build_pink_blanket(mat_w, mat_l, mat_h, mat_z):
    # Base fitted sheet / light pink blanket covering mattress
    b_w = mat_w + 0.02
    b_l = mat_l + 0.02
    b_h = mat_h + 0.01
    
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    
    for v in bm.verts:
        v.co.x *= b_w
        v.co.y *= b_l
        v.co.z *= b_h
        
        # Pull down sides slightly for drape appearance
        if abs(v.co.x) > b_w * 0.45 or abs(v.co.y) > b_l * 0.45:
            if v.co.z < 0:
                v.co.z -= 0.02

    mesh = bpy.data.meshes.new("Blanket_Mesh")
    bm.to_mesh(mesh)
    bm.free()

    blanket = bpy.data.objects.new("LightPink_Blanket", mesh)
    blanket.location = (0, -0.01, mat_z + 0.004)
    blanket.data.materials.append(blanket_mat)
    bpy.context.scene.collection.objects.link(blanket)
    
    add_smooth_and_bevel(blanket, bevel_width=0.012, segments=3, subsurf_levels=2)

def build_folded_comforter(mat_w, mat_l, mat_h, mat_z):
    # Generates a plush comforter over lower ~60% of the bed with a top fold-over cuff
    comf_w = mat_w + 0.08
    comf_l = mat_l * 0.62
    comf_h = 0.07
    
    start_y = -mat_l/2 - 0.02
    end_y = start_y + comf_l
    top_z = mat_z + mat_h/2 + comf_h/2 + 0.005
    
    # 1. Main Comforter Body
    bm = bmesh.new()
    grid_x, grid_y = 24, 32
    
    for iy in range(grid_y + 1):
        ty = iy / grid_y
        py = start_y + ty * comf_l
        
        for ix in range(grid_x + 1):
            tx = ix / grid_x
            px = (tx - 0.5) * comf_w
            
            # Quilted puffiness pattern using sine waves
            quilt = 0.008 * math.sin(tx * math.pi * 8) * math.sin(ty * math.pi * 12)
            
            # Sagging edges on sides and foot
            drape_z = 0.0
            if abs(px) > comf_w * 0.42:
                drape_z -= (abs(px) - comf_w * 0.42) * 1.2
            if py < (start_y + 0.15):
                drape_z -= (start_y + 0.15 - py) * 0.8
                
            pz = top_z + quilt + drape_z
            bm.verts.new((px, py, pz))
            
    bm.verts.ensure_lookup_table()
    for iy in range(grid_y):
        for ix in range(grid_x):
            v1 = bm.verts[iy * (grid_x + 1) + ix]
            v2 = bm.verts[iy * (grid_x + 1) + ix + 1]
            v3 = bm.verts[(iy + 1) * (grid_x + 1) + ix + 1]
            v4 = bm.verts[(iy + 1) * (grid_x + 1) + ix]
            bm.faces.new((v1, v2, v3, v4))

    mesh = bpy.data.meshes.new("Comforter_Mesh")
    bm.to_mesh(mesh)
    bm.free()

    comforter = bpy.data.objects.new("Folded_Comforter", mesh)
    
    # Add solidify to give real thickness
    sol = comforter.modifiers.new(name="Solidify", type='SOLIDIFY')
    sol.thickness = comf_h
    sol.offset = -1.0
    
    comforter.data.materials.append(comforter_mat)
    bpy.context.scene.collection.objects.link(comforter)
    add_smooth_and_bevel(comforter, bevel_width=0.01, segments=2, subsurf_levels=2)

    # 2. Folded-over Cuff at top edge of comforter
    cuff_l = 0.22
    cuff_h = comf_h * 1.15
    cuff_y = end_y - cuff_l/2
    cuff_z = top_z + cuff_h/2 + 0.005
    
    bm_cuff = bmesh.new()
    bmesh.ops.create_cube(bm_cuff, size=1.0)
    for v in bm_cuff.verts:
        nx, ny, nz = v.co.x*2, v.co.y*2, v.co.z*2
        # Soft plumpness
        bulge = (1.0 - nx**4 * 0.1) * (1.0 - ny**2 * 0.2)
        v.co.x *= comf_w * 0.98
        v.co.y *= cuff_l
        v.co.z *= cuff_h * bulge
        
    cuff_mesh = bpy.data.meshes.new("Comforter_Cuff_Mesh")
    bm_cuff.to_mesh(cuff_mesh)
    bm_cuff.free()
    
    cuff = bpy.data.objects.new("Comforter_Cuff", cuff_mesh)
    cuff.location = (0, cuff_y, cuff_z)
    cuff.rotation_euler = (math.radians(-4), 0, 0)
    cuff.data.materials.append(comforter_mat)
    bpy.context.scene.collection.objects.link(cuff)
    add_smooth_and_bevel(cuff, bevel_width=0.01, segments=3, subsurf_levels=2)

def build_pillow(name, pos, rot_euler, size, material):
    w, l, h = size
    bm = bmesh.new()
    res_x, res_y, res_z = 16, 12, 6
    bmesh.ops.create_cube(bm, size=1.0)
    
    for v in bm.verts:
        nx, ny, nz = v.co.x * 2.0, v.co.y * 2.0, v.co.z * 2.0
        
        # Plump pillow geometry formula using cosine dome
        fx = math.cos(nx * math.pi * 0.46)
        fy = math.cos(ny * math.pi * 0.46)
        bulge = fx * fy
        
        # Center indentation for realistic slept-in look
        indent = 1.0 - 0.15 * math.exp(- (nx**2 + ny**2) * 2.0)
        
        v.co.x *= w
        v.co.y *= l
        sign = 1.0 if v.co.z > 0 else -1.0
        v.co.z = sign * (h * 0.5) * (0.2 + 0.8 * bulge) * indent

    mesh = bpy.data.meshes.new(name + "_Mesh")
    bm.to_mesh(mesh)
    bm.free()

    pillow = bpy.data.objects.new(name, mesh)
    pillow.location = pos
    pillow.rotation_euler = rot_euler
    pillow.data.materials.append(material)
    bpy.context.scene.collection.objects.link(pillow)
    
    add_smooth_and_bevel(pillow, bevel_width=0.01, segments=3, subsurf_levels=2)
    return pillow

def arrange_pillows(bed_w, bed_l, mat_z, mat_h):
    head_y = bed_l/2 - 0.32
    base_z = mat_z + mat_h/2 + 0.06

    # 1. Back Main Pillows (2 White Pillows leaning against headboard)
    p1_w, p1_l, p1_h = 0.64, 0.42, 0.16
    rot_back = (math.radians(22), 0, math.radians(-3))
    rot_back_r = (math.radians(22), 0, math.radians(3))
    
    build_pillow("Pillow_Back_L", (-p1_w/2 - 0.03, head_y + 0.08, base_z + 0.08), rot_back, (p1_w, p1_l, p1_h), pillow_white_mat)
    build_pillow("Pillow_Back_R", ( p1_w/2 + 0.03, head_y + 0.08, base_z + 0.08), rot_back_r, (p1_w, p1_l, p1_h), pillow_white_mat)

    # 2. Front Pillows (2 slightly smaller white pillows in front, flatter angle)
    p2_w, p2_l, p2_h = 0.58, 0.38, 0.14
    rot_front_l = (math.radians(14), 0, math.radians(-6))
    rot_front_r = (math.radians(14), 0, math.radians(5))
    
    build_pillow("Pillow_Front_L", (-p2_w/2 - 0.02, head_y - 0.22, base_z + 0.03), rot_front_l, (p2_w, p2_l, p2_h), pillow_white_mat)
    build_pillow("Pillow_Front_R", ( p2_w/2 + 0.02, head_y - 0.22, base_z + 0.03), rot_front_r, (p2_w, p2_l, p2_h), pillow_white_mat)

    # 3. Small Accent Pillow (Rose Pink in center)
    p3_w, p3_l, p3_h = 0.36, 0.36, 0.12
    rot_accent = (math.radians(18), math.radians(0), math.radians(45))
    build_pillow("Pillow_Accent_Center", (0.0, head_y - 0.28, base_z + 0.05), rot_accent, (p3_w, p3_l, p3_h), pillow_accent_mat)

def setup_camera_and_lighting():
    # Elevated Three-Quarter View Studio Angle
    cam_data = bpy.data.cameras.new("Bed_Camera")
    cam_data.lens = 50
    cam_obj = bpy.data.objects.new("Bed_Camera", cam_data)
    cam_obj.location = (3.2, -4.2, 2.6)
    cam_obj.rotation_euler = (math.radians(62), 0, math.radians(38))
    bpy.context.scene.collection.objects.link(cam_obj)
    bpy.context.scene.camera = cam_obj

    # Key Light
    key_light_data = bpy.data.lights.new(name="Key_Light", type='AREA')
    key_light_data.energy = 450
    key_light_data.size = 2.5
    key_light_obj = bpy.data.objects.new(name="Key_Light", object_data=key_light_data)
    key_light_obj.location = (3.5, -2.5, 4.0)
    key_light_obj.rotation_euler = (math.radians(45), math.radians(15), math.radians(30))
    bpy.context.scene.collection.objects.link(key_light_obj)

    # Soft Fill Light
    fill_light_data = bpy.data.lights.new(name="Fill_Light", type='AREA')
    fill_light_data.energy = 180
    fill_light_data.size = 3.0
    fill_light_obj = bpy.data.objects.new(name="Fill_Light", object_data=fill_light_data)
    fill_light_obj.location = (-3.0, -1.5, 2.5)
    fill_light_obj.rotation_euler = (math.radians(55), math.radians(-20), math.radians(-50))
    bpy.context.scene.collection.objects.link(fill_light_obj)

    # Rim / Back Light for edge highlight
    rim_light_data = bpy.data.lights.new(name="Rim_Light", type='POINT')
    rim_light_data.energy = 250
    rim_light_obj = bpy.data.objects.new(name="Rim_Light", object_data=rim_light_data)
    rim_light_obj.location = (0.0, 3.2, 3.0)
    bpy.context.scene.collection.objects.link(rim_light_obj)

def main():
    bed_w, bed_l, leg_h, rail_h = build_bed_frame()
    mat_w, mat_l, mat_h, mat_z = build_mattress(bed_w, bed_l, leg_h, rail_h)
    build_pink_blanket(mat_w, mat_l, mat_h, mat_z)
    build_folded_comforter(mat_w, mat_l, mat_h, mat_z)
    arrange_pillows(bed_w, bed_l, mat_z, mat_h)
    setup_camera_and_lighting()

if __name__ == "__main__":
    main()