import bpy
import bmesh
import math
from mathutils import Vector, Quaternion, noise

def clear_scene():
    bpy.ops.object.select_all(action='SELECT')
    bpy.ops.object.delete()

def create_materials():
    # Cap Material - Warm tan with organic tone
    mat_cap = bpy.data.materials.new(name="MushroomCap")
    mat_cap.use_nodes = True
    bsdf_cap = mat_cap.node_tree.nodes.get("Principled BSDF")
    if bsdf_cap:
        bsdf_cap.inputs["Base Color"].default_value = (0.58, 0.40, 0.25, 1.0)
        bsdf_cap.inputs["Roughness"].default_value = 0.55
        if "Subsurface Weight" in bsdf_cap.inputs:
            bsdf_cap.inputs["Subsurface Weight"].default_value = 0.15
        elif "Subsurface" in bsdf_cap.inputs:
            bsdf_cap.inputs["Subsurface"].default_value = 0.15

    # Stem Material - Rough pale cream / off-white
    mat_stem = bpy.data.materials.new(name="MushroomStem")
    mat_stem.use_nodes = True
    bsdf_stem = mat_stem.node_tree.nodes.get("Principled BSDF")
    if bsdf_stem:
        bsdf_stem.inputs["Base Color"].default_value = (0.88, 0.84, 0.76, 1.0)
        bsdf_stem.inputs["Roughness"].default_value = 0.85
        if "Subsurface Weight" in bsdf_stem.inputs:
            bsdf_stem.inputs["Subsurface Weight"].default_value = 0.20
        elif "Subsurface" in bsdf_stem.inputs:
            bsdf_stem.inputs["Subsurface"].default_value = 0.20

    # Gills Material - Pale buff / warm tan-cream
    mat_gills = bpy.data.materials.new(name="MushroomGills")
    mat_gills.use_nodes = True
    bsdf_gills = mat_gills.node_tree.nodes.get("Principled BSDF")
    if bsdf_gills:
        bsdf_gills.inputs["Base Color"].default_value = (0.72, 0.60, 0.48, 1.0)
        bsdf_gills.inputs["Roughness"].default_value = 0.65

    return mat_cap, mat_stem, mat_gills

def get_stem_centerline(t):
    # Curve from a tilted base (-0.75, 0.35, 0.05) up to (0.0, 0.0, 2.5)
    p0 = Vector((-0.75, 0.35, 0.05))
    p1 = Vector((-0.50, 0.20, 1.15))
    p2 = Vector((0.0, 0.0, 2.50))
    
    # Quadratic Bezier formulation
    pos = (1.0 - t)**2 * p0 + 2.0 * (1.0 - t) * t * p1 + t**2 * p2
    tangent = (2.0 * (1.0 - t) * (p1 - p0) + 2.0 * t * (p2 - p1)).normalized()
    return pos, tangent

def compute_stem_frames(n_steps):
    spine, tangents, normals, binormals, radii = [], [], [], [], []

    for i in range(n_steps + 1):
        t = i / n_steps
        pos, tang = get_stem_centerline(t)
        spine.append(pos)
        tangents.append(tang)
        
        # Radius profile: Bulbous thick base, waist at t=0.35, flaring top
        r = 0.46 * math.exp(-3.8 * t) + 0.23 + 0.11 * (t ** 1.8)
        radii.append(r)

    # Rotation Minimizing Frame (RMF) along curve
    up = Vector((0, 0, 1))
    if abs(tangents[0].dot(up)) > 0.9:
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

    return spine, tangents, normals, binormals, radii

def cap_profile_local(u):
    # u from 0 (center top) to 1 (inner stem attachment underside)
    if u <= 0.68:
        t = u / 0.68
        r = 2.25 * (t ** 0.85)
        z = 0.62 - 0.48 * (t ** 2.2)
    elif u <= 0.82:
        t = (u - 0.68) / 0.14
        r = 2.25 - 0.18 * (1.0 - math.cos(t * math.pi * 0.5))
        z = 0.14 - 0.32 * t
    else:
        t = (u - 0.82) / 0.18
        r = 2.07 * (1.0 - t) + 0.34 * t
        z = -0.18 + 0.12 * math.sin(t * math.pi) + 0.06 * t
    return r, z

def get_cap_world_pos(u, theta, top_pos, n_top, b_top, t_top):
    r0, z0 = cap_profile_local(u)
    
    # Organic wavy edge/margin
    wave_rim = 0.09 * math.sin(5 * theta + 0.4) + 0.05 * math.cos(3 * theta) + 0.03 * math.sin(8 * theta)
    r_eff = r0 * (1.0 + wave_rim * (u ** 1.2))
    
    # Surface detail on upper cap
    z_eff = z0
    if u <= 0.68:
        radial_wrinkle = 0.02 * math.sin(26 * theta) * (u ** 1.5)
        p_loc = Vector((r_eff * math.cos(theta), r_eff * math.sin(theta), z0))
        surf_noise = noise.noise(p_loc * 3.0) * 0.045 + noise.noise(p_loc * 9.0) * 0.015
        z_eff += radial_wrinkle + surf_noise

    x_loc = r_eff * math.cos(theta)
    y_loc = r_eff * math.sin(theta)
    
    world_pos = top_pos + x_loc * n_top + y_loc * b_top + z_eff * t_top
    return world_pos, r_eff, z_eff

def build_mushroom_bmesh():
    bm = bmesh.new()

    # --- 1. STEM MESH ---
    n_stem_rings = 45
    n_stem_radial = 36
    spine, tangents, normals, binormals, radii = compute_stem_frames(n_stem_rings)

    stem_ring_verts = []
    for i in range(n_stem_rings + 1):
        pos = spine[i]
        n, b = normals[i], binormals[i]
        r_base = radii[i]
        t = i / n_stem_rings

        row = []
        for j in range(n_stem_radial):
            theta = (j / n_stem_radial) * 2.0 * math.pi
            dir_vec = math.cos(theta) * n + math.sin(theta) * b
            p_surface = pos + dir_vec * r_base

            # Multi-scale bumpy pale surface texture
            n_large = noise.noise(p_surface * 3.2) * 0.045
            n_med = noise.noise(p_surface * 9.5) * 0.025
            n_fine = noise.noise(p_surface * 22.0) * 0.010
            
            # Rough, bumpy base detail
            base_rough = 0.0
            if t < 0.35:
                factor = ((0.35 - t) / 0.35) ** 1.4
                base_rough = (noise.noise(p_surface * 14.0) * 0.05 + 0.025 * math.sin(theta * 10)) * factor

            total_disp = n_large + n_med + n_fine + base_rough
            r_final = max(0.06, r_base + total_disp)
            
            v = bm.verts.new(pos + dir_vec * r_final)
            row.append(v)
        stem_ring_verts.append(row)

    # Quads for stem cylindrical body
    for i in range(n_stem_rings):
        for j in range(n_stem_radial):
            j_next = (j + 1) % n_stem_radial
            v1 = stem_ring_verts[i][j]
            v2 = stem_ring_verts[i][j_next]
            v3 = stem_ring_verts[i+1][j_next]
            v4 = stem_ring_verts[i+1][j]
            f = bm.faces.new([v1, v2, v3, v4])
            f.material_index = 1

    # Bottom cap for stem (tilted base footprint)
    bottom_center = bm.verts.new(spine[0] - tangents[0] * 0.08)
    for j in range(n_stem_radial):
        j_next = (j + 1) % n_stem_radial
        f = bm.faces.new([bottom_center, stem_ring_verts[0][j_next], stem_ring_verts[0][j]])
        f.material_index = 1


    # --- 2. CAP MESH ---
    n_cap_u = 32
    n_cap_theta = 64
    top_pos = spine[-1]
    n_top, b_top, t_top = normals[-1], binormals[-1], tangents[-1]

    cap_grid_verts = []
    for i in range(n_cap_u + 1):
        u = i / n_cap_u
        row = []
        for j in range(n_cap_theta):
            theta = (j / n_cap_theta) * 2.0 * math.pi
            v_pos, _, _ = get_cap_world_pos(u, theta, top_pos, n_top, b_top, t_top)
            v = bm.verts.new(v_pos)
            row.append(v)
        cap_grid_verts.append(row)

    # Connect cap quads
    for i in range(n_cap_u):
        u_mid = (i + 0.5) / n_cap_u
        # Cap top/rim faces get Cap material (index 0), inner underside near attachment gets Gills material (index 2)
        mat_idx = 0 if u_mid <= 0.82 else 2
        for j in range(n_cap_theta):
            j_next = (j + 1) % n_cap_theta
            v1 = cap_grid_verts[i][j]
            v2 = cap_grid_verts[i][j_next]
            v3 = cap_grid_verts[i+1][j_next]
            v4 = cap_grid_verts[i+1][j]
            f = bm.faces.new([v1, v2, v3, v4])
            f.material_index = mat_idx


    # --- 3. GILLS MESH ---
    n_main_gills = 64
    gill_radial_steps = 14

    for k in range(n_main_gills * 2):
        is_secondary = (k % 2 == 1)
        theta = (k / (n_main_gills * 2)) * 2.0 * math.pi

        # Radial range for gill blade
        u_start = 0.86 if is_secondary else 0.98
        u_end = 0.78
        
        thick_half = 0.007
        gill_strip_top = []
        gill_strip_bot = []

        for s in range(gill_radial_steps + 1):
            s_t = s / gill_radial_steps
            u = u_start + (u_end - u_start) * s_t

            # Slight undulating wave along gill length
            theta_wavy = theta + 0.014 * math.sin(18.0 * s_t)
            top_vpos, r_eff, z_eff = get_cap_world_pos(u, theta_wavy, top_pos, n_top, b_top, t_top)

            # Depth of gill hanging down
            depth = 0.30 * math.sin(s_t * math.pi) ** 0.7
            if is_secondary:
                depth *= 0.75

            bot_vpos = top_vpos - t_top * depth

            # Gill cross-section offset direction
            dir_tan = Vector((-math.sin(theta_wavy), math.cos(theta_wavy), 0.0))
            offset = (dir_tan.x * n_top + dir_tan.y * b_top) * thick_half

            v_top_l = bm.verts.new(top_vpos - offset)
            v_top_r = bm.verts.new(top_vpos + offset)
            v_bot_l = bm.verts.new(bot_vpos - offset)
            v_bot_r = bm.verts.new(bot_vpos + offset)

            gill_strip_top.append((v_top_l, v_top_r))
            gill_strip_bot.append((v_bot_l, v_bot_r))

        # Build quad strip faces for gill blade
        for s in range(gill_radial_steps):
            tl1, tr1 = gill_strip_top[s]
            tl2, tr2 = gill_strip_top[s+1]
            bl1, br1 = gill_strip_bot[s]
            bl2, br2 = gill_strip_bot[s+1]

            # Side Left
            f1 = bm.faces.new([tl1, bl1, bl2, tl2])
            # Side Right
            f2 = bm.faces.new([tr1, tr2, br2, br1])
            # Bottom edge
            f3 = bm.faces.new([bl1, br1, br2, bl2])

            for f in (f1, f2, f3):
                f.material_index = 2

    # Set smooth shading on all faces
    for f in bm.faces:
        f.smooth = True

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return bm

def main():
    clear_scene()

    # Materials
    mat_cap, mat_stem, mat_gills = create_materials()

    # Build Geometry
    bm = build_mushroom_bmesh()
    
    mesh = bpy.data.meshes.new("MushroomMesh")
    bm.to_mesh(mesh)
    bm.free()

    obj = bpy.data.objects.new("Mushroom", mesh)
    bpy.context.collection.objects.link(obj)

    # Assign material slots
    obj.data.materials.append(mat_cap)   # Slot 0
    obj.data.materials.append(mat_stem)  # Slot 1
    obj.data.materials.append(mat_gills) # Slot 2

    # Subdivision modifier for final render-ready organic form
    subsurf = obj.modifiers.new(name="Subdivision", type='SUBSURF')
    subsurf.levels = 1
    subsurf.render_levels = 2

    # Ensure object is active and selected
    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)

if __name__ == "__main__":
    main()