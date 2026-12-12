import bpy
import bmesh
import math
from mathutils import Vector, Matrix

# Clear existing scene objects
bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
collection = scene.collection


def create_obj_from_bm(name, bm, subsurf=1, bevel=0.0):
    """Utility to build a Blender object from a BMesh with clean smooth shading and modifiers."""
    for f in bm.faces:
        f.smooth = True
    mesh = bpy.data.meshes.new(name + "_mesh")
    bm.to_mesh(mesh)
    bm.free()

    obj = bpy.data.objects.new(name, mesh)
    collection.objects.link(obj)

    if bevel > 0:
        bev = obj.modifiers.new(name="Bevel", type="BEVEL")
        bev.width = bevel
        bev.segments = 2

    if subsurf > 0:
        sub = obj.modifiers.new(name="Subsurf", type="SUBSURF")
        sub.levels = subsurf
        sub.render_levels = subsurf

    return obj


# ==========================================
# 1. RACK BACKPLATE & CURVED HOOKS
# ==========================================
def build_rack_and_hooks():
    bm = bmesh.new()

    length = 0.50
    height = 0.075
    depth = 0.016
    border = 0.010

    # Outer backplate frame box
    cube = bmesh.ops.create_cube(bm, size=1.0)
    for v in bm.verts:
        v.co.x *= length
        v.co.y = (v.co.y - 0.5) * depth
        v.co.z *= height

    # Inset front face to create decorative frame border
    bm.faces.ensure_lookup_table()
    front_face = [f for f in bm.faces if f.normal.y > 0.9][0]
    bmesh.ops.inset_individual(
        bm, faces=[front_face], thickness=border, depth=0.005
    )

    # Decorative wall mounting screw caps
    for x_pos in [-length / 2 + 0.025, length / 2 - 0.025]:
        sc = bmesh.ops.create_cone(
            bm,
            cap_ends=True,
            cap_tris=False,
            segments=8,
            radius1=0.004,
            radius2=0.004,
            depth=0.003,
        )
        tr = Matrix.Translation((x_pos, 0.001, 0)) @ Matrix.Rotation(
            math.pi / 2, 4, "X"
        )
        bmesh.ops.transform(bm, matrix=tr, verts=sc["verts"])

    rack_obj = create_obj_from_bm("HookRack", bm, subsurf=0, bevel=0.0012)

    # Attach 4 curved hooks along bottom
    hook_xs = [-0.18, -0.06, 0.06, 0.18]
    hook_objs = []

    for i, hx in enumerate(hook_xs):
        bm_h = bmesh.new()

        # Attachment pad
        pad = bmesh.ops.create_cube(bm_h, size=1.0)
        for v in bm_h.verts:
            v.co.x *= 0.016
            v.co.y = (v.co.y - 0.5) * 0.004
            v.co.z = v.co.z * 0.022 - 0.018

        # Curved hook stem
        n_pts = 16
        r_rod = 0.0035
        prev_ring = []

        for p_i in range(n_pts):
            t = p_i / (n_pts - 1)
            ang = t * math.pi * 1.25
            hy = -0.004 - 0.025 * math.sin(ang * 0.8)
            hz = -0.022 - 0.035 * (1.0 - math.cos(ang * 0.8))
            if ang > math.pi:
                hz += 0.007 * math.sin(ang - math.pi)

            pt = Vector((0, hy, hz))

            # Tangent direction
            ang_n = (p_i + 0.1) / (n_pts - 1) * math.pi * 1.25
            ny = -0.004 - 0.025 * math.sin(ang_n * 0.8)
            nz = -0.022 - 0.035 * (1.0 - math.cos(ang_n * 0.8))
            tangent = (
                (Vector((0, ny, nz)) - pt).normalized()
                if p_i < n_pts - 1
                else Vector((0, 0.5, 0.866)).normalized()
            )

            norm = Vector((1, 0, 0))
            binorm = tangent.cross(norm).normalized()

            rad = r_rod * (1.0 - 0.22 * t)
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

        # Cap tip of hook
        bmesh.ops.edgeloop_fill(
            bm_h,
            edges=[
                e
                for e in bm_h.edges
                if e.is_boundary
                and min(v.co.z for v in e.verts) < -0.02
            ],
        )

        h_obj = create_obj_from_bm(f"Hook_{i+1}", bm_h, subsurf=2)
        h_obj.location.x = hx
        h_obj.parent = rack_obj
        hook_objs.append(h_obj)

    return rack_obj, hook_xs


# ==========================================
# 2. SPATULA 1: STAINLESS SLOTTED TURNER
# ==========================================
def build_slotted_turner():
    bm = bmesh.new()

    cols, rows = 7, 8
    bw, bh = 0.066, 0.11
    dx = bw / cols
    dz = bh / rows

    b_verts = []
    for r in range(rows + 1):
        row = []
        z = -0.17 - r * dz
        y = -0.012 - (r / rows) * 0.012
        for c in range(cols + 1):
            x = (c - cols / 2.0) * dx * (0.65 + 0.35 * (r / rows))
            row.append(bm.verts.new(Vector((x, y, z))))
        b_verts.append(row)

    slot_cols = [1, 3, 5]
    for r in range(rows):
        for c in range(cols):
            if (c in slot_cols) and (2 <= r <= 5):
                continue
            bm.faces.new(
                [
                    b_verts[r][c],
                    b_verts[r][c + 1],
                    b_verts[r + 1][c + 1],
                    b_verts[r + 1][c],
                ]
            )

    h_rows = 10
    h_verts = []
    for r in range(h_rows + 1):
        t = r / h_rows
        z = 0.0 - t * 0.17
        w = 0.012 * (1.0 - 0.3 * t) if t > 0.6 else 0.012
        y = -t * 0.012 if t > 0.6 else 0.0

        row = []
        for c in range(3):
            x = (c - 1) * w
            row.append(bm.verts.new(Vector((x, y, z))))
        h_verts.append(row)

    for r in range(h_rows):
        for c in range(2):
            bm.faces.new(
                [
                    h_verts[r][c],
                    h_verts[r][c + 1],
                    h_verts[r + 1][c + 1],
                    h_verts[r + 1][c],
                ]
            )

    neck_v = b_verts[0]
    bm.faces.new([h_verts[-1][0], h_verts[-1][1], neck_v[3], neck_v[0]])
    bm.faces.new([h_verts[-1][0], neck_v[3], neck_v[2], neck_v[1]])
    bm.faces.new([h_verts[-1][1], h_verts[-1][2], neck_v[7], neck_v[4]])
    bm.faces.new([h_verts[-1][1], neck_v[4], neck_v[5], neck_v[6]])

    bm.faces.ensure_lookup_table()
    faces_2d = list(bm.faces)
    ret = bmesh.ops.extrude_face_region(bm, faces=faces_2d)
    ext_verts = [v for v in ret["geom"] if isinstance(v, bmesh.types.BMVert)]
    bmesh.ops.translate(bm, vec=Vector((0, -0.0025, 0)), verts=ext_verts)

    obj = create_obj_from_bm(
        "Spatula_SlottedTurner", bm, subsurf=1, bevel=0.0006
    )
    return obj


# ==========================================
# 3. SPATULA 2: SILICONE MIXING SPATULA
# ==========================================
def build_silicone_spatula():
    bm = bmesh.new()

    h_steps = 12
    n_seg = 8
    r_handle = 0.0075

    prev_ring = []
    for i in range(h_steps + 1):
        t = i / h_steps
        z = 0.005 - t * 0.18
        rad = r_handle * (1.0 - 0.22 * math.sin(t * math.pi))
        pt = Vector((0, 0, z))

        ring = []
        for j in range(n_seg):
            a = 2 * math.pi * j / n_seg
            v_co = pt + Vector((rad * math.cos(a), rad * math.sin(a), 0))
            ring.append(bm.verts.new(v_co))

        if prev_ring:
            for j in range(n_seg):
                j_n = (j + 1) % n_seg
                bm.faces.new(
                    [prev_ring[j], prev_ring[j_n], ring[j_n], ring[j]]
                )
        prev_ring = ring

    bmesh.ops.edgeloop_fill(
        bm,
        edges=[
            e
            for e in bm.edges
            if e.is_boundary and max(v.co.z for v in e.verts) > 0.0
        ],
    )

    rows, cols = 8, 6
    bw, bh = 0.058, 0.115
    b_verts = []

    for r in range(rows + 1):
        t_r = r / rows
        z = -0.175 - t_r * bh
        row = []
        for c in range(cols + 1):
            t_c = c / cols
            x_left = -bw * 0.42
            x_right = bw * (0.5 + 0.25 * math.sin(t_r * math.pi * 0.8))
            x = x_left + t_c * (x_right - x_left)

            dist_from_center = abs(t_c - 0.4)
            y = 0.0035 * (1.0 - dist_from_center * 1.8)
            if y < 0.0008:
                y = 0.0008

            row.append(bm.verts.new(Vector((x, y, z))))
        b_verts.append(row)

    for r in range(rows):
        for c in range(cols):
            bm.faces.new(
                [
                    b_verts[r][c],
                    b_verts[r][c + 1],
                    b_verts[r + 1][c + 1],
                    b_verts[r + 1][c],
                ]
            )

    bm.faces.ensure_lookup_table()
    blade_faces = [f for f in bm.faces if min(v.co.z for v in f.verts) < -0.17]
    ret = bmesh.ops.extrude_face_region(bm, faces=blade_faces)
    ext_verts = [v for v in ret["geom"] if isinstance(v, bmesh.types.BMVert)]
    bmesh.ops.translate(bm, vec=Vector((0, -0.003, 0)), verts=ext_verts)

    obj = create_obj_from_bm("Spatula_Silicone", bm, subsurf=2)
    return obj


# ==========================================
# 4. SPATULA 3: WOODEN CURVED TURNER
# ==========================================
def build_wooden_turner():
    bm = bmesh.new()

    rows, cols = 10, 6
    bw, bh = 0.062, 0.125
    dx = bw / cols
    dz = bh / rows

    b_verts = []
    for r in range(rows + 1):
        t_r = r / rows
        z = -0.16 - r * dz
        y_curve = -0.015 * math.sin(t_r * math.pi * 0.85)
        row = []
        for c in range(cols + 1):
            x = (c - cols / 2.0) * dx * (0.55 + 0.45 * t_r)
            row.append(bm.verts.new(Vector((x, y_curve, z))))
        b_verts.append(row)

    slot_cols = [2, 4]
    for r in range(rows):
        for c in range(cols):
            if (c in slot_cols) and (3 <= r <= 7):
                continue
            bm.faces.new(
                [
                    b_verts[r][c],
                    b_verts[r][c + 1],
                    b_verts[r + 1][c + 1],
                    b_verts[r + 1][c],
                ]
            )

    h_rows = 8
    h_verts = []
    for r in range(h_rows + 1):
        t = r / h_rows
        z = 0.0 - t * 0.16
        w = 0.012 - t * 0.002

        row = []
        for c in range(3):
            x = (c - 1) * w
            row.append(bm.verts.new(Vector((x, 0, z))))
        h_verts.append(row)

    for r in range(h_rows):
        for c in range(2):
            bm.faces.new(
                [
                    h_verts[r][c],
                    h_verts[r][c + 1],
                    h_verts[r + 1][c + 1],
                    h_verts[r + 1][c],
                ]
            )

    b_top = b_verts[0]
    bm.faces.new([h_verts[-1][0], h_verts[-1][1], b_top[3], b_top[0]])
    bm.faces.new([h_verts[-1][0], b_top[3], b_top[2], b_top[1]])
    bm.faces.new([h_verts[-1][1], h_verts[-1][2], b_top[6], b_top[3]])
    bm.faces.new([h_verts[-1][1], b_top[3], b_top[4], b_top[5]])

    bm.faces.ensure_lookup_table()
    faces_2d = list(bm.faces)
    ret = bmesh.ops.extrude_face_region(bm, faces=faces_2d)
    ext_verts = [v for v in ret["geom"] if isinstance(v, bmesh.types.BMVert)]
    bmesh.ops.translate(bm, vec=Vector((0, -0.0055, 0)), verts=ext_verts)

    obj = create_obj_from_bm("Spatula_Wooden", bm, subsurf=1, bevel=0.001)
    return obj


# ==========================================
# 5. SPATULA 4: HEAVY CHEF'S OFFSET TURNER
# ==========================================
def build_heavy_chef_turner():
    bm = bmesh.new()

    cols, rows = 6, 7
    bw, bh = 0.072, 0.11
    dx = bw / cols
    dz = bh / rows

    b_verts = []
    for r in range(rows + 1):
        z = -0.19 - r * dz
        y = -0.022
        row = []
        for c in range(cols + 1):
            x = (c - cols / 2.0) * dx
            row.append(bm.verts.new(Vector((x, y, z))))
        b_verts.append(row)

    for r in range(rows):
        for c in range(cols):
            bm.faces.new(
                [
                    b_verts[r][c],
                    b_verts[r][c + 1],
                    b_verts[r + 1][c + 1],
                    b_verts[r + 1][c],
                ]
            )

    neck_steps = 5
    n_verts = []
    for i in range(neck_steps + 1):
        t = i / neck_steps
        z = -0.14 - t * 0.05
        y = -t * 0.022
        w = 0.014

        row = [
            bm.verts.new(Vector((-w, y, z))),
            bm.verts.new(Vector((w, y, z))),
        ]
        n_verts.append(row)

    for i in range(neck_steps):
        bm.faces.new(
            [n_verts[i][0], n_verts[i][1], n_verts[i + 1][1], n_verts[i + 1][0]]
        )

    b_top = b_verts[0]
    bm.faces.new([n_verts[-1][0], n_verts[-1][1], b_top[4], b_top[2]])
    bm.faces.new([n_verts[-1][0], b_top[2], b_top[1], b_top[0]])
    bm.faces.new([n_verts[-1][1], b_top[6], b_top[5], b_top[4]])

    h_steps = 6
    h_verts = []
    for i in range(h_steps + 1):
        t = i / h_steps
        z = 0.0 - t * 0.14
        w = 0.013
        row = [
            bm.verts.new(Vector((-w, 0, z))),
            bm.verts.new(Vector((w, 0, z))),
        ]
        h_verts.append(row)

    for i in range(h_steps):
        bm.faces.new(
            [h_verts[i][0], h_verts[i][1], h_verts[i + 1][1], h_verts[i + 1][0]]
        )

    bm.faces.new([h_verts[-1][0], h_verts[-1][1], n_verts[0][1], n_verts[0][0]])

    bm.faces.ensure_lookup_table()
    faces_2d = list(bm.faces)
    ret = bmesh.ops.extrude_face_region(bm, faces=faces_2d)
    ext_verts = [v for v in ret["geom"] if isinstance(v, bmesh.types.BMVert)]
    bmesh.ops.translate(bm, vec=Vector((0, -0.003, 0)), verts=ext_verts)

    for z_riv in [-0.03, -0.07, -0.11]:
        sc = bmesh.ops.create_cone(
            bm,
            cap_ends=True,
            cap_tris=False,
            segments=8,
            radius1=0.003,
            radius2=0.003,
            depth=0.008,
        )
        tr = Matrix.Translation((0, -0.0015, z_riv)) @ Matrix.Rotation(
            math.pi / 2, 4, "X"
        )
        bmesh.ops.transform(bm, matrix=tr, verts=sc["verts"])

    obj = create_obj_from_bm("Spatula_HeavyChef", bm, subsurf=1, bevel=0.0008)
    return obj


# ==========================================
# 6. GENERATE & ASSEMBLE SCENE
# ==========================================
def main():
    rack, hook_xs = build_rack_and_hooks()

    spatulas = [
        build_slotted_turner(),
        build_silicone_spatula(),
        build_wooden_turner(),
        build_heavy_chef_turner(),
    ]

    rotations = [
        (math.radians(3), 0, math.radians(-2)),
        (math.radians(2), 0, math.radians(1.5)),
        (math.radians(4), 0, math.radians(2)),
        (math.radians(2.5), 0, math.radians(-1)),
    ]

    for i, (sp, hx) in enumerate(zip(spatulas, hook_xs)):
        sp.location = Vector((hx, -0.028, -0.055))
        sp.rotation_euler = rotations[i]
        sp.parent = rack


main()
