import bpy
import bmesh
import math
from mathutils import Vector, Quaternion, noise

def clear_scene():
    bpy.ops.object.select_all(action='SELECT')
    bpy.ops.object.delete()

def create_materials():
    # Cap Material - Warm tan with rich tone
    mat_cap = bpy.data.materials.new(name="MushroomCap")
    mat_cap.use_nodes = True
    bsdf_cap = mat_cap.node_tree.nodes.get("Principled BSDF")
    if bsdf_cap:
        bsdf_cap.inputs["Base Color"].default_value = (0.52, 0.35, 0.20, 1.0)
        bsdf_cap.inputs["Roughness"].default_value = 0.45
        if "Subsurface Weight" in bsdf_cap.inputs:
            bsdf_cap.inputs["Subsurface Weight"].default_value = 0.12

    # Stem Material - Rough pale cream / off-white
    mat_stem = bpy.data.materials.new(name="MushroomStem")
    mat_stem.use_nodes = True
    bsdf_stem = mat_stem.node_tree.nodes.get("Principled BSDF")
    if bsdf_stem:
        bsdf_stem.inputs["Base Color"].default_value = (0.86, 0.82, 0.73, 1.0)
        bsdf_stem.inputs["Roughness"].default_value = 0.85
        if "Subsurface Weight" in bsdf_stem.inputs:
            bsdf_stem.inputs["Subsurface Weight"].default_value = 0.18

    # Gills Material - Soft warm buff
    mat_gills = bpy.data.materials.new(name="MushroomGills")
    mat_gills.use_nodes = True
    bsdf_gills = mat_gills.node_tree.nodes.get("Principled BSDF")
    if bsdf_gills:
        bsdf_gills.inputs["Base Color"].default_value = (0.65, 0.52, 0.40, 1.0)
        bsdf_gills.inputs["Roughness"].default_value = 0.60

    return mat_cap, mat_stem, mat_gills

def evaluate_stem_curve(t):
    # Curve from a strongly tilted base up to cap height
    p0 = Vector((-0.70, -0.40, -0.10))
    p1 = Vector((-0.65, -0.20, 0.90))
    p2 = Vector((-0.20, -0.05, 1.70))
    p3 = Vector((0.0, 0.0, 2.30))
    
    # Cubic Bezier
    pos = ((1.0 - t)**3) * p0 + 3.0 * ((1.0 - t)**2) * t * p1 + 3.0 * (1.0 - t) * (t**2) * p2 + (t**3) * p3
    
    dpos = (-3.0 * ((1.0 - t)**2) * p0 + 
            3.0 * (1.0 - 4.0*t + 3.0*t**2) * p1 + 
            3.0 * (2.0*t - 3.0*t**2) * p2 + 
            3.0 * (t**2) * p3)
    tangent = dpos.normalized()
    return pos, tangent

def build_stem(bm):
    n_steps = 40
    n_radial = 32
    
    spine, tangents, normals, binormals, radii = [], [], [], [], []
    
    # Build curve frames
    for i in range(n_steps + 1):
        t = i / n_steps
        pos, tang = evaluate_stem_curve(t)
        spine.append(pos)
        tangents.append(tang)
        
        # Thick bulbous base tapering then flaring slightly near cap attachment
        r = 0.42 * math.exp(-2.2 * t) + 0.20 + 0.10 * (t**2)
        radii.append(r)
        
    # Rotation minimizing frame
    up = Vector((0, 0, 1))
    if abs(tangents[0].dot(up)) > 0.85:
        up = Vector((1, 0, 0))
    n0 = tangents[0].cross(up).normalized()
    b0 = tangents[0].cross(n0).normalized()
    normals.append(n0)
    binormals.append(b0)
    
    for i in range(n_steps):
        t1, t2 = tangents[i], tangents[i+1]
        v = t1.cross(t2)
        if v.length > 1e-6:
            axis = v.normalized()
            angle = math.acos(max(-1.0, min(1.0, t1.dot(t2))))
            rot = Quaternion(axis, angle)
            n_next = (rot @ normals[i]).normalized()
        else:
            n_next = normals[i]
        b_next = t2.cross(n_next).normalized()
        normals.append(n_next)
        binormals.append(b_next)

    # Build stem rings
    stem_grid = []
    for i in range(n_steps + 1):
        t = i / n_steps
        pos = spine[i]
        n, b = normals[i], binormals[i]
        r_base = radii[i]
        
        row = []
        for j in range(n_radial):
            theta = (j / n_radial) * 2.0 * math.pi
            dir_vec = math.cos(theta) * n + math.sin(theta) * b
            p_surf = pos + dir_vec * r_base
            
            # Heavy organic bumps and rough texture
            bumpy_large = noise.noise(p_surf * 3.5) * 0.05
            bumpy_med = noise.noise(p_surf * 10.0) * 0.025
            bumpy_fine = noise.noise(p_surf * 24.0) * 0.012
            
            # Extra rough texture near tilted base
            base_bump = 0.0
            if t < 0.4:
                factor = ((0.4 - t) / 0.4)**1.5
                base_bump = (noise.noise(p_surf * 15.0) * 0.06 + 0.03 * math.cos(8 * theta)) * factor
                
            r_final = max(0.08, r_base + bumpy_large + bumpy_med + bumpy_fine + base_bump)
            v = bm.verts.new(pos + dir_vec * r_final)
            row.append(v)
        stem_grid.append(row)

    # Stem quads
    for i in range(n_steps):
        for j in range(n_radial):
            jn = (j + 1) % n_radial
            v1, v2, v3, v4 = stem_grid[i][j], stem_grid[i][jn], stem_grid[i+1][jn], stem_grid[i+1][j]
            f = bm.faces.new([v1, v2, v3, v4])
            f.material_index = 1

    # Close tilted base
    bot_center = bm.verts.new(spine[0] - tangents[0] * 0.05)
    for j in range(n_radial):
        jn = (j + 1) % n_radial
        f = bm.faces.new([bot_center, stem_grid[0][jn], stem_grid[0][j]])
        f.material_index = 1

    return spine[-1], normals[-1], binormals[-1], tangents[-1]

def cap_profile(u):
    # u from 0 (center apex) to 1 (inner cap recess near stem)
    # Returns (r, z) relative to cap center frame
    if u <= 0.65:
        # Broad convex cap top dome
        t = u / 0.65
        r = 1.95 * (t**0.88)
        z = 0.70 * (1.0 - 0.75 * (t**1.8))
    elif u <= 0.82:
        # Rounded downturned rim edge
        t = (u - 0.65) / 0.17
        r = 1.95 + 0.15 * math.sin(t * math.pi * 0.5)
        z = 0.175 - 0.35 * (t**1.4)
    elif u <= 0.94:
        # Rolled undercut rim bottom
        t = (u - 0.82) / 0.12
        r = 2.10 - 0.35 * t
        z = -0.175 - 0.05 * math.sin(t * math.pi)
    else:
        # Underside ceiling receding toward stem connection
        t = (u - 0.94) / 0.06
        r = 1.75 * (1.0 - t) + 0.32 * t
        z = -0.175 + 0.22 * t
    return r, z

def get_cap_vertex(u, theta, top_pos, n_top, b_top, t_top):
    r0, z0 = cap_profile(u)
    
    # Organic wavy cap outline & surface variation
    rim_wave = 0.07 * math.sin(5 * theta + 0.5) + 0.04 * math.cos(3 * theta) + 0.02 * math.sin(9 * theta)
    r_eff = r0 * (1.0 + rim_wave * (u**1.1))
    
    z_eff = z0
    if u <= 0.65:
        # Radial cap wrinkles and organic surface noise
        loc_p = Vector((r_eff * math.cos(theta), r_eff * math.sin(theta), z0))
        surf_n = noise.noise(loc_p * 2.8) * 0.05 + noise.noise(loc_p * 8.0) * 0.018
        radial_w = 0.015 * math.sin(20 * theta) * (u**1.5)
        z_eff += surf_n + radial_w

    x_loc = r_eff * math.cos(theta)
    y_loc = r_eff * math.sin(theta)
    
    world_pos = top_pos + x_loc * n_top + y_loc * b_top + z_eff * t_top
    return world_pos, r_eff, z_eff

def build_cap_and_gills(bm, top_pos, n_top, b_top, t_top):
    n_u = 36
    n_theta = 64
    
    cap_grid = []
    for i in range(n_u + 1):
        u = i / n_u
        row = []
        for j in range(n_theta):
            theta = (j / n_theta) * 2.0 * math.pi
            v_pos, _, _ = get_cap_vertex(u, theta, top_pos, n_top, b_top, t_top)
            v = bm.verts.new(v_pos)
            row.append(v)
        cap_grid.append(row)

    # Cap quads
    for i in range(n_u):
        u_mid = (i + 0.5) / n_u
        # Cap surface top vs underneath cavity
        mat_idx = 0 if u_mid <= 0.82 else 2
        for j in range(n_theta):
            jn = (j + 1) % n_theta
            v1, v2, v3, v4 = cap_grid[i][j], cap_grid[i][jn], cap_grid[i+1][jn], cap_grid[i+1][j]
            f = bm.faces.new([v1, v2, v3, v4])
            f.material_index = mat_idx

    # Gills: Radial blades strictly tucked inside cap cavity
    n_gills = 56
    gill_steps = 12
    
    for g in range(n_gills):
        theta = (g / n_gills) * 2.0 * math.pi
        
        # Radial range underneath cap
        u_inner = 0.98
        u_outer = 0.84
        
        blade_top, blade_bot = [], []
        
        for s in range(gill_steps + 1):
            st = s / gill_steps
            u = u_inner + (u_outer - u_inner) * st
            
            # Evaluate position on cap ceiling
            top_vpos, _, _ = get_cap_vertex(u, theta, top_pos, n_top, b_top, t_top)
            
            # Blade extends downward inside cap hollow
            blade_height = 0.22 * math.sin(st * math.pi)**0.7
            bot_vpos = top_vpos - t_top * blade_height
            
            # Tangent offset for blade thickness
            tan_dir = Vector((-math.sin(theta), math.cos(theta), 0.0))
            offset = (tan_dir.x * n_top + tan_dir.y * b_top) * 0.006
            
            vt_l = bm.verts.new(top_vpos - offset)
            vt_r = bm.verts.new(top_vpos + offset)
            vb_l = bm.verts.new(bot_vpos - offset)
            vb_r = bm.verts.new(bot_vpos + offset)
            
            blade_top.append((vt_l, vt_r))
            blade_bot.append((vb_l, vb_r))

        for s in range(gill_steps):
            tl1, tr1 = blade_top[s]
            tl2, tr2 = blade_top[s+1]
            bl1, br1 = blade_bot[s]
            bl2, br2 = blade_bot[s+1]
            
            f1 = bm.faces.new([tl1, bl1, bl2, tl2])
            f2 = bm.faces.new([tr1, tr2, br2, br1])
            f3 = bm.faces.new([bl1, br1, br2, bl2])
            for f in (f1, f2, f3):
                f.material_index = 2

def main():
    clear_scene()
    
    mat_cap, mat_stem, mat_gills = create_materials()
    
    bm = bmesh.new()
    top_pos, n_top, b_top, t_top = build_stem(bm)
    build_cap_and_gills(bm, top_pos, n_top, b_top, t_top)
    
    for f in bm.faces:
        f.smooth = True
        
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    
    mesh = bpy.data.meshes.new("MushroomMesh")
    bm.to_mesh(mesh)
    bm.free()
    
    obj = bpy.data.objects.new("Mushroom", mesh)
    bpy.context.collection.objects.link(obj)
    
    obj.data.materials.append(mat_cap)
    obj.data.materials.append(mat_stem)
    obj.data.materials.append(mat_gills)
    
    # Subdivision modifier for organic smoothness
    subsurf = obj.modifiers.new(name="Subdivision", type='SUBSURF')
    subsurf.levels = 1
    subsurf.render_levels = 2
    
    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)

if __name__ == "__main__":
    main()