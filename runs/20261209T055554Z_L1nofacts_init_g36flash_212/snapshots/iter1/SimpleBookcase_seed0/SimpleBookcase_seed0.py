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
    bsdf_white.inputs['Base Color'].default_value = (0.94, 0.94, 0.94, 1.0)
    bsdf_white.inputs['Roughness'].default_value = 0.25

# Slightly darker back panel interior
mat_back = bpy.data.materials.new(name="BackPanelWhite")
mat_back.use_nodes = True
bsdf_back = mat_back.node_tree.nodes.get("Principled BSDF")
if bsdf_back:
    bsdf_back.inputs['Base Color'].default_value = (0.89, 0.89, 0.89, 1.0)
    bsdf_back.inputs['Roughness'].default_value = 0.35

# Metal Material for Shelf Support Pegs
mat_metal = bpy.data.materials.new(name="MetalHardware")
mat_metal.use_nodes = True
bsdf_metal = mat_metal.node_tree.nodes.get("Principled BSDF")
if bsdf_metal:
    bsdf_metal.inputs['Base Color'].default_value = (0.80, 0.80, 0.82, 1.0)
    bsdf_metal.inputs['Metallic'].default_value = 0.95
    bsdf_metal.inputs['Roughness'].default_value = 0.20

# ---------------------------------------------------------
# 3. Dimensions Setup (Compact Bookcase)
# ---------------------------------------------------------
W = 0.75        # Overall width (m)
D = 0.30        # Overall depth (m)
H = 1.05        # Overall height (m)
T = 0.018       # Panel thickness (18mm)
T_back = 0.005  # Back panel thickness (5mm)
H_plinth = 0.06 # Base kickboard height (60mm)

# Root object for hierarchy
root_obj = bpy.data.objects.new("Bookcase", None)
bpy.context.collection.objects.link(root_obj)

def create_panel(name, size, location, material=mat_white, bevel_width=0.0012):
    """Utility function to create rectangular wood panels with optional bevels."""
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
# 4. Main Enclosed Frame (Flush Joints, Zero Overlap)
# ---------------------------------------------------------
# Top Outer Panel (Spans full top width W and depth D)
top_size = (W, D, T)
top_z = H - T / 2.0
top_panel = create_panel("Top_Panel", top_size, (0, 0, top_z))

# Side Panels (Left & Right - sit directly underneath top panel to eliminate overlap/z-fighting)
side_h = H - T
side_z = side_h / 2.0
left_x = -W / 2.0 + T / 2.0
right_x = W / 2.0 - T / 2.0
side_size = (T, D, side_h)

left_panel = create_panel("Side_Panel_Left", side_size, (left_x, 0, side_z), bevel_width=0)
right_panel = create_panel("Side_Panel_Right", side_size, (right_x, 0, side_z), bevel_width=0)

# Inner clear dimensions
inner_w = W - 2 * T

# Bottom Panel (Fits inside between side panels, sitting on top of base plinth)
bottom_depth = D - T_back
bottom_y = -T_back / 2.0
bottom_z = H_plinth + T / 2.0
bottom_panel = create_panel("Bottom_Panel", (inner_w, bottom_depth, T), (0, bottom_y, bottom_z))

# Base Plinth / Front Kickboard (Fits inside between side panels below bottom panel)
plinth_depth = T
plinth_y = -D / 2.0 + 0.012 + plinth_depth / 2.0
plinth_z = H_plinth / 2.0
plinth = create_panel("Base_Plinth", (inner_w, plinth_depth, H_plinth), (0, plinth_y, plinth_z))

# Rear Backing Panel
back_h = side_h - H_plinth
back_z = H_plinth + back_h / 2.0
back_y = D / 2.0 - T_back / 2.0
back_panel = create_panel("Back_Panel", (inner_w, T_back, back_h), (0, back_y, back_z), material=mat_back, bevel_width=0.0005)

# ---------------------------------------------------------
# 5. Internal Mounting Hole Grid (Physical Cylinder Cuts)
# ---------------------------------------------------------
hole_radius = 0.003    # 6mm diameter pin holes (clearly visible)
hole_depth = 0.010     # 10mm deep holes into side panels
hole_y_front = -D / 2.0 + 0.060
hole_y_back = D / 2.0 - T_back - 0.050

z_min = H_plinth + T + 0.04
z_max = side_h - 0.04
hole_z_positions = []
z_curr = z_min
while z_curr <= z_max:
    hole_z_positions.append(round(z_curr, 4))
    z_curr += 0.032   # 32mm standard vertical pitch

def create_side_hole_cutters(is_left=True):
    """Generate combined cylinder cutter mesh for boolean subtraction."""
    bm_cut = bmesh.new()
    inner_x = (-W / 2.0 + T) if is_left else (W / 2.0 - T)
    direction = 1.0 if is_left else -1.0
    cutter_len = hole_depth + 0.004
    cutter_center_x = inner_x + (direction * (hole_depth / 2.0 - 0.002))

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
                depth=cutter_len,
                matrix=matrix
            )

    cutter_mesh = bpy.data.meshes.new("HoleCuttersMesh")
    bm_cut.to_mesh(cutter_mesh)
    bm_cut.free()

    cutter_obj = bpy.data.objects.new("HoleCutters", cutter_mesh)
    bpy.context.collection.objects.link(cutter_obj)
    return cutter_obj

def apply_mounting_holes(side_obj, is_left):
    """Bake physical mounting pin holes directly into the side panel geometry."""
    cutter_obj = create_side_hole_cutters(is_left=is_left)
    
    mod = side_obj.modifiers.new(name="MountingHoles", type='BOOLEAN')
    mod.object = cutter_obj
    mod.operation = 'DIFFERENCE'
    mod.solver = 'EXACT'

    # Apply boolean modifier so holes are baked into panel mesh
    bpy.context.view_layer.objects.active = side_obj
    side_obj.select_set(True)
    bpy.ops.object.modifier_apply(modifier=mod.name)
    side_obj.select_set(False)

    # Clean up temporary cutter object
    bpy.data.objects.remove(cutter_obj, do_unlink=True)

    # Add bevel modifier after boolean for clean crisp beveled hole edges and panel corners
    bev = side_obj.modifiers.new(name="Bevel", type='BEVEL')
    bev.width = 0.001
    bev.segments = 2
    bev.limit_method = 'ANGLE'
    bev.angle_limit = math.radians(40)

# Subtract holes from left and right side panels
apply_mounting_holes(left_panel, is_left=True)
apply_mounting_holes(right_panel, is_left=False)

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

shelf_depth = D - T_back - 0.010
shelf_y = (-D / 2.0 + (D / 2.0 - T_back - 0.010)) / 2.0
shelf_w = inner_w - 0.002  # 1mm clearance gap on each side

for shelf_idx, h_idx in enumerate(target_hole_indices):
    hole_z = hole_z_positions[h_idx]
    
    peg_support_radius = 0.004
    shelf_z = hole_z + peg_support_radius + T / 2.0
    
    # Create Shelf Object
    shelf = create_panel(f"Shelf_{shelf_idx + 1}", (shelf_w, shelf_depth, T), (0, shelf_y, shelf_z))
    
    # Create 4 Metallic Support Pins per shelf
    for is_left in [True, False]:
        x_inner = (-W / 2.0 + T) if is_left else (W / 2.0 - T)
        peg_dir = 1.0 if is_left else -1.0
        
        for hy in [hole_y_front, hole_y_back]:
            bm_peg = bmesh.new()
            
            # Pin Stem (inserts into side panel hole)
            stem_len = 0.008
            m_stem = mathutils.Matrix.Translation((x_inner + peg_dir * (stem_len / 2.0), hy, hole_z)) @ \
                     mathutils.Matrix.Rotation(math.pi / 2.0, 4, 'Y')
            bmesh.ops.create_cone(
                bm_peg,
                cap_ends=True,
                segments=12,
                radius1=hole_radius * 0.92,
                radius2=hole_radius * 0.92,
                depth=stem_len,
                matrix=m_stem
            )
            
            # Peg Support Collar (supports under shelf)
            collar_len = 0.006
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
