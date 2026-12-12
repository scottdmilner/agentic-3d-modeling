import bpy
import bmesh
import math
import mathutils

# ---------------------------------------------------------
# 1. Clear Existing Scene Objects and Materials
# ---------------------------------------------------------
for obj in list(bpy.data.objects):
    bpy.data.objects.remove(obj, do_unlink=True)

for mesh in list(bpy.data.meshes):
    bpy.data.meshes.remove(mesh, do_unlink=True)

for mat in list(bpy.data.materials):
    bpy.data.materials.remove(mat, do_unlink=True)

# ---------------------------------------------------------
# 2. Dimensions Setup (Compact Bookcase)
# ---------------------------------------------------------
W = 0.75        # Overall width (m)
D = 0.30        # Overall depth (m)
H = 1.05        # Overall height (m)
T = 0.018       # Panel thickness (18mm)
T_back = 0.005  # Back panel thickness (5mm)
H_plinth = 0.06 # Base kickboard height (60mm)

root_obj = bpy.data.objects.new("Bookcase", None)
bpy.context.collection.objects.link(root_obj)

def create_panel(name, size, location, bevel_width=0.001):
    """Utility function to create rectangular panel geometry."""
    mesh = bpy.data.meshes.new(name + "_mesh")
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    bmesh.ops.scale(bm, vec=size, verts=bm.verts)
    bm.to_mesh(mesh)
    bm.free()

    obj = bpy.data.objects.new(name, mesh)
    obj.location = location
    obj.parent = root_obj
    bpy.context.collection.objects.link(obj)

    if bevel_width > 0:
        bev = obj.modifiers.new(name="Bevel", type='BEVEL')
        bev.width = bevel_width
        bev.segments = 2
        bev.limit_method = 'ANGLE'
        bev.angle_limit = math.radians(40)

    return obj

# ---------------------------------------------------------
# 3. Main Enclosed Frame Geometry
# ---------------------------------------------------------
H_side = H - T  # Side panels fit beneath the top panel

left_x = -W / 2.0 + T / 2.0
right_x = W / 2.0 - T / 2.0
side_size = (T, D, H_side)
side_z = H_side / 2.0

left_panel = create_panel("Side_Panel_Left", side_size, (left_x, 0, side_z))
right_panel = create_panel("Side_Panel_Right", side_size, (right_x, 0, side_z))

# Top Outer Cap Panel (spans full width W)
top_size = (W, D, T)
top_z = H - T / 2.0
top_panel = create_panel("Top_Panel", top_size, (0, 0, top_z))

# Inner width between left and right side panels
inner_w = W - 2 * T

# Bottom Shelf Panel (rests above base plinth)
bottom_depth = D - T_back
bottom_y = -T_back / 2.0
bottom_z = H_plinth + T / 2.0
bottom_panel = create_panel("Bottom_Panel", (inner_w, bottom_depth, T), (0, bottom_y, bottom_z))

# Base Plinth / Front Kickboard
plinth_depth = 0.018
plinth_y = -D / 2.0 + 0.015 + plinth_depth / 2.0
plinth_z = H_plinth / 2.0
plinth = create_panel("Base_Plinth", (inner_w, plinth_depth, H_plinth), (0, plinth_y, plinth_z))

# Rear Backing Panel
back_h = H - T - H_plinth
back_z = H_plinth + back_h / 2.0
back_y = D / 2.0 - T_back / 2.0
back_panel = create_panel("Back_Panel", (inner_w, T_back, back_h), (0, back_y, back_z), bevel_width=0.0005)

# ---------------------------------------------------------
# 4. Side Panel Mounting Holes Grid (32mm Cabinet Standard)
# ---------------------------------------------------------
hole_radius = 0.0025   # 5mm diameter mounting holes
hole_depth = 0.009     # 9mm depth into interior panel face
hole_y_front = -D / 2.0 + 0.065
hole_y_back = D / 2.0 - T_back - 0.055

z_min = H_plinth + T + 0.05
z_max = H_side - 0.05
hole_z_positions = []
z_curr = z_min
while z_curr <= z_max:
    hole_z_positions.append(round(z_curr, 4))
    z_curr += 0.032   # 32mm standard vertical pin spacing

def create_hole_cutters(is_left=True):
    """Generate precise boolean cutters aimed into the side panel inner face."""
    bm_cut = bmesh.new()
    inner_x = (-W / 2.0 + T) if is_left else (W / 2.0 - T)
    direction = -1.0 if is_left else 1.0
    cutter_center_x = inner_x + (direction * (hole_depth / 2.0 - 0.001))

    for hz in hole_z_positions:
        for hy in [hole_y_front, hole_y_back]:
            matrix = mathutils.Matrix.Translation((cutter_center_x, hy, hz)) @ \
                     mathutils.Matrix.Rotation(math.pi / 2.0, 4, 'Y')
            bmesh.ops.create_cone(
                bm_cut,
                cap_ends=True,
                segments=12,
                radius1=hole_radius,
                radius2=hole_radius,
                depth=hole_depth + 0.002,
                matrix=matrix
            )

    cutter_mesh = bpy.data.meshes.new(f"HoleCuttersMesh_{'L' if is_left else 'R'}")
    bm_cut.to_mesh(cutter_mesh)
    bm_cut.free()

    cutter_obj = bpy.data.objects.new(f"HoleCutters_{'L' if is_left else 'R'}", cutter_mesh)
    cutter_obj.parent = root_obj
    cutter_obj.hide_viewport = True
    cutter_obj.hide_render = True
    bpy.context.collection.objects.link(cutter_obj)
    return cutter_obj

# Cut visible mounting pin holes into inner faces of side panels using EXACT solver (Blender 5.0 compatible)
for side_obj, is_left in [(left_panel, True), (right_panel, False)]:
    cutters = create_hole_cutters(is_left=is_left)
    mod = side_obj.modifiers.new(name="MountingHoles", type='BOOLEAN')
    mod.object = cutters
    mod.operation = 'DIFFERENCE'
    mod.solver = 'EXACT'

# ---------------------------------------------------------
# 5. Internal Horizontal Shelves and Support Hardware
# ---------------------------------------------------------
num_holes = len(hole_z_positions)
target_hole_indices = [
    int(num_holes * 0.25),
    int(num_holes * 0.50),
    int(num_holes * 0.75)
]

shelf_depth = D - T_back - 0.015
shelf_y = -D / 2.0 + shelf_depth / 2.0 + 0.005
shelf_w = inner_w - 0.002  # 1mm clearance gap on each side

for shelf_idx, h_idx in enumerate(target_hole_indices):
    hole_z = hole_z_positions[h_idx]
    
    peg_support_radius = 0.004
    shelf_z = hole_z + peg_support_radius + T / 2.0
    
    # Create Shelf Panel
    shelf = create_panel(f"Shelf_{shelf_idx + 1}", (shelf_w, shelf_depth, T), (0, shelf_y, shelf_z))
    
    # Create Metallic Support Pins resting under each shelf corner
    for is_left in [True, False]:
        x_inner = (-W / 2.0 + T) if is_left else (W / 2.0 - T)
        peg_dir = -1.0 if is_left else 1.0
        
        for hy in [hole_y_front, hole_y_back]:
            bm_peg = bmesh.new()
            
            # Pin Stem inside side panel hole
            stem_len = 0.007
            m_stem = mathutils.Matrix.Translation((x_inner + peg_dir * (stem_len / 2.0), hy, hole_z)) @ \
                     mathutils.Matrix.Rotation(math.pi / 2.0, 4, 'Y')
            bmesh.ops.create_cone(
                bm_peg,
                cap_ends=True,
                segments=12,
                radius1=hole_radius * 0.9,
                radius2=hole_radius * 0.9,
                depth=stem_len,
                matrix=m_stem
            )
            
            # Peg Collar supporting shelf bottom
            collar_len = 0.006
            m_collar = mathutils.Matrix.Translation((x_inner - peg_dir * (collar_len / 2.0), hy, hole_z)) @ \
                       mathutils.Matrix.Rotation(math.pi / 2.0, 4, 'Y')
            bmesh.ops.create_cone(
                bm_peg,
                cap_ends=True,
                segments=12,
                radius1=peg_support_radius,
                radius2=peg_support_radius,
                depth=collar_len,
                matrix=m_collar
            )
            
            peg_mesh = bpy.data.meshes.new(f"Peg_Mesh_{shelf_idx}_{is_left}_{hy}")
            bm_peg.to_mesh(peg_mesh)
            bm_peg.free()
            
            peg_obj = bpy.data.objects.new(f"Shelf_Peg_{shelf_idx + 1}", peg_mesh)
            peg_obj.parent = root_obj
            bpy.context.collection.objects.link(peg_obj)