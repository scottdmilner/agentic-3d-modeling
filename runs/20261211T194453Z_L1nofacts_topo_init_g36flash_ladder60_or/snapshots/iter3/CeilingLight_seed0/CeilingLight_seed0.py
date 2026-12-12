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

def create_quad_bolt(bm, center_x, center_y, center_z, radius=0.005, height=0.003):
    """Creates a 100% quad-topology cylinder fastener on top mounting plate."""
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
        
    c_top = bm.verts.new((center_x, center_y, z_top))
    bm.faces.new((top_verts[0], top_verts[1], top_verts[2], c_top))
    bm.faces.new((top_verts[2], top_verts[3], top_verts[4], c_top))
    bm.faces.new((top_verts[4], top_verts[5], top_verts[6], c_top))
    bm.faces.new((top_verts[6], top_verts[7], top_verts[0], c_top))

    c_bot = bm.verts.new((center_x, center_y, z_bot))
    bm.faces.new((bot_verts[0], c_bot, bot_verts[2], bot_verts[1]))
    bm.faces.new((bot_verts[2], c_bot, bot_verts[4], bot_verts[3]))
    bm.faces.new((bot_verts[4], c_bot, bot_verts[6], bot_verts[5]))
    bm.faces.new((bot_verts[6], c_bot, bot_verts[0], bot_verts[7]))

def create_quad_accent_ring(bm, radius=0.252, z_center=-0.009, width=0.004, height=0.002, segments=96):
    """Creates a smooth metallic trim accent torus ring defining bezel frame boundary."""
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
    segments = 96

    # Cross-sectional profile defining ceiling mounting base, outer metal bezel/frame, retaining lip, and diffuser surface
    profile = [
        # Top ceiling mount plate (center to outer flange)
        (0.000,  0.025),
        (0.060,  0.025),
        (0.120,  0.025),
        (0.180,  0.025),
        (0.220,  0.025),
        (0.225,  0.020),  # Inward step for top mounting shadow gap
        (0.260,  0.020),  # Outer rim shoulder
        # Outer Metallic Frame Rim / Bezel Outer Profile
        (0.268,  0.018),  # Bezel top outer chamfer
        (0.270,  0.012),  # Bezel vertical outer wall top
        (0.270, -0.002),  # Bezel vertical outer wall middle
        (0.270, -0.008),  # Bezel vertical outer wall bottom
        (0.266, -0.012),  # Lower bezel bottom bevel
        (0.252, -0.012),  # Lower bezel inward retaining lip face
        (0.248, -0.007),  # Bezel inner recess step / diffuser retaining rim
        # Recessed Smooth White Diffuser Surface (slight shallow convex dome)
        (0.245, -0.008),  # Diffuser outer boundary
        (0.210, -0.011),
        (0.160, -0.014),
        (0.110, -0.016),
        (0.060, -0.0175),
        (0.000, -0.018),  # Diffuser bottom apex center
    ]

    # Generate rotational geometry for profile rings
    ring_verts = []
    
    for r, z in profile:
        if abs(r) < 1e-6:
            # Single central vertex for center top/bottom points
            v = bm.verts.new((0.0, 0.0, z))
            ring_verts.append([v] * segments)
        else:
            ring = []
            for i in range(segments):
                angle = i * (math.tau / segments)
                x = r * math.cos(angle)
                y = r * math.sin(angle)
                ring.append(bm.verts.new((x, y, z)))
            ring_verts.append(ring)

    # Bridge profile rings to create smooth 3D housing surface
    for k in range(len(profile) - 1):
        r1, z1 = profile[k]
        r2, z2 = profile[k+1]
        
        ring_a = ring_verts[k]
        ring_b = ring_verts[k+1]
        
        if abs(r1) < 1e-6:
            # Triangle fan cap for top center
            v_center = ring_a[0]
            for i in range(segments):
                i_next = (i + 1) % segments
                bm.faces.new((v_center, ring_b[i], ring_b[i_next]))
        elif abs(r2) < 1e-6:
            # Triangle fan cap for bottom center
            v_center = ring_b[0]
            for i in range(segments):
                i_next = (i + 1) % segments
                bm.faces.new((v_center, ring_a[i_next], ring_a[i]))
        else:
            # Standard quad strip between concentric rings
            for i in range(segments):
                i_next = (i + 1) % segments
                bm.faces.new((ring_a[i], ring_a[i_next], ring_b[i_next], ring_b[i]))

    # Add ventilation slots along upper bezel shoulder
    num_vents = 32
    vent_r = 0.252
    vent_z = 0.019
    for i in range(num_vents):
        angle = i * (math.tau / num_vents)
        x = vent_r * math.cos(angle)
        y = vent_r * math.sin(angle)
        
        rot = Quaternion((0, 0, 1), angle)
        mat_trans = Matrix.Translation(Vector((x, y, vent_z)))
        mat_rot = rot.to_matrix().to_4x4()
        mat_scale = Matrix.Diagonal((0.003, 0.008, 0.002, 1.0))
        
        bmesh.ops.create_cube(
            bm,
            size=1.0,
            matrix=mat_trans @ mat_rot @ mat_scale
        )

    # Ceiling mounting bolts on backplate
    num_bolts = 4
    bolt_r = 0.140
    bolt_z = 0.025
    for i in range(num_bolts):
        angle = i * (math.tau / num_bolts) + (math.pi / 4.0)
        bx = bolt_r * math.cos(angle)
        by = bolt_r * math.sin(angle)
        create_quad_bolt(bm, bx, by, bolt_z, radius=0.006, height=0.003)

    # Accent trim ring around bezel/diffuser junction frame
    create_quad_accent_ring(bm, radius=0.252, z_center=-0.009, width=0.004, height=0.002, segments=segments)

    # Clean topology and calculate normals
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
