import bpy
import bmesh
import mathutils
from mathutils import Vector, Matrix
import math
import random

# Clear existing objects and reset cursor
bpy.ops.wm.read_factory_settings(use_empty=True)
if bpy.context.scene:
    bpy.context.scene.cursor.location = (0, 0, 0)

random.seed(42)

# --- Tree Coral Generation Parameters ---
branch_splines = []
corallite_locations = []  # list of (pos, normal, radius)

def generate_branch_points(start_pos, dir_vec, length, r_start, r_end, n_steps=4):
    dir_vec = dir_vec.normalized()
    up = Vector((0, 0, 1)) if abs(dir_vec.z) < 0.9 else Vector((1, 0, 0))
    side = dir_vec.cross(up).normalized()
    up_ortho = side.cross(dir_vec).normalized()
    
    pts = []
    wobble_freq = random.uniform(2.5, 4.5)
    wobble_amp = length * random.uniform(0.06, 0.12)
    phase_x = random.uniform(0, math.tau)
    phase_y = random.uniform(0, math.tau)

    for i in range(n_steps + 1):
        t = i / n_steps
        pos = start_pos + dir_vec * (length * t)
        wobble_factor = math.sin(t * math.pi)
        offset = side * (math.sin(t * wobble_freq + phase_x) * wobble_amp * wobble_factor) + \
                 up_ortho * (math.cos(t * wobble_freq + phase_y) * wobble_amp * wobble_factor)
        pos += offset
        
        rad = r_start * (1.0 - t) + r_end * t
        pts.append((pos, rad))
        
    return pts

def grow_coral_tree(start_pos, dir_vec, length, r_start, r_end, depth):
    pts = generate_branch_points(start_pos, dir_vec, length, r_start, r_end, n_steps=4)
    branch_splines.append(pts)
    
    # Generate corallite calyx sampling sites along branches
    num_corallites = int(length * 18)
    for _ in range(num_corallites):
        t = random.uniform(0.1, 0.9)
        idx = int(t * (len(pts) - 1))
        p1, r1 = pts[idx]
        p2, r2 = pts[min(idx + 1, len(pts) - 1)]
        local_t = (t * (len(pts) - 1)) - idx
        c_pos = p1.lerp(p2, local_t)
        c_rad = r1 * (1.0 - local_t) + r2 * local_t
        
        tangent = (p2 - p1).normalized() if (p2 - p1).length > 1e-4 else dir_vec
        up = Vector((0, 0, 1)) if abs(tangent.z) < 0.9 else Vector((1, 0, 0))
        radial1 = tangent.cross(up).normalized()
        radial2 = radial1.cross(tangent).normalized()
        
        angle = random.uniform(0, math.tau)
        surf_normal = radial1 * math.cos(angle) + radial2 * math.sin(angle)
        surf_pos = c_pos + surf_normal * c_rad
        
        corallite_locations.append((surf_pos, surf_normal, c_rad * 0.28))

    if depth >= 4:
        # Add terminal multi-knob tips
        end_pos, end_rad = pts[-1]
        for _ in range(3):
            tip_dir = (dir_vec + Vector((random.uniform(-0.35, 0.35), random.uniform(-0.35, 0.35), random.uniform(0.1, 0.45)))).normalized()
            tip_pts = generate_branch_points(end_pos, tip_dir, length * 0.32, end_rad, end_rad * 0.35, n_steps=2)
            branch_splines.append(tip_pts)
        return

    end_pos, end_rad = pts[-1]
    
    if depth == 0:
        num_children = random.randint(5, 7)
    elif depth == 1:
        num_children = random.randint(3, 4)
    else:
        num_children = random.randint(2, 3)

    base_angle = random.uniform(0, math.tau)
    for i in range(num_children):
        angle = base_angle + (i / num_children) * math.tau + random.uniform(-0.25, 0.25)
        
        if depth == 0:
            tilt = random.uniform(0.75, 1.15)  # Wide outward spread at base
        elif depth == 1:
            tilt = random.uniform(0.55, 0.9)
        else:
            tilt = random.uniform(0.35, 0.7)

        up = Vector((0, 0, 1))
        ref_side = dir_vec.cross(up)
        if ref_side.length < 1e-3:
            ref_side = Vector((1, 0, 0))
        else:
            ref_side.normalize()
        ref_up = ref_side.cross(dir_vec).normalized()
        
        child_dir = (dir_vec * math.cos(tilt) + (ref_side * math.cos(angle) + ref_up * math.sin(angle)) * math.sin(tilt)).normalized()
        
        if child_dir.z < 0.05:
            child_dir.z = random.uniform(0.08, 0.22)
            child_dir.normalize()

        child_len = length * random.uniform(0.68, 0.84)
        child_r_start = end_rad * random.uniform(0.85, 0.95)
        child_r_end = child_r_start * random.uniform(0.55, 0.70)
        
        grow_coral_tree(end_pos, child_dir, child_len, child_r_start, child_r_end, depth + 1)

def generate_base_root_flares():
    num_roots = 8
    base_center = Vector((0, 0, 0.08))
    for i in range(num_roots):
        angle = (i / num_roots) * math.tau + random.uniform(-0.15, 0.15)
        r_dir = Vector((math.cos(angle), math.sin(angle), -0.2)).normalized()
        length = random.uniform(0.55, 0.85)
        pts = generate_branch_points(base_center, r_dir, length, r_start=0.38, r_end=0.07, n_steps=3)
        branch_splines.append(pts)

# --- Execute Tree Structure Generation ---
# Root Trunk
trunk_start = Vector((0, 0, 0.0))
trunk_dir = Vector((0, 0, 1.0))
grow_coral_tree(trunk_start, trunk_dir, length=0.65, r_start=0.42, r_end=0.28, depth=0)
generate_base_root_flares()

# --- Create Curve Object ---
curve_data = bpy.data.curves.new(name="CoralBranchesData", type='CURVE')
curve_data.dimensions = '3D'
curve_data.fill_mode = 'FULL'
curve_data.bevel_depth = 1.0
curve_data.bevel_resolution = 5

for spline_pts in branch_splines:
    poly = curve_data.splines.new('POLY')
    poly.points.add(len(spline_pts) - 1)
    for i, (pt_co, pt_rad) in enumerate(spline_pts):
        poly.points[i].co = (pt_co.x, pt_co.y, pt_co.z, 1.0)
        poly.points[i].radius = pt_rad

coral_obj = bpy.data.objects.new("CoralTreeMesh", curve_data)
bpy.context.collection.objects.link(coral_obj)

# Convert Curve to Mesh
bpy.context.view_layer.objects.active = coral_obj
coral_obj.select_set(True)
bpy.ops.object.convert(target='MESH')

# --- Add Corallite Cups via BMesh ---
def add_corallite_cup(bm, center, normal, radius):
    normal = normal.normalized()
    up = Vector((0, 0, 1)) if abs(normal.z) < 0.9 else Vector((1, 0, 0))
    tangent = normal.cross(up).normalized()
    bitangent = tangent.cross(normal).normalized()
    
    rot_mat = Matrix([
        [tangent.x, bitangent.x, normal.x],
        [tangent.y, bitangent.y, normal.y],
        [tangent.z, bitangent.z, normal.z]
    ])
    
    segments = 6
    height = radius * 1.2
    inner_r = radius * 0.5
    
    rim_verts = []
    inner_verts = []
    base_verts = []
    
    for i in range(segments):
        a = (i / segments) * math.tau
        cos_a = math.cos(a)
        sin_a = math.sin(a)
        
        p_rim = Vector((cos_a * radius, sin_a * radius, height))
        p_inner = Vector((cos_a * inner_r, sin_a * inner_r, height * 0.15))
        p_base = Vector((cos_a * radius * 1.15, sin_a * radius * 1.15, 0.0))
        
        v_rim = bm.verts.new(center + rot_mat @ p_rim)
        v_inner = bm.verts.new(center + rot_mat @ p_inner)
        v_base = bm.verts.new(center + rot_mat @ p_base)
        
        rim_verts.append(v_rim)
        inner_verts.append(v_inner)
        base_verts.append(v_base)
        
    v_bottom = bm.verts.new(center + rot_mat @ Vector((0, 0, 0.0)))
    
    for i in range(segments):
        i_next = (i + 1) % segments
        bm.faces.new([base_verts[i], base_verts[i_next], rim_verts[i_next], rim_verts[i]])
        bm.faces.new([rim_verts[i], rim_verts[i_next], inner_verts[i_next], inner_verts[i]])
        bm.faces.new([inner_verts[i], inner_verts[i_next], v_bottom])

bm = bmesh.new()
bm.from_mesh(coral_obj.data)

sample_corallites = random.sample(corallite_locations, min(len(corallite_locations), 350))
for pos, norm, rad in sample_corallites:
    add_corallite_cup(bm, pos, norm, max(rad, 0.009))

bm.to_mesh(coral_obj.data)
bm.free()
coral_obj.data.update()

# --- Voxel Remesh & Fuse Geometry ---
remesh_mod = coral_obj.modifiers.new(name="VoxelRemesh", type='REMESH')
remesh_mod.mode = 'VOXEL'
remesh_mod.voxel_size = 0.016
remesh_mod.adaptivity = 0.0

bpy.context.view_layer.objects.active = coral_obj
bpy.ops.object.modifier_apply(modifier=remesh_mod.name)

# Smooth Modifier to unify organic junctions
smooth_mod = coral_obj.modifiers.new(name="Smooth", type='CORRECTIVE_SMOOTH')
smooth_mod.iterations = 8
smooth_mod.smooth_type = 'LENGTH_WEIGHTED'
bpy.ops.object.modifier_apply(modifier=smooth_mod.name)

# --- Procedural Organic Surface Noise ---
bm = bmesh.new()
bm.from_mesh(coral_obj.data)
bm.normal_update()

for v in bm.verts:
    p = v.co
    n1 = math.sin(p.x * 12.0) * math.cos(p.y * 12.0) * math.sin(p.z * 12.0)
    n2 = math.cos(p.x * 26.0 + p.z * 14.0) * math.sin(p.y * 26.0)
    n3 = math.sin(p.x * 50.0) * math.sin(p.y * 50.0) * math.sin(p.z * 50.0)
    
    disp = (n1 * 0.007 + n2 * 0.004 + n3 * 0.002)
    if p.z < 0.08:
        disp *= max(0.0, p.z / 0.08)
        
    v.co += v.normal * disp

bm.to_mesh(coral_obj.data)
bm.free()
coral_obj.data.update()

# Final Shade Smooth & Ground Alignment
bpy.ops.object.shade_smooth()

bbox_min_z = min((coral_obj.matrix_world @ v.co).z for v in coral_obj.data.vertices)
coral_obj.location.z -= bbox_min_z
bpy.ops.object.transform_apply(location=True, rotation=False, scale=False)