import bpy
import bmesh
import math
import random
from mathutils import Vector, Matrix, noise

def create_weathered_pillar():
    # 1. Clear existing scene objects
    bpy.ops.object.select_all(action='SELECT')
    bpy.ops.object.delete()

    parts = []

    def finish_bmesh(bm, name):
        mesh = bpy.data.meshes.new(name)
        bm.to_mesh(mesh)
        bm.free()
        obj = bpy.data.objects.new(name, mesh)
        bpy.context.collection.objects.link(obj)
        return obj

    # -------------------------------------------------------------
    # A. PLINTH (Stepped Rectangular Base)
    # -------------------------------------------------------------
    bm = bmesh.new()
    w1, h1 = 1.22, 0.16
    w2, h2 = 1.08, 0.12

    # Lower Plinth Step
    bmesh.ops.create_cube(bm, size=1.0)
    bmesh.ops.scale(bm, vec=(w1, w1, h1), matrix=Matrix.Identity(4))
    bmesh.ops.translate(bm, vec=(0, 0, h1 / 2.0))
    bmesh.ops.subdivide(bm, edges=bm.edges[:], cuts=3)

    # Upper Plinth Step
    bm2 = bmesh.new()
    bmesh.ops.create_cube(bm2, size=1.0)
    bmesh.ops.scale(bm2, vec=(w2, w2, h2), matrix=Matrix.Identity(4))
    bmesh.ops.translate(bm2, vec=(0, 0, h1 + h2 / 2.0))
    bmesh.ops.subdivide(bm2, edges=bm2.edges[:], cuts=3)

    # Combine plinth steps
    tmp_mesh = bpy.data.meshes.new("tmp")
    bm2.to_mesh(tmp_mesh)
    bm.from_mesh(tmp_mesh)
    bpy.data.meshes.remove(tmp_mesh)
    bm2.free()

    plinth_obj = finish_bmesh(bm, "Plinth")
    parts.append(plinth_obj)

    # -------------------------------------------------------------
    # B. BASE MOULDINGS (Torus & Scotia - Lathe Profile)
    # -------------------------------------------------------------
    bm = bmesh.new()
    profile_pts = []
    z_base = h1 + h2

    profile_pts.append(Vector((0.52, z_base, 0)))

    # Lower Torus
    c1 = Vector((0.45, z_base + 0.07, 0))
    r1 = 0.07
    for i in range(9):
        a = -math.pi / 2.0 + math.pi * (i / 8.0)
        profile_pts.append(c1 + Vector((r1 * math.cos(a), r1 * math.sin(a), 0)))

    # Scotia (concave profile inset)
    c2 = Vector((0.50, z_base + 0.20, 0))
    r2 = 0.10
    for i in range(11):
        a = math.pi * 1.1 - math.pi * 0.75 * (i / 10.0)
        profile_pts.append(c2 + Vector((r2 * math.cos(a), r2 * math.sin(a), 0)))

    # Upper Torus
    c3 = Vector((0.40, z_base + 0.31, 0))
    r3 = 0.05
    for i in range(9):
        a = -math.pi / 2.0 + math.pi * (i / 8.0)
        profile_pts.append(c3 + Vector((r3 * math.cos(a), r3 * math.sin(a), 0)))

    z_shaft_start = z_base + 0.37
    profile_pts.append(Vector((0.41, z_shaft_start, 0)))

    segments = 64
    rings = []
    for pt in profile_pts:
        ring = []
        r, z = pt.x, pt.y
        for s in range(segments):
            angle = 2.0 * math.pi * s / segments
            x = r * math.cos(angle)
            y = r * math.sin(angle)
            v = bm.verts.new((x, y, z))
            ring.append(v)
        rings.append(ring)

    for r in range(len(rings) - 1):
        r1_ring = rings[r]
        r2_ring = rings[r + 1]
        for s in range(segments):
            s_next = (s + 1) % segments
            bm.faces.new([r1_ring[s], r1_ring[s_next], r2_ring[s_next], r2_ring[s]])

    base_moulding_obj = finish_bmesh(bm, "BaseMouldings")
    parts.append(base_moulding_obj)

    # -------------------------------------------------------------
    # C. FLUTED SHAFT
    # -------------------------------------------------------------
    bm = bmesh.new()
    z_shaft_end = 3.90
    shaft_height = z_shaft_end - z_shaft_start
    num_flutes = 24
    radial_res = 96
    vertical_res = 64

    r_bottom = 0.41
    r_top = 0.35

    rings = []
    for i in range(vertical_res + 1):
        v_fac = i / vertical_res
        z = z_shaft_start + v_fac * shaft_height

        # Classical Entasis curve (subtle swelling in lower middle)
        entasis = math.sin(v_fac * math.pi * 0.85 + 0.15) * 0.015
        r_curr = r_bottom + (r_top - r_bottom) * (v_fac ** 1.2) + entasis

        # Soft vertical fade at top and bottom ends of grooves
        fade_bot = max(0.0, min(1.0, (v_fac - 0.02) / 0.05))
        fade_top = max(0.0, min(1.0, (0.98 - v_fac) / 0.05))
        flute_depth_weight = math.sin(fade_bot * math.pi / 2.0) * math.sin(fade_top * math.pi / 2.0)

        ring = []
        for s in range(radial_res):
            angle = 2.0 * math.pi * s / radial_res

            # Semicircular concave groove profile
            flute_angle = angle * num_flutes
            cos_val = math.cos(flute_angle)

            if cos_val > 0:
                groove = (cos_val ** 0.7) * 0.035 * flute_depth_weight
            else:
                groove = 0.0

            r_vert = r_curr - groove
            x = r_vert * math.cos(angle)
            y = r_vert * math.sin(angle)

            v = bm.verts.new((x, y, z))
            ring.append(v)

        rings.append(ring)

    for r in range(vertical_res):
        r1_ring = rings[r]
        r2_ring = rings[r + 1]
        for s in range(radial_res):
            s_next = (s + 1) % radial_res
            bm.faces.new([r1_ring[s], r1_ring[s_next], r2_ring[s_next], r2_ring[s]])

    shaft_obj = finish_bmesh(bm, "Shaft")
    parts.append(shaft_obj)

    # -------------------------------------------------------------
    # D. CAPITAL (Astragal, Necking, Echinus, Volutes, Abacus)
    # -------------------------------------------------------------
    bm = bmesh.new()

    # Astragal bead moulding
    z_ast = z_shaft_end
    ast_pts = []
    c_ast = Vector((r_top, z_ast + 0.04, 0))
    r_bead = 0.04
    for i in range(9):
        a = -math.pi / 2.0 + math.pi * (i / 8.0)
        ast_pts.append(c_ast + Vector((r_bead * math.cos(a), r_bead * math.sin(a), 0)))

    # Necking band
    z_neck = z_ast + 0.08
    ast_pts.append(Vector((r_top, z_neck + 0.08, 0)))

    # Echinus flaring bell
    z_ech = z_neck + 0.08
    for i in range(11):
        t_ech = i / 10.0
        r_ech = 0.35 + 0.22 * (t_ech ** 0.8)
        z_ech_pt = z_ech + 0.18 * math.sin(t_ech * math.pi / 2.0)
        ast_pts.append(Vector((r_ech, z_ech_pt, 0)))

    z_capital_top = z_ech + 0.18

    segments = 64
    rings = []
    for pt in ast_pts:
        ring = []
        r, z = pt.x, pt.y
        for s in range(segments):
            angle = 2.0 * math.pi * s / segments
            x = r * math.cos(angle)
            y = r * math.sin(angle)
            v = bm.verts.new((x, y, z))
            ring.append(v)
        rings.append(ring)

    for r in range(len(rings) - 1):
        r1_ring = rings[r]
        r2_ring = rings[r + 1]
        for s in range(segments):
            s_next = (s + 1) % segments
            bm.faces.new([r1_ring[s], r1_ring[s_next], r2_ring[s_next], r2_ring[s]])

    # 4 Corner Volutes (Ionic / Classical Scroll Ornaments)
    volute_angles = [math.pi / 4.0, 3.0 * math.pi / 4.0, 5.0 * math.pi / 4.0, 7.0 * math.pi / 4.0]
    volute_radius = 0.53
    z_volute = z_capital_top - 0.05

    for v_ang in volute_angles:
        center_pos = Vector((volute_radius * math.cos(v_ang), volute_radius * math.sin(v_ang), z_volute))
        turns = 2.2
        num_sp_pts = 26

        out_dir = Vector((math.cos(v_ang), math.sin(v_ang), 0))
        side_dir = Vector((-math.sin(v_ang), math.cos(v_ang), 0))
        up_dir = Vector((0, 0, 1))

        sp_verts = []
        for p in range(num_sp_pts):
            t = p / (num_sp_pts - 1)
            theta = t * turns * 2.0 * math.pi
            r_sp = 0.13 * math.exp(-0.35 * theta)

            local_s = r_sp * math.cos(theta)
            local_u = r_sp * math.sin(theta)
            pos = center_pos + side_dir * local_s + up_dir * local_u + out_dir * (0.04 * (1.0 - t))
            sp_verts.append(pos)

        ribbon_width = 0.08
        r_verts_left = []
        r_verts_right = []

        for p_idx, pos in enumerate(sp_verts):
            w = ribbon_width * (1.0 - 0.5 * (p_idx / num_sp_pts))
            vl = bm.verts.new(pos - out_dir * (w * 0.5))
            vr = bm.verts.new(pos + out_dir * (w * 0.5))
            r_verts_left.append(vl)
            r_verts_right.append(vr)

        for p in range(num_sp_pts - 1):
            bm.faces.new([r_verts_left[p], r_verts_left[p + 1], r_verts_right[p + 1], r_verts_right[p]])

    # Square Moulded Abacus
    z_abacus_bot = z_capital_top
    abacus_h = 0.18
    abacus_w = 1.15
    ab_layers = 8

    ab_rings = []
    for l in range(ab_layers + 1):
        t = l / ab_layers
        z = z_abacus_bot + t * abacus_h

        # Inset moulded profile on edges
        w_factor = 1.0 - 0.06 * math.sin(t * math.pi)
        if t > 0.8:
            w_factor += 0.04 * ((t - 0.8) / 0.2)

        w_curr = abacus_w * w_factor
        half_w = w_curr / 2.0

        ring = []
        pts_per_side = 6
        corners = [
            Vector((-half_w, -half_w, z)),
            Vector(( half_w, -half_w, z)),
            Vector(( half_w,  half_w, z)),
            Vector((-half_w,  half_w, z))
        ]

        for c in range(4):
            c1_corner = corners[c]
            c2_corner = corners[(c + 1) % 4]
            for s in range(pts_per_side):
                pos = c1_corner.lerp(c2_corner, s / pts_per_side)
                v = bm.verts.new(pos)
                ring.append(v)

        ab_rings.append(ring)

    num_ab_verts = len(ab_rings[0])
    for l in range(ab_layers):
        r1_ring = ab_rings[l]
        r2_ring = ab_rings[l + 1]
        for v_i in range(num_ab_verts):
            v_next = (v_i + 1) % num_ab_verts
            bm.faces.new([r1_ring[v_i], r1_ring[v_next], r2_ring[v_next], r2_ring[v_i]])

    bm.faces.new(ab_rings[-1])

    capital_obj = finish_bmesh(bm, "Capital")
    parts.append(capital_obj)

    # -------------------------------------------------------------
    # E. JOIN ALL PARTS
    # -------------------------------------------------------------
    bpy.ops.object.select_all(action='DESELECT')
    for obj in parts:
        obj.select_set(True)
    bpy.context.view_layer.objects.active = parts[0]
    bpy.ops.object.join()

    pillar = bpy.context.active_object
    pillar.name = "Weathered_Classical_Pillar"

    # -------------------------------------------------------------
    # F. GEOMETRIC WEATHERING & DISTRESSING
    # -------------------------------------------------------------
    # Subdivide mesh to provide geometry density for procedural erosion
    sub_mod = pillar.modifiers.new(name="Subsurf", type='SUBSURF')
    sub_mod.levels = 1
    sub_mod.render_levels = 1
    bpy.ops.object.modifier_apply(modifier="Subsurf")

    bm = bmesh.new()
    bm.from_mesh(pillar.data)
    bm.verts.ensure_lookup_table()
    bm.faces.ensure_lookup_table()

    random.seed(42)
    noise_seed = 101

    # Define fracture / chip impact centers (simulating heavy stone wear & broken corners)
    chip_centers = [
        (Vector((0.55, 0.55, 4.25)), 0.20, 0.08),
        (Vector((-0.55, 0.55, 4.22)), 0.16, 0.06),
        (Vector((0.55, -0.55, 4.20)), 0.22, 0.09),
        (Vector((0.58, 0.58, 0.02)), 0.24, 0.10),
        (Vector((-0.58, -0.58, 0.05)), 0.20, 0.08),
        (Vector((0.38, 0.10, 2.10)), 0.28, 0.06),
        (Vector((-0.35, -0.15, 1.20)), 0.22, 0.05),
    ]

    for v in bm.verts:
        p = v.co
        n = v.normal

        # Multi-scale procedural noise displacement for weathered stone surface
        n_micro = noise.noise_vector(p * 14.0 + Vector((noise_seed, 0, 0)))
        n_med = noise.fractal(p * 3.8 + Vector((0, noise_seed, 0)), H=0.7, lacunarity=2.0, octaves=3)
        n_warp = noise.noise_vector(p * 0.9)

        disp_amount = (n_micro.x * 0.004) + (n_med * 0.012) + (n_warp.x * 0.008)

        # Height-dependent weathering mask
        height_factor = 1.0 + 0.4 * (math.cos(p.z / 4.3 * math.pi * 2.0) + 1.0)
        disp_amount *= height_factor

        v.co += n * disp_amount

        # Structural corner chips & fractures
        for center, radius, depth in chip_centers:
            dist = (v.co - center).length
            if dist < radius:
                chip_factor = (1.0 - (dist / radius)) ** 1.8
                bite_vec = (center - v.co).normalized()
                fracture_noise = noise.noise_vector(v.co * 22.0).x * 0.025
                v.co += (bite_vec * depth + n * fracture_noise) * chip_factor

    bm.normal_update()
    bm.to_mesh(pillar.data)
    bm.free()

    # -------------------------------------------------------------
    # G. SHADING & POSITIONING
    # -------------------------------------------------------------
    for poly in pillar.data.polygons:
        poly.use_smooth = True

    pillar.data.use_auto_smooth = True
    pillar.data.auto_smooth_angle = math.radians(38)

    weighted_norm = pillar.modifiers.new(name="WeightedNormal", type='WEIGHTED_NORMAL')
    weighted_norm.keep_sharp = True

    # Center origin to bottom center of pillar
    bpy.ops.object.origin_set(type='ORIGIN_GEOMETRY', center='BOUNDS')
    pillar.location = (0, 0, 0)

    bbox = [pillar.matrix_world @ Vector(corner) for corner in pillar.bound_box]
    min_z = min(b.z for b in bbox)
    pillar.location.z -= min_z

    return pillar

create_weathered_pillar()
