import math
import bmesh
import bpy
from mathutils import Matrix, Vector


def clear_scene():
    """Remove default objects from the scene."""
    bpy.ops.object.select_all(action="SELECT")
    bpy.ops.object.delete(confirm=False)


def create_cube_mesh(name, size, location=(0, 0, 0), bevel_amount=0.0):
    """Create a solid, manifold cuboid mesh object."""
    mesh = bpy.data.meshes.new(name)
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)

    # Scale vertices to target dimensions
    scale_mat = (
        Matrix.Scale(size[0], 4, (1, 0, 0))
        @ Matrix.Scale(size[1], 4, (0, 1, 0))
        @ Matrix.Scale(size[2], 4, (0, 0, 1))
    )
    bmesh.ops.transform(bm, matrix=scale_mat, verts=bm.verts)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)

    bm.to_mesh(mesh)
    bm.free()

    obj = bpy.data.objects.new(name, mesh)
    obj.location = Vector(location)
    bpy.context.collection.objects.link(obj)

    if bevel_amount > 0:
        mod = obj.modifiers.new(name="Bevel", type="BEVEL")
        mod.width = bevel_amount
        mod.segments = 3
        mod.limit_method = "ANGLE"
        mod.angle_limit = math.radians(40)

    return obj


def create_cylinder_mesh(
    name, radius, depth, location=(0, 0, 0), rotation=(0, 0, 0)
):
    """Create a solid cylinder mesh object."""
    mesh = bpy.data.meshes.new(name)
    bm = bmesh.new()
    bmesh.ops.create_cone(
        bm,
        cap_ends=True,
        cap_tris=False,
        segments=24,
        radius1=radius,
        radius2=radius,
        depth=depth,
    )
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(mesh)
    bm.free()

    obj = bpy.data.objects.new(name, mesh)
    obj.location = Vector(location)
    obj.rotation_euler = rotation
    bpy.context.collection.objects.link(obj)
    return obj


def create_sphere_mesh(name, radius, location=(0, 0, 0)):
    """Create a solid UV sphere mesh object."""
    mesh = bpy.data.meshes.new(name)
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(
        bm, u_segments=24, v_segments=16, radius=radius
    )
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(mesh)
    bm.free()

    obj = bpy.data.objects.new(name, mesh)
    obj.location = Vector(location)
    bpy.context.collection.objects.link(obj)
    return obj


def create_curve_tube(name, points, radius, location=(0, 0, 0)):
    """Create a smooth 3D tube along a bezier curve with capped manifold ends."""
    curve_data = bpy.data.curves.new(name=name + "_curve", type="CURVE")
    curve_data.dimensions = "3D"
    curve_data.fill_mode = "FULL"
    curve_data.bevel_depth = radius
    curve_data.bevel_resolution = 6

    spline = curve_data.splines.new("BEZIER")
    spline.bezier_points.add(len(points) - 1)

    for i, pt in enumerate(points):
        bp = spline.bezier_points[i]
        bp.co = pt
        bp.handle_left_type = "AUTO"
        bp.handle_right_type = "AUTO"

    curve_obj = bpy.data.objects.new(name, curve_data)
    curve_obj.location = Vector(location)
    bpy.context.collection.objects.link(curve_obj)

    # Convert curve geometry into solid mesh
    bpy.ops.object.select_all(action="DESELECT")
    curve_obj.select_set(True)
    bpy.context.view_layer.objects.active = curve_obj
    bpy.ops.object.convert(target="MESH")

    # Seal tube ends and recalculate normals
    bm = bmesh.new()
    bm.from_mesh(curve_obj.data)
    boundary_edges = [e for e in bm.edges if e.is_boundary]
    if boundary_edges:
        bmesh.ops.holes_fill(bm, edges=boundary_edges, sides=0)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(curve_obj.data)
    bm.free()

    return curve_obj


def create_corner_bracket(name, corner_x, corner_z, sign_x, sign_z, front_y=0.026):
    """Create an L-shaped corner bracket with rivet accents."""
    objs = []
    arm_len = 0.05
    arm_w = 0.018
    thick = 0.004

    # Horizontal arm
    h_arm = create_cube_mesh(
        f"{name}_h",
        size=(arm_len, thick, arm_w),
        location=(
            corner_x + sign_x * (arm_len / 2.0 - arm_w / 2.0),
            front_y + thick / 2.0,
            corner_z,
        ),
        bevel_amount=0.0005,
    )
    # Vertical arm
    v_arm = create_cube_mesh(
        f"{name}_v",
        size=(arm_w, thick, arm_len),
        location=(
            corner_x,
            front_y + thick / 2.0,
            corner_z + sign_z * (arm_len / 2.0 - arm_w / 2.0),
        ),
        bevel_amount=0.0005,
    )
    objs.extend([h_arm, v_arm])

    # Decorative Rivets
    r_y = front_y + thick + 0.001
    r1 = create_sphere_mesh(
        f"{name}_r1",
        radius=0.0025,
        location=(corner_x + sign_x * (arm_len - 0.012), r_y, corner_z),
    )
    r2 = create_sphere_mesh(
        f"{name}_r2",
        radius=0.0025,
        location=(corner_x, r_y, corner_z + sign_z * (arm_len - 0.012)),
    )
    r3 = create_sphere_mesh(
        f"{name}_r3", radius=0.0025, location=(corner_x, r_y, corner_z)
    )
    objs.extend([r1, r2, r3])

    return objs


def create_hook_assembly(name_prefix, x_pos):
    """Create a sturdy dual-prong curved hook foot assembly."""
    objs = []

    # Metal Baseplate attached to lower frame & backplate
    baseplate = create_cube_mesh(
        f"{name_prefix}_base",
        size=(0.026, 0.010, 0.075),
        location=(x_pos, 0.022, -0.070),
        bevel_amount=0.0015,
    )
    objs.append(baseplate)

    # Mounting Fastener Screws
    rot_screw = (math.radians(90), 0, 0)
    screw_top = create_cylinder_mesh(
        f"{name_prefix}_screw_top",
        radius=0.003,
        depth=0.004,
        location=(x_pos, 0.028, -0.045),
        rotation=rot_screw,
    )
    screw_bot = create_cylinder_mesh(
        f"{name_prefix}_screw_bot",
        radius=0.003,
        depth=0.004,
        location=(x_pos, 0.028, -0.095),
        rotation=rot_screw,
    )
    objs.extend([screw_top, screw_bot])

    # Upper Coat Hook Arm (sweeps upward & forward)
    pts_upper = [
        Vector((x_pos, 0.025, -0.045)),
        Vector((x_pos, 0.045, -0.020)),
        Vector((x_pos, 0.060, 0.010)),
        Vector((x_pos, 0.050, 0.030)),
    ]
    arm_upper = create_curve_tube(
        f"{name_prefix}_arm_upper", pts_upper, radius=0.0045
    )
    knob_upper = create_sphere_mesh(
        f"{name_prefix}_knob_upper",
        radius=0.007,
        location=(x_pos, 0.050, 0.030),
    )
    objs.extend([arm_upper, knob_upper])

    # Lower Curved Hook Foot (sweeps down, loops forward and back up)
    pts_lower = [
        Vector((x_pos, 0.025, -0.085)),
        Vector((x_pos, 0.055, -0.125)),
        Vector((x_pos, 0.095, -0.125)),
        Vector((x_pos, 0.085, -0.065)),
    ]
    arm_lower = create_curve_tube(
        f"{name_prefix}_arm_lower", pts_lower, radius=0.0055
    )
    knob_lower = create_sphere_mesh(
        f"{name_prefix}_knob_lower",
        radius=0.0085,
        location=(x_pos, 0.085, -0.065),
    )
    objs.extend([arm_lower, knob_lower])

    return objs


def main():
    clear_scene()

    all_components = []

    # 1. Main Backplate Solid Base Panel
    backplate = create_cube_mesh(
        "backplate_base",
        size=(0.76, 0.016, 0.18),
        location=(0, 0, 0),
        bevel_amount=0.001,
    )
    all_components.append(backplate)

    # 2. Horizontal Wooden Slats (Inset Panel Detail)
    slat_z_positions = [-0.064, -0.032, 0.0, 0.032, 0.064]
    for i, z in enumerate(slat_z_positions):
        slat = create_cube_mesh(
            f"backplate_slat_{i}",
            size=(0.756, 0.008, 0.028),
            location=(0, 0.008, z),
            bevel_amount=0.001,
        )
        all_components.append(slat)

    # 3. Outer Dark Border Frame
    top_bar = create_cube_mesh(
        "frame_top",
        size=(0.82, 0.032, 0.028),
        location=(0, 0.010, 0.104),
        bevel_amount=0.002,
    )
    bot_bar = create_cube_mesh(
        "frame_bot",
        size=(0.82, 0.032, 0.028),
        location=(0, 0.010, -0.104),
        bevel_amount=0.002,
    )
    left_bar = create_cube_mesh(
        "frame_left",
        size=(0.028, 0.032, 0.18),
        location=(-0.396, 0.010, 0),
        bevel_amount=0.002,
    )
    right_bar = create_cube_mesh(
        "frame_right",
        size=(0.028, 0.032, 0.18),
        location=(0.396, 0.010, 0),
        bevel_amount=0.002,
    )
    all_components.extend([top_bar, bot_bar, left_bar, right_bar])

    # 4. Corner Metallic Accent Brackets
    b_tl = create_corner_bracket("bracket_TL", -0.396, 0.104, 1, -1)
    b_tr = create_corner_bracket("bracket_TR", 0.396, 0.104, -1, -1)
    b_bl = create_corner_bracket("bracket_BL", -0.396, -0.104, 1, 1)
    b_br = create_corner_bracket("bracket_BR", 0.396, -0.104, -1, 1)
    all_components.extend(b_tl + b_tr + b_bl + b_br)

    # 5. Mounted Curved Hook Feet (5 evenly spaced across bottom section)
    hook_x_positions = [-0.28, -0.14, 0.0, 0.14, 0.28]
    for idx, x in enumerate(hook_x_positions):
        hook_objs = create_hook_assembly(f"Hook_{idx+1}", x_pos=x)
        all_components.extend(hook_objs)

    # 6. Apply modifiers and join into a single unified mesh object
    bpy.ops.object.select_all(action="DESELECT")
    for obj in all_components:
        bpy.context.view_layer.objects.active = obj
        obj.select_set(True)
        for mod in list(obj.modifiers):
            try:
                bpy.ops.object.modifier_apply(modifier=mod.name)
            except Exception:
                pass

    active_obj = all_components[0]
    bpy.context.view_layer.objects.active = active_obj
    bpy.ops.object.join()

    final_rack = active_obj
    final_rack.name = "Wall_Mounted_Hook_Rack"

    # Set smooth shading and recalculate final mesh normals
    if hasattr(final_rack.data, "shade_smooth"):
        final_rack.data.shade_smooth()

    bm = bmesh.new()
    bm.from_mesh(final_rack.data)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(final_rack.data)
    bm.free()

    bpy.ops.object.origin_set(type="ORIGIN_GEOMETRY", center="BOUNDS")


if __name__ == "__main__":
    main()
