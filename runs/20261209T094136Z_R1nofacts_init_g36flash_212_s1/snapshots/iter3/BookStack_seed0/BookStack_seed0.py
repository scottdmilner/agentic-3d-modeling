import bpy
import bmesh
import math
import random
from mathutils import Vector, Matrix, Euler

# ---------------------------------------------------------
# Clear default scene
# ---------------------------------------------------------
bpy.ops.wm.read_factory_settings(use_empty=True)

# ---------------------------------------------------------
# Book Generator Function (Manifold Geometry)
# ---------------------------------------------------------
def create_book_mesh(width, depth, height, cover_margin=0.006, cover_thick=0.0035, spine_ribs_count=4, seed=0):
    """
    Generates a detailed 3D hardcover book in a BMesh object with fully closed,
    watertight geometry for covers, spine, raised bands, and pages.
    """
    random.seed(seed)
    bm = bmesh.new()

    cw = width
    ch = height
    ct = cover_thick
    
    hinge_x = -cw/2 + 0.014
    spine_x_base = -cw/2 + 0.008
    bulge = 0.0055

    # ---------------------------------------------------------
    # 1. Outer & Inner Profile for Cover & Spine (XZ Plane)
    # ---------------------------------------------------------
    num_spine_pts = 9
    spine_outer_arc = []
    spine_inner_arc = []
    for i in range(num_spine_pts):
        t = i / (num_spine_pts - 1)
        theta = t * math.pi
        
        sz = (ch/2) * math.cos(theta)
        sx = spine_x_base - bulge * math.sin(theta)
        spine_outer_arc.append((sx, sz))

        sz_in = (ch/2 - ct) * math.cos(theta)
        sx_in = (spine_x_base + ct) - (bulge - ct*0.5) * math.sin(theta)
        spine_inner_arc.append((sx_in, sz_in))

    outer_pts = []
    outer_pts.append((cw/2, ch/2))
    outer_pts.append((hinge_x + 0.004, ch/2))
    outer_pts.append((hinge_x, ch/2 - 0.0015))  # Hinge groove
    outer_pts.append((spine_x_base, ch/2))
    outer_pts.extend(spine_outer_arc[1:-1])
    outer_pts.append((spine_x_base, -ch/2))
    outer_pts.append((hinge_x, -ch/2 + 0.0015))  # Hinge groove
    outer_pts.append((hinge_x + 0.004, -ch/2))
    outer_pts.append((cw/2, -ch/2))

    inner_pts = []
    inner_pts.append((cw/2, -ch/2 + ct))
    inner_pts.append((hinge_x + 0.004, -ch/2 + ct))
    inner_pts.append((hinge_x, -ch/2 + ct + 0.001))
    inner_pts.append((spine_x_base + ct, -ch/2 + ct))
    inner_pts.extend(reversed(spine_inner_arc[1:-1]))
    inner_pts.append((spine_x_base + ct, ch/2 - ct))
    inner_pts.append((hinge_x, ch/2 - ct - 0.001))
    inner_pts.append((hinge_x + 0.004, ch/2 - ct))
    inner_pts.append((cw/2, ch/2 - ct))

    profile_2d = outer_pts + list(reversed(inner_pts))

    # Extrude 2D Cover Profile along Y (-depth/2 to +depth/2)
    v_back = [bm.verts.new((px, -depth/2, pz)) for px, pz in profile_2d]
    v_front = [bm.verts.new((px, depth/2, pz)) for px, pz in profile_2d]

    n_prof = len(profile_2d)
    for i in range(n_prof):
        i_next = (i + 1) % n_prof
        bm.faces.new([v_back[i], v_front[i], v_front[i_next], v_back[i_next]])

    bm.faces.new(v_back)
    bm.faces.new(list(reversed(v_front)))

    # ---------------------------------------------------------
    # 2. Raised Bands (Spine Ribs) - Watertight Solid Prisms
    # ---------------------------------------------------------
    if spine_ribs_count > 0:
        margin_y = depth * 0.18
        usable_d = depth - 2 * margin_y
        rib_width = 0.004
        rib_height = 0.0022

        for r in range(spine_ribs_count):
            ry = -depth/2 + margin_y + (r / max(1, spine_ribs_count - 1)) * usable_d
            y_back = ry - rib_width / 2.0
            y_front = ry + rib_width / 2.0

            B_back, B_front = [], []
            T_back, T_front = [], []

            for sx, sz in spine_outer_arc:
                nx = sx - (-cw/2)
                nz = sz
                length = math.hypot(nx, nz)
                if length > 0:
                    nx /= length
                    nz /= length
                else:
                    nx, nz = 1.0, 0.0

                rx = sx + nx * rib_height
                rz = sz + nz * rib_height

                B_back.append(bm.verts.new((sx, y_back, sz)))
                B_front.append(bm.verts.new((sx, y_front, sz)))
                T_back.append(bm.verts.new((rx, y_back, rz)))
                T_front.append(bm.verts.new((rx, y_front, rz)))

            rn = len(spine_outer_arc)
            for i in range(rn - 1):
                # Outer curved face
                bm.faces.new([T_back[i], T_front[i], T_front[i+1], T_back[i+1]])
                # Back side face (-Y)
                bm.faces.new([B_back[i], T_back[i], T_back[i+1], B_back[i+1]])
                # Front side face (+Y)
                bm.faces.new([B_front[i], B_front[i+1], T_front[i+1], T_front[i]])
                # Inner base face against spine cover
                bm.faces.new([B_back[i], B_back[i+1], B_front[i+1], B_front[i]])

            # End caps for rib loop ends
            bm.faces.new([B_back[0], T_back[0], T_front[0], B_front[0]])
            bm.faces.new([B_back[-1], B_front[-1], T_front[-1], T_back[-1]])

    # ---------------------------------------------------------
    # 3. Pages Block - Closed Manifold Solid Volume
    # ---------------------------------------------------------
    pw_min = spine_x_base + ct + 0.002
    pw_max = cw/2 - cover_margin
    pd_min = -depth/2 + cover_margin
    pd_max = depth/2 - cover_margin
    ph_min = -ch/2 + ct
    ph_max = ch/2 - ct

    pages_z_sub = 12
    pages_y_sub = 4

    p_verts = {}
    for iz in range(pages_z_sub + 1):
        fz = iz / pages_z_sub
        pz = ph_min + fz * (ph_max - ph_min)
        indent = 0.0035 * math.sin(fz * math.pi)

        for iy in range(pages_y_sub + 1):
            fy = iy / pages_y_sub
            py = pd_min + fy * (pd_max - pd_min)

            x_back = pw_min
            x_front = pw_max - indent

            p_verts[(0, iy, iz)] = bm.verts.new((x_back, py, pz))
            p_verts[(1, iy, iz)] = bm.verts.new((x_front, py, pz))

    for iz in range(pages_z_sub):
        for iy in range(pages_y_sub):
            v00 = p_verts[(0, iy, iz)]
            v10 = p_verts[(1, iy, iz)]
            v11 = p_verts[(1, iy, iz+1)]
            v01 = p_verts[(0, iy, iz+1)]

            v00_y1 = p_verts[(0, iy+1, iz)]
            v10_y1 = p_verts[(1, iy+1, iz)]
            v11_y1 = p_verts[(1, iy+1, iz+1)]
            v01_y1 = p_verts[(0, iy+1, iz+1)]

            # Fore-edge (+X)
            bm.faces.new([v10, v10_y1, v11_y1, v11])
            # Spine side inner face (-X)
            bm.faces.new([v00, v01, v01_y1, v00_y1])

            # Top page edge (+Y)
            if iy == pages_y_sub - 1:
                bm.faces.new([v00_y1, v10_y1, v11_y1, v01_y1])
            # Bottom page edge (-Y)
            if iy == 0:
                bm.faces.new([v00, v01, v11, v10])

    # Top (+Z) and Bottom (-Z) caps
    for iy in range(pages_y_sub):
        bm.faces.new([p_verts[(0, iy, pages_z_sub)], p_verts[(1, iy, pages_z_sub)],
                      p_verts[(1, iy+1, pages_z_sub)], p_verts[(0, iy+1, pages_z_sub)]])
        bm.faces.new([p_verts[(0, iy+1, 0)], p_verts[(1, iy+1, 0)],
                      p_verts[(1, iy, 0)], p_verts[(0, iy, 0)]])

    # Clean up and recalculate normals
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=0.0001)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return bm


# ---------------------------------------------------------
# Bookmark Ribbon Generator (Exterior Drapery, No Collision)
# ---------------------------------------------------------
def create_ribbon_object(book_obj, book_idx, lower_book_objs, cfg, seed=42):
    """
    Generates a 3D cloth ribbon object that emerges cleanly from the book's pages,
    clears all lower books in the stack, and drapes naturally down the exterior.
    """
    bm = bmesh.new()
    random.seed(seed + book_idx * 17)

    M = book_obj.matrix_world
    w, d, h = cfg["w"], cfg["d"], cfg["h"]

    # Start point inside page block near front edge
    start_local = Vector((w * 0.12, -d / 2.0 + 0.008, 0.0))
    dir_local = Vector((0.0, -1.0, 0.0))

    P_start = M @ start_local
    V_out = (M.to_3x3() @ dir_local).normalized()

    # Calculate clearance past all lower books in the direction of V_out
    max_proj = 0.0
    for lb in lower_book_objs:
        lb_m = lb.matrix_world
        lb_w = lb.dimensions.x
        lb_d = lb.dimensions.y
        lb_h = lb.dimensions.z
        
        # Check world coordinates of corners
        for sx in (-0.5, 0.5):
            for sy in (-0.5, 0.5):
                for sz in (-0.5, 0.5):
                    corner_local = Vector((sx * lb_w, sy * lb_d, sz * lb_h))
                    corner_world = lb_m @ corner_local
                    proj = (corner_world - P_start).dot(V_out)
                    if proj > max_proj:
                        max_proj = proj

    clearance_dist = max(max_proj + 0.035, 0.05)
    V_side = Vector((-V_out.y, V_out.x, 0.0)).normalized()

    n_pts = 28
    path_pts = []
    target_z = 0.006  # Just above bottom surface

    for i in range(n_pts):
        t = i / (n_pts - 1)

        # Distance outward along V_out to clear lower books
        if t <= 0.25:
            s = t / 0.25
            dist = s * clearance_dist * 0.75
        elif t <= 0.75:
            s = (t - 0.25) / 0.5
            dist = clearance_dist * (0.75 + 0.30 * (3 * s**2 - 2 * s**3))
        else:
            s = (t - 0.75) / 0.25
            dist = clearance_dist * 1.05 + s * 0.035

        # Z drop evolution
        if t <= 0.25:
            s = t / 0.25
            z = P_start.z - s * 0.015
        elif t <= 0.75:
            s = (t - 0.25) / 0.5
            z = (P_start.z - 0.015) - (s**1.35) * (P_start.z - 0.015 - (target_z + 0.012))
        else:
            s = (t - 0.75) / 0.25
            z = (target_z + 0.012) - (1.0 - (1.0 - s)**2) * 0.008

        # Gentle lateral sway in ribbon path
        sway = 0.016 * math.sin(t * math.pi * 1.3)

        pos = P_start + V_out * dist + V_side * sway
        pos.z = max(z, target_z)
        path_pts.append(pos)

    # Construct solid ribbon 3D strip along path
    rw = 0.012   # ribbon width
    rt = 0.0008  # ribbon thickness

    tangents = []
    for i in range(n_pts):
        if i == 0:
            tan = (path_pts[1] - path_pts[0]).normalized()
        elif i == n_pts - 1:
            tan = (path_pts[-1] - path_pts[-2]).normalized()
        else:
            tan = (path_pts[i+1] - path_pts[i-1]).normalized()
        tangents.append(tan)

    # Initial binormal parallel to book cover X axis
    B_0 = (M.to_3x3() @ Vector((1, 0, 0))).normalized()
    B_0 = (B_0 - tangents[0] * B_0.dot(tangents[0])).normalized()

    binormals = [B_0]
    for i in range(1, n_pts):
        prev_b = binormals[-1]
        tan = tangents[i]
        b_next = (prev_b - tan * prev_b.dot(tan)).normalized()
        binormals.append(b_next)

    normals = [binormals[i].cross(tangents[i]).normalized() for i in range(n_pts)]

    v_top_l, v_top_r = [], []
    v_bot_l, v_bot_r = [], []

    for i in range(n_pts):
        p = path_pts[i]
        b = binormals[i]
        n = normals[i]

        vl1 = bm.verts.new(p - b * (rw / 2.0) + n * (rt / 2.0))
        vr1 = bm.verts.new(p + b * (rw / 2.0) + n * (rt / 2.0))
        vl0 = bm.verts.new(p - b * (rw / 2.0) - n * (rt / 2.0))
        vr0 = bm.verts.new(p + b * (rw / 2.0) - n * (rt / 2.0))

        v_top_l.append(vl1)
        v_top_r.append(vr1)
        v_bot_l.append(vl0)
        v_bot_r.append(vr0)

    for i in range(n_pts - 1):
        # Top face
        bm.faces.new([v_top_l[i], v_top_r[i], v_top_r[i+1], v_top_l[i+1]])
        # Bottom face
        bm.faces.new([v_bot_l[i+1], v_bot_r[i+1], v_bot_r[i], v_bot_l[i]])
        # Left edge
        bm.faces.new([v_bot_l[i], v_top_l[i], v_top_l[i+1], v_bot_l[i+1]])
        # Right edge
        bm.faces.new([v_top_r[i], v_bot_r[i], v_bot_r[i+1], v_top_r[i+1]])

    # Caps
    bm.faces.new([v_top_l[0], v_bot_l[0], v_bot_r[0], v_top_r[0]])
    bm.faces.new([v_top_l[-1], v_top_r[-1], v_bot_r[-1], v_bot_l[-1]])

    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=0.0001)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)

    mesh = bpy.data.meshes.new(f"RibbonMesh_{book_idx}")
    bm.to_mesh(mesh)
    bm.free()

    ribbon_obj = bpy.data.objects.new(f"Ribbon_{book_idx}", mesh)
    bpy.context.collection.objects.link(ribbon_obj)
    return ribbon_obj


# ---------------------------------------------------------
# Define Stack Configuration
# Layered horizontal pile with varying proportions & rotation
# ---------------------------------------------------------
books_config = [
    # (width, depth, height, rot_z_deg, offset_x, offset_y, ribs, ribbon)
    {"w": 0.27, "d": 0.35, "h": 0.050, "rot": 4.0,   "ox":  0.000, "oy":  0.000, "ribs": 5, "ribbon": False},
    {"w": 0.24, "d": 0.32, "h": 0.042, "rot": -14.0, "ox":  0.006, "oy": -0.008, "ribs": 4, "ribbon": False},
    {"w": 0.25, "d": 0.31, "h": 0.038, "rot": 18.0,  "ox": -0.010, "oy":  0.012, "ribs": 4, "ribbon": True},
    {"w": 0.26, "d": 0.34, "h": 0.046, "rot": -32.0, "ox":  0.014, "oy": -0.004, "ribs": 5, "ribbon": False},
    {"w": 0.22, "d": 0.29, "h": 0.036, "rot": 8.0,   "ox": -0.006, "oy": -0.010, "ribs": 4, "ribbon": False},
    {"w": 0.21, "d": 0.27, "h": 0.030, "rot": -12.0, "ox":  0.004, "oy":  0.006, "ribs": 3, "ribbon": False},
    {"w": 0.19, "d": 0.25, "h": 0.034, "rot": 22.0,  "ox": -0.008, "oy": -0.002, "ribs": 4, "ribbon": True},
    {"w": 0.16, "d": 0.22, "h": 0.026, "rot": -6.0,  "ox":  0.002, "oy":  0.005, "ribs": 3, "ribbon": False},
]

collection = bpy.context.collection
book_objects = []
all_mesh_objects = []

z_accum = 0.0

# 1. Instantiate Books
for idx, cfg in enumerate(books_config):
    mesh_name = f"BookMesh_{idx+1}"
    obj_name = f"Book_{idx+1}"

    bm = create_book_mesh(
        width=cfg["w"],
        depth=cfg["d"],
        height=cfg["h"],
        spine_ribs_count=cfg["ribs"],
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
    all_mesh_objects.append(obj)

# Update view layer to compute world transform matrices
bpy.context.view_layer.update()

# 2. Instantiate Bookmark Ribbons (using computed world transforms)
for idx, cfg in enumerate(books_config):
    if cfg["ribbon"]:
        book_obj = book_objects[idx]
        lower_books = book_objects[:idx]
        ribbon_obj = create_ribbon_object(book_obj, idx + 1, lower_books, cfg)
        all_mesh_objects.append(ribbon_obj)

# Update view layer again
bpy.context.view_layer.update()

# ---------------------------------------------------------
# Join into single cohesive pile object
# ---------------------------------------------------------
bpy.ops.object.select_all(action='DESELECT')
for obj in all_mesh_objects:
    obj.select_set(True)

bpy.context.view_layer.objects.active = all_mesh_objects[0]
bpy.ops.object.join()

final_stack = bpy.context.view_layer.objects.active
final_stack.name = "Horizontal_Book_Stack"

# Center base of stack at Z=0
min_z = min(v.co.z for v in final_stack.data.vertices)
for v in final_stack.data.vertices:
    v.co.z -= min_z

# Add smooth shading and Bevel modifier for realistic finish
bpy.ops.object.mode_set(mode='OBJECT')
for poly in final_stack.data.polygons:
    poly.use_smooth = True

bevel_mod = final_stack.modifiers.new(name="Bevel", type='BEVEL')
bevel_mod.width = 0.0012
bevel_mod.segments = 2
bevel_mod.limit_method = 'ANGLE'
bevel_mod.angle_limit = math.radians(35.0)

final_stack.select_set(True)
