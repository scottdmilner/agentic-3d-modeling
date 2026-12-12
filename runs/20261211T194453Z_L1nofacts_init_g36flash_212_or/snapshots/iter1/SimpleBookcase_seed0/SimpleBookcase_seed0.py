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
def create_material(name, color, roughness=0.3, metallic=0.0):
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs['Base Color'].default_value = color
        bsdf.inputs['Roughness'].default_value = roughness
        bsdf.inputs['Metallic'].default_value = metallic
    return mat

mat_white = create_material("CleanWhiteLaminate", (0.93, 0.93, 0.93, 1.0), roughness=0.22, metallic=0.0)
mat_back = create_material("BackPanelWhite", (0.87, 0.87, 0.87, 1.0), roughness=0.35, metallic=0.0)
mat_dark_hole = create_material("HoleInterior", (0.15, 0.15, 0.16, 1.0), roughness=0.60, metallic=0.0)
mat_metal = create_material("MetalHardware", (0.78, 0.79, 0.82, 1.0), roughness=0.20, metallic=0.95)

# ---------------------------------------------------------
# 3. Dimensions & Root Object
# ---------------------------------------------------------
W = 0.72        # Overall width (m)
D = 0.28        # Overall depth (m)
H = 1.02        # Overall height (m)
T = 0.018       # Panel thickness (18mm)
T_back = 0.005  # Back panel thickness (5mm)
H_plinth = 0.055# Base kickboard height (55mm)

root_obj = bpy.data.objects.new("Bookcase", None)
bpy.context.collection.objects.link(root_obj)

def create_panel(name, size, location, material=mat_white):
    """Utility to create rectangular panels."""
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

    return obj

def add_bevel(obj, width=0.0012, angle_deg=45):
    """Add subtle edge bevel to panels for realism."""
    bev = obj.modifiers.new(name="Bevel", type='BEVEL')
    bev.width = width
    bev.segments = 2
    bev.limit_method = 'ANGLE'
    bev.angle_limit = math.radians(angle_deg)

# ---------------------------------------------------------
# 4. Main Enclosed Frame Geometry Construction
# ---------------------------------------------------------
# Top Panel (spans full overall width flush on top)
top_size = (W, D, T)
top_z = H - T / 2.0
top_panel = create_panel("Top_Panel", top_size, (0, 0, top_z))
add_bevel(top_panel)

# Side Panels (Left & Right - meet top panel flush)
H_side = H - T
left_x = -W / 2.0 + T / 2.0
right_x = W / 2.0 - T / 2.0
side_size = (T, D, H_side)
side_z = H_side / 2.0

left_panel = create_panel("Side_Panel_Left", side_size, (left_x, 0, side_z))
right_panel = create_panel("Side_Panel_Right", side_size, (right_x, 0, side_z))

# Bottom Panel (between side panels, resting on plinth)
inner_w = W - 2 * T
bottom_depth = D - T_back
bottom_y = -T_back / 2.0
bottom_z = H_plinth + T / 2.0
bottom_panel = create_panel("Bottom_Panel", (inner_w, bottom_depth, T), (0, bottom_y, bottom_z))
add_bevel(bottom_panel)

# Base Plinth / Front Kickboard
plinth_depth = T
plinth_y = -D / 2.0 + 0.012 + plinth_depth / 2.0
plinth_z = H_plinth / 2.0
plinth = create_panel("Base_Plinth", (inner_w, plinth_depth, H_plinth), (0, plinth_y, plinth_z))
add_bevel(plinth)

# Rear Backing Panel
back_h = H - T - H_plinth
back_z = H_plinth + back_h / 2.0
back_y = D / 2.0 - T_back / 2.0
back_panel = create_panel("Back_Panel", (inner_w, T_back, back_h), (0, back_y, back_z), material=mat_back)

# ---------------------------------------------------------
# 5. Internal Mounting Hole Grid & Cutouts
# ---------------------------------------------------------
hole_radius = 0.003    # 6mm diameter pin holes
hole_depth = 0.008     # 8mm depth into side panel
hole_y_front = -D / 2.0 + 0.055
hole_y_back = D / 2.0 - T_back - 0.045

z_min = H_plinth + T + 0.035
z_max = (H - T) - 0.035
hole_z_positions = []
z_curr = z_min
while z_curr <= z_max:
    hole_z_positions.append(round(z_curr, 4))
    z_curr += 0.032   # Standard 32mm vertical spacing

def create_hole_cutters(is_left=True):
    """Generate mesh cylinders to cut mounting holes into side panel interior."""
    bm_cut = bmesh.new()
    
    x_inner = (-W / 2.0 + T) if is_left else (W / 2.0 - T)
    cutter_dir = -1.0 if is_left else 1.0
    cutter_center_x = x_inner + cutter_dir * (hole_depth / 2.0 - 0.001)

    for hz in hole_z_positions:
        for hy in [hole_y_front, hole_y_back]:
            matrix = mathutils.Matrix.Translation((cutter_center_x, hy, hz)) @ \
                     mathutils.Matrix.Rotation(math.pi / 2.0, 4, 'Y')
            bmesh.ops.create_cone(
                bm_cut,
                cap_ends=True,
                segments=16,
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
    bpy.context.collection.objects.link(cutter_obj)
    return cutter_obj

# Cut holes into side panels using Boolean modifier (EXACT solver for robust operation in Blender 5.0)
for side_obj, is_left in [(left_panel, True), (right_panel, False)]:
    cutters = create_hole_cutters(is_left=is_left)
    mod = side_obj.modifiers.new(name="MountingHoles", type='BOOLEAN')
    mod.object = cutters
    mod.operation = 'DIFFERENCE'
    mod.solver = 'EXACT'
    
    # Hide cutter objects from render/viewport
    cutters.hide_viewport = True
    cutters.hide_render = True

    add_bevel(side_obj)

# Add dark interior cylinder plugs inside holes so hole depth is visually distinct
bm_sockets = bmesh.new()
for is_left in [True, False]:
    x_inner = (-W / 2.0 + T) if is_left else (W / 2.0 - T)
    plug_dir = -1.0 if is_left else 1.0
    plug_center_x = x_inner + plug_dir * (hole_depth / 2.0)
    
    for hz in hole_z_positions:
        for hy in [hole_y_front, hole_y_back]:
            matrix = mathutils.Matrix.Translation((plug_center_x, hy, hz)) @ \
                     mathutils.Matrix.Rotation(math.pi / 2.0, 4, 'Y')
            bmesh.ops.create_cone(
                bm_sockets,
                cap_ends=True,
                segments=12,
                radius1=hole_radius * 0.98,
                radius2=hole_radius * 0.98,
                depth=hole_depth,
                matrix=matrix
            )

socket_mesh = bpy.data.meshes.new("HoleSocketsMesh")
bm_sockets.to_mesh(socket_mesh)
bm_sockets.free()
socket_obj = bpy.data.objects.new("HoleSockets", socket_mesh)
socket_obj.parent = root_obj
socket_obj.data.materials.append(mat_dark_hole)
bpy.context.collection.objects.link(socket_obj)

# ---------------------------------------------------------
# 6. Internal Horizontal Shelves and Support Pegs
# ---------------------------------------------------------
# 3 internal shelves (dividing main cavity into 4 balanced compartments)
num_holes = len(hole_z_positions)
target_hole_indices = [
    int(num_holes * 0.25),
    int(num_holes * 0.50),
    int(num_holes * 0.75)
]

shelf_depth = D - T_back - 0.012
shelf_y = (-D / 2.0 + (D / 2.0 - T_back - 0.012)) / 2.0
shelf_w = inner_w - 0.002  # Precise clearance gap

for shelf_idx, h_idx in enumerate(target_hole_indices):
    hole_z = hole_z_positions[h_idx]
    peg_support_radius = 0.0038
    shelf_z = hole_z + peg_support_radius + T / 2.0
    
    # Create Shelf Panel
    shelf = create_panel(f"Shelf_{shelf_idx + 1}", (shelf_w, shelf_depth, T), (0, shelf_y, shelf_z))
    add_bevel(shelf)
    
    # Create Metallic Support Pegs under each shelf corner
    bm_pegs = bmesh.new()
    for is_left in [True, False]:
        x_inner = (-W / 2.0 + T) if is_left else (W / 2.0 - T)
        peg_dir = 1.0 if is_left else -1.0
        
        for hy in [hole_y_front, hole_y_back]:
            # Pin Stem (inserts into hole)
            stem_len = 0.007
            m_stem = mathutils.Matrix.Translation((x_inner - peg_dir * (stem_len / 2.0), hy, hole_z)) @ \
                     mathutils.Matrix.Rotation(math.pi / 2.0, 4, 'Y')
            bmesh.ops.create_cone(
                bm_pegs,
                cap_ends=True,
                segments=12,
                radius1=hole_radius * 0.9,
                radius2=hole_radius * 0.9,
                depth=stem_len,
                matrix=m_stem
            )
            
            # Peg Collar (supports shelf underside)
            collar_len = 0.005
            m_collar = mathutils.Matrix.Translation((x_inner + peg_dir * (collar_len / 2.0), hy, hole_z)) @ \
                       mathutils.Matrix.Rotation(math.pi / 2.0, 4, 'Y')
            bmesh.ops.create_cone(
                bm_pegs,
                cap_ends=True,
                segments=12,
                radius1=peg_support_radius,
                radius2=peg_support_radius,
                depth=collar_len,
                matrix=m_collar
            )

    pegs_mesh = bpy.data.meshes.new(f"Shelf_{shelf_idx + 1}_PegsMesh")
    bm_pegs.to_mesh(pegs_mesh)
    bm_pegs.free()

    pegs_obj = bpy.data.objects.new(f"Shelf_{shelf_idx + 1}_Pegs", pegs_mesh)
    pegs_obj.parent = root_obj
    pegs_obj.data.materials.append(mat_metal)
    bpy.context.collection.objects.link(pegs_obj)
