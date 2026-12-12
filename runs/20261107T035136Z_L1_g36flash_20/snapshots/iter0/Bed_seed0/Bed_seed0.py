import bpy
import bmesh
import math
from mathutils import Vector

def clear_scene():
    if bpy.context.active_object and bpy.context.active_object.mode != 'OBJECT':
        bpy.ops.object.mode_set(mode='OBJECT')
    bpy.ops.object.select_all(action='SELECT')
    bpy.ops.object.delete(confirm=False)
    for mat in bpy.data.materials:
        bpy.data.materials.remove(mat)

def create_material(name, color, roughness=0.5):
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs["Base Color"].default_value = color
        bsdf.inputs["Roughness"].default_value = roughness
    return mat

def assign_material(obj, mat):
    if obj.data.materials:
        obj.data.materials[0] = mat
    else:
        obj.data.materials.append(mat)

def create_box(name, xmin, xmax, ymin, ymax, zmin, zmax, material=None, bevel_radius=0.0):
    cx, cy, cz = (xmin + xmax) / 2.0, (ymin + ymax) / 2.0, (zmin + zmax) / 2.0
    sx, sy, sz = (xmax - xmin), (ymax - ymin), (zmax - zmin)
    
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(cx, cy, cz))
    obj = bpy.context.active_object
    obj.name = name
    obj.scale = (sx, sy, sz)
    bpy.ops.object.transform_apply(scale=True)
    
    if bevel_radius > 0:
        mod = obj.modifiers.new(name="Bevel", type='BEVEL')
        mod.width = bevel_radius
        mod.segments = 3
        bpy.ops.object.modifier_apply(modifier="Bevel")
        
    if material:
        assign_material(obj, material)
    return obj

def create_tapered_post(name, x_center, y_center, z_min, z_max, top_w=0.07, bot_w=0.045, taper_h=0.22, cap_height=0.05, material=None):
    mesh = bpy.data.meshes.new(name + "_mesh")
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    
    bm = bmesh.new()
    hw_bot = bot_w / 2.0
    hw_top = top_w / 2.0
    
    z0 = z_min
    z1 = z_min + taper_h
    z2 = z_max
    
    v0 = bm.verts.new((x_center - hw_bot, y_center - hw_bot, z0))
    v1 = bm.verts.new((x_center + hw_bot, y_center - hw_bot, z0))
    v2 = bm.verts.new((x_center + hw_bot, y_center + hw_bot, z0))
    v3 = bm.verts.new((x_center - hw_bot, y_center + hw_bot, z0))
    
    v4 = bm.verts.new((x_center - hw_top, y_center - hw_top, z1))
    v5 = bm.verts.new((x_center + hw_top, y_center - hw_top, z1))
    v6 = bm.verts.new((x_center + hw_top, y_center + hw_top, z1))
    v7 = bm.verts.new((x_center - hw_top, y_center + hw_top, z1))
    
    v8 = bm.verts.new((x_center - hw_top, y_center - hw_top, z2))
    v9 = bm.verts.new((x_center + hw_top, y_center - hw_top, z2))
    v10 = bm.verts.new((x_center + hw_top, y_center + hw_top, z2))
    v11 = bm.verts.new((x_center - hw_top, y_center + hw_top, z2))
    
    bm.faces.new((v3, v2, v1, v0))
    bm.faces.new((v0, v1, v5, v4))
    bm.faces.new((v1, v2, v6, v5))
    bm.faces.new((v2, v3, v7, v6))
    bm.faces.new((v3, v0, v4, v7))
    bm.faces.new((v4, v5, v9, v8))
    bm.faces.new((v5, v6, v10, v9))
    bm.faces.new((v6, v7, v11, v10))
    bm.faces.new((v7, v4, v8, v11))
    
    if cap_height > 0:
        hw_cap = top_w * 0.6
        z3 = z2 + cap_height * 0.4
        z4 = z2 + cap_height
        v12 = bm.verts.new((x_center - hw_cap, y_center - hw_cap, z3))
        v13 = bm.verts.new((x_center + hw_cap, y_center - hw_cap, z3))
        v14 = bm.verts.new((x_center + hw_cap, y_center + hw_cap, z3))
        v15 = bm.verts.new((x_center - hw_cap, y_center + hw_cap, z3))
        v_peak = bm.verts.new((x_center, y_center, z4))
        
        bm.faces.new((v8, v9, v13, v12))
        bm.faces.new((v9, v10, v14, v13))
        bm.faces.new((v10, v11, v15, v14))
        bm.faces.new((v11, v8, v12, v15))
        
        bm.faces.new((v12, v13, v_peak))
        bm.faces.new((v13, v14, v_peak))
        bm.faces.new((v14, v15, v_peak))
        bm.faces.new((v15, v12, v_peak))
    else:
        bm.faces.new((v8, v9, v10, v11))
        
    bm.to_mesh(mesh)
    bm.free()
    
    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)
    mod = obj.modifiers.new(name="Bevel", type='BEVEL')
    mod.width = 0.004
    mod.segments = 2
    bpy.ops.object.modifier_apply(modifier="Bevel")
    
    if material:
        assign_material(obj, material)
    return obj

def create_arched_top_rail(name, x_min, x_max, y_center, thickness, z_base, arch_height, material=None):
    bm = bmesh.new()
    segments = 24
    half_th = thickness / 2.0
    
    verts_front = []
    verts_back = []
    
    for i in range(segments + 1):
        t = i / float(segments)
        x = x_min + t * (x_max - x_min)
        z_top = z_base + 0.06 + arch_height * math.sin(t * math.pi)
        z_bot = z_base + arch_height * 0.2 * math.sin(t * math.pi)
        
        v_f_top = bm.verts.new((x, y_center - half_th, z_top))
        v_f_bot = bm.verts.new((x, y_center - half_th, z_bot))
        v_b_top = bm.verts.new((x, y_center + half_th, z_top))
        v_b_bot = bm.verts.new((x, y_center + half_th, z_bot))
        
        verts_front.append((v_f_bot, v_f_top))
        verts_back.append((v_b_bot, v_b_top))
        
    for i in range(segments):
        f_bot1, f_top1 = verts_front[i]
        f_bot2, f_top2 = verts_front[i+1]
        b_bot1, b_top1 = verts_back[i]
        b_bot2, b_top2 = verts_back[i+1]
        
        bm.faces.new((f_bot1, f_bot2, f_top2, f_top1))
        bm.faces.new((b_bot1, b_top1, b_top2, b_bot2))
        bm.faces.new((f_top1, f_top2, b_top2, b_top1))
        bm.faces.new((f_bot1, b_bot1, b_bot2, f_bot2))
        
    f_b0, f_t0 = verts_front[0]
    b_b0, b_t0 = verts_back[0]
    bm.faces.new((f_b0, f_t0, b_t0, b_b0))
    
    f_bN, f_tN = verts_front[-1]
    b_bN, b_tN = verts_back[-1]
    bm.faces.new((f_bN, b_bN, b_tN, f_tN))
    
    mesh = bpy.data.meshes.new(name + "_mesh")
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    bm.to_mesh(mesh)
    bm.free()
    
    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)
    mod = obj.modifiers.new(name="Bevel", type='BEVEL')
    mod.width = 0.004
    mod.segments = 2
    bpy.ops.object.modifier_apply(modifier="Bevel")
    
    if material:
        assign_material(obj, material)
    return obj

def create_rim_piping(name, x_min, x_max, y_min, y_max, z_level, radius=0.012, material=None):
    bm = bmesh.new()
    r = 0.04
    steps = 6
    
    corners = [
        (x_max - r, y_max - r, 0, 0.5 * math.pi),
        (x_min + r, y_max - r, 0.5 * math.pi, math.pi),
        (x_min + r, y_min + r, math.pi, 1.5 * math.pi),
        (x_max - r, y_min + r, 1.5 * math.pi, 2.0 * math.pi)
    ]
    
    path_verts = []
    for cx, cy, a_start, a_end in corners:
        for i in range(steps):
            a = a_start + (a_end - a_start) * (i / float(steps))
            px = cx + r * math.cos(a)
            py = cy + r * math.sin(a)
            path_verts.append(Vector((px, py, z_level)))
            
    circle_steps = 8
    all_bm_verts = []
    num_p = len(path_verts)
    for i in range(num_p):
        p0 = path_verts[i]
        p1 = path_verts[(i + 1) % num_p]
        p_prev = path_verts[(i - 1) % num_p]
        
        tangent = ((p1 - p0).normalized() + (p0 - p_prev).normalized()).normalized()
        up = Vector((0, 0, 1))
        normal = tangent.cross(up).normalized()
        binormal = tangent.cross(normal).normalized()
        
        ring = []
        for j in range(circle_steps):
            ang = 2.0 * math.pi * j / circle_steps
            v_pos = p0 + radius * (math.cos(ang) * normal + math.sin(ang) * binormal)
            ring.append(bm.verts.new(v_pos))
        all_bm_verts.append(ring)
        
    for i in range(num_p):
        r1 = all_bm_verts[i]
        r2 = all_bm_verts[(i + 1) % num_p]
        for j in range(circle_steps):
            j_next = (j + 1) % circle_steps
            bm.faces.new((r1[j], r1[j_next], r2[j_next], r2[j]))
            
    mesh = bpy.data.meshes.new(name + "_mesh")
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    bm.to_mesh(mesh)
    bm.free()
    
    for poly in mesh.polygons:
        poly.use_smooth = True
        
    if material:
        assign_material(obj, material)
    return obj

def create_pink_blanket(name, mat):
    bm = bmesh.new()
    nx = 42
    ny = 62
    
    x_min, x_max = -0.77, 0.77
    y_min, y_max = -0.96, 0.40
    
    grid = []
    
    for iy in range(ny):
        v_frac = iy / float(ny - 1)
        y_flat = y_min + v_frac * (0.42 - y_min)
        
        if y_flat <= 0.18:
            y_pos = y_flat
            z_top = 0.536
        else:
            t = (y_flat - 0.18) / (0.42 - 0.18)
            y_pos = 0.18 + 0.16 * math.sin(t * math.pi * 0.75)
            z_top = 0.536 + 0.015 * math.sin(t * math.pi) + 0.008 * t
            
        row = []
        for ix in range(nx):
            u_frac = ix / float(nx - 1)
            x_pos = x_min + u_frac * (x_max - x_min)
            
            drop_x = 0.0
            if x_pos > 0.72:
                d = (x_pos - 0.72) / 0.05
                drop_x = 0.16 * (d ** 1.5)
            elif x_pos < -0.72:
                d = (-0.72 - x_pos) / 0.05
                drop_x = 0.16 * (d ** 1.5)
                
            drop_y = 0.0
            if y_pos < -0.88 and y_flat <= 0.18:
                d = (-0.88 - y_pos) / 0.08
                drop_y = 0.14 * (d ** 1.5)
                
            z_pos = z_top - drop_x - drop_y
            
            w1 = 0.003 * math.sin(x_pos * 15.0 + y_pos * 10.0)
            w2 = 0.002 * math.cos(x_pos * 8.0 - y_pos * 20.0)
            z_pos += w1 + w2
            
            v = bm.verts.new((x_pos, y_pos, z_pos))
            row.append(v)
        grid.append(row)
        
    for iy in range(ny - 1):
        for ix in range(nx - 1):
            v1 = grid[iy][ix]
            v2 = grid[iy][ix + 1]
            v3 = grid[iy + 1][ix + 1]
            v4 = grid[iy + 1][ix]
            bm.faces.new((v1, v2, v3, v4))
            
    mesh = bpy.data.meshes.new(name + "_mesh")
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    bm.to_mesh(mesh)
    bm.free()
    
    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)
    
    mod_sol = obj.modifiers.new(name="Solidify", type='SOLIDIFY')
    mod_sol.thickness = 0.006
    mod_sol.offset = -1.0
    
    mod_sub = obj.modifiers.new(name="Subsurf", type='SUBSURF')
    mod_sub.levels = 2
    mod_sub.render_levels = 2
    
    for poly in mesh.polygons:
        poly.use_smooth = True
        
    if mat:
        assign_material(obj, mat)
    return obj

def create_folded_comforter(name, mat):
    bm = bmesh.new()
    nx = 44
    ny = 50
    
    x_min, x_max = -0.78, 0.78
    y_min, y_max = -0.96, 0.20
    
    grid = []
    
    for iy in range(ny):
        v_frac = iy / float(ny - 1)
        y_flat = y_min + v_frac * (y_max - y_min)
        
        if y_flat <= -0.05:
            y_pos = y_flat
            z_base = 0.545
        else:
            t = (y_flat - (-0.05)) / (y_max - (-0.05))
            y_pos = -0.05 - 0.20 * math.sin(t * math.pi * 0.85)
            z_base = 0.545 + 0.022 * math.sin(t * math.pi) + 0.015 * t
            
        row = []
        for ix in range(nx):
            u_frac = ix / float(nx - 1)
            x_pos = x_min + u_frac * (x_max - x_min)
            
            drop_x = 0.0
            if x_pos > 0.72:
                d = (x_pos - 0.72) / 0.06
                drop_x = 0.18 * (d ** 1.4)
            elif x_pos < -0.72:
                d = (-0.72 - x_pos) / 0.06
                drop_x = 0.18 * (d ** 1.4)
                
            drop_y = 0.0
            if y_pos < -0.88 and y_flat <= -0.05:
                d = (-0.88 - y_pos) / 0.08
                drop_y = 0.16 * (d ** 1.4)
                
            z_pos = z_base - drop_x - drop_y
            
            puff_x = math.sin((x_pos + 0.78) / 1.56 * math.pi * 5.0)
            puff_y = math.sin((y_flat + 0.96) / 1.16 * math.pi * 4.0)
            puff = 0.009 * (puff_x * puff_y)
            if abs(x_pos) > 0.72 or y_pos < -0.88:
                puff *= 0.3
            z_pos += puff
            
            v = bm.verts.new((x_pos, y_pos, z_pos))
            row.append(v)
        grid.append(row)
        
    for iy in range(ny - 1):
        for ix in range(nx - 1):
            v1 = grid[iy][ix]
            v2 = grid[iy][ix + 1]
            v3 = grid[iy + 1][ix + 1]
            v4 = grid[iy + 1][ix]
            bm.faces.new((v1, v2, v3, v4))
            
    mesh = bpy.data.meshes.new(name + "_mesh")
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    bm.to_mesh(mesh)
    bm.free()
    
    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)
    
    mod_sol = obj.modifiers.new(name="Solidify", type='SOLIDIFY')
    mod_sol.thickness = 0.022
    mod_sol.offset = 0.0
    
    mod_sub = obj.modifiers.new(name="Subsurf", type='SUBSURF')
    mod_sub.levels = 2
    mod_sub.render_levels = 2
    
    for poly in mesh.polygons:
        poly.use_smooth = True
        
    if mat:
        assign_material(obj, mat)
    return obj

def create_pillow(name, x_len=0.66, y_len=0.42, z_len=0.16, material=None):
    bm = bmesh.new()
    nx, ny, nz = 16, 12, 6
    
    verts = {}
    for iz in range(nz):
        zf = iz / float(nz - 1)
        z = (zf - 0.5) * z_len
        for iy in range(ny):
            yf = iy / float(ny - 1)
            y = (yf - 0.5) * y_len
            for ix in range(nx):
                xf = ix / float(nx - 1)
                x = (xf - 0.5) * x_len
                
                fx = 1.0 - (2.0 * (xf - 0.5))**2
                fy = 1.0 - (2.0 * (yf - 0.5))**2
                
                puff = (fx * fy)**0.5
                z_mod = z * (0.3 + 0.8 * puff)
                
                if abs(zf - 0.5) < 0.2:
                    edge_dist = min(min(xf, 1.0 - xf), min(yf, 1.0 - yf))
                    if edge_dist < 0.15:
                        x += (0.5 - xf) * 0.015
                        y += (0.5 - yf) * 0.015
                        
                v = bm.verts.new((x, y, z_mod))
                verts[(ix, iy, iz)] = v
                
    for iz in range(nz - 1):
        for iy in range(ny - 1):
            for ix in range(nx - 1):
                if iz == 0:
                    bm.faces.new((verts[(ix, iy, 0)], verts[(ix+1, iy, 0)], verts[(ix+1, iy+1, 0)], verts[(ix, iy+1, 0)]))
                if iz == nz - 2:
                    bm.faces.new((verts[(ix, iy, nz-1)], verts[(ix, iy+1, nz-1)], verts[(ix+1, iy+1, nz-1)], verts[(ix+1, iy, nz-1)]))
                if iy == 0:
                    bm.faces.new((verts[(ix, 0, iz)], verts[(ix+1, 0, iz)], verts[(ix+1, 0, iz+1)], verts[(ix, 0, iz+1)]))
                if iy == ny - 2:
                    bm.faces.new((verts[(ix, ny-1, iz)], verts[(ix, ny-1, iz+1)], verts[(ix+1, ny-1, iz+1)], verts[(ix+1, ny-1, iz)]))
                if ix == 0:
                    bm.faces.new((verts[(0, iy, iz)], verts[(0, iy, iz+1)], verts[(0, iy+1, iz+1)], verts[(0, iy+1, iz)]))
                if ix == nx - 2:
                    bm.faces.new((verts[(nx-1, iy, iz)], verts[(nx-1, iy+1, iz)], verts[(nx-1, iy+1, iz+1)], verts[(nx-1, iy, iz+1)]))
                    
    mesh = bpy.data.meshes.new(name + "_mesh")
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    bm.to_mesh(mesh)
    bm.free()
    
    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)
    
    mod_sub = obj.modifiers.new(name="Subsurf", type='SUBSURF')
    mod_sub.levels = 2
    mod_sub.render_levels = 2
    
    for poly in mesh.polygons:
        poly.use_smooth = True
        
    if material:
        assign_material(obj, material)
    return obj

def build_bed():
    clear_scene()
    
    # Materials
    mat_wood = create_material("Wood_Material", (0.22, 0.11, 0.05, 1.0), roughness=0.35)
    mat_green = create_material("Green_Mattress_Material", (0.16, 0.30, 0.18, 1.0), roughness=0.65)
    mat_pink = create_material("Pink_Blanket_Material", (0.88, 0.64, 0.70, 1.0), roughness=0.75)
    mat_comforter = create_material("Comforter_Material", (0.93, 0.91, 0.86, 1.0), roughness=0.8)
    mat_pillow = create_material("Pillow_Material", (0.95, 0.95, 0.93, 1.0), roughness=0.8)
    mat_accent = create_material("Accent_Pillow_Material", (0.76, 0.54, 0.58, 1.0), roughness=0.7)

    # 1. BED FRAME POSTS
    create_tapered_post("Post_Rear_L", -0.80, 1.00, 0.0, 1.25, top_w=0.07, bot_w=0.045, taper_h=0.22, cap_height=0.05, material=mat_wood)
    create_tapered_post("Post_Rear_R",  0.80, 1.00, 0.0, 1.25, top_w=0.07, bot_w=0.045, taper_h=0.22, cap_height=0.05, material=mat_wood)
    create_tapered_post("Post_Front_L", -0.80, -1.00, 0.0, 0.62, top_w=0.07, bot_w=0.045, taper_h=0.22, cap_height=0.04, material=mat_wood)
    create_tapered_post("Post_Front_R",  0.80, -1.00, 0.0, 0.62, top_w=0.07, bot_w=0.045, taper_h=0.22, cap_height=0.04, material=mat_wood)

    # 2. HEADBOARD
    create_arched_top_rail("Headboard_Top_Rail", -0.765, 0.765, 1.00, 0.04, 1.12, 0.12, material=mat_wood)
    create_box("Headboard_Bottom_Rail", -0.765, 0.765, 0.98, 1.02, 0.42, 0.50, material=mat_wood, bevel_radius=0.005)
    
    # Headboard Vertical Slats
    num_head_slats = 7
    for i in range(num_head_slats):
        x = -0.60 + i * (1.20 / (num_head_slats - 1))
        create_box(f"Headboard_Slat_{i}", x - 0.035, x + 0.035, 0.99, 1.01, 0.50, 1.14, material=mat_wood, bevel_radius=0.003)

    # 3. FOOTBOARD
    create_box("Footboard_Top_Rail", -0.765, 0.765, -1.02, -0.98, 0.56, 0.62, material=mat_wood, bevel_radius=0.005)
    create_box("Footboard_Bottom_Rail", -0.765, 0.765, -1.02, -0.98, 0.32, 0.40, material=mat_wood, bevel_radius=0.005)
    
    # Footboard Vertical Slats
    num_foot_slats = 7
    for i in range(num_foot_slats):
        x = -0.60 + i * (1.20 / (num_foot_slats - 1))
        create_box(f"Footboard_Slat_{i}", x - 0.035, x + 0.035, -1.01, -0.99, 0.40, 0.56, material=mat_wood, bevel_radius=0.003)

    # 4. SIDE RAILS & SUPPORT SLATS
    create_box("Side_Rail_L", -0.80, -0.74, -0.965, 0.965, 0.20, 0.38, material=mat_wood, bevel_radius=0.005)
    create_box("Side_Rail_R",  0.74,  0.80, -0.965, 0.965, 0.20, 0.38, material=mat_wood, bevel_radius=0.005)
    
    # Internal mattress support slats
    for i in range(9):
        y = -0.90 + i * 0.225
        create_box(f"Support_Slat_{i}", -0.74, 0.74, y - 0.03, y + 0.03, 0.26, 0.28, material=mat_wood)

    # 5. GREEN MATTRESS
    mattress = create_box("Green_Mattress", -0.74, 0.74, -0.94, 0.94, 0.28, 0.53, material=mat_green, bevel_radius=0.035)
    create_rim_piping("Mattress_Piping_Top", -0.74, 0.74, -0.94, 0.94, 0.526, radius=0.008, material=mat_green)
    create_rim_piping("Mattress_Piping_Bottom", -0.74, 0.74, -0.94, 0.94, 0.284, radius=0.008, material=mat_green)

    # 6. LAYERED BEDDING
    # Light Pink Blanket (Draped & Folded back)
    create_pink_blanket("Light_Pink_Blanket", mat_pink)
    
    # Folded Comforter (Quilted Plush Duvet at foot end)
    create_folded_comforter("Folded_Comforter", mat_comforter)

    # 7. PILLOWS ARRANGED AT HEAD
    # Main rear pillows
    p1 = create_pillow("Pillow_Main_L", 0.65, 0.42, 0.16, mat_pillow)
    p1.location = (-0.36, 0.70, 0.65)
    p1.rotation_euler = (math.radians(68), math.radians(2), math.radians(5))

    p2 = create_pillow("Pillow_Main_R", 0.65, 0.42, 0.16, mat_pillow)
    p2.location = (0.36, 0.70, 0.65)
    p2.rotation_euler = (math.radians(68), math.radians(-2), math.radians(-5))

    # Decorative front accent pillows
    p3 = create_pillow("Pillow_Accent_L", 0.45, 0.34, 0.13, mat_accent)
    p3.location = (-0.28, 0.50, 0.58)
    p3.rotation_euler = (math.radians(75), math.radians(-4), math.radians(-8))

    p4 = create_pillow("Pillow_Accent_R", 0.45, 0.34, 0.13, mat_accent)
    p4.location = (0.28, 0.50, 0.58)
    p4.rotation_euler = (math.radians(75), math.radians(4), math.radians(8))

build_bed()
