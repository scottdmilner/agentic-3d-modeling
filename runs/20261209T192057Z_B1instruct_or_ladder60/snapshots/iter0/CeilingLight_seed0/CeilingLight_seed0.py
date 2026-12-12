import bpy
import bmesh
import math
from mathutils import Vector

# Clear existing scene objects and meshes
for obj in list(bpy.data.objects):
    bpy.data.objects.remove(obj, do_unlink=True)
for mesh in list(bpy.data.meshes):
    bpy.data.meshes.remove(mesh, do_unlink=True)
for mat in list(bpy.data.materials):
    bpy.data.materials.remove(mat, do_unlink=True)

def cap_loop_with_quads(bm, vert_loop, reverse=False):
    """Fills an even-numbered vertex loop with 100% quads."""
    N = len(vert_loop)
    if N % 2 != 0 or N < 4:
        return
    verts = list(reversed(vert_loop)) if reverse else list(vert_loop)
    num_quads = N // 2 - 1
    for k in range(num_quads):
        v1 = verts[k]
        v2 = verts[k + 1]
        v3 = verts[N - 2 - k]
        v4 = verts[N - 1 - k]
        bm.faces.new((v1, v2, v3, v4))

def create_flush_mount_light_body():
    bm = bmesh.new()

    K = 12  # Grid divisions per side -> 4 * K = 48 boundary vertices
    r_inner = 0.08

    # 1. Create bottom quad grid center cap
    bot_grid_verts = {}
    for i in range(K + 1):
        for j in range(K + 1):
            u = -1.0 + 2.0 * i / K
            v = -1.0 + 2.0 * j / K
            
            # Map square to circle
            x = u * math.sqrt(1.0 - 0.5 * v * v) * r_inner
            y = v * math.sqrt(1.0 - 0.5 * u * u) * r_inner
            
            # Subtle smooth convex dome profile for bottom diffuser center
            d_norm = math.sqrt((x / r_inner)**2 + (y / r_inner)**2)
            z = -0.005 * (1.0 - 0.35 * d_norm**2)
            
            bot_grid_verts[(i, j)] = bm.verts.new((x, y, z))

    # Faces for bottom grid cap
    for i in range(K):
        for j in range(K):
            v1 = bot_grid_verts[(i, j)]
            v2 = bot_grid_verts[(i + 1, j)]
            v3 = bot_grid_verts[(i + 1, j + 1)]
            v4 = bot_grid_verts[(i, j + 1)]
            bm.faces.new((v1, v2, v3, v4))

    # Collect boundary vertices of bottom grid loop (CCW order)
    boundary_bot = []
    for i in range(K):
        boundary_bot.append(bot_grid_verts[(i, 0)])
    for j in range(K):
        boundary_bot.append(bot_grid_verts[(K, j)])
    for i in range(K, 0, -1):
        boundary_bot.append(bot_grid_verts[(i, K)])
    for j in range(K, 0, -1):
        boundary_bot.append(bot_grid_verts[(0, j)])

    num_boundary = len(boundary_bot)  # 48 boundary vertices

    # Continuous profile definition from bottom diffuser outward around body to top backplate
    # Each entry is (radius, z_height)
    profile = [
        (0.120, -0.003),  # Diffuser main curve
        (0.160, -0.001),  # Diffuser outer slope
        (0.198,  0.001),  # Diffuser outer seating edge
        (0.202,  0.004),  # Metallic inner bezel lip
        (0.205,  0.003),  # Shadow gap step
        (0.208,  0.006),  # Outer trim bezel chamfer
        (0.222,  0.008),  # Main outer housing bottom edge
        (0.222,  0.034),  # Thin side profile vertical outer wall
        (0.218,  0.039),  # Housing upper outer chamfer
        (0.202,  0.041),  # Ceiling flush interface ring
        (0.140,  0.041),  # Top mounting plate recessed step
        (0.080,  0.041),  # Top inner center boundary
    ]

    current_ring = boundary_bot

    for r_target, z_target in profile:
        next_ring = []
        for idx, v in enumerate(current_ring):
            ang = math.atan2(v.co.y, v.co.x)
            x = r_target * math.cos(ang)
            y = r_target * math.sin(ang)
            z = z_target
            next_ring.append(bm.verts.new((x, y, z)))

        for idx in range(num_boundary):
            idx_next = (idx + 1) % num_boundary
            v1 = current_ring[idx]
            v2 = current_ring[idx_next]
            v3 = next_ring[idx_next]
            v4 = next_ring[idx]
            bm.faces.new((v1, v2, v3, v4))

        current_ring = next_ring

    # 2. Close top backplate with matching quad grid cap
    top_grid_verts = {}
    for i in range(K + 1):
        for j in range(K + 1):
            u = -1.0 + 2.0 * i / K
            v = -1.0 + 2.0 * j / K
            x = u * math.sqrt(1.0 - 0.5 * v * v) * r_inner
            y = v * math.sqrt(1.0 - 0.5 * u * u) * r_inner
            top_grid_verts[(i, j)] = bm.verts.new((x, y, 0.041))

    top_boundary_keys = []
    for i in range(K):
        top_boundary_keys.append((i, 0))
    for j in range(K):
        top_boundary_keys.append((K, j))
    for i in range(K, 0, -1):
        top_boundary_keys.append((i, K))
    for j in range(K, 0, -1):
        top_boundary_keys.append((0, j))

    # Reuse existing boundary verts for seamless connection
    for idx, key in enumerate(top_boundary_keys):
        bm.verts.remove(top_grid_verts[key])
        top_grid_verts[key] = current_ring[idx]

    for i in range(K):
        for j in range(K):
            v1 = top_grid_verts[(i, j)]
            v2 = top_grid_verts[(i + 1, j)]
            v3 = top_grid_verts[(i + 1, j + 1)]
            v4 = top_grid_verts[(i, j + 1)]
            bm.faces.new((v1, v4, v3, v2))

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.normal_update()

    mesh = bpy.data.meshes.new("LightBody_Mesh")
    bm.to_mesh(mesh)
    bm.free()

    light_obj = bpy.data.objects.new("FlushMountLight", mesh)
    bpy.context.collection.objects.link(light_obj)
    return light_obj

def create_mounting_bracket():
    bm = bmesh.new()

    # Central ceiling crossbar bracket
    length, width, thickness = 0.20, 0.032, 0.003
    z_center = 0.043

    res_x, res_y = 10, 4
    x_vals = [-length/2.0 + (length * i / res_x) for i in range(res_x + 1)]
    y_vals = [-width/2.0 + (width * j / res_y) for j in range(res_y + 1)]

    v_bot, v_top = {}, {}
    for i, x in enumerate(x_vals):
        for j, y in enumerate(y_vals):
            v_bot[(i, j)] = bm.verts.new((x, y, z_center - thickness/2.0))
            v_top[(i, j)] = bm.verts.new((x, y, z_center + thickness/2.0))

    for i in range(res_x):
        for j in range(res_y):
            bm.faces.new((v_bot[(i, j)], v_bot[(i+1, j)], v_bot[(i+1, j+1)], v_bot[(i, j+1)]))
            bm.faces.new((v_top[(i, j)], v_top[(i, j+1)], v_top[(i+1, j+1)], v_top[(i+1, j)]))

    for i in range(res_x):
        bm.faces.new((v_bot[(i, 0)], v_top[(i, 0)], v_top[(i+1, 0)], v_bot[(i+1, 0)]))
        bm.faces.new((v_bot[(i, res_y)], v_bot[(i+1, res_y)], v_top[(i+1, res_y)], v_top[(i, res_y)]))

    for j in range(res_y):
        bm.faces.new((v_bot[(0, j)], v_bot[(0, j+1)], v_top[(0, j+1)], v_top[(0, j)]))
        bm.faces.new((v_bot[(res_x, j)], v_top[(res_x, j)], v_top[(res_x, j+1)], v_bot[(res_x, j+1)]))

    # Wiring conduit collar ring
    collar_r = 0.016
    collar_h = 0.008
    z_collar_base = z_center + thickness/2.0
    segs = 16

    ring_bot = []
    ring_top = []
    for s in range(segs):
        ang = 2 * math.pi * s / segs
        cx = collar_r * math.cos(ang)
        cy = collar_r * math.sin(ang)
        ring_bot.append(bm.verts.new((cx, cy, z_collar_base)))
        ring_top.append(bm.verts.new((cx, cy, z_collar_base + collar_h)))

    for s in range(segs):
        s_next = (s + 1) % segs
        bm.faces.new((ring_bot[s], ring_top[s], ring_top[s_next], ring_bot[s_next]))

    cap_loop_with_quads(bm, ring_top, reverse=False)

    # Mounting studs
    for x_sign in [-1, 1]:
        stud_x = x_sign * 0.075
        stud_r = 0.003
        stud_h = 0.010
        s_bot, s_top = [], []
        for s in range(12):
            ang = 2 * math.pi * s / 12
            sx = stud_x + stud_r * math.cos(ang)
            sy = stud_r * math.sin(ang)
            s_bot.append(bm.verts.new((sx, sy, z_collar_base)))
            s_top.append(bm.verts.new((sx, sy, z_collar_base + stud_h)))

        for s in range(12):
            s_next = (s + 1) % 12
            bm.faces.new((s_bot[s], s_top[s], s_top[s_next], s_bot[s_next]))

        cap_loop_with_quads(bm, s_top, reverse=False)

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.normal_update()

    mesh = bpy.data.meshes.new("MountingBracket_Mesh")
    bm.to_mesh(mesh)
    bm.free()

    bracket_obj = bpy.data.objects.new("MountingBracket", mesh)
    bpy.context.collection.objects.link(bracket_obj)
    return bracket_obj

def create_side_fasteners():
    bm = bmesh.new()
    num_screws = 3
    segs = 10

    for i in range(num_screws):
        angle = (2 * math.pi * i) / num_screws + (math.pi / 6)
        r = 0.2225
        z = 0.022
        
        normal = Vector((math.cos(angle), math.sin(angle), 0))
        tangent = Vector((-math.sin(angle), math.cos(angle), 0))
        up = Vector((0, 0, 1))
        
        center_base = Vector((r * math.cos(angle), r * math.sin(angle), z))
        center_tip = center_base + normal * 0.0025
        
        r_screw = 0.002
        ring_base, ring_tip = [], []
        for s in range(segs):
            a = 2 * math.pi * s / segs
            offset = tangent * (r_screw * math.cos(a)) + up * (r_screw * math.sin(a))
            ring_base.append(bm.verts.new(center_base + offset))
            ring_tip.append(bm.verts.new(center_tip + offset))

        for s in range(segs):
            s_next = (s + 1) % segs
            bm.faces.new((ring_base[s], ring_tip[s], ring_tip[s_next], ring_base[s_next]))

        cap_loop_with_quads(bm, ring_tip, reverse=False)

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.normal_update()

    mesh = bpy.data.meshes.new("Fasteners_Mesh")
    bm.to_mesh(mesh)
    bm.free()

    fastener_obj = bpy.data.objects.new("Fasteners", mesh)
    bpy.context.collection.objects.link(fastener_obj)
    return fastener_obj

def main():
    light_obj = create_flush_mount_light_body()
    bracket_obj = create_mounting_bracket()
    fastener_obj = create_side_fasteners()

    # Join into a single mesh object
    bpy.ops.object.select_all(action='DESELECT')
    light_obj.select_set(True)
    bracket_obj.select_set(True)
    fastener_obj.select_set(True)
    bpy.context.view_layer.objects.active = light_obj
    bpy.ops.object.join()

    # Apply smooth shading across clean quad faces
    for poly in light_obj.data.polygons:
        poly.use_smooth = True

    light_obj.location = (0, 0, 0)

main()
