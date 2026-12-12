import bpy
import bmesh
import math
import mathutils

def clear_scene():
    bpy.ops.object.select_all(action='SELECT')
    bpy.ops.object.delete(confirm=False)

def create_material(name, base_color, roughness=0.5, subsurface=0.0):
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    bsdf = nodes.get("Principled BSDF")
    if bsdf:
        if "Base Color" in bsdf.inputs:
            bsdf.inputs["Base Color"].default_value = base_color
        if "Roughness" in bsdf.inputs:
            bsdf.inputs["Roughness"].default_value = roughness
        if "Subsurface Weight" in bsdf.inputs:
            bsdf.inputs["Subsurface Weight"].default_value = subsurface
    return mat

def create_leaf(bm, r_base, z_base, angle_azimuth, angle_tilt_rad, length, max_width, arch_factor, mat_idx):
    N_s = 12
    N_w = 4
    
    cos_az = math.cos(angle_azimuth)
    sin_az = math.sin(angle_azimuth)
    
    u_rad = mathutils.Vector((cos_az, sin_az, 0.0))
    u_width = mathutils.Vector((-sin_az, cos_az, 0.0))
    u_up = mathutils.Vector((0.0, 0.0, 1.0))
    
    leaf_grid = []
    
    curr_r = r_base
    curr_z = z_base
    ds = length / N_s
    
    for i in range(N_s + 1):
        s = i / N_s
        tilt = angle_tilt_rad + arch_factor * math.pow(s, 1.25)
        
        if i > 0:
            curr_r += ds * math.sin(tilt)
            curr_z += ds * math.cos(tilt)
            
        w_curr = max_width * (1.0 - math.pow(s, 1.5)) * (0.35 + 0.65 * math.sin(math.pi * math.pow(s, 0.7)))
        w_curr = max(w_curr, 0.006)
        
        spine_pos = u_rad * curr_r + u_up * curr_z
        
        row_verts = []
        for j in range(N_w + 1):
            w_factor = -1.0 + j * (2.0 / N_w)
            
            # V-channel keel depth for natural leaf structure
            v_depth = -0.35 * max_width * (1.0 - w_factor * w_factor) * (1.0 - 0.4 * s)
            
            p = spine_pos + u_width * (w_factor * w_curr * 0.5) + u_up * v_depth
            v = bm.verts.new(p)
            row_verts.append(v)
            
        leaf_grid.append(row_verts)
        
    for i in range(N_s):
        for j in range(N_w):
            v0 = leaf_grid[i][j]
            v1 = leaf_grid[i][j+1]
            v2 = leaf_grid[i+1][j+1]
            v3 = leaf_grid[i+1][j]
            f = bm.faces.new([v0, v1, v2, v3])
            f.material_index = mat_idx

def generate_pineapple():
    clear_scene()

    # Materials
    mat_gold = create_material("Pineapple_Gold", (0.85, 0.55, 0.10, 1.0), roughness=0.42, subsurface=0.08)
    mat_green_gold = create_material("Pineapple_GreenGold", (0.52, 0.58, 0.15, 1.0), roughness=0.45, subsurface=0.08)
    mat_spine = create_material("Pineapple_Spine", (0.18, 0.12, 0.08, 1.0), roughness=0.65)
    mat_crown = create_material("Pineapple_Crown", (0.18, 0.38, 0.28, 1.0), roughness=0.48)

    mesh = bpy.data.meshes.new("PineappleMesh")
    obj = bpy.data.objects.new("Pineapple", mesh)
    bpy.context.collection.objects.link(obj)

    obj.data.materials.append(mat_gold)        # Index 0
    obj.data.materials.append(mat_green_gold)  # Index 1
    obj.data.materials.append(mat_spine)       # Index 2
    obj.data.materials.append(mat_crown)       # Index 3

    bm = bmesh.new()

    # Fruit body parameters
    N_rows = 18
    N_cols = 18
    Z_min = -1.2
    Z_max = 1.0
    
    # Generate staggered vertex grid for diamond pattern
    verts_grid = []
    for u in range(N_rows + 1):
        t = u / N_rows
        z = Z_min + t * (Z_max - Z_min)
        
        # Ovoid radius profile
        r = 0.25 + (0.88 - 0.25) * math.pow(math.sin(math.pi * math.pow(t, 0.85)), 0.6) * (1.05 - 0.1 * t)
        
        offset = 0.5 if (u % 2 == 1) else 0.0
        row_verts = []
        for v in range(N_cols):
            theta = (v + offset) * (2.0 * math.pi / N_cols)
            p = mathutils.Vector((r * math.cos(theta), r * math.sin(theta), z))
            vert = bm.verts.new(p)
            row_verts.append(vert)
        verts_grid.append(row_verts)

    # Build diamond quads
    body_faces = []
    for u in range(N_rows - 1):
        for v in range(N_cols):
            if u % 2 == 0:
                p_bottom = verts_grid[u][v]
                p_right  = verts_grid[u+1][v]
                p_top    = verts_grid[u+2][v]
                p_left   = verts_grid[u+1][(v-1) % N_cols]
            else:
                p_bottom = verts_grid[u][v]
                p_right  = verts_grid[u+1][(v+1) % N_cols]
                p_top    = verts_grid[u+2][v]
                p_left   = verts_grid[u+1][v]
            
            try:
                f = bm.faces.new([p_bottom, p_right, p_top, p_left])
                f.material_index = 0
                body_faces.append(f)
            except ValueError:
                pass

    # Detail scale segments (fruitlets)
    for f in body_faces:
        # Inset groove
        res1 = bmesh.ops.inset_individual(bm, faces=[f], thickness=0.018, depth=-0.012, use_even_offset=True)
        if not res1['faces']:
            continue
        f_inner = res1['faces'][0]
        
        z_c = f_inner.calc_center_median().z
        t_z = (z_c - Z_min) / (Z_max - Z_min)
        
        # Greenish golden tone towards top and base
        if t_z > 0.72 or t_z < 0.22:
            f_inner.material_index = 1
        else:
            f_inner.material_index = 0
            
        # Extrude scale body outwards
        res2 = bmesh.ops.inset_individual(bm, faces=[f_inner], thickness=0.045, depth=0.04, use_even_offset=True)
        if not res2['faces']:
            continue
        f_plateau = res2['faces'][0]
        
        # Inset central raised peak
        res3 = bmesh.ops.inset_individual(bm, faces=[f_plateau], thickness=0.09, depth=0.03, use_even_offset=True)
        if res3['faces']:
            f_peak = res3['faces'][0]
            norm = f_peak.normal
            for vert in f_peak.verts:
                vert.co += norm * 0.015 + mathutils.Vector((0.0, 0.0, 0.008))

        # Extrude small dark spine tips from lower edges
        slope_faces = [g for g in res2['geom'] if isinstance(g, bmesh.types.BMFace) and g != f_plateau]
        if slope_faces:
            f_bottom_slope = min(slope_faces, key=lambda sf: sf.calc_center_median().z)
            res_spine = bmesh.ops.extrude_face_region(bm, faces=[f_bottom_slope])
            
            spine_verts = list(set([v for f_sp in res_spine['faces'] if isinstance(f_sp, bmesh.types.BMFace) for v in f_sp.verts]))
            
            f_c = f_bottom_slope.calc_center_median()
            radial_dir = mathutils.Vector((f_c.x, f_c.y, 0.0)).normalized()
            spine_dir = (radial_dir * 0.55 - mathutils.Vector((0.0, 0.0, 0.85))).normalized()
            
            for vert in spine_verts:
                vert.co += spine_dir * 0.022
                
            for face in res_spine['faces']:
                if isinstance(face, bmesh.types.BMFace):
                    face.material_index = 2

    # Bottom cap and woody stem
    bottom_verts = verts_grid[0]
    bottom_center = bm.verts.new((0.0, 0.0, Z_min - 0.05))
    for v in range(N_cols):
        v0 = bottom_verts[v]
        v1 = bottom_verts[(v+1) % N_cols]
        f_cap = bm.faces.new([v0, v1, bottom_center])
        f_cap.material_index = 2

    # Short bottom stem
    stem_top = bm.verts.new((0.0, 0.0, Z_min - 0.05))
    stem_bottom = bm.verts.new((0.0, 0.0, Z_min - 0.22))
    stem_ring = []
    N_stem = 8
    for i in range(N_stem):
        ang = i * (2.0 * math.pi / N_stem)
        p = mathutils.Vector((0.08 * math.cos(ang), 0.08 * math.sin(ang), Z_min - 0.20))
        stem_ring.append(bm.verts.new(p))
        
    for i in range(N_stem):
        v0 = stem_ring[i]
        v1 = stem_ring[(i+1) % N_stem]
        f_st = bm.faces.new([v0, v1, stem_bottom])
        f_st.material_index = 2

    # Crown Rosette of leaves
    N_leaves = 54
    golden_angle = 2.39996323  # Radians (~137.5 degrees)

    for k in range(N_leaves):
        t = k / N_leaves
        
        azimuth = k * golden_angle
        r_base = 0.03 + 0.28 * math.pow(t, 0.75)
        z_base = Z_max + 0.05 - 0.08 * t
        
        tilt_deg = 5.0 + 78.0 * math.pow(t, 1.1)
        tilt_rad = math.radians(tilt_deg)
        
        length = 0.85 + 1.15 * math.sin(math.pi * math.pow(t, 0.55)) - 0.15 * t
        max_width = 0.07 + 0.11 * math.sqrt(t)
        arch_factor = 0.18 + 0.95 * math.pow(t, 1.3)
        
        create_leaf(bm, r_base, z_base, azimuth, tilt_rad, length, max_width, arch_factor, mat_idx=3)

    # Clean up and update mesh
    bm.to_mesh(mesh)
    bm.free()

    mesh.update()

    # Smooth shading
    for poly in mesh.polygons:
        poly.use_smooth = True

    # Subdivision Surface modifier for high visual fidelity
    subsurf = obj.modifiers.new(name="Subsurf", type='SUBSURF')
    subsurf.levels = 1
    subsurf.render_levels = 2

    # Center geometric bounds at origin
    bbox = [obj.matrix_world @ mathutils.Vector(corner) for corner in obj.bound_box]
    z_coords = [p.z for p in bbox]
    z_mid = (max(z_coords) + min(z_coords)) / 2.0
    obj.location.z -= z_mid

generate_pineapple()