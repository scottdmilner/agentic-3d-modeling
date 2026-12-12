import bpy
import bmesh
import math
from mathutils import Vector, Matrix


def clear_scene():
    """Clear default scene objects and reset the 3D cursor."""
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.scene.cursor.location = (0.0, 0.0, 0.0)


def create_apple_body_mesh():
    """Construct a high-resolution, organically deformed quad-sphere apple body."""
    bm = bmesh.new()

    # Base quad cube grid
    bmesh.ops.create_cube(bm, size=1.6)

    # Subdivide for dense, even quad topology
    bmesh.ops.subdivide(bm, edges=bm.edges, cuts=4, use_grid_fill=True)

    # Parametric deformation into apple shape
    for v in bm.verts:
        norm = v.co.normalized()
        x, y, z = norm.x, norm.y, norm.z

        r_xy = math.sqrt(x * x + y * y)
        angle = math.atan2(y, x)

        # Proportions: slightly flattened vertical axis (height ~ 88% of width)
        z_scaled = z * 0.88

        # Top stem dimple (indented crown)
        top_mask = max(0.0, z)
        top_dip = 0.42 * math.exp(-((r_xy / 0.40) ** 2)) * (top_mask ** 0.5)

        # Bottom calyx dimple
        bot_mask = max(0.0, -z)
        bot_dip = 0.26 * math.exp(-((r_xy / 0.35) ** 2)) * (bot_mask ** 0.5)

        # Pentagonal (5-lobe) swell near bottom crown
        lobe_5 = 0.035 * math.cos(5 * angle) * (bot_mask ** 1.3)

        # Subtle organic asymmetry
        asym = 0.015 * math.sin(3 * angle + 0.4) + 0.01 * math.cos(2 * angle - 0.2)

        # Final Z position
        new_z = z_scaled - top_dip + bot_dip

        # Radial profile adjustment: wider upper shoulder, tapered base
        radial_factor = (
            1.0
            + 0.10 * (top_mask ** 1.2)
            - 0.04 * (bot_mask ** 1.2)
            + lobe_5
            + asym
        )

        # Inward rim tuck around stem cavity
        if z > 0.25 and r_xy < 0.38:
            tuck = 0.12 * math.exp(-(((r_xy - 0.18) / 0.15) ** 2)) * top_mask
            radial_factor *= 1.0 - tuck

        new_x = x * radial_factor
        new_y = y * radial_factor

        v.co = Vector((new_x, new_y, new_z))

    # Enable smooth shading on faces
    for f in bm.faces:
        f.smooth = True

    mesh = bpy.data.meshes.new("Apple_Body_Mesh")
    bm.to_mesh(mesh)
    bm.free()
    return mesh


def create_stem_mesh():
    """Construct a detailed apple stem with subtle taper and longitudinal ridges."""
    bm = bmesh.new()
    segments = 16
    rings = 14
    stem_h = 0.34
    base_z = 0.42

    rings_verts = []
    for i in range(rings + 1):
        t = i / rings  # 0 (base inside dimple) to 1 (top tip)

        # Thickness profile: wider base joint, slender middle, flared top cut
        r = 0.024 * (1.0 - 0.32 * math.sin(t * math.pi) + 0.28 * (t ** 2.5))

        # Organic slight curvature along height
        dx = 0.018 * math.sin(t * math.pi * 0.85)
        dy = 0.012 * (t ** 1.4)
        dz = base_z + t * stem_h

        ring = []
        for j in range(segments):
            angle = (j / segments) * 2 * math.pi
            # Subtle bark ridges
            r_mod = r * (1.0 + 0.04 * math.sin(6 * angle + t * 4))
            vx = dx + r_mod * math.cos(angle)
            vy = dy + r_mod * math.sin(angle)
            vz = dz
            v = bm.verts.new((vx, vy, vz))
            ring.append(v)
        rings_verts.append(ring)

    # Create quad faces along stem length
    for i in range(rings):
        r1 = rings_verts[i]
        r2 = rings_verts[i + 1]
        for j in range(segments):
            j_next = (j + 1) % segments
            bm.faces.new([r1[j], r1[j_next], r2[j_next], r2[j]])

    # Caps
    bm.faces.new(rings_verts[-1])
    bm.faces.new(list(reversed(rings_verts[0])))

    for f in bm.faces:
        f.smooth = True

    mesh = bpy.data.meshes.new("Apple_Stem_Mesh")
    bm.to_mesh(mesh)
    bm.free()
    return mesh


def create_calyx_mesh():
    """Construct 5 dried sepal remnants inside the bottom cavity of the apple."""
    bm = bmesh.new()
    num_sepals = 5

    for i in range(num_sepals):
        angle = (i / num_sepals) * 2 * math.pi + 0.2
        ca = math.cos(angle)
        sa = math.sin(angle)

        b1 = Vector((0.065 * ca - 0.012 * sa, 0.065 * sa + 0.012 * ca, -0.58))
        b2 = Vector((0.065 * ca + 0.012 * sa, 0.065 * sa - 0.012 * ca, -0.58))
        mid = Vector((0.04 * ca, 0.04 * sa, -0.61))
        tip = Vector((0.018 * ca, 0.018 * sa, -0.59))

        v1 = bm.verts.new(b1)
        v2 = bm.verts.new(b2)
        v3 = bm.verts.new(mid)
        v4 = bm.verts.new(tip)

        bm.faces.new([v1, v2, v3])
        bm.faces.new([v2, v4, v3])

    # Solidify sepals slightly
    bmesh.ops.solidify(bm, geom=bm.faces[:], thickness=0.006)

    for f in bm.faces:
        f.smooth = True

    mesh = bpy.data.meshes.new("Apple_Calyx_Mesh")
    bm.to_mesh(mesh)
    bm.free()
    return mesh


def create_base_disc_mesh(bottom_z):
    """Construct a clean circular base grounding disc placed flush beneath the fruit."""
    bm = bmesh.new()
    disc_radius = 0.72
    disc_height = 0.02
    center_z = bottom_z - disc_height * 0.5

    bmesh.ops.create_cone(
        bm,
        cap_ends=True,
        cap_tris=False,
        segments=64,
        radius1=disc_radius,
        radius2=disc_radius,
        depth=disc_height,
        matrix=Matrix.Translation((0, 0, center_z)),
    )

    # Bevel top outer rim for smooth edge highlight
    top_z = center_z + disc_height * 0.5
    top_edges = [
        e
        for e in bm.edges
        if all(abs(v.co.z - top_z) < 1e-4 for v in e.verts)
    ]
    if top_edges:
        bmesh.ops.bevel(bm, geom=top_edges, offset=0.006, segments=3)

    for f in bm.faces:
        f.smooth = True

    mesh = bpy.data.meshes.new("Base_Disc_Mesh")
    bm.to_mesh(mesh)
    bm.free()
    return mesh


def build_apple_scene():
    clear_scene()

    # 1. Create Apple Body Object
    body_mesh = create_apple_body_mesh()
    apple_obj = bpy.data.objects.new("Apple_Body", body_mesh)
    bpy.context.collection.objects.link(apple_obj)

    # Apply Subdivision Surface modifier for curvature refinement
    subsurf = apple_obj.modifiers.new(name="Subsurf", type="SUBSURF")
    subsurf.levels = 2
    subsurf.render_levels = 2

    bpy.context.view_layer.objects.active = apple_obj
    apple_obj.select_set(True)
    bpy.ops.object.modifier_apply(modifier="Subsurf")

    # 2. Create Stem Object
    stem_mesh = create_stem_mesh()
    stem_obj = bpy.data.objects.new("Apple_Stem", stem_mesh)
    bpy.context.collection.objects.link(stem_obj)

    # 3. Create Calyx Object
    calyx_mesh = create_calyx_mesh()
    calyx_obj = bpy.data.objects.new("Apple_Calyx", calyx_mesh)
    bpy.context.collection.objects.link(calyx_obj)

    # 4. Calculate bottom extent of apple body and create Base Disc
    min_z = min(v.co.z for v in apple_obj.data.vertices)
    disc_mesh = create_base_disc_mesh(bottom_z=min_z)
    disc_obj = bpy.data.objects.new("Base_Disc", disc_mesh)
    bpy.context.collection.objects.link(disc_obj)

    # 5. Join all components into one final cohesive object sitting at origin
    parts = [apple_obj, stem_obj, calyx_obj, disc_obj]
    for part in parts:
        part.select_set(True)

    bpy.context.view_layer.objects.active = apple_obj
    bpy.ops.object.join()

    final_apple = apple_obj
    final_apple.name = "Apple"
    final_apple.location = (0.0, 0.0, 0.0)


build_apple_scene()
