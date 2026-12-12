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
# Book Generator Function
# ---------------------------------------------------------
def create_book_mesh(width, depth, height, cover_margin=0.006, cover_thick=0.0035, spine_ribs_count=4, has_ribbon=False, seed=0):
    """
    Generates a detailed 3D hardcover book in a BMesh object.
    width (X): width of cover from spine to fore-edge
    depth (Y): length along the spine
    height (Z): thickness of the book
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
    # 1. Outer & Inner 2D Profile for Cover & Spine (XZ Plane)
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
    # Top board outer (right to left)
    outer_pts.append((cw/2, ch/2))
    outer_pts.append((hinge_x + 0.004, ch/2))
    outer_pts.append((hinge_x, ch/2 - 0.0015))  # Hinge groove
    outer_pts.append((spine_x_base, ch/2))
    outer_pts.extend(spine_outer_arc[1:-1])
    # Bottom board outer (left to right)
    outer_pts.append((spine_x_base, -ch/2))
    outer_pts.append((hinge_x, -ch/2 + 0.0015))  # Hinge groove
    outer_pts.append((hinge_x + 0.004, -ch/2))
    outer_pts.append((cw/2, -ch/2))

    inner_pts = []
    # Fore-edge right caps and inner boards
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

    # Extrude 2D Profile along Y (-depth/2 to +depth/2)
    v_back = [bm.verts.new((px, -depth/2, pz)) for px, pz in profile_2d]
    v_front = [bm.verts.new((px, depth/2, pz)) for px, pz in profile_2d]

    n = len(profile_2d)
    for i in range(n):
        i_next = (i + 1) % n
        bm.faces.new([v_back[i], v_front[i], v_front[i_next], v_back[i_next]])

    bm.faces.new(v_back)
    bm.faces.new(list(reversed(v_front)))

    # ---------------------------------------------------------
    # 2. Raised Bands (Ribs) on Spine
    # ---------------------------------------------------------
    if spine_ribs_count > 0:
        margin_y = depth * 0.18
        usable_d = depth - 2 * margin_y
        rib_width = 0.004
        rib_height = 0.0022

        for r in range(spine_ribs_count):
            ry = -depth/2 + margin_y + (r / max(1, spine_ribs_count - 1)) * usable_d
            
            r_back = []
            r_front = []
            for sx, sz in spine_outer_arc:
                nx = sx - (-cw/2)
                nz = sz
                length = math.hypot(nx, nz)
                if length > 0:
                    nx /= length
                    nz /= length
                
                rx = sx + nx * rib_height
                rz = sz + nz * rib_height
                r_back.append(bm.verts.new((rx, ry - rib_width/2, rz)))
                r_front.append(bm.verts.new((rx, ry + rib_width/2, rz)))

            rn = len(spine_outer_arc)
            for i in range(rn - 1):
                bm.faces.new([r_back[i], r_front[i], r_front[i+1], r_back[i+1]])
            
            # End side quads for rib ends
            bm.faces.new([r_back[0], r_back[-1], r_front[-1], r_front[0]])

    # ---------------------------------------------------------
    # 3. Pages Block (Paper Texturing Simulation)
    # ---------------------------------------------------------
    pw_min = spine_x_base + ct + 0.002
    pw_max = cw/2 - cover_margin
    pd_min = -depth/2 + cover_margin
    pd_max = depth/2 - cover_margin
    ph_min = -ch/2 + ct
    ph_max = ch/2 - ct

    pages_z_sub = 14
    pages_y_sub = 4

    p_verts = {}
    for iz in range(pages_z_sub + 1):
        fz = iz / pages_z_sub
        pz = ph_min + fz * (ph_max - ph_min)
        # Fore-edge paper indentation (concave curve)
        indent = 0.004 * math.sin(fz * math.pi)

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

            # Fore-edge face (+X)
            bm.faces.new([v10, v10_y1, v11_y1, v11])

            # Top page edge (+Y)
            if iy == pages_y_sub - 1:
                bm.faces.new([v00_y1, v10_y1, v11_y1, v01_y1])
            # Bottom page edge (-Y)
            if iy == 0:
                bm.faces.new([v00, v01, v11, v10])

    # Top/Bottom caps of pages block
    for iy in range(pages_y_sub):
        bm.faces.new([p_verts[(0, iy, pages_z_sub)], p_verts[(1, iy, pages_z_sub)],
                      p_verts[(1, iy+1, pages_z_sub)], p_verts[(0, iy+1, pages_z_sub)]])
        bm.faces.new([p_verts[(0, iy+1, 0)], p_verts[(1, iy+1, 0)],
                      p_verts[(1, iy, 0)], p_verts[(0, iy, 0)]])

    # ---------------------------------------------------------
    # 4. Fabric Bookmark Ribbon (Drapes naturally down stack)
    # ---------------------------------------------------------
    if has_ribbon:
        r_width = 0.010
        r_thick = 0.0006
        r_segs = 24

        # Ribbon starts inside book near the front page edge
        x0 = pw_max * 0.2
        y0 = -depth / 2 + 0.02
        z0 = -ch / 2 + ct + 0.001

        bend_t = 0.20
        hang_length = height * 2.8 + 0.06

        pts = []
        for i in range(r_segs + 1):
            t = i / r_segs
            if t <= bend_t:
                # Inside pages extending to the edge
                u = t / bend_t
                px = x0 + u * 0.004
                py = y0 - u * (0.02 + 0.006)  # reaches just past front cover edge
                pz = z0
            else:
                # Bends downward over book edge and hangs down along front of stack
                u = (t - bend_t) / (1.0 - bend_t)
                px = (x0 + 0.004) + 0.012 * math.sin(u * math.pi * 1.1)
                py = (-depth / 2 - 0.006) + 0.004 * math.sin(u * math.pi * 1.5)
                pz = z0 - (u ** 1.1) * hang_length
            pts.append(Vector((px, py, pz)))

        r_v_top_l, r_v_top_r = [], []
        r_v_bot_l, r_v_bot_r = [], []

        ref_vec = Vector((0, -1, 0.2))

        for i in range(r_segs + 1):
            pos = pts[i]
            if i < r_segs:
                tangent = (pts[i+1] - pts[i]).normalized()
            else:
                tangent = (pts[i] - pts[i-1]).normalized()

            W = tangent.cross(ref_vec)
            if W.length < 0.05:
                W = Vector((1, 0, 0))
            else:
                W = W.normalized()

            N = W.cross(tangent).normalized()

            v_tl = bm.verts.new(pos - W * (r_width / 2) + N * (r_thick / 2))
            v_tr = bm.verts.new(pos + W * (r_width / 2) + N * (r_thick / 2))
            v_bl = bm.verts.new(pos - W * (r_width / 2) - N * (r_thick / 2))
            v_br = bm.verts.new(pos + W * (r_width / 2) - N * (r_thick / 2))

            r_v_top_l.append(v_tl)
            r_v_top_r.append(v_tr)
            r_v_bot_l.append(v_bl)
            r_v_bot_r.append(v_br)

        for i in range(r_segs):
            # Top face
            bm.faces.new([r_v_top_l[i], r_v_top_r[i], r_v_top_r[i+1], r_v_top_l[i+1]])
            # Bottom face
            bm.faces.new([r_v_bot_r[i], r_v_bot_l[i], r_v_bot_l[i+1], r_v_bot_r[i+1]])
            # Left side face
            bm.faces.new([r_v_bot_l[i], r_v_top_l[i], r_v_top_l[i+1], r_v_bot_l[i+1]])
            # Right side face
            bm.faces.new([r_v_top_r[i], r_v_bot_r[i], r_v_bot_r[i+1], r_v_top_r[i+1]])

        # End caps
        bm.faces.new([r_v_top_l[0], r_v_bot_l[0], r_v_bot_r[0], r_v_top_r[0]])
        bm.faces.new([r_v_top_l[-1], r_v_top_r[-1], r_v_bot_r[-1], r_v_bot_l[-1]])

    # Recalculate mesh normals
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return bm


# ---------------------------------------------------------
# Define Stack Configuration
# Layered pile of horizontal books with varying dimensions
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

# Collection to hold objects
collection = bpy.context.collection
book_objects = []

z_accum = 0.0

for idx, cfg in enumerate(books_config):
    mesh_name = f"BookMesh_{idx+1}"
    obj_name = f"Book_{idx+1}"

    # Build mesh in BMesh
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

    # Position object in stack
    z_center = z_accum + cfg["h"] / 2.0
    z_accum += cfg["h"]

    obj.location = (cfg["ox"], cfg["oy"], z_center)
    obj.rotation_euler = (0.0, 0.0, math.radians(cfg["rot"]))

    book_objects.append(obj)

# ---------------------------------------------------------
# Join into single cohesive pile object
# ---------------------------------------------------------
bpy.ops.object.select_all(action='DESELECT')
for obj in book_objects:
    obj.select_set(True)

bpy.context.view_layer.objects.active = book_objects[0]
bpy.ops.object.join()

final_stack = bpy.context.view_layer.objects.active
final_stack.name = "Horizontal_Book_Stack"

# Center the stack's base at the scene origin (Z=0)
final_stack.location = (0, 0, 0)

# Add smooth shading and Bevel modifier for realistic polished look
bpy.ops.object.mode_set(mode='OBJECT')
for poly in final_stack.data.polygons:
    poly.use_smooth = True

bevel_mod = final_stack.modifiers.new(name="Bevel", type='BEVEL')
bevel_mod.width = 0.0012
bevel_mod.segments = 2
bevel_mod.limit_method = 'ANGLE'
bevel_mod.angle_limit = math.radians(35.0)

# Ensure stack is active and selected
final_stack.select_set(True)
