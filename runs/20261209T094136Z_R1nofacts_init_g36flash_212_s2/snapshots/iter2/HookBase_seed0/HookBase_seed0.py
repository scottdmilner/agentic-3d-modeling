import math
import bmesh
import bpy
from mathutils import Matrix, Vector


def clear_scene():
    """Clear all objects from the scene."""
    bpy.ops.object.select_all(action="SELECT")
    bpy.ops.object.delete(confirm=False)


def apply_bevel(obj, width, segments=2):
    """Apply a bevel modifier safely to an object."""
    if width <= 0:
        return
    mod = obj.modifiers.new(name="Bevel", type="BEVEL")
    mod.width = width
    mod.segments = segments
    mod.limit_method = "ANGLE"
    mod.angle_limit = math.radians(40)

    bpy.context.view_layer.objects.active = obj
    bpy.ops.object.modifier_apply(modifier=mod.name)


def set_smooth(obj):
    """Enable smooth shading on all faces of a mesh object."""
    for p in obj.data.polygons:
        p.use_smooth = True


def create_block(name, size_x, size_y, size_z, loc=(0, 0, 0), bevel_radius=0.0):
    """Create a rectangular block object with exact dimensions."""
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)

    for v in bm.verts:
        v.co.x *= size_x
        v.co.y *= size_y
        v.co.z *= size_z

    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()

    obj = bpy.data.objects.new(name, mesh)
    obj.location = Vector(loc)
    bpy.context.collection.objects.link(obj)

    if bevel_radius > 0:
        apply_bevel(obj, bevel_radius)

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
    name, control_pts, radius_start, radius_end, samples=24, sides=16
):
    """Generate a smooth 3D tube along a cubic Bezier path in the Y-Z plane."""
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
            return Vector((0, 0, 1))
        return tan.normalized()

    pts = [eval_bezier(i / (samples - 1)) for i in range(samples)]
    tans = [eval_tangent(i / (samples - 1)) for i in range(samples)]

    bm = bmesh.new()
    rings = []

    # Since hook curves stay in Y-Z plane (constant X), X axis is the stable side vector
    R = Vector((1.0, 0.0, 0.0))

    for i in range(samples):
        t = i / (samples - 1)
        r = radius_start + (radius_end - radius_start) * t
        center = pts[i]
        tangent = tans[i]

        U = tangent.cross(R).normalized()

        ring_verts = []
        for j in range(sides):
            angle = 2.0 * math.pi * j / sides
            offset = (math.cos(angle) * R + math.sin(angle) * U) * r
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


def create_corner_bracket(name, corner_x, corner_z, sign_x, sign_z, frame_y_front=0.028):
    """Create metallic L-shaped corner bracket fitted flush on the frame corner."""
    objs = []
    arm_len = 0.060
    arm_w = 0.022
    thick = 0.002
    y_center = frame_y_front + thick / 2.0

    # Horizontal arm
    h_arm = create_block(
        f"{name}_h",
        size_x=arm_len,
        size_y=thick,
        size_z=arm_w,
        loc=(
            corner_x + sign_x * (arm_len / 2.0),
            y_center,
            corner_z + sign_z * (arm_w / 2.0),
        ),
    )

    # Vertical arm
    v_len = arm_len - arm_w
    v_arm = create_block(
        f"{name}_v",
        size_x=arm_w,
        size_y=thick,
        size_z=v_len,
        loc=(
            corner_x + sign_x * (arm_w / 2.0),
            y_center,
            corner_z + sign_z * (arm_w + v_len / 2.0),
        ),
    )
    objs.extend([h_arm, v_arm])

    # Mounting rivets
    r_y = frame_y_front + thick
    r1 = create_sphere(
        f"{name}_r1",
        radius=0.003,
        loc=(
            corner_x + sign_x * (arm_len - 0.012),
            r_y,
            corner_z + sign_z * (arm_w / 2.0),
        ),
    )
    r2 = create_sphere(
        f"{name}_r2",
        radius=0.003,
        loc=(
            corner_x + sign_x * (arm_w / 2.0),
            r_y,
            corner_z + sign_z * (arm_len - 0.012),
        ),
    )
    r3 = create_sphere(
        f"{name}_r3",
        radius=0.003,
        loc=(
            corner_x + sign_x * (arm_w / 2.0),
            r_y,
            corner_z + sign_z * (arm_w / 2.0),
        ),
    )
    objs.extend([r1, r2, r3])

    return objs


def create_hook_assembly(name_prefix, x_pos):
    """Create a curved hook foot assembly attached to the backplate panel surface."""
    objs = []

    # Mounting Baseplate attached flush to panel front surface (Y=0.020)
    bp = create_block(
        f"{name_prefix}_base",
        size_x=0.026,
        size_y=0.006,
        size_z=0.075,
        loc=(x_pos, 0.023, -0.045),
        bevel_radius=0.001,
    )
    objs.append(bp)

    # Mounting Screws
    s1 = create_cylinder(
        f"{name_prefix}_screw1",
        radius=0.003,
        depth=0.003,
        loc=(x_pos, 0.026, -0.025),
        rot_x=math.radians(90),
    )
    s2 = create_cylinder(
        f"{name_prefix}_screw2",
        radius=0.003,
        depth=0.003,
        loc=(x_pos, 0.026, -0.065),
        rot_x=math.radians(90),
    )
    objs.extend([s1, s2])

    # Upper Coat Hook Arm (sweeps upward and forward)
    pts_upper = [
        Vector((x_pos, 0.025, -0.030)),
        Vector((x_pos, 0.045, -0.010)),
        Vector((x_pos, 0.055, 0.015)),
        Vector((x_pos, 0.045, 0.025)),
    ]
    arm_upper = create_curved_tube(
        f"{name_prefix}_arm_upper", pts_upper, radius_start=0.0045, radius_end=0.003
    )
    knob_upper = create_sphere(
        f"{name_prefix}_knob_upper", radius=0.0055, loc=(x_pos, 0.045, 0.025)
    )
    objs.extend([arm_upper, knob_upper])

    # Lower Main Hook Foot (sweeps down past bottom frame edge, curves forward and loops up)
    pts_lower = [
        Vector((x_pos, 0.025, -0.065)),
        Vector((x_pos, 0.050, -0.115)),
        Vector((x_pos, 0.085, -0.135)),
        Vector((x_pos, 0.075, -0.095)),
    ]
    arm_lower = create_curved_tube(
        f"{name_prefix}_arm_lower", pts_lower, radius_start=0.0055, radius_end=0.0035
    )
    knob_lower = create_sphere(
        f"{name_prefix}_knob_lower", radius=0.0065, loc=(x_pos, 0.075, -0.095)
    )
    objs.extend([arm_lower, knob_lower])

    return objs


def main():
    clear_scene()

    all_objects = []

    # Frame Dimensions:
    # Outer Frame: 0.84m (W) x 0.24m (H) x 0.028m (D)
    # Inner Cutout: 0.78m (W) x 0.18m (H)

    # 1. Dark Border Frame (Top, Bottom, Left, Right bars forming a tight rectangular frame)
    top_bar = create_block(
        "frame_top",
        size_x=0.84,
        size_y=0.028,
        size_z=0.030,
        loc=(0.0, 0.014, 0.105),
        bevel_radius=0.0015,
    )
    bot_bar = create_block(
        "frame_bot",
        size_x=0.84,
        size_y=0.028,
        size_z=0.030,
        loc=(0.0, 0.014, -0.105),
        bevel_radius=0.0015,
    )
    left_bar = create_block(
        "frame_left",
        size_x=0.030,
        size_y=0.028,
        size_z=0.180,
        loc=(-0.405, 0.014, 0.0),
        bevel_radius=0.0015,
    )
    right_bar = create_block(
        "frame_right",
        size_x=0.030,
        size_y=0.028,
        size_z=0.180,
        loc=(0.405, 0.014, 0.0),
        bevel_radius=0.0015,
    )
    all_objects.extend([top_bar, bot_bar, left_bar, right_bar])

    # 2. Backplate Inner Panel & Wood Slats
    # Solid backing board seated inside frame cutout (Y: 0.0 to 0.008)
    backing = create_block(
        "panel_backing",
        size_x=0.78,
        size_y=0.008,
        size_z=0.180,
        loc=(0.0, 0.004, 0.0),
    )
    all_objects.append(backing)

    # 4 Horizontal wooden slats mounted flush on backing board (Y: 0.008 to 0.020)
    slat_centers_z = [-0.063, -0.021, 0.021, 0.063]
    for i, z_pos in enumerate(slat_centers_z):
        slat = create_block(
            f"slat_{i}",
            size_x=0.778,
            size_y=0.012,
            size_z=0.040,
            loc=(0.0, 0.014, z_pos),
            bevel_radius=0.0008,
        )
        all_objects.append(slat)

    # 3. Decorative Metallic Corner Brackets (Mounted flush on frame front face Y=0.028)
    b_tl = create_corner_bracket("bracket_TL", -0.420, 0.120, 1, -1)
    b_tr = create_corner_bracket("bracket_TR", 0.420, 0.120, -1, -1)
    b_bl = create_corner_bracket("bracket_BL", -0.420, -0.120, 1, 1)
    b_br = create_corner_bracket("bracket_BR", 0.420, -0.120, -1, 1)
    all_objects.extend(b_tl + b_tr + b_bl + b_br)

    # 4. Mounted Curved Hook Feet (5 evenly spaced hooks along lower backplate)
    hook_x_positions = [-0.28, -0.14, 0.0, 0.14, 0.28]
    for idx, x in enumerate(hook_x_positions):
        hook_objs = create_hook_assembly(f"Hook_{idx+1}", x_pos=x)
        all_objects.extend(hook_objs)

    # 5. Join all components into one single cohesive mesh object
    bpy.ops.object.select_all(action="DESELECT")
    for obj in all_objects:
        obj.select_set(True)

    active_obj = all_objects[0]
    bpy.context.view_layer.objects.active = active_obj
    bpy.ops.object.join()

    final_rack = active_obj
    final_rack.name = "Wall_Mounted_Hook_Rack"

    # Smooth shading and recenter origin to geometry bounds
    set_smooth(final_rack)
    bpy.ops.object.origin_set(type="ORIGIN_GEOMETRY", center="BOUNDS")


if __name__ == "__main__":
    main()
