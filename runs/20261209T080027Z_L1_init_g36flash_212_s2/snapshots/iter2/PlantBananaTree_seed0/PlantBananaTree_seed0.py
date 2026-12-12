import math
import bpy
from mathutils import Vector

# Clear existing objects in the scene
if bpy.context.active_object and bpy.context.active_object.mode != "OBJECT":
    bpy.ops.object.mode_set(mode="OBJECT")
bpy.ops.object.select_all(action="SELECT")
bpy.ops.object.delete(use_global=False)


def bezier_eval_3(p0, p1, p2, p3, t):
    """Evaluates a cubic Bezier curve at parameter t."""
    u = 1.0 - t
    return (
        u * u * u * p0
        + 3.0 * u * u * t * p1
        + 3.0 * u * t * t * p2
        + t * t * t * p3
    )


def bezier_eval_4(p0, p1, p2, p3, p4, t):
    """Evaluates a quartic Bezier curve at parameter t."""
    u = 1.0 - t
    return (
        u**4 * p0
        + 4.0 * u**3 * t * p1
        + 6.0 * u**2 * t**2 * p2
        + 4.0 * u * t**3 * p3
        + t**4 * p4
    )


# Control points for the smooth petiole curve (ground up to leaf junction)
P0 = Vector((0.0, -0.22, 0.0))
P1 = Vector((0.0, -0.18, 0.22))
P2 = Vector((0.0, -0.08, 0.46))
P3 = Vector((0.0, 0.0, 0.68))

# Control points for the arching leaf midrib (starts at P3 with matching C1 tangent)
Q0 = P3
Q1 = Vector((0.0, 0.24, 1.34))
Q2 = Vector((0.0, 0.70, 1.30))
Q3 = Vector((0.0, 1.25, 0.85))
Q4 = Vector((0.0, 1.65, 0.25))


def get_petiole_frame(t):
    """Returns local coordinate frame (position, right, up, tangent) along petiole spline."""
    eps = 0.001
    t0 = max(0.0, t - eps)
    t1 = min(1.0, t + eps)
    pt0 = bezier_eval_3(P0, P1, P2, P3, t0)
    pt1 = bezier_eval_3(P0, P1, P2, P3, t1)
    pos = bezier_eval_3(P0, P1, P2, P3, t)

    tangent = (pt1 - pt0).normalized()
    up_ref = Vector((0.0, 0.0, 1.0))
    right = tangent.cross(up_ref)
    if right.length < 1e-4:
        right = Vector((1.0, 0.0, 0.0))
    else:
        right.normalize()
    up = right.cross(tangent).normalized()

    return pos, right, up, tangent


def get_leaf_frame(u):
    """Returns local coordinate frame along drooping leaf midrib spline."""
    eps = 0.001
    u0 = max(0.0, u - eps)
    u1 = min(1.0, u + eps)
    pt0 = bezier_eval_4(Q0, Q1, Q2, Q3, Q4, u0)
    pt1 = bezier_eval_4(Q0, Q1, Q2, Q3, Q4, u1)
    pos = bezier_eval_4(Q0, Q1, Q2, Q3, Q4, u)

    tangent = (pt1 - pt0).normalized()
    up_ref = Vector((0.0, 0.0, 1.0))
    right = tangent.cross(up_ref)
    if right.length < 1e-4:
        right = Vector((1.0, 0.0, 0.0))
    else:
        right.normalize()
    up = right.cross(tangent).normalized()

    return pos, right, up, tangent


def create_petiole_stem():
    """Generates the petiole stem smoothly sweeping from ground to leaf base with a flared pseudostem base."""
    N_steps = 60
    N_cross = 18

    verts = []
    faces = []

    for i in range(N_steps):
        t = i / (N_steps - 1)
        pos, right, up, tangent = get_petiole_frame(t)

        # Smooth flare near base ground connection (t -> 0)
        flare = 1.0 + 1.8 * math.exp(-t * 9.0)

        # Base cross-section blends from a rounded oval near ground into a U-channel stem
        base_blend = max(0.0, 1.0 - t / 0.2)
        angle_max = math.pi * (0.70 + 0.28 * base_blend)

        w = 0.032 * (1.0 - 0.35 * t) * flare
        d = 0.024 * (1.0 - 0.35 * t) * flare

        for j in range(N_cross):
            theta = -angle_max + 2.0 * angle_max * (j / (N_cross - 1))

            x_loc = w * math.sin(theta)
            z_loc = -d * math.cos(theta)

            v_pos = pos + x_loc * right + z_loc * up

            # Flush alignment to ground plane at base
            if i == 0:
                v_pos.z = 0.0

            verts.append((v_pos.x, v_pos.y, v_pos.z))

    for i in range(N_steps - 1):
        for j in range(N_cross - 1):
            v0 = i * N_cross + j
            v1 = v0 + 1
            v2 = (i + 1) * N_cross + j + 1
            v3 = (i + 1) * N_cross + j
            faces.append((v0, v1, v2, v3))

    mesh = bpy.data.meshes.new("PetioleMesh")
    mesh.from_pydata(verts, [], faces)
    mesh.update()

    return bpy.data.objects.new("BananaPetiole", mesh)


def create_banana_blade():
    """Generates the main leaf blade with fine parallel venation, midrib groove, and organic droop."""
    Nu = 140
    Nv = 44

    max_half_width = 0.24

    verts = []
    faces = []

    for i in range(Nu):
        u = i / (Nu - 1)
        pos, right, up, tangent = get_leaf_frame(u)

        # Leaf blade profile width scaling (tapered base, full center, pointed tip)
        w_scale = math.sin(math.pi * (u**0.55)) * (1.0 - 0.22 * u)

        for j in range(Nv):
            v = -1.0 + 2.0 * j / (Nv - 1)
            abs_v = abs(v)

            # Lateral position along leaf width
            x_lat = v * max_half_width * w_scale

            # Cross-sectional leaf curvature: slight V-shape at midrib + droop toward edges
            z_vshape = 0.075 * abs_v * w_scale
            z_droop = -0.11 * (abs_v**2.2) * w_scale

            # Fine parallel venation angled outward from midrib
            u_vein = u - 0.09 * abs_v
            vein_freq = 100.0
            vein_disp = (
                0.0025
                * math.cos(u_vein * math.pi * vein_freq)
                * (1.0 - 0.6 * abs_v)
                * w_scale
            )

            # Upper midrib groove
            if abs_v < 0.12:
                t_g = abs_v / 0.12
                z_groove = -0.008 * (1.0 - t_g * t_g) * (1.0 - 0.5 * u)
            else:
                z_groove = 0.0

            # Subtle margin undulation
            z_wave = 0.005 * math.sin(u * math.pi * 15.0) * (abs_v**2)

            z_off = z_vshape + z_droop + vein_disp + z_groove + z_wave

            v_pos = pos + x_lat * right + z_off * up
            verts.append((v_pos.x, v_pos.y, v_pos.z))

    for i in range(Nu - 1):
        for j in range(Nv - 1):
            v0 = i * Nv + j
            v1 = v0 + 1
            v2 = (i + 1) * Nv + j + 1
            v3 = (i + 1) * Nv + j
            faces.append((v0, v1, v2, v3))

    mesh = bpy.data.meshes.new("BananaBladeMesh")
    mesh.from_pydata(verts, [], faces)
    mesh.update()

    return bpy.data.objects.new("BananaBlade", mesh)


def create_underside_midrib():
    """Generates the prominent cylindrical midrib running under the leaf spine."""
    N_steps = 100
    N_sides = 12

    verts = []
    faces = []

    for i in range(N_steps):
        u = i / (N_steps - 1)
        pos, right, up, tangent = get_leaf_frame(u)

        # Midrib tapering toward the tip
        radius = 0.016 * (1.0 - 0.82 * u)

        for j in range(N_sides):
            angle = 2.0 * math.pi * j / N_sides
            dx = radius * math.sin(angle)
            dz = -radius * math.cos(angle)

            v_pos = pos + dx * right + dz * up
            verts.append((v_pos.x, v_pos.y, v_pos.z))

    for i in range(N_steps - 1):
        for j in range(N_sides):
            j_next = (j + 1) % N_sides
            v0 = i * N_sides + j
            v1 = i * N_sides + j_next
            v2 = (i + 1) * N_sides + j_next
            v3 = (i + 1) * N_sides + j
            faces.append((v0, v1, v2, v3))

    mesh = bpy.data.meshes.new("MidribMesh")
    mesh.from_pydata(verts, [], faces)
    mesh.update()

    return bpy.data.objects.new("BananaMidrib", mesh)


def create_base_sheath_layer():
    """Generates a smooth, organic wrapping collar around the flared pseudostem base."""
    N_steps = 20
    N_cross = 16

    verts = []
    faces = []

    height = 0.22

    for i in range(N_steps):
        t = i / (N_steps - 1)
        z_pos = height * t
        r = (0.058 * (1.0 - 0.38 * t)) * (1.0 + 0.3 * math.exp(-t * 6.0))

        for j in range(N_cross):
            theta = -math.pi * 0.75 + (math.pi * 1.5) * (j / (N_cross - 1))
            x = r * math.sin(theta)
            y = -0.22 + r * (1.0 - math.cos(theta)) * 0.5

            z_actual = 0.0 if t == 0 else z_pos
            verts.append((x, y, z_actual))

    for i in range(N_steps - 1):
        for j in range(N_cross - 1):
            v0 = i * N_cross + j
            v1 = v0 + 1
            v2 = (i + 1) * N_cross + j + 1
            v3 = (i + 1) * N_cross + j
            faces.append((v0, v1, v2, v3))

    mesh = bpy.data.meshes.new("SheathMesh")
    mesh.from_pydata(verts, [], faces)
    mesh.update()

    return bpy.data.objects.new("BananaSheath", mesh)


def main():
    collection = bpy.context.collection

    blade_obj = create_banana_blade()
    midrib_obj = create_underside_midrib()
    petiole_obj = create_petiole_stem()
    sheath_obj = create_base_sheath_layer()

    all_objs = [blade_obj, midrib_obj, petiole_obj, sheath_obj]

    for obj in all_objs:
        collection.objects.link(obj)
        obj.select_set(True)

    # Apply modifiers for realistic leaf depth and smooth surfaces
    solid_mod = blade_obj.modifiers.new(name="Solidify", type="SOLIDIFY")
    solid_mod.thickness = 0.0018

    subsurf_blade = blade_obj.modifiers.new(name="Subsurf", type="SUBSURF")
    subsurf_blade.levels = 1
    subsurf_blade.render_levels = 2

    subsurf_petiole = petiole_obj.modifiers.new(name="Subsurf", type="SUBSURF")
    subsurf_petiole.levels = 1
    subsurf_petiole.render_levels = 2

    for obj in all_objs:
        mesh = obj.data
        for poly in mesh.polygons:
            poly.use_smooth = True

    # Join into a single cohesive young banana plant object
    bpy.context.view_layer.objects.active = blade_obj
    bpy.ops.object.join()

    final_obj = bpy.context.active_object
    final_obj.name = "Young_Banana_Plant"

    final_obj.rotation_euler = (
        math.radians(3),
        math.radians(0),
        math.radians(-20),
    )


if __name__ == "__main__":
    main()