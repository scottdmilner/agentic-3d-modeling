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
    bsdf_white.inputs['Base Color'].default_value = (0.85, 0.85, 0.85, 1.0)
    bsdf_white.inputs['Roughness'].default_value = 0.35

# Dark interior color for pin holes
mat_hole = bpy.data.materials.new(name="HoleInterior")
mat_hole.use_nodes = True
bsdf_hole = mat_hole.node_tree.nodes.get("Principled BSDF")
if bsdf_hole:
    bsdf_hole.inputs['Base Color'].default_value = (0.15, 0.15, 0.15, 1.0)
    bsdf_hole.inputs['Roughness'].default_value = 0.50

# Metallic Material for Shelf Support Pegs
mat_metal = bpy.data.materials.new(name="MetalPeg")
mat_metal.use_nodes = True
bsdf_metal = mat_metal.node_tree.nodes.get("Principled BSDF")
if bsdf_metal:
    bsdf_metal.inputs['Base Color'].default_value = (0.65, 0.67, 0.70, 1.0)
    bsdf_metal.inputs['Metallic'].default_value = 0.95
    bsdf_metal.inputs['Roughness'].default_value = 0.20

# ---------------------------------------------------------
# 3. Bookcase Dimensions & Geometry Setup
# ---------------------------------------------------------
W = 0.70        # Total width (m)
D = 0.30        # Total depth (m)
H = 0.95        # Total height (m)
T = 0.018       # Panel thickness (18mm)
T_back = 0.006  # Back panel thickness (6mm)
H_base = 0.06   # Kickboard height (60mm)

root = bpy.data.objects.new("Bookcase", None)
bpy.context.collection.objects.link(root)

def create_box_panel(name, size, loc, material=mat_white):
    """Creates a non-overlapping panel mesh with subtle bevels."""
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
    bev.width = 0.001
    bev.segments = 2
    bev.limit_method = 'ANGLE'
    bev.angle_limit = math.radians(40)

    return obj

# ---------------------------------------------------------
# 4. Construct Frame Panels (Non-Intersecting Joinery)
# ---------------------------------------------------------
# Top panel rests ON TOP of side panels
top_z = H / 2.0 - T / 2.0
top_panel = create_box_panel("Top_Panel", (W, D, T), (0, 0, top_z))

# Side panels sit beneath top panel down to floor
side_h = H - T
side_z = -T / 2.0
left_x = -W / 2.0 + T / 2.0
right_x = W / 2.0 - T / 2.0
left_panel = create_box_panel("Side_Panel_Left", (T, D, side_h), (left_x, 0, side_z))
right_panel = create_box_panel("Side_Panel_Right", (T, D, side_h), (right_x, 0, side_z))

# Interior width between side panels
inner_w = W - 2 * T

# Bottom panel (fixed shelf above plinth)
bottom_z = -H / 2.0 + H_base + T / 2.0
inner_d = D - T_back
bottom_panel = create_box_panel("Bottom_Panel", (inner_w, inner_d, T), (0, -T_back / 2.0, bottom_z))

# Front Kickboard / Plinth
plinth_z = -H / 2.0 + H_base / 2.0
plinth_y = -D / 2.0 + T / 2.0
plinth = create_box_panel("Plinth", (inner_w, T, H_base), (0, plinth_y, plinth_z))

# Rear Backing Panel
back_h = H - T - H_base
back_z = -H / 2.0 + H_base + back_h / 2.0
back_y = D / 2.0 - T_back / 2.0
back_panel = create_box_panel("Back_Panel", (inner_w, T_back, back_h), (0, back_y, back_z))

# ---------------------------------------------------------
# 5. Mounting Pin Holes Grid
# ---------------------------------------------------------
hole_radius = 0.004   # 8mm diameter pin hole
hole_depth = 0.006    # Cavity depth
y_front = -D / 2.0 + 0.06
y_back = D / 2.0 - T_back - 0.05

z_min = -H / 2.0 + H_base + T + 0.06
z_max = H / 2.0 - T - 0.06

hole_z_list = []
z_curr = z_min
while z_curr <= z_max:
    hole_z_list.append(round(z_curr, 4))
    z_curr += 0.032

bm_holes = bmesh.new()
for is_left in [True, False]:
    x_inner = (-W / 2.0 + T) if is_left else (W / 2.0 - T)
    dir_x = 1.0 if is_left else -1.0
    
    for hz in hole_z_list:
        for hy in [y_front, y_back]:
            rot = mathutils.Matrix.Rotation(math.pi / 2.0, 4, 'Y')
            loc = mathutils.Matrix.Translation((x_inner + dir_x * (hole_depth / 2.0 - 0.0005), hy, hz))
            bmesh.ops.create_cone(
                bm_holes,
                cap_ends=True,
                segments=12,
                radius1=hole_radius,
                radius2=hole_radius,
                depth=hole_depth,
                matrix=loc @ rot
            )

mesh_holes = bpy.data.meshes.new("MountingHoles_Mesh")
bm_holes.to_mesh(mesh_holes)
bm_holes.free()

obj_holes = bpy.data.objects.new("MountingHoles", mesh_holes)
obj_holes.parent = root
obj_holes.data.materials.append(mat_hole)
bpy.context.collection.objects.link(obj_holes)

# ---------------------------------------------------------
# 6. Adjustable Shelves and Support Pegs
# ---------------------------------------------------------
n_holes = len(hole_z_list)
shelf_indices = [int(n_holes * 0.33), int(n_holes * 0.66)]

shelf_w = inner_w - 0.002
shelf_d = inner_d - 0.005
shelf_y = -T_back / 2.0

for i, h_idx in enumerate(shelf_indices):
    hz = hole_z_list[h_idx]
    shelf_z = hz + hole_radius + T / 2.0
    
    # Shelf panel
    create_box_panel(f"Shelf_{i+1}", (shelf_w, shelf_d, T), (0, shelf_y, shelf_z))
    
    # Metal support pins underneath
    bm_pegs = bmesh.new()
    for is_left in [True, False]:
        x_inner = (-W / 2.0 + T) if is_left else (W / 2.0 - T)
        peg_dir = 1.0 if is_left else -1.0
        
        for hy in [y_front, y_back]:
            rot = mathutils.Matrix.Rotation(math.pi / 2.0, 4, 'Y')
            loc = mathutils.Matrix.Translation((x_inner - peg_dir * 0.003, hy, hz))
            bmesh.ops.create_cone(
                bm_pegs,
                cap_ends=True,
                segments=12,
                radius1=0.0035,
                radius2=0.0035,
                depth=0.008,
                matrix=loc @ rot
            )
            
    mesh_pegs = bpy.data.meshes.new(f"ShelfPegs_{i+1}_Mesh")
    bm_pegs.to_mesh(mesh_pegs)
    bm_pegs.free()
    
    obj_pegs = bpy.data.objects.new(f"ShelfPegs_{i+1}", mesh_pegs)
    obj_pegs.parent = root
    obj_pegs.data.materials.append(mat_metal)
    bpy.context.collection.objects.link(obj_pegs)