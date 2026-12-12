import bpy
import bmesh
import math
from mathutils import Vector, Euler


def clear_scene():
    """Clear all objects and reset cursor in Blender scene."""
    bpy.ops.wm.read_factory_settings(use_empty=True)
    for obj in list(bpy.data.objects):
        bpy.data.objects.remove(obj, do_unlink=True)
    bpy.context.scene.cursor.location = (0, 0, 0)


def smoothstep(edge0, edge1, x):
    t = max(0.0, min(1.0, (x - edge0) / (edge1 - edge0)))
    return t * t * (3.0 - 2.0 * t)


# Polar control points for right side of maple leaf (phi = theta - pi/2)
# Pairs of (angle_in_radians, radius_normalized)
RIGHT_CONTROL_POINTS = [
    (0.00, 1.45),   # Central main tip
    (0.12, 1.15),   # Central right notch
    (0.24, 1.25),   # Central right sub-tip
    (0.40, 0.85),   # Upper inner notch
    (0.52, 0.92),   # Central lobe lower tooth
    (0.72, 0.44),   # Deep Sinus 1 (Central <-> Upper Lateral)
    (0.88, 0.82),   # Upper-lateral lobe upper tooth
    (1.02, 0.76),   # Upper-lateral lobe notch
    (1.18, 1.10),   # Upper-lateral MAIN TIP
    (1.34, 0.72),   # Upper-lateral lower tooth
    (1.55, 0.35),   # Deep Sinus 2 (Upper Lateral <-> Lower Basal)
    (1.72, 0.55),   # Lower-basal upper tooth
    (1.90, 0.72),   # Lower-basal MAIN TIP
    (2.10, 0.45),   # Lower-basal lower tooth
    (2.35, 0.20),   # Basal notch
    (2.65, 0.06),   # Near stem base
    (2.85, 0.04),   # Stem attachment
]


def interpolate_base_radius(phi_abs):
    """Interpolate smooth leaf radius along polar control points."""
    pts = RIGHT_CONTROL_POINTS
    if phi_abs <= pts[0][0]:
        return pts[0][1]
    if phi_abs >= pts[-1][0]:
        return pts[-1][1]

    for i in range(len(pts) - 1):
        p0 = pts[i]
        p1 = pts[i + 1]
        if p0[0] <= phi_abs <= p1[0]:
            t = (phi_abs - p0[0]) / (p1[0] - p0[0])
            t_smooth = 0.5 * (1.0 - math.cos(t * math.pi))
            return p0[1] * (1.0 - t_smooth) + p1[1] * t_smooth
    return pts[-1][1]


def get_leaf_radius(theta):
    """Calculate maple leaf perimeter radius including serrated sharp teeth."""
    phi = theta - math.pi / 2.0
    while phi > math.pi:
        phi -= 2.0 * math.pi
    while phi < -math.pi:
        phi += 2.0 * math.pi

    phi_abs = abs(phi)
    r_base = interpolate_base_radius(phi_abs)

    # Damping serration near main tips and deep sinuses
    main_tips = [0.0, 1.18, 1.90]
    main_sinuses = [0.72, 1.55, 2.85]

    dist_tip = min(abs(phi_abs - t) for t in main_tips)
    dist_sinus = min(abs(phi_abs - s) for s in main_sinuses)

    tooth_amp = smoothstep(0.04, 0.18, dist_tip) * smoothstep(0.03, 0.12, dist_sinus)

    # Sharp forward-leaning sawtooth for realistic edge teeth
    tooth_freq = 42.0
    saw = (phi_abs * tooth_freq) % 1.0
    saw_shaped = math.pow(saw, 0.65) if saw < 0.65 else math.pow((1.0 - saw) / 0.35, 1.3)
    tooth_val = (saw_shaped - 0.35) * 0.055 * tooth_amp

    # Subtle asymmetric noise for natural organic feel
    noise = 0.012 * math.sin(7.0 * phi) * math.cos(13.0 * phi)

    return max(0.02, r_base * (1.0 + tooth_val) + noise)


def get_leaf_z(x, y, r, theta):
    """Calculate 3D undulation and puckering height across leaf surface."""
    phi = theta - math.pi / 2.0
    while phi > math.pi:
        phi -= 2.0 * math.pi
    while phi < -math.pi:
        phi += 2.0 * math.pi
    phi_abs = abs(phi)

    r_max = interpolate_base_radius(phi_abs)
    r_norm = min(1.0, r / max(0.01, r_max))

    # 1. Main Lobe Arching (downward curve towards tips)
    z_arch = -0.11 * math.pow(r_norm, 1.7) + 0.035 * math.sin(r_norm * math.pi)

    # 2. Tissue puckering between primary veins
    vein_angles = [0.0, 1.18, 1.90]
    min_vein_dist = min(abs(phi_abs - v) for v in vein_angles)
    pucker_factor = math.sin(min(1.0, min_vein_dist / 0.55) * math.pi)
    z_pucker = 0.045 * r_norm * math.pow(pucker_factor, 1.4)

    # 3. Central cupping along Y axis
    z_cup = 0.03 * (1.0 - math.exp(-3.0 * abs(x))) * (1.0 - 0.4 * r_norm)

    # 4. Secondary surface wave noise
    z_wave = 0.018 * math.sin(4.5 * x + 2.5 * y) + 0.012 * math.cos(6.0 * x - 3.5 * y)

    return z_arch + z_pucker + z_cup + z_wave


def create_blade_mesh(N_rings=36, N_sectors=160):
    """Generate the 3D palmate leaf blade geometry using a polar grid BMesh."""
    bm = bmesh.new()

    theta_start = -math.pi / 2.0 + 0.22
    theta_end = 3.0 * math.pi / 2.0 - 0.22

    v_center = bm.verts.new((0.0, 0.0, 0.0))
    vert_grid = []

    for i in range(1, N_rings + 1):
        ring_verts = []
        t_r = math.pow(i / float(N_rings), 1.1)

        for j in range(N_sectors):
            t_s = j / float(N_sectors - 1)
            theta = theta_start + t_s * (theta_end - theta_start)

            r_max = get_leaf_radius(theta)
            r = r_max * t_r

            x = r * math.cos(theta)
            y = r * math.sin(theta)
            z = get_leaf_z(x, y, r, theta)

            # Accentuate primary tip points on outer ring
            if i == N_rings:
                phi_abs = abs(theta - math.pi / 2.0)
                for main_tip in [0.0, 1.18, 1.90]:
                    if abs(phi_abs - main_tip) < 0.025:
                        x *= 1.04
                        y *= 1.04
                        break

            v = bm.verts.new((x, y, z))
            ring_verts.append(v)
        vert_grid.append(ring_verts)

    # Create center fan faces
    for j in range(N_sectors - 1):
        bm.faces.new((v_center, vert_grid[0][j], vert_grid[0][j + 1]))

    # Create quad faces for surrounding rings
    for i in range(N_rings - 1):
        r_curr = vert_grid[i]
        r_next = vert_grid[i + 1]
        for j in range(N_sectors - 1):
            v1 = r_curr[j]
            v2 = r_curr[j + 1]
            v3 = r_next[j + 1]
            v4 = r_next[j]
            bm.faces.new((v1, v2, v3, v4))

    bm.verts.ensure_lookup_table()
    bm.faces.ensure_lookup_table()
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])

    mesh = bpy.data.meshes.new("MapleBladeMesh")
    bm.to_mesh(mesh)
    bm.free()

    blade_obj = bpy.data.objects.new("MapleBlade", mesh)
    bpy.context.collection.objects.link(blade_obj)
    return blade_obj


def create_tube_from_path(bm, path_with_radius, sides=8):
    """Build a smooth 3D tapered tube around a list of (Vector, radius) points."""
    if len(path_with_radius) < 2:
        return

    rings_verts = []

    for idx, (co, rad) in enumerate(path_with_radius):
        if idx == 0:
            tangent = (path_with_radius[1][0] - co).normalized()
        elif idx == len(path_with_radius) - 1:
            tangent = (co - path_with_radius[idx - 1][0]).normalized()
        else:
            tangent = (path_with_radius[idx + 1][0] - path_with_radius[idx - 1][0]).normalized()

        up = Vector((0, 0, 1))
        if abs(tangent.dot(up)) > 0.88:
            up = Vector((1, 0, 0))
        normal = tangent.cross(up).normalized()
        binormal = tangent.cross(normal).normalized()

        ring = []
        for s in range(sides):
            angle = 2.0 * math.pi * s / sides
            offset = (normal * math.cos(angle) + binormal * math.sin(angle)) * rad
            v = bm.verts.new(co + offset)
            ring.append(v)
        rings_verts.append(ring)

    for r in range(len(rings_verts) - 1):
        ring1 = rings_verts[r]
        ring2 = rings_verts[r + 1]
        for s in range(sides):
            s_next = (s + 1) % sides
            bm.faces.new((ring1[s], ring1[s_next], ring2[s_next], ring2[s]))


def generate_vein_paths():
    """Generate 3D paths for primary and branching secondary veins."""
    paths = []

    # Primary Vein definitions: (end_x, end_y, base_radius, tip_radius, samples)
    primaries = [
        (0.0, 1.45, 0.022, 0.005, 20),      # Central
        (0.85, 0.74, 0.018, 0.004, 18),     # Upper Right
        (-0.85, 0.74, 0.018, 0.004, 18),    # Upper Left
        (0.68, -0.23, 0.014, 0.003, 15),    # Lower Right
        (-0.68, -0.23, 0.014, 0.003, 15),   # Lower Left
    ]

    for ex, ey, r_base, r_tip, num_s in primaries:
        path = []
        for k in range(num_s):
            t = k / float(num_s - 1)
            cx = ex * t + 0.02 * math.sin(t * math.pi) * (1.0 if ex >= 0 else -1.0)
            cy = ey * t
            cr = math.sqrt(cx * cx + cy * cy)
            ctheta = math.atan2(cy, cx) if cr > 1e-5 else math.pi / 2.0
            cz = get_leaf_z(cx, cy, cr, ctheta) - 0.004  # Positioned along underside

            rad = r_base * (1.0 - 0.75 * t)
            path.append((Vector((cx, cy, cz)), rad))
        paths.append(path)

        # Secondary branching veins radiating towards serrated tips
        branch_t_list = [0.3, 0.5, 0.7, 0.85]
        for bt in branch_t_list:
            k_idx = int(bt * (num_s - 1))
            start_co, start_r = path[k_idx]

            for side in [-1, 1]:
                sec_path = []
                sec_len = 0.22 * (1.0 - 0.4 * bt)
                main_dir = Vector((ex, ey, 0)).normalized()
                angle_offset = side * math.radians(42.0)
                sec_dir = Vector((
                    main_dir.x * math.cos(angle_offset) - main_dir.y * math.sin(angle_offset),
                    main_dir.x * math.sin(angle_offset) + main_dir.y * math.cos(angle_offset),
                    0
                )).normalized()

                sec_num_s = 8
                for sk in range(sec_num_s):
                    st = sk / float(sec_num_s - 1)
                    sx = start_co.x + sec_dir.x * sec_len * st
                    sy = start_co.y + sec_dir.y * sec_len * st
                    sr = math.sqrt(sx * sx + sy * sy)
                    stheta = math.atan2(sy, sx)

                    if sr >= get_leaf_radius(stheta) * 0.94:
                        break

                    sz = get_leaf_z(sx, sy, sr, stheta) - 0.003
                    srad = start_r * 0.55 * (1.0 - 0.7 * st)
                    sec_path.append((Vector((sx, sy, sz)), srad))

                if len(sec_path) >= 2:
                    paths.append(sec_path)

    return paths


def create_veins_mesh():
    """Build the physical 3D vein network mesh."""
    bm = bmesh.new()
    paths = generate_vein_paths()
    for p in paths:
        create_tube_from_path(bm, p, sides=6)

    bm.verts.ensure_lookup_table()
    bm.faces.ensure_lookup_table()
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])

    mesh = bpy.data.meshes.new("MapleVeinsMesh")
    bm.to_mesh(mesh)
    bm.free()

    veins_obj = bpy.data.objects.new("MapleVeins", mesh)
    bpy.context.collection.objects.link(veins_obj)
    return veins_obj


def create_petiole_mesh():
    """Build a long, slender petiole stem extending from the leaf base."""
    bm = bmesh.new()
    num_s = 28
    sides = 12

    path = []
    for i in range(num_s):
        t = i / float(num_s - 1)
        x = -0.045 * math.pow(t, 1.3)
        y = -1.30 * t
        z = -0.16 * t + 0.04 * math.sin(t * math.pi)

        # Flared attachment at leaf junction and thick base node
        if t < 0.12:
            r = 0.030 + 0.022 * (1.0 - t / 0.12) ** 2
        elif t > 0.85:
            r = 0.022 + 0.014 * ((t - 0.85) / 0.15) ** 2
        else:
            r = 0.030 - 0.008 * t

        path.append((Vector((x, y, z)), r))

    create_tube_from_path(bm, path, sides=sides)

    bm.verts.ensure_lookup_table()
    bm.faces.ensure_lookup_table()
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])

    mesh = bpy.data.meshes.new("MaplePetioleMesh")
    bm.to_mesh(mesh)
    bm.free()

    petiole_obj = bpy.data.objects.new("MaplePetiole", mesh)
    bpy.context.collection.objects.link(petiole_obj)
    return petiole_obj


def apply_modifier_safe(obj, modifier):
    """Safely apply a modifier to an object in Blender 5.0 headless mode."""
    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)
    with bpy.context.temp_override(object=obj):
        bpy.ops.object.modifier_apply(modifier=modifier.name)


def main():
    clear_scene()

    # 1. Create component objects
    blade_obj = create_blade_mesh()
    veins_obj = create_veins_mesh()
    petiole_obj = create_petiole_mesh()

    # 2. Add Solidify to leaf blade to create thin 3D sheet thickness
    sol_mod = blade_obj.modifiers.new(name="Solidify", type='SOLIDIFY')
    sol_mod.thickness = 0.006
    sol_mod.offset = 0.0
    apply_modifier_safe(blade_obj, sol_mod)

    # 3. Combine into single coherent maple leaf assembly
    bpy.ops.object.select_all(action='DESELECT')
    blade_obj.select_set(True)
    veins_obj.select_set(True)
    petiole_obj.select_set(True)

    bpy.context.view_layer.objects.active = blade_obj
    bpy.ops.object.join()

    maple_leaf = blade_obj
    maple_leaf.name = "MapleLeaf"

    # 4. Smooth shading & Subdivision Surface modifier for clean curves
    for poly in maple_leaf.data.polygons:
        poly.use_smooth = True

    sub_mod = maple_leaf.modifiers.new(name="Subdivision", type='SUBSURF')
    sub_mod.levels = 2
    sub_mod.render_levels = 2

    # 5. Orient object to present a beautiful three-quarter perspective view
    maple_leaf.rotation_euler = Euler((math.radians(35.0), math.radians(-18.0), math.radians(25.0)), 'XYZ')
    maple_leaf.location = Vector((0.0, 0.1, 0.0))

    # Keep active selection clear and ready
    bpy.context.view_layer.objects.active = maple_leaf
    maple_leaf.select_set(True)


if __name__ == "__main__":
    main()