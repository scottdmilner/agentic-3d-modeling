import bpy
import bmesh
import math
import mathutils

# ---------------------------------------------------------
# 1. Clear Existing Scene Objects and Materials
# ---------------------------------------------------------
for obj in list(bpy.data.objects):
    bpy.data.objects.remove(obj, do_unlink=True)

for mat in list(bpy.data.materials):
    bpy.data.materials.remove(mat, do_unlink=True)

for mesh in list(bpy.data.meshes):
    bpy.data.meshes.remove(mesh, do_unlink=True)

# ---------------------------------------------------------
# 2. Setup Materials
# ---------------------------------------------------------
# Clean White Laminate for main bookcase frame and shelves
mat_white = bpy.data.materials.new(name="CleanWhiteLaminate")
mat_white.use_nodes = True
bsdf_white = mat_white.node_tree.nodes.get("Principled BSDF")
if bsdf_white:
    bsdf_white.inputs['Base Color'].default_value = (0.95, 0.95, 0.95, 1.0)
    bsdf_white.inputs['Roughness'].default_value = 0.20

# Slightly darker back panel interior finish
mat_back = bpy.data.materials.new(name="BackPanelWhite")
mat_back.use_nodes = True
bsdf_back = mat_back.node_tree.nodes.get("Principled BSDF")
if bsdf_back:
    bsdf_back.inputs['Base Color'].default_value = (0.88, 0.88, 0.88, 1.0)
    bsdf_back.inputs['Roughness'].default_value = 0.30

# Metallic Material for Shelf Support Pins
mat_metal = bpy.data.materials.new(name="MetalHardware")
mat_metal.use_nodes = True
bsdf_metal = mat_metal.node_tree.nodes.get("Principled BSDF")
if bsdf_metal:
    bsdf_metal.inputs['Base Color'].default_value = (0.80, 0.80, 0.82, 1.0)
    bsdf_metal.inputs['Metallic'].default_value = 0.95
    bsdf_metal.inputs['Roughness'].default_value = 0.15

# ---------------------------------------------------------
# 3. Dimensions Setup (Compact Bookcase)
# ---------------------------------------------------------
W = 0.78        # Overall width (m)
D = 0.30        # Overall depth (m)
H = 1.08        # Overall height (m)
T = 0.018       # Panel thickness (18mm)
T_back = 0.005  # Back panel thickness (5mm)
H_plinth = 0.06 # Base kickboard height (60mm)

# Root object for clean scene hierarchy
root_obj = bpy.data.objects.new("Bookcase", None)
bpy.context.collection.objects.link(root_obj)

def create_panel(name, size, location, material=mat_white, bevel_width=0.001):
    """Utility function to create rectangular panel geometry with subtle bevels."""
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

    if material:
        obj.data.materials.append(material)

    if bevel_width > 0:
        bev = obj.modifiers.new(name="Bevel", type='BEVEL')
        bev.width = bevel_width
        bev.segments = 2
        bev.limit_method = 'ANGLE'
        bev.angle_limit = math.radians(40)

    return obj

# ---------------------------------------------------------
# 4. Main Frame Geometry
# ---------------------------------------------------------
# Top Outer Panel
top_size = (W, D, T)
top_z = H - T / 2.0
top_panel = create_panel("Top_Panel", top_size, (0, 0, top_z))

# Side Panels (Left & Right)
side_h = H - T
side_z = side_h / 2.0
left_x = -W / 2.0 + T / 2.0
right_x = W / 2.0 - T / 2.0
side_size = (T, D, side_h)

left_panel = create_panel("Side_Panel_Left", side_size, (left_x, 0, side_z), bevel_width=0.001)
right_panel = create_panel("Side_Panel_Right", side_size, (right_x, 0, side_z), bevel_width=0.001)

# Inner width between side panels
inner_w = W - 2 * T

# Bottom Panel
bottom_depth = D - T_back
bottom_y = -T_back / 2.0
bottom_z = H_plinth + T / 2.0
bottom_panel = create_panel("Bottom_Panel", (inner_w, bottom_depth, T), (0, bottom_y, bottom_z))

# Base Plinth / Toe Kick
plinth_depth = T
plinth_y = -D / 2.0 + 0.015 + plinth_depth / 2.0
plinth_z = H_plinth / 2.0
plinth = create_panel("Base_Plinth", (inner_w, plinth_depth, H_plinth), (0, plinth_y, plinth_z))

# Rear Backing Panel
back_h = side_h - H_plinth
back_z = H_plinth + back_h / 2.0
back_y = D / 2.0 - T_back / 2.0
back_panel = create_panel("Back_Panel", (inner_w, T_back, back_h), (0, back_y, back_z), material=mat_back, bevel_width=0.0005)

# ---------------------------------------------------------
# 5. Visible Side Panel Mounting Pin Holes
# ---------------------------------------------------------
hole_radius = 0.003   # 6mm diameter pin hole
hole_y_front = -D / 2.0 + 0.05
hole_y_back = D / 2.0 - T_back - 0.04

z_min = H_plinth + T + 0.04
z_max = H - T - 0.04
hole_z_positions = []
z_curr = z_min
while z_curr <= z_max:
    hole_z_positions.append(round(z_curr, 4))
    z_curr += 0.032    # Standard 32mm hole pattern spacing

def build_hole_cutters(is_left):
    """Generate cutter geometry for mounting holes cut into side panels."""
    bm_cut = bmesh.new()
    panel_x = (-W / 2.0 + T / 2.0) if is_left else (W / 2.0 - T / 2.0)
    cutter_len = T * 2.2

    for hz in hole_z_positions:
        for hy in [hole_y_front, hole_y_back]:
            matrix = mathutils.Matrix.Translation((panel_x, hy, hz)) @ \
                     mathutils.Matrix.Rotation(math.pi / 2.0, 4, 'Y')
            bmesh.ops.create_cone(
                bm_cut,
                cap_ends=True,
                segments=16,
                radius1=hole_radius,
                radius2=hole_radius,
                depth=cutter_len,
                matrix=matrix
            )

    cutter_mesh = bpy.data.meshes.new("HoleCuttersMesh_" + ("L" if is_left else "R"))
    bm_cut.to_mesh(cutter_mesh)
    bm_cut.free()

    cutter_obj = bpy.data.objects.new("HoleCutters_" + ("L" if is_left else "R"), cutter_mesh)
    cutter_obj.parent = root_obj
    bpy.context.collection.objects.link(cutter_obj)
    
    # Hide cutter from direct display/render
    cutter_obj.hide_viewport = True
    cutter_obj.hide_render = True
    return cutter_obj

# Cut visible mounting holes into both side panels using non-destructive exact Boolean
cutter_left = build_hole_cutters(is_left=True)
mod_left = left_panel.modifiers.new(name="MountingHoles", type='BOOLEAN')
mod_left.object = cutter_left
mod_left.operation = 'DIFFERENCE'
mod_left.solver = 'EXACT'

cutter_right = build_hole_cutters(is_left=False)
mod_right = right_panel.modifiers.new(name="MountingHoles", type='BOOLEAN')
mod_right.object = cutter_right
mod_right.operation = 'DIFFERENCE'
mod_right.solver = 'EXACT'

# ---------------------------------------------------------
# 6. Internal Horizontal Shelves and Support Hardware
# ---------------------------------------------------------
# 3 internal shelves creating 4 vertical storage compartments
num_holes = len(hole_z_positions)
shelf_hole_indices = [
    int(num_holes * 0.25),
    int(num_holes * 0.50),
    int(num_holes * 0.75)
]

shelf_depth = D - T_back - 0.010
shelf_y = (-D / 2.0 + (D / 2.0 - T_back - 0.010)) / 2.0
shelf_w = inner_w - 0.002  # 1mm clearance gap on left and right

for shelf_idx, h_idx in enumerate(shelf_hole_indices):
    hole_z = hole_z_positions[h_idx]
    peg_support_radius = 0.004
    shelf_z = hole_z + peg_support_radius + T / 2.0

    # Create Shelf Panel
    shelf = create_panel(f"Shelf_{shelf_idx + 1}", (shelf_w, shelf_depth, T), (0, shelf_y, shelf_z))

    # Create 4 Metal Support Pins under each shelf
    for is_left in [True, False]:
        x_inner = (-W / 2.0 + T) if is_left else (W / 2.0 - T)
        peg_dir = 1.0 if is_left else -1.0

        for hy in [hole_y_front, hole_y_back]:
            bm_peg = bmesh.new()

            # Pin Shaft (inserted into hole)
            stem_len = 0.010
            m_stem = mathutils.Matrix.Translation((x_inner + peg_dir * (stem_len / 2.0 - 0.002), hy, hole_z)) @ \
                     mathutils.Matrix.Rotation(math.pi / 2.0, 4, 'Y')
            bmesh.ops.create_cone(
                bm_peg,
                cap_ends=True,
                segments=12,
                radius1=hole_radius * 0.95,
                radius2=hole_radius * 0.95,
                depth=stem_len,
                matrix=m_stem
            )

            # Support Collar (underneath shelf edge)
            collar_len = 0.005
            m_collar = mathutils.Matrix.Translation((x_inner - peg_dir * (collar_len / 2.0), hy, hole_z)) @ \
                       mathutils.Matrix.Rotation(math.pi / 2.0, 4, 'Y')
            bmesh.ops.create_cone(
                bm_peg,
                cap_ends=True,
                segments=14,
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
            peg_obj.data.materials.append(mat_metal)
            bpy.context.collection.objects.link(peg_obj)