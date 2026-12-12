import bpy
import bmesh
import math
from mathutils import Vector, Matrix
import random

random.seed(42)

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

mat_petal_inner = create_material("Petal_Inner", (0.55, 0.78, 0.98, 1.0), roughness=0.3)
mat_petal_outer = create_material("Petal_Outer", (0.38, 0.64, 0.94, 1.0), roughness=0.35)
mat_sepal = create_material("Sepal", (0.08, 0.22, 0.06, 1.0), roughness=0.5)
mat_stamen_anther = create_material("Stamen_Anther", (0.32, 0.14, 0.03, 1.0), roughness=0.4)
mat_filament = create_material("Stamen_Filament", (0.75, 0.85, 0.65, 1.0), roughness=0.4)
mat_stem = create_material("Stem", (0.12, 0.32, 0.10, 1.0), roughness=0.5)
mat_center = create_material("Center_Receptacle", (0.45, 0.65, 0.25, 1.0), roughness=0.4)

# ---------------------------------------------------------
# 3. Mesh Generators
# ---------------------------------------------------------
def create_petal_mesh(name, length=1.8, width=1.1, cup_curl=0.3, edge_ruffle=0.04):
    bm = bmesh.new()
    segments_u = 12
    segments_v = 10
    
    verts_grid = []
    for i in range(segments_u + 1):
        u = i / segments_u  # 0 to 1 along length
        
        # Envelope: teardrop / obovate petal shape
        if u < 0.15:
            w_factor = 0.2 + (u / 0.15) * 0.55
        elif u < 0.7:
            t = (u - 0.15) / 0.55
            w_factor = 0.75 + math.sin(t * math.pi * 0.5) * 0.25
        else:
            t = (u - 0.7) / 0.3
            w_factor = 1.0 - (t ** 1.5) * 0.95
            
        row = []
        for j in range(segments_v + 1):
            v_norm = (j / segments_v) * 2.0 - 1.0  # -1 to 1 across width
            
            x = v_norm * (width * 0.5) * w_factor
            y = u * length
            
            # Curvature forming a cup
            z_cup = (math.sin(u * math.pi * 0.7) * cup_curl) * (1.0 - 0.5 * (v_norm ** 2))
            z_dish = (v_norm ** 2) * 0.15 * w_factor
            z_wave = math.sin(v_norm * math.pi * 2.0 + u * 4.0) * edge_ruffle * (abs(v_norm) ** 1.5)
            
            z = z_cup - z_dish + z_wave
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
        w_factor = math.sin(u * math.pi) if u < 0.8 else (1.0 - u) * 5.0
        w_factor = max(0.05, min(1.0, w_factor))
        
        row = []
        for j in range(segments_v + 1):
            v_norm = (j / segments_v) * 2.0 - 1.0
            x = v_norm * (width * 0.5) * w_factor
            y = u * length
            z = -math.sin(u * math.pi * 0.5) * 0.15 * length + (1.0 - abs(v_norm)) * 0.03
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

def create_stamen_single(name, filament_len=0.55, filament_rad=0.015, anther_size=0.05):
    bm = bmesh.new()
    
    # Filament (stem of stamen)
    seg = 8
    sides = 6
    fil_verts = []
    for i in range(seg + 1):
        t = i / seg
        z = t * filament_len
        r = filament_rad * (1.0 - t * 0.25)
        curve_x = math.sin(t * math.pi * 0.8) * 0.04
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

    # Anther head (two lobes at top)
    top_pos = Vector((fil_verts[-1][0].co.x, 0, filament_len))
    
    for side_sign in [-1, 1]:
        lobe = bmesh.ops.create_uvsphere(bm, u_segments=8, v_segments=6, radius=anther_size)
        for v in lobe['verts']:
            v.co.x = v.co.x * 0.7 + side_sign * (anther_size * 0.65) + top_pos.x
            v.co.y = v.co.y * 0.6
            v.co.z = v.co.z * 1.3 + top_pos.z + 0.02

    for f in bm.faces:
        f.smooth = True

    mesh = bpy.data.meshes.new(name + "_mesh")
    bm.to_mesh(mesh)
    bm.free()
    return bpy.data.objects.new(name, mesh)

def create_flower_base():
    bm = bmesh.new()
    
    # Receptacle center dome
    bmesh.ops.create_uvsphere(bm, u_segments=16, v_segments=12, radius=0.35)
    for v in bm.verts:
        v.co.z *= 0.4
        
    # Stem going down
    stem_len = 2.2
    stem_rad = 0.07
    stem_seg = 16
    sides = 10
    
    stem_rows = []
    for i in range(stem_seg + 1):
        t = i / stem_seg
        z = -t * stem_len
        r = stem_rad * (1.0 - t * 0.1)
        x_off = math.sin(t * math.pi * 0.5) * 0.15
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

    mesh = bpy.data.meshes.new("Stem_Receptacle_mesh")
    bm.to_mesh(mesh)
    bm.free()
    return bpy.data.objects.new("Stem_Receptacle", mesh)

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

# --- Receptacle & Stem ---
receptacle_obj = create_flower_base()
bpy.context.collection.objects.link(receptacle_obj)
receptacle_obj.data.materials.append(mat_stem)
all_objects.append(receptacle_obj)

# --- Petal Layers (Creating an Open Cup / Bowl Shape) ---
# Outer layers tilt more horizontally; inner layers tilt upward but remain OPEN to show center
petal_layers = [
    # (count, radius, z_offset, tilt_deg, length, width, cup_curl, mat)
    (8, 0.45, 0.05, 55.0, 1.9, 1.25, 0.30, mat_petal_outer),   # Outermost wide petals
    (7, 0.35, 0.10, 42.0, 1.75, 1.15, 0.35, mat_petal_outer),  # Middle-outer
    (6, 0.25, 0.14, 30.0, 1.55, 1.00, 0.40, mat_petal_inner),  # Middle-inner
    (5, 0.16, 0.16, 18.0, 1.30, 0.85, 0.45, mat_petal_inner),  # Innermost cup ring (open bowl)
]

for layer_idx, (count, radius, z_offset, tilt_deg, length, width, cup_curl, mat) in enumerate(petal_layers):
    angle_step = (2.0 * math.pi) / count
    angle_offset = layer_idx * 0.42
    
    for i in range(count):
        angle = angle_offset + i * angle_step + random.uniform(-0.03, 0.03)
        current_tilt = tilt_deg + random.uniform(-2.0, 2.0)
        
        petal_obj = create_petal_mesh(
            f"Petal_L{layer_idx}_{i}",
            length=length * random.uniform(0.95, 1.05),
            width=width * random.uniform(0.95, 1.05),
            cup_curl=cup_curl
        )
        bpy.context.collection.objects.link(petal_obj)
        
        mod_sol = petal_obj.modifiers.new(name="Solidify", type='SOLIDIFY')
        mod_sol.thickness = 0.02
        mod_sub = petal_obj.modifiers.new(name="Subsurf", type='SUBSURF')
        mod_sub.levels = 1
        
        petal_obj.data.materials.append(mat)
        
        # Orient petal outwards and upwards
        rot_x = Matrix.Rotation(math.radians(current_tilt), 4, 'X')
        rot_z = Matrix.Rotation(angle - math.pi / 2.0, 4, 'Z')
        trans = Matrix.Translation(Vector((radius * math.cos(angle), radius * math.sin(angle), z_offset)))
        
        petal_obj.matrix_world = trans @ rot_z @ rot_x
        all_objects.append(petal_obj)

# --- Sepals (Dark green leaves at base) ---
sepal_count = 6
sepal_radius = 0.32
for i in range(sepal_count):
    angle = i * (2.0 * math.pi / sepal_count) + 0.2
    sepal_obj = create_sepal_mesh(f"Sepal_{i}", length=1.1, width=0.45)
    bpy.context.collection.objects.link(sepal_obj)
    
    mod_sol = sepal_obj.modifiers.new(name="Solidify", type='SOLIDIFY')
    mod_sol.thickness = 0.02
    sepal_obj.data.materials.append(mat_sepal)
    
    rot_x = Matrix.Rotation(math.radians(70.0), 4, 'X')
    rot_z = Matrix.Rotation(angle - math.pi / 2.0, 4, 'Z')
    trans = Matrix.Translation(Vector((sepal_radius * math.cos(angle), sepal_radius * math.sin(angle), -0.05)))
    
    sepal_obj.matrix_world = trans @ rot_z @ rot_x
    all_objects.append(sepal_obj)

# --- Brown Stamens Ring (Exposed at center bowl) ---
stamen_rings = [
    (14, 0.12, 0.16, 0.48, 12.0),
    (10, 0.07, 0.17, 0.52, 6.0),
]

for ring_idx, (count, radius, z_base, length, tilt_out) in enumerate(stamen_rings):
    angle_step = (2.0 * math.pi) / count
    angle_offset = ring_idx * 0.3
    
    for i in range(count):
        angle = angle_offset + i * angle_step + random.uniform(-0.05, 0.05)
        stamen_len = length * random.uniform(0.9, 1.1)
        
        stamen_obj = create_stamen_single(
            f"Stamen_{ring_idx}_{i}",
            filament_len=stamen_len,
            filament_rad=0.012,
            anther_size=0.045
        )
        bpy.context.collection.objects.link(stamen_obj)
        
        # Apply stamen materials: assign brown to anther portion
        stamen_obj.data.materials.append(mat_stamen_anther)
        
        rot_x = Matrix.Rotation(math.radians(tilt_out + random.uniform(-3.0, 3.0)), 4, 'X')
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

# Slight natural tilt for elevated 3/4 camera view showing the open bowl and stamens
final_flower.rotation_euler = (math.radians(25), math.radians(10), math.radians(-15))