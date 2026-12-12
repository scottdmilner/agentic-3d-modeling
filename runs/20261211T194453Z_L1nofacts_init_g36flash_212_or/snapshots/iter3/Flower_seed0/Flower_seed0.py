import bpy
import bmesh
import math
from mathutils import Vector, Matrix
import random

# Set random seed for consistent procedural generation
random.seed(42)

# ---------------------------------------------------------
# 1. Clear Default Scene
# ---------------------------------------------------------
if bpy.context.active_object and bpy.context.active_object.mode != 'OBJECT':
    bpy.ops.object.mode_set(mode='OBJECT')

bpy.ops.object.select_all(action='SELECT')
bpy.ops.object.delete(confirm=False)

# ---------------------------------------------------------
# 2. Materials Definition
# ---------------------------------------------------------
def create_material(name, color_rgba, roughness=0.4):
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs["Base Color"].default_value = color_rgba
        bsdf.inputs["Roughness"].default_value = roughness
    return mat

mat_petal_inner = create_material("Petal_Inner_Mat", (0.55, 0.78, 0.98, 1.0), roughness=0.32)
mat_petal_outer = create_material("Petal_Outer_Mat", (0.32, 0.58, 0.92, 1.0), roughness=0.38)
mat_sepal = create_material("Sepal_Mat", (0.06, 0.22, 0.07, 1.0), roughness=0.50)
mat_stamen_anther = create_material("Stamen_Anther_Mat", (0.28, 0.12, 0.03, 1.0), roughness=0.55)
mat_filament = create_material("Filament_Mat", (0.85, 0.82, 0.65, 1.0), roughness=0.40)
mat_stem = create_material("Stem_Mat", (0.18, 0.42, 0.12, 1.0), roughness=0.45)
mat_pistil = create_material("Pistil_Mat", (0.35, 0.58, 0.20, 1.0), roughness=0.40)

# ---------------------------------------------------------
# 3. Procedural Mesh Generators
# ---------------------------------------------------------
def create_petal_mesh(name, length=1.8, width=0.85, cup_depth=0.35, dish_depth=0.22, wave_amp=0.04, segments_u=16, segments_v=10):
    bm = bmesh.new()
    verts_grid = []
    
    for i in range(segments_u + 1):
        u = i / segments_u
        
        # Base narrowing so petal attaches cleanly without blocking center receptacle
        if u < 0.20:
            w_factor = 0.08 + (u / 0.20) * 0.52
        elif u < 0.65:
            t = (u - 0.20) / 0.45
            w_factor = 0.60 + math.sin(t * math.pi * 0.5) * 0.40
        else:
            t = (u - 0.65) / 0.35
            w_factor = 1.0 - (math.sin(t * math.pi * 0.5) ** 1.8) * 0.96

        row = []
        for j in range(segments_v + 1):
            v_norm = (j / segments_v) * 2.0 - 1.0
            
            x = v_norm * (width * 0.5) * w_factor
            y = u * length
            
            # Curvature: longitudinal cup + transverse dish + edge ruffles
            z_cup = math.sin(u * math.pi * 0.5) * cup_depth * u
            z_dish = (v_norm ** 2) * dish_depth * w_factor
            z_wave = math.sin(v_norm * 5.0 + u * 8.0) * wave_amp * (abs(v_norm) ** 1.2) * u
            
            z = z_cup + z_dish + z_wave
            
            v = bm.verts.new((x, y, z))
            row.append(v)
        verts_grid.append(row)
        
    bm.verts.ensure_lookup_table()
    
    for i in range(segments_u):
        for j in range(segments_v):
            v1 = verts_grid[i][j]
            v2 = verts_grid[i][j+1]
            v3 = verts_grid[i+1][j+1]
            v4 = verts_grid[i+1][j]
            face = bm.faces.new((v1, v2, v3, v4))
            face.smooth = True
            
    mesh = bpy.data.meshes.new(name + "_mesh")
    bm.to_mesh(mesh)
    bm.free()
    
    return bpy.data.objects.new(name, mesh)

def create_sepal_mesh(name, length=1.1, width=0.45, segments_u=10, segments_v=6):
    bm = bmesh.new()
    verts_grid = []
    
    for i in range(segments_u + 1):
        u = i / segments_u
        if u < 0.3:
            w_factor = 0.35 + (u / 0.3) * 0.65
        else:
            w_factor = 1.0 - ((u - 0.3) / 0.7) ** 1.3
            
        row = []
        for j in range(segments_v + 1):
            v_norm = (j / segments_v) * 2.0 - 1.0
            x = v_norm * (width * 0.5) * w_factor
            y = u * length
            z_curve = -math.sin(u * math.pi * 0.5) * 0.15 * length
            z_ridge = (1.0 - abs(v_norm)) * 0.04 * w_factor
            z = z_curve + z_ridge
            
            v = bm.verts.new((x, y, z))
            row.append(v)
        verts_grid.append(row)
        
    bm.verts.ensure_lookup_table()
    
    for i in range(segments_u):
        for j in range(segments_v):
            f = bm.faces.new((verts_grid[i][j], verts_grid[i][j+1], verts_grid[i+1][j+1], verts_grid[i+1][j]))
            f.smooth = True
            
    mesh = bpy.data.meshes.new(name + "_mesh")
    bm.to_mesh(mesh)
    bm.free()
    
    return bpy.data.objects.new(name, mesh)

def create_filament_mesh(name, length=0.5, curve_amount=0.04, radius=0.011):
    bm = bmesh.new()
    segments = 10
    ring_sides = 8
    
    verts_rings = []
    for i in range(segments + 1):
        t = i / segments
        z = t * length
        r = radius * (1.0 - t * 0.25)
        x_off = math.sin(t * math.pi) * curve_amount
        
        ring = []
        for j in range(ring_sides):
            angle = (j / ring_sides) * 2.0 * math.pi
            vx = x_off + math.cos(angle) * r
            vy = math.sin(angle) * r
            vz = z
            ring.append(bm.verts.new((vx, vy, vz)))
        verts_rings.append(ring)
        
    bm.verts.ensure_lookup_table()
    for i in range(segments):
        for j in range(ring_sides):
            f = bm.faces.new((verts_rings[i][j], verts_rings[i][(j + 1) % ring_sides],
                              verts_rings[i + 1][(j + 1) % ring_sides], verts_rings[i + 1][j]))
            f.smooth = True
            
    mesh = bpy.data.meshes.new(name + "_mesh")
    bm.to_mesh(mesh)
    bm.free()
    
    return bpy.data.objects.new(name, mesh)

def create_anther_mesh(name):
    bm = bmesh.new()
    # Distinct two-lobed heart/kidney shaped anther head
    res1 = bmesh.ops.create_uvsphere(bm, u_segments=10, v_segments=8, radius=0.026)
    for v in res1['verts']:
        v.co.x -= 0.016
        v.co.z *= 1.60
        v.co.y *= 0.70
        
    res2 = bmesh.ops.create_uvsphere(bm, u_segments=10, v_segments=8, radius=0.026)
    for v in res2['verts']:
        v.co.x += 0.016
        v.co.z *= 1.60
        v.co.y *= 0.70

    for f in bm.faces:
        f.smooth = True

    mesh = bpy.data.meshes.new(name + "_mesh")
    bm.to_mesh(mesh)
    bm.free()
    
    return bpy.data.objects.new(name, mesh)

def create_pistil_mesh(name):
    bm = bmesh.new()
    segments = 10
    ring_sides = 8
    length = 0.55
    radius = 0.026
    
    verts_rings = []
    for i in range(segments + 1):
        t = i / segments
        z = t * length
        r = radius * (1.0 - t * 0.2)
        row = []
        for j in range(ring_sides):
            ang = (j / ring_sides) * 2.0 * math.pi
            v = bm.verts.new((math.cos(ang) * r, math.sin(ang) * r, z))
            row.append(v)
        verts_rings.append(row)
        
    bm.verts.ensure_lookup_table()
    for i in range(segments):
        for j in range(ring_sides):
            f = bm.faces.new((verts_rings[i][j], verts_rings[i][(j+1)%ring_sides],
                              verts_rings[i+1][(j+1)%ring_sides], verts_rings[i+1][j]))
            f.smooth = True
            
    top_z = length
    num_lobes = 3
    for k in range(num_lobes):
        lobe_angle = (k / num_lobes) * 2.0 * math.pi
        lobe_dir = Vector((math.cos(lobe_angle), math.sin(lobe_angle), 0.5)).normalized()
        center_pos = Vector((0, 0, top_z)) + lobe_dir * 0.035
        
        sphere_res = bmesh.ops.create_uvsphere(bm, u_segments=8, v_segments=6, radius=0.032)
        for v in sphere_res['verts']:
            v.co = center_pos + v.co * Vector((1.2, 1.2, 0.7))

    for f in bm.faces:
        f.smooth = True

    mesh = bpy.data.meshes.new(name + "_mesh")
    bm.to_mesh(mesh)
    bm.free()
    
    return bpy.data.objects.new(name, mesh)

def create_stem_and_receptacle_mesh(name):
    bm = bmesh.new()
    
    # Broadened central receptacle bed that forms the floor of the flower cup
    res_dome = bmesh.ops.create_uvsphere(bm, u_segments=20, v_segments=12, radius=0.32)
    for v in res_dome['verts']:
        if v.co.z < 0:
            v.co.z *= 0.5
        else:
            v.co.z *= 0.28
        v.co.z += 0.05
        
    stem_segments = 20
    ring_sides = 12
    stem_length = 2.2
    stem_radius = 0.085
    
    verts_rings = []
    for i in range(stem_segments + 1):
        t = i / stem_segments
        z = -t * stem_length
        x_off = math.sin(t * math.pi * 0.8) * 0.20
        y_off = -math.cos(t * math.pi * 0.5) * 0.10 + 0.10
        r = stem_radius * (1.0 - t * 0.15)
        
        row = []
        for j in range(ring_sides):
            ang = (j / ring_sides) * 2.0 * math.pi
            vx = x_off + math.cos(ang) * r
            vy = y_off + math.sin(ang) * r
            vz = z
            v = bm.verts.new((vx, vy, vz))
            row.append(v)
        verts_rings.append(row)
        
    bm.verts.ensure_lookup_table()
    for i in range(stem_segments):
        for j in range(ring_sides):
            f = bm.faces.new((verts_rings[i][j], verts_rings[i][(j+1)%ring_sides],
                              verts_rings[i+1][(j+1)%ring_sides], verts_rings[i+1][j]))
            f.smooth = True
            
    for f in bm.faces:
        f.smooth = True
        
    mesh = bpy.data.meshes.new(name + "_mesh")
    bm.to_mesh(mesh)
    bm.free()
    
    return bpy.data.objects.new(name, mesh)

def apply_all_modifiers(obj):
    bpy.ops.object.select_all(action='DESELECT')
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    for mod in list(obj.modifiers):
        bpy.ops.object.modifier_apply(modifier=mod.name)

# ---------------------------------------------------------
# 4. Object Assembly Construction
# ---------------------------------------------------------
all_created_objects = []

# --- Petals Assembly (4 Concentric Layers forming an open receptacle cup) ---
# Radii start wider (0.26) so the central stamen bed is completely open and visible
layer_params = [
    # (count, radius, z_offset, tilt_deg, length, width, cup_depth, dish_depth, wave_amp, material)
    (6,  0.26, 0.12, 50.0, 1.45, 0.78, 0.35, 0.20, 0.03, mat_petal_inner),
    (7,  0.36, 0.09, 38.0, 1.65, 0.88, 0.30, 0.22, 0.04, mat_petal_inner),
    (8,  0.48, 0.06, 26.0, 1.85, 0.98, 0.25, 0.25, 0.05, mat_petal_outer),
    (9,  0.60, 0.03, 14.0, 2.05, 1.08, 0.20, 0.28, 0.06, mat_petal_outer),
]

for layer_idx, (count, radius, height_z, tilt_deg, length, width, cup_depth, dish_depth, wave_amp, mat) in enumerate(layer_params):
    angle_step = (2.0 * math.pi) / count
    angle_offset = (layer_idx * 0.4) * angle_step
    
    for i in range(count):
        angle = angle_offset + i * angle_step + random.uniform(-0.04, 0.04)
        current_tilt = tilt_deg + random.uniform(-2.0, 2.0)
        
        petal_obj = create_petal_mesh(
            f"Petal_L{layer_idx}_{i}",
            length * random.uniform(0.96, 1.04),
            width * random.uniform(0.96, 1.04),
            cup_depth, dish_depth, wave_amp
        )
        bpy.context.collection.objects.link(petal_obj)
        
        mod_solid = petal_obj.modifiers.new(name="Solidify", type='SOLIDIFY')
        mod_solid.thickness = 0.022
        mod_solid.offset = 0.0
        
        mod_sub = petal_obj.modifiers.new(name="Subsurf", type='SUBSURF')
        mod_sub.levels = 1
        
        petal_obj.data.materials.append(mat)
        
        rot_x = Matrix.Rotation(math.radians(current_tilt), 4, 'X')
        rot_z = Matrix.Rotation(angle, 4, 'Z')
        rot_y = Matrix.Rotation(random.uniform(-0.05, 0.05), 4, 'Y')
        trans = Matrix.Translation(Vector((radius * math.cos(angle), radius * math.sin(angle), height_z)))
        
        petal_obj.matrix_world = trans @ rot_z @ rot_x @ rot_y
        all_created_objects.append(petal_obj)

# --- Sepals Ring (Base of Flower) ---
sepal_count = 6
sepal_radius = 0.38
sepal_height_z = 0.02
sepal_tilt = -22.0

for i in range(sepal_count):
    angle = i * (2.0 * math.pi / sepal_count) + 0.26 + random.uniform(-0.04, 0.04)
    sepal_obj = create_sepal_mesh(f"Sepal_{i}", length=1.1, width=0.45)
    bpy.context.collection.objects.link(sepal_obj)
    
    mod_solid = sepal_obj.modifiers.new(name="Solidify", type='SOLIDIFY')
    mod_solid.thickness = 0.025
    mod_sub = sepal_obj.modifiers.new(name="Subsurf", type='SUBSURF')
    mod_sub.levels = 1
    
    sepal_obj.data.materials.append(mat_sepal)
    
    rot_x = Matrix.Rotation(math.radians(sepal_tilt), 4, 'X')
    rot_z = Matrix.Rotation(angle, 4, 'Z')
    trans = Matrix.Translation(Vector((sepal_radius * math.cos(angle), sepal_radius * math.sin(angle), sepal_height_z)))
    
    sepal_obj.matrix_world = trans @ rot_z @ rot_x
    all_created_objects.append(sepal_obj)

# --- Visible Central Stamens Cluster ---
# Nested rings sitting inside the central cup (radius 0.04 to 0.20)
stamen_rings = [
    # (count, radius, z_base, length, tilt_out)
    (8,  0.05, 0.10, 0.45,  8.0),
    (12, 0.10, 0.10, 0.48, 16.0),
    (16, 0.15, 0.10, 0.52, 24.0),
    (20, 0.20, 0.10, 0.55, 32.0),
]

for ring_idx, (count, radius, z_base, length, tilt_out) in enumerate(stamen_rings):
    angle_step = (2.0 * math.pi) / count
    angle_offset = ring_idx * 0.35
    
    for i in range(count):
        angle = angle_offset + i * angle_step + random.uniform(-0.05, 0.05)
        stamen_length = length * random.uniform(0.92, 1.08)
        
        fil_obj = create_filament_mesh(f"Filament_{ring_idx}_{i}", length=stamen_length, curve_amount=0.04, radius=0.011)
        bpy.context.collection.objects.link(fil_obj)
        fil_obj.data.materials.append(mat_filament)
        
        anth_obj = create_anther_mesh(f"Anther_{ring_idx}_{i}")
        bpy.context.collection.objects.link(anth_obj)
        anth_obj.data.materials.append(mat_stamen_anther)
        anth_obj.matrix_world = Matrix.Translation(Vector((0, 0, stamen_length))) @ Matrix.Rotation(random.uniform(-0.4, 0.4), 4, 'Z')
        
        apply_all_modifiers(fil_obj)
        apply_all_modifiers(anth_obj)
        
        bpy.ops.object.select_all(action='DESELECT')
        fil_obj.select_set(True)
        anth_obj.select_set(True)
        bpy.context.view_layer.objects.active = fil_obj
        bpy.ops.object.join()
        stamen_obj = fil_obj
        
        rot_x = Matrix.Rotation(math.radians(tilt_out + random.uniform(-2.5, 2.5)), 4, 'X')
        rot_z = Matrix.Rotation(angle, 4, 'Z')
        trans = Matrix.Translation(Vector((radius * math.cos(angle), radius * math.sin(angle), z_base)))
        
        stamen_obj.matrix_world = trans @ rot_z @ rot_x
        all_created_objects.append(stamen_obj)

# --- Central Pistil & Stem/Receptacle ---
pistil_obj = create_pistil_mesh("Central_Pistil")
bpy.context.collection.objects.link(pistil_obj)
pistil_obj.data.materials.append(mat_pistil)
pistil_obj.matrix_world = Matrix.Translation(Vector((0, 0, 0.10)))
all_created_objects.append(pistil_obj)

stem_obj = create_stem_and_receptacle_mesh("Stem_Receptacle")
bpy.context.collection.objects.link(stem_obj)
stem_obj.data.materials.append(mat_stem)
all_created_objects.append(stem_obj)

# ---------------------------------------------------------
# 5. Final Assembly & Presentation Angle
# ---------------------------------------------------------
for obj in list(all_created_objects):
    apply_all_modifiers(obj)

bpy.ops.object.select_all(action='DESELECT')
for obj in all_created_objects:
    obj.select_set(True)

bpy.context.view_layer.objects.active = all_created_objects[0]
bpy.ops.object.join()

final_bloom = bpy.context.view_layer.objects.active
final_bloom.name = "Flower_Bloom"

# Orient bloom for clear viewing into the stamen-filled central cup from elevated 3/4 angle
final_bloom.rotation_euler = (math.radians(30), math.radians(-10), math.radians(25))
