import math
import random
import bmesh
import bpy
from mathutils import Matrix, Vector

# Clear existing scene
if bpy.context.object:
    bpy.ops.object.mode_set(mode='OBJECT')
bpy.ops.object.select_all(action='SELECT')
bpy.ops.object.delete(use_global=False)
bpy.context.scene.cursor.location = (0, 0, 0)

def add_pot_to_bmesh(bm):
    r_top = 0.17
    r_bot = 0.125
    h_pot = 0.30
    wall_t = 0.016
    rim_h = 0.025
    segments = 40

    profile = [
        (0.0, 0.0),
        (r_bot, 0.0),
        (r_top, h_pot - rim_h),
        (r_top + 0.006, h_pot - rim_h * 0.5),
        (r_top, h_pot),
        (r_top - wall_t, h_pot),
        (r_top - wall_t, h_pot - rim_h),
        (r_bot - wall_t, 0.025),
        (0.0, 0.025)
    ]

    rings = []
    for r, z in profile:
        if r == 0.0:
            v = bm.verts.new((0.0, 0.0, z))
            rings.append([v])
        else:
            ring = []
            for s in range(segments):
                angle = s * (2.0 * math.pi / segments)
                x = r * math.cos(angle)
                y = r * math.sin(angle)
                v = bm.verts.new((x, y, z))
                ring.append(v)
            rings.append(ring)

    for i in range(len(rings) - 1):
        r1 = rings[i]
        r2 = rings[i + 1]

        if len(r1) == 1 and len(r2) > 1:
            center_v = r1[0]
            for s in range(segments):
                v1 = r2[s]
                v2 = r2[(s + 1) % segments]
                bm.faces.new([center_v, v1, v2])
        elif len(r1) > 1 and len(r2) == 1:
            center_v = r2[0]
            for s in range(segments):
                v1 = r1[s]
                v2 = r1[(s + 1) % segments]
                bm.faces.new([center_v, v2, v1])
        elif len(r1) > 1 and len(r2) > 1:
            for s in range(segments):
                v1 = r1[s]
                v2 = r1[(s + 1) % segments]
                v3 = r2[(s + 1) % segments]
                v4 = r2[s]
                bm.faces.new([v1, v2, v3, v4])

def add_soil_to_bmesh(bm):
    r_soil = 0.153
    z_soil = 0.265
    rings_cnt = 6
    segments = 36

    random.seed(42)

    center_v = bm.verts.new((0.0, 0.0, z_soil + 0.01))
    prev_ring = [center_v]

    for r_i in range(1, rings_cnt + 1):
        frac = r_i / rings_cnt
        r = frac * r_soil
        z_dome = z_soil + 0.01 * (1.0 - frac * frac)

        ring = []
        for s in range(segments):
            angle = s * (2.0 * math.pi / segments)
            noise_r = (random.random() - 0.5) * 0.004
            noise_z = (random.random() - 0.5) * 0.003
            x = (r + noise_r) * math.cos(angle)
            y = (r + noise_r) * math.sin(angle)
            z = z_dome + noise_z
            v = bm.verts.new((x, y, z))
            ring.append(v)

        if len(prev_ring) == 1:
            for s in range(segments):
                v1 = ring[s]
                v2 = ring[(s + 1) % segments]
                bm.faces.new([center_v, v1, v2])
        else:
            for s in range(segments):
                v1 = prev_ring[s]
                v2 = prev_ring[(s + 1) % segments]
                v3 = ring[(s + 1) % segments]
                v4 = ring[s]
                bm.faces.new([v1, v2, v3, v4])

        prev_ring = ring

def add_leaf_to_bmesh(bm, base_pos, azimuth_rad, height, max_w, max_th, lean_deg, twist_deg, scurve_factor, seed_val):
    random.seed(seed_val)
    num_height_steps = 32
    num_profile_pts = 8

    rad_dir = Vector((math.cos(azimuth_rad), math.sin(azimuth_rad), 0.0))

    spine_pts = []
    lean_rad = math.radians(lean_deg)

    for i in range(num_height_steps + 1):
        t = i / num_height_steps
        z = base_pos.z + t * height

        disp = math.sin(t * math.pi * 0.5) * math.tan(lean_rad) * height + math.sin(t * math.pi) * 0.025 * scurve_factor
        pos = Vector((base_pos.x, base_pos.y, z)) + rad_dir * disp
        spine_pts.append((t, pos))

    ring_verts_list = []

    for i in range(num_height_steps + 1):
        t, pos = spine_pts[i]

        if i < num_height_steps:
            tangent = (spine_pts[i + 1][1] - pos).normalized()
        else:
            tangent = (pos - spine_pts[i - 1][1]).normalized()

        z_loc = tangent
        x_loc = rad_dir.cross(z_loc)
        if x_loc.length < 1e-4:
            x_loc = Vector((1.0, 0.0, 0.0)).cross(z_loc)
        x_loc.normalize()
        y_loc = z_loc.cross(x_loc).normalized()

        twist_rad = math.radians(twist_deg * (t ** 0.9))
        rot_m = Matrix.Rotation(twist_rad, 3, z_loc)
        x_loc = rot_m @ x_loc
        y_loc = rot_m @ y_loc

        if t < 0.2:
            w = max_w * (0.4 + 0.6 * math.sin((t / 0.2) * (math.pi / 2)))
        else:
            t_rem = (t - 0.2) / 0.8
            w = max_w * (math.cos(t_rem * (math.pi / 2)) ** 0.8)

        w *= (1.0 + 0.025 * math.sin(t * math.pi * 20.0))
        th = max_th * (1.0 - 0.9 * (t ** 1.2))

        if i == num_height_steps or w < 1e-4:
            v_tip = bm.verts.new(pos)
            ring_verts_list.append([v_tip])
            continue

        profile_verts = []
        for k in range(num_profile_pts + 1):
            u = -1.0 + 2.0 * (k / num_profile_pts)
            lx = u * (w * 0.5)
            ly = -th * (1.0 - u * u) * 0.3
            v_pos = pos + x_loc * lx + y_loc * ly
            profile_verts.append(bm.verts.new(v_pos))

        for k in range(1, num_profile_pts):
            u = 1.0 - 2.0 * (k / num_profile_pts)
            lx = u * (w * 0.5)
            ly = th * (1.0 - u * u) * 0.7
            v_pos = pos + x_loc * lx + y_loc * ly
            profile_verts.append(bm.verts.new(v_pos))

        ring_verts_list.append(profile_verts)

    for i in range(len(ring_verts_list) - 1):
        r1 = ring_verts_list[i]
        r2 = ring_verts_list[i + 1]

        if len(r2) == 1:
            tip_v = r2[0]
            n1 = len(r1)
            for k in range(n1):
                vA = r1[k]
                vB = r1[(k + 1) % n1]
                bm.faces.new([vA, vB, tip_v])
        else:
            n = len(r1)
            for k in range(n):
                vA = r1[k]
                vB = r1[(k + 1) % n]
                vC = r2[(k + 1) % n]
                vD = r2[k]
                bm.faces.new([vA, vB, vC, vD])

    if len(ring_verts_list[0]) > 2:
        try:
            bm.faces.new(reversed(ring_verts_list[0]))
        except ValueError:
            pass

def build_snake_plant():
    bm = bmesh.new()

    add_pot_to_bmesh(bm)
    add_soil_to_bmesh(bm)

    leaf_configs = [
        (0.015,   0, 0.42, 0.038, 0.011,  4,  12,  0.5, 101),
        (0.020,  95, 0.48, 0.042, 0.012,  5, -10, -0.4, 102),
        (0.018, 190, 0.52, 0.044, 0.012,  6,  15,  0.3, 103),
        (0.022, 280, 0.45, 0.040, 0.011,  4,  -8, -0.2, 104),
        (0.042,  35, 0.72, 0.058, 0.014, 11,  20,  0.8, 105),
        (0.045, 120, 0.78, 0.062, 0.015, 13, -18, -0.7, 106),
        (0.040, 215, 0.68, 0.055, 0.013, 10,  14,  0.6, 107),
        (0.048, 310, 0.75, 0.060, 0.014, 12, -22, -0.9, 108),
        (0.065,  15, 0.98, 0.072, 0.016, 18,  25,  1.1, 109),
        (0.070,  75, 1.05, 0.078, 0.017, 21, -24, -1.0, 110),
        (0.068, 150, 0.92, 0.070, 0.015, 16,  18,  0.9, 111),
        (0.072, 240, 1.12, 0.082, 0.018, 22, -28, -1.2, 112),
        (0.066, 330, 0.88, 0.068, 0.015, 15,  16,  0.7, 113),
        (0.060, 175, 0.82, 0.065, 0.014, 14, -15, -0.6, 114),
    ]

    soil_z = 0.255

    for dist, azimuth_deg, height, max_w, max_th, lean, twist, scurve, seed in leaf_configs:
        azimuth_rad = math.radians(azimuth_deg)
        base_x = dist * math.cos(azimuth_rad)
        base_y = dist * math.sin(azimuth_rad)
        base_pos = Vector((base_x, base_y, soil_z))

        add_leaf_to_bmesh(bm, base_pos, azimuth_rad, height, max_w, max_th, lean, twist, scurve, seed)

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)

    mesh = bpy.data.meshes.new("Sansevieria_Mesh")
    bm.to_mesh(mesh)
    bm.free()

    plant_obj = bpy.data.objects.new("Sansevieria_Snake_Plant", mesh)
    bpy.context.collection.objects.link(plant_obj)

    bpy.context.view_layer.objects.active = plant_obj
    plant_obj.select_set(True)
    bpy.ops.object.shade_smooth()

build_snake_plant()
