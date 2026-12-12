import bpy
import bmesh
import math
import random
from mathutils import Vector, Matrix


def clear_scene():
    """Clear all existing objects, meshes, and materials from the scene."""
    for obj in list(bpy.data.objects):
        bpy.data.objects.remove(obj, do_unlink=True)
    for mesh in list(bpy.data.meshes):
        bpy.data.meshes.remove(mesh, do_unlink=True)
    for mat in list(bpy.data.materials):
        bpy.data.materials.remove(mat, do_unlink=True)


def add_stem(bm, height=0.35, top_r=0.10, bot_r=0.22):
    """Create a central core stem at the origin with clean quad caps."""
    sides = 12
    bot_ring = []
    top_ring = []

    for s in range(sides):
        angle = s * (2.0 * math.pi / sides)
        cos_a = math.cos(angle)
        sin_a = math.sin(angle)

        v_bot = bm.verts.new(Vector((bot_r * cos_a, bot_r * sin_a, -height)))
        v_top = bm.verts.new(Vector((top_r * cos_a, top_r * sin_a, 0.05)))
        bot_ring.append(v_bot)
        top_ring.append(v_top)

    # Side quad faces
    for s in range(sides):
        s_next = (s + 1) % sides
        bm.faces.new([bot_ring[s], top_ring[s], top_ring[s_next], bot_ring[s_next]])

    # Quad grid fill for bottom cap
    for i in range(5):
        bm.faces.new([bot_ring[i + 1], bot_ring[i], bot_ring[11 - i], bot_ring[10 - i]])

    # Quad grid fill for top cap
    for i in range(5):
        bm.faces.new([top_ring[i], top_ring[i + 1], top_ring[10 - i], top_ring[11 - i]])


def add_filament(bm, mat_transform, height=0.25, base_r=0.012, curve_amount=0.04):
    """Add a small protruding center filament with clean quad topology."""
    num_rings = 6
    sides = 6
    rings = []

    for r in range(num_rings):
        t = r / (num_rings - 1)
        z = t * height
        radius = base_r * (1.0 - 0.7 * (t ** 1.3))
        x_off = (t ** 1.5) * curve_amount

        ring_verts = []
        for s in range(sides):
            angle = s * (2.0 * math.pi / sides)
            x = x_off + radius * math.cos(angle)
            y = radius * math.sin(angle)
            pt = Vector((x, y, z))
            pt_trans = mat_transform @ pt
            v = bm.verts.new(pt_trans)
            ring_verts.append(v)
        rings.append(ring_verts)

    for r in range(num_rings - 1):
        r1 = rings[r]
        r2 = rings[r + 1]
        for s in range(sides):
            s_next = (s + 1) % sides
            bm.faces.new([r1[s], r2[s], r2[s_next], r1[s_next]])

    # Top cap
    rn = rings[-1]
    bm.faces.new([rn[0], rn[1], rn[2], rn[3]])
    bm.faces.new([rn[3], rn[4], rn[5], rn[0]])

    # Bottom cap
    r0 = rings[0]
    bm.faces.new([r0[3], r0[2], r0[1], r0[0]])
    bm.faces.new([r0[0], r0[5], r0[4], r0[3]])


def add_leaf(bm, mat_transform, length=1.0, max_width=0.4, max_thick=0.2, arch=0.12):
    """Add a single fleshy succulent leaf with all-quad topology and correct face orientations."""
    num_rings = 8
    num_verts_per_ring = 8
    rings = []

    for r in range(num_rings):
        v_frac = r / (num_rings - 1)

        # Paddle/spoon shape profile along length
        if v_frac < 0.65:
            w_factor = math.sin((v_frac / 0.65) * (math.pi / 2))
            w_factor = 0.2 + 0.8 * w_factor
        else:
            w_factor = math.cos(((v_frac - 0.65) / 0.35) * (math.pi / 2))
            w_factor = max(w_factor, 0.02)

        t_factor = math.sin(v_frac * math.pi * 0.85 + 0.15)
        t_factor = max(t_factor, 0.05)

        y = v_frac * length
        w = max_width * w_factor
        t = max_thick * t_factor
        z_arch = arch * (v_frac ** 1.5)

        ring_verts = []
        for i in range(num_verts_per_ring):
            angle = i * (2.0 * math.pi / num_verts_per_ring)
            x_local = (w * 0.5) * math.cos(angle)
            z_local = (t * 0.5) * math.sin(angle)

            # Flatten top, round bottom
            if z_local > 0:
                z_local *= 0.7
            else:
                z_local *= 1.2

            z_local += z_arch

            pt = Vector((x_local, y, z_local))
            pt_trans = mat_transform @ pt
            v = bm.verts.new(pt_trans)
            ring_verts.append(v)

        rings.append(ring_verts)

    # Side quad faces
    for r in range(num_rings - 1):
        r1 = rings[r]
        r2 = rings[r + 1]
        for i in range(num_verts_per_ring):
            i_next = (i + 1) % num_verts_per_ring
            bm.faces.new([r1[i], r2[i], r2[i_next], r1[i_next]])

    # Base cap (facing -Y)
    r0 = rings[0]
    bm.faces.new([r0[7], r0[6], r0[1], r0[0]])
    bm.faces.new([r0[6], r0[5], r0[2], r0[1]])
    bm.faces.new([r0[5], r0[4], r0[3], r0[2]])

    # Tip cap (facing +Y)
    rn = rings[-1]
    bm.faces.new([rn[0], rn[1], rn[6], rn[7]])
    bm.faces.new([rn[1], rn[2], rn[5], rn[6]])
    bm.faces.new([rn[2], rn[3], rn[4], rn[5]])


def generate_succulent():
    clear_scene()

    bm = bmesh.new()

    # 1. Central Stem Core
    add_stem(bm, height=0.35, top_r=0.10, bot_r=0.22)

    # 2. Central Filaments
    random.seed(42)
    num_filaments = 18
    for i in range(num_filaments):
        angle = (i / num_filaments) * 2.0 * math.pi + random.uniform(-0.15, 0.15)
        dist = random.uniform(0.01, 0.05)
        h = random.uniform(0.18, 0.28)
        curve = random.uniform(0.02, 0.06)

        pos = Vector((dist * math.cos(angle), dist * math.sin(angle), 0.02))
        rot = Matrix.Rotation(angle, 4, 'Z')
        mat_trans = Matrix.Translation(pos) @ rot

        add_filament(bm, mat_trans, height=h, base_r=0.012, curve_amount=curve)

    # 3. Concentric Golden-Ratio Rosette Leaves
    num_leaves = 60
    golden_angle = 137.50776 * (math.pi / 180.0)

    for i in range(num_leaves):
        t = i / float(num_leaves - 1)
        theta = i * golden_angle

        r_dist = 0.02 + 0.90 * (t ** 0.75)
        z_pos = 0.05 - 0.32 * (t ** 0.9)

        leaf_len = 0.25 + 1.05 * (t ** 0.6)
        leaf_wid = 0.12 + 0.36 * (t ** 0.5)
        leaf_thk = 0.12 + 0.10 * math.sin(t * math.pi)

        tilt_deg = 10.0 + 68.0 * (t ** 0.8)
        tilt_rad = math.radians(tilt_deg)

        rot_jitter = random.uniform(-0.03, 0.03)
        tilt_jitter = math.radians(random.uniform(-1.5, 1.5))

        mat_rot_z = Matrix.Rotation(theta + rot_jitter, 4, 'Z')
        mat_trans = Matrix.Translation(Vector((0, r_dist, z_pos)))
        mat_tilt = Matrix.Rotation(tilt_rad + tilt_jitter, 4, 'X')

        mat_final = mat_rot_z @ mat_trans @ mat_tilt

        add_leaf(
            bm,
            mat_final,
            length=leaf_len,
            max_width=leaf_wid,
            max_thick=leaf_thk,
            arch=0.12 * leaf_len,
        )

    # Finalize Mesh and Object
    mesh = bpy.data.meshes.new("SucculentMesh")
    bm.to_mesh(mesh)
    bm.free()

    obj = bpy.data.objects.new("SucculentPlant", mesh)
    bpy.context.scene.collection.objects.link(obj)

    # Enable smooth shading across all polygons
    for poly in mesh.polygons:
        poly.use_smooth = True

    # Subdivision surface modifier for smooth fleshy organic curves
    subsurf = obj.modifiers.new(name="Subdivision", type='SUBSURF')
    subsurf.render_levels = 2
    subsurf.levels = 2

    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)

    return obj


generate_succulent()