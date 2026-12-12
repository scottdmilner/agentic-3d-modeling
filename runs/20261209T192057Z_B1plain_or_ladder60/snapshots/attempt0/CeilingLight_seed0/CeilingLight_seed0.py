import bpy
import bmesh
import math
from mathutils import Vector, Matrix

# Clear all existing scene objects
bpy.ops.wm.read_factory_settings(use_empty=True)

# Create main mesh and object
mesh = bpy.data.meshes.new("FlushMountCeilingLightMesh")
obj = bpy.data.objects.new("FlushMountCeilingLight", mesh)

# Link object to current collection
scene = bpy.context.scene
scene.collection.objects.link(obj)

# Make active
bpy.context.view_layer.objects.active = obj
obj.select_set(True)

bm = bmesh.new()

def add_revolved_profile(bm, profile, segments=64):
    """Revolves a closed 2D profile (r, z) around the Z-axis."""
    num_p = len(profile)
    grid = []
    for i in range(segments):
        angle = (2.0 * math.pi * i) / segments
        ca, sa = math.cos(angle), math.sin(angle)
        col = []
        for r, z in profile:
            v = bm.verts.new((r * ca, r * sa, z))
            col.append(v)
        grid.append(col)
        
    for i in range(segments):
        i_next = (i + 1) % segments
        for j in range(num_p):
            j_next = (j + 1) % num_p
            v1 = grid[i][j]
            v2 = grid[i_next][j]
            v3 = grid[i_next][j_next]
            v4 = grid[i][j_next]
            f = bm.faces.new((v1, v2, v3, v4))
            f.smooth = True

def add_diffuser(bm, radius=0.235, center_drop=0.005, thickness=0.007, segments=64, r_steps=10):
    """Creates a smooth, shallow domed diffuser disc."""
    bottom_rings = []
    top_rings = []
    
    z_edge_bot = 0.002
    z_bot_center = z_edge_bot - center_drop
    z_edge_top = z_edge_bot + thickness
    z_top_center = z_bot_center + thickness
    
    for ring_i in range(r_steps + 1):
        t = ring_i / r_steps
        r = radius * t
        z_bot = z_bot_center + (z_edge_bot - z_bot_center) * (t**2)
        z_top = z_top_center + (z_edge_top - z_top_center) * (t**2)
        
        if ring_i == 0:
            v_bot = bm.verts.new((0.0, 0.0, z_bot))
            v_top = bm.verts.new((0.0, 0.0, z_top))
            bottom_rings.append([v_bot])
            top_rings.append([v_top])
        else:
            b_ring = []
            t_ring = []
            for seg in range(segments):
                angle = (2.0 * math.pi * seg) / segments
                x = r * math.cos(angle)
                y = r * math.sin(angle)
                b_ring.append(bm.verts.new((x, y, z_bot)))
                t_ring.append(bm.verts.new((x, y, z_top)))
            bottom_rings.append(b_ring)
            top_rings.append(t_ring)
            
    # Bottom faces
    v_bot_center = bottom_rings[0][0]
    for seg in range(segments):
        seg_next = (seg + 1) % segments
        f = bm.faces.new((v_bot_center, bottom_rings[1][seg_next], bottom_rings[1][seg]))
        f.smooth = True
        
    for ring_i in range(1, r_steps):
        r_curr = bottom_rings[ring_i]
        r_next = bottom_rings[ring_i + 1]
        for seg in range(segments):
            s_next = (seg + 1) % segments
            f = bm.faces.new((r_curr[seg], r_curr[s_next], r_next[s_next], r_next[seg]))
            f.smooth = True
            
    # Top faces
    v_top_center = top_rings[0][0]
    for seg in range(segments):
        seg_next = (seg + 1) % segments
        f = bm.faces.new((v_top_center, top_rings[1][seg], top_rings[1][seg_next]))
        f.smooth = True
        
    for ring_i in range(1, r_steps):
        r_curr = top_rings[ring_i]
        r_next = top_rings[ring_i + 1]
        for seg in range(segments):
            s_next = (seg + 1) % segments
            f = bm.faces.new((r_curr[seg], r_next[seg], r_next[s_next], r_curr[s_next]))
            f.smooth = True
            
    # Rim connecting bottom and top outer rings
    outer_bot = bottom_rings[r_steps]
    outer_top = top_rings[r_steps]
    for seg in range(segments):
        s_next = (seg + 1) % segments
        f = bm.faces.new((outer_bot[seg], outer_bot[s_next], outer_top[s_next], outer_top[seg]))
        f.smooth = True

def add_tube(bm, points, radius=0.0025, sides=12):
    """Generates a tube along a path of 3D points."""
    if len(points) < 2:
        return
    rings = []
    for i, pt in enumerate(points):
        if i == 0:
            tangent = (points[1] - points[0]).normalized()
        elif i == len(points) - 1:
            tangent = (points[-1] - points[-2]).normalized()
        else:
            tangent = (points[i+1] - points[i-1]).normalized()
            
        up = Vector((0, 0, 1)) if abs(tangent.z) < 0.9 else Vector((1, 0, 0))
        normal = tangent.cross(up).normalized()
        binormal = tangent.cross(normal).normalized()
        
        ring = []
        for s in range(sides):
            angle = 2.0 * math.pi * s / sides
            offset = normal * (math.cos(angle) * radius) + binormal * (math.sin(angle) * radius)
            v = bm.verts.new(pt + offset)
            ring.append(v)
        rings.append(ring)
        
    for i in range(len(points) - 1):
        r1 = rings[i]
        r2 = rings[i+1]
        for s in range(sides):
            s_next = (s + 1) % sides
            f = bm.faces.new((r1[s], r1[s_next], r2[s_next], r2[s]))
            f.smooth = True
            
    bm.faces.new(reversed(rings[0]))
    bm.faces.new(rings[-1])

def add_hex_nut(bm, center, radius=0.020, height=0.006):
    """Adds a 6-sided hex nut structure."""
    sides = 6
    bot_ring, top_ring = [], []
    z_bot, z_top = center.z, center.z + height
    for i in range(sides):
        angle = (2.0 * math.pi * i) / sides + math.pi / 6
        x = center.x + radius * math.cos(angle)
        y = center.y + radius * math.sin(angle)
        bot_ring.append(bm.verts.new((x, y, z_bot)))
        top_ring.append(bm.verts.new((x, y, z_top)))
        
    for i in range(sides):
        i_next = (i + 1) % sides
        bm.faces.new((bot_ring[i], bot_ring[i_next], top_ring[i_next], top_ring[i]))
        
    bm.faces.new(reversed(top_ring))
    bm.faces.new(bot_ring)

def add_screw_head(bm, location, normal=Vector((0, 0, 1)), radius=0.004, height=0.002):
    """Adds a small domed screw head fastener."""
    up = Vector((0, 0, 1))
    if abs(normal.dot(up)) > 0.99:
        rot = Matrix.Identity(3) if normal.z > 0 else Matrix.Scale(-1, 3)
    else:
        axis = up.cross(normal).normalized()
        angle = math.acos(normal.dot(up))
        rot = Matrix.Rotation(-angle, 3, axis)
        
    sides = 12
    base_ring, top_ring = [], []
    for i in range(sides):
        a = 2.0 * math.pi * i / sides
        p_base = Vector((radius * math.cos(a), radius * math.sin(a), 0))
        p_top = Vector((radius * 0.6 * math.cos(a), radius * 0.6 * math.sin(a), height))
        v_b = bm.verts.new(location + rot @ p_base)
        v_t = bm.verts.new(location + rot @ p_top)
        base_ring.append(v_b)
        top_ring.append(v_t)
        
    for i in range(sides):
        i_next = (i + 1) % sides
        f = bm.faces.new((base_ring[i], base_ring[i_next], top_ring[i_next], top_ring[i]))
        f.smooth = True
        
    bm.faces.new(top_ring)

def add_mounting_clips(bm, radius=0.245, z_pos=0.035, count=4):
    """Adds perimeter leaf spring mounting brackets."""
    for k in range(count):
        angle = k * (2.0 * math.pi / count) + math.pi / 4
        rot = Matrix.Rotation(angle, 3, 'Z')
        
        clip_pts = [
            Vector((radius - 0.010, 0, z_pos)),
            Vector((radius + 0.005, 0, z_pos + 0.002)),
            Vector((radius + 0.012, 0, z_pos - 0.015)),
            Vector((radius + 0.008, 0, z_pos - 0.022)),
            Vector((radius + 0.002, 0, z_pos - 0.020))
        ]
        
        half_w = 0.008
        left_verts, right_verts = [], []
        
        for pt in clip_pts:
            p_left = Vector((pt.x, -half_w, pt.z))
            p_right = Vector((pt.x, half_w, pt.z))
            left_verts.append(bm.verts.new(rot @ p_left))
            right_verts.append(bm.verts.new(rot @ p_right))
            
        for i in range(len(clip_pts) - 1):
            bm.faces.new((left_verts[i], right_verts[i], right_verts[i+1], left_verts[i+1]))
            
        base_loc = rot @ Vector((radius - 0.005, 0, z_pos + 0.001))
        add_screw_head(bm, base_loc, normal=Vector((0, 0, 1)), radius=0.003, height=0.0015)

# 1. Main Outer Metallic Housing & Trim Ring
profile_trim = [
    (0.180, 0.036),
    (0.246, 0.036),
    (0.250, 0.034),
    (0.250, 0.010),
    (0.248, 0.000),
    (0.238, 0.000),
    (0.235, 0.004),
    (0.235, 0.012),
    (0.225, 0.014),
    (0.225, 0.032),
    (0.180, 0.034),
]
add_revolved_profile(bm, profile_trim, segments=64)

# 2. Smooth White Diffuser Pan
add_diffuser(bm, radius=0.235, center_drop=0.005, thickness=0.007, segments=64, r_steps=10)

# 3. Ceiling Backplate with Concentric Stiffening Ridges
profile_backplate = [
    (0.020, 0.036),
    (0.080, 0.036),
    (0.083, 0.038),
    (0.086, 0.036),
    (0.140, 0.036),
    (0.143, 0.038),
    (0.146, 0.036),
    (0.180, 0.036),
    (0.180, 0.034),
    (0.020, 0.034),
]
add_revolved_profile(bm, profile_backplate, segments=48)

# 4. Radial Heat Sink Fins on Upper Housing Face
fin_count = 24
for i in range(fin_count):
    a = i * (2.0 * math.pi / fin_count)
    rot = Matrix.Rotation(a, 3, 'Z')
    
    r_in, r_out = 0.060, 0.170
    z_b, z_t = 0.036, 0.044
    w = 0.0015
    
    v1 = bm.verts.new(rot @ Vector((r_in, -w, z_b)))
    v2 = bm.verts.new(rot @ Vector((r_out, -w, z_b)))
    v3 = bm.verts.new(rot @ Vector((r_out, w, z_b)))
    v4 = bm.verts.new(rot @ Vector((r_in, w, z_b)))
    
    v5 = bm.verts.new(rot @ Vector((r_in, -w, z_t)))
    v6 = bm.verts.new(rot @ Vector((r_out, -w, z_t)))
    v7 = bm.verts.new(rot @ Vector((r_out, w, z_t)))
    v8 = bm.verts.new(rot @ Vector((r_in, w, z_t)))
    
    bm.faces.new((v1, v2, v3, v4))
    bm.faces.new((v5, v8, v7, v6))
    bm.faces.new((v1, v5, v6, v2))
    bm.faces.new((v2, v6, v7, v3))
    bm.faces.new((v3, v7, v8, v4))
    bm.faces.new((v4, v8, v5, v1))

# 5. Central Wiring Conduit Nipple & Retaining Hex Nut
profile_nipple = [
    (0.014, 0.036),
    (0.016, 0.038),
    (0.016, 0.054),
    (0.018, 0.055),
    (0.018, 0.058),
    (0.012, 0.058),
    (0.012, 0.036),
]
add_revolved_profile(bm, profile_nipple, segments=24)
add_hex_nut(bm, Vector((0, 0, 0.036)), radius=0.022, height=0.005)

# 6. Electrical Wire Leads Exiting Junction Box
wire1_pts = [
    Vector((0.003, 0, 0.058)),
    Vector((0.015, 0.010, 0.068)),
    Vector((0.040, 0.025, 0.078)),
    Vector((0.075, 0.035, 0.072)),
]
add_tube(bm, wire1_pts, radius=0.003, sides=12)

wire2_pts = [
    Vector((-0.003, 0, 0.058)),
    Vector((-0.015, -0.010, 0.068)),
    Vector((-0.040, -0.025, 0.078)),
    Vector((-0.075, -0.035, 0.072)),
]
add_tube(bm, wire2_pts, radius=0.003, sides=12)

wire3_pts = [
    Vector((0, -0.004, 0.058)),
    Vector((0.005, -0.020, 0.065)),
    Vector((0.025, -0.045, 0.060)),
    Vector((0.050, -0.055, 0.052)),
]
add_tube(bm, wire3_pts, radius=0.002, sides=10)

# 7. Mounting Fasteners on Backplate
for i in range(4):
    a = i * (math.pi / 2) + math.pi / 4
    loc = Vector((0.110 * math.cos(a), 0.110 * math.sin(a), 0.036))
    add_screw_head(bm, loc, normal=Vector((0, 0, 1)), radius=0.0045, height=0.002)

# 8. Spring Retention Clips
add_mounting_clips(bm, radius=0.245, z_pos=0.035, count=4)

# 9. Perimeter Ceiling Compression Gasket
profile_gasket = [
    (0.246, 0.036),
    (0.250, 0.036),
    (0.250, 0.038),
    (0.246, 0.038),
]
add_revolved_profile(bm, profile_gasket, segments=64)

# Finalize BMesh geometry into Mesh object
bm.to_mesh(mesh)
bm.free()

# Apply smooth angle modifier for clean transitions
try:
    bpy.ops.object.modifier_add(type='SMOOTH_BY_ANGLE')
except Exception:
    pass

mesh.update()