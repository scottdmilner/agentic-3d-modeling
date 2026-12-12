import bpy
import bmesh
import math

def clear_scene():
    bpy.ops.object.select_all(action='SELECT')
    bpy.ops.object.delete(use_global=False)
    bpy.context.scene.cursor.location = (0, 0, 0)

def create_materials():
    ext_mat = bpy.data.materials.new(name="CupExterior")
    if ext_mat.node_tree:
        bsdf = ext_mat.node_tree.nodes.get("Principled BSDF")
        if bsdf:
            bsdf.inputs["Base Color"].default_value = (0.09, 0.13, 0.19, 1.0)
            bsdf.inputs["Roughness"].default_value = 0.25

    int_mat = bpy.data.materials.new(name="CupInterior")
    if int_mat.node_tree:
        bsdf = int_mat.node_tree.nodes.get("Principled BSDF")
        if bsdf:
            bsdf.inputs["Base Color"].default_value = (0.72, 0.74, 0.76, 1.0)
            bsdf.inputs["Roughness"].default_value = 0.20

    return ext_mat, int_mat

def generate_cup_profile():
    pts = []  # list of (r, z, material_index)
    
    height = 0.12         # 12 cm total height
    r_top_outer = 0.040   # 4.0 cm top outer radius
    r_top_inner = 0.0372  # 3.72 cm top inner radius
    r_bot_outer = 0.0335  # 3.35 cm bottom outer radius (slight taper inward)
    r_bot_inner = 0.0307  # 3.07 cm bottom inner radius
    
    z_floor_inner = 0.007 # 7 mm thick bottom floor inside
    z_recess = 0.002      # 2 mm recessed bottom center
    
    # --- Interior Surface (Light Gray, Material 1) ---
    # 1. Inner bottom center
    pts.append((0.0, z_floor_inner, 1))
    
    # 2. Inner floor flat to fillet transition
    r_inner_floor_flat = 0.026
    r_inner_fillet = r_bot_inner - r_inner_floor_flat
    pts.append((r_inner_floor_flat, z_floor_inner, 1))
    
    # 3. Inner corner arc
    n_corner = 8
    for k in range(1, n_corner + 1):
        t = (math.pi / 2.0) * (k / n_corner)
        r = r_inner_floor_flat + r_inner_fillet * math.sin(t)
        z = (z_floor_inner + r_inner_fillet) - r_inner_fillet * math.cos(t)
        pts.append((r, z, 1))
        
    # 4. Inner wall up towards rim
    z_top_rim_base = height - 0.002
    pts.append((r_top_inner, z_top_rim_base, 1))
    
    # --- Top Rim Surface (Light Gray, Material 1) ---
    r_rim_center = (r_top_outer + r_top_inner) / 2.0
    rim_radius = (r_top_outer - r_top_inner) / 2.0
    z_rim_center = height - rim_radius
    
    n_rim = 12
    for k in range(1, n_rim):
        t = math.pi - (math.pi * (k / n_rim))
        r = r_rim_center + rim_radius * math.cos(t)
        z = z_rim_center + rim_radius * math.sin(t)
        mat = 1 if k <= n_rim // 2 else 1
        pts.append((r, z, mat))
        
    pts.append((r_top_outer, z_rim_center, 0))
    
    # --- Exterior Surface (Dark Gray-Blue, Material 0) ---
    # 5. Outer wall tapering down
    z_foot_top = 0.003
    pts.append((r_bot_outer, z_foot_top, 0))
    
    # 6. Outer foot rounding to bottom
    n_foot_round = 6
    for k in range(1, n_foot_round + 1):
        t = (math.pi / 2.0) * (k / n_foot_round)
        r = r_bot_outer - 0.002 * (1.0 - math.cos(t))
        z = z_foot_top - 0.003 * math.sin(t)
        pts.append((r, z, 0))
        
    # 7. Flat foot standing ring
    r_foot_inner = 0.027
    pts.append((r_foot_inner, 0.0, 0))
    
    # 8. Recess step up into cup bottom
    n_recess = 6
    for k in range(1, n_recess + 1):
        t = (math.pi / 2.0) * (k / n_recess)
        r = r_foot_inner - 0.002 * math.sin(t)
        z = z_recess * math.sin(t)
        pts.append((r, z, 0))
        
    # 9. Recessed bottom center
    pts.append((0.0, z_recess, 0))
    
    return pts

def build_cup():
    clear_scene()
    
    mesh = bpy.data.meshes.new("DrinkingCupMesh")
    obj = bpy.data.objects.new("DrinkingCup", mesh)
    bpy.context.collection.objects.link(obj)
    
    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)
    
    ext_mat, int_mat = create_materials()
    obj.data.materials.append(ext_mat) # Index 0: Dark Gray-Blue Exterior
    obj.data.materials.append(int_mat) # Index 1: Light Gray Interior & Rim
    
    profile = generate_cup_profile()
    N_SEG = 64
    
    bm = bmesh.new()
    vert_grid = []
    
    for r, z, mat_idx in profile:
        ring_verts = []
        if abs(r) < 1e-6:
            v = bm.verts.new((0.0, 0.0, z))
            ring_verts = [v] * N_SEG
        else:
            for j in range(N_SEG):
                angle = 2.0 * math.pi * j / N_SEG
                x = r * math.cos(angle)
                y = r * math.sin(angle)
                v = bm.verts.new((x, y, z))
                ring_verts.append(v)
        vert_grid.append(ring_verts)
        
    for i in range(len(profile) - 1):
        r1, z1, mat1 = profile[i]
        r2, z2, mat2 = profile[i + 1]
        
        mat_idx = mat1
        
        is_center1 = (abs(r1) < 1e-6)
        is_center2 = (abs(r2) < 1e-6)
        
        if is_center1 and not is_center2:
            v_center = vert_grid[i][0]
            for j in range(N_SEG):
                j_next = (j + 1) % N_SEG
                v2 = vert_grid[i + 1][j]
                v3 = vert_grid[i + 1][j_next]
                try:
                    f = bm.faces.new((v_center, v2, v3))
                    f.material_index = mat_idx
                    f.smooth = True
                except ValueError:
                    pass
                    
        elif not is_center1 and is_center2:
            v_center = vert_grid[i + 1][0]
            for j in range(N_SEG):
                j_next = (j + 1) % N_SEG
                v1 = vert_grid[i][j]
                v4 = vert_grid[i][j_next]
                try:
                    f = bm.faces.new((v1, v_center, v4))
                    f.material_index = mat_idx
                    f.smooth = True
                except ValueError:
                    pass
                    
        elif not is_center1 and not is_center2:
            for j in range(N_SEG):
                j_next = (j + 1) % N_SEG
                v1 = vert_grid[i][j]
                v2 = vert_grid[i + 1][j]
                v3 = vert_grid[i + 1][j_next]
                v4 = vert_grid[i][j_next]
                try:
                    f = bm.faces.new((v1, v2, v3, v4))
                    f.material_index = mat_idx
                    f.smooth = True
                except ValueError:
                    pass
                    
    bm.normal_update()
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    
    bm.to_mesh(mesh)
    bm.free()
    
    mesh.update()
    
    subsurf = obj.modifiers.new(name="Subdivision", type='SUBSURF')
    subsurf.levels = 1
    subsurf.render_levels = 2

build_cup()