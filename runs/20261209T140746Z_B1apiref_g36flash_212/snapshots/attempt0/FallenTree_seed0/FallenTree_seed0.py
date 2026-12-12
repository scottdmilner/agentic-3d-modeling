import bpy
import bmesh
import math
import random
from mathutils import Vector, Matrix, Quaternion

# Clear default scene
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.context.scene.cursor.location = (0, 0, 0)

# Set seed for reproducible organic generation
random.seed(101)

# Frame calculation helper (Parallel transport frame)
def build_frame(tangent, prev_normal=None):
    t = tangent.copy()
    if t.length < 1e-6:
        t = Vector((1, 0, 0))
    else:
        t.normalize()
        
    if prev_normal is None:
        if abs(t.z) < 0.85:
            up = Vector((0, 0, 1))
        else:
            up = Vector((0, 1, 0))
        n = t.cross(up)
        if n.length < 1e-6:
            n = Vector((0, 1, 0))
        else:
            n.normalize()
        b = t.cross(n).normalized()
    else:
        n = prev_normal - t * prev_normal.dot(t)
        if n.length < 1e-4:
            if abs(t.z) < 0.85:
                up = Vector((0, 0, 1))
            else:
                up = Vector((0, 1, 0))
            n = t.cross(up).normalized()
        else:
            n.normalize()
        b = t.cross(n).normalized()
    return t, n, b

# Helper to add tube geometry along a path into a bmesh
def add_tube_to_bmesh(bm, path_points, radii, num_sides=8, close_tip=True, bark_detail=False):
    if len(path_points) < 2:
        return []
    
    rings_verts = []
    prev_normal = None
    
    for i, (pt, r) in enumerate(zip(path_points, radii)):
        if i < len(path_points) - 1:
            tangent = path_points[i+1] - pt
        else:
            tangent = pt - path_points[i-1]
        
        t, n, b = build_frame(tangent, prev_normal)
        prev_normal = n
        
        ring = []
        for s in range(num_sides):
            angle = 2.0 * math.pi * s / num_sides
            r_mod = r
            if bark_detail and r > 0.025:
                # Add irregular bark ridges on branches
                r_mod *= (1.0 + 0.08 * math.sin(8 * angle + pt.x * 4) + 0.04 * math.sin(16 * angle))
            
            offset = (math.cos(angle) * n + math.sin(angle) * b) * r_mod
            v = bm.verts.new(pt + offset)
            ring.append(v)
        rings_verts.append(ring)
    
    # Create quad faces between rings
    for i in range(len(rings_verts) - 1):
        r1 = rings_verts[i]
        r2 = rings_verts[i+1]
        for s in range(num_sides):
            s_next = (s + 1) % num_sides
            bm.faces.new((r1[s], r1[s_next], r2[s_next], r2[s]))
            
    # Sharp pointed tip closure for branches/twigs
    if close_tip and len(path_points) > 1:
        last_pt = path_points[-1]
        last_ring = rings_verts[-1]
        tangent = (path_points[-1] - path_points[-2]).normalized()
        tip_v = bm.verts.new(last_pt + tangent * (radii[-1] * 2.0))
        for s in range(num_sides):
            s_next = (s + 1) % num_sides
            bm.faces.new((last_ring[s], last_ring[s_next], tip_v))
            
    return rings_verts

# Path generator for curved branches
def generate_branch_path(start_pos, start_dir, length, num_steps, radius_start, radius_end, gnarliness=0.25):
    points = []
    radii = []
    curr_pos = Vector(start_pos)
    curr_dir = Vector(start_dir).normalized()
    step_len = length / num_steps
    
    for i in range(num_steps + 1):
        t = i / num_steps
        points.append(Vector(curr_pos))
        
        r = radius_start * ((1.0 - t) ** 1.3) + radius_end * t
        radii.append(max(r, 0.002))
        
        if i < num_steps:
            rand_offset = Vector((
                random.uniform(-1, 1),
                random.uniform(-1, 1),
                random.uniform(-0.6, 1.0)
            )).normalized()
            curr_dir = (curr_dir + rand_offset * gnarliness).normalized()
            curr_pos += curr_dir * step_len
            
    return points, radii

# Recursive branching system generator
def spawn_branch_system(bm, start_pos, start_dir, length, radius_start, depth=0, max_depth=2):
    num_steps = max(5, int(12 - depth * 3))
    num_sides = max(5, int(9 - depth * 2))
    radius_end = 0.002 if depth == max_depth else radius_start * 0.2
    gnarl = 0.22 + depth * 0.12
    
    pts, radii = generate_branch_path(start_pos, start_dir, length, num_steps, radius_start, radius_end, gnarliness=gnarl)
    add_tube_to_bmesh(bm, pts, radii, num_sides=num_sides, close_tip=(depth == max_depth), bark_detail=(depth==0))
    
    if depth < max_depth:
        num_children = random.randint(2, 4)
        indices = sorted(random.sample(range(2, len(pts) - 1), num_children))
        
        for idx in indices:
            parent_pos = pts[idx]
            parent_r = radii[idx]
            
            parent_dir = (pts[idx+1] - pts[idx-1]).normalized()
            rand_v = Vector((random.uniform(-1, 1), random.uniform(-1, 1), random.uniform(-0.3, 1))).normalized()
            child_dir = (parent_dir + rand_v * random.uniform(0.9, 1.6)).normalized()
            
            child_len = length * random.uniform(0.45, 0.72)
            child_r = parent_r * random.uniform(0.55, 0.75)
            
            spawn_branch_system(bm, parent_pos, child_dir, child_len, child_r, depth=depth+1, max_depth=max_depth)

# Main script logic
mesh = bpy.data.meshes.new("FallenTreeMesh")
obj = bpy.data.objects.new("Fallen_Dead_Tree", mesh)
bpy.context.collection.objects.link(obj)

bpy.context.view_layer.objects.active = obj
obj.select_set(True)

bm = bmesh.new()

# -------------------------------------------------------------
# 1. TRUNK CONSTRUCTION
# -------------------------------------------------------------
num_trunk_rings = 85
num_trunk_sides = 32
spine_pts = []

for i in range(num_trunk_rings):
    t = i / (num_trunk_rings - 1)
    x = -4.0 + t * 7.5
    y = 0.14 * math.sin(0.75 * x) + 0.06 * math.cos(1.6 * x)
    z = 0.46 + 0.05 * math.cos(0.6 * (x + 4.0)) + 0.04 * math.sin(1.2 * x)
    spine_pts.append(Vector((x, y, z)))

rings_verts = []
prev_n = None

for i in range(num_trunk_rings):
    pt = spine_pts[i]
    x = pt.x
    
    if i < num_trunk_rings - 1:
        tangent = spine_pts[i+1] - pt
    else:
        tangent = pt - spine_pts[i-1]
        
    t_vec, n_vec, b_vec = build_frame(tangent, prev_n)
    prev_n = n_vec
    
    if x < -3.2:
        u = (-3.2 - x) / 0.8
        r_base = 0.52 + 0.38 * (u ** 1.6)
    else:
        u = (x + 3.2) / 6.7
        r_base = 0.52 * ((1.0 - 0.68 * u) ** 0.85)
        
    ring = []
    for s in range(num_trunk_sides):
        theta = 2.0 * math.pi * s / num_trunk_sides
        
        # Heavy bark displacement math
        d_ridge = 0.042 * math.sin(14 * theta + 1.2 * x) + 0.025 * math.sin(28 * theta - 0.5 * x)
        fissure_val = math.sin(7 * theta + 0.3 * x)
        d_fissure = -0.045 * (max(0.0, fissure_val) ** 2)
        d_rough = 0.015 * math.sin(48 * theta) * math.cos(16 * x) + 0.009 * math.cos(36 * theta) * math.sin(24 * x)
        
        # Root buttress flare near base
        d_root = 0.0
        if x < -3.0:
            u_root = (-3.0 - x) / 1.0
            d_root = 0.18 * u_root * (math.cos(2 * theta) ** 4)
            
        # Knots / branch sockets
        d_knot = 0.0
        knots = [(-2.5, 1.5, 0.11), (-1.0, -1.0, 0.13), (0.8, 2.3, 0.10), (2.2, -0.8, 0.09)]
        for kx, kt, kr in knots:
            dist_sq = (x - kx)**2 + (theta - kt)**2
            if dist_sq < 0.35:
                d_knot += kr * math.exp(-dist_sq / 0.07)
                
        r_total = max(r_base + d_ridge + d_fissure + d_rough + d_root + d_knot, 0.05)
        disp = (math.cos(theta) * n_vec + math.sin(theta) * b_vec) * r_total
        
        # Jagged edge for stump base ring (i == 0)
        if i == 0:
            disp += t_vec * random.uniform(-0.15, 0.05)
            
        v = bm.verts.new(pt + disp)
        ring.append(v)
        
    rings_verts.append(ring)

# Connect trunk rings
for i in range(num_trunk_rings - 1):
    r1 = rings_verts[i]
    r2 = rings_verts[i+1]
    for s in range(num_trunk_sides):
        s_next = (s + 1) % num_trunk_sides
        bm.faces.new((r1[s], r1[s_next], r2[s_next], r2[s]))

# -------------------------------------------------------------
# 2. BROKEN STUMP SPLINTERS & DECAY CAVITY (LEFT END)
# -------------------------------------------------------------
base_center = spine_pts[0]
inner_cavity_ring = []
num_cavity_verts = 16
for s in range(num_cavity_verts):
    theta = 2.0 * math.pi * s / num_cavity_verts
    cavity_pt = base_center + Vector((0.45, math.cos(theta) * 0.18, math.sin(theta) * 0.18))
    v = bm.verts.new(cavity_pt)
    inner_cavity_ring.append(v)

stump_ring_outer = rings_verts[0]
for s in range(num_trunk_sides):
    s_next = (s + 1) % num_trunk_sides
    c_idx = int((s / num_trunk_sides) * num_cavity_verts)
    c_next = (c_idx + 1) % num_cavity_verts
    bm.faces.new((stump_ring_outer[s], stump_ring_outer[s_next], inner_cavity_ring[c_idx]))

# Center cap for decay cavity
cavity_bottom = bm.verts.new(base_center + Vector((0.7, 0, 0)))
for s in range(num_cavity_verts):
    s_next = (s + 1) % num_cavity_verts
    bm.faces.new((inner_cavity_ring[s], inner_cavity_ring[s_next], cavity_bottom))

# Protruding sharp wood splinters from fracture surface
num_splinters = 36
for i in range(num_splinters):
    angle = random.uniform(0, 2 * math.pi)
    r = random.uniform(0.08, 0.55)
    
    stump_pt = base_center + Vector((
        random.uniform(-0.12, 0.05),
        math.cos(angle) * r,
        math.sin(angle) * r
    ))
    
    splinter_dir = Vector((
        -random.uniform(0.25, 0.75),
        random.uniform(-0.08, 0.08),
        random.uniform(-0.08, 0.08)
    ))
    
    w = random.uniform(0.015, 0.04)
    h = random.uniform(0.01, 0.025)
    
    v1 = bm.verts.new(stump_pt + Vector((0, -w, -h)))
    v2 = bm.verts.new(stump_pt + Vector((0, w, -h)))
    v3 = bm.verts.new(stump_pt + Vector((0, 0, h)))
    tip = bm.verts.new(stump_pt + splinter_dir)
    
    bm.faces.new((v1, v2, v3))
    bm.faces.new((v1, v2, tip))
    bm.faces.new((v2, v3, tip))
    bm.faces.new((v3, v1, tip))

# -------------------------------------------------------------
# 3. BARE BRANCH SYSTEM & TWIGS
# -------------------------------------------------------------
primary_branches = [
    # (X_pos, direction_vector, length, radius)
    (-3.1, Vector((-0.2, -0.8, -0.5)), 1.4, 0.14),  # Root anchor branch
    (-2.3, Vector((-0.1, 0.5, 0.85)), 2.8, 0.18),   # Upper main limb
    (-1.6, Vector((0.1, -0.9, -0.3)), 2.1, 0.15),   # Ground touching branch
    (-0.8, Vector((-0.2, -0.4, 0.9)), 2.6, 0.17),   # Tangled upper limb
    (-0.2, Vector((0.2, 0.9, 0.2)), 0.45, 0.12),    # Broken branch stub
    (0.4,  Vector((0.1, -0.85, -0.2)), 2.3, 0.14),  # Ground resting arm
    (1.1,  Vector((0.0, 0.35, 0.9)), 3.0, 0.18),    # Major vertical crown limb
    (1.9,  Vector((0.2, -0.7, 0.4)), 2.4, 0.15),    # Outward side branch
    (2.6,  Vector((0.3, 0.6, 0.7)), 2.5, 0.15),     # Crown upper branch
]

for x_pos, dir_vec, b_len, b_rad in primary_branches:
    # Find nearest trunk spine point
    idx = int(((x_pos + 4.0) / 7.5) * (num_trunk_rings - 1))
    idx = max(0, min(num_trunk_rings - 1, idx))
    start_pt = spine_pts[idx]
    
    spawn_branch_system(bm, start_pt, dir_vec, b_len, b_rad, depth=0, max_depth=2)

# Trunk Fork at Right End (X = 3.5)
fork_origin = spine_pts[-1]
forks = [
    (Vector((0.95, 0.4, 0.25)), 2.8, 0.14),
    (Vector((0.90, -0.5, 0.15)), 2.5, 0.13),
    (Vector((0.85, 0.1, 0.65)), 2.2, 0.11),
]
for f_dir, f_len, f_rad in forks:
    spawn_branch_system(bm, fork_origin, f_dir, f_len, f_rad, depth=0, max_depth=2)

# -------------------------------------------------------------
# 4. PEELING BARK STRIPS
# -------------------------------------------------------------
num_bark_strips = 16
for _ in range(num_bark_strips):
    idx = random.randint(6, num_trunk_rings - 12)
    pt = spine_pts[idx]
    x = pt.x
    
    angle = random.uniform(0, 2 * math.pi)
    r = 0.4 * (1.0 - (x + 4.0) / 8.0) + 0.1
    
    start_pos = pt + Vector((0, math.cos(angle) * r, math.sin(angle) * r))
    out_dir = Vector((random.uniform(-0.3, 0.3), math.cos(angle), math.sin(angle))).normalized()
    
    strip_len = random.uniform(0.18, 0.38)
    strip_w = random.uniform(0.025, 0.06)
    
    num_seg = 4
    prev_v1, prev_v2 = None, None
    tangent = Vector((1, 0, 0))
    bitangent = tangent.cross(out_dir).normalized() * (strip_w * 0.5)
    
    for s in range(num_seg + 1):
        t = s / num_seg
        curl = out_dir * (t * t * 0.09) + Vector((t * strip_len, 0, 0))
        curr_center = start_pos + curl
        
        v1 = bm.verts.new(curr_center - bitangent)
        v2 = bm.verts.new(curr_center + bitangent)
        
        if prev_v1 and prev_v2:
            bm.faces.new((prev_v1, prev_v2, v2, v1))
            
        prev_v1 = v1
        prev_v2 = v2

# -------------------------------------------------------------
# FINALIZE MESH & OBJECT
# -------------------------------------------------------------
bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
bm.to_mesh(mesh)
bm.free()

mesh.update()

# Apply smooth shading
for f in mesh.polygons:
    f.use_smooth = True

# Add optional Subdivision modifier for organic smoothness
subsurf = obj.modifiers.new(name="Subsurf", type='SUBSURF')
subsurf.levels = 1
subsurf.render_levels = 1
