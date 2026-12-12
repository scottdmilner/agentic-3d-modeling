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
    NUM_SEGMENTS = 30
    ANGLE_SPREAD = math.radians(205)
    R_INNER = 0.05
    R_OUTER_MAX = 0.82
    RADIAL_STEPS = 20
    SPLIT_T = 0.38  # Fraction from inner radius where leaf blade splits into ribbons

    # ---------------------------------------------------------
    # 1. Create Leaf Blade Mesh
    # ---------------------------------------------------------
    blade_mesh = bpy.data.meshes.new("FanPalmBladeMesh")
    blade_obj = bpy.data.objects.new("FanPalmBlade", blade_mesh)
    bpy.context.collection.objects.link(blade_obj)

    bm = bmesh.new()

    segment_grid = []

    for i in range(NUM_SEGMENTS):
        # Angular position of current segment center
        t_seg = i / (NUM_SEGMENTS - 1)
        angle_c = -ANGLE_SPREAD / 2.0 + t_seg * ANGLE_SPREAD

        # Silhouette length variation (center segments longest, side shorter)
        normalized_angle = angle_c / (ANGLE_SPREAD / 2.0)
        r_max = R_OUTER_MAX * (1.0 - 0.32 * (normalized_angle ** 2) - 0.08 * (normalized_angle ** 4))
        r_max *= 1.0 + 0.015 * math.sin(i * 1.8)  # Subtle organic irregularity

        segment_verts = []

        for j in range(RADIAL_STEPS + 1):
            t_rad = j / RADIAL_STEPS

            # Radial distance
            r = R_INNER + t_rad * (r_max - R_INNER)

            # Curved arch along length + droop near outer tip
            z_droop = -0.26 * (t_rad ** 2.2) + 0.03 * math.sin(t_rad * math.pi)
            z_droop -= 0.10 * (abs(normalized_angle) ** 1.8) * t_rad

            # Segment width angle
            base_w_angle = (ANGLE_SPREAD / NUM_SEGMENTS) * 0.5

            if t_rad < SPLIT_T:
                gap_factor = 0.0
            else:
                # Smoothly open gap between individual segment ribbons
                st = (t_rad - SPLIT_T) / (1.0 - SPLIT_T)
                gap_factor = (st ** 0.65) * 0.35

            w_angle = base_w_angle * (1.0 - gap_factor)

            # Taper to point at segment tip
            if t_rad > 0.88:
                tip_t = (t_rad - 0.88) / 0.12
                w_angle *= (1.0 - tip_t)

            w_angle = max(w_angle, 0.0001)

            # V-fold accordion depth (pleating structure)
            fold_h = 0.026 * math.sin(t_rad * math.pi * 0.85) * (1.0 - 0.25 * abs(normalized_angle))

            # Left/Right angles
            angle_l = angle_c - w_angle
            angle_r = angle_c + w_angle

            wave = 0.004 * math.sin(t_rad * 12.0 + i * 0.9)

            # Coordinates for Center Peak, Left Valley, Right Valley
            v_c_pos = Vector((
                r * math.sin(angle_c),
                -r * math.cos(angle_c),
                z_droop + fold_h + wave
            ))

            v_l_pos = Vector((
                r * math.sin(angle_l),
                -r * math.cos(angle_l),
                z_droop - fold_h * 0.45 + wave
            ))

            v_r_pos = Vector((
                r * math.sin(angle_r),
                -r * math.cos(angle_r),
                z_droop - fold_h * 0.45 + wave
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

            try:
                bm.faces.new((vl1, vc1, vc2, vl2))
            except ValueError:
                pass

            try:
                bm.faces.new((vc1, vr1, vr2, vc2))
            except ValueError:
                pass

    # Connect adjacent segments across webbed base (t_rad <= SPLIT_T)
    split_step = int(RADIAL_STEPS * SPLIT_T)
    for i in range(NUM_SEGMENTS - 1):
        grid_a = segment_grid[i]
        grid_b = segment_grid[i + 1]

        # Merge matching edges up to split point
        for j in range(split_step + 1):
            vr_a = grid_a[j][2]
            vl_b = grid_b[j][0]
            vl_b.co = vr_a.co.copy()

        for j in range(split_step):
            vr_a1, vr_a2 = grid_a[j][2], grid_a[j + 1][2]
            vl_b1, vl_b2 = grid_b[j][0], grid_b[j + 1][0]
            try:
                bm.faces.new((vr_a1, vl_b1, vl_b2, vr_a2))
            except ValueError:
                pass

    # Remove overlapping vertices to create a solid webbed base
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=0.002)

    bm.to_mesh(blade_mesh)
    bm.free()

    # Apply Solidify Modifier to blade for physical realistic thickness
    mod_solid = blade_obj.modifiers.new(name="Solidify", type="SOLIDIFY")
    mod_solid.thickness = 0.0018
    mod_solid.offset = 0.0

    # ---------------------------------------------------------
    # 2. Create Petiole (Stem) Mesh
    # ---------------------------------------------------------
    petiole_mesh = bpy.data.meshes.new("PetioleMesh")
    petiole_obj = bpy.data.objects.new("Petiole", petiole_mesh)
    bpy.context.collection.objects.link(petiole_obj)

    bm_p = bmesh.new()

    PETIOLE_STEPS = 28
    PETIOLE_LEN = 0.72

    stem_ring_verts = []

    for s in range(PETIOLE_STEPS + 1):
        t = s / PETIOLE_STEPS

        # Path of the petiole downward from hastula junction (0,0,0)
        y = -t * PETIOLE_LEN
        z = -0.44 * (t ** 1.35) + 0.015 * math.sin(t * math.pi)
        x = 0.015 * math.sin(t * math.pi * 0.7)

        center = Vector((x, y, z))

        # Taper cross section
        rx = 0.013 * (1.0 - 0.22 * t)
        rz = 0.009 * (1.0 - 0.22 * t)

        # D-shaped cross section (flattened on top, rounded underside)
        ring = []
        NUM_CROSS = 10
        for c in range(NUM_CROSS):
            angle = (c / NUM_CROSS) * 2.0 * math.pi
            dx = math.cos(angle) * rx
            dy_local = math.sin(angle) * rz
            if dy_local > 0:
                dy_local *= 0.45  # Flatten upper side

            v_pos = center + Vector((dx, -dy_local * 0.5, dy_local))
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

    # Cap bottom of petiole
    bm_p.faces.new(reversed(stem_ring_verts[-1]))

    # Add sharp lateral spines along petiole edges
    SPINE_COUNT = 18
    for sp in range(SPINE_COUNT):
        t_sp = 0.12 + (sp / SPINE_COUNT) * 0.78
        s_idx = int(t_sp * PETIOLE_STEPS)

        # Left margin spine
        base_v_l = stem_ring_verts[s_idx][0].co
        sp_dir_l = Vector((-0.014, -0.004, 0.004))
        v_sp_tip_l = bm_p.verts.new(base_v_l + sp_dir_l)
        v_sp_b1_l = bm_p.verts.new(base_v_l + Vector((0, 0.007, 0)))
        v_sp_b2_l = bm_p.verts.new(base_v_l + Vector((0, -0.007, 0)))
        bm_p.faces.new((v_sp_b1_l, v_sp_tip_l, v_sp_b2_l))

        # Right margin spine
        base_v_r = stem_ring_verts[s_idx][5].co
        sp_dir_r = Vector((0.014, -0.004, 0.004))
        v_sp_tip_r = bm_p.verts.new(base_v_r + sp_dir_r)
        v_sp_b1_r = bm_p.verts.new(base_v_r + Vector((0, 0.007, 0)))
        v_sp_b2_r = bm_p.verts.new(base_v_r + Vector((0, -0.007, 0)))
        bm_p.faces.new((v_sp_b1_r, v_sp_b2_r, v_sp_tip_r))

    bm_p.to_mesh(petiole_mesh)
    bm_p.free()

    # ---------------------------------------------------------
    # 3. Create Hastula (Junction Boss)
    # ---------------------------------------------------------
    hastula_mesh = bpy.data.meshes.new("HastulaMesh")
    hastula_obj = bpy.data.objects.new("Hastula", hastula_mesh)
    bpy.context.collection.objects.link(hastula_obj)

    bm_h = bmesh.new()

    HASTULA_STEPS = 16
    h_verts_top = []
    h_verts_bot = []

    for h in range(HASTULA_STEPS + 1):
        t_h = h / HASTULA_STEPS
        angle = -math.pi * 0.72 + t_h * math.pi * 1.44

        dist = 0.042 * (1.0 - 0.45 * abs(t_h - 0.5) * 2.0)
        x = math.sin(angle) * dist
        y = -math.cos(angle) * dist * 0.75
        z_top = 0.016 * math.cos((t_h - 0.5) * math.pi)
        z_bot = -0.004

        h_verts_top.append(bm_h.verts.new(Vector((x, y, z_top))))
        h_verts_bot.append(bm_h.verts.new(Vector((x * 0.85, y * 0.85, z_bot))))

    for h in range(HASTULA_STEPS):
        v1, v2 = h_verts_top[h], h_verts_top[h + 1]
        v3, v4 = h_verts_bot[h + 1], h_verts_bot[h]
        bm_h.faces.new((v1, v2, v3, v4))

    center_top = bm_h.verts.new(Vector((0, -0.008, 0.020)))
    for h in range(HASTULA_STEPS):
        bm_h.faces.new((h_verts_top[h], h_verts_top[h + 1], center_top))

    bm_h.to_mesh(hastula_mesh)
    bm_h.free()

    # ---------------------------------------------------------
    # 4. Join Objects & Final Adjustments
    # ---------------------------------------------------------
    # Apply modifier on blade before join
    bpy.context.view_layer.objects.active = blade_obj
    bpy.ops.object.modifier_apply(modifier="Solidify")

    # Select all parts to join
    for obj in [blade_obj, petiole_obj, hastula_obj]:
        obj.select_set(True)

    bpy.context.view_layer.objects.active = blade_obj
    bpy.ops.object.join()

    final_obj = bpy.context.active_object
    final_obj.name = "FanPalmLeaf"

    # Smooth shading
    for poly in final_obj.data.polygons:
        poly.use_smooth = True

    # Set orientational tilt for standard slightly elevated viewing angle
    final_obj.rotation_euler = (
        math.radians(22),
        math.radians(-12),
        math.radians(35)
    )

    # Ensure single object selection at origin
    bpy.ops.object.select_all(action='DESELECT')
    final_obj.select_set(True)

    return final_obj

create_fan_palm_leaf()