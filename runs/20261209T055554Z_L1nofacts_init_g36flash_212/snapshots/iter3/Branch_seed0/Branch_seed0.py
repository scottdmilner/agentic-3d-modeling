import bpy
import bmesh
import math
import random
from mathutils import Vector, Matrix

# Clear default scene completely
bpy.ops.wm.read_factory_settings(use_empty=True)

# Set deterministic seed for organic reproducibility
random.seed(2025)

def cubic_bezier(p0, p1, p2, p3, t):
    u = 1.0 - t
    return (u**3)*p0 + (3*u**2*t)*p1 + (3*u*t**2)*p2 + (t**3)*p3

def generate_bezier_path(p0, p1, p2, p3, steps, r_start, r_end, wobble_scale=0.0006):
    pts = []
    radii = []
    for i in range(steps + 1):
        t = i / steps
        pt = cubic_bezier(p0, p1, p2, p3, t)
        
        # High-frequency organic wobble for bark texture/natural unevenness
        wobble = Vector((
            math.sin(t * 14.0 + p0.x * 20.0) * wobble_scale,
            math.cos(t * 11.0 + p0.y * 20.0) * wobble_scale,
            math.sin(t * 17.0 + p0.z * 10.0) * wobble_scale * 0.5
        ))
        pts.append(pt + wobble)
        
        # Radius taper with subtle node swellings
        r = r_start * (1.0 - t) + r_end * t
        if 0.1 < t < 0.9 and (i % 6 == 0):
            r *= 1.15
        radii.append(r)
        
    return pts, radii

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
    
    length = 0.026 * scale
    width = 0.0075 * scale
    petiole_len = 0.004 * scale
    thickness = 0.00035 * scale
    
    l_steps = 6
    w_steps = 4
    
    grid_top = []
    for i in range(l_steps + 1):
        u = i / l_steps
        row = []
        
        z = u * (length + petiole_len)
        
        if u < (petiole_len / (length + petiole_len)):
            w_factor = 0.18
            y_arch = 0.0
        else:
            bu = (z - petiole_len) / length
            w_factor = math.sin(math.pi * (bu ** 0.65))
            y_arch = -0.004 * (bu ** 1.8) * scale
            
        w_curr = width * w_factor
        
        for j in range(w_steps + 1):
            v = (j / w_steps) - 0.5
            x = v * w_curr
            y_fold = -abs(v) * 0.0015 * scale if u >= 0.15 else 0.0
            
            local_p = Vector((x, y_arch + y_fold, z))
            row.append(pos + rot @ local_p)
        grid_top.append(row)
        
    top_verts = []
    bot_verts = []
    
    norm_offset = rot @ Vector((0, thickness, 0))
    for row in grid_top:
        t_row = []
        b_row = []
        for p in row:
            v_top = bm.verts.new(p + norm_offset * 0.5)
            v_bot = bm.verts.new(p - norm_offset * 0.5)
            t_row.append(v_top)
            b_row.append(v_bot)
        top_verts.append(t_row)
        bot_verts.append(b_row)
        
    for i in range(l_steps):
        for j in range(w_steps):
            bm.faces.new([top_verts[i][j], top_verts[i][j+1], top_verts[i+1][j+1], top_verts[i+1][j]])
            bm.faces.new([bot_verts[i][j], bot_verts[i+1][j], bot_verts[i+1][j+1], bot_verts[i][j+1]])
            
    for i in range(l_steps):
        bm.faces.new([top_verts[i][0], top_verts[i+1][0], bot_verts[i+1][0], bot_verts[i][0]])
        bm.faces.new([top_verts[i][w_steps], bot_verts[i][w_steps], bot_verts[i+1][w_steps], top_verts[i+1][w_steps]])
        
    for j in range(w_steps):
        bm.faces.new([top_verts[l_steps][j], top_verts[l_steps][j+1], bot_verts[l_steps][j+1], bot_verts[l_steps][j]])
        bm.faces.new([top_verts[0][j], bot_verts[0][j], bot_verts[0][j+1], top_verts[0][j+1]])

def add_bud(bm, pos, growth_dir, scale=1.0):
    z_axis = growth_dir.normalized()
    ref = Vector((0, 0, 1)) if abs(z_axis.z) < 0.85 else Vector((1, 0, 0))
    x_axis = z_axis.cross(ref).normalized()
    y_axis = z_axis.cross(x_axis).normalized()
    rot = Matrix((x_axis, y_axis, z_axis)).transposed()
    
    r = 0.0008 * scale
    h = 0.0025 * scale
    sides = 6
    
    base = []
    for s in range(sides):
        a = 2 * math.pi * s / sides
        p = pos + rot @ Vector((math.cos(a)*r, math.sin(a)*r, 0))
        base.append(bm.verts.new(p))
        
    tip = bm.verts.new(pos + rot @ Vector((0, 0, h)))
    for s in range(sides):
        sn = (s + 1) % sides
        bm.faces.new([base[s], base[sn], tip])
    bm.faces.new(base[::-1])

# Build procedural twig mesh
bm = bmesh.new()

# Chained Bezier curve for main stem to give organic curvature across height
stem_p0 = Vector((0.000, 0.000, -0.130))
stem_p1 = Vector((0.015, -0.012, -0.060))
stem_p2 = Vector((-0.020, 0.018, 0.010))
stem_p3 = Vector((-0.005, 0.005, 0.070))

stem_p4 = Vector((0.018, -0.015, 0.120))
stem_p5 = Vector((0.012, 0.010, 0.160))
stem_p6 = Vector((-0.002, 0.002, 0.190))

pts_seg1, rad_seg1 = generate_bezier_path(stem_p0, stem_p1, stem_p2, stem_p3, 16, 0.0024, 0.0015)
pts_seg2, rad_seg2 = generate_bezier_path(stem_p3, stem_p4, stem_p5, stem_p6, 16, 0.0015, 0.0006)

stem_pts = pts_seg1 + pts_seg2[1:]
stem_radii = rad_seg1 + rad_seg2[1:]

build_tube(bm, stem_pts, stem_radii, sides=8)

# Define curved side branches
branch_configs = [
    # (node_index, p1_offset, p2_offset, p3_offset, r_start, r_end, steps)
    (9,  Vector((0.045, 0.025, 0.015)),  Vector((0.075, 0.035, 0.030)),  Vector((0.095, 0.025, 0.045)),  0.0014, 0.00045, 14),
    (17, Vector((-0.035, 0.030, 0.010)), Vector((-0.065, 0.045, 0.025)), Vector((-0.085, 0.035, 0.040)), 0.0012, 0.00040, 12),
    (24, Vector((0.025, -0.035, 0.015)), Vector((0.045, -0.055, 0.030)), Vector((0.055, -0.065, 0.045)), 0.0010, 0.00035, 10),
    (29, Vector((-0.020, -0.025, 0.015)), Vector((-0.035, -0.040, 0.030)), Vector((-0.045, -0.045, 0.040)), 0.0008, 0.00030, 8),
]

leaf_attachment_points = []

for node_idx, off1, off2, off3, r_start, r_end, steps in branch_configs:
    p0 = stem_pts[node_idx]
    p1 = p0 + off1
    p2 = p0 + off2
    p3 = p0 + off3
    
    b_pts, b_radii = generate_bezier_path(p0, p1, p2, p3, steps, r_start, r_end)
    build_tube(bm, b_pts, b_radii, sides=7)
    
    # Node bud at branch attachment
    branch_dir = (p1 - p0).normalized()
    add_bud(bm, p0, branch_dir, scale=1.0)
    
    # Attach leaves at branch tip
    tip_p = b_pts[-1]
    tip_d = (b_pts[-1] - b_pts[-2]).normalized()
    
    n1 = Vector((random.uniform(-0.5, 0.5), random.uniform(-0.5, 0.5), random.uniform(0.5, 1.0))).normalized()
    leaf_attachment_points.append((tip_p, tip_d, n1, random.uniform(0.85, 1.10)))
    
    alt_d = (tip_d + Vector((random.uniform(-0.3, 0.3), random.uniform(-0.3, 0.3), random.uniform(-0.2, 0.2)))).normalized()
    n2 = n1.cross(tip_d).normalized()
    leaf_attachment_points.append((tip_p, alt_d, n2, random.uniform(0.75, 0.95)))
    
    # Mid-branch leaf attachment
    mid_idx = steps // 2
    mid_p = b_pts[mid_idx]
    mid_d = (b_pts[mid_idx] - b_pts[mid_idx-1]).normalized()
    mid_growth = (mid_d + Vector((random.uniform(-0.4, 0.4), random.uniform(-0.4, 0.4), random.uniform(0.1, 0.5)))).normalized()
    mid_norm = mid_growth.cross(mid_d).normalized()
    leaf_attachment_points.append((mid_p, mid_growth, mid_norm, random.uniform(0.70, 0.90)))
    add_bud(bm, mid_p, mid_growth, scale=0.8)

# Secondary micro-offshoot on the lowest branch for realism
b0_p0 = stem_pts[9] + branch_configs[0][1]
sub_p0 = b0_p0
sub_p1 = sub_p0 + Vector((0.020, -0.015, 0.010))
sub_p2 = sub_p0 + Vector((0.035, -0.025, 0.020))
sub_p3 = sub_p0 + Vector((0.045, -0.030, 0.028))
sub_pts, sub_radii = generate_bezier_path(sub_p0, sub_p1, sub_p2, sub_p3, 8, 0.0007, 0.0003)
build_tube(bm, sub_pts, sub_radii, sides=6)

sub_tip_p = sub_pts[-1]
sub_tip_d = (sub_pts[-1] - sub_pts[-2]).normalized()
leaf_attachment_points.append((sub_tip_p, sub_tip_d, Vector((0, 1, 0)), 0.8))

# Terminal leaves and bud on main stem top
stem_tip_p = stem_pts[-1]
stem_tip_d = (stem_pts[-1] - stem_pts[-2]).normalized()
leaf_attachment_points.append((stem_tip_p, (stem_tip_d + Vector((0.25, 0.15, 0.3))).normalized(), Vector((0, 1, 0)), 1.0))
leaf_attachment_points.append((stem_tip_p, (stem_tip_d + Vector((-0.3, -0.2, 0.2))).normalized(), Vector((1, 0, 0)), 0.85))
add_bud(bm, stem_tip_p, stem_tip_d, scale=1.1)

# Generate flattened, delicate leaf geometries
for pos, l_dir, l_norm, l_scale in leaf_attachment_points:
    add_leaf(bm, pos, l_dir, l_norm, scale=l_scale)

# Convert BMesh to Mesh Object
mesh = bpy.data.meshes.new("TwigMesh")
bm.to_mesh(mesh)
bm.free()

obj = bpy.data.objects.new("Twig", mesh)
bpy.context.collection.objects.link(obj)

# Set smooth shading
for poly in mesh.polygons:
    poly.use_smooth = True

# Add subdivision modifier for organic smoothness
subsurf = obj.modifiers.new(name="Subsurf", type='SUBSURF')
subsurf.levels = 2
subsurf.render_levels = 2

# Set active object
bpy.context.view_layer.objects.active = obj
obj.select_set(True)
