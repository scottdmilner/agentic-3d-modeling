import math
import collections
import bmesh
import bpy

# -----------------------------------------------------------------------------
# Clean Scene
# -----------------------------------------------------------------------------
for obj in list(bpy.data.objects):
    bpy.data.objects.remove(obj, do_unlink=True)

for mesh in list(bpy.data.meshes):
    bpy.data.meshes.remove(mesh, do_unlink=True)

for mat in list(bpy.data.materials):
    bpy.data.materials.remove(mat, do_unlink=True)


# -----------------------------------------------------------------------------
# 2D Quad Layout Construction
# -----------------------------------------------------------------------------
verts_2d = []
faces_2d = []


def add_vert(x, y):
    idx = len(verts_2d)
    verts_2d.append((x, y))
    return idx


def add_row(y, half_w):
    return [
        add_vert(-half_w, y),
        add_vert(-half_w * 0.5, y),
        add_vert(0.0, y),
        add_vert(half_w * 0.5, y),
        add_vert(half_w, y),
    ]


def connect_rows(r1, r2):
    for k in range(4):
        faces_2d.append([r1[k], r2[k], r2[k + 1], r1[k + 1]])


# Top Handle Cap (Y ~ 0.160)
t_cap = add_vert(0.0, 0.160)
row0 = add_row(0.155, 0.0070)
row1 = add_row(0.147, 0.0100)

# Connect top cap to row0 with 2 quads
faces_2d.append([row0[0], row0[1], row0[2], t_cap])
faces_2d.append([row0[2], row0[3], row0[4], t_cap])

# Connect row0 to row1
connect_rows(row0, row1)

# Hole Block (Y = 0.140 down to 0.120)
row_hole_top = add_row(0.140, 0.0115)
row_hole_bot = add_row(0.120, 0.0115)
s_right = add_vert(0.0115, 0.130)
s_left = add_vert(-0.0115, 0.130)

connect_rows(row1, row_hole_top)

# Outer 12 boundary vertices of hole block (CCW)
outer_verts = [
    row_hole_top[0],
    row_hole_top[1],
    row_hole_top[2],
    row_hole_top[3],
    row_hole_top[4],
    s_right,
    row_hole_bot[4],
    row_hole_bot[3],
    row_hole_bot[2],
    row_hole_bot[1],
    row_hole_bot[0],
    s_left,
]

# Inner 12 hole circle vertices (CCW)
angles = [
    math.pi * 3 / 4,
    math.pi * 5 / 8,
    math.pi / 2,
    math.pi * 3 / 8,
    math.pi / 4,
    0.0,
    -math.pi / 4,
    -math.pi * 3 / 8,
    -math.pi / 2,
    -math.pi * 5 / 8,
    -math.pi * 3 / 4,
    math.pi,
]

r_hole = 0.0048
cy_hole = 0.130
inner_verts = []
for ang in angles:
    ix = r_hole * math.cos(ang)
    iy = cy_hole + r_hole * math.sin(ang)
    inner_verts.append(add_vert(ix, iy))

# 12 Quads surrounding the hole
for k in range(12):
    k_next = (k + 1) % 12
    faces_2d.append(
        [outer_verts[k], outer_verts[k_next], inner_verts[k_next], inner_verts[k]]
    )

# Handle Stem, Neck, and Blade Grid
curr_row = row_hole_bot

stem_and_blade_stations = [
    (0.090, 0.0105),
    (0.060, 0.0100),
    (0.030, 0.0095),
    (0.005, 0.0095),
    (-0.015, 0.0110),
    (-0.028, 0.0180),
    (-0.040, 0.0270),
    (-0.058, 0.0350),
    (-0.080, 0.0375),
    (-0.105, 0.0375),
    (-0.125, 0.0375),
    (-0.140, 0.0360),
    (-0.148, 0.0310),
    (-0.153, 0.0200),
]

for y_st, w_st in stem_and_blade_stations:
    nxt_row = add_row(y_st, w_st)
    connect_rows(curr_row, nxt_row)
    curr_row = nxt_row

# Bottom Tip Cap (Y ~ -0.155)
b_cap = add_vert(0.0, -0.155)
faces_2d.append([curr_row[0], b_cap, curr_row[2], curr_row[1]])
faces_2d.append([curr_row[2], b_cap, curr_row[4], curr_row[3]])


# -----------------------------------------------------------------------------
# Identify Perimeter Boundary Edges
# -----------------------------------------------------------------------------
edge_count = collections.defaultdict(int)
for f in faces_2d:
    n = len(f)
    for i in range(n):
        u, v = f[i], f[(i + 1) % n]
        key = tuple(sorted((u, v)))
        edge_count[key] += 1

boundary_edges = []
for f in faces_2d:
    n = len(f)
    for i in range(n):
        u, v = f[i], f[(i + 1) % n]
        key = tuple(sorted((u, v)))
        if edge_count[key] == 1:
            boundary_edges.append((u, v))


# -----------------------------------------------------------------------------
# 3D Mapping (Thickness Taper & Blade Pitch Angle)
# -----------------------------------------------------------------------------
def get_3d_pos_top_and_bot(x, y):
    y_pivot = -0.015
    blade_angle = math.radians(-10.0)

    # Thickness calculation: 4.4mm handle tapering down to 1.2mm blade tip
    if y >= y_pivot:
        half_thick = 0.0022
    else:
        fac = (y - y_pivot) / (-0.155 - y_pivot)
        fac = max(0.0, min(1.0, fac))
        half_thick = 0.0022 * (1.0 - fac) + 0.0006 * fac

    # Pitch rotation around X axis below pivot
    if y < y_pivot:
        dy = y - y_pivot
        y_rot = y_pivot + dy * math.cos(blade_angle)
        z_mid = dy * math.sin(blade_angle)
    else:
        y_rot = y
        z_mid = 0.0

    pos_top = (x, y_rot, z_mid + half_thick)
    pos_bot = (x, y_rot, z_mid - half_thick)
    return pos_top, pos_bot


# -----------------------------------------------------------------------------
# Build Solid 3D BMesh
# -----------------------------------------------------------------------------
mesh = bpy.data.meshes.new("SpatulaMesh")
spatula_obj = bpy.data.objects.new("Spatula", mesh)
bpy.context.collection.objects.link(spatula_obj)

bm = bmesh.new()

v_top_map = {}
v_bot_map = {}

for idx, (x, y) in enumerate(verts_2d):
    pt_top, pt_bot = get_3d_pos_top_and_bot(x, y)
    v_top_map[idx] = bm.verts.new(pt_top)
    v_bot_map[idx] = bm.verts.new(pt_bot)

bm.verts.ensure_lookup_table()

# Create top and bottom surface faces
for f in faces_2d:
    bm.faces.new([v_top_map[i] for i in f])
    bm.faces.new([v_bot_map[i] for i in reversed(f)])

# Create side rim and inner hole rim faces
for u, v in boundary_edges:
    bm.faces.new([v_top_map[u], v_top_map[v], v_bot_map[v], v_bot_map[u]])

bm.normal_update()
bm.to_mesh(mesh)
bm.free()


# -----------------------------------------------------------------------------
# Modifiers & Smoothing
# -----------------------------------------------------------------------------
bpy.context.view_layer.objects.active = spatula_obj
spatula_obj.select_set(True)
bpy.ops.object.shade_smooth()

subsurf_mod = spatula_obj.modifiers.new(name="Subsurf", type="SUBSURF")
subsurf_mod.levels = 2
subsurf_mod.render_levels = 2


# -----------------------------------------------------------------------------
# Uniform Dark Brown Material
# -----------------------------------------------------------------------------
mat = bpy.data.materials.new(name="DarkBrownSpatula")
mat.use_nodes = True
nodes = mat.node_tree.nodes
principled = nodes.get("Principled BSDF")

if principled:
    principled.inputs["Base Color"].default_value = (0.10, 0.05, 0.025, 1.0)
    principled.inputs["Roughness"].default_value = 0.35

spatula_obj.data.materials.append(mat)
