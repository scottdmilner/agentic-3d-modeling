import bpy
import bmesh
import math
from mathutils import Vector, Matrix, Quaternion

# Clear existing scene
if bpy.context.object and bpy.context.object.mode != 'OBJECT':
    bpy.ops.object.mode_set(mode='OBJECT')

bpy.ops.object.select_all(action='SELECT')
bpy.ops.object.delete(use_global=False)

for collection in [bpy.data.meshes, bpy.data.materials, bpy.data.textures, bpy.data.images]:
    for item in list(collection):
        collection.remove(item)

def create_disk_quad_patch(bm, r_outer, z_center, num_side=16, is_bottom=False):
    """
    Creates a quad grid patch of (num_side x num_side) quads mapped to a circle of radius r_outer.
    Returns the boundary vertices in counter-clockwise order.
    """
    N = num_side
    grid_verts = []
    
    for i in range(N + 1):
        row = []
        u = (i / N) * 2.0 - 1.0
        for j in range(N + 1):
            v = (j / N) * 2.0 - 1.0
            
            if abs(u) < 1e-9 and abs(v) < 1e-9:
                x, y = 0.0, 0.0
            else:
                x = u * math.sqrt(max(0.0, 1.0 - (v**2) / 2.0)) * r_outer
                y = v * math.sqrt(max(0.0, 1.0 - (u**2) / 2.0)) * r_outer
            
            if is_bottom:
                r_sq = x**2 + y**2
                z = z_center + 0.0002 * (r_sq / (r_outer**2))
            else:
                z = z_center
            
            vert = bm.verts.new((x, y, z))
            row.append(vert)
        grid_verts.append(row)
    
    # Create quad faces
    for i in range(N):
        for j in range(N):
            v1 = grid_verts[i][j]
            v2 = grid_verts[i+1][j]
            v3 = grid_verts[i+1][j+1]
            v4 = grid_verts[i][j+1]
            if is_bottom:
                bm.faces.new((v1, v4, v3, v2))
            else:
                bm.faces.new((v1, v2, v3, v4))
                
    # Extract boundary vertices CCW
    boundary = []
    for i in range(N):
        boundary.append(grid_verts[i][0])
    for j in range(N):
        boundary.append(grid_verts[N][j])
    for i in range(N, 0, -1):
        boundary.append(grid_verts[i][N])
    for j in range(N, 0, -1):
        boundary.append(grid_verts[0][j])
        
    return boundary

def create_quad_bolt(bm, center_x, center_y, center_z, radius=0.005, height=0.003):
    """Creates a 100% quad-topology cylinder fastener."""
    z_bot = center_z
    z_top = center_z + height
    
    bot_verts = []
    top_verts = []
    for k in range(8):
        angle = k * (math.tau / 8.0)
        cos_a = math.cos(angle)
        sin_a = math.sin(angle)
        
        bx = center_x + radius * cos_a
        by = center_y + radius * sin_a
        bot_verts.append(bm.verts.new((bx, by, z_bot)))
        top_verts.append(bm.verts.new((bx, by, z_top)))
        
    for k in range(8):
        k_next = (k + 1) % 8
        bm.faces.new((bot_verts[k], bot_verts[k_next], top_verts[k_next], top_verts[k]))
        
    # Top quad cap
    c_top = bm.verts.new((center_x, center_y, z_top))
    bm.faces.new((top_verts[0], top_verts[1], top_verts[2], c_top))
    bm.faces.new((top_verts[2], top_verts[3], top_verts[4], c_top))
    bm.faces.new((top_verts[4], top_verts[5], top_verts[6], c_top))
    bm.faces.new((top_verts[6], top_verts[7], top_verts[0], c_top))

    # Bottom quad cap
    c_bot = bm.verts.new((center_x, center_y, z_bot))
    bm.faces.new((bot_verts[0], c_bot, bot_verts[2], bot_verts[1]))
    bm.faces.new((bot_verts[2], c_bot, bot_verts[4], bot_verts[3]))
    bm.faces.new((bot_verts[4], c_bot, bot_verts[6], bot_verts[5]))
    bm.faces.new((bot_verts[6], c_bot, bot_verts[0], bot_verts[7]))

def create_quad_accent_ring(bm, radius=0.232, z_center=-0.0075, width=0.003, height=0.0015, segments=64):
    """Creates a smooth quad-mesh torus ring for border accenting."""
    r1 = radius - width / 2.0
    r2 = radius + width / 2.0
    z1 = z_center - height / 2.0
    z2 = z_center + height / 2.0
    
    sec_verts = []
    for i in range(segments):
        angle = i * (math.tau / segments)
        cos_a = math.cos(angle)
        sin_a = math.sin(angle)
        
        v_in_bot  = bm.verts.new((r1 * cos_a, r1 * sin_a, z1))
        v_out_bot = bm.verts.new((r2 * cos_a, r2 * sin_a, z1))
        v_out_top = bm.verts.new((r2 * cos_a, r2 * sin_a, z2))
        v_in_top  = bm.verts.new((r1 * cos_a, r1 * sin_a, z2))
        sec_verts.append((v_in_bot, v_out_bot, v_out_top, v_in_top))
        
    for i in range(segments):
        i_next = (i + 1) % segments
        s1 = sec_verts[i]
        s2 = sec_verts[i_next]
        
        bm.faces.new((s1[0], s2[0], s2[1], s1[1]))
        bm.faces.new((s1[1], s2[1], s2[2], s1[2]))
        bm.faces.new((s1[2], s2[2], s2[3], s1[3]))
        bm.faces.new((s1[3], s2[3], s2[0], s1[0]))

def build_flush_mount_light():
    bm = bmesh.new()

    r_inner = 0.080
    num_side = 16
    
    # 1. Top quad center patch
    top_boundary = create_disk_quad_patch(bm, r_outer=r_inner, z_center=0.025, num_side=num_side, is_bottom=False)
    
    # 2. Bottom quad center patch
    bottom_boundary = create_disk_quad_patch(bm, r_outer=r_inner, z_center=-0.0178, num_side=num_side, is_bottom=True)
    
    # Angular distribution matching top boundary
    angles = [math.atan2(v.co.y, v.co.x) for v in top_boundary]
    
    # 3. Concentric profile rings from top center to bottom center
    profile = [
        (0.120,  0.025),
        (0.160,  0.025),
        (0.160,  0.021),
        (0.240,  0.021),
        (0.245,  0.018),
        (0.245,  0.012),
        (0.250,  0.012),
        (0.252,  0.010),
        (0.252, -0.002),
        (0.250, -0.006),
        (0.235, -0.006),
        (0.230, -0.009),
        (0.225, -0.010),
        (0.180, -0.014),
        (0.110, -0.017),
    ]
    
    all_rings = [top_boundary]
    for r, z in profile:
        ring = []
        for ang in angles:
            x = r * math.cos(ang)
            y = r * math.sin(ang)
            ring.append(bm.verts.new((x, y, z)))
        all_rings.append(ring)
    all_rings.append(bottom_boundary)
    
    # Bridge concentric profile rings with continuous quad faces
    num_verts = len(angles)
    for k in range(len(all_rings) - 1):
        r1 = all_rings[k]
        r2 = all_rings[k + 1]
        for m in range(num_verts):
            m_next = (m + 1) % num_verts
            bm.faces.new((r1[m], r1[m_next], r2[m_next], r2[m]))
            
    # 4. Ventilation slots on upper rim
    num_vents = 24
    vent_r = 0.245
    vent_z = 0.015
    for i in range(num_vents):
        angle = i * (math.tau / num_vents)
        x = vent_r * math.cos(angle)
        y = vent_r * math.sin(angle)
        
        rot = Quaternion((0, 0, 1), angle)
        mat_trans = Matrix.Translation(Vector((x, y, vent_z)))
        mat_rot = rot.to_matrix().to_4x4()
        mat_scale = Matrix.Diagonal((0.004, 0.010, 0.003, 1.0))
        
        bmesh.ops.create_cube(
            bm,
            size=1.0,
            matrix=mat_trans @ mat_rot @ mat_scale
        )
        
    # 5. Quad ceiling mounting bolt fasteners
    num_bolts = 4
    bolt_r = 0.120
    bolt_z = 0.025
    for i in range(num_bolts):
        angle = i * (math.tau / num_bolts) + (math.pi / 4.0)
        bx = bolt_r * math.cos(angle)
        by = bolt_r * math.sin(angle)
        create_quad_bolt(bm, bx, by, bolt_z, radius=0.005, height=0.003)
        
    # 6. Concentric quad accent ring on diffuser border
    create_quad_accent_ring(bm, radius=0.232, z_center=-0.0075, width=0.003, height=0.0015, segments=64)
    
    # Normal orientation and clean topology validation
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-5)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    
    mesh = bpy.data.meshes.new("FlushMountCeilingLightMesh")
    bm.to_mesh(mesh)
    bm.free()
    
    obj = bpy.data.objects.new("FlushMountCeilingLight", mesh)
    bpy.context.collection.objects.link(obj)
    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)
    
    for poly in mesh.polygons:
        poly.use_smooth = True
        
    return obj

light_fixture = build_flush_mount_light()
