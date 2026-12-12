import bpy
import bmesh
import math
import random
from mathutils import Vector

def clear_scene():
    bpy.ops.object.select_all(action='SELECT')
    bpy.ops.object.delete(use_global=False)
    
    for block in bpy.data.meshes:
        bpy.data.meshes.remove(block)
    for block in bpy.data.materials:
        bpy.data.materials.remove(block)
        
    bpy.context.scene.cursor.location = (0, 0, 0)

def create_leaf(bm, azimuth, r0, z0, length, tilt_deg, bend_fac, max_w, max_th, age_f):
    num_seg = 22
    tilt_rad = math.radians(tilt_deg)

    cos_a = math.cos(azimuth)
    sin_a = math.sin(azimuth)
    r_hat = Vector((cos_a, sin_a, 0.0))
    phi_hat = Vector((-sin_a, cos_a, 0.0))
    z_hat = Vector((0.0, 0.0, 1.0))

    rings = []
    p_curr = r_hat * r0 + z_hat * z0
    dt = 1.0 / num_seg

    u_coords = [-1.0, -0.5, 0.0, 0.5, 1.0, 0.5, 0.0, -0.5]
    is_top   = [True, True, True, True, True, False, False, False]

    for j in range(num_seg + 1):
        t = j * dt
        theta = tilt_rad + bend_fac * (t ** 1.3)

        v_dir = r_hat * math.sin(theta) + z_hat * math.cos(theta)
        v_up  = -r_hat * math.cos(theta) + z_hat * math.sin(theta)
        v_side = phi_hat

        if j > 0:
            p_curr = p_curr + v_dir * (length * dt)

        if t < 0.35:
            w_factor = 0.35 + 0.65 * math.sin((t / 0.35) * (math.pi / 2))
        else:
            w_factor = math.cos(((t - 0.35) / 0.65) * (math.pi / 2)) ** 0.85
        
        w = max_w * max(w_factor, 0.03)
        
        th_factor = (1.0 - 0.82 * (t ** 0.85))
        th = max_th * max(th_factor, 0.04)

        channel_depth = th * 0.45 * (1.0 - t * 0.4)
        keel_depth = th * 0.40 * (1.0 - t * 0.2)

        is_tooth = (j % 2 == 1) and (0.12 < t < 0.84) and (age_f < 0.88)
        tooth_out = (w * 0.22) if is_tooth else 0.0
        tooth_fwd = (length * dt * 0.22) if is_tooth else 0.0

        ring_verts = []
        for k in range(8):
            u = u_coords[k]
            x_off = u * (w * 0.5)

            if u == -1.0 and is_tooth:
                x_off -= tooth_out
            elif u == 1.0 and is_tooth:
                x_off += tooth_out

            if is_top[k]:
                y_off = (th * 0.5) - channel_depth * (1.0 - u**2)
            else:
                y_off = -(th * 0.5) - keel_depth * (1.0 - abs(u))

            pos = p_curr + v_side * x_off + v_up * y_off
            if is_tooth and abs(u) == 1.0:
                pos += v_dir * tooth_fwd

            v = bm.verts.new(pos)
            ring_verts.append(v)

        rings.append(ring_verts)

    for j in range(num_seg):
        r1 = rings[j]
        r2 = rings[j + 1]
        for k in range(8):
            k_next = (k + 1) % 8
            bm.faces.new((r1[k], r1[k_next], r2[k_next], r2[k]))

    bm.faces.new(rings[0])

    t_last = 1.0
    theta_last = tilt_rad + bend_fac
    v_dir_last = r_hat * math.sin(theta_last) + z_hat * math.cos(theta_last)
    tip_pos = p_curr + v_dir_last * (length * 0.07)
    tip_v = bm.verts.new(tip_pos)

    r_last = rings[-1]
    for k in range(8):
        k_next = (k + 1) % 8
        bm.faces.new((r_last[k], r_last[k_next], tip_v))

def create_stem_base(bm, radius, height):
    seg = 16
    bot_verts = []
    top_verts = []
    for s in range(seg):
        a = s * 2 * math.pi / seg
        cos_a = math.cos(a)
        sin_a = math.sin(a)
        v_bot = bm.verts.new((radius * cos_a, radius * sin_a, -0.02))
        v_top = bm.verts.new((radius * 0.5 * cos_a, radius * 0.5 * sin_a, height))
        bot_verts.append(v_bot)
        top_verts.append(v_top)

    for s in range(seg):
        s_next = (s + 1) % seg
        bm.faces.new((bot_verts[s], bot_verts[s_next], top_verts[s_next], top_verts[s]))

    bm.faces.new(reversed(bot_verts))
    bm.faces.new(top_verts)

def build_agave():
    clear_scene()
    random.seed(42)

    bm = bmesh.new()
    num_leaves = 54
    golden_angle = 137.5077695 * math.pi / 180.0

    for i in range(num_leaves):
        f = i / (num_leaves - 1)
        angle = i * golden_angle + random.uniform(-0.04, 0.04)

        if f < 0.15:
            length = 0.85 + 0.3 * (f / 0.15)
        elif f < 0.85:
            length = 1.15 + 0.2 * math.sin((f - 0.15) / 0.7 * math.pi)
        else:
            length = 0.95 - 0.5 * ((f - 0.85) / 0.15)

        r0 = 0.13 * (1.0 - 0.85 * f)
        z0 = 0.07 * (1.0 - f**0.8)

        tilt_deg = 76.0 * (1.0 - f**0.55) + 3.0

        if f < 0.5:
            bend_fac = 0.38 * (1.0 - f / 0.5)
        elif f < 0.85:
            bend_fac = 0.05
        else:
            bend_fac = -0.12 * ((f - 0.85) / 0.15)

        width_scale = (0.13 + 0.04 * math.sin(f * math.pi)) * (0.8 + 0.4 * (1.0 - f))
        thick_scale = width_scale * 0.38

        create_leaf(bm, angle, r0, z0, length, tilt_deg, bend_fac, width_scale, thick_scale, f)

    create_stem_base(bm, radius=0.16, height=0.10)

    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=0.0008)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)

    mesh = bpy.data.meshes.new("AgaveMesh")
    bm.to_mesh(mesh)
    bm.free()

    obj = bpy.data.objects.new("AgavePlant", mesh)
    bpy.context.collection.objects.link(obj)
    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)

    for p in mesh.polygons:
        p.use_smooth = True

    subsurf = obj.modifiers.new(name="Subsurf", type='SUBSURF')
    subsurf.levels = 1
    subsurf.render_levels = 2

build_agave()
