import math
import bmesh
import bpy
from mathutils import Matrix, Vector


def deterministic_noise_3d(x, y, z):
    """Multi-frequency trigonometric noise function for procedural stone roughness."""
    val = math.sin(x * 9.1 + y * 5.3 + z * 3.7) * 0.4
    val += math.cos(x * 21.3 - y * 17.1 + z * 13.9) * 0.3
    val += math.sin(x * 47.7 + y * 39.1 - z * 31.3) * 0.2
    val += math.cos(x * 93.1 + y * 81.7 + z * 73.3) * 0.1
    return val


def add_subdivided_box(bm, center, size, sub_xy=12, sub_z=4):
    """Generates a cleanly subdivided box with quad faces."""
    cx, cy, cz = center
    sx, sy, sz = size[0] / 2.0, size[1] / 2.0, size[2] / 2.0

    # Top face (+Z)
    v_top = {}
    for ix in range(sub_xy + 1):
        fx = -1.0 + 2.0 * ix / sub_xy
        for iy in range(sub_xy + 1):
            fy = -1.0 + 2.0 * iy / sub_xy
            v_top[(ix, iy)] = bm.verts.new(
                (cx + fx * sx, cy + fy * sy, cz + sz)
            )

    for ix in range(sub_xy):
        for iy in range(sub_xy):
            bm.faces.new([
                v_top[(ix, iy)],
                v_top[(ix + 1, iy)],
                v_top[(ix + 1, iy + 1)],
                v_top[(ix, iy + 1)],
            ])

    # Bottom face (-Z)
    v_bot = {}
    for ix in range(sub_xy + 1):
        fx = -1.0 + 2.0 * ix / sub_xy
        for iy in range(sub_xy + 1):
            fy = -1.0 + 2.0 * iy / sub_xy
            v_bot[(ix, iy)] = bm.verts.new(
                (cx + fx * sx, cy + fy * sy, cz - sz)
            )

    for ix in range(sub_xy):
        for iy in range(sub_xy):
            bm.faces.new([
                v_bot[(ix, iy)],
                v_bot[(ix, iy + 1)],
                v_bot[(ix + 1, iy + 1)],
                v_bot[(ix + 1, iy)],
            ])

    # +X side
    v_px = {}
    for iy in range(sub_xy + 1):
        fy = -1.0 + 2.0 * iy / sub_xy
        for iz in range(sub_z + 1):
            fz = -1.0 + 2.0 * iz / sub_z
            v_px[(iy, iz)] = bm.verts.new(
                (cx + sx, cy + fy * sy, cz + fz * sz)
            )

    for iy in range(sub_xy):
        for iz in range(sub_z):
            bm.faces.new([
                v_px[(iy, iz)],
                v_px[(iy + 1, iz)],
                v_px[(iy + 1, iz + 1)],
                v_px[(iy, iz + 1)],
            ])

    # -X side
    v_nx = {}
    for iy in range(sub_xy + 1):
        fy = -1.0 + 2.0 * iy / sub_xy
        for iz in range(sub_z + 1):
            fz = -1.0 + 2.0 * iz / sub_z
            v_nx[(iy, iz)] = bm.verts.new(
                (cx - sx, cy + fy * sy, cz + fz * sz)
            )

    for iy in range(sub_xy):
        for iz in range(sub_z):
            bm.faces.new([
                v_nx[(iy, iz)],
                v_nx[(iy, iz + 1)],
                v_nx[(iy + 1, iz + 1)],
                v_nx[(iy + 1, iz)],
            ])

    # +Y side
    v_py = {}
    for ix in range(sub_xy + 1):
        fx = -1.0 + 2.0 * ix / sub_xy
        for iz in range(sub_z + 1):
            fz = -1.0 + 2.0 * iz / sub_z
            v_py[(ix, iz)] = bm.verts.new(
                (cx + fx * sx, cy + sy, cz + fz * sz)
            )

    for ix in range(sub_xy):
        for iz in range(sub_z):
            bm.faces.new([
                v_py[(ix, iz)],
                v_py[(ix, iz + 1)],
                v_py[(ix + 1, iz + 1)],
                v_py[(ix + 1, iz)],
            ])

    # -Y side
    v_ny = {}
    for ix in range(sub_xy + 1):
        fx = -1.0 + 2.0 * ix / sub_xy
        for iz in range(sub_z + 1):
            fz = -1.0 + 2.0 * iz / sub_z
            v_ny[(ix, iz)] = bm.verts.new(
                (cx + fx * sx, cy - sy, cz + fz * sz)
            )

    for ix in range(sub_xy):
        for iz in range(sub_z):
            bm.faces.new([
                v_ny[(ix, iz)],
                v_ny[(ix + 1, iz)],
                v_ny[(ix + 1, iz + 1)],
                v_ny[(ix, iz + 1)],
            ])


def build_profile_rings(bm, profile, z_start, z_end, v_res=24, r_res=96):
    """Revolves a interpolated 2D profile curve to form round mouldings."""
    height = z_end - z_start
    rings = []

    for i in range(v_res + 1):
        t = i / v_res
        z = z_start + t * height

        # Interpolate profile curve
        r_curr = profile[0][1]
        for k in range(len(profile) - 1):
            t0, r0 = profile[k]
            t1, r1 = profile[k + 1]
            if t0 <= t <= t1:
                fac = (t - t0) / (t1 - t0)
                fac_smooth = fac * fac * (3.0 - 2.0 * fac)
                r_curr = r0 + (r1 - r0) * fac_smooth
                break

        ring = []
        for s in range(r_res):
            angle = 2.0 * math.pi * s / r_res
            x = r_curr * math.cos(angle)
            y = r_curr * math.sin(angle)
            v = bm.verts.new((x, y, z))
            ring.append(v)
        rings.append(ring)

    for r in range(v_res):
        r1 = rings[r]
        r2 = rings[r + 1]
        for s in range(r_res):
            sn = (s + 1) % r_res
            bm.faces.new([r1[s], r1[sn], r2[sn], r2[s]])


def build_fluted_shaft(
    bm, z_start=0.85, z_end=4.25, v_res=64, r_res=96, num_flutes=24
):
    """Builds a classical fluted shaft with entasis and fillet arrises."""
    height = z_end - z_start
    r_bottom = 0.44
    r_top = 0.37

    rings = []
    for i in range(v_res + 1):
        t = i / v_res
        z = z_start + t * height

        # Classical Entasis curve
        entasis = 0.016 * math.sin(t * math.pi)
        r_curr = r_bottom + (r_top - r_bottom) * (t**1.1) + entasis

        # Smooth groove fade near shaft ends
        fade_bot = min(1.0, max(0.0, t / 0.04))
        fade_top = min(1.0, max(0.0, (1.0 - t) / 0.04))
        flute_weight = (
            math.sin(fade_bot * math.pi * 0.5)
            * math.sin(fade_top * math.pi * 0.5)
        )

        ring = []
        for s in range(r_res):
            angle = 2.0 * math.pi * s / r_res

            # Classical flute profile: 24 concave channels with flat arrises between them
            flute_phase = (angle * num_flutes / (2.0 * math.pi)) % 1.0

            if 0.10 <= flute_phase <= 0.90:
                norm_phase = (flute_phase - 0.10) / 0.80
                groove_shape = math.sin(norm_phase * math.pi)
                groove_depth = 0.024 * groove_shape * flute_weight
            else:
                groove_depth = 0.0

            r_vert = r_curr - groove_depth
            x = r_vert * math.cos(angle)
            y = r_vert * math.sin(angle)

            v = bm.verts.new((x, y, z))
            ring.append(v)
        rings.append(ring)

    for r in range(v_res):
        r1 = rings[r]
        r2 = rings[r + 1]
        for s in range(r_res):
            sn = (s + 1) % r_res
            bm.faces.new([r1[s], r1[sn], r2[sn], r2[s]])


def build_volute_scrolls(bm, z_center=4.48, r_center=0.52):
    """Builds decorative Ionic spiral volute ribbons under capital corners."""
    volute_angles = [
        math.pi / 4.0,
        3.0 * math.pi / 4.0,
        5.0 * math.pi / 4.0,
        7.0 * math.pi / 4.0,
    ]
    num_pts = 20
    turns = 1.8
    ribbon_width = 0.085

    for ang in volute_angles:
        cos_a, sin_a = math.cos(ang), math.sin(ang)
        center = Vector((r_center * cos_a, r_center * sin_a, z_center))

        out_vec = Vector((cos_a, sin_a, 0.0))
        side_vec = Vector((-sin_a, cos_a, 0.0))
        up_vec = Vector((0.0, 0.0, 1.0))

        left_verts = []
        right_verts = []

        for p in range(num_pts):
            t = p / (num_pts - 1)
            theta = t * turns * 2.0 * math.pi
            r_sp = 0.11 * math.exp(-0.28 * theta)

            local_side = r_sp * math.cos(theta)
            local_up = r_sp * math.sin(theta)

            pos = (
                center
                + side_vec * local_side
                + up_vec * local_up
                + out_vec * (0.02 * (1.0 - t))
            )

            w = ribbon_width * (1.0 - 0.45 * t)
            vl = bm.verts.new(pos - out_vec * (w * 0.5))
            vr = bm.verts.new(pos + out_vec * (w * 0.5))
            left_verts.append(vl)
            right_verts.append(vr)

        for p in range(num_pts - 1):
            bm.faces.new([
                left_verts[p],
                left_verts[p + 1],
                right_verts[p + 1],
                right_verts[p],
            ])


def build_abacus(
    bm, z_bot=4.55, z_top=4.80, width=1.24, layers=6, pts_per_side=4
):
    """Builds the molded flat square abacus at the top of the capital."""
    height = z_top - z_bot
    rings = []

    for l in range(layers + 1):
        t = l / layers
        z = z_bot + t * height

        # Subtle classical molded profile flare
        if t < 0.25:
            s_fac = 0.94 + 0.06 * (t / 0.25)
        elif t > 0.75:
            s_fac = 1.0 + 0.05 * ((t - 0.75) / 0.25)
        else:
            s_fac = 1.0

        w_curr = width * s_fac
        hw = w_curr * 0.5

        side_corners = [
            Vector((-hw, -hw, z)),
            Vector((hw, -hw, z)),
            Vector((hw, hw, z)),
            Vector((-hw, hw, z)),
        ]

        ring = []
        for c in range(4):
            c1 = side_corners[c]
            c2 = side_corners[(c + 1) % 4]
            for s in range(pts_per_side):
                pos = c1.lerp(c2, s / pts_per_side)
                v = bm.verts.new(pos)
                ring.append(v)
        rings.append(ring)

    num_v = len(rings[0])
    for l in range(layers):
        r1 = rings[l]
        r2 = rings[l + 1]
        for i in range(num_v):
            inxt = (i + 1) % num_v
            bm.faces.new([r1[i], r1[inxt], r2[inxt], r2[i]])

    # Top surface cap face
    bm.faces.new(rings[-1])


def create_weathered_pillar():
    # 1. Clear existing scene objects
    bpy.ops.object.select_all(action='SELECT')
    bpy.ops.object.delete()

    bm = bmesh.new()

    # 2. STEPPED RECTANGULAR PLINTH (BASE)
    # Lower Plinth Block
    add_subdivided_box(
        bm, center=(0, 0, 0.125), size=(1.40, 1.40, 0.25), sub_xy=12, sub_z=4
    )
    # Upper Plinth Step
    add_subdivided_box(
        bm, center=(0, 0, 0.35), size=(1.18, 1.18, 0.20), sub_xy=12, sub_z=4
    )

    # 3. BASE MOULDINGS (Torus & Scotia Profile)
    base_profile = [
        (0.00, 0.58),  # Resting on upper plinth
        (0.15, 0.58),
        (0.35, 0.51),  # Scotia curve
        (0.50, 0.47),  # Deep inner fillet
        (0.65, 0.50),
        (0.85, 0.53),  # Upper torus apex
        (1.00, 0.44),  # Shaft bottom
    ]
    build_profile_rings(
        bm, base_profile, z_start=0.45, z_end=0.85, v_res=20, r_res=96
    )

    # 4. FLUTED SHAFT
    build_fluted_shaft(
        bm, z_start=0.85, z_end=4.25, v_res=64, r_res=96, num_flutes=24
    )

    # 5. CAPITAL (ASTRAGAL, NECKING & ECHINUS FLARE)
    cap_profile = [
        (0.00, 0.37),  # Top of shaft
        (0.12, 0.40),  # Astragal bead
        (0.24, 0.37),
        (0.45, 0.37),  # Necking band
        (0.70, 0.46),  # Echinus flare
        (0.90, 0.56),
        (1.00, 0.59),  # Top under abacus
    ]
    build_profile_rings(
        bm, cap_profile, z_start=4.25, z_end=4.55, v_res=18, r_res=96
    )

    # Corner Volute Scrolls
    build_volute_scrolls(bm, z_center=4.48, r_center=0.52)

    # 6. FLAT SQUARE ABACUS
    build_abacus(
        bm, z_bot=4.55, z_top=4.80, width=1.24, layers=6, pts_per_side=4
    )

    # 7. MERGE GEOMETRY & APPLY GEOMETRIC WEATHERING / EROSION
    bmesh.ops.remove_doubles(bm, verts=list(bm.verts), dist=0.0005)

    bm.verts.ensure_lookup_table()
    bm.faces.ensure_lookup_table()
    bm.normal_update()

    # Weathering focus points for stone edge fractures & chips
    chip_focuses = [
        # Top abacus corners
        (Vector((0.62, 0.62, 4.78)), 0.28, 0.12),
        (Vector((-0.62, 0.62, 4.76)), 0.24, 0.10),
        (Vector((0.62, -0.62, 4.75)), 0.26, 0.11),
        (Vector((-0.62, -0.62, 4.77)), 0.22, 0.09),
        # Base plinth corners
        (Vector((0.68, 0.68, 0.05)), 0.30, 0.13),
        (Vector((-0.68, 0.68, 0.05)), 0.25, 0.10),
        (Vector((0.68, -0.68, 0.05)), 0.28, 0.12),
        (Vector((-0.68, -0.68, 0.05)), 0.24, 0.09),
        # Shaft weathering erosion bites
        (Vector((0.40, 0.10, 2.20)), 0.35, 0.05),
        (Vector((-0.36, -0.15, 1.40)), 0.30, 0.04),
        (Vector((0.10, -0.38, 3.10)), 0.28, 0.04),
    ]

    for v in bm.verts:
        p = v.co
        norm = v.normal if v.normal.length > 0.001 else Vector((0, 0, 1))

        # Procedural multi-frequency stone surface roughness
        n1 = deterministic_noise_3d(p.x * 3.0, p.y * 3.0, p.z * 3.0)
        n2 = deterministic_noise_3d(p.x * 11.0 + 40.0, p.y * 11.0, p.z * 11.0)
        n3 = deterministic_noise_3d(p.x * 32.0, p.y * 32.0 + 20.0, p.z * 32.0)

        disp = n1 * 0.006 + n2 * 0.003 + n3 * 0.0015

        # Extra base wear near ground
        if p.z < 0.5:
            disp *= 1.0 + 0.5 * (1.0 - p.z / 0.5)

        # Erosion chips and corner fractures
        total_chip = 0.0
        for center, radius, depth in chip_focuses:
            dist = (p - center).length
            if dist < radius:
                factor = (1.0 - dist / radius) ** 1.5
                chip_n = 0.5 + 0.5 * deterministic_noise_3d(
                    p.x * 30.0, p.y * 30.0, p.z * 30.0
                )
                total_chip += factor * depth * chip_n

        v.co += norm * disp - norm * total_chip

    bm.normal_update()

    # 8. CONVERT BMESH TO MESH OBJECT
    mesh = bpy.data.meshes.new("WeatheredPillarMesh")
    bm.to_mesh(mesh)
    bm.free()

    pillar = bpy.data.objects.new("Weathered_Classical_Pillar", mesh)
    bpy.context.collection.objects.link(pillar)

    # Smooth shading
    for poly in mesh.polygons:
        poly.use_smooth = True

    # Weighted normal modifier for realistic sharp architectural bevel highlights
    weighted_norm = pillar.modifiers.new(
        name="WeightedNormal", type='WEIGHTED_NORMAL'
    )
    weighted_norm.keep_sharp = True

    # Position origin at exact bottom center of the bounding box
    bpy.ops.object.select_all(action='DESELECT')
    pillar.select_set(True)
    bpy.context.view_layer.objects.active = pillar
    bpy.ops.object.origin_set(type='ORIGIN_GEOMETRY', center='BOUNDS')

    bbox = [pillar.matrix_world @ Vector(corner) for corner in pillar.bound_box]
    min_z = min(b.z for b in bbox)
    pillar.location = Vector((0, 0, -min_z))

    return pillar


create_weathered_pillar()
