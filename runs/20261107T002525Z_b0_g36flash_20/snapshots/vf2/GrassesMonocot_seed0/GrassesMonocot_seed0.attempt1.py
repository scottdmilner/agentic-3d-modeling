import bpy
import bmesh
import math
import random
from mathutils import Vector, Matrix

def create_grass_stalk():
    # -------------------- Clean Scene --------------------
    bpy.ops.object.select_all(action='SELECT')
    bpy.ops.object.delete(use_global=False)
    for collection in (bpy.data.meshes, bpy.data.curves, bpy.data.materials):
        for block in list(collection):
            collection.remove(block)

    random.seed(101)
    bm = bmesh.new()

    # -------------------- Stem Spine Function --------------------
    H = 1.15  # Total stalk height
    stem_segments = 120

    def stem_point(t):
        # Graceful 3D organic sway
        z = t * H
        x = 0.09 * (t ** 1.8) + 0.02 * math.sin(t * math.pi * 1.5)
        y = 0.05 * (t ** 2.1) + 0.015 * math.cos(t * math.pi * 2.0)
        return Vector((x, y, z))

    def stem_radius(t):
        r_base = 0.0055  # 5.5mm at base
        r_top = 0.0010   # 1.0mm at top
        r = r_base * (1.0 - 0.85 * (t ** 0.8)) + r_top
        
        # Bulging node joints
        nodes = [0.10, 0.22, 0.38, 0.54, 0.70]
        for n in nodes:
            dist = abs(t - n)
            if dist < 0.018:
                node_factor = 1.0 + 0.35 * math.cos(dist / 0.018 * (math.pi / 2.0))
                r *= node_factor
                break
        return max(r, r_top)

    # Build Stem Geometry
    prev_up = Vector((0, 1, 0))
    stem_rings = []
    num_sides = 12

    for i in range(stem_segments + 1):
        t = i / stem_segments
        p0 = stem_point(t)
        p1 = stem_point(min(t + 0.01, 1.0))
        tangent = (p1 - p0).normalized() if (p1 - p0).length > 1e-6 else Vector((0, 0, 1))

        right = tangent.cross(prev_up)
        if right.length < 1e-4:
            alt = Vector((1, 0, 0)) if abs(tangent.x) < 0.9 else Vector((0, 1, 0))
            right = tangent.cross(alt)
        right.normalize()
        up = right.cross(tangent).normalized()
        prev_up = up

        r = stem_radius(t)
        ring_v = []
        for j in range(num_sides):
            angle = 2.0 * math.pi * j / num_sides
            v_off = (right * math.cos(angle) + up * math.sin(angle)) * r
            v = bm.verts.new(p0 + v_off)
            ring_v.append(v)
        stem_rings.append(ring_v)

    # Face stem rings
    for i in range(stem_segments):
        r1, r2 = stem_rings[i], stem_rings[i + 1]
        for j in range(num_sides):
            j_next = (j + 1) % num_sides
            bm.faces.new([r1[j], r1[j_next], r2[j_next], r2[j]])

    bm.faces.new(reversed(stem_rings[0]))
    bm.faces.new(stem_rings[-1])

    # -------------------- Leaves Generation --------------------
    # 7 leaves arranged spirally around stem (golden angle 137.5 deg)
    num_leaves = 7
    golden_angle = 2.39996  # ~137.5 degrees in radians

    for l_idx in range(num_leaves):
        t_att = 0.08 + 0.62 * (l_idx / (num_leaves - 1))
        p_base = stem_point(t_att)
        p_next = stem_point(min(t_att + 0.02, 1.0))
        stem_dir = (p_next - p_base).normalized()

        azimuth = l_idx * golden_angle + random.uniform(-0.15, 0.15)
        raw_out = Vector((math.cos(azimuth), math.sin(azimuth), 0.0)).normalized()
        out_dir = (raw_out - stem_dir * raw_out.dot(stem_dir)).normalized()
        side_dir = stem_dir.cross(out_dir).normalized()

        leaf_len = 0.38 + 0.18 * (1.0 - 0.5 * t_att)
        max_width = 0.016 * (1.0 - 0.4 * t_att)
        
        leaf_segs = 30
        u_vals = [-1.0, -0.5, 0.0, 0.5, 1.0]

        prev_top, prev_bot = [], []

        for s_i in range(leaf_segs + 1):
            s = s_i / leaf_segs

            # Trajectory: starts upwards along stem, curves out, then droops gracefully
            outward = leaf_len * (0.08 * s + 0.65 * (s ** 1.35))
            upward = leaf_len * (0.85 * s - 1.15 * (s ** 2.1))
            curl = leaf_len * 0.05 * math.sin(s * math.pi * 1.3) * ((-1) ** l_idx)

            pos_spine = p_base + out_dir * outward + stem_dir * upward + side_dir * curl

            # Calculate tangent along spine
            s_next = min(s + 0.02, 1.0)
            out_n = leaf_len * (0.08 * s_next + 0.65 * (s_next ** 1.35))
            up_n = leaf_len * (0.85 * s_next - 1.15 * (s_next ** 2.1))
            curl_n = leaf_len * 0.05 * math.sin(s_next * math.pi * 1.3) * ((-1) ** l_idx)
            pos_next = p_base + out_dir * out_n + stem_dir * up_n + side_dir * curl_n
            
            tan = (pos_next - pos_spine).normalized() if (pos_next - pos_spine).length > 1e-6 else out_dir
            
            # Local blade normal and binormal (with subtle longitudinal leaf twist)
            twist_angle = 0.4 * (s ** 1.5) * (1 if l_idx % 2 == 0 else -1)
            ref_side = side_dir.rotated(Matrix.Rotation(twist_angle, 3, tan))
            norm = tan.cross(ref_side).normalized()
            binorm = norm.cross(tan).normalized()

            # Leaf blade width profile (tapered base & tip, wide middle)
            if s < 0.08:
                w_factor = 0.25 + 0.75 * (s / 0.08)
            else:
                w_factor = math.sin(((1.0 - s) / 0.92) * (math.pi / 2.0)) ** 0.65

            w = max_width * max(w_factor, 0.001)
            keel_depth = w * 0.30
            thickness = 0.0007 * (1.0 - 0.7 * s)

            curr_top, curr_bot = [], []

            for u in u_vals:
                off_w = u * w
                off_v = -keel_depth * (1.0 - (abs(u) ** 1.3))
                
                pt_top = pos_spine + binorm * off_w + norm * off_v
                pt_bot = pt_top - norm * thickness

                curr_top.append(bm.verts.new(pt_top))
                curr_bot.append(bm.verts.new(pt_bot))

            if s_i > 0:
                for u_i in range(len(u_vals) - 1):
                    bm.faces.new([prev_top[u_i], curr_top[u_i], curr_top[u_i + 1], prev_top[u_i + 1]])
                    bm.faces.new([prev_bot[u_i + 1], curr_bot[u_i + 1], curr_bot[u_i], prev_bot[u_i]])

                # Side edge caps
                bm.faces.new([prev_top[0], prev_bot[0], curr_bot[0], curr_top[0]])
                bm.faces.new([prev_top[-1], curr_top[-1], curr_bot[-1], prev_bot[-1]])

            if s_i == 0:
                for u_i in range(len(u_vals) - 1):
                    bm.faces.new([curr_top[u_i], curr_bot[u_i], curr_bot[u_i + 1], curr_top[u_i + 1]])

            if s_i == leaf_segs:
                for u_i in range(len(u_vals) - 1):
                    bm.faces.new([curr_top[u_i + 1], curr_bot[u_i + 1], curr_bot[u_i], curr_top[u_i]])

            prev_top, prev_bot = curr_top, curr_bot

    # -------------------- Seed Head Spikelets --------------------
    spikelet_count = 42
    for k in range(spikelet_count):
        t_sp = 0.72 + 0.27 * (k / (spikelet_count - 1))
        p_sp = stem_point(t_sp)
        p_sp_next = stem_point(min(t_sp + 0.01, 1.0))
        sp_tangent = (p_sp_next - p_sp).normalized()

        sp_angle = k * golden_angle
        out_v = Vector((math.cos(sp_angle), math.sin(sp_angle), 0.25)).normalized()
        sp_side = sp_tangent.cross(out_v).normalized()
        sp_norm = sp_side.cross(sp_tangent).normalized()

        pedicel_len = 0.005 + 0.003 * random.random()
        sp_base = p_sp + out_v * pedicel_len

        sp_len = 0.011 + 0.003 * random.random()
        sp_w = 0.0032
        sp_th = 0.0020

        sp_dir = (out_v * 0.4 + sp_tangent * 0.9).normalized()

        # Plump Grain / Spikelet mesh (ellipsoid)
        sp_rings, sp_sides = 6, 8
        sp_grid = []

        for r_i in range(sp_rings):
            r_t = r_i / (sp_rings - 1)
            center = sp_base + sp_dir * (sp_len * r_t)
            r_factor = math.sin(r_t * math.pi) ** 0.55 if 0 < r_i < sp_rings - 1 else 0.0

            r_verts = []
            if r_factor == 0.0:
                v = bm.verts.new(center)
                r_verts = [v] * sp_sides
            else:
                for s_i in range(sp_sides):
                    a = 2.0 * math.pi * s_i / sp_sides
                    off = sp_norm * (sp_w * 0.5 * r_factor * math.cos(a)) + sp_side * (sp_th * 0.5 * r_factor * math.sin(a))
                    v = bm.verts.new(center + off)
                    r_verts.append(v)
            sp_grid.append(r_verts)

        for r_i in range(sp_rings - 1):
            r1, r2 = sp_grid[r_i], sp_grid[r_i + 1]
            if r_i == 0:
                for s_i in range(sp_sides):
                    bm.faces.new([r1[0], r2[(s_i + 1) % sp_sides], r2[s_i]])
            elif r_i == sp_rings - 2:
                for s_i in range(sp_sides):
                    bm.faces.new([r1[s_i], r1[(s_i + 1) % sp_sides], r2[0]])
            else:
                for s_i in range(sp_sides):
                    s_next = (s_i + 1) % sp_sides
                    bm.faces.new([r1[s_i], r1[s_next], r2[s_next], r2[s_i]])

        # Awn (long bristle extending from spikelet tip)
        awn_len = 0.025 + 0.015 * random.random()
        sp_tip = sp_base + sp_dir * sp_len
        awn_dir = (sp_dir + Vector((random.uniform(-0.08, 0.08), random.uniform(-0.08, 0.08), 0.15))).normalized()

        awn_segs = 5
        awn_r = 0.0003
        prev_awn = []

        for a_i in range(awn_segs + 1):
            a_t = a_i / awn_segs
            pos_awn = sp_tip + awn_dir * (awn_len * a_t) + Vector((0, 0, -0.003 * (a_t ** 2)))
            curr_r = max(awn_r * (1.0 - 0.85 * a_t), 0.00008)

            ring_a = []
            for s_i in range(4):
                a = 2.0 * math.pi * s_i / 4
                off = sp_side * (curr_r * math.cos(a)) + sp_norm * (curr_r * math.sin(a))
                v = bm.verts.new(pos_awn + off)
                ring_a.append(v)

            if a_i > 0:
                for s_i in range(4):
                    s_next = (s_i + 1) % 4
                    bm.faces.new([prev_awn[s_i], prev_awn[s_next], ring_a[s_next], ring_a[s_i]])

            prev_awn = ring_a
        bm.faces.new(prev_awn)

    # -------------------- Mesh Creation & Setup --------------------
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