import math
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
# Transform Helper
# -----------------------------------------------------------------------------
def transform_point(x, y, z, y_pivot, angle_rad):
    """Rotates blade downwards around X axis if below pivot."""
    if y < y_pivot:
        dy = y - y_pivot
        y_rot = y_pivot + dy * math.cos(angle_rad) - z * math.sin(angle_rad)
        z_rot = dy * math.sin(angle_rad) + z * math.cos(angle_rad)
        return (x, y_rot, z_rot)
    return (x, y, z)


# -----------------------------------------------------------------------------
# Parameters & Data Definitions
# -----------------------------------------------------------------------------
y_pivot = -0.015
blade_angle = math.radians(-10.0)

# Station profile definitions: (y_raw, half_width, half_thickness)
stations = [
    (0.155, 0.0040, 0.0020),  # 0: top tip
    (0.146, 0.0100, 0.0040),  # 1: above hole
    (0.137, 0.0130, 0.0045),  # 2: hole top region
    (0.130, 0.0135, 0.0045),  # 3: hole center station
    (0.123, 0.0130, 0.0045),  # 4: hole bottom region
    (0.114, 0.0125, 0.0043),  # 5: below hole
    (0.080, 0.0110, 0.0042),  # 6: handle upper-mid
    (0.040, 0.0098, 0.0040),  # 7: handle lower-mid
    (0.000, 0.0095, 0.0038),  # 8: handle base
    (-0.015, 0.0110, 0.0034),  # 9: pivot neck
    (-0.030, 0.0200, 0.0026),  # 10: blade expand 1
    (-0.050, 0.0375, 0.0018),  # 11: blade expand 2
    (-0.080, 0.0375, 0.0016),  # 12: blade upper
    (-0.110, 0.0375, 0.0014),  # 13: blade mid
    (-0.130, 0.0375, 0.0012),  # 14: blade lower
    (-0.142, 0.0365, 0.0008),  # 15: blade edge taper
    (-0.148, 0.0340, 0.0004),  # 16: blade tip edge
]

r_hole = 0.0045
y_hole = 0.130
sin45 = math.sin(math.pi / 4)
cos45 = math.cos(math.pi / 4)

# Coordinates for the 8 hole border vertices on the top/bottom grid
hole_positions = {
    (2, 2): (0.0, y_hole + r_hole),
    (3, 2): (r_hole * sin45, y_hole + r_hole * cos45),
    (3, 3): (r_hole, y_hole),
    (3, 4): (r_hole * sin45, y_hole - r_hole * cos45),
    (2, 4): (0.0, y_hole - r_hole),
    (1, 4): (-r_hole * sin45, y_hole - r_hole * cos45),
    (1, 3): (-r_hole, y_hole),
    (1, 2): (-r_hole * sin45, y_hole + r_hole * cos45),
}


# -----------------------------------------------------------------------------
# Generate Pure Quad Mesh
# -----------------------------------------------------------------------------
bm = bmesh.new()

grid_top = [[None for _ in range(5)] for _ in range(len(stations))]
grid_bot = [[None for _ in range(5)] for _ in range(len(stations))]

# Create vertices for top and bottom surface grids
for j, (y_stat, w, h) in enumerate(stations):
    for i in range(5):
        if (i, j) == (2, 3):
            continue  # Dead center of the circular hole

        if (i, j) in hole_positions:
            x, y = hole_positions[(i, j)]
        else:
            x = [-w, -w * 0.5, 0.0, w * 0.5, w][i]
            y = y_stat
            # Soft curvature rounding at top and bottom ends
            if j == 0:
                y = y_stat - 0.003 * (x / w) ** 2
            elif j == len(stations) - 1:
                y = y_stat + 0.003 * (1.0 - (x / w) ** 2)

        # Soft crown profile for top and bottom surfaces
        crown_factor = 1.0 - 0.35 * (x / w) ** 2 if w > 0 else 1.0

        pt_top = transform_point(x, y, h * crown_factor, y_pivot, blade_angle)
        pt_bot = transform_point(x, y, -h * crown_factor, y_pivot, blade_angle)

        grid_top[j][i] = bm.verts.new(pt_top)
        grid_bot[j][i] = bm.verts.new(pt_bot)

# Quad cells that form the circular hole (omitted from top/bottom surfaces)
hole_cells = {(1, 2), (2, 2), (1, 3), (2, 3)}

# Create top and bottom surface quads
for j in range(len(stations) - 1):
    for i in range(4):
        if (i, j) in hole_cells:
            continue

        v0_t, v1_t = grid_top[j][i], grid_top[j][i + 1]
        v2_t, v3_t = grid_top[j + 1][i + 1], grid_top[j + 1][i]
        bm.faces.new([v0_t, v1_t, v2_t, v3_t])

        v0_b, v1_b = grid_bot[j][i], grid_bot[j][i + 1]
        v2_b, v3_b = grid_bot[j + 1][i + 1], grid_bot[j + 1][i]
        bm.faces.new([v0_b, v3_b, v2_b, v1_b])

# Create outer boundary side quads
outer_top = []
outer_bot = []

for i in range(5):
    outer_top.append(grid_top[0][i])
    outer_bot.append(grid_bot[0][i])

for j in range(1, len(stations)):
    outer_top.append(grid_top[j][4])
    outer_bot.append(grid_bot[j][4])

for i in range(3, -1, -1):
    outer_top.append(grid_top[-1][i])
    outer_bot.append(grid_bot[-1][i])

for j in range(len(stations) - 2, 0, -1):
    outer_top.append(grid_top[j][0])
    outer_bot.append(grid_bot[j][0])

n_outer = len(outer_top)
for k in range(n_outer):
    k_next = (k + 1) % n_outer
    bm.faces.new(
        [
            outer_top[k],
            outer_top[k_next],
            outer_bot[k_next],
            outer_bot[k],
        ]
    )

# Create inner hole wall quads
hole_indices = [
    (2, 2),
    (3, 2),
    (3, 3),
    (3, 4),
    (2, 4),
    (1, 4),
    (1, 3),
    (1, 2),
]
hole_top = [grid_top[j][i] for i, j in hole_indices]
hole_bot = [grid_bot[j][i] for i, j in hole_indices]

for k in range(8):
    k_next = (k + 1) % 8
    bm.faces.new(
        [
            hole_top[k],
            hole_bot[k],
            hole_bot[k_next],
            hole_top[k_next],
        ]
    )

bmesh.ops.recalc_face_normals(bm, faces=bm.faces)

# Instantiate mesh object
mesh = bpy.data.meshes.new("SpatulaMesh")
spatula_obj = bpy.data.objects.new("Spatula", mesh)
bpy.context.collection.objects.link(spatula_obj)

bm.to_mesh(mesh)
bm.free()


# -----------------------------------------------------------------------------
# Smooth Subdivision Surface Modifiers
# -----------------------------------------------------------------------------
subsurf_mod = spatula_obj.modifiers.new(name="Subsurf", type="SUBSURF")
subsurf_mod.levels = 2
subsurf_mod.render_levels = 2

bpy.context.view_layer.objects.active = spatula_obj
bpy.ops.object.select_all(action="DESELECT")
spatula_obj.select_set(True)
bpy.ops.object.shade_smooth()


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