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
# Parametric Hardcover Book Generator
# ---------------------------------------------------------
def create_book_mesh(width, depth, height, cover_margin=0.006, cover_thick=0.0035, spine_ribs_count=4, has_ribbon=False, ribbon_length=0.05, seed=0):
    """
    Generates a detailed 3D hardcover book in a BMesh object.
    width (X): width from spine to fore-edge
    depth (Y): length along the spine (head to tail)
    height (Z): thickness of the book
    """
    random.seed(seed)
    bm = bmesh.new()

    hw = width / 2.0
    hd = depth / 2.0
    hh = height / 2.0
    ct = cover_thick
    cm = cover_margin

    spine_x_base = -hw + 0.006
    bulge = 0.005

    # Helper function to create rectangular boxes (cover boards)
    def add_box(x0, x1, y0, y1, z0, z1):
        v = [
            bm.verts.new((x0, y0, z0)), bm.verts.new((x1, y0, z0)),
            bm.verts.new((x1, y1, z0)), bm.verts.new((x0, y1, z0)),
            bm.verts.new((x0, y0, z1)), bm.verts.new((x1, y0, z1)),
            bm.verts.new((x1, y1, z1)), bm.verts.new((x0, y1, z1))
        ]
        bm.faces.new([v[0], v[3], v[2], v[1]])  # bottom (-Z)
        bm.faces.new([v[4], v[5], v[6], v[7]])  # top (+Z)
        bm.faces.new([v[0], v[1], v[5], v[4]])  # front (-Y)
        bm.faces.new([v[1], v[2], v[6], v[5]])  # right (+X)
        bm.faces.new([v[2], v[3], v[7], v[6]])  # back (+Y)
        bm.faces.new([v[3], v[0], v[4], v[7]])  # left (-X)
        return v

    # ---------------------------------------------------------
    # 1. Top & Bottom Overhanging Cover Boards
    # ---------------------------------------------------------
    # Boards extend to the outer dimensions, creating clear overhangs relative to page block
    add_box(spine_x_base, hw, -hd, hd, hh - ct, hh)     # Top cover board
    add_box(spine_x_base, hw, -hd, hd, -hh, -hh + ct)   # Bottom cover board

    # ---------------------------------------------------------
    # 2. Curved Spine Shell
    # ---------------------------------------------------------
    num_spine_pts = 9
    spine_outer_pts = []
    spine_inner_pts = []

    for i in range(num_spine_pts):
        t = i / (num_spine_pts - 1)
        theta = t * math.pi
        sz = hh * math.cos(theta)
        sx = spine_x_base - bulge * math.sin(theta)
        spine_outer_pts.append((sx, sz))

        sz_in = (hh - ct) * math.cos(theta)
        sx_in = (spine_x_base + ct) - (bulge - ct * 0.6) * math.sin(theta)
        spine_inner_pts.append((sx_in, sz_in))

    v_spine_back = [bm.verts.new((sx, -hd, sz)) for sx, sz in spine_outer_pts]
    v_spine_front = [bm.verts.new((sx, hd, sz)) for sx, sz in spine_outer_pts]

    for i in range(num_spine_pts - 1):
        bm.faces.new([v_spine_back[i], v_spine_front[i], v_spine_front[i+1], v_spine_back[i+1]])

    v_spine_in_back = [bm.verts.new((sx, -hd, sz)) for sx, sz in spine_inner_pts]
    v_spine_in_front = [bm.verts.new((sx, hd, sz)) for sx, sz in spine_inner_pts]

    for i in range(num_spine_pts - 1):
        bm.faces.new([v_spine_back[i], v_spine_back[i+1], v_spine_in_back[i+1], v_spine_in_back[i]])
        bm.faces.new([v_spine_front[i], v_spine_in_front[i], v_spine_in_front[i+1], v_spine_front[i+1]])

    # ---------------------------------------------------------
    # 3. Raised Bands / Ribs on Spine
    # ---------------------------------------------------------
    if spine_ribs_count > 0:
        margin_y = depth * 0.15
        usable_d = depth - 2 * margin_y
        rib_width = 0.0035
        rib_h = 0.002

        for r in range(spine_ribs_count):
            ry = -hd + margin_y + (r / max(1, spine_ribs_count - 1)) * usable_d

            r_b, r_f = [], []
            for sx, sz in spine_outer_pts:
                nx = sx - spine_x_base
                nz = sz
                l = math.hypot(nx, nz)
                if l > 0:
                    nx /= l
                    nz /= l
                rx = sx + nx * rib_h
                rz = sz + nz * rib_h
                r_b.append(bm.verts.new((rx, ry - rib_width/2, rz)))
                r_f.append(bm.verts.new((rx, ry + rib_width/2, rz)))

            rn = len(spine_outer_pts)
            for i in range(rn - 1):
                bm.faces.new([r_b[i], r_f[i], r_f[i+1], r_b[i+1]])
            bm.faces.new([r_b[0], r_b[-1], r_f[-1], r_f[0]])

    # ---------------------------------------------------------
    # 4. Inset Page Block (Concave Fore-edge & Distinct Head/Tail)
    # ---------------------------------------------------------
    pw_min = spine_x_base + ct + 0.002
    pw_max = hw - cm
    pd_min = -hd + cm
    pd_max = hd - cm
    ph_min = -hh + ct
    ph_max = hh - ct

    pages_z_sub = 12
    pages_y_sub = 4

    p_verts = {}
    for iz in range(pages_z_sub + 1):
        fz = iz / pages_z_sub
        pz = ph_min + fz * (ph_max - ph_min)
        # Fore-edge paper indentation (concave arc along Z)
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

            # Top page edge (+Y, head)
            if iy == pages_y_sub - 1:
                bm.faces.new([v00_y1, v10_y1, v11_y1, v01_y1])
            # Bottom page edge (-Y, tail)
            if iy == 0:
                bm.faces.new([v00, v01, v11, v10])

    # Top & Bottom caps of page block
    for iy in range(pages_y_sub):
        bm.faces.new([p_verts[(0, iy, pages_z_sub)], p_verts[(1, iy, pages_z_sub)],
                      p_verts[(1, iy+1, pages_z_sub)], p_verts[(0, iy+1, pages_z_sub)]])
        bm.faces.new([p_verts[(0, iy+1, 0)], p_verts[(1, iy+1, 0)],
                      p_verts[(1, iy, 0)], p_verts[(0, iy, 0)]])

    # ---------------------------------------------------------
    # 5. Fabric Bookmark Ribbon (Controlled Length Above Ground)
    # ---------------------------------------------------------
    if has_ribbon:
        r_w = 0.009
        r_t = 0.0006
        r_segs = 16

        x0 = pw_max * 0.25
        y0 = pd_min + 0.035
        z0 = ph_max - 0.001

        # Restrict ribbon drop to stay well within upper stack bounds
        dangle_len = min(ribbon_length, height * 1.5)

        pts = []
        bend_t = 0.35
        for i in range(r_segs + 1):
            t = i / r_segs
            if t <= bend_t:
                u = t / bend_t
                px = x0 + u * (pw_max - x0 + 0.006)
                py = y0 - u * 0.005
                pz = z0
            else:
                u = (t - bend_t) / (1.0 - bend_t)
                px = (pw_max + 0.006) + 0.005 * math.sin(u * math.pi)
                py = y0 - 0.005 + 0.003 * math.cos(u * math.pi)
                pz = z0 - (u ** 1.1) * dangle_len
            pts.append(Vector((px, py, pz)))

        r_v_top_l, r_v_top_r = [], []
        r_v_bot_l, r_v_bot_r = [], []
        ref_vec = Vector((0, 1, 0))

        for i in range(r_segs + 1):
            pos = pts[i]
            tangent = (pts[i+1] - pts[i]).normalized() if i < r_segs else (pts[i] - pts[i-1]).normalized()
            W = tangent.cross(ref_vec)
            W = Vector((0, 1, 0)) if W.length < 0.01 else W.normalized()
            N = W.cross(tangent).normalized()

            v_tl = bm.verts.new(pos - W * (r_w / 2) + N * (r_t / 2))
            v_tr = bm.verts.new(pos + W * (r_w / 2) + N * (r_t / 2))
            v_bl = bm.verts.new(pos - W * (r_w / 2) - N * (r_t / 2))
            v_br = bm.verts.new(pos + W * (r_w / 2) - N * (r_t / 2))

            r_v_top_l.append(v_tl)
            r_v_top_r.append(v_tr)
            r_v_bot_l.append(v_bl)
            r_v_bot_r.append(v_br)

        for i in range(r_segs):
            bm.faces.new([r_v_top_l[i], r_v_top_r[i], r_v_top_r[i+1], r_v_top_l[i+1]])
            bm.faces.new([r_v_bot_r[i], r_v_bot_l[i], r_v_bot_l[i+1], r_v_bot_r[i+1]])
            bm.faces.new([r_v_bot_l[i], r_v_top_l[i], r_v_top_l[i+1], r_v_bot_l[i+1]])
            bm.faces.new([r_v_top_r[i], r_v_bot_r[i], r_v_bot_r[i+1], r_v_top_r[i+1]])

        bm.faces.new([r_v_top_l[0], r_v_bot_l[0], r_v_bot_r[0], r_v_top_r[0]])
        bm.faces.new([r_v_top_l[-1], r_v_top_r[-1], r_v_bot_r[-1], r_v_bot_l[-1]])

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return bm


# ---------------------------------------------------------
# Stack Configuration
# ---------------------------------------------------------
books_config = [
    # (w, d, h, rot_z_deg, ox, oy, ribs, ribbon, ribbon_len)
    {"w": 0.27, "d": 0.35, "h": 0.050, "rot":   4.0, "ox":  0.000, "oy":  0.000, "ribs": 5, "ribbon": False, "r_len": 0.0},
    {"w": 0.24, "d": 0.32, "h": 0.042, "rot": -14.0, "ox":  0.006, "oy": -0.008, "ribs": 4, "ribbon": False, "r_len": 0.0},
    {"w": 0.25, "d": 0.31, "h": 0.038, "rot":  18.0, "ox": -0.010, "oy":  0.012, "ribs": 4, "ribbon": True,  "r_len": 0.045},
    {"w": 0.26, "d": 0.34, "h": 0.046, "rot": -32.0, "ox":  0.014, "oy": -0.004, "ribs": 5, "ribbon": False, "r_len": 0.0},
    {"w": 0.22, "d": 0.29, "h": 0.036, "rot":   8.0, "ox": -0.006, "oy": -0.010, "ribs": 4, "ribbon": False, "r_len": 0.0},
    {"w": 0.21, "d": 0.27, "h": 0.030, "rot": -12.0, "ox":  0.004, "oy":  0.006, "ribs": 3, "ribbon": False, "r_len": 0.0},
    {"w": 0.19, "d": 0.25, "h": 0.034, "rot":  22.0, "ox": -0.008, "oy": -0.002, "ribs": 4, "ribbon": True,  "r_len": 0.055},
    {"w": 0.16, "d": 0.22, "h": 0.026, "rot":  -6.0, "ox":  0.002, "oy":  0.005, "ribs": 3, "ribbon": False, "r_len": 0.0},
]

collection = bpy.context.collection
book_objects = []
z_accum = 0.0

for idx, cfg in enumerate(books_config):
    mesh_name = f"BookMesh_{idx+1}"
    obj_name = f"Book_{idx+1}"

    bm = create_book_mesh(
        width=cfg["w"],
        depth=cfg["d"],
        height=cfg["h"],
        spine_ribs_count=cfg["ribs"],
        has_ribbon=cfg["ribbon"],
        ribbon_length=cfg["r_len"],
        seed=idx * 17 + 5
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

# Smooth shading and crisp edge bevel modifier
bpy.ops.object.mode_set(mode='OBJECT')
for poly in final_stack.data.polygons:
    poly.use_smooth = True

bevel_mod = final_stack.modifiers.new(name="Bevel", type='BEVEL')
bevel_mod.width = 0.0010
bevel_mod.segments = 2
bevel_mod.limit_method = 'ANGLE'
bevel_mod.angle_limit = math.radians(35.0)

final_stack.select_set(True)