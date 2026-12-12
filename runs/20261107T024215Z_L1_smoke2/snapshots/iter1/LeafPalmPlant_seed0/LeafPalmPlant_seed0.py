import math
import random
import bmesh
import bpy
from mathutils import Vector, Matrix

# Clear existing objects in scene
if bpy.context.object:
    bpy.ops.object.mode_set(mode='OBJECT')
bpy.ops.object.select_all(action='SELECT')
bpy.ops.object.delete(use_global=False)

def create_fan_palm_leaf():
    # Parameters
    NUM_SEGMENTS = 36
    ANGLE_SPREAD = math.radians(210)  # Broad 210-degree semi-circular fan blade
    R_INNER = 0.045
    R_OUTER_MAX = 0.88
    RADIAL_STEPS = 24
    SPLIT_T = 0.35  # Fraction from inner radius where leaf blade splits into distinct ribbons

    # ---------------------------------------------------------
    # 1. Create Fan Leaf Blade Mesh
    # ---------------------------------------------------------
    blade_mesh = bpy.data.meshes.new("FanPalmBladeMesh")
    blade_obj = bpy.data.objects.new("FanPalmBlade", blade_mesh)
    bpy.context.collection.objects.link(blade_obj)

    bm = bmesh.new()

    segment_grid = []

    for i in range(NUM_SEGMENTS):
        # Angular position of current segment center along the fan arc
        t_seg = i / (NUM_SEGMENTS - 1)
        angle_c = -ANGLE_SPREAD / 2.0 + t_seg * ANGLE_SPREAD

        # Silhouette length variation (center segments longest, side segments slightly shorter)
        norm_angle = angle_c / (ANGLE_SPREAD / 2.0)
        r_max = R_OUTER_MAX * (1.0 - 0.18 * (norm_angle ** 2) - 0.06 * (norm_angle ** 4))
        r_max *= (1.0 + 0.015 * math.sin(i * 2.1))  # Subtle organic variation

        segment_verts = []

        for j in range(RADIAL_STEPS + 1):
            t_rad = j / RADIAL_STEPS

            # Radial distance
            r = R_INNER + t_rad * (r_max - R_INNER)

            # Height profile: gentle upward arch, slight outer tip droop, mild lateral cupping
            z_arch = 0.07 * math.sin(t_rad * math.pi * 0.75) - 0.08 * (t_rad ** 2.2)
            z_cup = -0.035 * (norm_angle ** 2) * t_rad

            # Segment width angle calculation
            base_w_angle = (ANGLE_SPREAD / NUM_SEGMENTS) * 0.5

            if t_rad < SPLIT_T:
                gap_factor = 0.0
            else:
                # Smoothly open gap between individual segment ribbons beyond split point
                st = (t_rad - SPLIT_T) / (1.0 - SPLIT_T)
                gap_factor = (st ** 0.55) * 0.35

            w_angle = base_w_angle * (1.0 - gap_factor)

            # Taper to sharp point at segment tip
            if t_rad > 0.86:
                tip_t = (t_rad - 0.86) / 0.14
                w_angle *= (1.0 - tip_t * 0.85)

            w_angle = max(w_angle, 0.0001)

            # Accordion pleating depth along radial ribs
            fold_h = 0.018 * t_rad * (1.0 - 0.2 * abs(norm_angle))

            angle_l = angle_c - w_angle
            angle_r = angle_c + w_angle

            # Radiate blade forward (+Y direction) from hastula origin
            v_c_pos = Vector((
                r * math.sin(angle_c),
                r * math.cos(angle_c),
                z_arch + z_cup + fold_h
            ))

            v_l_pos = Vector((
                r * math.sin(angle_l),
                r * math.cos(angle_l),
                z_arch + z_cup - fold_h * 0.5
            ))

            v_r_pos = Vector((
                r * math.sin(angle_r),
                r * math.cos(angle_r),
                z_arch + z_cup - fold_h * 0.5
            ))

            vc = bm.verts.new(v_c_pos)
            vl = bm.verts.new(v_l_pos)
            vr = bm.verts.new(v_r_pos)

            segment_verts.append((vl, vc, vr))

        segment_grid.append(segment_verts)

    # Build faces for individual segment ribbons
    for i in range(NUM_SEGMENTS):
        s_verts = segment_grid[i]
        for j in range(RADIAL_STEPS):
            vl1, vc1, vr1 = s_verts[j]
            vl2, vc2, vr2 = s_verts[j + 1]

            bm.faces.new((vl1, vc1, vc2, vl2))
            bm.faces.new((vc1, vr1, vr2, vc2))

    # Seamlessly connect adjacent segments across solid webbed base (t_rad <= SPLIT_T)
    split_step = int(RADIAL_STEPS * SPLIT_T)
    for i in range(NUM_SEGMENTS - 1):
        grid_a = segment_grid[i]
        grid_b = segment_grid[i + 1]

        for j in range(split_step + 1):
            vr_a = grid_a[j][2]
            vl_b = grid_b[j][0]
            mid_co = (vr_a.co + vl_b.co) * 0.5
            vr_a.co = mid_co
            vl_b.co = mid_co

    # Merge double vertices along webbed base
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=0.001)

    bm.to_mesh(blade_mesh)
    bm.free()

    # Apply Solidify Modifier to blade for physical realistic leaf thickness
    mod_solid = blade_obj.modifiers.new(name="Solidify", type="SOLIDIFY")
    mod_solid.thickness = 0.002
    mod_solid.offset = 0.0

    # ---------------------------------------------------------
    # 2. Create Long Thin Upright Petiole (Stem) Mesh
    # ---------------------------------------------------------
    petiole_mesh = bpy.data.meshes.new("PetioleMesh")
    petiole_obj = bpy.data.objects.new("Petiole", petiole_mesh)
    bpy.context.collection.objects.link(petiole_obj)

    bm_p = bmesh.new()

    PETIOLE_STEPS = 36
    PETIOLE_LEN = 1.35  # Extended, prominent petiole stem

    stem_ring_verts = []

    for s in range(PETIOLE_STEPS + 1):
        t = s / PETIOLE_STEPS

        # Path of petiole extending downward-backward along -Y and -Z from hastula (0,0,0)
        y = -t * PETIOLE_LEN
        z = -t * 0.70 - 0.06 * math.sin(t * math.pi)
        x = 0.008 * math.sin(t * math.pi * 0.8)

        center = Vector((x, y, z))

        # Cross section dimensions, slightly tapering towards blade junction
        rx = 0.011 * (1.0 + 0.35 * t)
        rz = 0.008 * (1.0 + 0.35 * t)

        # D-shaped cross section (flattened top surface, rounded underside)
        ring = []
        NUM_CROSS = 12
        for c in range(NUM_CROSS):
            angle = (c / NUM_CROSS) * 2.0 * math.pi
            dx = math.cos(angle) * rx
            dz = math.sin(angle) * rz
            if dz > 0:
                dz *= 0.4  # Flatten top side facing blade

            v_pos = center + Vector((dx, 0, dz))
            ring.append(bm_p.verts.new(v_pos))

        stem_ring_verts.append(ring)

    # Connect petiole rings
    for s in range(PETIOLE_STEPS):
        ring1 = stem_ring_verts[s]
        ring2 = stem_ring_verts[s + 1]
        for c in range(NUM_CROSS):
            c_next = (c + 1) % NUM_CROSS
            v1, v2 = ring1[c], ring1[c_next]
            v3, v4 = ring2[c_next], ring2[c]
            bm_p.faces.new((v1, v2, v3, v4))

    # Cap bottom end of petiole
    bm_p.faces.new(reversed(stem_ring_verts[-1]))

    # Add sharp lateral spines along petiole margins
    SPINE_COUNT = 24
    for sp in range(SPINE_COUNT):
        t_sp = 0.08 + (sp / SPINE_COUNT) * 0.84
        s_idx = int(t_sp * PETIOLE_STEPS)

        ring = stem_ring_verts[s_idx]

        # Left margin spine
        base_l = ring[0].co
        sp_dir_l = Vector((-0.012, -0.003, 0.003))
        v_tip_l = bm_p.verts.new(base_l + sp_dir_l)
        v_b1_l = bm_p.verts.new(base_l + Vector((0, 0.006, 0)))
        v_b2_l = bm_p.verts.new(base_l + Vector((0, -0.006, 0)))
        bm_p.faces.new((v_b1_l, v_tip_l, v_b2_l))

        # Right margin spine
        base_r = ring[6].co
        sp_dir_r = Vector((0.012, -0.003, 0.003))
        v_tip_r = bm_p.verts.new(base_r + sp_dir_r)
        v_b1_r = bm_p.verts.new(base_r + Vector((0, 0.006, 0)))
        v_b2_r = bm_p.verts.new(base_r + Vector((0, -0.006, 0)))
        bm_p.faces.new((v_b1_r, v_b2_r, v_tip_r))

    bm_p.to_mesh(petiole_mesh)
    bm_p.free()

    # ---------------------------------------------------------
    # 3. Create Hastula (Base Junction Crest)
    # ---------------------------------------------------------
    hastula_mesh = bpy.data.meshes.new("HastulaMesh")
    hastula_obj = bpy.data.objects.new("Hastula", hastula_mesh)
    bpy.context.collection.objects.link(hastula_obj)

    bm_h = bmesh.new()

    HASTULA_STEPS = 20
    h_verts_top = []
    h_verts_bot = []

    for h in range(HASTULA_STEPS + 1):
        t_h = h / HASTULA_STEPS
        angle = -math.pi * 0.75 + t_h * math.pi * 1.5

        dist = 0.045 * (1.0 - 0.4 * abs(t_h - 0.5) * 2.0)
        x = math.sin(angle) * dist
        y = math.cos(angle) * dist * 0.6
        z_top = 0.018 * math.cos((t_h - 0.5) * math.pi)
        z_bot = -0.006

        h_verts_top.append(bm_h.verts.new(Vector((x, y, z_top))))
        h_verts_bot.append(bm_h.verts.new(Vector((x * 0.85, y * 0.85, z_bot))))

    for h in range(HASTULA_STEPS):
        v1, v2 = h_verts_top[h], h_verts_top[h + 1]
        v3, v4 = h_verts_bot[h + 1], h_verts_bot[h]
        bm_h.faces.new((v1, v2, v3, v4))

    center_top = bm_h.verts.new(Vector((0, 0.005, 0.022)))
    for h in range(HASTULA_STEPS):
        bm_h.faces.new((h_verts_top[h], h_verts_top[h + 1], center_top))

    bm_h.to_mesh(hastula_mesh)
    bm_h.free()

    # ---------------------------------------------------------
    # 4. Join Objects & Final Adjustments
    # ---------------------------------------------------------
    # Apply solidify modifier on blade
    bpy.context.view_layer.objects.active = blade_obj
    bpy.ops.object.modifier_apply(modifier="Solidify")

    # Select all leaf components to join into single frond model
    for obj in [blade_obj, petiole_obj, hastula_obj]:
        obj.select_set(True)

    bpy.context.view_layer.objects.active = blade_obj
    bpy.ops.object.join()

    final_obj = bpy.context.active_object
    final_obj.name = "FanPalmLeaf"

    # Smooth shading across geometry
    for poly in final_obj.data.polygons:
        poly.use_smooth = True

    # Set orientational tilt for realistic slightly elevated viewing perspective
    final_obj.rotation_euler = (
        math.radians(18),
        math.radians(-10),
        math.radians(30)
    )

    # Ensure clean single object selection at origin
    bpy.ops.object.select_all(action='DESELECT')
    final_obj.select_set(True)

    return final_obj

create_fan_palm_leaf()
