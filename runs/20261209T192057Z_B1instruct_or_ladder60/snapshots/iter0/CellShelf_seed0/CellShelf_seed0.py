import math
import bmesh
import bpy

# Clear existing objects in the scene
for obj in list(bpy.data.objects):
    bpy.data.objects.remove(obj, do_unlink=True)

for mesh in list(bpy.data.meshes):
    bpy.data.meshes.remove(mesh)

# ==========================================
# PARAMETERS & DIMENSIONS
# ==========================================
cols = 4
rows = 3

cell_w = 0.34        # Width of each open cell (meters)
cell_h = 0.34        # Height of each open cell (meters)
depth = 0.32         # Depth of the shelf unit (meters)

t_outer = 0.028      # Outer frame panel thickness (2.8 cm)
t_inner = 0.018      # Inner shelf/divider thickness (1.8 cm)
t_diag = 0.014       # Diagonal cross-divider thickness (1.4 cm)

plinth_h = 0.06      # Height of the bottom base plinth (6 cm)
plinth_inset = 0.025 # Recess distance for the plinth (2.5 cm)

diag_y_inset = 0.008 # Front and back Y-recess for diagonal dividers (8 mm)

# Calculate total dimensions
total_w = 2 * t_outer + cols * cell_w + (cols - 1) * t_inner
total_h_shelf = 2 * t_outer + rows * cell_h + (rows - 1) * t_inner
total_h = plinth_h + total_h_shelf

# ==========================================
# GEOMETRY CREATION HELPERS (QUAD TOPOLOGY)
# ==========================================
def add_board_2d(bm, verts_2d, y_min, y_max):
    """
    Extrudes a 2D 4-vertex quad in the XZ plane along Y from y_min to y_max.
    Creates a 6-quad 3D solid box with clean quad topology.
    """
    v_back = [bm.verts.new((x, y_min, z)) for x, z in verts_2d]
    v_front = [bm.verts.new((x, y_max, z)) for x, z in verts_2d]

    bm.faces.new([v_back[0], v_back[1], v_back[2], v_back[3]])
    bm.faces.new([v_front[3], v_front[2], v_front[1], v_front[0]])
    bm.faces.new([v_back[0], v_front[0], v_front[1], v_back[1]])
    bm.faces.new([v_back[1], v_front[1], v_front[2], v_back[2]])
    bm.faces.new([v_back[2], v_front[2], v_front[3], v_back[3]])
    bm.faces.new([v_back[3], v_front[3], v_front[0], v_back[0]])

def add_box_3d(bm, x_min, x_max, y_min, y_max, z_min, z_max):
    """Adds a standard axis-aligned 3D box quad mesh."""
    verts_2d = [
        (x_min, z_min),
        (x_max, z_min),
        (x_max, z_max),
        (x_min, z_max)
    ]
    add_board_2d(bm, verts_2d, y_min, y_max)

# ==========================================
# MESH GENERATION
# ==========================================
mesh = bpy.data.meshes.new("CellShelf_Mesh")
bm = bmesh.new()

# 1. Base Plinth
add_box_3d(
    bm,
    -total_w / 2 + plinth_inset, total_w / 2 - plinth_inset,
    -depth / 2 + plinth_inset, depth / 2 - plinth_inset,
    0.0, plinth_h
)

# 2. Outer Frame
z_shelf_start = plinth_h
z_shelf_end = plinth_h + total_h_shelf

# Bottom panel
add_box_3d(
    bm,
    -total_w / 2, total_w / 2,
    -depth / 2, depth / 2,
    z_shelf_start, z_shelf_start + t_outer
)

# Top panel
add_box_3d(
    bm,
    -total_w / 2, total_w / 2,
    -depth / 2, depth / 2,
    z_shelf_end - t_outer, z_shelf_end
)

# Left side panel
add_box_3d(
    bm,
    -total_w / 2, -total_w / 2 + t_outer,
    -depth / 2, depth / 2,
    z_shelf_start + t_outer, z_shelf_end - t_outer
)

# Right side panel
add_box_3d(
    bm,
    total_w / 2 - t_outer, total_w / 2,
    -depth / 2, depth / 2,
    z_shelf_start + t_outer, z_shelf_end - t_outer
)

# 3. Inner Horizontal Shelves
for r in range(1, rows):
    z_center = z_shelf_start + t_outer + r * cell_h + (r - 0.5) * t_inner
    add_box_3d(
        bm,
        -total_w / 2 + t_outer, total_w / 2 - t_outer,
        -depth / 2, depth / 2,
        z_center - t_inner / 2, z_center + t_inner / 2
    )

# 4. Inner Vertical Dividers
for r in range(rows):
    z_bot = z_shelf_start + t_outer + r * (cell_h + t_inner)
    z_top = z_bot + cell_h
    for c in range(1, cols):
        x_center = -total_w / 2 + t_outer + c * cell_w + (c - 0.5) * t_inner
        add_box_3d(
            bm,
            x_center - t_inner / 2, x_center + t_inner / 2,
            -depth / 2, depth / 2,
            z_bot, z_top
        )

# 5. Diagonal Cross-Dividers inside each Cell
dt_x = (t_diag * math.sqrt(cell_w**2 + cell_h**2)) / (2 * cell_h)
dt_z = (t_diag * math.sqrt(cell_w**2 + cell_h**2)) / (2 * cell_w)

y_min_diag = -depth / 2 + diag_y_inset
y_max_diag = depth / 2 - diag_y_inset

for r in range(rows):
    z_bot = z_shelf_start + t_outer + r * (cell_h + t_inner)
    z_top = z_bot + cell_h
    z_mid = (z_bot + z_top) / 2

    for c in range(cols):
        x_left = -total_w / 2 + t_outer + c * (cell_w + t_inner)
        x_right = x_left + cell_w
        x_mid = (x_left + x_right) / 2

        # Primary Diagonal (Bottom-Left to Top-Right)
        verts_primary = [
            (x_left, z_bot + dt_z),
            (x_right - dt_x, z_top),
            (x_right, z_top - dt_z),
            (x_left + dt_x, z_bot)
        ]
        add_board_2d(bm, verts_primary, y_min_diag, y_max_diag)

        # Secondary Diagonal - Top-Left Arm
        verts_tl_arm = [
            (x_left, z_top - dt_z),
            (x_left + dt_x, z_top),
            (x_mid, z_mid + dt_z),
            (x_mid - dt_x, z_mid)
        ]
        add_board_2d(bm, verts_tl_arm, y_min_diag, y_max_diag)

        # Secondary Diagonal - Bottom-Right Arm
        verts_br_arm = [
            (x_right, z_bot + dt_z),
            (x_right - dt_x, z_bot),
            (x_mid, z_mid - dt_z),
            (x_mid + dt_x, z_mid)
        ]
        add_board_2d(bm, verts_br_arm, y_min_diag, y_max_diag)

# Finalize Mesh Topology
bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=0.0001)
bmesh.ops.recalc_face_normals(bm, faces=bm.faces)

bm.to_mesh(mesh)
bm.free()
mesh.update()

# Create Object and Link to Scene
obj = bpy.data.objects.new("WideCellShelfUnit", mesh)
bpy.context.collection.objects.link(obj)

# Ensure object is active and selected
bpy.context.view_layer.objects.active = obj
obj.select_set(True)

# Add Bevel Modifier for clean wooden edge highlights
bevel_mod = obj.modifiers.new(name="Bevel", type="BEVEL")
bevel_mod.width = 0.0025
bevel_mod.segments = 2
bevel_mod.limit_method = 'ANGLE'
bevel_mod.angle_limit = math.radians(35)
