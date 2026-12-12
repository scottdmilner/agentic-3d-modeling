import bpy
import bmesh
import math
from mathutils import Vector, Matrix

def clear_scene():
    if bpy.context.object and bpy.context.object.mode != 'OBJECT':
        bpy.ops.object.mode_set(mode='OBJECT')
    bpy.ops.object.select_all(action='SELECT')
    bpy.ops.object.delete(confirm=False)

def add_central_post_to_bmesh(bm, post_r, total_h):
    # Main post cylinder
    bmesh.ops.create_cone(
        bm, cap_ends=True, cap_tris=False, segments=36,
        radius1=post_r, radius2=post_r, depth=total_h,
        matrix=Matrix.Translation((0, 0, total_h / 2.0 - 0.1))
    )
    # Molded base pedestal
    bmesh.ops.create_cone(
        bm, cap_ends=True, cap_tris=False, segments=36,
        radius1=post_r + 0.14, radius2=post_r + 0.02, depth=0.18,
        matrix=Matrix.Translation((0, 0, 0.09 - 0.1))
    )
    bmesh.ops.create_cone(
        bm, cap_ends=True, cap_tris=False, segments=36,
        radius1=post_r + 0.16, radius2=post_r + 0.14, depth=0.04,
        matrix=Matrix.Translation((0, 0, 0.02 - 0.1))
    )
    # Finial / Top Cap
    cap_z = total_h - 0.1
    bmesh.ops.create_cone(
        bm, cap_ends=True, cap_tris=False, segments=36,
        radius1=post_r + 0.04, radius2=post_r + 0.04, depth=0.06,
        matrix=Matrix.Translation((0, 0, cap_z + 0.03))
    )
    bmesh.ops.create_cone(
        bm, cap_ends=True, cap_tris=False, segments=36,
        radius1=post_r + 0.06, radius2=post_r + 0.02, depth=0.05,
        matrix=Matrix.Translation((0, 0, cap_z + 0.085))
    )
    bmesh.ops.create_uvsphere(
        bm, u_segments=24, v_segments=16,
        radius=post_r + 0.03,
        matrix=Matrix.Translation((0, 0, cap_z + 0.17))
    )

def add_tread_to_bmesh(bm, M, post_r, outer_r, tread_angle, tread_thick, step_height):
    inner_r = post_r + 0.005
    n_arc = 10
    half_a = tread_angle / 2.0
    
    top_in, top_out, bot_in, bot_out = [], [], [], []
    
    for i in range(n_arc):
        t = i / (n_arc - 1)
        a = -half_a + t * tread_angle
        ca, sa = math.cos(a), math.sin(a)
        
        top_in.append(bm.verts.new(M @ Vector((inner_r * ca, inner_r * sa, 0))))
        top_out.append(bm.verts.new(M @ Vector((outer_r * ca, outer_r * sa, 0))))
        bot_in.append(bm.verts.new(M @ Vector((inner_r * ca, inner_r * sa, -tread_thick))))
        bot_out.append(bm.verts.new(M @ Vector((outer_r * ca, outer_r * sa, -tread_thick))))
        
    for i in range(n_arc - 1):
        bm.faces.new([top_in[i], top_out[i], top_out[i+1], top_in[i+1]])
        bm.faces.new([bot_in[i], bot_in[i+1], bot_out[i+1], bot_out[i]])
        bm.faces.new([top_out[i], bot_out[i], bot_out[i+1], top_out[i+1]])
        bm.faces.new([top_in[i], top_in[i+1], bot_in[i+1], bot_in[i]])
        
    bm.faces.new([top_in[0], bot_in[0], bot_out[0], top_out[0]])
    bm.faces.new([top_in[-1], top_out[-1], bot_out[-1], bot_in[-1]])
    
    # Collar sleeve around post
    collar_r = inner_r + 0.015
    collar_top_z = -tread_thick
    collar_bot_z = -step_height
    c_segs = 18
    
    col_top, col_bot = [], []
    for i in range(c_segs):
        a = i * (2.0 * math.pi / c_segs)
        ca, sa = math.cos(a), math.sin(a)
        col_top.append(bm.verts.new(M @ Vector((collar_r * ca, collar_r * sa, collar_top_z))))
        col_bot.append(bm.verts.new(M @ Vector((collar_r * ca, collar_r * sa, collar_bot_z))))
        
    for i in range(c_segs):
        ni = (i + 1) % c_segs
        bm.faces.new([col_top[i], col_top[ni], col_bot[ni], col_bot[i]])
        
    # Support bracket under tread
    b_thick = 0.03
    r_start = collar_r
    r_end = outer_r * 0.72
    
    v1_L = bm.verts.new(M @ Vector((r_start, -b_thick/2.0, collar_bot_z + 0.01)))
    v1_R = bm.verts.new(M @ Vector((r_start,  b_thick/2.0, collar_bot_z + 0.01)))
    v2_L = bm.verts.new(M @ Vector((r_end,   -b_thick/2.0, -tread_thick)))
    v2_R = bm.verts.new(M @ Vector((r_end,    b_thick/2.0, -tread_thick)))
    v3_L = bm.verts.new(M @ Vector((r_start, -b_thick/2.0, -tread_thick)))
    v3_R = bm.verts.new(M @ Vector((r_start,  b_thick/2.0, -tread_thick)))
    
    bm.faces.new([v1_L, v2_L, v3_L])
    bm.faces.new([v1_R, v3_R, v2_R])
    bm.faces.new([v1_L, v1_R, v2_R, v2_L])
    bm.faces.new([v2_L, v2_R, v3_R, v3_L])
    bm.faces.new([v3_L, v3_R, v1_R, v1_L])

def add_baluster_to_bmesh(bm, x, y, z_start, z_end, radius=0.014):
    height = z_end - z_start
    if height <= 0.08:
        return
    
    segments = 10
    profile = [
        (0.00, 1.4),
        (0.04, 1.4),
        (0.07, 1.0),
        (0.42, 0.65),
        (0.48, 1.25),
        (0.54, 0.65),
        (0.92, 1.0),
        (0.96, 1.4),
        (1.00, 1.4)
    ]
    
    rings = []
    for rel_z, r_fac in profile:
        zc = z_start + rel_z * height
        rc = radius * r_fac
        ring = []
        for i in range(segments):
            ang = i * (2.0 * math.pi / segments)
            vx = x + rc * math.cos(ang)
            vy = y + rc * math.sin(ang)
            ring.append(bm.verts.new((vx, vy, zc)))
        rings.append(ring)
        
    for r in range(len(profile) - 1):
        r1 = rings[r]
        r2 = rings[r+1]
        for i in range(segments):
            ni = (i + 1) % segments
            bm.faces.new([r1[i], r1[ni], r2[ni], r2[i]])

def add_tube_to_bmesh(bm, points, radius, segments=12):
    if len(points) < 2:
        return
    
    tangent = (points[1] - points[0]).normalized()
    up = Vector((0, 0, 1))
    if abs(tangent.z) > 0.9:
        up = Vector((1, 0, 0))
    normal = tangent.cross(up).normalized()
    binormal = tangent.cross(normal).normalized()
    
    rings = []
    for i in range(len(points)):
        p = points[i]
        if i < len(points) - 1:
            t_vec = (points[i+1] - p).normalized()
        else:
            t_vec = (p - points[i-1]).normalized()
            
        proj = normal - t_vec * normal.dot(t_vec)
        if proj.length > 1e-4:
            normal = proj.normalized()
        else:
            normal = t_vec.cross(up).normalized()
        binormal = t_vec.cross(normal).normalized()
        
        ring = []
        for s in range(segments):
            ang = s * (2.0 * math.pi / segments)
            v_pos = p + (math.cos(ang) * normal + math.sin(ang) * binormal) * radius
            ring.append(bm.verts.new(v_pos))
        rings.append(ring)
        
    for i in range(len(rings) - 1):
        r1 = rings[i]
        r2 = rings[i+1]
        for s in range(segments):
            ns = (s + 1) % segments
            bm.faces.new([r1[s], r1[ns], r2[ns], r2[s]])
            
    bm.faces.new(rings[0][::-1])
    bm.faces.new(rings[-1])

def build_spiral_staircase():
    clear_scene()
    
    num_steps = 32
    step_height = 0.135
    angle_inc = math.radians(14.0)
    post_r = 0.14
    outer_r = 1.35
    tread_thick = 0.045
    tread_angle = math.radians(16.5)
    rail_r = outer_r - 0.08
    handrail_h = 0.92
    midrail_h = 0.46
    
    bm = bmesh.new()
    
    # 1. Central Post & Decorative Top/Base
    add_central_post_to_bmesh(bm, post_r, num_steps * step_height + 0.4)
    
    # 2. Treads and Balusters
    for i in range(num_steps):
        z = i * step_height
        ang = i * angle_inc
        M = Matrix.Translation((0, 0, z)) @ Matrix.Rotation(ang, 4, 'Z')
        
        add_tread_to_bmesh(bm, M, post_r, outer_r, tread_angle, tread_thick, step_height)
        
        # 2 Balusters per step
        for offset in [-0.22, 0.22]:
            ang_b = ang + offset * tread_angle
            xb = rail_r * math.cos(ang_b)
            yb = rail_r * math.sin(ang_b)
            zb_start = z
            zb_end = (ang_b / angle_inc) * step_height + handrail_h
            add_baluster_to_bmesh(bm, xb, yb, zb_start, zb_end, radius=0.013)
            
    # 3. Handrail and Midrail Helical Tubes
    num_samples = num_steps * 8 + 16
    start_ang = -0.35 * angle_inc
    end_ang = (num_steps - 0.65) * angle_inc
    
    handrail_pts = []
    midrail_pts = []
    
    for i in range(num_samples + 1):
        t = i / float(num_samples)
        ang = start_ang + t * (end_ang - start_ang)
        
        # Base helix coordinates
        r_curr = rail_r
        z_base = (ang / angle_inc) * step_height
        
        # Bottom entry scroll curve
        if ang < 0:
            r_curr += 0.18 * (-ang)
            z_base -= 0.08 * (-ang)
            
        x = r_curr * math.cos(ang)
        y = r_curr * math.sin(ang)
        
        handrail_pts.append(Vector((x, y, z_base + handrail_h)))
        midrail_pts.append(Vector((x, y, z_base + midrail_h)))
        
    add_tube_to_bmesh(bm, handrail_pts, radius=0.028, segments=12)
    add_tube_to_bmesh(bm, midrail_pts, radius=0.016, segments=10)
    
    # Finalize BMesh and Mesh Object
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    
    mesh = bpy.data.meshes.new("SpiralStaircaseMesh")
    bm.to_mesh(mesh)
    bm.free()
    
    for p in mesh.polygons:
        p.use_smooth = True
        
    obj = bpy.data.objects.new("SpiralStaircase", mesh)
    bpy.context.collection.objects.link(obj)
    
    # Add subtle Bevel modifier for realistic highlights
    bevel_mod = obj.modifiers.new(name="Bevel", type='BEVEL')
    bevel_mod.width = 0.0025
    bevel_mod.segments = 2
    bevel_mod.limit_method = 'ANGLE'
    bevel_mod.angle_limit = math.radians(40.0)

build_spiral_staircase()