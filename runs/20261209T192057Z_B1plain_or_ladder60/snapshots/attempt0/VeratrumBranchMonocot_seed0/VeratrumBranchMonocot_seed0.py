import bpy
import bmesh
import math
import random
from mathutils import Vector, Matrix

# Clear default scene objects
bpy.ops.object.select_all(action='SELECT')
bpy.ops.object.delete(use_global=False)

# Set random seed for consistent procedural generation
random.seed(42)

def create_materials():
    materials = []
    
    # 0: Stem Material (Deep Lush Green)
    mat_stem = bpy.data.materials.new(name="Veratrum_Stem")
    mat_stem.use_nodes = True
    bsdf = mat_stem.node_tree.nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs['Base Color'].default_value = (0.09, 0.26, 0.05, 1.0)
        bsdf.inputs['Roughness'].default_value = 0.35
    materials.append(mat_stem)
    
    # 1: Base Leaf Material (Vibrant Pleated Green)
    mat_leaf = bpy.data.materials.new(name="Veratrum_Leaf")
    mat_leaf.use_nodes = True
    bsdf = mat_leaf.node_tree.nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs['Base Color'].default_value = (0.13, 0.36, 0.07, 1.0)
        bsdf.inputs['Roughness'].default_value = 0.32
    materials.append(mat_leaf)
    
    # 2: Bract Material (Yellowish-Green / Chartreuse)
    mat_bract = bpy.data.materials.new(name="Veratrum_Bract")
    mat_bract.use_nodes = True
    bsdf = mat_bract.node_tree.nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs['Base Color'].default_value = (0.42, 0.58, 0.10, 1.0)
        bsdf.inputs['Roughness'].default_value = 0.40
    materials.append(mat_bract)
    
    # 3: Flower Material (Pale Yellow-Green)
    mat_flower = bpy.data.materials.new(name="Veratrum_Flower")
    mat_flower.use_nodes = True
    bsdf = mat_flower.node_tree.nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs['Base Color'].default_value = (0.64, 0.73, 0.22, 1.0)
        bsdf.inputs['Roughness'].default_value = 0.45
    materials.append(mat_flower)
    
    return materials

def create_pleated_leaf_mesh(length=0.34, max_width=0.10, num_pleats=9, nu=32, nv=21):
    mesh = bpy.data.meshes.new("TempLeaf")
    bm = bmesh.new()
    grid = []
    
    for i in range(nu):
        u = i / (nu - 1)
        # Width profile: narrow sheath base, broad middle, tapering tip
        if u < 0.10:
            w = max_width * ((u / 0.10) ** 0.5) * 0.45
        elif u < 0.38:
            t = (u - 0.10) / 0.28
            w = max_width * (0.45 + 0.55 * math.sin(t * math.pi / 2.0))
        else:
            t = (u - 0.38) / 0.62
            w = max_width * (math.cos(t * math.pi / 2.0) ** 0.85)
            
        # Curvature / arching droop along leaf
        droop = -0.16 * (u ** 2.1) * length
        
        # Pleat amplitude: accordion folds
        pleat_amp = 0.009 * (1.0 - u * 0.85) * (math.sin(u * math.pi) ** 0.5)
        
        row = []
        for j in range(nv):
            v = (j / (nv - 1)) * 2.0 - 1.0
            
            # Pleat offset
            z_pleat = pleat_amp * math.cos(v * num_pleats * math.pi)
            
            # Shallow cross-section cup
            z_cup = -0.012 * (v ** 2) * (1.0 - u)
            
            x = v * (w / 2.0)
            y = u * length
            z = z_pleat + z_cup + droop
            
            v_mesh = bm.verts.new((x, y, z))
            row.append(v_mesh)
        grid.append(row)
        
    for i in range(nu - 1):
        for j in range(nv - 1):
            bm.faces.new((grid[i][j], grid[i][j+1], grid[i+1][j+1], grid[i+1][j]))
            
    bm.to_mesh(mesh)
    bm.free()
    return mesh

def create_bract_mesh(length=0.042, max_width=0.014):
    mesh = bpy.data.meshes.new("TempBract")
    bm = bmesh.new()
    nu, nv = 14, 9
    grid = []
    
    for i in range(nu):
        u = i / (nu - 1)
        w = max_width * math.sin((1.0 - u) * (math.pi / 2.0)) * (u ** 0.35 if u > 0 else 0)
        
        # Slight outward curve
        z_curve = -0.12 * length * (u ** 1.5)
        
        row = []
        for j in range(nv):
            v = (j / (nv - 1)) * 2.0 - 1.0
            
            # Boat-shaped keel cross section
            z_keel = 0.25 * w * (1.0 - abs(v) ** 1.2)
            
            x = v * (w / 2.0)
            y = u * length
            z = z_keel + z_curve
            
            v_mesh = bm.verts.new((x, y, z))
            row.append(v_mesh)
        grid.append(row)
        
    for i in range(nu - 1):
        for j in range(nv - 1):
            bm.faces.new((grid[i][j], grid[i][j+1], grid[i+1][j+1], grid[i+1][j]))
            
    bm.to_mesh(mesh)
    bm.free()
    return mesh

def create_flower_mesh(radius=0.0075):
    mesh = bpy.data.meshes.new("TempFlower")
    bm = bmesh.new()
    
    n_tepals = 6
    for i in range(n_tepals):
        a = i * (2.0 * math.pi / n_tepals)
        cos_a, sin_a = math.cos(a), math.sin(a)
        px, py = -sin_a, cos_a
        
        v0 = bm.verts.new((cos_a * radius * 0.12, sin_a * radius * 0.12, 0.0))
        v1 = bm.verts.new((cos_a * radius * 0.5 + px * radius * 0.22, sin_a * radius * 0.5 + py * radius * 0.22, 0.0006))
        v2 = bm.verts.new((cos_a * radius, sin_a * radius, -0.0005))
        v3 = bm.verts.new((cos_a * radius * 0.5 - px * radius * 0.22, sin_a * radius * 0.5 - py * radius * 0.22, 0.0006))
        
        bm.faces.new((v0, v1, v2, v3))
        
        # Stamen filament + anther
        v_s_tip = bm.verts.new((cos_a * radius * 0.45, sin_a * radius * 0.45, 0.0025))
        v_a1 = bm.verts.new((cos_a * radius * 0.48 + px * 0.0007, sin_a * radius * 0.48 + py * 0.0007, 0.0028))
        v_a2 = bm.verts.new((cos_a * radius * 0.48 - px * 0.0007, sin_a * radius * 0.48 - py * 0.0007, 0.0028))
        bm.faces.new((v_s_tip, v_a1, v_a2))
        
    bm.to_mesh(mesh)
    bm.free()
    return mesh

def add_mesh_to_bmesh(target_bm, source_mesh, matrix, mat_index=0):
    temp_bm = bmesh.new()
    temp_bm.from_mesh(source_mesh)
    temp_bm.transform(matrix)
    
    vert_map = {}
    for v in temp_bm.verts:
        vert_map[v] = target_bm.verts.new(v.co)
        
    for f in temp_bm.faces:
        new_f = target_bm.faces.new([vert_map[v] for v in f.verts])
        new_f.material_index = mat_index
        new_f.smooth = True
        
    temp_bm.free()

def get_stem_radius(z, height=0.88, r_base=0.016, r_top=0.003):
    t = max(0.0, min(1.0, z / height))
    return r_base * (1.0 - t) + r_top * t

# Main BMesh setup
main_bm = bmesh.new()

# 1. Build Central Stalk
stalk_height = 0.88
n_rings = 75
n_sides = 24

ring_verts = []
for i in range(n_rings):
    t = i / (n_rings - 1)
    z = t * stalk_height
    r = get_stem_radius(z, height=stalk_height)
    
    ring = []
    for j in range(n_sides):
        angle = (j / n_sides) * 2.0 * math.pi
        # Ribbed longitudinal texture
        r_rib = r * (1.0 + 0.035 * math.cos(angle * 12))
        x = r_rib * math.cos(angle)
        y = r_rib * math.sin(angle)
        v = main_bm.verts.new((x, y, z))
        ring.append(v)
    ring_verts.append(ring)

for i in range(n_rings - 1):
    for j in range(n_sides):
        j_next = (j + 1) % n_sides
        v1 = ring_verts[i][j]
        v2 = ring_verts[i][j_next]
        v3 = ring_verts[i+1][j_next]
        v4 = ring_verts[i+1][j]
        f = main_bm.faces.new((v1, v2, v3, v4))
        f.material_index = 0
        f.smooth = True

# Cap bottom of stalk
f_bot = main_bm.faces.new(ring_verts[0])
f_bot.material_index = 0
f_bot.smooth = True


# 2. Build Lower Spreading Leaves
base_leaf_mesh = create_pleated_leaf_mesh(length=0.34, max_width=0.10, num_pleats=9)
num_base_leaves = 6

for i in range(num_base_leaves):
    t_leaf = i / (num_base_leaves - 1)
    z_pos = 0.04 + t_leaf * 0.18
    scale = 1.0 - t_leaf * 0.35
    phi = i * 2.39996 + 0.2  # Golden angle spiral
    tilt = math.radians(48.0 - t_leaf * 14.0)
    
    r_pos = get_stem_radius(z_pos, stalk_height) * 0.80
    P = Vector((r_pos * math.cos(phi), r_pos * math.sin(phi), z_pos))
    
    S = Matrix.Scale(scale, 4)
    R_x = Matrix.Rotation(tilt, 4, 'X')
    R_z = Matrix.Rotation(phi - math.pi / 2.0, 4, 'Z')
    T = Matrix.Translation(P)
    
    transform_mat = T @ R_z @ R_x @ S
    add_mesh_to_bmesh(main_bm, base_leaf_mesh, transform_mat, mat_index=1)

bpy.data.meshes.remove(base_leaf_mesh)


# 3. Build Upper Spiraling Inflorescence Bracts and Star Flowers
bract_mesh = create_bract_mesh(length=0.042, max_width=0.014)
flower_mesh = create_flower_mesh(radius=0.0075)

num_bracts = 210
z_start = 0.20
z_end = 0.87

for k in range(num_bracts):
    t = k / (num_bracts - 1)
    z_pos = z_start + (z_end - z_start) * (t ** 0.92)
    phi = k * 2.39996  # Fibonacci golden angle step
    
    scale = (1.0 - 0.72 * (t ** 0.8)) * (0.92 + 0.16 * random.uniform(-0.1, 0.1))
    r_pos = get_stem_radius(z_pos, stalk_height) * 0.85
    
    P = Vector((r_pos * math.cos(phi), r_pos * math.sin(phi), z_pos))
    
    # Bract tilt decreases near top for tight, upright spiral at apex
    tilt_deg = 52.0 * (1.0 - 0.75 * t) + random.uniform(-2.5, 2.5)
    tilt = math.radians(tilt_deg)
    
    S = Matrix.Scale(scale, 4)
    R_x = Matrix.Rotation(tilt, 4, 'X')
    R_z = Matrix.Rotation(phi - math.pi / 2.0, 4, 'Z')
    T = Matrix.Translation(P)
    
    bract_mat = T @ R_z @ R_x @ S
    add_mesh_to_bmesh(main_bm, bract_mesh, bract_mat, mat_index=2)
    
    # Add star flower nestled in lower 75% of bracts
    if t < 0.75:
        fl_scale = scale * 0.88
        fl_tilt = math.radians(tilt_deg + 14.0)
        P_fl = P + Vector((0, 0, 0.002 * scale))
        
        S_fl = Matrix.Scale(fl_scale, 4)
        R_x_fl = Matrix.Rotation(fl_tilt, 4, 'X')
        R_z_fl = Matrix.Rotation(phi - math.pi / 2.0, 4, 'Z')
        T_fl = Matrix.Translation(P_fl)
        
        fl_mat = T_fl @ R_z_fl @ R_x_fl @ S_fl
        add_mesh_to_bmesh(main_bm, flower_mesh, fl_mat, mat_index=3)

bpy.data.meshes.remove(bract_mesh)
bpy.data.meshes.remove(flower_mesh)


# Final Mesh & Object Creation
final_mesh = bpy.data.meshes.new("Veratrum_Branch_Mesh")
main_bm.to_mesh(final_mesh)
main_bm.free()
final_mesh.update()

veratrum_obj = bpy.data.objects.new("Veratrum_Branch", final_mesh)
bpy.context.collection.objects.link(veratrum_obj)

# Assign Materials
materials = create_materials()
for mat in materials:
    veratrum_obj.data.materials.append(mat)
