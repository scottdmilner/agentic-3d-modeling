import math
import bmesh
import bpy
import mathutils


def clear_scene():
    for obj in list(bpy.data.objects):
        bpy.data.objects.remove(obj, do_unlink=True)
    for mesh in list(bpy.data.meshes):
        bpy.data.meshes.remove(mesh)
    for mat in list(bpy.data.materials):
        bpy.data.materials.remove(mat)


def smoothstep(edge0, edge1, x):
    t = max(0.0, min(1.0, (x - edge0) / (edge1 - edge0)))
    return t * t * (3.0 - 2.0 * t)


def get_half_width(t):
    if t < 0.08:
        # Thin petiole / stem base
        return 0.022
    elif t < 0.20:
        # Smooth transition into leaf blade
        u = smoothstep(0.08, 0.20, t)
        return 0.022 + (0.24 - 0.022) * u
    elif t < 0.65:
        # Elongated narrow body tapering slowly
        u = (t - 0.20) / (0.65 - 0.20)
        return 0.24 - 0.04 * u
    else:
        # Smooth tapering to a sharp pointed apex
        u = (t - 0.65) / (1.0 - 0.65)
        return 0.20 * math.pow(max(0.0, 1.0 - u), 1.3) + 0.0015


def spine_point(t):
    # Overall leaf length = 4.0 units along longitudinal path
    y = -1.6 + t * 4.0
    # Natural arching longitudinal curvature
    z = 0.32 * math.sin(math.pi * math.pow(t, 0.82)) - 0.15 * (t * t)
    # Subtle S-curve lateral sweep
    x = 0.06 * math.sin(math.pi * t * 1.1)
    return mathutils.Vector((x, y, z))


def get_frame(t):
    p = spine_point(t)
    dt = 0.001
    p_next = spine_point(min(1.0, t + dt))
    p_prev = spine_point(max(0.0, t - dt))
    tangent = (p_next - p_prev).normalized()

    ref_up = mathutils.Vector((0, 0, 1))
    if abs(tangent.dot(ref_up)) > 0.92:
        ref_up = mathutils.Vector((1, 0, 0))

    right = ref_up.cross(tangent).normalized()
    up = tangent.cross(right).normalized()

    # Gentle organic twist along length
    twist_angle = 0.18 * math.sin(math.pi * t)
    rot = mathutils.Quaternion(tangent, twist_angle)
    right = rot @ right
    up = rot @ up

    return p, right, up, tangent


def cap_loop(bm, loop_verts, reverse=False):
    """Caps a 16-vertex boundary loop with a 4x4 quad grid (100% quads)."""
    if reverse:
        loop_verts = list(reversed(loop_verts))

    grid = [[None for _ in range(5)] for _ in range(5)]

    # Map boundary vertices to grid perimeter
    for c in range(5):
        grid[0][c] = loop_verts[c]
    for r in range(1, 5):
        grid[r][4] = loop_verts[4 + r]
    for c in range(3, -1, -1):
        grid[4][c] = loop_verts[8 + (4 - c)]
    for r in range(3, 0, -1):
        grid[r][0] = loop_verts[12 + (4 - r)]

    # Create internal 3x3 quad nodes
    for r in range(1, 4):
        for c in range(1, 4):
            u = c / 4.0
            v = r / 4.0
            p00 = grid[0][0].co
            p10 = grid[0][4].co
            p11 = grid[4][4].co
            p01 = grid[4][0].co

            p_interp = (
                (1 - u) * (1 - v) * p00
                + u * (1 - v) * p10
                + u * v * p11
                + (1 - u) * v * p01
            )
            grid[r][c] = bm.verts.new(p_interp)

    # Build 16 quad faces
    for r in range(4):
        for c in range(4):
            v_a = grid[r][c]
            v_b = grid[r][c + 1]
            v_c = grid[r + 1][c + 1]
            v_d = grid[r + 1][c]
            bm.faces.new([v_a, v_b, v_c, v_d])


def build_leaf():
    clear_scene()

    bm = bmesh.new()

    N_len = 50
    s_top_list = [-1.0, -0.75, -0.5, -0.25, 0.0, 0.25, 0.5, 0.75, 1.0]
    s_bot_list = [0.75, 0.5, 0.25, 0.0, -0.25, -0.5, -0.75]

    rings = []

    for i in range(N_len + 1):
        t = i / N_len
        p_spine, right, up, tangent = get_frame(t)

        W = get_half_width(t)
        stem_factor = 1.0 - smoothstep(0.08, 0.22, t)

        r_midrib = 0.038 * (1.0 - 0.7 * t)
        blade_th = 0.007 * (1.0 - 0.5 * t)
        v_fold = 0.20 * (1.0 - 0.3 * t)

        ring_verts = []

        # Top surface profile (9 nodes, s from -1.0 to +1.0)
        for s in s_top_list:
            x_loc = s * W
            z_v = math.pow(abs(s), 1.2) * W * math.sin(v_fold)
            z_v -= 0.08 * (s * s) * W
            z_wave = (
                0.0025
                * math.sin(18 * math.pi * t)
                * math.pow(abs(s), 0.8)
                * (1.0 - stem_factor)
            )
            groove = -0.3 * r_midrib * math.exp(-((s * W / (1.1 * r_midrib)) ** 2))

            z_loc = z_v + groove + z_wave + blade_th * 0.5

            if stem_factor > 0:
                theta = math.pi * 0.5 * (1.0 - s)
                x_stem = W * math.cos(theta)
                z_stem = W * 0.8 * math.sin(theta)
                x_loc = (1.0 - stem_factor) * x_loc + stem_factor * x_stem
                z_loc = (1.0 - stem_factor) * z_loc + stem_factor * z_stem

            v_pos = p_spine + right * x_loc + up * z_loc
            ring_verts.append(bm.verts.new(v_pos))

        # Bottom surface profile (7 nodes, s from +0.75 to -0.75)
        for s in s_bot_list:
            x_loc = s * W
            z_v = math.pow(abs(s), 1.2) * W * math.sin(v_fold)
            z_v -= 0.08 * (s * s) * W
            z_wave = (
                0.0025
                * math.sin(18 * math.pi * t)
                * math.pow(abs(s), 0.8)
                * (1.0 - stem_factor)
            )
            # Prominent central midrib bulge on ventral side
            bulge = -1.65 * r_midrib * math.exp(-((s * W / (1.25 * r_midrib)) ** 2))

            z_loc = z_v + bulge + z_wave - blade_th * 0.5

            if stem_factor > 0:
                theta = math.pi * 0.5 * (3.0 + s)
                x_stem = W * math.cos(theta)
                z_stem = W * 0.8 * math.sin(theta)
                x_loc = (1.0 - stem_factor) * x_loc + stem_factor * x_stem
                z_loc = (1.0 - stem_factor) * z_loc + stem_factor * z_stem

            v_pos = p_spine + right * x_loc + up * z_loc
            ring_verts.append(bm.verts.new(v_pos))

        rings.append(ring_verts)

    # Stitch longitudinal rings with quad faces
    for i in range(N_len):
        r1 = rings[i]
        r2 = rings[i + 1]
        for k in range(16):
            k_next = (k + 1) % 16
            bm.faces.new([r1[k], r1[k_next], r2[k_next], r2[k]])

    # Cap stem base and leaf tip with pure quad grids
    cap_loop(bm, rings[0], reverse=True)
    cap_loop(bm, rings[N_len], reverse=False)

    # Reorient face normals outward using standard bmesh operator
    bm.verts.ensure_lookup_table()
    bm.faces.ensure_lookup_table()
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)

    # Enable smooth shading on all faces
    for f in bm.faces:
        f.smooth = True

    # Convert to mesh object
    mesh = bpy.data.meshes.new("ElongatedLeafMesh")
    bm.to_mesh(mesh)
    bm.free()

    obj = bpy.data.objects.new("ElongatedLeaf", mesh)
    bpy.context.scene.collection.objects.link(obj)

    # Subdivision modifier for smooth organic curvature
    subd = obj.modifiers.new(name="Subdivision", type="SUBSURF")
    subd.render_levels = 2
    subd.levels = 2

    # Three-quarter perspective presentation orientation
    obj.location = (0, 0, 0)
    obj.rotation_euler = (math.radians(18), math.radians(-28), math.radians(32))

    return obj


build_leaf()