import math
import bmesh
import bpy
from mathutils import Matrix, Quaternion, Vector


def clear_scene():
    """Remove default objects from the scene."""
    bpy.ops.object.select_all(action="SELECT")
    bpy.ops.object.delete(confirm=False)


def set_smooth_shading(obj):
    """Enable smooth shading for all mesh faces."""
    mesh = obj.data
    for p in mesh.polygons:
        p.use_smooth = True


def create_sphere(name, center, radius, seg=16, ring=12):
    """Create a UV sphere object at center with given radius."""
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(
        bm, u_segments=seg, v_segments=ring, radius=radius
    )
    for v in bm.verts:
        v.co += Vector(center)

    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()

    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    return obj


def create_screw(name, center_pos, radius=0.0035, height=0.0025):
    """Create a detailed countersunk mounting screw head."""
    bm = bmesh.new()

    # Base cylinder for screw head
    bmesh.ops.create_cone(
        bm,
        cap_ends=True,
        cap_tris=False,
        segments=12,
        radius1=radius,
        radius2=radius * 0.7,
        depth=height,
    )

    # Orient cylinder along Y axis (+Y pointing out)
    rot = Matrix.Rotation(math.radians(90), 4, "X")
    bmesh.ops.transform(bm, matrix=rot, verts=bm.verts)

    for v in bm.verts:
        v.co += center_pos

    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()

    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    return obj


def create_capsule_baseplate(name):
    """Create a metallic capsule-shaped base plate for a hook."""
    bm = bmesh.new()

    num_seg = 12
    r = 0.013
    top_z = 0.024
    bot_z = -0.024
    depth = 0.005

    verts_2d = []
    # Top arc
    for i in range(num_seg + 1):
        angle = math.pi * i / num_seg
        x = r * math.cos(angle)
        z = top_z + r * math.sin(angle)
        verts_2d.append((x, z))

    # Bottom arc
    for i in range(num_seg + 1):
        angle = math.pi + math.pi * i / num_seg
        x = r * math.cos(angle)
        z = bot_z + r * math.sin(angle)
        verts_2d.append((x, z))

    # Create 2D face in X-Z plane at Y=0
    bm_verts = [bm.verts.new((x, 0.0, z)) for x, z in verts_2d]
    bmesh.ops.remove_doubles(bm, verts=bm_verts, dist=0.0001)

    bm.faces.new(bm.verts)

    # Extrude in +Y
    res = bmesh.ops.extrude_face_region(bm, faces=bm.faces)
    extruded_verts = [
        v for v in res["geom"] if isinstance(v, bmesh.types.BMeshVert)
    ]
    for v in extruded_verts:
        v.co.y += depth

    # Front face bevel / inset step
    front_faces = [
        f for f in res["geom"] if isinstance(f, bmesh.types.BMeshFace)
    ]
    if front_faces:
        bmesh.ops.inset_individual(
            bm, faces=front_faces, thickness=0.002, depth=-0.001
        )

    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()

    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    return obj


def create_hook_arm_mesh(name, bezier_pts, bevel_r=0.0045):
    """Generates a smooth tapered curved tube using Blender Bezier Curves."""
    curve_data = bpy.data.curves.new(name=name + "_curve", type="CURVE")
    curve_data.dimensions = "3D"
    curve_data.bevel_depth = bevel_r
    curve_data.bevel_resolution = 6

    spline = curve_data.splines.new("BEZIER")
    spline.bezier_points.add(len(bezier_pts) - 1)

    for i, (co, h_left, h_right, radius) in enumerate(bezier_pts):
        bp = spline.bezier_points[i]
        bp.co = co
        bp.handle_left = h_left
        bp.handle_right = h_right
        bp.radius = radius
        bp.handle_left_type = "ALIGNED"
        bp.handle_right_type = "ALIGNED"

    obj = bpy.data.objects.new(name, curve_data)
    bpy.context.collection.objects.link(obj)

    # Convert curve to mesh
    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)
    bpy.ops.object.convert(target="MESH")
    obj.select_set(False)

    return obj


def create_hook_object(name_prefix="Hook"):
    """Constructs a complete double hook assembly with mounting plate and decorative knobs."""
    # 1. Baseplate
    bp_obj = create_capsule_baseplate(name_prefix + "_Baseplate")

    # 2. Screws
    screw1 = create_screw(
        name_prefix + "_ScrewTop", Vector((0.0, 0.005, 0.024))
    )
    screw2 = create_screw(
        name_prefix + "_ScrewBot", Vector((0.0, 0.005, -0.024))
    )

    # 3. Main Lower Hook Arm (extending down, out, and sweeping up)
    pts_lower = [
        (
            Vector((0.0, 0.004, -0.012)),
            Vector((0.0, 0.000, -0.012)),
            Vector((0.0, 0.018, -0.012)),
            1.4,
        ),
        (
            Vector((0.0, 0.048, -0.045)),
            Vector((0.0, 0.032, -0.025)),
            Vector((0.0, 0.068, -0.065)),
            1.1,
        ),
        (
            Vector((0.0, 0.088, -0.048)),
            Vector((0.0, 0.078, -0.062)),
            Vector((0.0, 0.098, -0.032)),
            1.0,
        ),
        (
            Vector((0.0, 0.088, -0.008)),
            Vector((0.0, 0.095, -0.022)),
            Vector((0.0, 0.080, 0.006)),
            1.15,
        ),
    ]
    arm_lower = create_hook_arm_mesh(
        name_prefix + "_ArmLower", pts_lower, bevel_r=0.0045
    )

    # Lower Decorative Knob
    knob_lower = create_sphere(
        name_prefix + "_KnobLower",
        center=(0.0, 0.088, -0.008),
        radius=0.009,
    )

    # 4. Upper Coat Hook Arm (extending up and forward)
    pts_upper = [
        (
            Vector((0.0, 0.004, 0.010)),
            Vector((0.0, 0.000, 0.010)),
            Vector((0.0, 0.015, 0.018)),
            1.3,
        ),
        (
            Vector((0.0, 0.038, 0.048)),
            Vector((0.0, 0.028, 0.033)),
            Vector((0.0, 0.045, 0.058)),
            1.0,
        ),
    ]
    arm_upper = create_hook_arm_mesh(
        name_prefix + "_ArmUpper", pts_upper, bevel_r=0.004
    )

    # Upper Decorative Knob
    knob_upper = create_sphere(
        name_prefix + "_KnobUpper",
        center=(0.0, 0.040, 0.051),
        radius=0.0075,
    )

    # Join all hook elements
    parts = [bp_obj, screw1, screw2, arm_lower, knob_lower, arm_upper, knob_upper]

    bpy.ops.object.select_all(action="DESELECT")
    for p in parts:
        p.select_set(True)
    bpy.context.view_layer.objects.active = bp_obj
    bpy.ops.object.join()

    hook_obj = bp_obj
    hook_obj.name = name_prefix
    return hook_obj


def create_outer_frame():
    """Creates a dark outer border frame with bevelled edges."""
    width, height, depth = 0.64, 0.19, 0.028
    border = 0.032

    bm = bmesh.new()

    w_out, h_out = width / 2.0, height / 2.0
    w_in, h_in = w_out - border, h_out - border
    d = depth / 2.0

    # Front outer verts
    v_of1 = bm.verts.new((-w_out, d, -h_out))
    v_of2 = bm.verts.new((w_out, d, -h_out))
    v_of3 = bm.verts.new((w_out, d, h_out))
    v_of4 = bm.verts.new((-w_out, d, h_out))

    # Front inner verts
    v_if1 = bm.verts.new((-w_in, d, -h_in))
    v_if2 = bm.verts.new((w_in, d, -h_in))
    v_if3 = bm.verts.new((w_in, d, h_in))
    v_if4 = bm.verts.new((-w_in, d, h_in))

    # Back outer verts
    v_ob1 = bm.verts.new((-w_out, -d, -h_out))
    v_ob2 = bm.verts.new((w_out, -d, -h_out))
    v_ob3 = bm.verts.new((w_out, -d, h_out))
    v_ob4 = bm.verts.new((-w_out, -d, h_out))

    # Back inner verts
    v_ib1 = bm.verts.new((-w_in, -d, -h_in))
    v_ib2 = bm.verts.new((w_in, -d, -h_in))
    v_ib3 = bm.verts.new((w_in, -d, h_in))
    v_ib4 = bm.verts.new((-w_in, -d, h_in))

    # Faces
    bm.faces.new((v_of1, v_of2, v_if2, v_if1))
    bm.faces.new((v_of2, v_of3, v_if3, v_if2))
    bm.faces.new((v_of3, v_of4, v_if4, v_if3))
    bm.faces.new((v_of4, v_of1, v_if1, v_if4))

    bm.faces.new((v_ob2, v_ob1, v_ib1, v_ib2))
    bm.faces.new((v_ob3, v_ob2, v_ib2, v_ib3))
    bm.faces.new((v_ob4, v_ob3, v_ib3, v_ib4))
    bm.faces.new((v_ob1, v_ob4, v_ib4, v_ib1))

    bm.faces.new((v_ob1, v_of1, v_of4, v_ob4))
    bm.faces.new((v_ob2, v_of2, v_of1, v_ob1))
    bm.faces.new((v_ob3, v_of3, v_of2, v_ob2))
    bm.faces.new((v_ob4, v_of4, v_of3, v_ob3))

    bm.faces.new((v_ib1, v_if1, v_if2, v_ib2))
    bm.faces.new((v_ib2, v_if2, v_if3, v_ib3))
    bm.faces.new((v_ib3, v_if3, v_if4, v_ib4))
    bm.faces.new((v_ib4, v_if4, v_if1, v_ib1))

    # Bevel frame edges
    bmesh.ops.bevel(
        bm,
        geom=bm.edges,
        offset=0.0025,
        segments=2,
        affect="EDGES",
    )

    mesh = bpy.data.meshes.new("FrameMesh")
    bm.to_mesh(mesh)
    bm.free()

    obj = bpy.data.objects.new("OuterFrame", mesh)
    bpy.context.collection.objects.link(obj)
    return obj


def create_slatted_panel():
    """Creates a slatted wooden backplate panel enclosed inside the frame."""
    total_w = 0.574
    total_h = 0.124
    depth = 0.016
    num_slats = 4
    gap = 0.0015

    slat_h = (total_h - (num_slats - 1) * gap) / num_slats
    start_z = -total_h / 2.0 + slat_h / 2.0

    slat_objs = []
    for i in range(num_slats):
        z_pos = start_z + i * (slat_h + gap)

        bm = bmesh.new()
        bmesh.ops.create_cube(bm, size=1.0)
        for v in bm.verts:
            v.co.x *= total_w
            v.co.y *= depth
            v.co.z *= slat_h

        # Bevel slat edges to highlight panel grooves
        bmesh.ops.bevel(
            bm, geom=bm.edges, offset=0.001, segments=2, affect="EDGES"
        )

        mesh = bpy.data.meshes.new(f"SlatMesh_{i}")
        bm.to_mesh(mesh)
        bm.free()

        obj = bpy.data.objects.new(f"Slat_{i}", mesh)
        obj.location.z = z_pos
        bpy.context.collection.objects.link(obj)
        slat_objs.append(obj)

    # Join slats into a single inner panel object
    bpy.ops.object.select_all(action="DESELECT")
    for s in slat_objs:
        s.select_set(True)
    bpy.context.view_layer.objects.active = slat_objs[0]
    bpy.ops.object.join()

    panel_obj = slat_objs[0]
    panel_obj.name = "InnerPanel"
    return panel_obj


def create_corner_bracket(name, pos_x, pos_z, sign_x, sign_z):
    """Creates decorative metallic L-shaped corner brackets with rivets."""
    arm_len = 0.048
    arm_w = 0.018
    thick = 0.002
    y_pos = 0.014 + thick / 2.0

    bm = bmesh.new()

    dx = -sign_x
    dz = -sign_z

    p0 = (pos_x, pos_z)
    p1 = (pos_x + dx * arm_len, pos_z)
    p2 = (pos_x + dx * arm_len, pos_z + dz * arm_w)
    p3 = (pos_x + dx * arm_w, pos_z + dz * arm_w)
    p4 = (pos_x + dx * arm_w, pos_z + dz * arm_len)
    p5 = (pos_x, pos_z + dz * arm_len)

    verts_2d = [p0, p1, p2, p3, p4, p5]
    bm_verts = [bm.verts.new((x, y_pos, z)) for x, z in verts_2d]
    bm.faces.new(bm_verts)

    res = bmesh.ops.extrude_face_region(bm, faces=bm.faces)
    extruded = [v for v in res["geom"] if isinstance(v, bmesh.types.BMeshVert)]
    for v in extruded:
        v.co.y -= thick

    mesh = bpy.data.meshes.new(name + "_Mesh")
    bm.to_mesh(mesh)
    bm.free()

    bracket_obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(bracket_obj)

    # Add 4 mounting rivets to bracket
    rivet_objs = []
    r_pos1 = (pos_x + dx * (arm_w / 2.0), pos_z + dz * (arm_len * 0.65))
    r_pos2 = (pos_x + dx * (arm_w / 2.0), pos_z + dz * (arm_len * 0.35))
    r_pos3 = (pos_x + dx * (arm_len * 0.65), pos_z + dz * (arm_w / 2.0))
    r_pos4 = (pos_x + dx * (arm_len * 0.35), pos_z + dz * (arm_w / 2.0))

    for idx, (rx, rz) in enumerate([r_pos1, r_pos2, r_pos3, r_pos4]):
        rivet = create_sphere(
            f"{name}_Rivet_{idx}",
            center=(rx, y_pos + 0.001, rz),
            radius=0.0022,
        )
        rivet_objs.append(rivet)

    bpy.ops.object.select_all(action="DESELECT")
    bracket_obj.select_set(True)
    for r in rivet_objs:
        r.select_set(True)
    bpy.context.view_layer.objects.active = bracket_obj
    bpy.ops.object.join()

    return bracket_obj


def main():
    clear_scene()

    # 1. Outer Frame
    frame_obj = create_outer_frame()

    # 2. Slatted Inner Panel
    panel_obj = create_slatted_panel()

    # 3. Corner Brackets (4 corners)
    w_corner = 0.64 / 2.0
    h_corner = 0.19 / 2.0
    b1 = create_corner_bracket("Bracket_TR", w_corner, h_corner, 1, 1)
    b2 = create_corner_bracket("Bracket_TL", -w_corner, h_corner, -1, 1)
    b3 = create_corner_bracket("Bracket_BR", w_corner, -h_corner, 1, -1)
    b4 = create_corner_bracket("Bracket_BL", -w_corner, -h_corner, -1, -1)
    bracket_objs = [b1, b2, b3, b4]

    # 4. Mounted Curved Hook Feet (5 hooks evenly spaced along lower edge)
    hook_objs = []
    x_positions = [-0.22, -0.11, 0.0, 0.11, 0.22]
    for i, x in enumerate(x_positions):
        h = create_hook_object(f"Hook_{i+1}")
        # Position baseplate flush against slatted panel, slightly lowered on panel
        h.location = Vector((x, 0.008, -0.012))
        hook_objs.append(h)

    # 5. Combine all parts into one final object assembly
    all_objects = [frame_obj, panel_obj] + bracket_objs + hook_objs

    bpy.ops.object.select_all(action="DESELECT")
    for obj in all_objects:
        obj.select_set(True)

    bpy.context.view_layer.objects.active = frame_obj
    bpy.ops.object.join()

    final_rack = frame_obj
    final_rack.name = "Wall_Mounted_Hook_Rack"

    # Set smooth shading
    set_smooth_shading(final_rack)

    # Recenter origin to geometry bounds center
    bpy.ops.object.origin_set(type="ORIGIN_GEOMETRY", center="BOUNDS")


if __name__ == "__main__":
    main()