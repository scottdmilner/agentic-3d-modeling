import math
import bmesh
import bpy
from mathutils import Matrix, Vector


def clear_scene():
    """Clear all objects from the default scene."""
    bpy.ops.object.select_all(action="SELECT")
    bpy.ops.object.delete(confirm=False)


def set_smooth(obj):
    """Enable smooth shading on all faces of a mesh object."""
    for p in obj.data.polygons:
        p.use_smooth = True


def create_block(name, size_x, size_y, size_z, loc=(0, 0, 0), bevel_radius=0.0):
    """Create a rectangular block object with optional edge beveling."""
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)

    for v in bm.verts:
        v.co.x *= size_x / 2.0
        v.co.y *= size_y / 2.0
        v.co.z *= size_z / 2.0

    if bevel_radius > 0:
        bmesh.ops.bevel(
            bm,
            geom=list(bm.edges),
            offset=bevel_radius,
            segments=2,
        )

    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()

    obj = bpy.data.objects.new(name, mesh)
    obj.location = Vector(loc)
    bpy.context.collection.objects.link(obj)
    return obj


def create_sphere(name, radius, loc=(0, 0, 0), seg=16, ring=12):
    """Create a UV sphere mesh object."""
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(
        bm, u_segments=seg, v_segments=ring, radius=radius
    )

    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()

    obj = bpy.data.objects.new(name, mesh)
    obj.location = Vector(loc)
    bpy.context.collection.objects.link(obj)
    return obj


def create_cylinder(name, radius, depth, loc=(0, 0, 0), rot_x=0, seg=16):
    """Create a cylinder mesh object aligned along an axis."""
    bm = bmesh.new()
    bmesh.ops.create_cone(
        bm,
        cap_ends=True,
        cap_tris=False,
        segments=seg,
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


def create_curved_tube(
    name, control_pts, radius_start, radius_end, samples=24, sides=12
):
    """Generate a smooth 3D tube along a cubic Bezier path using Rotation Minimizing Frames."""
    p0, p1, p2, p3 = control_pts

    def eval_bezier(t):
        return (
            (1 - t) ** 3 * p0
            + 3 * (1 - t) ** 2 * t * p1
            + 3 * (1 - t) * t**2 * p2
            + t**3 * p3
        )

    def eval_tangent(t):
        tan = (
            3 * (1 - t) ** 2 * (p1 - p0)
            + 6 * (1 - t) * t * (p2 - p1)
            + 3 * t**2 * (p3 - p2)
        )
        if tan.length < 1e-6:
            return Vector((0, 1, 0))
        return tan.normalized()

    pts = [eval_bezier(i / (samples - 1)) for i in range(samples)]
    tans = [eval_tangent(i / (samples - 1)) for i in range(samples)]

    frames = []
    t0 = tans[0]
    up = Vector((0, 0, 1))
    if abs(t0.dot(up)) > 0.9:
        up = Vector((1, 0, 0))
    r0 = t0.cross(up).normalized()
    u0 = t0.cross(r0).normalized()
    frames.append((r0, u0))

    for i in range(1, samples):
        prev_t = tans[i - 1]
        curr_t = tans[i]
        v = prev_t.cross(curr_t)
        if v.length > 1e-6:
            axis = v.normalized()
            angle = math.acos(max(-1.0, min(1.0, prev_t.dot(curr_t))))
            rot = Matrix.Rotation(angle, 3, axis)
            r_curr = rot @ frames[-1][0]
            u_curr = rot @ frames[-1][1]
        else:
            r_curr = frames[-1][0]
            u_curr = frames[-1][1]
        frames.append((r_curr.normalized(), u_curr.normalized()))

    bm = bmesh.new()
    rings = []
    for i in range(samples):
        t = i / (samples - 1)
        r = radius_start + (radius_end - radius_start) * t
        center = pts[i]
        r_vec, u_vec = frames[i]

        ring_verts = []
        for j in range(sides):
            angle = 2.0 * math.pi * j / sides
            offset = (math.cos(angle) * r_vec + math.sin(angle) * u_vec) * r
            v = bm.verts.new(center + offset)
            ring_verts.append(v)
        rings.append(ring_verts)

    for i in range(samples - 1):
        r1 = rings[i]
        r2 = rings[i + 1]
        for j in range(sides):
            j_next = (j + 1) % sides
            bm.faces.new((r1[j], r1[j_next], r2[j_next], r2[j]))

    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()

    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    return obj


def create_corner_bracket(name, corner_x, corner_z, sign_x, sign_z, front_y=0.028):
    """Create decorative metallic L-shaped corner bracket mounted directly on the frame face."""
    arm_len = 0.050
    arm_w = 0.018
    thick = 0.003

    b1 = create_block(
        f"{name}_h",
        size_x=arm_len,
        size_y=thick,
        size_z=arm_w,
        loc=(
            corner_x + sign_x * arm_len / 2.0,
            front_y + thick / 2.0,
            corner_z,
        ),
    )
    b2 = create_block(
        f"{name}_v",
        size_x=arm_w,
        size_y=thick,
        size_z=arm_len,
        loc=(
            corner_x,
            front_y + thick / 2.0,
            corner_z + sign_z * arm_len / 2.0,
        ),
    )

    r1 = create_sphere(
        f"{name}_r1",
        radius=0.0025,
        loc=(
            corner_x + sign_x * (arm_len - 0.012),
            front_y + thick + 0.001,
            corner_z,
        ),
    )
    r2 = create_sphere(
        f"{name}_r2",
        radius=0.0025,
        loc=(
            corner_x,
            front_y + thick + 0.001,
            corner_z + sign_z * (arm_len - 0.012),
        ),
    )
    r3 = create_sphere(
        f"{name}_r3",
        radius=0.0025,
        loc=(
            corner_x,
            front_y + thick + 0.001,
            corner_z,
        ),
    )
    return [b1, b2, r1, r2, r3]


def create_hook_assembly(name_prefix, x_pos):
    """Create a detailed double-arm curved hook foot assembly attached to backplate/frame."""
    objs = []

    # Mounting Baseplate (mounted flush on the front face at Y=0.028)
    bp = create_block(
        f"{name_prefix}_base",
        size_x=0.026,
        size_y=0.008,
        size_z=0.070,
        loc=(x_pos, 0.032, -0.050),
        bevel_radius=0.0015,
    )
    objs.append(bp)

    # Fastener Screws on baseplate
    s1 = create_cylinder(
        f"{name_prefix}_screw1",
        radius=0.003,
        depth=0.004,
        loc=(x_pos, 0.036, -0.025),
        rot_x=math.radians(90),
    )
    s2 = create_cylinder(
        f"{name_prefix}_screw2",
        radius=0.003,
        depth=0.004,
        loc=(x_pos, 0.036, -0.075),
        rot_x=math.radians(90),
    )
    objs.extend([s1, s2])

    # Upper Coat Hook Arm (sweeps upward and forward)
    pts_upper = [
        Vector((x_pos, 0.034, -0.025)),
        Vector((x_pos, 0.050, -0.005)),
        Vector((x_pos, 0.060, 0.020)),
        Vector((x_pos, 0.052, 0.035)),
    ]
    arm_upper = create_curved_tube(
        f"{name_prefix}_arm_upper", pts_upper, radius_start=0.0045, radius_end=0.003
    )
    knob_upper = create_sphere(
        f"{name_prefix}_knob_upper", radius=0.006, loc=(x_pos, 0.052, 0.035)
    )
    objs.extend([arm_upper, knob_upper])

    # Lower Curved Hook Foot (sweeps down, curves forward, and loops back up)
    pts_lower = [
        Vector((x_pos, 0.034, -0.070)),
        Vector((x_pos, 0.060, -0.095)),
        Vector((x_pos, 0.090, -0.095)),
        Vector((x_pos, 0.080, -0.055)),
    ]
    arm_lower = create_curved_tube(
        f"{name_prefix}_arm_lower", pts_lower, radius_start=0.0055, radius_end=0.0035
    )
    knob_lower = create_sphere(
        f"{name_prefix}_knob_lower", radius=0.007, loc=(x_pos, 0.080, -0.055)
    )
    objs.extend([arm_lower, knob_lower])

    return objs


def main():
    clear_scene()

    all_objects = []

    # 1. Backplate Inner Panel Solid Backing
    backing = create_block(
        "panel_backing",
        size_x=0.80,
        size_y=0.012,
        size_z=0.18,
        loc=(0, 0.006, 0.0),
    )
    all_objects.append(backing)

    # 2. Horizontal Wood Slats Fitted Snugly into Panel Cavity
    num_slats = 6
    slat_z_positions = [-0.070, -0.042, -0.014, 0.014, 0.042, 0.070]
    for i, z_pos in enumerate(slat_z_positions):
        slat = create_block(
            f"slat_{i}",
            size_x=0.796,
            size_y=0.012,
            size_z=0.025,
            loc=(0, 0.018, z_pos),
            bevel_radius=0.001,
        )
        all_objects.append(slat)

    # 3. Outer Border Frame (Attached seamless surrounds: top, bot, left, right)
    top_bar = create_block(
        "frame_top",
        size_x=0.85,
        size_y=0.028,
        size_z=0.025,
        loc=(0, 0.014, 0.1025),
        bevel_radius=0.002,
    )
    bot_bar = create_block(
        "frame_bot",
        size_x=0.85,
        size_y=0.028,
        size_z=0.025,
        loc=(0, 0.014, -0.1025),
        bevel_radius=0.002,
    )
    left_bar = create_block(
        "frame_left",
        size_x=0.025,
        size_y=0.028,
        size_z=0.18,
        loc=(-0.4125, 0.014, 0.0),
        bevel_radius=0.002,
    )
    right_bar = create_block(
        "frame_right",
        size_x=0.025,
        size_y=0.028,
        size_z=0.18,
        loc=(0.4125, 0.014, 0.0),
        bevel_radius=0.002,
    )
    all_objects.extend([top_bar, bot_bar, left_bar, right_bar])

    # 4. Metallic Corner Brackets (Mounted directly on frame front surface)
    b_tl = create_corner_bracket("bracket_TL", -0.4125, 0.1025, 1, -1)
    b_tr = create_corner_bracket("bracket_TR", 0.4125, 0.1025, -1, -1)
    b_bl = create_corner_bracket("bracket_BL", -0.4125, -0.1025, 1, 1)
    b_br = create_corner_bracket("bracket_BR", 0.4125, -0.1025, -1, 1)
    all_objects.extend(b_tl + b_tr + b_bl + b_br)

    # 5. Mounted Curved Hook Feet (5 evenly spaced along bottom edge)
    hook_x_positions = [-0.28, -0.14, 0.0, 0.14, 0.28]
    for idx, x in enumerate(hook_x_positions):
        hook_objs = create_hook_assembly(f"Hook_{idx+1}", x_pos=x)
        all_objects.extend(hook_objs)

    # 6. Join all components into one single unified mesh object
    bpy.ops.object.select_all(action="DESELECT")
    for obj in all_objects:
        obj.select_set(True)

    active_obj = all_objects[0]
    bpy.context.view_layer.objects.active = active_obj
    bpy.ops.object.join()

    final_rack = active_obj
    final_rack.name = "Wall_Mounted_Hook_Rack"

    # Set smooth shading and center origin
    set_smooth(final_rack)
    bpy.ops.object.origin_set(type="ORIGIN_GEOMETRY", center="BOUNDS")


if __name__ == "__main__":
    main()