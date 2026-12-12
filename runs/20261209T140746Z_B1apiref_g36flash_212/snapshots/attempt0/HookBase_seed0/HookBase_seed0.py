import bpy
import bmesh
import math
from mathutils import Vector, Quaternion, Matrix

# Clear default scene
if bpy.context.object and bpy.context.object.mode != 'OBJECT':
    bpy.ops.object.mode_set(mode='OBJECT')

bpy.ops.object.select_all(action='SELECT')
bpy.ops.object.delete(use_global=False)

bpy.context.scene.cursor.location = (0, 0, 0)

# Helper function for Catmull-Rom Spline sampling
def sample_catmull_rom(pts, num_samples_per_seg=8):
    padded = [pts[0]] + list(pts) + [pts[-1]]
    curve_points = []
    for i in range(1, len(padded) - 2):
        p0, p1, p2, p3 = padded[i-1], padded[i], padded[i+1], padded[i+2]
        for s in range(num_samples_per_seg):
            t = s / float(num_samples_per_seg)
            t2 = t * t
            t3 = t2 * t
            pt = 0.5 * (
                (2.0 * p1) +
                (-p0 + p2) * t +
                (2.0 * p0 - 5.0 * p1 + 4.0 * p2 - p3) * t2 +
                (-p0 + 3.0 * p1 - 3.0 * p2 + p3) * t3
            )
            curve_points.append(pt)
    curve_points.append(pts[-1])
    return curve_points

# Helper function for curve framing (Parallel Transport Frame)
def get_path_frames(points):
    n = len(points)
    tangents = []
    for i in range(n):
        if i == 0:
            t = (points[1] - points[0]).normalized()
        elif i == n - 1:
            t = (points[-1] - points[-2]).normalized()
        else:
            t = (points[i+1] - points[i-1]).normalized()
        if t.length_squared < 1e-8:
            t = Vector((0, 1, 0))
        tangents.append(t)
    
    normals = []
    binormals = []
    
    t0 = tangents[0]
    up = Vector((0, 0, 1)) if abs(t0.z) < 0.8 else Vector((1, 0, 0))
    n0 = t0.cross(up).normalized()
    b0 = t0.cross(n0).normalized()
    normals.append(n0)
    binormals.append(b0)
    
    for i in range(1, n):
        prev_t = tangents[i-1]
        cur_t = tangents[i]
        axis = prev_t.cross(cur_t)
        if axis.length > 1e-5:
            angle = prev_t.angle(cur_t)
            rot = Quaternion(axis, angle)
            ni = rot @ normals[i-1]
        else:
            ni = normals[i-1].copy()
        
        ni = (ni - cur_t * ni.dot(cur_t))
        if ni.length_squared < 1e-8:
            up = Vector((0, 0, 1)) if abs(cur_t.z) < 0.8 else Vector((1, 0, 0))
            ni = cur_t.cross(up)
        ni.normalize()
        bi = cur_t.cross(ni).normalized()
        
        normals.append(ni)
        binormals.append(bi)
        
    return tangents, normals, binormals

# Helper function for adding tubes along paths
def add_path_tube(bm, path_pts, radii, num_sides=12):
    if len(path_pts) < 2:
        return []
    
    tangents, normals, binormals = get_path_frames(path_pts)
    
    rings = []
    for i, pt in enumerate(path_pts):
        if isinstance(radii, (list, tuple)):
            r = radii[i]
        else:
            r = radii
            
        n_vec = normals[i]
        b_vec = binormals[i]
        
        ring_verts = []
        for s in range(num_sides):
            angle = 2.0 * math.pi * s / num_sides
            offset = (math.cos(angle) * n_vec + math.sin(angle) * b_vec) * r
            v = bm.verts.new(pt + offset)
            ring_verts.append(v)
        rings.append(ring_verts)
    
    faces = []
    for i in range(len(rings) - 1):
        r1 = rings[i]
        r2 = rings[i+1]
        for s in range(num_sides):
            s_next = (s + 1) % num_sides
            f = bm.faces.new([r1[s], r1[s_next], r2[s_next], r2[s]])
            f.smooth = True
            faces.append(f)
    return faces

# Helper for creating beveled boxes
def create_beveled_box(bm, center, size, bevel_amount=0.0):
    res = bmesh.ops.create_cube(bm, size=1.0)
    verts = res['verts']
    for v in verts:
        v.co.x *= size[0]
        v.co.y *= size[1]
        v.co.z *= size[2]
        v.co += Vector(center)
    
    if bevel_amount > 0.0:
        edges = list({e for v in verts for e in v.link_edges})
        bmesh.ops.bevel(bm, geom=edges, offset=bevel_amount, segments=2, affect='EDGES')
    return verts

# Helper for creating cylinders
def add_cylinder(bm, center, radius, height, axis='Y', segments=16):
    res = bmesh.ops.create_cone(bm, cap_ends=True, cap_tris=False, segments=segments, radius1=radius, radius2=radius, depth=height)
    verts = res['verts']
    if axis == 'Y':
        rot = Quaternion(Vector((1, 0, 0)), math.radians(90)).to_matrix().to_4x4()
        for v in verts:
            v.co = rot @ v.co
    elif axis == 'X':
        rot = Quaternion(Vector((0, 1, 0)), math.radians(90)).to_matrix().to_4x4()
        for v in verts:
            v.co = rot @ v.co
    for v in verts:
        v.co += Vector(center)
    return verts

# Helper for creating UV spheres
def add_sphere(bm, center, radius, u_seg=16, v_seg=12):
    res = bmesh.ops.create_uvsphere(bm, u_segments=u_seg, v_segments=v_seg, radius=radius)
    for v in res['verts']:
        v.co += Vector(center)
    for f in res['faces']:
        f.smooth = True
    return res['verts']

# Helper for creating realistic screw heads
def add_screw_head(bm, center, radius=0.0055, depth=0.003, axis='Y'):
    add_cylinder(bm, center, radius, depth, axis=axis, segments=16)
    c = Vector(center)
    if axis == 'Y':
        w = radius * 0.25
        l = radius * 1.3
        d = 0.001
        create_beveled_box(bm, c + Vector((0, depth * 0.5, 0)), (l, d, w), bevel_amount=0.0)
        create_beveled_box(bm, c + Vector((0, depth * 0.5, 0)), (w, d, l), bevel_amount=0.0)

# Build entire object inside a single BMESH
bm = bmesh.new()

# 1. Backplate Frame & Recessed Pocket
v0 = bm.verts.new((-0.38, 0.026,  0.10))
v1 = bm.verts.new(( 0.38, 0.026,  0.10))
v2 = bm.verts.new(( 0.38, 0.026, -0.10))
v3 = bm.verts.new((-0.38, 0.026, -0.10))

v4 = bm.verts.new((-0.33, 0.026,  0.065))
v5 = bm.verts.new(( 0.33, 0.026,  0.065))
v6 = bm.verts.new(( 0.33, 0.026, -0.065))
v7 = bm.verts.new((-0.33, 0.026, -0.065))

v8 = bm.verts.new((-0.33, 0.010,  0.065))
v9 = bm.verts.new(( 0.33, 0.010,  0.065))
v10 = bm.verts.new(( 0.33, 0.010, -0.065))
v11 = bm.verts.new((-0.33, 0.010, -0.065))

v12 = bm.verts.new((-0.38, 0.000,  0.10))
v13 = bm.verts.new(( 0.38, 0.000,  0.10))
v14 = bm.verts.new(( 0.38, 0.000, -0.10))
v15 = bm.verts.new((-0.38, 0.000, -0.10))

frame_faces = [
    # Front face border
    bm.faces.new([v0, v4, v5, v1]),
    bm.faces.new([v1, v5, v6, v2]),
    bm.faces.new([v2, v6, v7, v3]),
    bm.faces.new([v3, v7, v4, v0]),
    # Pocket inner walls
    bm.faces.new([v4, v8, v9, v5]),
    bm.faces.new([v5, v9, v10, v6]),
    bm.faces.new([v6, v10, v11, v7]),
    bm.faces.new([v7, v11, v8, v4]),
    # Outer sides
    bm.faces.new([v0, v1, v13, v12]),
    bm.faces.new([v1, v2, v14, v13]),
    bm.faces.new([v2, v3, v15, v14]),
    bm.faces.new([v3, v0, v12, v15]),
    # Back face
    bm.faces.new([v12, v13, v14, v15]),
]

bmesh.ops.recalc_face_normals(bm, faces=frame_faces)

# Bevel frame edges for smooth molded frame look
frame_edges = list({e for f in frame_faces for e in f.edges})
bmesh.ops.bevel(bm, geom=frame_edges, offset=0.003, segments=2, affect='EDGES')

# 2. Inner Panel Board (recessed inside pocket)
create_beveled_box(bm, center=(0, 0.014, 0), size=(0.656, 0.012, 0.126), bevel_amount=0.002)

# Decorative panel horizontal V-grooves
create_beveled_box(bm, center=(0, 0.020, 0.030), size=(0.62, 0.002, 0.003), bevel_amount=0.0)
create_beveled_box(bm, center=(0, 0.020, -0.030), size=(0.62, 0.002, 0.003), bevel_amount=0.0)

# 3. Wall Mounting Screws (Top left & right corners of rack frame)
add_cylinder(bm, center=(-0.35, 0.026, 0.075), radius=0.008, height=0.001, axis='Y', segments=16)
add_screw_head(bm, center=(-0.35, 0.0265, 0.075), radius=0.0055, depth=0.003, axis='Y')

add_cylinder(bm, center=(0.35, 0.026, 0.075), radius=0.008, height=0.001, axis='Y', segments=16)
add_screw_head(bm, center=(0.35, 0.0265, 0.075), radius=0.0055, depth=0.003, axis='Y')

# 4. Hook Assemblies (5 evenly spaced hooks along front panel)
hook_positions = [-0.27, -0.135, 0.0, 0.135, 0.27]

for x_pos in hook_positions:
    # Metal base bracket plate
    create_beveled_box(bm, center=(x_pos, 0.023, 0.0), size=(0.032, 0.006, 0.078), bevel_amount=0.002)
    
    # Bracket mounting rivets
    add_screw_head(bm, center=(x_pos, 0.026, 0.028), radius=0.003, depth=0.002, axis='Y')
    add_screw_head(bm, center=(x_pos, 0.026, -0.028), radius=0.003, depth=0.002, axis='Y')
    
    # Lower Hook Path & Geometry
    lower_ctrl_pts = [
        Vector((x_pos, 0.026, -0.008)),
        Vector((x_pos, 0.045, -0.028)),
        Vector((x_pos, 0.075, -0.058)),
        Vector((x_pos, 0.105, -0.052)),
        Vector((x_pos, 0.118, -0.022)),
        Vector((x_pos, 0.115,  0.002))
    ]
    lower_path = sample_catmull_rom(lower_ctrl_pts, num_samples_per_seg=6)
    
    n_lower = len(lower_path)
    r_lower = [0.006 - 0.0018 * (i / float(n_lower - 1)) for i in range(n_lower)]
    
    add_path_tube(bm, lower_path, r_lower, num_sides=12)
    add_sphere(bm, center=lower_path[-1], radius=0.0085, u_seg=14, v_seg=10)
    
    # Upper Hook Path & Geometry
    upper_ctrl_pts = [
        Vector((x_pos, 0.026, 0.010)),
        Vector((x_pos, 0.045, 0.032)),
        Vector((x_pos, 0.070, 0.058)),
        Vector((x_pos, 0.088, 0.072)),
        Vector((x_pos, 0.092, 0.065))
    ]
    upper_path = sample_catmull_rom(upper_ctrl_pts, num_samples_per_seg=6)
    
    n_upper = len(upper_path)
    r_upper = [0.0055 - 0.0017 * (i / float(n_upper - 1)) for i in range(n_upper)]
    
    add_path_tube(bm, upper_path, r_upper, num_sides=12)
    add_sphere(bm, center=upper_path[-1], radius=0.0075, u_seg=14, v_seg=10)

# Final clean-up and mesh creation
bmesh.ops.remove_doubles(bm, verts=bm.verts[:], dist=0.0001)
bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])

mesh = bpy.data.meshes.new("Wall_Hook_Rack_Mesh")
bm.to_mesh(mesh)
bm.free()

obj = bpy.data.objects.new("Wall_Hook_Rack", mesh)
bpy.context.collection.objects.link(obj)

bpy.context.view_layer.objects.active = obj
obj.select_set(True)

bpy.ops.object.shade_auto_smooth(angle=math.radians(40))
