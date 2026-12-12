import math
import bmesh
import bpy
from mathutils import Matrix, Vector


def clear_scene():
    """Clear all objects from the scene."""
    bpy.ops.object.select_all(action="SELECT")
    bpy.ops.object.delete(confirm=False)


def create_box(name, size, loc=(0, 0, 0)):
    """Create a rectangular box mesh object."""
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    for v in bm.verts:
        v.co.x *= size[0]
        v.co.y *= size[1]
        v.co.z *= size[2]

    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()

    obj = bpy.data.objects.new(name, mesh)
    obj.location = Vector(loc)
    bpy.context.collection.objects.link(obj)
    return obj


def create_cylinder(name, radius, depth, loc=(0, 0, 0), rot_x=0):
    """Create a cylinder mesh object."""
    bm = bmesh.new()
    bmesh.ops.create_cone(
        bm,
        cap_ends=True,
        cap_tris=False,
        segments=16,
        radius1=radius,
        radius2=radius,
        depth=depth,
    )
    if rot_x != 0:
        rot = Matrix.Rotation(rot_x, 4, "X")
        bmesh.ops.transform(bm, matrix=rot, verts=bm.verts)

    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()

    obj = bpy.data.objects.new(name, mesh)
    obj.location = Vector(loc)
    bpy.context.collection.objects.link(obj)
    return obj


def create_sphere(name, radius, loc=(0, 0, 0)):
    """Create a sphere mesh object."""
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=16, v_segments=12, radius=radius)

    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()

    obj = bpy.data.objects.new(name, mesh)
    obj.location = Vector(loc)
    bpy.context.collection.objects.link(obj)
    return obj


def eval_bezier(p0, p1, p2, p3, t):
    """Evaluate a cubic Bezier curve at parameter t."""
    return (
        (1 - t) ** 3 * p0
        + 3 * (1 - t) ** 2 * t * p1
        + 3 * (1 - t) * t**2 * p2
        + t**3 * p3
    )


def create_path_tube(name, points, radius, sides=12):
    """Generate a smooth 3D tube along a list of 3D control points."""
    bm = bmesh.new()
    n_pts = len(points)
    rings = []

    t0 = (points[1] - points[0]).normalized()
    up = Vector((0, 0, 1)) if abs(t0.z) < 0.9 else Vector((1, 0, 0))
    r0 = t0.cross(up).normalized()
    u0 = r0.cross(t0).normalized()

    prev_r, prev_u, prev_t = r0, u0, t0

    for i in range(n_pts):
        p = points[i]
        if i < n_pts - 1:
            t = (points[i + 1] - p).normalized()
        else:
            t = (p - points[i - 1]).normalized()

        v = prev_t.cross(t)
        if v.length > 1e-5:
            axis = v.normalized()
            angle = math.acos(max(-1.0, min(1.0, prev_t.dot(t))))
            rot = Matrix.Rotation(angle, 3, axis)
            r = (rot @ prev_r).normalized()
            u = (rot @ prev_u).normalized()
        else:
            r, u = prev_r, prev_u

        prev_r, prev_u, prev_t = r, u, t

        ring_verts = []
        for j in range(sides):
            ang = 2.0 * math.pi * j / sides
            offset = (math.cos(ang) * r + math.sin(ang) * u) * radius
            ring_verts.append(bm.verts.new(p + offset))
        rings.append(ring_verts)

    for i in range(n_pts - 1):
        r1, r2 = rings[i], rings[i + 1]
        for j in range(sides):
            jn = (j + 1) % sides
            bm.faces.new((r1[j], r1[jn], r2[jn], r2[j]))

    bm.faces.new(rings[0])
    bm.faces.new(list(reversed(rings[-1])))

    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()

    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    return obj


def create_hook(name_prefix, x_pos):
    """Create a curved wall hook foot attached to the backplate."""
    objs = []

    # Base mounting plate attached flush to backplate
    base = create_box(
        f"{name_prefix}_base",
        size=(0.026, 0.008, 0.065),
        loc=(x_pos, 0.010, -0.050),
    )
    objs.append(base)

    # Mounting screws
    s1 = create_cylinder(
        f"{name_prefix}_s1",
        radius=0.0025,
        depth=0.004,
        loc=(x_pos, 0.015, -0.030),
        rot_x=math.radians(90),
    )
    s2 = create_cylinder(
        f"{name_prefix}_s2",
        radius=0.0025,
        depth=0.004,
        loc=(x_pos, 0.015, -0.070),
        rot_x=math.radians(90),
    )
    objs.extend([s1, s2])

    # Lower main curved hook foot (sweeps down past bottom edge, forward, and up)
    p0_l = Vector((x_pos, 0.012, -0.060))
    p1_l = Vector((x_pos, 0.018, -0.150))
    p2_l = Vector((x_pos, 0.080, -0.160))
    p3_l = Vector((x_pos, 0.085, -0.090))

    lower_pts = [eval_bezier(p0_l, p1_l, p2_l, p3_l, i / 15.0) for i in range(16)]
    lower_hook = create_path_tube(
        f"{name_prefix}_lower", lower_pts, radius=0.0045
    )
    lower_tip = create_sphere(
        f"{name_prefix}_ltip", radius=0.007, loc=tuple(p3_l)
    )
    objs.extend([lower_hook, lower_tip])

    # Upper smaller hook arm
    p0_u = Vector((x_pos, 0.012, -0.040))
    p1_u = Vector((x_pos, 0.020, -0.010))
    p2_u = Vector((x_pos, 0.050, 0.015))
    p3_u = Vector((x_pos, 0.045, 0.035))

    upper_pts = [eval_bezier(p0_u, p1_u, p2_u, p3_u, i / 15.0) for i in range(16)]
    upper_hook = create_path_tube(
        f"{name_prefix}_upper", upper_pts, radius=0.0038
    )
    upper_tip = create_sphere(
        f"{name_prefix}_utip", radius=0.006, loc=tuple(p3_u)
    )
    objs.extend([upper_hook, upper_tip])

    return objs


def main():
    clear_scene()
    all_objects = []

    # 1. Dark Outer Frame Bars (connected rectangular frame around backplate)
    top_bar = create_box("frame_top", size=(0.76, 0.025, 0.030), loc=(0, 0, 0.105))
    bot_bar = create_box("frame_bot", size=(0.76, 0.025, 0.030), loc=(0, 0, -0.105))
    left_bar = create_box("frame_left", size=(0.030, 0.025, 0.240), loc=(-0.365, 0, 0))
    right_bar = create_box("frame_right", size=(0.030, 0.025, 0.240), loc=(0.365, 0, 0))
    all_objects.extend([top_bar, bot_bar, left_bar, right_bar])

    # 2. Backplate Panel (4 horizontal wooden planks forming contiguous interior)
    slat_z_positions = [-0.0675, -0.0225, 0.0225, 0.0675]
    for idx, z in enumerate(slat_z_positions):
        slat = create_box(
            f"slat_{idx}",
            size=(0.70, 0.018, 0.042),
            loc=(0, -0.002, z),
        )
        all_objects.append(slat)

    # 3. Decorative Corner Brackets (flush on front face of frame corners)
    corners = [
        (-0.35, 0.013, 0.09),
        (0.35, 0.013, 0.09),
        (-0.35, 0.013, -0.09),
        (0.35, 0.013, -0.09),
    ]
    for idx, (cx, cy, cz) in enumerate(corners):
        bracket = create_box(
            f"bracket_{idx}",
            size=(0.035, 0.003, 0.035),
            loc=(cx, cy, cz),
        )
        all_objects.append(bracket)

    # 4. Mounted Curved Hook Feet (5 evenly spaced across bottom edge)
    hook_x_positions = [-0.26, -0.13, 0.0, 0.13, 0.26]
    for idx, x in enumerate(hook_x_positions):
        hook_objs = create_hook(f"Hook_{idx+1}", x_pos=x)
        all_objects.extend(hook_objs)

    # 5. Join all components into one single cohesive mesh
    bpy.ops.object.select_all(action="DESELECT")
    for obj in all_objects:
        obj.select_set(True)

    main_obj = all_objects[0]
    bpy.context.view_layer.objects.active = main_obj
    bpy.ops.object.join()

    main_obj.name = "Wall_Mounted_Hook_Rack"

    for poly in main_obj.data.polygons:
        poly.use_smooth = True

    bpy.ops.object.origin_set(type="ORIGIN_GEOMETRY", center="BOUNDS")


if __name__ == "__main__":
    main()