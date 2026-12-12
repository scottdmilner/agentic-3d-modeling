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


def create_border_frame(
    name, x_outer, z_outer, x_inner, z_inner, depth, bevel_radius=0.002
):
    """Generate a continuous single-mesh outer border frame ring to prevent floating gaps."""
    bm = bmesh.new()

    xo = x_outer / 2.0
    zo = z_outer / 2.0
    xi = x_inner / 2.0
    zi = z_inner / 2.0

    profile_2d = [
        (-xo, -zo),
        (xo, -zo),
        (xo, zo),
        (-xo, zo),
        (-xi, -zi),
        (xi, -zi),
        (xi, zi),
        (-xi, zi),
    ]

    verts_back = [bm.verts.new(Vector((p[0], 0.0, p[1]))) for p in profile_2d]
    verts_front = [
        bm.verts.new(Vector((p[0], depth, p[1]))) for p in profile_2d
    ]

    ring_indices = [(0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)]

    # Back faces (Y=0)
    for i0, i1, i2, i3 in ring_indices:
        bm.faces.new(
            (verts_back[i0], verts_back[i3], verts_back[i2], verts_back[i1])
        )

    # Front faces (Y=depth)
    for i0, i1, i2, i3 in ring_indices:
        bm.faces.new(
            (verts_front[i0], verts_front[i1], verts_front[i2], verts_front[i3])
        )

    # Outer side faces
    outer_indices = [(0, 1), (1, 2), (2, 3), (3, 0)]
    for i0, i1 in outer_indices:
        bm.faces.new(
            (verts_back[i0], verts_back[i1], verts_front[i1], verts_front[i0])
        )

    # Inner side faces
    inner_indices = [(4, 5), (5, 6), (6, 7), (7, 4)]
    for i0, i1 in inner_indices:
        bm.faces.new(
            (verts_back[i1], verts_back[i0], verts_front[i0], verts_front[i1])
        )

    bm.verts.ensure_lookup_table()
    bm.edges.ensure_lookup_table()

    if bevel_radius > 0:
        bmesh.ops.bevel(bm, geom=list(bm.edges), offset=bevel_radius, segments=2)

    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()

    obj = bpy.data.objects.new(name, mesh)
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


def create_corner_bracket(name, corner_x, corner_z, sign_x, sign_z, front_y=0.035):
    """Create decorative metallic L-shaped corner bracket mounted flush to the front face."""
    arm_len = 0.060
    arm_w = 0.020
    thick = 0.003

    b1 = create_block(
        f"{name}_h",
        size_x=arm_len,
        size_y=thick,
        size_z=arm_w,
        loc=(
            corner_x + sign_x * arm_len / 2.0,
            front_y + thick / 2.0,
            corner_z + sign_z * arm_w / 2.0,
        ),
    )
    b2 = create_block(
        f"{name}_v",
        size_x=arm_w,
        size_y=thick,
        size_z=arm_len,
        loc=(
            corner_x + sign_x * arm_w / 2.0,
            front_y + thick / 2.0,
            corner_z + sign_z * arm_len / 2.0,
        ),
    )

    r1 = create_sphere(
        f"{name}_r1",
        radius=0.0025,
        loc=(
            corner_x + sign_x * arm_len * 0.75,
            front_y + thick,
            corner_z + sign_z * arm_w * 0.5,
        ),
    )
    r2 = create_sphere(
        f"{name}_r2",
        radius=0.0025,
        loc=(
            corner_x + sign_x * arm_w * 0.5,
            front_y + thick,
            corner_z + sign_z * arm_len * 0.75,
        ),
    )
    r3 = create_sphere(
        f"{name}_r3",
        radius=0.0025,
        loc=(
            corner_x + sign_x * arm_w * 0.5,
            front_y + thick,
            corner_z + sign_z * arm_w * 0.5,
        ),
    )
    return [b1, b2, r1, r2, r3]


def create_hook_assembly(name_prefix, x_pos):
    """Create a curved hook foot assembly attached securely along the bottom edge of the frame."""
    objs = []

    # Mounting Baseplate attached to the lower frame rail
    bp = create_block(
        f"{name_prefix}_base",
        size_x=0.028,
        size_y=0.012,
        size_z=0.055,
        loc=(x_pos, 0.041, -0.090),
        bevel_radius=0.002,
    )
    objs.append(bp)

    # Screws on the mounting baseplate
    s1 = create_cylinder(
        f"{name_prefix}_screw1",
        radius=0.003,
        depth=0.004,
        loc=(x_pos, 0.047, -0.075),
        rot_x=math.radians(90),
    )
    s2 = create_cylinder(
        f"{name_prefix}_screw2",
        radius=0.003,
        depth=0.004,
        loc=(x_pos, 0.047, -0.105),
        rot_x=math.radians(90),
    )
    objs.extend([s1, s2])

    # Upper Coat Hook Arm (curves upward and forward)
    pts_upper = [
        Vector((x_pos, 0.045, -0.075)),
        Vector((x_pos, 0.065, -0.060)),
        Vector((x_pos, 0.075, -0.035)),
        Vector((x_pos, 0.065, -0.020)),
    ]
    arm_upper = create_curved_tube(
        f"{name_prefix}_arm_upper", pts_upper, radius_start=0.0045, radius_end=0.003
    )
    knob_upper = create_sphere(
        f"{name_prefix}_knob_upper", radius=0.006, loc=(x_pos, 0.065, -0.020)
    )
    objs.extend([arm_upper, knob_upper])

    # Lower Main Hook Foot (sweeps down past bottom edge, curves forward and loops upward)
    pts_lower1 = [
        Vector((x_pos, 0.045, -0.100)),
        Vector((x_pos, 0.065, -0.125)),
        Vector((x_pos, 0.090, -0.140)),
        Vector((x_pos, 0.105, -0.140)),
    ]
    arm_lower1 = create_curved_tube(
        f"{name_prefix}_arm_lower1", pts_lower1, radius_start=0.0055, radius_end=0.0045
    )

    pts_lower2 = [
        Vector((x_pos, 0.105, -0.140)),
        Vector((x_pos, 0.120, -0.140)),
        Vector((x_pos, 0.120, -0.110)),
        Vector((x_pos, 0.105, -0.090)),
    ]
    arm_lower2 = create_curved_tube(
        f"{name_prefix}_arm_lower2", pts_lower2, radius_start=0.0045, radius_end=0.0035
    )
    knob_lower = create_sphere(
        f"{name_prefix}_knob_lower", radius=0.007, loc=(x_pos, 0.105, -0.090)
    )
    objs.extend([arm_lower1, arm_lower2, knob_lower])

    return objs


def main():
    clear_scene()

    all_objects = []

    # 1. Continuous Seamless Dark Outer Border Frame
    frame = create_border_frame(
        "border_frame",
        x_outer=0.84,
        z_outer=0.22,
        x_inner=0.74,
        z_inner=0.14,
        depth=0.035,
        bevel_radius=0.003,
    )
    all_objects.append(frame)

    # 2. Recessed Backplate Panel (Fits snugly inside/behind frame cutout)
    backing = create_block(
        "panel_backing",
        size_x=0.755,
        size_y=0.020,
        size_z=0.155,
        loc=(0, 0.015, 0.0),
    )
    all_objects.append(backing)

    # Horizontal Wood Slats on Backplate Panel Face
    num_slats = 5
    for i in range(num_slats):
        z_pos = -0.052 + i * 0.026
        slat = create_block(
            f"slat_{i}",
            size_x=0.738,
            size_y=0.008,
            size_z=0.022,
            loc=(0, 0.029, z_pos),
            bevel_radius=0.001,
        )
        all_objects.append(slat)

    # 3. Decorative Metallic Corner Brackets (Mounted flush to front face of border frame)
    b_tl = create_corner_bracket("bracket_TL", -0.415, 0.105, 1, -1, front_y=0.035)
    b_tr = create_corner_bracket("bracket_TR", 0.415, 0.105, -1, -1, front_y=0.035)
    b_bl = create_corner_bracket("bracket_BL", -0.415, -0.105, 1, 1, front_y=0.035)
    b_br = create_corner_bracket("bracket_BR", 0.415, -0.105, -1, 1, front_y=0.035)
    all_objects.extend(b_tl + b_tr + b_bl + b_br)

    # 4. Mounted Curved Hook Feet (5 evenly spaced across bottom edge)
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
