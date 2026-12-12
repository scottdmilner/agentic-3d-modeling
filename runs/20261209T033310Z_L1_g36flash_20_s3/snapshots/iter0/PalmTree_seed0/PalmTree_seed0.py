import bpy
import bmesh
import math
from mathutils import Vector, Matrix
import random

def build_palm_tree():
    # -------------------------------------------------------------
    # 0. CLEAR EXISTING SCENE
    # -------------------------------------------------------------
    if bpy.ops.object.select_all.poll():
        bpy.ops.object.select_all(action='SELECT')
        bpy.ops.object.delete()

    random.seed(42)

    # Master BMesh to hold all geometry
    bm_master = bmesh.new()

    # -------------------------------------------------------------
    # 1. TRUNK PARAMETERS & GENERATION
    # -------------------------------------------------------------
    z_min, z_max = 0.0, 7.2
    num_rings = 150
    num_segments = 32

    def trunk_radius(z):
        # Base flare
        r_base = 0.38
        # Swollen / bulging mid-section centered around z = 3.0
        bulge = 0.22 * math.exp(-((z - 3.0) / 1.15) ** 2)
        # Upper taper above bulge
        taper = -0.12 * (z / z_max) ** 1.1
        # Top crown neck flare
        flare = 0.06 * math.exp(-((z - 7.2) / 0.35) ** 2)

        r_smooth = r_base + bulge + taper + flare
        # Sharp horizontal rings/ridges characteristic of palm trunks
        ridge = 0.024 * math.sin(z * 34.0)
        return max(0.12, r_smooth + ridge)

    # Build trunk ring vertices
    ring_verts = []
    for i in range(num_rings + 1):
        t = i / num_rings
        z = z_min + t * (z_max - z_min)
        r = trunk_radius(z)

        row = []
        for j in range(num_segments):
            angle = (j / num_segments) * 2.0 * math.pi
            # Subtle organic variation around circumference
            r_var = r + 0.006 * math.sin(6.0 * angle + z * 4.0)
            x = r_var * math.cos(angle)
            y = r_var * math.sin(angle)

            v = bm_master.verts.new((x, y, z))
            row.append(v)
        ring_verts.append(row)

    # Connect trunk quad faces
    for i in range(num_rings):
        row1 = ring_verts[i]
        row2 = ring_verts[i + 1]
        for j in range(num_segments):
            j_next = (j + 1) % num_segments
            bm_master.faces.new((row1[j], row1[j_next], row2[j_next], row2[j]))

    # Bottom cap
    bm_master.faces.new(reversed(ring_verts[0]))

    # -------------------------------------------------------------
    # 2. CLUSTERED FIBROUS STUBS ON BULGE & UPPER TRUNK
    # -------------------------------------------------------------
    stub_z_start, stub_z_end = 1.6, 5.0
    num_stub_rings = 22
    stubs_per_ring = 11

    for sr in range(num_stub_rings):
        st = sr / max(1, num_stub_rings - 1)
        sz = stub_z_start + st * (stub_z_end - stub_z_start)
        sr_radius = trunk_radius(sz)

        # Stagger alternate rows
        angle_offset = (sr % 2) * (math.pi / stubs_per_ring) + random.uniform(-0.06, 0.06)

        for k in range(stubs_per_ring):
            angle = angle_offset + (k / stubs_per_ring) * 2.0 * math.pi + random.uniform(-0.04, 0.04)

            cos_a = math.cos(angle)
            sin_a = math.sin(angle)
            base_pos = Vector((sr_radius * cos_a, sr_radius * sin_a, sz))

            rad_dir = Vector((cos_a, sin_a, 0.0))
            up_dir = Vector((0, 0, 1))
            side_dir = Vector((-sin_a, cos_a, 0.0))

            # Angle stubs outward and upward
            tilt = math.radians(random.uniform(18.0, 32.0))
            stub_dir = (rad_dir * math.cos(tilt) + up_dir * math.sin(tilt)).normalized()
            stub_norm = stub_dir.cross(side_dir).normalized()

            stub_len = random.uniform(0.22, 0.34)
            w_base = random.uniform(0.08, 0.12)
            w_tip = w_base * random.uniform(1.3, 1.6)
            thick = random.uniform(0.018, 0.026)

            # Base vertices attached to trunk
            b0 = bm_master.verts.new(base_pos - side_dir * (w_base * 0.5) - stub_norm * (thick * 0.5))
            b1 = bm_master.verts.new(base_pos + side_dir * (w_base * 0.5) - stub_norm * (thick * 0.5))
            b2 = bm_master.verts.new(base_pos + side_dir * (w_base * 0.5) + stub_norm * (thick * 0.5))
            b3 = bm_master.verts.new(base_pos - side_dir * (w_base * 0.5) + stub_norm * (thick * 0.5))

            # Mid ring (flaring out)
            mid_pos = base_pos + stub_dir * (stub_len * 0.65)
            w_mid = (w_base + w_tip) * 0.5
            m0 = bm_master.verts.new(mid_pos - side_dir * (w_mid * 0.5) - stub_norm * (thick * 0.5))
            m1 = bm_master.verts.new(mid_pos + side_dir * (w_mid * 0.5) - stub_norm * (thick * 0.5))
            m2 = bm_master.verts.new(mid_pos + side_dir * (w_mid * 0.5) + stub_norm * (thick * 0.5))
            m3 = bm_master.verts.new(mid_pos - side_dir * (w_mid * 0.5) + stub_norm * (thick * 0.5))

            # Tip vertices (jagged fibrous split tip)
            tip_pos = base_pos + stub_dir * stub_len
            t0 = bm_master.verts.new(tip_pos - side_dir * (w_tip * 0.5) - stub_norm * (thick * 0.3))
            t1 = bm_master.verts.new(tip_pos + side_dir * (w_tip * 0.5) - stub_norm * (thick * 0.3))
            t2 = bm_master.verts.new(tip_pos + side_dir * (w_tip * 0.2) + stub_norm * (thick * 0.3)) # notched center
            t3 = bm_master.verts.new(tip_pos - side_dir * (w_tip * 0.2) + stub_norm * (thick * 0.3))

            # Faces connecting base to mid
            bm_master.faces.new((b0, b1, m1, m0))
            bm_master.faces.new((b1, b2, m2, m1))
            bm_master.faces.new((b2, b3, m3, m2))
            bm_master.faces.new((b3, b0, m0, m3))

            # Faces connecting mid to tip
            bm_master.faces.new((m0, m1, t1, t0))
            bm_master.faces.new((m1, m2, t2, t1))
            bm_master.faces.new((m2, m3, t3, t2))
            bm_master.faces.new((m3, m0, t0, t3))

            # Tip cap face
            bm_master.faces.new((t0, t1, t2, t3))

    # -------------------------------------------------------------
    # 3. FAN FROND GENERATION FUNCTION
    # -------------------------------------------------------------
    def generate_fan_frond(petiole_len=2.2, fan_radius=1.5, arc_deg=165.0, num_segments=20):
        """Generates a single fan-shaped frond (petiole + pleated palmate leaf blade) in a new BMesh."""
        bm_f = bmesh.new()

        # A. Petiole (leaf stem along +X axis)
        num_pet_steps = 10
        pet_verts = []
        for p in range(num_pet_steps + 1):
            t = p / num_pet_steps
            px = t * petiole_len
            # Slight arching curve along petiole
            pz = 0.35 * t - 0.25 * (t ** 2)

            w = 0.06 * (1.0 - 0.45 * t)
            h = 0.035 * (1.0 - 0.3 * t)

            # Trapezoidal cross-section
            pv0 = bm_f.verts.new((px, -w * 0.5, pz - h * 0.5))
            pv1 = bm_f.verts.new((px,  w * 0.5, pz - h * 0.5))
            pv2 = bm_f.verts.new((px,  w * 0.4, pz + h * 0.5))
            pv3 = bm_f.verts.new((px, -w * 0.4, pz + h * 0.5))
            pet_verts.append((pv0, pv1, pv2, pv3))

        for p in range(num_pet_steps):
            r1 = pet_verts[p]
            r2 = pet_verts[p + 1]
            for c in range(4):
                c_next = (c + 1) % 4
                bm_f.faces.new((r1[c], r1[c_next], r2[c_next], r2[c]))

        # Base cap of petiole
        bm_f.faces.new(reversed(pet_verts[0]))

        # B. Fan Leaf Blade (attached at petiole tip)
        origin_x = petiole_len
        origin_z = 0.35 - 0.25

        arc_rad = math.radians(arc_deg)
        total_rays = 2 * num_segments + 1
        num_rings = 5

        # Grid of vertices for pleated fan blade
        blade_grid = []
        ratios = [0.05, 0.25, 0.55, 0.82, 1.0]

        for i, t_r in enumerate(ratios):
            row = []
            for j in range(total_rays):
                ray_angle = -arc_rad * 0.5 + (j / (total_rays - 1)) * arc_rad

                is_ridge = (j % 2 == 1)
                is_outer = (i == num_rings - 1)

                # Segment tips taper: ridges extend further than valleys
                if is_outer:
                    r_eff = fan_radius if is_ridge else (fan_radius * 0.86)
                else:
                    r_eff = t_r * fan_radius

                bx = origin_x + r_eff * math.cos(ray_angle)
                by = r_eff * math.sin(ray_angle)

                # Pleating Z offsets + downward leaf droop
                droop = -0.22 * (t_r ** 1.8)
                pleat = (0.045 * t_r) if is_ridge else (-0.045 * t_r)
                bz = origin_z + droop + pleat

                v = bm_f.verts.new((bx, by, bz))
                row.append(v)
            blade_grid.append(row)

        # Connect fan blade quad faces (pleated accordion surfaces)
        for i in range(num_rings - 1):
            row1 = blade_grid[i]
            row2 = blade_grid[i + 1]
            for j in range(total_rays - 1):
                bm_f.faces.new((row1[j], row1[j + 1], row2[j + 1], row2[j]))

        return bm_f

    # -------------------------------------------------------------
    # 4. CROWN ASSEMBLY (TIERED FAN FRONDS)
    # -------------------------------------------------------------
    crown_center_z = 7.1

    # Tiers setup: (count, pitch_angle_deg, petiole_len, fan_radius, z_offset, scale_var)
    crown_tiers = [
        # Center emerging spear leaves (tightly folded vertical fronds)
        (3,  75.0, 1.4, 1.1,  0.15, 120.0),
        # Upper tier fronds (pointing upwards)
        (5,  42.0, 1.9, 1.4,  0.08, 160.0),
        # Middle tier fronds (spreading outward)
        (7,  18.0, 2.3, 1.65, 0.00, 170.0),
        # Lower tier fronds (drooping slightly)
        (7, -12.0, 2.4, 1.6, -0.08, 165.0),
        # Lowest tier old fronds (hanging down around top trunk)
        (5, -42.0, 2.1, 1.35, -0.18, 155.0),
    ]

    for count, pitch_deg, p_len, f_rad, z_off, arc_deg in crown_tiers:
        angle_step = 2.0 * math.pi / count
        rot_offset = random.uniform(0, math.pi)

        for idx in range(count):
            yaw = rot_offset + idx * angle_step + random.uniform(-0.08, 0.08)
            pitch = math.radians(pitch_deg + random.uniform(-3.0, 3.0))

            # Generate individual frond
            bm_frond = generate_fan_frond(
                petiole_len=p_len * random.uniform(0.95, 1.05),
                fan_radius=f_rad * random.uniform(0.95, 1.05),
                arc_deg=arc_deg,
                num_segments=20
            )

            # Transformation matrix: Pitch up/down, Yaw around trunk axis, Translate to crown center
            mat_trans = Matrix.Translation((0, 0, crown_center_z + z_off))
            mat_rot_z = Matrix.Rotation(yaw, 4, 'Z')
            mat_rot_y = Matrix.Rotation(-pitch, 4, 'Y')

            transform_mat = mat_trans @ mat_rot_z @ mat_rot_y

            # Transform and merge into master mesh
            for v in bm_frond.verts:
                v.co = transform_mat @ v.co

            # Append frond faces into master BMesh
            vert_map = {}
            for v in bm_frond.verts:
                vert_map[v] = bm_master.verts.new(v.co)

            for f in bm_frond.faces:
                bm_master.faces.new([vert_map[v] for v in f.verts])

            bm_frond.free()

    # -------------------------------------------------------------
    # 5. CONVERT TO BLENDER OBJECT & APPLY FINISHING
    # -------------------------------------------------------------
    mesh_data = bpy.data.meshes.new("PalmTreeMesh")
    bm_master.to_mesh(mesh_data)
    bm_master.free()

    # Enable smooth shading across all polygons
    for poly in mesh_data.polygons:
        poly.use_smooth = True

    palm_obj = bpy.data.objects.new("Palm_Tree", mesh_data)
    bpy.context.collection.objects.link(palm_obj)

    # Set as active and selected
    bpy.context.view_layer.objects.active = palm_obj
    palm_obj.select_set(True)

# Run procedural generator
build_palm_tree()
