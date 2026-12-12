import math
import bmesh
import bpy
from mathutils import Matrix, Quaternion, Vector

# ----------------------------------------------------
# 1. SCENE CLEANUP & INITIALIZATION
# ----------------------------------------------------
if bpy.context.object and bpy.context.object.mode != "OBJECT":
    bpy.ops.object.mode_set(mode="OBJECT")

bpy.ops.object.select_all(action="SELECT")
bpy.ops.object.delete(use_global=False)

for mesh in list(bpy.data.meshes):
    bpy.data.meshes.remove(mesh)
for mat in list(bpy.data.materials):
    bpy.data.materials.remove(mat)

bpy.context.scene.cursor.location = (0, 0, 0)

# ----------------------------------------------------
# 2. MATERIAL CREATION
# ----------------------------------------------------
def create_book_materials():
    materials = []

    # Rich cover color palette
    cover_colors = [
        (0.14, 0.03, 0.04, 1.0),  # Deep Burgundy / Crimson
        (0.03, 0.07, 0.16, 1.0),  # Midnight Blue
        (0.04, 0.11, 0.06, 1.0),  # Forest Green
        (0.22, 0.10, 0.04, 1.0),  # Saddle Brown Leather
        (0.09, 0.05, 0.12, 1.0),  # Imperial Plum
        (0.18, 0.14, 0.10, 1.0),  # Dark Espresso
    ]

    for i, col in enumerate(cover_colors):
        mat = bpy.data.materials.new(name=f"Mat_Cover_{i}")
        mat.use_nodes = True
        bsdf = mat.node_tree.nodes.get("Principled BSDF")
        if bsdf:
            bsdf.inputs["Base Color"].default_value = col
            bsdf.inputs["Roughness"].default_value = 0.38
        materials.append(mat)

    # Pages material (index 6)
    mat_pages = bpy.data.materials.new(name="Mat_Pages")
    mat_pages.use_nodes = True
    bsdf = mat_pages.node_tree.nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs["Base Color"].default_value = (0.91, 0.87, 0.80, 1.0)
        bsdf.inputs["Roughness"].default_value = 0.85
    materials.append(mat_pages)

    # Gold / Brass Metal Accents (index 7)
    mat_gold = bpy.data.materials.new(name="Mat_Gold_Accent")
    mat_gold.use_nodes = True
    bsdf = mat_gold.node_tree.nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs["Base Color"].default_value = (0.85, 0.65, 0.22, 1.0)
        bsdf.inputs["Metallic"].default_value = 0.88
        bsdf.inputs["Roughness"].default_value = 0.25
    materials.append(mat_gold)

    # Crimson Satin Ribbon (index 8)
    mat_ribbon = bpy.data.materials.new(name="Mat_Ribbon")
    mat_ribbon.use_nodes = True
    bsdf = mat_ribbon.node_tree.nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs["Base Color"].default_value = (0.60, 0.03, 0.05, 1.0)
        bsdf.inputs["Roughness"].default_value = 0.25
    materials.append(mat_ribbon)

    # Dark Elastic Strap (index 9)
    mat_strap = bpy.data.materials.new(name="Mat_Strap")
    mat_strap.use_nodes = True
    bsdf = mat_strap.node_tree.nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs["Base Color"].default_value = (0.05, 0.05, 0.05, 1.0)
        bsdf.inputs["Roughness"].default_value = 0.6
    materials.append(mat_strap)

    return materials


materials_list = create_book_materials()

# ----------------------------------------------------
# 3. PROCEDURAL BOOK MESH GENERATOR
# ----------------------------------------------------
def build_book_bmesh(config, mat_map):
    w = config["width"]
    d = config["depth"]
    h = config["height"]
    cover_overhang = config.get("cover_overhang", 0.006)
    cover_thick = config.get("cover_thick", 0.0035)
    spine_ribs_count = config.get("spine_ribs", 0)
    has_corner_guards = config.get("corner_guards", False)
    has_ribbon = config.get("has_ribbon", False)
    ribbon_params = config.get("ribbon_params", None)
    has_strap = config.get("has_strap", False)

    cover_mat_idx = mat_map["cover"]
    pages_mat_idx = mat_map["pages"]
    accent_mat_idx = mat_map["accent"]
    ribbon_mat_idx = mat_map["ribbon"]
    strap_mat_idx = mat_map["strap"]

    bm = bmesh.new()

    x_spine = -w / 2.0
    x_front = w / 2.0
    y_back = -d / 2.0
    y_front = d / 2.0

    # 1. PAGE BLOCK
    px_min = x_spine + cover_thick * 2.2
    px_max = x_front - cover_overhang
    py_min = y_back + cover_overhang
    py_max = y_front - cover_overhang
    pz_min = cover_thick
    pz_max = h - cover_thick

    concave = 0.004

    v0 = bm.verts.new((px_min, py_min, pz_min))
    v1 = bm.verts.new((px_max, py_min, pz_min))
    v2 = bm.verts.new((px_max, py_max, pz_min))
    v3 = bm.verts.new((px_min, py_max, pz_min))

    v4 = bm.verts.new((px_min, py_min, pz_max))
    v5 = bm.verts.new((px_max, py_min, pz_max))
    v6 = bm.verts.new((px_max, py_max, pz_max))
    v7 = bm.verts.new((px_min, py_max, pz_max))

    f_bot = bm.faces.new((v0, v3, v2, v1))
    f_top = bm.faces.new((v4, v5, v6, v7))
    f_back = bm.faces.new((v0, v4, v7, v3))
    f_front = bm.faces.new((v1, v2, v6, v5))
    f_left = bm.faces.new((v0, v1, v5, v4))
    f_right = bm.faces.new((v3, v7, v6, v2))

    for f in (f_bot, f_top, f_back, f_front, f_left, f_right):
        f.material_index = pages_mat_idx
        f.smooth = False

    # Horizontal page line ridges & concave front curve
    vert_edges = [
        e for e in bm.edges
        if abs(e.verts[0].co.z - e.verts[1].co.z) > (h * 0.5)
        and e not in f_back.edges
    ]

    if vert_edges:
        sub_cuts = max(4, int(h * 160))
        res = bmesh.ops.subdivide_edges(bm, edges=vert_edges, cuts=sub_cuts, use_grid_fill=False)
        for elem in res["geom"]:
            if isinstance(elem, bmesh.types.BMVert):
                if abs(elem.co.x - px_max) < 0.002:
                    fac = 1.0 - (2.0 * (elem.co.z - pz_min) / (pz_max - pz_min) - 1.0) ** 2
                    elem.co.x -= concave * max(0.0, fac)

    # 2. TOP & BOTTOM COVERS
    def build_cover(z_start, thick, is_top=True):
        cx_min = x_spine
        cx_max = px_max + cover_overhang
        cy_min = py_min - cover_overhang
        cy_max = py_max + cover_overhang
        z_end = z_start + thick if is_top else z_start - thick

        corner_r = 0.008
        prof = [
            (cx_min, cy_min),
            (cx_max - corner_r, cy_min),
            (cx_max, cy_min + corner_r),
            (cx_max, cy_max - corner_r),
            (cx_max - corner_r, cy_max),
            (cx_min, cy_max)
        ]

        v_b = [bm.verts.new((x, y, z_start)) for x, y in prof]
        v_t = [bm.verts.new((x, y, z_end)) for x, y in prof]

        n = len(prof)
        c_faces = []
        for i in range(n):
            ni = (i + 1) % n
            c_faces.append(bm.faces.new((v_b[i], v_b[ni], v_t[ni], v_t[i])))
        c_faces.append(bm.faces.new(reversed(v_b)))
        c_faces.append(bm.faces.new(v_t))

        for f in c_faces:
            f.material_index = cover_mat_idx
            f.smooth = False

    build_cover(pz_max, cover_thick, is_top=True)
    build_cover(pz_min, cover_thick, is_top=False)

    # 3. ROUNDED SPINE SHELL
    spine_segs = 12
    sy_min = py_min - cover_overhang
    sy_max = py_max + cover_overhang
    sz_mid = h / 2.0
    s_rad = h / 2.0

    y_steps = 8
    spine_grid = []

    for i in range(y_steps + 1):
        y_co = sy_min + (sy_max - sy_min) * (i / y_steps)
        row = []
        for j in range(spine_segs + 1):
            ang = -math.pi / 2.0 + math.pi * (j / spine_segs)
            rx = s_rad * math.cos(ang)
            rz = sz_mid + s_rad * math.sin(ang)
            x_co = x_spine - rx * 0.42
            row.append(bm.verts.new((x_co, y_co, rz)))
        spine_grid.append(row)

    for i in range(y_steps):
        for j in range(spine_segs):
            f = bm.faces.new((
                spine_grid[i][j],
                spine_grid[i][j + 1],
                spine_grid[i + 1][j + 1],
                spine_grid[i + 1][j]
            ))
            f.material_index = cover_mat_idx
            f.smooth = True

    # 4. SPINE RAISED BANDS (RIBS)
    if spine_ribs_count > 0:
        r_margin = (sy_max - sy_min) * 0.14
        r_span = (sy_max - sy_min) - 2 * r_margin
        r_step = r_span / (spine_ribs_count + 1)

        for r_i in range(1, spine_ribs_count + 1):
            y_c = sy_min + r_margin + r_step * r_i
            r_w = 0.0045

            b_grid = []
            for y_o in [-r_w / 2, r_w / 2]:
                brow = []
                for j in range(spine_segs + 1):
                    ang = -math.pi / 2.0 + math.pi * (j / spine_segs)
                    rx = (s_rad + 0.0028) * math.cos(ang)
                    rz = sz_mid + (s_rad + 0.0028) * math.sin(ang)
                    x_co = x_spine - rx * 0.45
                    brow.append(bm.verts.new((x_co, y_c + y_o, rz)))
                b_grid.append(brow)

            for j in range(spine_segs):
                f = bm.faces.new((
                    b_grid[0][j],
                    b_grid[0][j + 1],
                    b_grid[1][j + 1],
                    b_grid[1][j]
                ))
                f.material_index = accent_mat_idx
                f.smooth = True

    # 5. CORNER GUARDS
    if has_corner_guards:
        cx_max = px_max + cover_overhang
        cy_min = py_min - cover_overhang
        cy_max = py_max + cover_overhang
        cg_sz = 0.020

        for z_pos, z_sign in [(0.0 - 0.0005, -1), (h + 0.0005, 1)]:
            for y_pos, y_dir in [(cy_min, 1), (cy_max, -1)]:
                p0 = (cx_max, y_pos, z_pos)
                p1 = (cx_max - cg_sz, y_pos, z_pos)
                p2 = (cx_max, y_pos + y_dir * cg_sz, z_pos)

                v0_c = bm.verts.new(p0)
                v1_c = bm.verts.new(p1)
                v2_c = bm.verts.new(p2)

                z_off = z_sign * 0.0018
                v0_cb = bm.verts.new((p0[0], p0[1], p0[2] + z_off))
                v1_cb = bm.verts.new((p1[0], p1[1], p1[2] + z_off))
                v2_cb = bm.verts.new((p2[0], p2[1], p2[2] + z_off))

                cg_faces = [
                    bm.faces.new((v0_c, v1_c, v2_c)),
                    bm.faces.new((v2_cb, v1_cb, v0_cb)),
                    bm.faces.new((v0_c, v1_c, v1_cb, v0_cb)),
                    bm.faces.new((v1_c, v2_c, v2_cb, v1_cb)),
                    bm.faces.new((v2_c, v0_c, v0_cb, v2_cb))
                ]
                for f in cg_faces:
                    f.material_index = accent_mat_idx
                    f.smooth = False

    # 6. ELASTIC STRAP
    if has_strap:
        strap_x = px_max - 0.035
        strap_w = 0.012
        strap_t = 0.0015
        cy_min = py_min - cover_overhang - 0.001
        cy_max = py_max + cover_overhang + 0.001

        st_v0 = bm.verts.new((strap_x - strap_w / 2, cy_min, -strap_t))
        st_v1 = bm.verts.new((strap_x + strap_w / 2, cy_min, -strap_t))
        st_v2 = bm.verts.new((strap_x + strap_w / 2, cy_max, -strap_t))
        st_v3 = bm.verts.new((strap_x - strap_w / 2, cy_max, -strap_t))

        st_v4 = bm.verts.new((strap_x - strap_w / 2, cy_min, h + strap_t))
        st_v5 = bm.verts.new((strap_x + strap_w / 2, cy_min, h + strap_t))
        st_v6 = bm.verts.new((strap_x + strap_w / 2, cy_max, h + strap_t))
        st_v7 = bm.verts.new((strap_x - strap_w / 2, cy_max, h + strap_t))

        for f in (
            bm.faces.new((st_v0, st_v1, st_v2, st_v3)),
            bm.faces.new((st_v7, st_v6, st_v5, st_v4)),
            bm.faces.new((st_v0, st_v1, st_v5, st_v4)),
            bm.faces.new((st_v2, st_v3, st_v7, st_v6))
        ):
            f.material_index = strap_mat_idx
            f.smooth = False

    # 7. BOOKMARK RIBBON
    if has_ribbon and ribbon_params:
        r_w = 0.011
        start_x = ribbon_params.get("start_x", px_max - 0.025)
        start_y = ribbon_params.get("start_y", py_max)
        start_z = pz_max

        drop_length = ribbon_params.get("drop_length", 0.12)
        curl_dir = ribbon_params.get("curl_dir", Vector((0.4, 0.6, -1.0)))

        p0 = Vector((start_x, start_y, start_z))
        p1 = Vector((start_x + 0.02 * curl_dir.x, start_y + 0.025 * curl_dir.y, start_z - 0.005))
        p2 = Vector((start_x + 0.045 * curl_dir.x, start_y + 0.055 * curl_dir.y, start_z - drop_length * 0.55))
        p3 = Vector((start_x + 0.065 * curl_dir.x, start_y + 0.075 * curl_dir.y, start_z - drop_length))

        n_seg = 14
        rib_verts = []

        for t_i in range(n_seg + 1):
            t = t_i / n_seg
            pos = (1 - t)**3 * p0 + 3 * (1 - t)**2 * t * p1 + 3 * (1 - t) * t**2 * p2 + t**3 * p3
            tangent = (-3 * (1 - t)**2 * p0 + (3 * (1 - t)**2 - 6 * (1 - t) * t) * p1 + (6 * (1 - t) * t - 3 * t**2) * p2 + 3 * t**2 * p3).normalized()
            binormal = tangent.cross(Vector((0, 0, 1)))
            if binormal.length < 0.1:
                binormal = Vector((1, 0, 0))
            else:
                binormal.normalize()

            v_l = bm.verts.new(pos - binormal * (r_w / 2.0))
            v_r = bm.verts.new(pos + binormal * (r_w / 2.0))
            rib_verts.append((v_l, v_r))

        for i in range(n_seg):
            vl0, vr0 = rib_verts[i]
            vl1, vr1 = rib_verts[i + 1]
            f_t = bm.faces.new((vl0, vr0, vr1, vl1))
            f_b = bm.faces.new((vl1, vr1, vr0, vl0))
            f_t.material_index = ribbon_mat_idx
            f_b.material_index = ribbon_mat_idx
            f_t.smooth = True
            f_b.smooth = True

    # 8. TRANSFORM IN LOCAL SPACE
    yaw_rad = math.radians(config.get("yaw_deg", 0.0))
    pos_x = config.get("pos_x", 0.0)
    pos_y = config.get("pos_y", 0.0)
    pos_z = config.get("pos_z", 0.0)

    rot_mat = Matrix.Rotation(yaw_rad, 4, 'Z')
    trans_mat = Matrix.Translation(Vector((pos_x, pos_y, pos_z)))
    full_mat = trans_mat @ rot_mat

    bmesh.ops.transform(bm, matrix=full_mat, verts=bm.verts[:])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])

    return bm

# ----------------------------------------------------
# 4. BOOK STACK ASSEMBLY CONFIGURATION
# ----------------------------------------------------
book_configs = [
    # Book 0: Large Heavy Encyclopedia (Bottom)
    {
        "width": 0.26, "depth": 0.34, "height": 0.052,
        "spine_ribs": 5, "corner_guards": True,
        "yaw_deg": 3.0, "pos_x": 0.0, "pos_y": 0.0,
        "cover_mat_idx": 0
    },
    # Book 1: Thick Hardbound Novel with Bookmark Ribbon
    {
        "width": 0.22, "depth": 0.29, "height": 0.046,
        "spine_ribs": 4, "corner_guards": False,
        "has_ribbon": True,
        "ribbon_params": {
            "start_x": 0.07, "start_y": 0.13,
            "drop_length": 0.08, "curl_dir": Vector((0.4, 0.7, -1.0))
        },
        "yaw_deg": -9.0, "pos_x": -0.007, "pos_y": 0.005,
        "cover_mat_idx": 1
    },
    # Book 2: Wide Modern Textbook
    {
        "width": 0.24, "depth": 0.31, "height": 0.038,
        "spine_ribs": 0, "corner_guards": False,
        "yaw_deg": 7.0, "pos_x": 0.010, "pos_y": -0.005,
        "cover_mat_idx": 2
    },
    # Book 3: Vintage Leather Tome
    {
        "width": 0.20, "depth": 0.27, "height": 0.058,
        "spine_ribs": 4, "corner_guards": True,
        "yaw_deg": -15.0, "pos_x": -0.004, "pos_y": 0.009,
        "cover_mat_idx": 3
    },
    # Book 4: Literature Classic with Side Ribbon
    {
        "width": 0.19, "depth": 0.25, "height": 0.036,
        "spine_ribs": 3, "corner_guards": False,
        "has_ribbon": True,
        "ribbon_params": {
            "start_x": -0.06, "start_y": -0.11,
            "drop_length": 0.11, "curl_dir": Vector((-0.6, -0.4, -1.0))
        },
        "yaw_deg": 12.0, "pos_x": 0.007, "pos_y": -0.006,
        "cover_mat_idx": 4
    },
    # Book 5: Small Pocket Notebook with Elastic Band (Top)
    {
        "width": 0.16, "depth": 0.22, "height": 0.028,
        "spine_ribs": 0, "corner_guards": False,
        "has_strap": True,
        "yaw_deg": -5.0, "pos_x": -0.005, "pos_y": 0.002,
        "cover_mat_idx": 5
    }
]

# Calculate stack accumulation heights
curr_z = 0.0
for cfg in book_configs:
    cfg["pos_z"] = curr_z
    curr_z += cfg["height"]

# Material Mapping Dict
mat_map_template = {
    "pages": 6,
    "accent": 7,
    "ribbon": 8,
    "strap": 9
}

# Combine all books into master bmesh
master_bm = bmesh.new()

for cfg in book_configs:
    mat_map = mat_map_template.copy()
    mat_map["cover"] = cfg["cover_mat_idx"]
    
    book_bm = build_book_bmesh(cfg, mat_map)
    
    # Copy vertices & faces into master bmesh
    v_map = {}
    for v in book_bm.verts:
        v_map[v] = master_bm.verts.new(v.co)
    for f in book_bm.faces:
        try:
            mf = master_bm.faces.new([v_map[v] for v in f.verts])
            mf.material_index = f.material_index
            mf.smooth = f.smooth
        except ValueError:
            pass
            
    book_bm.free()

# ----------------------------------------------------
# 5. CENTER STACK AT ORIGIN
# ----------------------------------------------------
bbox_min = Vector((float('inf'), float('inf'), float('inf')))
bbox_max = Vector((float('-inf'), float('-inf'), float('-inf')))

for v in master_bm.verts:
    bbox_min.x = min(bbox_min.x, v.co.x)
    bbox_min.y = min(bbox_min.y, v.co.y)
    bbox_min.z = min(bbox_min.z, v.co.z)
    bbox_max.x = max(bbox_max.x, v.co.x)
    bbox_max.y = max(bbox_max.y, v.co.y)
    bbox_max.z = max(bbox_max.z, v.co.z)

center_xy = (bbox_min + bbox_max) * 0.5
center_xy.z = 0.0  # Keep bottom resting on Z=0

for v in master_bm.verts:
    v.co -= center_xy

# Rotate entire stack slightly to present best 3/4 elevated perspective view
view_orient = Matrix.Rotation(math.radians(-25), 4, 'Z')
bmesh.ops.transform(master_bm, matrix=view_orient, verts=master_bm.verts[:])

# ----------------------------------------------------
# 6. CONVERT TO BLENDER MESH OBJECT
# ----------------------------------------------------
stack_mesh = bpy.data.meshes.new("BookStack_Mesh")
master_bm.to_mesh(stack_mesh)
master_bm.free()

stack_object = bpy.data.objects.new("BookStack", stack_mesh)
bpy.context.collection.objects.link(stack_object)

for mat in materials_list:
    stack_object.data.materials.append(mat)

bpy.context.view_layer.objects.active = stack_object
stack_object.select_set(True)