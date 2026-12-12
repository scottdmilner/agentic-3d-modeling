import bpy
import bmesh
import math
import random
from mathutils import Vector, Matrix, Euler

def clear_scene():
    bpy.ops.object.select_all(action='SELECT')
    bpy.ops.object.delete(use_global=False)
    bpy.context.scene.cursor.location = (0, 0, 0)

def create_materials():
    # Fruit Material - Peachy pink to salmon red glossy surface
    mat_fruit = bpy.data.materials.new(name="Strawberry_Fruit")
    mat_fruit.use_nodes = True
    nodes_f = mat_fruit.node_tree.nodes
    bsdf_f = nodes_f.get("Principled BSDF")
    if bsdf_f:
        bsdf_f.inputs['Base Color'].default_value = (0.88, 0.09, 0.14, 1.0)
        bsdf_f.inputs['Roughness'].default_value = 0.18
        if 'Specular IOR Level' in bsdf_f.inputs:
            bsdf_f.inputs['Specular IOR Level'].default_value = 0.65
        if 'Coat Weight' in bsdf_f.inputs:
            bsdf_f.inputs['Coat Weight'].default_value = 0.4
            
    # Seed Material - White cream / pale yellow achene
    mat_seed = bpy.data.materials.new(name="Strawberry_Seed")
    mat_seed.use_nodes = True
    nodes_s = mat_seed.node_tree.nodes
    bsdf_s = nodes_s.get("Principled BSDF")
    if bsdf_s:
        bsdf_s.inputs['Base Color'].default_value = (0.94, 0.90, 0.72, 1.0)
        bsdf_s.inputs['Roughness'].default_value = 0.35

    # Calyx & Stem Material - Bright fresh green
    mat_calyx = bpy.data.materials.new(name="Strawberry_Calyx")
    mat_calyx.use_nodes = True
    nodes_c = mat_calyx.node_tree.nodes
    bsdf_c = nodes_c.get("Principled BSDF")
    if bsdf_c:
        bsdf_c.inputs['Base Color'].default_value = (0.09, 0.45, 0.07, 1.0)
        bsdf_c.inputs['Roughness'].default_value = 0.45

    return mat_fruit, mat_seed, mat_calyx

def strawberry_profile(t):
    """Parametric radius curve for strawberry body (t from 0 at bottom tip to 1 at top crown)."""
    t = max(0.0, min(1.0, t))
    # Wide near t=0.65, sharp taper to bottom tip, slightly flattened top
    r = math.sin(math.pi * (t ** 0.65)) * (1.12 - 0.28 * t)
    return max(0.001, r)

def generate_strawberry_body():
    bm = bmesh.new()
    # Create UV sphere base mesh with high resolution for smooth dimples
    bmesh.ops.create_uvsphere(bm, u_segments=64, v_segments=48, radius=1.0)
    
    # Deform sphere vertices into iconic strawberry shape
    for v in bm.verts:
        # Initial z normalized from [-1, 1] to t in [0, 1]
        t = (v.co.z + 1.0) / 2.0
        
        # New Z range: -1.25 (tip) to +0.65 (top crown)
        z_new = -1.25 + t * 1.90
        
        # Flatten and create central recess at top crown for stem socket
        if t > 0.88:
            recess = ((t - 0.88) / 0.12) ** 2 * 0.16
            z_new -= recess
            
        r_factor = strawberry_profile(t)
        v.co.x *= r_factor * 0.96
        v.co.y *= r_factor * 0.96
        v.co.z = z_new

    # Generate Fibonacci spiral distribution for seed locations
    num_seeds = 180
    golden_ratio = (1.0 + 5.0 ** 0.5) / 2.0
    golden_angle = 2.0 * math.pi * (1.0 - 1.0 / golden_ratio)
    
    seeds = []
    for i in range(num_seeds):
        t_val = 0.05 + (i / (num_seeds - 1)) * 0.85
        phi = i * golden_angle
        
        r = strawberry_profile(t_val) * 0.96
        z = -1.25 + t_val * 1.90
        if t_val > 0.88:
            z -= ((t_val - 0.88) / 0.12) ** 2 * 0.16
            
        x = r * math.cos(phi)
        y = r * math.sin(phi)
        pos = Vector((x, y, z))
        
        # Surface normal and tangent calculation
        dt = 0.01
        r_next = strawberry_profile(t_val + dt) * 0.96
        z_next = -1.25 + (t_val + dt) * 1.90
        
        dr = r_next - r
        dz = z_next - z
        normal = Vector((dz * math.cos(phi), dz * math.sin(phi), -dr)).normalized()
        tangent_up = Vector((dr * math.cos(phi), dr * math.sin(phi), dz)).normalized()
        
        seeds.append((pos, normal, tangent_up))

    # Apply soft dimples to body mesh around seed positions
    bm.normal_update()
    dimple_radius = 0.09
    for v in bm.verts:
        min_d = 999.0
        for pos, norm, _ in seeds:
            d = (v.co - pos).length
            if d < min_d:
                min_d = d
                
        if min_d < dimple_radius:
            # Smooth polynomial falloff
            factor = (1.0 - (min_d / dimple_radius) ** 2) ** 2
            v.co -= v.normal * (0.038 * factor)

    mesh = bpy.data.meshes.new("Strawberry_Body_Mesh")
    bm.to_mesh(mesh)
    bm.free()
    
    obj = bpy.data.objects.new("Strawberry_Body", mesh)
    return obj, seeds

def build_seed_mesh():
    """Creates a tiny teardrop achene seed mesh."""
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=12, v_segments=8, radius=1.0)
    
    # Scale and stretch into elongated teardrop
    for v in bm.verts:
        # Scale shape: narrow top, rounded bottom
        y_factor = 1.0 - 0.3 * v.co.y
        v.co.x *= 0.018 * y_factor
        v.co.z *= 0.022 * y_factor
        v.co.y *= 0.040
        if v.co.y > 0:
            v.co.y *= 1.2  # Pointed end
            
    mesh = bpy.data.meshes.new("Seed_Base_Mesh")
    bm.to_mesh(mesh)
    bm.free()
    return mesh

def build_sepal_mesh(length=0.55, width=0.22, crinkle_seed=0):
    """Creates a broad, crinkled star-shaped sepal leaf."""
    bm = bmesh.new()
    res_u, res_v = 8, 16
    
    grid = []
    random.seed(crinkle_seed)
    phase_a = random.uniform(0, 6.28)
    phase_b = random.uniform(0, 6.28)

    for i in range(res_v + 1):
        row = []
        v_fac = i / res_v  # 0 (base) to 1 (tip)
        
        # Width profile along sepal length (broad middle, pointed tip)
        w_current = width * math.sin(math.pi * (v_fac ** 0.65)) * (1.0 - 0.85 * (v_fac ** 1.8))
        if v_fac < 0.15:
            w_current = width * (v_fac / 0.15) * 0.5  # Tapered stem connection
            
        for j in range(res_u + 1):
            u_fac = (j / res_u) - 0.5  # -0.5 to 0.5
            
            x = u_fac * w_current * 2.0
            y = v_fac * length
            
            # Curving downward to hug fruit crown + surface crinkles
            z_arch = -0.16 * (v_fac ** 1.8)
            z_wave = 0.014 * math.sin(3.0 * math.pi * v_fac + phase_a) * math.cos(2.0 * math.pi * u_fac)
            z_edge = 0.010 * math.sin(5.0 * math.pi * v_fac + phase_b) * (abs(u_fac) * 2.0)
            
            z = z_arch + z_wave + z_edge
            vert = bm.verts.new((x, y, z))
            row.append(vert)
        grid.append(row)
        
    bm.verts.ensure_lookup_table()
    
    # Create quad faces
    for i in range(res_v):
        for j in range(res_u):
            v1 = grid[i][j]
            v2 = grid[i][j+1]
            v3 = grid[i+1][j+1]
            v4 = grid[i+1][j]
            bm.faces.new((v1, v2, v3, v4))

    mesh = bpy.data.meshes.new("Sepal_Mesh")
    bm.to_mesh(mesh)
    bm.free()
    return mesh

def build_stem_mesh():
    """Creates the main central stem emerging from calyx."""
    bm = bmesh.new()
    segments = 16
    rings = 14
    
    grid = []
    for r in range(rings + 1):
        row = []
        v_fac = r / rings  # 0 at calyx base to 1 at top cut
        
        # Radius slightly flared at top cut
        radius = 0.038 + 0.018 * (v_fac ** 3)
        
        # Gentle natural bend
        center_x = 0.06 * (v_fac ** 1.5)
        center_y = 0.04 * math.sin(math.pi * v_fac)
        center_z = 0.60 + v_fac * 0.42
        
        for s in range(segments):
            angle = (s / segments) * 2.0 * math.pi
            x = center_x + radius * math.cos(angle)
            y = center_y + radius * math.sin(angle)
            z = center_z
            vert = bm.verts.new((x, y, z))
            row.append(vert)
        grid.append(row)
        
    bm.verts.ensure_lookup_table()
    for r in range(rings):
        for s in range(segments):
            s_next = (s + 1) % segments
            v1 = grid[r][s]
            v2 = grid[r][s_next]
            v3 = grid[r+1][s_next]
            v4 = grid[r+1][s]
            bm.faces.new((v1, v2, v3, v4))
            
    # Cap top face
    top_verts = grid[-1]
    bm.faces.new(reversed(top_verts))
    
    mesh = bpy.data.meshes.new("Stem_Mesh")
    bm.to_mesh(mesh)
    bm.free()
    
    obj = bpy.data.objects.new("Strawberry_Stem", mesh)
    return obj

def construct_strawberry():
    clear_scene()
    mat_fruit, mat_seed, mat_calyx = create_materials()

    # 1. Main Fruit Body
    fruit_obj, seed_locations = generate_strawberry_body()
    bpy.context.collection.objects.link(fruit_obj)
    fruit_obj.data.materials.append(mat_fruit)
    
    # 2. Add Seeds (Achenes)
    seed_base_mesh = build_seed_mesh()
    seed_objs = []
    
    for idx, (pos, norm, tang) in enumerate(seed_locations):
        s_obj = bpy.data.objects.new(f"Seed_{idx}", seed_base_mesh)
        bpy.context.collection.objects.link(s_obj)
        
        # Calculate orientation matrix (Y along tangent up, Z along normal outward)
        binormal = norm.cross(tang).normalized()
        rot_mat = Matrix((
            (binormal.x, tang.x, norm.x),
            (binormal.y, tang.y, norm.y),
            (binormal.z, tang.z, norm.z)
        )).to_4x4()
        
        # Position seed slightly recessed inside dimple
        seed_pos = pos + norm * 0.005
        s_obj.matrix_world = Matrix.Translation(seed_pos) @ rot_mat
        s_obj.data.materials.append(mat_seed)
        seed_objs.append(s_obj)

    # 3. Add Calyx (Star-shaped Sepals)
    calyx_objs = []
    # Primary sepals (larger)
    num_primary = 6
    for i in range(num_primary):
        angle = (i / num_primary) * 2.0 * math.pi + 0.1
        sepal_mesh = build_sepal_mesh(length=0.52, width=0.20, crinkle_seed=i)
        sep_obj = bpy.data.objects.new(f"Sepal_Primary_{i}", sepal_mesh)
        bpy.context.collection.objects.link(sep_obj)
        
        rot = Euler((0.0, 0.0, angle + math.pi/2), 'XYZ').to_matrix().to_4x4()
        trans = Matrix.Translation((0.0, 0.0, 0.62))
        sep_obj.matrix_world = trans @ rot
        sep_obj.data.materials.append(mat_calyx)
        calyx_objs.append(sep_obj)

    # Secondary sepals (smaller, layered beneath/between)
    num_secondary = 6
    for i in range(num_secondary):
        angle = ((i + 0.5) / num_secondary) * 2.0 * math.pi + 0.15
        sepal_mesh = build_sepal_mesh(length=0.36, width=0.15, crinkle_seed=i + 20)
        sep_obj = bpy.data.objects.new(f"Sepal_Secondary_{i}", sepal_mesh)
        bpy.context.collection.objects.link(sep_obj)
        
        rot = Euler((0.05, 0.0, angle + math.pi/2), 'XYZ').to_matrix().to_4x4()
        trans = Matrix.Translation((0.0, 0.0, 0.61))
        sep_obj.matrix_world = trans @ rot
        sep_obj.data.materials.append(mat_calyx)
        calyx_objs.append(sep_obj)

    # 4. Add Stem
    stem_obj = build_stem_mesh()
    bpy.context.collection.objects.link(stem_obj)
    stem_obj.data.materials.append(mat_calyx)

    # 5. Join all components into single coherent Strawberry object
    all_objects = [fruit_obj] + seed_objs + calyx_objs + [stem_obj]
    
    bpy.ops.object.select_all(action='DESELECT')
    for o in all_objects:
        o.select_set(True)
        
    bpy.context.view_layer.objects.active = fruit_obj
    bpy.ops.object.join()
    
    final_strawberry = bpy.context.active_object
    final_strawberry.name = "Strawberry"
    
    # Enable Smooth Shading across the generated model
    bpy.ops.object.shade_smooth()
    
    # Adjust final position to center geometry at origin
    final_strawberry.location = (0, 0, 0)
    
    return final_strawberry

# Execute procedural generation
construct_strawberry()
