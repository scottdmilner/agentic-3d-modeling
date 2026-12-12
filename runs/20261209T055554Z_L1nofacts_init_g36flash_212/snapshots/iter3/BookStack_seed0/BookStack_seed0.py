import bpy
import bmesh
import math
import random
from mathutils import Vector

# ---------------------------------------------------------
# Clear default scene
# ---------------------------------------------------------
bpy.ops.wm.read_factory_settings(use_empty=True)

# ---------------------------------------------------------
# Parametric Book Generator Function
# ---------------------------------------------------------
def create_book_mesh(width, depth, height, cover_margin=0.007, cover_thick=0.0035, spine_ribs_count=4, has_ribbon=False, seed=0):
    """
    Generates a detailed 3D hardcover book with:
    - Distinct top/bottom cover boards overhangs (lips)
    - Indented recessed page block (text block) on 3 non-spine sides
    - Fore-edge concave indentation
    - Rounded spine with raised ribs (bands)
    """
    random.seed(seed)
    bm = bmesh.new()

    cw = width
    cd = depth
    ch = height
    ct = cover_thick
    margin = cover_margin

    # Spine and hinge parameters
    spine_x = -cw / 2.0 + 0.015
    hinge_x = spine_x + 0.008
    front_x = cw / 2.0
    bulge = min(0.009, ch * 0.28)

    # ---------------------------------------------------------
    # 1. Outer & Inner 2D Profile for Hardcover Shell (XZ Plane)
    # ---------------------------------------------------------
    num_spine_pts = 9
    spine_outer_arc = []
    spine_inner_arc = []

    for i in range(num_spine_pts):
        t = i / (num_spine_pts - 1)
        theta = t * math.pi
        
        # Outer spine arc (from +Z to -Z)
        sz_out = (ch / 2.0) * math.cos(theta)
        sx_out = spine_x - bulge * math.sin(theta)
        spine_outer_arc.append((sx_out, sz_out))

        # Inner spine arc (from -Z to +Z)
        sz_in = (ch / 2.0 - ct) * math.cos(theta)
        sx_in = (spine_x + ct) - max(0.001, bulge - ct * 0.8) * math.sin(theta)
        spine_inner_arc.append((sx_in, sz_in))

    # Construct 2D closed polygon path for cover cross-section
    profile_pts = []
    
    # Outer top board (front lip to spine)
    profile_pts.append((front_x, ch / 2.0))
    profile_pts.append((hinge_x + 0.004, ch / 2.0))
    profile_pts.append((hinge_x, ch / 2.0 - 0.0015))  # Top hinge groove
    profile_pts.append((spine_x, ch / 2.0))
    
    # Outer spine arc
    for pt in spine_outer_arc[1:-1]:
        profile_pts.append(pt)
        
    # Outer bottom board (spine to front lip)
    profile_pts.append((spine_x, -ch / 2.0))
    profile_pts.append((hinge_x, -ch / 2.0 + 0.0015))  # Bottom hinge groove
    profile_pts.append((hinge_x + 0.004, -ch / 2.0))
    profile_pts.append((front_x, -ch / 2.0))

    # Inner bottom board cap and inner face (front to spine)
    profile_pts.append((front_x, -ch / 2.0 + ct))
    profile_pts.append((hinge_x + 0.004, -ch / 2.0 + ct))
    profile_pts.append((hinge_x, -ch / 2.0 + ct + 0.001))
    profile_pts.append((spine_x + ct, -ch / 2.0 + ct))

    # Inner spine arc (reversed: bottom to top)
    for pt in reversed(spine_inner_arc[1:-1]):
        profile_pts.append(pt)

    # Inner top board (spine to front) and top board front cap
    profile_pts.append((spine_x + ct, ch / 2.0 - ct))
    profile_pts.append((hinge_x, ch / 2.0 - ct - 0.001))
    profile_pts.append((hinge_x + 0.004, ch / 2.0 - ct))
    profile_pts.append((front_x, ch / 2.0 - ct))

    # Extrude Cover Profile along Y (-cd/2 to +cd/2)
    v_back = [bm.verts.new((px, -cd / 2.0, pz)) for px, pz in profile_pts]
    v_front = [bm.verts.new((px, cd / 2.0, pz)) for px, pz in profile_pts]

    n_prof = len(profile_pts)
    for i in range(n_prof):
        i_next = (i + 1) % n_prof
        bm.faces.new([v_back[i], v_front[i], v_front[i_next], v_back[i_next]])

    # End caps (-Y and +Y faces for cover boards and spine)
    bm.faces.new(reversed(v_back))
    bm.faces.new(v_front)

    # ---------------------------------------------------------
    # 2. Recessed Page Block (Text Block)
    # ---------------------------------------------------------
    # Recessed inside cover boards on front (+X), top (+Y), and bottom (-Y)
    px_min = spine_x + ct + 0.002
    px_max = front_x - margin
    py_min = -cd / 2.0 + margin
    py_max = cd / 2.0 - margin
    pz_min = -ch / 2.0 + ct + 0.0005
    pz_max = ch / 2.0 - ct - 0.0005

    sub_z = 10
    sub_y = 6

    p_grid = {}
    for iz in range(sub_z + 1):
        fz = iz / sub_z
        pz = pz_min + fz * (pz_max - pz_min)
        # Fore-edge concave curve (indented slightly towards spine at center)
        indent = 0.0035 * math.sin(fz * math.pi)

        for iy in range(sub_y + 1):
            fy = iy / sub_y
            py = py_min + fy * (py_max - py_min)

            v_b = bm.verts.new((px_min, py, pz))
            v_f = bm.verts.new((px_max - indent, py, pz))

            p_grid[(0, iy, iz)] = v_b
            p_grid[(1, iy, iz)] = v_f

    for iz in range(sub_z):
        for iy in range(sub_y):
            v00 = p_grid[(0, iy, iz)]
            v10 = p_grid[(1, iy, iz)]
            v11 = p_grid[(1, iy, iz + 1)]
            v01 = p_grid[(0, iy, iz + 1)]

            v00_y = p_grid[(0, iy + 1, iz)]
            v10_y = p_grid[(1, iy + 1, iz)]
            v11_y = p_grid[(1, iy + 1, iz + 1)]
            v01_y = p_grid[(0, iy + 1, iz + 1)]

            # Fore-edge (+X face)
            bm.faces.new([v10, v10_y, v11_y, v11])
            # Rear edge (-X face)
            bm.faces.new([v00, v01, v01_y, v00_y])

            # Top page edge (+Y face)
            if iy == sub_y - 1:
                bm.faces.new([v00_y, v10_y, v11_y, v01_y])
            # Bottom page edge (-Y face)
            if iy == 0:
                bm.faces.new([v00, v01, v11, v10])

    # Top (+Z) and Bottom (-Z) caps of page block
    for iy in range(sub_y):
        bm.faces.new([
            p_grid[(0, iy, sub_z)],
            p_grid[(1, iy, sub_z)],
            p_grid[(1, iy + 1, sub_z)],
            p_grid[(0, iy + 1, sub_z)]
        ])
        bm.faces.new([
            p_grid[(0, iy + 1, 0)],
            p_grid[(1, iy + 1, 0)],
            p_grid[(1, iy, 0)],
            p_grid[(0, iy, 0)]
        ])

    # ---------------------------------------------------------
    # 3. Raised Bands / Ribs on Spine
    # ---------------------------------------------------------
    if spine_ribs_count > 0:
        margin_y = cd * 0.16
        usable_d = cd - 2 * margin_y
        rib_w = 0.0045
        rib_h = 0.0022

        for r in range(spine_ribs_count):
            ry = -cd / 2.0 + margin_y + (r / max(1, spine_ribs_count - 1)) * usable_d

            s_back_v = []
            s_front_v = []
            r_back_v = []
            r_front_v = []

            for sx, sz in spine_outer_arc:
                nx = sx - spine_x
                nz = sz
                length = math.hypot(nx, nz)
                if length > 0.0001:
                    nx /= length
                    nz /= length

                rx = sx + nx * rib_h
                rz = sz + nz * rib_h

                s_back_v.append(bm.verts.new((sx, ry - rib_w / 2.0, sz)))
                s_front_v.append(bm.verts.new((sx, ry + rib_w / 2.0, sz)))
                r_back_v.append(bm.verts.new((rx, ry - rib_w / 2.0, rz)))
                r_front_v.append(bm.verts.new((rx, ry + rib_w / 2.0, rz)))

            rn = len(spine_outer_arc)
            for i in range(rn - 1):
                # Outer face (+radial)
                bm.faces.new([r_back_v[i], r_front_v[i], r_front_v[i + 1], r_back_v[i + 1]])
                # -Y end face
                bm.faces.new([s_back_v[i], r_back_v[i], r_back_v[i + 1], s_back_v[i + 1]])
                # +Y end face
                bm.faces.new([s_front_v[i], s_front_v[i + 1], r_front_v[i + 1], r_front_v[i]])

            # Top and bottom end caps of rib band
            bm.faces.new([s_back_v[0], s_front_v[0], r_front_v[0], r_back_v[0]])
            bm.faces.new([s_back_v[-1], r_back_v[-1], r_front_v[-1], s_front_v[-1]])

    # ---------------------------------------------------------
    # 4. Fabric Bookmark Ribbon
    # ---------------------------------------------------------
    if has_ribbon:
        r_start = Vector((px_max - 0.02, -cd / 2.0 + margin + 0.002, pz_max))
        r_width = 0.008
        r_segs = 16

        curve_pts = []
        for i in range(r_segs + 1):
            t = i / r_segs
            rx = r_start.x + 0.006 * math.sin(t * math.pi * 1.2)
            ry = r_start.y - 0.012 * math.sin(t * math.pi * 0.8) - 0.004 * t
            rz = r_start.z - (t ** 1.3) * (ch * 2.5 + 0.03)
            curve_pts.append(Vector((rx, ry, rz)))

        r_left_v = []
        r_right_v = []

        for i in range(r_segs + 1):
            pos = curve_pts[i]
            if i < r_segs:
                tangent = (curve_pts[i + 1] - curve_pts[i]).normalized()
            else:
                tangent = (curve_pts[i] - curve_pts[i - 1]).normalized()

            up_vec = Vector((0, -1, 0))
            binormal = tangent.cross(up_vec)
            if binormal.length < 0.001:
                binormal = Vector((1, 0, 0))
            else:
                binormal = binormal.normalized()

            v_l = bm.verts.new(pos - binormal * (r_width / 2.0))
            v_r = bm.verts.new(pos + binormal * (r_width / 2.0))
            r_left_v.append(v_l)
            r_right_v.append(v_r)

        for i in range(r_segs):
            bm.faces.new([r_left_v[i], r_right_v[i], r_right_v[i + 1], r_left_v[i + 1]])

    # Recalculate mesh normals for clean outward orientation
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return bm


# ---------------------------------------------------------
# Define Stack Configuration
# Layered pile of horizontal books with varying sizes & rotational offsets
# ---------------------------------------------------------
books_config = [
    # (width, depth, height, rot_z_deg, offset_x, offset_y, ribs, ribbon)
    {"w": 0.27, "d": 0.35, "h": 0.048, "rot":   4.0, "ox":  0.000, "oy":  0.000, "ribs": 5, "ribbon": False},
    {"w": 0.24, "d": 0.32, "h": 0.042, "rot": -14.0, "ox":  0.006, "oy": -0.008, "ribs": 4, "ribbon": False},
    {"w": 0.25, "d": 0.31, "h": 0.038, "rot":  18.0, "ox": -0.010, "oy":  0.012, "ribs": 4, "ribbon": True},
    {"w": 0.26, "d": 0.34, "h": 0.046, "rot": -32.0, "ox":  0.014, "oy": -0.004, "ribs": 5, "ribbon": False},
    {"w": 0.22, "d": 0.29, "h": 0.036, "rot":   8.0, "ox": -0.006, "oy": -0.010, "ribs": 4, "ribbon": False},
    {"w": 0.21, "d": 0.27, "h": 0.030, "rot": -12.0, "ox":  0.004, "oy":  0.006, "ribs": 3, "ribbon": False},
    {"w": 0.19, "d": 0.25, "h": 0.034, "rot":  22.0, "ox": -0.008, "oy": -0.002, "ribs": 4, "ribbon": True},
    {"w": 0.16, "d": 0.22, "h": 0.026, "rot":  -6.0, "ox":  0.002, "oy":  0.005, "ribs": 3, "ribbon": False},
]

collection = bpy.context.collection
book_objects = []

z_accum = 0.0

for idx, cfg in enumerate(books_config):
    mesh_name = f"BookMesh_{idx + 1}"
    obj_name = f"Book_{idx + 1}"

    bm = create_book_mesh(
        width=cfg["w"],
        depth=cfg["d"],
        height=cfg["h"],
        spine_ribs_count=cfg["ribs"],
        has_ribbon=cfg["ribbon"],
        seed=idx * 13 + 7
    )

    mesh = bpy.data.meshes.new(mesh_name)
    bm.to_mesh(mesh)
    bm.free()

    obj = bpy.data.objects.new(obj_name, mesh)
    collection.objects.link(obj)

    z_center = z_accum + cfg["h"] / 2.0
    z_accum += cfg["h"]

    obj.location = (cfg["ox"], cfg["oy"], z_center)
    obj.rotation_euler = (0.0, 0.0, math.radians(cfg["rot"]))

    book_objects.append(obj)

# ---------------------------------------------------------
# Join into single cohesive stack object
# ---------------------------------------------------------
bpy.ops.object.select_all(action='DESELECT')
for obj in book_objects:
    obj.select_set(True)

bpy.context.view_layer.objects.active = book_objects[0]
bpy.ops.object.join()

final_stack = bpy.context.view_layer.objects.active
final_stack.name = "Horizontal_Book_Stack"

# Center stack at origin (Z=0 at base)
min_z = min((final_stack.matrix_world @ v.co).z for v in final_stack.data.vertices)
final_stack.location.z -= min_z

# Smooth shading & Bevel modifier for realistic polished edges
for poly in final_stack.data.polygons:
    poly.use_smooth = True

bevel_mod = final_stack.modifiers.new(name="Bevel", type='BEVEL')
bevel_mod.width = 0.0012
bevel_mod.segments = 2
bevel_mod.limit_method = 'ANGLE'
bevel_mod.angle_limit = math.radians(35.0)

final_stack.select_set(True)
