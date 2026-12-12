import math
import bmesh
import bpy
from mathutils import Matrix, Vector

# Clear existing scene objects
bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
collection = scene.collection


def make_object(name, bm, subsurf=0, bevel=0.0):
    """Converts a BMesh to a Blender object, applies smooth shading and optional modifiers."""
    mesh = bpy.data.meshes.new(name + "_mesh")
    bm.to_mesh(mesh)
    bm.free()

    for p in mesh.polygons:
        p.use_smooth = True

    obj = bpy.data.objects.new(name, mesh)
    collection.objects.link(obj)

    if bevel > 0:
        bev = obj.modifiers.new(name="Bevel", type="BEVEL")
        bev.width = bevel
        bev.segments = 2
        bev.limit_method = "ANGLE"

    if subsurf > 0:
        sub = obj.modifiers.new(name="Subsurf", type="SUBSURF")
        sub.levels = subsurf
        sub.render_levels = subsurf

    return obj


def build_rack():
    """Builds the rectangular backplate rack with dark frame border and curved hanging hooks."""
    bm = bmesh.new()

    length = 0.52
    height = 0.085
    depth = 0.018

    # Outer backplate rectangular panel
    bmesh.ops.create_cube(bm, size=1.0)
    for v in bm.verts:
        v.co.x *= length
        v.co.y = (v.co.y - 0.5) * depth
        v.co.z *= height

    # Decorative inset frame on front face
    bm.faces.ensure_lookup_table()
    front_faces = [f for f in bm.faces if f.normal.y < -0.9]
    if front_faces:
        bmesh.ops.inset_region(
            bm, faces=front_faces, thickness=0.008, depth=0.004
        )

    # Decorative mounting screw caps at left and right
    for x_pos in [-length / 2 + 0.03, length / 2 - 0.03]:
        cap = bmesh.ops.create_cone(
            bm,
            cap_ends=True,
            cap_tris=False,
            segments=8,
            radius1=0.006,
            radius2=0.006,
            depth=0.004,
        )
        tr = Matrix.Translation((x_pos, -depth - 0.001, 0)) @ Matrix.Rotation(
            math.pi / 2, 4, "X"
        )
        bmesh.ops.transform(bm, matrix=tr, verts=cap["verts"])

    rack_obj = make_object("HookRack_Backplate", bm, subsurf=0, bevel=0.0015)

    # Create 4 curved J-hooks along the bottom of the rack
    hook_xs = [-0.18, -0.06, 0.06, 0.18]
    for i, hx in enumerate(hook_xs):
        bm_h = bmesh.new()

        # Mount attachment pad
        pad = bmesh.ops.create_cube(bm_h, size=1.0)
        for v in bm_h.verts:
            v.co.x *= 0.016
            v.co.y = -depth - (v.co.y + 0.5) * 0.004
            v.co.z = v.co.z * 0.024 - 0.015

        # Curved J-hook rod profile
        n_pts = 16
        r_rod = 0.004
        prev_ring = []

        for p_i in range(n_pts):
            t = p_i / (n_pts - 1)
            ang = t * math.pi * 1.3
            hy = -depth - 0.004 - 0.028 * math.sin(ang * 0.75)
            hz = -0.015 - 0.038 * (1.0 - math.cos(ang * 0.75))
            if ang > math.pi:
                hz += 0.008 * math.sin(ang - math.pi)

            pt = Vector((hx, hy, hz))

            # Tangent vector calculation
            t_next = min(1.0, t + 0.05)
            ang_n = t_next * math.pi * 1.3
            ny = -depth - 0.004 - 0.028 * math.sin(ang_n * 0.75)
            nz = -0.015 - 0.038 * (1.0 - math.cos(ang_n * 0.75))
            tangent = (Vector((hx, ny, nz)) - pt).normalized()
            if tangent.length < 0.001:
                tangent = Vector((0, 0, 1))

            norm = Vector((1, 0, 0))
            binorm = tangent.cross(norm).normalized()

            rad = r_rod * (1.0 - 0.2 * t)
            ring_v = []
            n_seg = 8
            for sj in range(n_seg):
                a_s = 2 * math.pi * sj / n_seg
                v_co = pt + (
                    math.cos(a_s) * norm + math.sin(a_s) * binorm
                ) * rad
                ring_v.append(bm_h.verts.new(v_co))

            if prev_ring:
                for sj in range(n_seg):
                    sj_next = (sj + 1) % n_seg
                    bm_h.faces.new(
                        [
                            prev_ring[sj],
                            prev_ring[sj_next],
                            ring_v[sj_next],
                            ring_v[sj],
                        ]
                    )
            prev_ring = ring_v

        if prev_ring:
            bm_h.faces.new(prev_ring)

        hook_obj = make_object(f"Hook_{i+1}", bm_h, subsurf=1)
        hook_obj.parent = rack_obj

    return rack_obj, hook_xs


def create_spatula(spatula_type, name):
    """Constructs procedural spatulas with clean quad topology and hanging handle holes."""
    bm = bmesh.new()

    if spatula_type == "slotted_metal":
        rows_data = [
            (0.025, 0.022, 0.0),
            (0.010, 0.024, 0.0),
            (-0.005, 0.024, 0.0),
            (-0.020, 0.022, 0.0),
            (-0.050, 0.018, 0.0),
            (-0.080, 0.016, 0.0),
            (-0.110, 0.014, -0.002),
            (-0.140, 0.015, -0.006),
            (-0.170, 0.025, -0.012),
            (-0.200, 0.056, -0.016),
            (-0.230, 0.064, -0.018),
            (-0.260, 0.066, -0.020),
            (-0.290, 0.064, -0.021),
            (-0.315, 0.058, -0.022),
        ]
        thickness = 0.0025
        subsurf_lvl = 1
        bevel_val = 0.0005
        hole_omit = {(1, 2), (1, 3)}
        slot_omit = {
            (10, 1),
            (10, 3),
            (10, 5),
            (11, 1),
            (11, 3),
            (11, 5),
            (12, 1),
            (12, 3),
            (12, 5),
        }

    elif spatula_type == "silicone":
        rows_data = [
            (0.025, 0.024, 0.0),
            (0.010, 0.026, 0.0),
            (-0.005, 0.026, 0.0),
            (-0.020, 0.024, 0.0),
            (-0.050, 0.020, 0.0),
            (-0.090, 0.018, 0.0),
            (-0.130, 0.017, 0.0),
            (-0.160, 0.024, -0.001),
            (-0.185, 0.046, -0.002),
            (-0.210, 0.058, -0.003),
            (-0.240, 0.062, -0.003),
            (-0.270, 0.056, -0.002),
            (-0.295, 0.042, -0.001),
        ]
        thickness = 0.006
        subsurf_lvl = 2
        bevel_val = 0.0
        hole_omit = {(1, 2), (1, 3)}
        slot_omit = set()

    elif spatula_type == "wooden":
        rows_data = [
            (0.025, 0.022, 0.0),
            (0.010, 0.024, 0.0),
            (-0.005, 0.024, 0.0),
            (-0.020, 0.022, 0.0),
            (-0.055, 0.018, 0.0),
            (-0.095, 0.016, 0.0),
            (-0.135, 0.016, 0.0),
            (-0.165, 0.025, -0.002),
            (-0.195, 0.045, -0.005),
            (-0.225, 0.058, -0.008),
            (-0.255, 0.062, -0.010),
            (-0.285, 0.058, -0.011),
            (-0.310, 0.048, -0.012),
        ]
        thickness = 0.005
        subsurf_lvl = 1
        bevel_val = 0.0008
        hole_omit = {(1, 2), (1, 3)}
        slot_omit = {(9, 2), (9, 3), (10, 2), (10, 3)}

    else:  # heavy_chef
        rows_data = [
            (0.025, 0.024, 0.0),
            (0.010, 0.026, 0.0),
            (-0.005, 0.026, 0.0),
            (-0.020, 0.024, 0.0),
            (-0.055, 0.020, 0.0),
            (-0.090, 0.018, 0.0),
            (-0.125, 0.017, -0.005),
            (-0.150, 0.018, -0.022),
            (-0.175, 0.028, -0.028),
            (-0.205, 0.065, -0.028),
            (-0.235, 0.070, -0.028),
            (-0.265, 0.070, -0.028),
            (-0.295, 0.068, -0.028),
        ]
        thickness = 0.003
        subsurf_lvl = 1
        bevel_val = 0.0006
        hole_omit = {(1, 2), (1, 3)}
        slot_omit = set()

    # Build 2D quad mesh pattern across width and length
    n_cols = 6
    grid_verts = []

    for r_idx, (z, w, y) in enumerate(rows_data):
        row = []
        for c in range(n_cols + 1):
            t_c = c / n_cols
            x = -w / 2.0 + t_c * w

            if spatula_type == "silicone" and r_idx >= 8:
                x += 0.003 * math.sin((r_idx - 8) / 4.0 * math.pi)

            v = bm.verts.new(Vector((x, y, z)))
            row.append(v)
        grid_verts.append(row)

    num_rows = len(rows_data)
    for r in range(num_rows - 1):
        for c in range(n_cols):
            if (r, c) in hole_omit or (r, c) in slot_omit:
                continue
            bm.faces.new(
                [
                    grid_verts[r][c],
                    grid_verts[r][c + 1],
                    grid_verts[r + 1][c + 1],
                    grid_verts[r + 1][c],
                ]
            )

    # Solidify surface by extruding faces into clean enclosed 3D volume
    bm.faces.ensure_lookup_table()
    faces_2d = list(bm.faces)
    res = bmesh.ops.extrude_face_region(bm, geom=faces_2d)
    ext_verts = [e for e in res["geom"] if isinstance(e, bmesh.types.BMVert)]
    bmesh.ops.translate(bm, vec=Vector((0, thickness, 0)), verts=ext_verts)

    # Rivets for heavy chef spatula handle
    if spatula_type == "heavy_chef":
        for z_riv in [-0.04, -0.075, -0.11]:
            riv = bmesh.ops.create_cone(
                bm,
                cap_ends=True,
                cap_tris=False,
                segments=8,
                radius1=0.003,
                radius2=0.003,
                depth=thickness + 0.003,
            )
            tr = Matrix.Translation(
                (0, thickness / 2.0, z_riv)
            ) @ Matrix.Rotation(math.pi / 2, 4, "X")
            bmesh.ops.transform(bm, matrix=tr, verts=riv["verts"])

    obj = make_object(name, bm, subsurf=subsurf_lvl, bevel=bevel_val)
    return obj


def main():
    rack, hook_xs = build_rack()

    spatula_configs = [
        ("slotted_metal", "Spatula_SlottedMetal"),
        ("silicone", "Spatula_Silicone"),
        ("wooden", "Spatula_Wooden"),
        ("heavy_chef", "Spatula_HeavyChef"),
    ]

    rotations = [
        (math.radians(3.5), 0, math.radians(-2.0)),
        (math.radians(2.0), 0, math.radians(1.5)),
        (math.radians(4.0), 0, math.radians(2.5)),
        (math.radians(2.5), 0, math.radians(-1.5)),
    ]

    for i, (stype, sname) in enumerate(spatula_configs):
        sp = create_spatula(stype, sname)
        hx = hook_xs[i]
        sp.location = Vector((hx, -0.046, -0.045))
        sp.rotation_euler = rotations[i]
        sp.parent = rack


main()
