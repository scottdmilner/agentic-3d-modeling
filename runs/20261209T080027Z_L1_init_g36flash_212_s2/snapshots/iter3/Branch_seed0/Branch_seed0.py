import bpy
import bmesh
import math
import random
from mathutils import Vector, Matrix

# Clear default scene
bpy.ops.wm.read_factory_settings(use_empty=True)

# Set deterministic seed for organic generation
random.seed(101)

def create_path(start_pos, start_dir, length, steps, radius_start, radius_end, waviness=0.003, curve_bias=Vector((0, 0, 0))):
    points = []
    radii = []
    curr_p = start_pos.copy()
    curr_d = start_dir.normalized()
    step_len = length / steps
    
    for i in range(steps + 1):
        t = i / steps
        r = radius_start * (1 - t) + radius_end * t
        
        # Subtle swelling at nodes
        if 0.15 < t < 0.85 and (i % 5 == 0):
            r *= 1.25
            
        points.append(curr_p.copy())
        radii.append(r)
        
        # Perturbation for organic gnarled feel
        rand_offset = Vector((
            random.uniform(-1, 1),
            random.uniform(-1, 1),
            random.uniform(-1, 1)
        )) * waviness
        
        curr_d = (curr_d + rand_offset + curve_bias * (t * 0.1)).normalized()
        curr_p += curr_d * step_len
        
    return points, radii

def build_tube(bm, points, radii, sides=8):
    if len(points) < 2:
        return []
        
    t0 = (points[1] - points[0]).normalized()
    ref = Vector((0, 0, 1)) if abs(t0.z) < 0.85 else Vector((1, 0, 0))
    n0 = t0.cross(ref).normalized()
    b0 = t0.cross(n0).normalized()
    
    prev_n = n0
    prev_t = t0
    
    rings = []
    for i in range(len(points)):
        p = points[i]
        r = radii[i]
        
        if i < len(points) - 1:
            t = (points[i+1] - points[i]).normalized()
        else:
            t = (points[i] - points[i-1]).normalized()
            
        if abs(prev_t.dot(t)) > 0.9999:
            n = prev_n.copy()
        else:
            q = prev_t.rotation_difference(t)
            n = (q @ prev_n).normalized()
        b = t.cross(n).normalized()
        
        prev_n = n
        prev_t = t
        
        ring = []
        for s in range(sides):
            angle = 2.0 * math.pi * s / sides
            offset = (math.cos(angle) * n + math.sin(angle) * b) * r
            v = bm.verts.new(p + offset)
            ring.append(v)
        rings.append(ring)
        
    for i in range(len(rings) - 1):
        r1 = rings[i]
        r2 = rings[i+1]
        for s in range(sides):
            sn = (s + 1) % sides
            bm.faces.new([r1[s], r1[sn], r2[sn], r2[s]])
            
    bm.faces.new(rings[0][::-1])
    bm.faces.new(rings[-1])
    
    return rings

def add_leaf(bm, pos, growth_dir, normal_dir, scale=1.0):
    z_axis = growth_dir.normalized()
    if abs(normal_dir.dot(z_axis)) > 0.9:
        ref = Vector((0, 0, 1)) if abs(z_axis.z) < 0.85 else Vector((1, 0, 0))
        normal_dir = z_axis.cross(ref).normalized()
        
    x_axis = normal_dir.cross(z_axis).normalized()
    y_axis = z_axis.cross(x_axis).normalized()
    
    rot = Matrix((x_axis, y_axis, z_axis)).transposed()
    
    length = 0.016 * scale
    width = 0.0055 * scale
    petiole_len = 0.003 * scale
    
    l_steps = 5
    w_steps = 4
    
    grid = []
    for i in range(l_steps + 1):
        u = i / l_steps
        row = []
        
        z = u * (length + petiole_len)
        
        if u < 0.2:
            w_factor = 0.12
        else:
            bu = (u - 0.2) / 0.8
            w_factor = math.sin(math.pi * (bu ** 0.75))
            
        w_curr = width * w_factor
        y_arch = -0.0025 * (u ** 1.6) * scale
        
        for j in range(w_steps + 1):
            v = (j / w_steps) - 0.5
            x = v * w_curr
            y_fold = (0.5 - abs(v)) * 0.0012 * scale if u >= 0.2 else 0.0
            
            local_p = Vector((x, y_arch + y_fold, z))
            world_p = pos + rot @ local_p
            vert = bm.verts.new(world_p)
            row.append(vert)
        grid.append(row)
        
    for i in range(l_steps):
        for j in range(w_steps):
            bm.faces.new([grid[i][j], grid[i][j+1], grid[i+1][j+1], grid[i+1][j]])

def add_bud(bm, pos, growth_dir, scale=1.0):
    z_axis = growth_dir.normalized()
    ref = Vector((0, 0, 1)) if abs(z_axis.z) < 0.85 else Vector((1, 0, 0))
    x_axis = z_axis.cross(ref).normalized()
    y_axis = z_axis.cross(x_axis).normalized()
    rot = Matrix((x_axis, y_axis, z_axis)).transposed()
    
    r = 0.0009 * scale
    h = 0.0022 * scale
    sides = 5
    
    base = []
    for s in range(sides):
        a = 2 * math.pi * s / sides
        p = pos + rot @ Vector((math.cos(a)*r, math.sin(a)*r, 0))
        base.append(bm.verts.new(p))
        
    tip = bm.verts.new(pos + rot @ Vector((0, 0, h)))
    for s in range(sides):
        sn = (s + 1) % sides
        bm.faces.new([base[s], base[sn], tip])

# Build twig geometry
bm = bmesh.new()

# Main trunk path
stem_pts, stem_radii = create_path(
    start_pos=Vector((0, 0, -0.12)),
    start_dir=Vector((0.04, 0.02, 0.98)),
    length=0.26,
    steps=28,
    radius_start=0.0026,
    radius_end=0.0006,
    waviness=0.003,
    curve_bias=Vector((0.02, -0.01, 0))
)

build_tube(bm, stem_pts, stem_radii, sides=8)

# Branch offshoots configuration
branches_def = [
    (8,  Vector((0.65, 0.2, 0.55)),  0.085, 0.0015, 0.0005, 14),
    (15, Vector((-0.6, 0.35, 0.5)),  0.070, 0.0012, 0.0004, 12),
    (21, Vector((0.45, -0.5, 0.55)), 0.048, 0.0010, 0.0004, 10),
    (25, Vector((-0.3, -0.4, 0.7)),  0.032, 0.0008, 0.0003, 8),
]

leaf_attachment_points = []

for node_idx, dir_vec, length, r_start, r_end, steps in branches_def:
    attach_p = stem_pts[node_idx]
    
    b_pts, b_radii = create_path(
        start_pos=attach_p,
        start_dir=dir_vec,
        length=length,
        steps=steps,
        radius_start=r_start,
        radius_end=r_end,
        waviness=0.004,
        curve_bias=Vector((0, 0, -0.01))
    )
    
    build_tube(bm, b_pts, b_radii, sides=7)
    add_bud(bm, attach_p, dir_vec, scale=1.0)
    
    tip_p = b_pts[-1]
    tip_d = (b_pts[-1] - b_pts[-2]).normalized()
    
    norm1 = Vector((random.uniform(-1,1), random.uniform(-1,1), random.uniform(0.2,1))).normalized()
    leaf_attachment_points.append((tip_p, tip_d, norm1, random.uniform(0.8, 1.1)))
    
    alt_d = (tip_d + Vector((random.uniform(-0.4,0.4), random.uniform(-0.4,0.4), random.uniform(-0.2,0.2)))).normalized()
    norm2 = norm1.cross(tip_d).normalized()
    leaf_attachment_points.append((tip_p, alt_d, norm2, random.uniform(0.7, 1.0)))
    
    mid_idx = steps // 2
    mid_p = b_pts[mid_idx]
    mid_d = (b_pts[mid_idx] - b_pts[mid_idx-1]).normalized()
    mid_dir = (mid_d + Vector((random.uniform(-0.5,0.5), random.uniform(-0.5,0.5), random.uniform(0.1,0.4)))).normalized()
    mid_norm = mid_dir.cross(mid_d).normalized()
    leaf_attachment_points.append((mid_p, mid_dir, mid_norm, random.uniform(0.65, 0.9)))
    add_bud(bm, mid_p, mid_dir, scale=0.8)

# Terminal leaves on main stem tip
stem_tip_p = stem_pts[-1]
stem_tip_d = (stem_pts[-1] - stem_pts[-2]).normalized()
leaf_attachment_points.append((stem_tip_p, (stem_tip_d + Vector((0.2, 0.1, 0.2))).normalized(), Vector((0, 1, 0)), 1.0))
leaf_attachment_points.append((stem_tip_p, (stem_tip_d + Vector((-0.3, -0.2, 0.1))).normalized(), Vector((1, 0, 0)), 0.85))
add_bud(bm, stem_tip_p, stem_tip_d, scale=1.1)

# Construct delicate leaves
for pos, l_dir, l_norm, l_scale in leaf_attachment_points:
    add_leaf(bm, pos, l_dir, l_norm, scale=l_scale)

# Mesh conversion
mesh = bpy.data.meshes.new("TwigMesh")
bm.to_mesh(mesh)
bm.free()

obj = bpy.data.objects.new("Twig", mesh)
bpy.context.collection.objects.link(obj)

for poly in mesh.polygons:
    poly.use_smooth = True

# Add modifiers for realistic smooth organic finish
solidify = obj.modifiers.new(name="Solidify", type='SOLIDIFY')
solidify.thickness = 0.00025
solidify.use_rim = True

subsurf = obj.modifiers.new(name="Subsurf", type='SUBSURF')
subsurf.levels = 2
subsurf.render_levels = 2

bpy.context.view_layer.objects.active = obj
obj.select_set(True)
