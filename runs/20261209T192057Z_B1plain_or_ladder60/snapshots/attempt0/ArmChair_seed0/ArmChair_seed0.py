import bpy
import bmesh
import math
from mathutils import Vector, Euler

def clear_scene():
    if bpy.context.object:
        bpy.ops.object.mode_set(mode='OBJECT')
    bpy.ops.object.select_all(action='SELECT')
    bpy.ops.object.delete(use_global=False)

    for block in bpy.data.meshes:
        if block.users == 0:
            bpy.data.meshes.remove(block)
    for block in bpy.data.curves:
        if block.users == 0:
            bpy.data.curves.remove(block)

def create_piping_ring(name, width, depth, radius=0.006, location=(0,0,0), rotation=(0,0,0)):
    curve_data = bpy.data.curves.new(name=name, type='CURVE')
    curve_data.dimensions = '3D'
    curve_data.bevel_depth = radius
    curve_data.bevel_resolution = 4
    
    spline = curve_data.splines.new('BEZIER')
    
    hw = width / 2.0 - radius
    hd = depth / 2.0 - radius
    
    pts = [(-hw, -hd, 0), (hw, -hd, 0), (hw, hd, 0), (-hw, hd, 0)]
    spline.target_u = 1
    spline.use_cyclic_u = True
    spline.bezier_points.add(len(pts) - 1)
    
    for i, pt in enumerate(pts):
        bp = spline.bezier_points[i]
        bp.co = pt
        bp.handle_left_type = 'VECTOR'
        bp.handle_right_type = 'VECTOR'
        
    obj = bpy.data.objects.new(name, curve_data)
    bpy.context.collection.objects.link(obj)
    obj.location = location
    obj.rotation_euler = rotation
    return obj

def create_tapered_leg(name, top_r, bot_r, height, rot_x, rot_y, pos):
    mesh = bpy.data.meshes.new(name)
    bm = bmesh.new()
    
    n_verts = 16
    top_verts = []
    bot_verts = []
    
    for i in range(n_verts):
        angle = i * 2 * math.pi / n_verts
        cos_a = math.cos(angle)
        sin_a = math.sin(angle)
        
        v_top = bm.verts.new((top_r * cos_a, top_r * sin_a, 0.0))
        v_bot = bm.verts.new((bot_r * cos_a, bot_r * sin_a, -height))
        top_verts.append(v_top)
        bot_verts.append(v_bot)
        
    bm.verts.ensure_lookup_table()
    
    for i in range(n_verts):
        i_next = (i + 1) % n_verts
        bm.faces.new([top_verts[i], top_verts[i_next], bot_verts[i_next], bot_verts[i]])
        
    bm.faces.new(top_verts[::-1])
    bm.faces.new(bot_verts)
    
    bm.to_mesh(mesh)
    bm.free()
    
    leg_obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(leg_obj)
    
    for p in mesh.polygons:
        p.use_smooth = True
        
    cap_h = height * 0.16
    cap_bm = bmesh.new()
    cap_top_r = bot_r + (top_r - bot_r) * (cap_h / height)
    c_top = [cap_bm.verts.new((cap_top_r * math.cos(i * 2 * math.pi / n_verts), cap_top_r * math.sin(i * 2 * math.pi / n_verts), -height + cap_h)) for i in range(n_verts)]
    c_bot = [cap_bm.verts.new((bot_r * 1.03 * math.cos(i * 2 * math.pi / n_verts), bot_r * 1.03 * math.sin(i * 2 * math.pi / n_verts), -height)) for i in range(n_verts)]
    cap_bm.verts.ensure_lookup_table()
    
    for i in range(n_verts):
        i_next = (i + 1) % n_verts
        cap_bm.faces.new([c_top[i], c_top[i_next], c_bot[i_next], c_bot[i]])
    cap_bm.faces.new(c_bot)
    
    cap_mesh = bpy.data.meshes.new(f"{name}_cap")
    cap_bm.to_mesh(cap_mesh)
    cap_bm.free()
    
    cap_obj = bpy.data.objects.new(f"{name}_cap", cap_mesh)
    bpy.context.collection.objects.link(cap_obj)
    for p in cap_mesh.polygons:
        p.use_smooth = True
        
    cap_obj.parent = leg_obj
    
    leg_obj.location = pos
    leg_obj.rotation_euler = (math.radians(rot_x), math.radians(rot_y), 0)
    
    return leg_obj

def create_upholstered_box(name, dimensions, location, rotation=(0,0,0), bevel_radius=0.03):
    w, d, h = dimensions
    mesh = bpy.data.meshes.new(name)
    bm = bmesh.new()
    
    bmesh.ops.create_cube(bm, size=1.0)
    
    for v in bm.verts:
        v.co.x *= w
        v.co.y *= d
        v.co.z *= h
        
    bm.to_mesh(mesh)
    bm.free()
    
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    
    if bevel_radius > 0:
        bevel = obj.modifiers.new('Bevel', 'BEVEL')
        bevel.width = bevel_radius
        bevel.segments = 3
        bevel.limit_method = 'NONE'
        
    subsurf = obj.modifiers.new('Subsurf', 'SUBSURF')
    subsurf.levels = 1
    subsurf.render_levels = 1
    
    for p in mesh.polygons:
        p.use_smooth = True
        
    obj.location = location
    obj.rotation_euler = rotation
    return obj

def create_plush_cushion(name, dimensions, location, rotation=(0,0,0), tufted=False, piping=True):
    w, d, h = dimensions
    mesh = bpy.data.meshes.new(name)
    bm = bmesh.new()
    
    bmesh.ops.create_cube(bm, size=1.0)
    
    for v in bm.verts:
        v.co.x *= w
        v.co.y *= d
        v.co.z *= h
        
    bmesh.ops.subdivide_edges(bm, edges=bm.edges, cuts=4, use_grid_fill=True)
    
    hw, hd, hh = w/2.0, d/2.0, h/2.0
    for v in bm.verts:
        nx = v.co.x / hw if hw else 0
        ny = v.co.y / hd if hd else 0
        nz = v.co.z / hh if hh else 0
        
        puff = (1.0 - nx**4) * (1.0 - ny**4) * (1.0 - nz**4)
        
        v.co.x += v.normal.x * puff * w * 0.05
        v.co.y += v.normal.y * puff * d * 0.05
        v.co.z += v.normal.z * puff * h * 0.05

    if tufted:
        front_y = -hd
        tuft_coords = [
            (-w*0.25, h*0.22),  (0.0, h*0.22),  (w*0.25, h*0.22),
            (-w*0.25, -h*0.22), (0.0, -h*0.22), (w*0.25, -h*0.22),
        ]
        
        for v in bm.verts:
            if v.co.y < -hd * 0.3:
                for tx, tz in tuft_coords:
                    dist = math.sqrt((v.co.x - tx)**2 + (v.co.z - tz)**2)
                    radius = min(w, h) * 0.25
                    if dist < radius:
                        factor = (math.cos(dist / radius * math.pi) + 1.0) / 2.0
                        v.co.y += factor * 0.035
                        v.co.x += (tx - v.co.x) * factor * 0.15
                        v.co.z += (tz - v.co.z) * factor * 0.15

    bm.to_mesh(mesh)
    bm.free()
    
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    
    for p in mesh.polygons:
        p.use_smooth = True
        
    subsurf = obj.modifiers.new('Subsurf', 'SUBSURF')
    subsurf.levels = 2
    subsurf.render_levels = 2
    
    obj.location = location
    obj.rotation_euler = rotation
    
    if tufted:
        tuft_coords = [
            (-w*0.25, h*0.22),  (0.0, h*0.22),  (w*0.25, h*0.22),
            (-w*0.25, -h*0.22), (0.0, -h*0.22), (w*0.25, -h*0.22),
        ]
        rot_mat = Euler(rotation).to_matrix()
        for i, (tx, tz) in enumerate(tuft_coords):
            local_btn_pos = Vector((tx, -hd + 0.012, tz))
            world_btn_pos = Vector(location) + rot_mat @ local_btn_pos
            
            btn_mesh = bpy.data.meshes.new(f"{name}_button_{i}")
            btn_bm = bmesh.new()
            bmesh.ops.create_icosphere(btn_bm, subdivisions=2, radius=0.012)
            for v in btn_bm.verts:
                v.co.y *= 0.4
            btn_bm.to_mesh(btn_mesh)
            btn_bm.free()
            
            btn_obj = bpy.data.objects.new(f"{name}_button_{i}", btn_mesh)
            bpy.context.collection.objects.link(btn_obj)
            btn_obj.location = world_btn_pos
            btn_obj.rotation_euler = rotation
            btn_obj.parent = obj
            for p in btn_mesh.polygons:
                p.use_smooth = True

    if piping:
        rot_mat = Euler(rotation).to_matrix()
        for z_offset in [hh * 0.82, -hh * 0.82]:
            pip_pos = Vector(location) + rot_mat @ Vector((0, 0, z_offset))
            p_name = f"{name}_piping_{'top' if z_offset>0 else 'bot'}"
            create_piping_ring(p_name, w*0.98, d*0.98, radius=0.006, location=pip_pos, rotation=rotation)

    return obj

def build_upholstered_armchair():
    clear_scene()
    
    # -------------------------------------------------------------
    # 1. CHAIR BASE & LEGS
    # -------------------------------------------------------------
    wood_trim = create_upholstered_box("Chair_Wood_Trim", (0.81, 0.75, 0.03), (0, 0, 0.15), bevel_radius=0.005)
    
    leg_h = 0.15
    top_r, bot_r = 0.022, 0.013
    
    create_tapered_leg("Leg_FL", top_r, bot_r, leg_h, -8, +8, (-0.34, -0.28, 0.15))
    create_tapered_leg("Leg_FR", top_r, bot_r, leg_h, -8, -8, (+0.34, -0.28, 0.15))
    create_tapered_leg("Leg_RL", top_r, bot_r, leg_h, +8, +8, (-0.34, +0.28, 0.15))
    create_tapered_leg("Leg_RR", top_r, bot_r, leg_h, +8, -8, (+0.34, +0.28, 0.15))
    
    create_upholstered_box("Chair_Base_Platform", (0.80, 0.74, 0.08), (0, 0, 0.20), bevel_radius=0.02)
    
    # -------------------------------------------------------------
    # 2. ARMRESTS
    # -------------------------------------------------------------
    arm_w, arm_d, arm_h = 0.11, 0.76, 0.36
    arm_z = 0.42
    
    create_upholstered_box("Armrest_Left", (arm_w, arm_d, arm_h), (-0.37, -0.01, arm_z), bevel_radius=0.035)
    create_upholstered_box("Armrest_Right", (arm_w, arm_d, arm_h), (+0.37, -0.01, arm_z), bevel_radius=0.035)
    
    create_upholstered_box("Arm_Pad_Left", (0.12, 0.76, 0.06), (-0.37, -0.01, 0.61), bevel_radius=0.025)
    create_upholstered_box("Arm_Pad_Right", (0.12, 0.76, 0.06), (+0.37, -0.01, 0.61), bevel_radius=0.025)
    
    # -------------------------------------------------------------
    # 3. SEAT CUSHION
    # -------------------------------------------------------------
    create_plush_cushion("Seat_Cushion", (0.60, 0.64, 0.14), (0, -0.04, 0.29), tufted=False, piping=True)
    
    # -------------------------------------------------------------
    # 4. BACKREST FRAME & CUSHION
    # -------------------------------------------------------------
    back_angle = math.radians(12)
    back_rot = (back_angle, 0, 0)
    
    create_upholstered_box("Backrest_Frame", (0.80, 0.08, 0.56), (0, 0.30, 0.54), rotation=back_rot, bevel_radius=0.03)
    create_plush_cushion("Backrest_Cushion", (0.58, 0.14, 0.50), (0, 0.22, 0.52), rotation=back_rot, tufted=True, piping=True)
    
    # -------------------------------------------------------------
    # 5. MATCHING OTTOMAN / FOOTREST
    # -------------------------------------------------------------
    ottoman_y = -0.85
    
    create_upholstered_box("Ottoman_Wood_Trim", (0.62, 0.48, 0.03), (0, ottoman_y, 0.15), bevel_radius=0.005)
    create_upholstered_box("Ottoman_Base_Platform", (0.61, 0.47, 0.08), (0, ottoman_y, 0.20), bevel_radius=0.02)
    
    create_tapered_leg("Ottoman_Leg_FL", top_r, bot_r, leg_h, -8, +8, (-0.25, ottoman_y - 0.18, 0.15))
    create_tapered_leg("Ottoman_Leg_FR", top_r, bot_r, leg_h, -8, -8, (+0.25, ottoman_y - 0.18, 0.15))
    create_tapered_leg("Ottoman_Leg_RL", top_r, bot_r, leg_h, +8, +8, (-0.25, ottoman_y + 0.18, 0.15))
    create_tapered_leg("Ottoman_Leg_RR", top_r, bot_r, leg_h, +8, -8, (+0.25, ottoman_y + 0.18, 0.15))
    
    create_plush_cushion("Ottoman_Cushion", (0.61, 0.47, 0.14), (0, ottoman_y, 0.29), tufted=False, piping=True)

build_upholstered_armchair()