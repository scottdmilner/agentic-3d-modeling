import math
import random
import bpy
import bmesh
from mathutils import Vector

# --------------------------------------------------------------------
# 1. SCENE CLEANUP & PREPARATION
# --------------------------------------------------------------------
if bpy.context.object:
    bpy.ops.object.mode_set(mode='OBJECT')

bpy.ops.object.select_all(action='SELECT')
bpy.ops.object.delete(use_global=False)

bpy.context.scene.cursor.location = (0, 0, 0)

random.seed(42)

# --------------------------------------------------------------------
# 2. SKELETON BRANCH GENERATION
# --------------------------------------------------------------------
def grow_branch(start_pos, start_dir, initial_radius, length, depth, max_depth, branches):
    num_steps = random.randint(7, 12)
    step_length = length / num_steps
    
    current_pos = start_pos.copy()
    current_dir = start_dir.normalized()
    current_radius = initial_radius
    
    target_radius = initial_radius * random.uniform(0.3, 0.48)
    
    pts = [(current_pos.copy(), current_radius)]
    
    for step in range(1, num_steps + 1):
        t = step / num_steps
        r = current_radius * (1.0 - t) + target_radius * t
        
        up_bias = Vector((0.0, 0.0, random.uniform(0.04, 0.12)))
        side_noise = Vector((
            random.uniform(-0.12, 0.12),
            random.uniform(-0.12, 0.12),
            random.uniform(-0.05, 0.05)
        ))
        
        current_dir = (current_dir + up_bias + side_noise).normalized()
        current_pos += current_dir * step_length
        
        pts.append((current_pos.copy(), r))
        
        if depth < max_depth and 2 <= step <= num_steps - 2:
            if random.random() < 0.38:
                perp = Vector((-current_dir.y, current_dir.x, 0.0))
                if perp.length < 0.001:
                    perp = Vector((1.0, 0.0, 0.0))
                perp.normalize()
                
                rot_angle = math.radians(random.uniform(25, 55))
                if random.random() < 0.5:
                    rot_angle = -rot_angle
                
                side_dir = (current_dir * math.cos(rot_angle) + perp * math.sin(rot_angle) + Vector((0, 0, 0.1))).normalized()
                
                child_radius = r * random.uniform(0.7, 0.85)
                child_length = length * random.uniform(0.55, 0.8)
                
                grow_branch(current_pos.copy(), side_dir, child_radius, child_length, depth + 1, max_depth, branches)

    branches.append(pts)

branches = []

# Core central stems
num_core = 10
for i in range(num_core):
    angle = (2 * math.pi * i / num_core) + random.uniform(-0.2, 0.2)
    elevation = math.radians(random.uniform(50, 80))
    dir_vec = Vector((
        math.cos(angle) * math.cos(elevation),
        math.sin(angle) * math.cos(elevation),
        math.sin(elevation)
    ))
    start_pos = Vector((random.uniform(-0.05, 0.05), random.uniform(-0.05, 0.05), 0.02))
    grow_branch(start_pos, dir_vec, initial_radius=0.08, length=random.uniform(0.35, 0.55), depth=0, max_depth=4, branches=branches)

# Sprawling outer branches
num_outer = 22
for i in range(num_outer):
    angle = (2 * math.pi * i / num_outer) + random.uniform(-0.15, 0.15)
    elevation = math.radians(random.uniform(12, 35))
    dir_vec = Vector((
        math.cos(angle) * math.cos(elevation),
        math.sin(angle) * math.cos(elevation),
        math.sin(elevation)
    ))
    start_pos = Vector((
        math.cos(angle) * 0.06 + random.uniform(-0.03, 0.03),
        math.sin(angle) * 0.06 + random.uniform(-0.03, 0.03),
        random.uniform(0.01, 0.04)
    ))
    length = random.uniform(0.85, 1.25)
    grow_branch(start_pos, dir_vec, initial_radius=0.065, length=length, depth=0, max_depth=4, branches=branches)

# --------------------------------------------------------------------
# 3. CONVERT SKELETON TO BEVEL CURVE MESH
# --------------------------------------------------------------------
curve_data = bpy.data.curves.new('TwigCoralCurve', type='CURVE')
curve_data.dimensions = '3D'
curve_data.bevel_depth = 1.0
curve_data.bevel_resolution = 4

curve_obj = bpy.data.objects.new('TwigCoralCurveObj', curve_data)
bpy.context.collection.objects.link(curve_obj)

for b in branches:
    spline = curve_data.splines.new('POLY')
    spline.points.add(len(b) - 1)
    for i, (pt, r) in enumerate(b):
        spline.points[i].co = (pt.x, pt.y, pt.z, 1.0)
        spline.points[i].radius = r

depsgraph = bpy.context.evaluated_depsgraph_get()
coral_mesh = bpy.data.meshes.new_from_object(curve_obj.evaluated_get(depsgraph))
coral_obj = bpy.data.objects.new("TwigCoral", coral_mesh)
bpy.context.collection.objects.link(coral_obj)

bpy.data.objects.remove(curve_obj, do_unlink=True)

# --------------------------------------------------------------------
# 4. VOXEL REMESH TO MERGE INTO MANIFOLD GEOMETRY
# --------------------------------------------------------------------
remesh_mod = coral_obj.modifiers.new(name="VoxelRemesh", type='REMESH')
remesh_mod.mode = 'VOXEL'
remesh_mod.voxel_size = 0.011
remesh_mod.adaptivity = 0.0

bpy.context.view_layer.objects.active = coral_obj
coral_obj.select_set(True)

depsgraph = bpy.context.evaluated_depsgraph_get()
remeshed_data = bpy.data.meshes.new_from_object(coral_obj.evaluated_get(depsgraph))

coral_obj.modifiers.clear()
old_mesh = coral_obj.data
coral_obj.data = remeshed_data
bpy.data.meshes.remove(old_mesh)

# --------------------------------------------------------------------
# 5. BMESH DISPLACEMENT & POLYP NODULE GENERATION
# --------------------------------------------------------------------
bm = bmesh.new()
bm.from_mesh(coral_obj.data)
bm.verts.ensure_lookup_table()
bm.faces.ensure_lookup_table()

bmesh.ops.recalc_face_normals(bm, faces=bm.faces)

def organic_noise(x, y, z):
    n1 = math.sin(x * 18.0 + y * 14.0 + z * 16.0) * math.cos(y * 22.0 - z * 15.0)
    n2 = math.sin(x * 45.0 - y * 38.0 + z * 42.0) * 0.4
    n3 = math.cos(x * 90.0 + y * 105.0 + z * 85.0) * 0.2
    return (n1 + n2 + n3)

for v in bm.verts:
    co = v.co
    base_factor = min(1.0, max(0.0, (co.z - 0.01) / 0.05))
    disp = organic_noise(co.x, co.y, co.z) * 0.004 * base_factor
    v.co += v.normal * disp

bm.faces.ensure_lookup_table()
target_faces = [f for f in bm.faces if f.co.z > 0.03 and random.random() < 0.18]

for f in target_faces:
    norm = f.normal.copy()
    if norm.length < 0.1:
        continue
    
    ext1 = bmesh.ops.extrude_discrete_faces(bm, faces=[f])
    f_out = ext1.get('faces', [])
    if not f_out:
        continue
    fo = f_out[0]
    
    height = random.uniform(0.005, 0.010)
    for v in fo.verts:
        v.co += norm * height
    
    ext_inset = bmesh.ops.inset_individual(bm, faces=[fo], thickness=0.0015)
    f_inset = ext_inset.get('faces', [])
    if f_inset:
        fin = f_inset[0]
        for v in fin.verts:
            v.co -= norm * (height * 0.7)

bm.to_mesh(coral_obj.data)
bm.free()
coral_obj.data.update()

# --------------------------------------------------------------------
# 6. SMOOTHING AND FINAL SUBDIVISION
# --------------------------------------------------------------------
bpy.context.view_layer.objects.active = coral_obj
coral_obj.select_set(True)

bpy.ops.object.shade_smooth()

subsurf = coral_obj.modifiers.new(name="Subsurf", type='SUBSURF')
subsurf.levels = 1
subsurf.render_levels = 1

bpy.ops.object.modifier_apply(modifier="Subsurf")

bpy.ops.object.origin_set(type='ORIGIN_GEOMETRY', center='BOUNDS')
coral_obj.location = (0, 0, 0)
