import bpy
import bmesh
import math
from mathutils import Vector, Matrix


def clear_scene():
    """Clear default scene objects and reset the 3D cursor."""
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.scene.cursor.location = (0.0, 0.0, 0.0)


def create_apple_body():
    """Construct a high-resolution, organically deformed UV-sphere apple body."""
    bpy.ops.mesh.primitive_uv_sphere_add(
        segments=64, ring_count=64, radius=0.8, location=(0.0, 0.0, 0.0)
    )
    apple_obj = bpy.context.active_object
    apple_obj.name = "Apple_Body"

    mesh = apple_obj.data

    for v in mesh.vertices:
        co = v.co
        x, y, z = co.x, co.y, co.z

        r_xy = math.sqrt(x * x + y * y)
        norm_r = math.sqrt(x * x + y * y + z * z)
        if norm_r < 1e-6:
            continue

        nx, ny, nz = x / norm_r, y / norm_r, z / norm_r
        angle = math.atan2(y, x)

        # Proportions: slightly flattened vertical axis
        z_scaled = z * 0.88

        # Top stem dimple (indented crown)
        top_mask = max(0.0, nz)
        top_dip = 0.38 * math.exp(-((r_xy / 0.35) ** 2)) * (top_mask ** 0.5)

        # Bottom calyx dimple
        bot_mask = max(0.0, -nz)
        bot_dip = 0.24 * math.exp(-((r_xy / 0.32) ** 2)) * (bot_mask ** 0.5)

        # Pentagonal (5-lobe) swell near bottom crown
        lobe_5 = 0.03 * math.cos(5 * angle) * (bot_mask ** 1.2)

        # Subtle organic asymmetry
        asym = 0.015 * math.sin(3 * angle + 0.4) + 0.01 * math.cos(2 * angle - 0.2)

        # Final Z position
        new_z = z_scaled - top_dip + bot_dip

        # Radial profile adjustment: wider upper shoulder, tapered base
        radial_factor = (
            1.0
            + 0.08 * (top_mask ** 1.2)
            - 0.05 * (bot_mask ** 1.2)
            + lobe_5
            + asym
        )

        # Inward rim tuck around stem cavity
        if z > 0.2 and r_xy < 0.35:
            tuck = 0.10 * math.exp(-(((r_xy - 0.16) / 0.12) ** 2)) * top_mask
            radial_factor *= 1.0 - tuck

        new_x = x * radial_factor
        new_y = y * radial_factor

        v.co = Vector((new_x, new_y, new_z))

    mesh.update()

    bpy.context.view_layer.objects.active = apple_obj
    bpy.ops.object.shade_smooth()

    subsurf = apple_obj.modifiers.new(name="Subsurf", type="SUBSURF")
    subsurf.levels = 1
    subsurf.render_levels = 1

    return apple_obj


def create_stem(base_z=0.34):
    """Construct a detailed apple stem with organic taper and curvature."""
    bm = bmesh.new()
    segments = 16
    rings = 16
    stem_h = 0.32

    rings_verts = []
    for i in range(rings + 1):
        t = i / rings  # 0 to 1

        # Taper profile: wider base, slender middle, flared top cut
        r = 0.022 * (1.0 - 0.3 * math.sin(t * math.pi) + 0.25 * (t ** 2.5))
        dx = 0.016 * math.sin(t * math.pi * 0.85)
        dy = 0.010 * (t ** 1.4)
        dz = base_z + t * stem_h

        ring = []
        for j in range(segments):
            angle = (j / segments) * 2 * math.pi
            r_mod = r * (1.0 + 0.04 * math.sin(6 * angle + t * 4))
            vx = dx + r_mod * math.cos(angle)
            vy = dy + r_mod * math.sin(angle)
            vz = dz
            ring.append(bm.verts.new((vx, vy, vz)))
        rings_verts.append(ring)

    for i in range(rings):
        r1 = rings_verts[i]
        r2 = rings_verts[i + 1]
        for j in range(segments):
            j_next = (j + 1) % segments
            bm.faces.new([r1[j], r1[j_next], r2[j_next], r2[j]])

    bm.faces.new(rings_verts[-1])
    bm.faces.new(list(reversed(rings_verts[0])))

    for f in bm.faces:
        f.smooth = True

    mesh = bpy.data.meshes.new("Apple_Stem_Mesh")
    bm.to_mesh(mesh)
    bm.free()

    stem_obj = bpy.data.objects.new("Apple_Stem", mesh)
    bpy.context.collection.objects.link(stem_obj)
    return stem_obj


def create_calyx():
    """Construct 5 dried sepal remnants inside the bottom cavity of the apple."""
    bm = bmesh.new()
    num_sepals = 5

    for i in range(num_sepals):
        angle = (i / num_sepals) * 2 * math.pi + 0.2
        ca = math.cos(angle)
        sa = math.sin(angle)

        b1 = Vector((0.05 * ca - 0.01 * sa, 0.05 * sa + 0.01 * ca, -0.52))
        b2 = Vector((0.05 * ca + 0.01 * sa, 0.05 * sa - 0.01 * ca, -0.52))
        mid = Vector((0.03 * ca, 0.03 * sa, -0.55))
        tip = Vector((0.015 * ca, 0.015 * sa, -0.53))

        v1 = bm.verts.new(b1)
        v2 = bm.verts.new(b2)
        v3 = bm.verts.new(mid)
        v4 = bm.verts.new(tip)

        bm.faces.new([v1, v2, v3])
        bm.faces.new([v2, v4, v3])

    for f in bm.faces:
        f.smooth = True

    mesh = bpy.data.meshes.new("Apple_Calyx_Mesh")
    bm.to_mesh(mesh)
    bm.free()

    calyx_obj = bpy.data.objects.new("Apple_Calyx", mesh)
    bpy.context.collection.objects.link(calyx_obj)

    sol = calyx_obj.modifiers.new(name="Solidify", type="SOLIDIFY")
    sol.thickness = 0.006

    return calyx_obj


def create_base_disc(bottom_z):
    """Construct a clean circular base grounding disc positioned flush beneath the fruit."""
    disc_radius = 0.70
    disc_height = 0.015
    center_z = bottom_z - disc_height * 0.5

    bpy.ops.mesh.primitive_cylinder_add(
        radius=disc_radius,
        depth=disc_height,
        vertices=64,
        location=(0.0, 0.0, center_z),
    )
    disc_obj = bpy.context.active_object
    disc_obj.name = "Base_Disc"

    bevel = disc_obj.modifiers.new(name="Bevel", type="BEVEL")
    bevel.width = 0.004
    bevel.segments = 3

    bpy.context.view_layer.objects.active = disc_obj
    bpy.ops.object.shade_smooth()

    return disc_obj


def build_apple_scene():
    clear_scene()

    apple_obj = create_apple_body()

    min_z = min((v.co.z for v in apple_obj.data.vertices), default=-0.6)

    stem_obj = create_stem(base_z=0.34)
    calyx_obj = create_calyx()
    disc_obj = create_base_disc(bottom_z=min_z)

    parts = [apple_obj, stem_obj, calyx_obj, disc_obj]

    # Apply modifiers cleanly before joining
    for obj in parts:
        bpy.context.view_layer.objects.active = obj
        obj.select_set(True)
        for mod in list(obj.modifiers):
            try:
                bpy.ops.object.modifier_apply(modifier=mod.name)
            except Exception:
                pass

    bpy.ops.object.select_all(action="DESELECT")
    for obj in parts:
        obj.select_set(True)

    bpy.context.view_layer.objects.active = apple_obj
    bpy.ops.object.join()

    final_apple = apple_obj
    final_apple.name = "Apple"
    final_apple.location = (0.0, 0.0, 0.0)


build_apple_scene()
