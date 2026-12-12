import math
import random
import numpy as np
import bpy
import bmesh
from mathutils import Vector, Matrix, Quaternion

# --------------------------------------------------------------------
# 1. SCENE CLEANUP
# --------------------------------------------------------------------
if bpy.context.object and bpy.context.object.mode != 'OBJECT':
    bpy.ops.object.mode_set(mode='OBJECT')

bpy.ops.object.select_all(action='SELECT')
bpy.ops.object.delete(use_global=False)

bpy.context.scene.cursor.location = (0, 0, 0)
random.seed(42)
np.random.seed(42)

# --------------------------------------------------------------------
# 2. SKELETON BRANCH GENERATION
# --------------------------------------------------------------------
branches = []

def add_branch(start_pos, direction, length, radius, depth):
    steps = random.randint(7, 11)
    step_len = length / steps
    curr_pos = start_pos.copy()
    curr_dir = direction.normalized()
    
    pts = [(curr_pos.copy(), radius)]
    
    for i in range(1, steps + 1):
        t = i / steps
        r = radius * (1.0 - 0.65 * t)
        
        # Organic wiggle direction
        wiggle = Vector((
            random.uniform(-0.25, 0.25),
            random.uniform(-0.25, 0.25),
            random.uniform(-0.05, 0.18)
        ))
        curr_dir = (curr_dir + wiggle * 0.25).normalized()
        curr_pos += curr_dir * step_len
        pts.append((curr_pos.copy(), r))
        
        # Sub-branching
        if depth < 2 and 2 <= i <= steps - 2:
            if random.random() < 0.38:
                side_angle = random.uniform(0.5, 1.0)
                rot_axis = Vector((
                    random.uniform(-1.0, 1.0),
                    random.uniform(-1.0, 1.0),
                    random.uniform(-0.2, 0.5)
                ))
                if rot_axis.length < 0.001:
                    rot_axis = Vector((1, 0, 0))
                rot_axis.normalize()
                
                q = Quaternion(rot_axis, side_angle)
                side_dir = (q @ curr_dir + Vector((0, 0, 0.08))).normalized()
                
                sub_length = length * random.uniform(0.55, 0.75)
                sub_radius = r * 0.75
                add_branch(curr_pos.copy(), side_dir, sub_length, sub_radius, depth + 1)
                
    branches.append(pts)

# Core central upright stems
num_center = 10
for i in range(num_center):
    an = random.uniform(0, 2 * math.pi)
    rad = random.uniform(0, 0.04)
    st = Vector((math.cos(an) * rad, math.sin(an) * rad, 0.01))
    elevation = random.uniform(1.1, 1.4)
    dir_v = Vector((
        math.cos(an) * math.cos(elevation),
        math.sin(an) * math.cos(elevation),
        math.sin(elevation)
    ))
    add_branch(st, dir_v, random.uniform(0.2, 0.32), 0.018, 0)

# Sprawling low outer branches radiating outwards
num_outer = 26
for i in range(num_outer):
    an = (2 * math.pi * i / num_outer) + random.uniform(-0.12, 0.12)
    st = Vector((math.cos(an) * 0.035, math.sin(an) * 0.035, 0.01))
    elevation = random.uniform(0.18, 0.45)
    dir_v = Vector((
        math.cos(an) * math.cos(elevation),
        math.sin(an) * math.cos(elevation),
        math.sin(elevation)
    ))
    add_branch(st, dir_v, random.uniform(0.28, 0.46), 0.016, 0)

# --------------------------------------------------------------------
# 3. BUILD BEVEL CURVE MESH
# --------------------------------------------------------------------
curve_data = bpy.data.curves.new('TwigCoralCurve', type='CURVE')
curve_data.dimensions = '3D'
curve_data.bevel_depth = 1.0
curve_data.bevel_resolution = 4

for b in branches:
    spline = curve_data.splines.new('POLY')
    spline.points.add(len(b) - 1)
    for i, (pt, r) in enumerate(b):
        spline.points[i].co = (pt.x, pt.y, pt.z, 1.0)
        spline.points[i].radius = r

curve_obj = bpy.data.objects.new('TwigCoralCurveObj', curve_data)
bpy.context.collection.objects.link(curve_obj)

dg = bpy.context.evaluated_depsgraph_get()
coral_mesh = bpy.data.meshes.new_from_object(curve_obj.evaluated_get(dg))
coral_obj = bpy.data.objects.new("TwigCoral", coral_mesh)
bpy.context.collection.objects.link(coral_obj)
bpy.data.objects.remove(curve_obj, do_unlink=True)

# --------------------------------------------------------------------
# 4. ADD POLYP BUMPS & NODULES
# --------------------------------------------------------------------
polyp_positions = []
for b in branches:
    for i in range(1, len(b)):
        p1, r1 = b[i - 1]
        p2, r2 = b[i]
        branch_vec = p2 - p1
        seg_len = branch_vec.length
        if seg_len < 1e-5:
            continue
        axis = branch_vec / seg_len
        
        perp = axis.cross(Vector((0, 0, 1)))
        if perp.length < 0.01:
            perp = axis.cross(Vector((1, 0, 0)))
        perp.normalize()
        
        n_nodules = random.randint(1, 3)
        for _ in range(n_nodules):
            t = random.uniform(0.1, 0.9)
            pos = p1.lerp(p2, t)
            r = r1 * (1.0 - t) + r2 * t
            ang = random.uniform(0, 2 * math.pi)
            q = Quaternion(axis, ang)
            offset_dir = q @ perp
            nodule_pos = pos + offset_dir * (r * 0.85)
            nodule_radius = random.uniform(0.0025, 0.0055)
            polyp_positions.append((nodule_pos, nodule_radius))

bm = bmesh.new()
bm.from_mesh(coral_obj.data)

for pos, rad in polyp_positions:
    mat = Matrix.Translation(pos)
    bmesh.ops.create_icosphere(bm, subdivisions=1, radius=rad, matrix=mat)

bm.to_mesh(coral_obj.data)
bm.free()

# --------------------------------------------------------------------
# 5. VOXEL REMESH TO FUSE GEOMETRY SEAMLESSLY
# --------------------------------------------------------------------
bpy.context.view_layer.objects.active = coral_obj
coral_obj.select_set(True)

remesh_mod = coral_obj.modifiers.new(name="VoxelRemesh", type='REMESH')
remesh_mod.mode = 'VOXEL'
remesh_mod.voxel_size = 0.005
remesh_mod.adaptivity = 0.0

dg = bpy.context.evaluated_depsgraph_get()
remeshed_data = bpy.data.meshes.new_from_object(coral_obj.evaluated_get(dg))

coral_obj.modifiers.clear()
old_mesh = coral_obj.data
coral_obj.data = remeshed_data
bpy.data.meshes.remove(old_mesh)

# --------------------------------------------------------------------
# 6. ENCRUSTED TEXTURE DISPLACEMENT (VECTORISED NUMPY)
# --------------------------------------------------------------------
bm = bmesh.new()
bm.from_mesh(coral_obj.data)
bm.verts.ensure_lookup_table()
bm.faces.ensure_lookup_table()
bmesh.ops.recalc_face_normals(bm, faces=bm.faces)

num_verts = len(bm.verts)
coords = np.empty((num_verts, 3), dtype=np.float32)
normals = np.empty((num_verts, 3), dtype=np.float32)

for i, v in enumerate(bm.verts):
    coords[i] = v.co
    normals[i] = v.normal

x, y, z = coords[:, 0], coords[:, 1], coords[:, 2]

# Multi-layered fast procedural noise
n1 = np.sin(x * 65.0 + y * 55.0) * np.cos(z * 60.0)
n2 = np.sin(x * 150.0 - z * 140.0) * 0.35
n3 = np.cos(y * 220.0 + x * 200.0) * 0.18
disp = (n1 + n2 + n3) * 0.0016

# Fade displacement near bottom ground connection
base_factor = np.clip((z - 0.002) / 0.03, 0.1, 1.0)
disp *= base_factor

new_coords = coords + normals * disp[:, np.newaxis]

for i, v in enumerate(bm.verts):
    v.co = new_coords[i].tolist()

bm.to_mesh(coral_obj.data)
bm.free()
coral_obj.data.update()

# --------------------------------------------------------------------
# 7. SMOOTHING AND SUBDIVISION
# --------------------------------------------------------------------
bpy.context.view_layer.objects.active = coral_obj
coral_obj.select_set(True)
bpy.ops.object.shade_smooth()

subsurf = coral_obj.modifiers.new(name="Subsurf", type='SUBSURF')
subsurf.levels = 1
subsurf.render_levels = 1

# --------------------------------------------------------------------
# 8. POSITIONING & ALIGNMENT
# --------------------------------------------------------------------
bpy.ops.object.origin_set(type='ORIGIN_GEOMETRY', center='BOUNDS')
min_z = min(v.co.z for v in coral_obj.data.vertices)
coral_obj.location = (0, 0, -min_z)