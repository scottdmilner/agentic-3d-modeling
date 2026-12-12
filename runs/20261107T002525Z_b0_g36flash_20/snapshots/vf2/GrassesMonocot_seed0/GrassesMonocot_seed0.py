import bpy
import bmesh
import math
import random
from mathutils import Vector

def create_grass_stalk():
    # -------------------- Clean Scene --------------------
    bpy.ops.object.select_all(action='SELECT')
    bpy.ops.object.delete(use_global=False)
    for collection in (bpy.data.meshes, bpy.data.curves, bpy.data.materials):
        for block in collection:
            collection.remove(block)

    # Deterministic randomness for natural organic variation
    random.seed(42)

    bm = bmesh.new()

    # -------------------- Stem Curve Parameters --------------------
    H = 1.05  # Total height of stalk in meters
    stem_segments = 100
    
    def stem_point(t):
        # Parametric spine with gentle natural S-curve sway
        z = t * H
        x = 0.07 * (t ** 1.7) + 0.015 * math.sin(t * math.pi * 2.0)
        y = 0.035 * (t ** 2.2) - 0.01 * math.sin(t * math.pi)
        return Vector((x, y, z))

    def stem_radius(t):
        r_base = 0.0045  # 4.5 mm radius at base
        r_top = 0.0007   # 0.7 mm radius at top
        r = r_base * (1.0 - 0.85 * (t ** 0.85)) + r_top
        
        # Bulging node joints along the stem
        nodes = [0.12, 0.25, 0.40, 0.55, 0.70]
        for n in nodes:
            dist = abs(t - n)
            if dist < 0.02:
                node_factor = 1.0 + 0.3 * math.cos(dist / 0.02 * (math.pi / 2.0))
                r *= node_factor
                break
        return max(r, r_top)

    # Generate stem rings
    prev_up = Vector((0, 1, 0))
    stem_ring_verts = []
    num_ring_sides = 12

    for i in range(stem_segments + 1):
        t = i / stem_segments
        p0 = stem_point(t)
        
        if i < stem_segments:
            p1 = stem_point((i + 1) / stem_segments)
            tangent = (p1 - p0).normalized()
        else:
            p_prev = stem_point((i - 1) / stem_segments)
            tangent = (p0 - p_prev).normalized()

        right = tangent.cross(prev_up)
        if right.length < 1e-4:
            alt = Vector((1, 0, 0)) if abs(tangent.x) < 0.9 else Vector((0, 1, 0))
            right = tangent.cross(alt)
        right.normalize()
        up = right.cross(tangent).normalized()
        prev_up = up

        r = stem_radius(t)
        ring = []
        for j in range(num_ring_sides):
            angle = 2.0 * math.pi * j / num_ring_sides
            v_offset = (right * math.cos(angle) + up * math.sin(angle)) * r
            v = bm.verts.new(p0 + v_offset)
            ring.append(v)
        stem_ring_verts.append(ring)

    # Connect stem rings into quad faces
    for i in range(stem_segments):
        ring1 = stem_ring_verts[i]
        ring2 = stem_ring_verts[i + 1]
        for j in range(num_ring_sides):
            j_next = (j + 1) % num_ring_sides
            bm.faces.new([ring1[j], ring1[j_next], ring2[j_next], ring2[j]])

    # Base cap
    bm.faces.new(reversed(stem_ring_verts[0]))
    # Tip cap
    bm.faces.new(stem_ring_verts[-1])

    # -------------------- Leaves Generation --------------------
    # Leaf attachments: (t_attach, length, max_width, azimuth_offset, droop_factor)
    leaf_attachments = [
        (0.12, 0.42, 0.011, 0.0, 1.1),
        (0.25, 0.38, 0.010, math.pi * 0.88, 1.0),
        (0.40, 0.32, 0.009, math.pi * 1.82, 0.9),
        (0.55, 0.25, 0.007, math.pi * 0.75, 0.8),
        (0.70, 0.18, 0.005, math.pi * 1.65, 0.7),
    ]

    for t_att, leaf_len, max_width, azimuth, droop in leaf_attachments:
        p_base = stem_point(t_att)
        p_next = stem_point(min(t_att + 0.02, 1.0))
        stem_dir = (p_next - p_base).normalized()

        ref_vec = Vector((math.cos(azimuth), math.sin(azimuth), 0.0)).normalized()
        leaf_out_dir = (ref_vec - stem_dir * ref_vec.dot(stem_dir)).normalized()
        leaf_side_dir = stem_dir.cross(leaf_out_dir).normalized()

        leaf_long_segs = 25
        u_vals = [-1.0, -0.5, 0.0, 0.5, 1.0]

        prev_layer_top = []
        prev_layer_bot = []
        pos_prev_spine = p_base

        for s_idx in range(leaf_long_segs + 1):
            s = s_idx / leaf_long_segs

            outward_dist = leaf_len * (0.15 * s + 0.75 * (s ** 1.4))
            upward_dist = leaf_len * (0.35 * s * (1.0 - 0.7 * s)) - (0.30 * leaf_len * (s ** 2.2) * droop)
            side_curl = leaf_len * 0.06 * math.sin(s * math.pi * 1.2) * (s ** 1.5)

            pos_spine = p_base + leaf_out_dir * outward_dist + stem_dir * upward_dist + leaf_side_dir * side_curl

            if s_idx < leaf_long_segs:
                s_next = (s_idx + 1) / leaf_long_segs
                out_n = leaf_len * (0.15 * s_next + 0.75 * (s_next ** 1.4))
                up_n = leaf_len * (0.35 * s_next * (1.0 - 0.7 * s_next)) - (0.30 * leaf_len * (s_next ** 2.2) * droop)
                side_n = leaf_len * 0.06 * math.sin(s_next * math.pi * 1.2) * (s_next ** 1.5)
                pos_next = p_base + leaf_out_dir * out_n + stem_dir * up_n + leaf_side_dir * side_n
                leaf_tan = (pos_next - pos_spine).normalized()
            else:
                leaf_tan = (pos_spine - pos_prev_spine).normalized()
            pos_prev_spine = pos_spine

            leaf_normal = leaf_tan.cross(leaf_side_dir).normalized()
            leaf_binormal = leaf_normal.cross(leaf_tan).normalized()

            if s < 0.1:
                w_factor = (s / 0.1) * 0.8 + 0.2
            else:
                w_factor = math.sin(((1.0 - s) / 0.9) * (math.pi / 2.0)) ** 0.7
            
            w = max_width * w_factor
            v_depth = w * 0.35 * (1.0 - 0.5 * s)
            thickness = 0.0005 * (1.0 - 0.7 * s)

            curr_layer_top = []
            curr_layer_bot = []

            for u in u_vals:
                offset_w = u * w
                offset_v = -v_depth * (1.0 - (abs(u) ** 1.2))
                
                pt_top = pos_spine + leaf_binormal * offset_w + leaf_normal * offset_v
                pt_bot = pt_top - leaf_normal * thickness

                v_top = bm.verts.new(pt_top)
                v_bot = bm.verts.new(pt_bot)
                curr_layer_top.append(v_top)
                curr_layer_bot.append(v_bot)

            if s_idx > 0:
                for u_i in range(len(u_vals) - 1):
                    bm.faces.new([
                        prev_layer_top[u_i],
                        curr_layer_top[u_i],
                        curr_layer_top[u_i + 1],
                        prev_layer_top[u_i + 1]
                    ])
                    bm.faces.new([
                        prev_layer_bot[u_i + 1],
                        curr_layer_bot[u_i + 1],
                        curr_layer_bot[u_i],
                        prev_layer_bot[u_i]
                    ])

                bm.faces.new([
                    prev_layer_top[0], prev_layer_bot[0],
                    curr_layer_bot[0], curr_layer_top[0]
                ])
                bm.faces.new([
                    prev_layer_top[-1], curr_layer_top[-1],
                    curr_layer_bot[-1], prev_layer_bot[-1]
                ])

            if s_idx == 0:
                for u_i in range(len(u_vals) - 1):
                    bm.faces.new([
                        curr_layer_top[u_i], curr_layer_bot[u_i],
                        curr_layer_bot[u_i + 1], curr_layer_top[u_i + 1]
                    ])

            if s_idx == leaf_long_segs:
                for u_i in range(len(u_vals) - 1):
                    bm.faces.new([
                        curr_layer_top[u_i + 1], curr_layer_bot[u_i + 1],
                        curr_layer_bot[u_i], curr_layer_top[u_i]
                    ])

            prev_layer_top = curr_layer_top
            prev_layer_bot = curr_layer_bot

    # -------------------- Seed Head / Spikelets --------------------
    spikelet_count = 36
    golden_ratio = (1.0 + 5.0 ** 0.5) / 2.0

    for k in range(spikelet_count):
        t_sp = 0.72 + 0.26 * (k / (spikelet_count - 1))
        p_sp = stem_point(t_sp)
        p_sp_next = stem_point(min(t_sp + 0.01, 1.0))
        sp_tangent = (p_sp_next - p_sp).normalized()

        angle = 2.0 * math.pi * k / golden_ratio
        out_vec = Vector((math.cos(angle), math.sin(angle), 0.2)).normalized()
        side_vec = sp_tangent.cross(out_vec).normalized()
        up_vec = out_vec.cross(side_vec).normalized()

        pedicel_len = 0.004 + 0.003 * random.random()
        sp_base = p_sp + out_vec * pedicel_len

        sp_len = 0.009 + 0.002 * random.random()
        sp_width = 0.0025
        sp_thick = 0.0015

        sp_dir = (out_vec * 0.5 + sp_tangent * 0.85).normalized()
        sp_side = sp_dir.cross(side_vec).normalized()
        sp_norm = sp_side.cross(sp_dir).normalized()

        sp_verts = []
        sp_rings = 5
        sp_sides = 6

        for r_i in range(sp_rings):
            r_t = r_i / (sp_rings - 1)
            center = sp_base + sp_dir * (sp_len * r_t)
            
            r_factor = math.sin(r_t * math.pi) ** 0.6 if (0 < r_i < sp_rings - 1) else 0.0
            w_r = sp_width * 0.5 * r_factor
            t_r = sp_thick * 0.5 * r_factor

            ring_v = []
            if r_factor == 0.0:
                v = bm.verts.new(center)
                ring_v = [v] * sp_sides
            else:
                for s_i in range(sp_sides):
                    a = 2.0 * math.pi * s_i / sp_sides
                    offset = sp_norm * (w_r * math.cos(a)) + sp_side * (t_r * math.sin(a))
                    v = bm.verts.new(center + offset)
                    ring_v.append(v)
            sp_verts.append(ring_v)

        for r_i in range(sp_rings - 1):
            r1 = sp_verts[r_i]
            r2 = sp_verts[r_i + 1]
            if r_i == 0:
                v_bot = r1[0]
                for s_i in range(sp_sides):
                    s_next = (s_i + 1) % sp_sides
                    bm.faces.new([v_bot, r2[s_next], r2[s_i]])
            elif r_i == sp_rings - 2:
                v_top = r2[0]
                for s_i in range(sp_sides):
                    s_next = (s_i + 1) % sp_sides
                    bm.faces.new([r1[s_i], r1[s_next], v_top])
            else:
                for s_i in range(sp_sides):
                    s_next = (s_i + 1) % sp_sides
                    bm.faces.new([r1[s_i], r1[s_next], r2[s_next], r2[s_i]])

        # Fine Awn (bristle)
        awn_len = 0.015 + 0.012 * random.random()
        sp_tip = sp_base + sp_dir * sp_len
        awn_dir = (sp_dir + Vector((random.uniform(-0.1, 0.1), random.uniform(-0.1, 0.1), 0.2))).normalized()
        
        awn_segs = 4
        awn_r = 0.00025
        prev_awn_ring = []

        for a_i in range(awn_segs + 1):
            a_t = a_i / awn_segs
            awn_pos = sp_tip + awn_dir * (awn_len * a_t) + Vector((0, 0, -0.002 * (a_t ** 2)))
            curr_r = awn_r * (1.0 - 0.8 * a_t)

            awn_ring = []
            for s_i in range(4):
                a = 2.0 * math.pi * s_i / 4
                off = sp_side * (curr_r * math.cos(a)) + sp_norm * (curr_r * math.sin(a))
                v = bm.verts.new(awn_pos + off)
                awn_ring.append(v)

            if a_i > 0:
                for s_i in range(4):
                    s_next = (s_i + 1) % 4
                    bm.faces.new([prev_awn_ring[s_i], prev_awn_ring[s_next], awn_ring[s_next], awn_ring[s_i]])

            prev_awn_ring = awn_ring

        bm.faces.new(prev_awn_ring)

    # Finalize BMesh and Object creation
    bm.normal_update()
    
    mesh = bpy.data.meshes.new("GrassStalkMesh")
    bm.to_mesh(mesh)
    bm.free()

    obj = bpy.data.objects.new("GrassStalk", mesh)
    bpy.context.collection.objects.link(obj)
    
    for poly in mesh.polygons:
        poly.use_smooth = True

    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    
    subsurf = obj.modifiers.new(name="Subdivision", type='SUBSURF')
    subsurf.render_levels = 1
    subsurf.levels = 1

    return obj

create_grass_stalk()