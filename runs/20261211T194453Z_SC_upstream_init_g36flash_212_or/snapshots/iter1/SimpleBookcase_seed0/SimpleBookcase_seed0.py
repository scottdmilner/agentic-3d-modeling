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
# 2. Materials Setup
# ---------------------------------------------------------
# Clean White Furniture Laminate
mat_white = bpy.data.materials.new(name="WhiteLaminate")
mat_white.use_nodes = True
bsdf_white = mat_white.node_tree.nodes.get("Principled BSDF")
if bsdf_white:
    bsdf_white.inputs['Base Color'].default_value = (0.82, 0.82, 0.82, 1.0)
    bsdf_white.inputs['Roughness'].default_value = 0.30

# Contrast Material for Mounting Hole Interiors (makes holes clearly visible)
mat_hole = bpy.data.materials.new(name="HoleInterior")
mat_hole.use_nodes = True
bsdf_hole = mat_hole.node_tree.nodes.get("Principled BSDF")
if bsdf_hole:
    bsdf_hole.inputs['Base Color'].default_value = (0.25, 0.25, 0.25, 1.0)
    bsdf_hole.inputs['Roughness'].default_value = 0.60

# Metallic Material for Shelf Pegs
mat_metal = bpy.data.materials.new(name="MetalPeg")
mat_metal.use_nodes = True
bsdf_metal = mat_metal.node_tree.nodes.get("Principled BSDF")
if bsdf_metal:
    bsdf_metal.inputs['Base Color'].default_value = (0.60, 0.62, 0.65, 1.0)
    bsdf_metal.inputs['Metallic'].default_value = 0.90
    bsdf_metal.inputs['Roughness'].default_value = 0.25

# ---------------------------------------------------------
# 3. Bookcase Dimensions (Centered at Origin)
# ---------------------------------------------------------
W = 0.70        # Total width (m)
D = 0.30        # Total depth (m)
H = 0.95        # Total height (m)
T = 0.018       # Board thickness (18mm)
T_back = 0.006  # Back panel thickness (6mm)
H_base = 0.06   # Plinth / kickboard height (60mm)

# Center offsets (Z from -H/2 to +H/2, Y from -D/2 to +D/2, X from -W/2 to +W/2)
z_bottom_edge = -H / 2.0
z_top_edge = H / 2.0

# Create root parent object
root = bpy.data.objects.new("Bookcase", None)
bpy.context.collection.objects.link(root)

def create_box_panel(name, size, loc, material=mat_white):
    """Creates a beveled panel mesh centered at loc."""
    mesh = bpy.data.meshes.new(name + "_mesh")
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    bmesh.ops.scale(bm, vec=size, verts=bm.verts)
    bm.to_mesh(mesh)
    bm.free()

    obj = bpy.data.objects.new(name, mesh)
    obj.location = loc
    obj.parent = root
    bpy.context.collection.objects.link(obj)
    
    if material:
        obj.data.materials.append(material)

    bev = obj.modifiers.new(name="Bevel", type='BEVEL')
    bev.width = 0.0015
    bev.segments = 2
    bev.limit_method = 'ANGLE'
    bev.angle_limit = math.radians(40)

    return obj

# ---------------------------------------------------------
# 4. Create Main Frame Structure
# ---------------------------------------------------------
# Outer Panels
left_x = -W / 2.0 + T / 2.0
right_x = W / 2.0 - T / 2.0

# Side Panels
side_size = (T, D, H)
left_panel = create_box_panel("Side_Panel_Left", side_size, (left_x, 0, 0))
right_panel = create_box_panel("Side_Panel_Right", side_size, (right_x, 0, 0))

# Top Panel
top_z = z_top_edge - T / 2.0
top_panel = create_box_panel("Top_Panel", (W, D, T), (0, 0, top_z))

# Bottom Panel (rests above plinth)
bottom_z = z_bottom_edge + H_base + T / 2.0
inner_w = W - 2 * T
inner_d = D - T_back
bottom_panel = create_box_panel("Bottom_Panel", (inner_w, inner_d - 0.005, T), (0, -T_back / 2.0, bottom_z))

# Front Kickboard / Plinth
plinth_z = z_bottom_edge + H_base / 2.0
plinth_y = -D / 2.0 + 0.015
plinth = create_box_panel("Plinth", (inner_w, T, H_base), (0, plinth_y, plinth_z))

# Rear Backing Panel
back_h = H - T - H_base
back_z = z_bottom_edge + H_base + back_h / 2.0
back_y = D / 2.0 - T_back / 2.0
back_panel = create_box_panel("Back_Panel", (inner_w, T_back, back_h), (0, back_y, back_z))

# ---------------------------------------------------------
# 5. Internal Mounting Holes Grid (Visible Pin Holes)
# ---------------------------------------------------------
hole_radius = 0.0045   # ~9mm diameter for good visual clarity
hole_depth = 0.007    # Depth into side panel
y_front_hole = -D / 2.0 + 0.065
y_back_hole = D / 2.0 - T_back - 0.055

# Vertical hole positions (System 32 pattern)
z_start = z_bottom_edge + H_base + T + 0.06
z_end = z_top_edge - T - 0.06
hole_z_list = []
z_curr = z_start
while z_curr <= z_end:
    hole_z_list.append(round(z_curr, 4))
    z_curr += 0.038

# Create physical visual hole inserts on inner walls
def add_mounting_holes():
    bm_holes = bmesh.new()
    
    for is_left in [True, False]:
        x_inner = (-W / 2.0 + T) if is_left else (W / 2.0 - T)
        dir_x = 1.0 if is_left else -1.0
        
        for hz in hole_z_list:
            for hy in [y_front_hole, y_back_hole]:
                # Small recessed dark cylinder representing visible hole cavity
                rot = mathutils.Matrix.Rotation(math.pi / 2.0, 4, 'Y')
                loc = mathutils.Matrix.Translation((x_inner + dir_x * (hole_depth / 2.0 - 0.0005), hy, hz))
                
                bmesh.ops.create_cone(
                    bm_holes,
                    cap_ends=True,
                    segments=14,
                    radius1=hole_radius,
                    radius2=hole_radius,
                    depth=hole_depth,
                    matrix=loc @ rot
                )
    
    mesh = bpy.data.meshes.new("MountingHoles_Mesh")
    bm_holes.to_mesh(mesh)
    bm_holes.free()
    
    hole_obj = bpy.data.objects.new("MountingHoles", mesh)
    hole_obj.parent = root
    hole_obj.data.materials.append(mat_hole)
    bpy.context.collection.objects.link(hole_obj)

add_mounting_holes()

# ---------------------------------------------------------
# 6. Internal Shelves & Support Pegs (2 Shelves)
# ---------------------------------------------------------
# Pick 2 evenly spaced hole positions for the 2 internal shelves
n_holes = len(hole_z_list)
shelf_hole_indices = [int(n_holes * 0.35), int(n_holes * 0.70)]

shelf_w = inner_w - 0.003
shelf_d = inner_d - 0.010
shelf_y = (-D / 2.0 + (D / 2.0 - T_back - 0.010)) / 2.0

for s_idx, h_idx in enumerate(shelf_hole_indices):
    hz = hole_z_list[h_idx]
    shelf_z = hz + 0.005 + T / 2.0
    
    # Shelf Panel
    shelf_obj = create_box_panel(f"Shelf_{s_idx + 1}", (shelf_w, shelf_d, T), (0, shelf_y, shelf_z))
    
    # Metallic Pegs under shelf
    bm_pegs = bmesh.new()
    for is_left in [True, False]:
        x_inner = (-W / 2.0 + T) if is_left else (W / 2.0 - T)
        peg_dir = 1.0 if is_left else -1.0
        
        for hy in [y_front_hole, y_back_hole]:
            # Cylinder pin body
            rot = mathutils.Matrix.Rotation(math.pi / 2.0, 4, 'Y')
            loc = mathutils.Matrix.Translation((x_inner - peg_dir * 0.004, hy, hz))
            bmesh.ops.create_cone(
                bm_pegs,
                cap_ends=True,
                segments=12,
                radius1=0.004,
                radius2=0.004,
                depth=0.010,
                matrix=loc @ rot
            )
            
    peg_mesh = bpy.data.meshes.new(f"ShelfPegs_{s_idx + 1}_Mesh")
    bm_pegs.to_mesh(peg_mesh)
    bm_pegs.free()
    
    peg_obj = bpy.data.objects.new(f"ShelfPegs_{s_idx + 1}", peg_mesh)
    peg_obj.parent = root
    peg_obj.data.materials.append(mat_metal)
    bpy.context.collection.objects.link(peg_obj)