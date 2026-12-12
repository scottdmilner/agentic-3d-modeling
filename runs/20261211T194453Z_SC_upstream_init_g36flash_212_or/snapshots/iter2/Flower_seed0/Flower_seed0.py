import bpy
import bmesh
import math
from mathutils import Vector, Matrix
import random

random.seed(101)

# ---------------------------------------------------------
# 1. Clear Default Scene
# ---------------------------------------------------------
if bpy.context.active_object and bpy.context.active_object.mode != 'OBJECT':
    bpy.ops.object.mode_set(mode='OBJECT')

bpy.ops.object.select_all(action='SELECT')
bpy.ops.object.delete(confirm=False)

# ---------------------------------------------------------
# 2. Materials
# ---------------------------------------------------------
def create_material(name, color_rgba, roughness=0.35, metallic=0.0):
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs["Base Color"].default_value = color_rgba
        bsdf.inputs["Roughness"].default_value = roughness
        bsdf.inputs["Metallic"].default_value = metallic
    return mat

mat_petal_inner = create_material("Petal_Inner", (0.50, 0.75, 0.98, 1.0), roughness=0.3)
mat_petal_outer = create_material("Petal_Outer", (0.35, 0.60, 0.92, 1.0), roughness=0.35)
mat_sepal = create_material("Sepal", (0.08, 0.25, 0.06, 1.0), roughness=0.5)
mat_anther = create_material("Stamen_Anther", (0.35, 0.16, 0.04, 1.0), roughness=0.4)
mat_filament = create_material("Stamen_Filament", (0.85, 0.90, 0.70, 1.0), roughness=0.4)
mat_stem = create_material("Stem", (0.12, 0.30, 0.08, 1.0), roughness=0.5)
mat_center = create_material("Center_Disk", (0.30, 0.50, 0.20, 1.0), roughness=0.5)

# ---------------------------------------------------------
# 3. Geometry Generators
# ---------------------------------------------------------
def create_petal_mesh(name, length=1.8, width=1.1, cup_curl=0.35):
    bm = bmesh.new()
    segments_u = 12
    segments_v = 10
    
    verts_grid = []
    for i in range(segments_u + 1):
        u = i / segments_u
        
        # Obovate petal shape (narrow base, wide middle-upper, gentle tip)
        if u < 0.2:
            w_factor = 0.15 + (u / 0.2) * 0.6
        elif u < 0.75:
            t = (u - 0.2) / 0.55
            w_factor = 0.75 + math.sin(t * math.pi * 0.5) * 0.25
        else:
            t = (u - 0.75) / 0.25
            w_factor = 1.0 - (t ** 2.0) * 0.9
            
        row = []
        for j in range(segments_v + 1):
            v_norm = (j / segments_v) * 2.0 - 1.0
            
            x = v_norm * (width * 0.5) * w_factor
            y = u * length
            
            # Smooth bowl curvature along U and V
            z_cup = math.sin(u * math.pi * 0.65) * cup_curl * (1.0 - 0.4 * (v_norm ** 2))
            z_dish = (v_norm ** 2) * 0.12 * w_factor
            
            z = z_cup - z_dish
            row.append(bm.verts.new((x, y, z)))
        verts_grid.append(row)
        
    bm.verts.ensure_lookup_table()
    for i in range(segments_u):
        for j in range(segments_v):
            f = bm.faces.new((
                verts_grid[i][j],
                verts_grid[i][j+1],
                verts_grid[i+1][j+1],
                verts_grid[i+1][j]
            ))
            f.smooth = True
            
    mesh = bpy.data.meshes.new(name + "_mesh")
    bm.to_mesh(mesh)
    bm.free()
    return bpy.data.objects.new(name, mesh)

def create_sepal_mesh(name, length=1.0, width=0.4):
    bm = bmesh.new()
    segments_u = 8
    segments_v = 4
    
    verts_grid = []
    for i in range(segments_u + 1):
        u = i / segments_u
        w_factor = math.sin(u * math.pi * 0.85) if u < 0.85 else (1.0 - u) * 6.6
        w_factor = max(0.05, min(1.0, w_factor))
        
        row = []
        for j in range(segments_v + 1):
            v_norm = (j / segments_v) * 2.0 - 1.0
            x = v_norm * (width * 0.5) * w_factor
            y = u * length
            z = -math.sin(u * math.pi * 0.5) * 0.2 * length
            row.append(bm.verts.new((x, y, z)))
        verts_grid.append(row)
        
    bm.verts.ensure_lookup_table()
    for i in range(segments_u):
        for j in range(segments_v):
            f = bm.faces.new((
                verts_grid[i][j],
                verts_grid[i][j+1],
                verts_grid[i+1][j+1],
                verts_grid[i+1][j]
            ))
            f.smooth = True
            
    mesh = bpy.data.meshes.new(name + "_mesh")
    bm.to_mesh(mesh)
    bm.free()
    return bpy.data.objects.new(name, mesh)

def create_stamen_obj(name, filament_len=0.7, filament_rad=0.018, anther_size=0.065):
    bm = bmesh.new()
    
    # Filament
    seg = 8
    sides = 6
    fil_verts = []
    for i in range(seg + 1):
        t = i / seg
        z = t * filament_len
        r = filament_rad * (1.0 - t * 0.2)
        curve_x = math.sin(t * math.pi * 0.6) * 0.05
        row = []
        for j in range(sides):
            a = (j / sides) * 2.0 * math.pi
            vx = curve_x + math.cos(a) * r
            vy = math.sin(a) * r
            row.append(bm.verts.new((vx, vy, z)))
        fil_verts.append(row)
        
    bm.verts.ensure_lookup_table()
    for i in range(seg):
        for j in range(sides):
            bm.faces.new((
                fil_verts[i][j],
                fil_verts[i][(j+1)%sides],
                fil_verts[i+1][(j+1)%sides],
                fil_verts[i+1][j]
            )).smooth = True

    # Anther head (prominent brown top)
    top_x = fil_verts[-1][0].co.x
    top_z = filament_len
    
    for side_sign in [-1, 1]:
        lobe = bmesh.ops.create_uvsphere(bm, u_segments=8, v_segments=6, radius=anther_size)
        for v in lobe['verts']:
            v.co.x = v.co.x * 0.75 + side_sign * (anther_size * 0.7) + top_x
            v.co.y = v.co.y * 0.6
            v.co.z = v.co.z * 1.4 + top_z + 0.03

    for f in bm.faces:
        f.smooth = True

    mesh = bpy.data.meshes.new(name + "_mesh")
    bm.to_mesh(mesh)
    bm.free()
    return bpy.data.objects.new(name, mesh)

def create_center_base():
    bm = bmesh.new()
    
    # Receptacle disk / dome
    bmesh.ops.create_uvsphere(bm, u_segments=16, v_segments=12, radius=0.45)
    for v in bm.verts:
        v.co.z *= 0.35
        
    # Stem going downwards
    stem_len = 2.0
    stem_rad = 0.08
    stem_seg = 12
    sides = 10
    
    stem_rows = []
    for i in range(stem_seg + 1):
        t = i / stem_seg
        z = -t * stem_len
        r = stem_rad * (1.0 - t * 0.1)
        x_off = math.sin(t * math.pi * 0.4) * 0.1
        row = []
        for j in range(sides):
            a = (j / sides) * 2.0 * math.pi
            row.append(bm.verts.new((x_off + math.cos(a) * r, math.sin(a) * r, z)))
        stem_rows.append(row)
        
    bm.verts.ensure_lookup_table()
    for i in range(stem_seg):
        for j in range(sides):
            bm.faces.new((
                stem_rows[i][j],
                stem_rows[i][(j+1)%sides],
                stem_rows[i+1][(j+1)%sides],
                stem_rows[i+1][j]
            )).smooth = True

    for f in bm.faces:
        f.smooth = True

    mesh = bpy.data.meshes.new("Center_Base_mesh")
    bm.to_mesh(mesh)
    bm.free()
    return bpy.data.objects.new("Center_Base", mesh)

def apply_modifiers(obj):
    bpy.ops.object.select_all(action='DESELECT')
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    for mod in list(obj.modifiers):
        bpy.ops.object.modifier_apply(modifier=mod.name)

# ---------------------------------------------------------
# 4. Assembly
# ---------------------------------------------------------
all_objects = []

# Base Receptacle & Stem
base_obj = create_center_base()
bpy.context.collection.objects.link(base_obj)
base_obj.data.materials.append(mat_stem)
all_objects.append(base_obj)

# --- Petal Layers (Creating an open bowl cup) ---
# Format: (count, radius, z_offset, tilt_deg_from_up, length, width, cup_curl, mat)
petal_layers = [
    (8, 0.42, 0.02, 60.0, 2.0, 1.30, 0.25, mat_petal_outer),  # Outermost ring
    (7, 0.32, 0.08, 45.0, 1.85, 1.20, 0.30, mat_petal_outer), # Middle outer
    (6, 0.22, 0.12, 32.0, 1.65, 1.05, 0.35, mat_petal_inner), # Middle inner
    (5, 0.14, 0.15, 20.0, 1.40, 0.85, 0.40, mat_petal_inner), # Innermost ring
]

for layer_idx, (count, radius, z_offset, tilt_deg, length, width, cup_curl, mat) in enumerate(petal_layers):
    angle_step = (2.0 * math.pi) / count
    angle_offset = layer_idx * 0.38
    
    for i in range(count):
        angle = angle_offset + i * angle_step + random.uniform(-0.02, 0.02)
        current_tilt = tilt_deg + random.uniform(-2.0, 2.0)
        
        petal_obj = create_petal_mesh(
            f"Petal_L{layer_idx}_{i}",
            length=length * random.uniform(0.96, 1.04),
            width=width * random.uniform(0.96, 1.04),
            cup_curl=cup_curl
        )
        bpy.context.collection.objects.link(petal_obj)
        
        mod_sol = petal_obj.modifiers.new(name="Solidify", type='SOLIDIFY')
        mod_sol.thickness = 0.025
        mod_sub = petal_obj.modifiers.new(name="Subsurf", type='SUBSURF')
        mod_sub.levels = 1
        
        petal_obj.data.materials.append(mat)
        
        # Position petal radially and tilt outward
        rot_x = Matrix.Rotation(math.radians(current_tilt), 4, 'X')
        rot_z = Matrix.Rotation(angle - math.pi / 2.0, 4, 'Z')
        trans = Matrix.Translation(Vector((radius * math.cos(angle), radius * math.sin(angle), z_offset)))
        
        petal_obj.matrix_world = trans @ rot_z @ rot_x
        all_objects.append(petal_obj)

# --- Dark Green Sepals at Base ---
sepal_count = 6
sepal_radius = 0.30
for i in range(sepal_count):
    angle = i * (2.0 * math.pi / sepal_count) + 0.15
    sepal_obj = create_sepal_mesh(f"Sepal_{i}", length=1.1, width=0.45)
    bpy.context.collection.objects.link(sepal_obj)
    
    mod_sol = sepal_obj.modifiers.new(name="Solidify", type='SOLIDIFY')
    mod_sol.thickness = 0.02
    sepal_obj.data.materials.append(mat_sepal)
    
    rot_x = Matrix.Rotation(math.radians(75.0), 4, 'X')
    rot_z = Matrix.Rotation(angle - math.pi / 2.0, 4, 'Z')
    trans = Matrix.Translation(Vector((sepal_radius * math.cos(angle), sepal_radius * math.sin(angle), -0.05)))
    
    sepal_obj.matrix_world = trans @ rot_z @ rot_x
    all_objects.append(sepal_obj)

# --- Prominent Central Stamens Ring (Brown Anthers) ---
stamen_rings = [
    # (count, radius, z_base, length, tilt_out_deg)
    (18, 0.15, 0.14, 0.75, 18.0),
    (12, 0.09, 0.15, 0.80, 10.0),
    (6,  0.04, 0.16, 0.82, 4.0),
]

for ring_idx, (count, radius, z_base, length, tilt_out) in enumerate(stamen_rings):
    angle_step = (2.0 * math.pi) / count
    angle_offset = ring_idx * 0.25
    
    for i in range(count):
        angle = angle_offset + i * angle_step + random.uniform(-0.04, 0.04)
        stamen_len = length * random.uniform(0.92, 1.08)
        
        stamen_obj = create_stamen_obj(
            f"Stamen_{ring_idx}_{i}",
            filament_len=stamen_len,
            filament_rad=0.015,
            anther_size=0.065
        )
        bpy.context.collection.objects.link(stamen_obj)
        
        stamen_obj.data.materials.append(mat_anther)
        
        rot_x = Matrix.Rotation(math.radians(tilt_out + random.uniform(-2.0, 2.0)), 4, 'X')
        rot_z = Matrix.Rotation(angle - math.pi / 2.0, 4, 'Z')
        trans = Matrix.Translation(Vector((radius * math.cos(angle), radius * math.sin(angle), z_base)))
        
        stamen_obj.matrix_world = trans @ rot_z @ rot_x
        all_objects.append(stamen_obj)

# ---------------------------------------------------------
# 5. Final Join & Presentation Alignment
# ---------------------------------------------------------
for obj in list(all_objects):
    apply_modifiers(obj)

bpy.ops.object.select_all(action='DESELECT')
for obj in all_objects:
    obj.select_set(True)

bpy.context.view_layer.objects.active = all_objects[0]
bpy.ops.object.join()

final_flower = bpy.context.view_layer.objects.active
final_flower.name = "Flower_Bloom"

# Tilt the flower bloom toward the elevated perspective so the cup opening and stamens face the viewer
final_flower.rotation_euler = (math.radians(-35), math.radians(0), math.radians(15))