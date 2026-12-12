import bpy
import bmesh
import math
import random
from mathutils import Vector, Matrix

# Set seed for reproducible procedural detail
random.seed(42)

def clear_scene():
    bpy.ops.object.select_all(action='SELECT')
    bpy.ops.object.delete(confirm=False)
    for block in bpy.data.meshes:
        bpy.data.meshes.remove(block)
    for block in bpy.data.materials:
        bpy.data.materials.remove(block)
    bpy.context.scene.cursor.location = (0, 0, 0)

clear_scene()

def noise3d(x, y, z):
    """Procedural multi-frequency noise for coarse bark texture."""
    val = math.sin(x * 3.5 + y * 2.1) * math.cos(z * 4.2 + x * 1.7)
    val += 0.5 * math.sin(x * 8.1 - z * 9.3 + y * 4.7)
    val += 0.25 * math.cos(x * 17.3 + y * 19.1 + z * 15.2)
    val += 0.125 * math.sin(x * 35.1 + y * 31.4 + z * 37.8)
    return val

def create_splinter(bm, origin, width, depth, height, tilt_vec, num_segments=4, twist=0.0):
    """
    Creates a single splinter shard with torn fiber subdivisions,
    tapering to a sharp needle or chisel tip.
    """
    up = tilt_vec.normalized()
    ref = Vector((0, 0, 1)) if abs(up.z) < 0.85 else Vector((1, 0, 0))
    tangent = up.cross(ref).normalized()
    binormal = up.cross(tangent).normalized()

    half_w = width * 0.5
    half_d = depth * 0.5

    layers = []
    for s in range(num_segments + 1):
        t = s / num_segments
        w_factor = math.pow(1.0 - t, 0.65)
        d_factor = math.pow(1.0 - t, 1.1)

        jitter = Vector((
            random.uniform(-0.03, 0.03) * (1.0 - t) if 0 < s < num_segments else 0.0,
            random.uniform(-0.03, 0.03) * (1.0 - t) if 0 < s < num_segments else 0.0,
            0.0
        ))

        rot_mat = Matrix.Rotation(twist * t, 3, up)
        cur_tan = rot_mat @ tangent
        cur_bin = rot_mat @ binormal

        pos = origin + up * (height * t) + jitter

        if s == num_segments:
            if random.random() < 0.6:
                v_tip = bm.verts.new(pos)
                layers.append([v_tip])
            else:
                v1 = bm.verts.new(pos - cur_tan * (half_w * 0.12))
                v2 = bm.verts.new(pos + cur_tan * (half_w * 0.12))
                layers.append([v1, v2])
        else:
            w = max(0.002, half_w * w_factor)
            d = max(0.002, half_d * d_factor)
            v0 = bm.verts.new(pos - cur_tan * w - cur_bin * d)
            v1 = bm.verts.new(pos + cur_tan * w - cur_bin * d)
            v2 = bm.verts.new(pos + cur_tan * w + cur_bin * d)
            v3 = bm.verts.new(pos - cur_tan * w + cur_bin * d)
            layers.append([v0, v1, v2, v3])

    for s in range(len(layers) - 1):
        bot = layers[s]
        top = layers[s + 1]

        if len(bot) == 4 and len(top) == 4:
            bm.faces.new((bot[0], bot[1], top[1], top[0]))
            bm.faces.new((bot[1], bot[2], top[2], top[1]))
            bm.faces.new((bot[2], bot[3], top[3], top[2]))
            bm.faces.new((bot[3], bot[0], top[0], top[3]))
        elif len(bot) == 4 and len(top) == 2:
            bm.faces.new((bot[0], bot[1], top[1], top[0]))
            bm.faces.new((bot[1], bot[2], top[1]))
            bm.faces.new((bot[2], bot[3], top[0], top[1]))
            bm.faces.new((bot[3], bot[0], top[0]))
        elif len(bot) == 4 and len(top) == 1:
            bm.faces.new((bot[0], bot[1], top[0]))
            bm.faces.new((bot[1], bot[2], top[0]))
            bm.faces.new((bot[2], bot[3], top[0]))
            bm.faces.new((bot[3], bot[0], top[0]))

def build_tree_stump():
    bm = bmesh.new()

    num_radial = 80
    num_height = 45
    stump_height = 1.35
    base_radius = 1.25
    top_radius = 0.85

    num_roots = 6
    root_offsets = [random.uniform(0, 2 * math.pi) for _ in range(num_roots)]

    # 1. Main Trunk Mesh Construction
    grid_verts = []
    for j in range(num_height):
        v_factor = j / (num_height - 1)
        z_base = v_factor * stump_height

        ring = []
        for i in range(num_radial):
            angle = (i / num_radial) * 2 * math.pi
            r = base_radius * (1.0 - v_factor * 0.32)

            # Flared root base (lower 40% of stump)
            if z_base < 0.55:
                flare_strength = math.pow((0.55 - z_base) / 0.55, 1.8)
                root_wave = sum(math.pow(max(0.0, math.cos(angle - ro)), 4.0) for ro in root_offsets)
                r += 0.48 * flare_strength * root_wave

            # Deep rough bark ridges and coarse bumps
            bark_ridge = 0.09 * math.sin(18 * angle + math.sin(4 * angle))
            bx = r * math.cos(angle)
            by = r * math.sin(angle)
            bumpy = 0.08 * noise3d(bx * 2.3, by * 2.3, z_base * 2.8)
            fine_bark = 0.035 * noise3d(bx * 7.5, by * 7.5, z_base * 8.5)

            # Jagged break contour near upper section
            z_offset = 0.0
            if v_factor > 0.65:
                blend = (v_factor - 0.65) / 0.35
                z_offset = blend * (0.28 * math.sin(3 * angle + 1.1) + 0.14 * math.sin(7 * angle) + 0.09 * noise3d(bx * 4, by * 4, 1.8))

            final_z = max(0.0, z_base + z_offset)
            final_r = max(0.2, r + bark_ridge + bumpy + fine_bark)

            x = final_r * math.cos(angle)
            y = final_r * math.sin(angle)

            v = bm.verts.new((x, y, final_z))
            ring.append(v)
        grid_verts.append(ring)

    # Quad walls for trunk
    for j in range(num_height - 1):
        for i in range(num_radial):
            i_next = (i + 1) % num_radial
            v1 = grid_verts[j][i]
            v2 = grid_verts[j][i_next]
            v3 = grid_verts[j + 1][i_next]
            v4 = grid_verts[j + 1][i]
            bm.faces.new((v1, v2, v3, v4))

    # Bottom cap
    bottom_center = bm.verts.new((0, 0, 0))
    for i in range(num_radial):
        i_next = (i + 1) % num_radial
        bm.faces.new((bottom_center, grid_verts[0][i_next], grid_verts[0][i]))

    # 2. Fractured Top Interior Basin
    num_inner_rings = 5
    top_cap_rings = [grid_verts[-1]]

    for r_idx in range(1, num_inner_rings):
        factor = 1.0 - (r_idx / num_inner_rings)
        ring = []
        for i in range(num_radial):
            outer_v = grid_verts[-1][i]
            cx = outer_v.co.x * factor
            cy = outer_v.co.y * factor
            cz = outer_v.co.z - 0.18 * (1.0 - factor) + 0.08 * math.sin(3 * math.atan2(cy, cx))
            v = bm.verts.new((cx, cy, cz))
            ring.append(v)
        top_cap_rings.append(ring)

    center_z = sum(v.co.z for v in top_cap_rings[-1]) / len(top_cap_rings[-1]) - 0.12
    top_center_v = bm.verts.new((0, 0, center_z))

    for r_idx in range(num_inner_rings - 1):
        r_outer = top_cap_rings[r_idx]
        r_inner = top_cap_rings[r_idx + 1]
        for i in range(num_radial):
            i_next = (i + 1) % num_radial
            bm.faces.new((r_outer[i], r_outer[i_next], r_inner[i_next], r_inner[i]))

    r_innermost = top_cap_rings[-1]
    for i in range(num_radial):
        i_next = (i + 1) % num_radial
        bm.faces.new((r_innermost[i], r_innermost[i_next], top_center_v))

    # 3. Dense Procedural Wood Splinters (Explosive Break Silhouette)
    def add_splinter_layer(count, min_h, max_h, min_w, max_w, r_min_fac, r_max_fac, tilt_max_deg):
        for _ in range(count):
            r_fac = math.sqrt(random.uniform(r_min_fac**2, r_max_fac**2))
            angle = random.uniform(0, 2 * math.pi)

            base_r = top_radius * r_fac
            bx = base_r * math.cos(angle)
            by = base_r * math.sin(angle)
            bz = stump_height + 0.22 * math.sin(3 * angle) - 0.12 * (1.0 - r_fac)

            origin = Vector((bx, by, bz))
            height = random.uniform(min_h, max_h)
            width = random.uniform(min_w, max_w)
            depth = width * random.uniform(0.3, 0.6)

            tilt_angle = math.radians(random.uniform(2, tilt_max_deg))
            tilt_dir_angle = angle + random.uniform(-0.9, 0.9)

            tilt_x = math.sin(tilt_angle) * math.cos(tilt_dir_angle)
            tilt_y = math.sin(tilt_angle) * math.sin(tilt_dir_angle)
            tilt_z = math.cos(tilt_angle)
            tilt_vec = Vector((tilt_x, tilt_y, tilt_z)).normalized()

            segments = random.randint(3, 5)
            twist = random.uniform(-0.35, 0.35)

            create_splinter(bm, origin, width, depth, height, tilt_vec, num_segments=segments, twist=twist)

    # Core heartwood towers (tallest central broken fibers)
    add_splinter_layer(count=9, min_h=1.4, max_h=2.3, min_w=0.11, max_w=0.19, r_min_fac=0.08, r_max_fac=0.42, tilt_max_deg=14)
    # Intermediate splinter shards
    add_splinter_layer(count=65, min_h=0.7, max_h=1.6, min_w=0.045, max_w=0.095, r_min_fac=0.25, r_max_fac=0.82, tilt_max_deg=24)
    # Outer rim sharp torn fragments
    add_splinter_layer(count=50, min_h=0.35, max_h=1.0, min_w=0.05, max_w=0.12, r_min_fac=0.80, r_max_fac=1.03, tilt_max_deg=20)
    # Explosive needle fibers (high density fine detail)
    add_splinter_layer(count=140, min_h=0.25, max_h=0.85, min_w=0.012, max_w=0.032, r_min_fac=0.05, r_max_fac=0.98, tilt_max_deg=38)

    # 4. Peeling Bark Strips along the upper rim
    for _ in range(12):
        ang = random.uniform(0, 2 * math.pi)
        r = top_radius * 0.96
        bx = r * math.cos(ang)
        by = r * math.sin(ang)
        bz = stump_height + 0.15 * math.sin(3 * ang)
        base_pos = Vector((bx, by, bz))

        strip_length = random.uniform(0.3, 0.65)
        strip_width = random.uniform(0.06, 0.11)
        rad_dir = Vector((math.cos(ang), math.sin(ang), 0)).normalized()
        tangent = rad_dir.cross(Vector((0, 0, 1))).normalized()

        num_seg = 4
        prev_verts = None
        for s in range(num_seg + 1):
            t = s / num_seg
            curve_out = 0.14 * math.sin(t * math.pi)
            pos = base_pos + rad_dir * curve_out - Vector((0, 0, strip_length * t))
            w = strip_width * (1.0 - 0.45 * t)
            v1 = bm.verts.new(pos - tangent * (w * 0.5))
            v2 = bm.verts.new(pos + tangent * (w * 0.5))

            if prev_verts:
                bm.faces.new((prev_verts[0], prev_verts[1], v2, v1))
            prev_verts = (v1, v2)

    # Cleanup and normal recalculation
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])

    # Convert BMesh to Mesh object
    mesh = bpy.data.meshes.new("TreeStumpMesh")
    bm.to_mesh(mesh)
    bm.free()

    stump_obj = bpy.data.objects.new("TreeStump", mesh)
    bpy.context.collection.objects.link(stump_obj)
    bpy.context.view_layer.objects.active = stump_obj
    stump_obj.select_set(True)

    # Enable smooth shading for organic surfaces
    bpy.ops.object.shade_smooth()

build_tree_stump()
