import bpy
import bmesh
import math
import mathutils

# ---------------------------------------------------------
# 1. Clear Existing Scene Geometry and Materials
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
# Clean White Matte Laminate for outer box and shelves
mat_white = bpy.data.materials.new(name="CleanWhiteLaminate")
mat_white.use_nodes = True
bsdf_white = mat_white.node_tree.nodes.get("Principled BSDF")
if bsdf_white:
    bsdf_white.inputs['Base Color'].default_value = (0.95, 0.95, 0.95, 1.0)
    bsdf_white.inputs['Roughness'].default_value = 0.25

# Back panel interior white
mat_back = bpy.data.materials.new(name="BackPanelWhite")
mat_back.use_nodes = True
bsdf_back = mat_back.node_tree.nodes.get("Principled BSDF")
if bsdf_back:
    bsdf_back.inputs['Base Color'].default_value = (0.91, 0.91, 0.91, 1.0)
    bsdf_back.inputs['Roughness'].default_value = 0.35

# Metallic Material for Shelf Pegs and Mounting Brackets
mat_metal = bpy.data.materials.new(name="MetalHardware")
mat_metal.use_nodes = True
bsdf_metal = mat_metal.node_tree.nodes.get("Principled BSDF")
if bsdf_metal:
    bsdf_metal.inputs['Base Color'].default_value = (0.82, 0.82, 0.84, 1.0)
    bsdf_metal.inputs['Metallic'].default_value = 0.95
    bsdf_metal.inputs['Roughness'].default_value = 0.18

# ---------------------------------------------------------
# 3. Dimensions & Parametric Setup
# ---------------------------------------------------------
# Bookcase overall dimensions (Meters)
W = 0.80       # Total width
D = 0.30       # Total depth
H = 1.20       # Total height
T = 0.018      # Main panel board thickness (18mm)
T_back = 0.005 # Backing panel thickness (5mm)
H_plinth = 0.07# Base kickboard height

# Root object for hierarchy
root_obj = bpy.data.objects.new("Bookcase", None)
bpy.context.collection.objects.link(root_obj)

# Helper function to create rectangular panel objects
def create_panel(name, size, location, material=mat_white, bevel_width=0.0015):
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
        bev.limit_method = 'NONE'

    return obj

# ---------------------------------------------------------
# 4. Construct Outer Shell & Structure
# ---------------------------------------------------------
# Side Panels (Left & Right)
left_x = -W/2 + T/2
right_x = W/2 - T/2
side_size = (T, D, H)
side_z = H / 2.0

left_panel = create_panel("Side_Panel_Left", side_size, (left_x, 0, side_z))
right_panel = create_panel("Side_Panel_Right", side_size, (right_x, 0, side_z))

# Top Panel (Overlaps side panels)
top_size = (W, D, T)
top_z = H - T/2
top_panel = create_panel("Top_Panel", top_size, (0, 0, top_z))

# Bottom Panel (Sits above plinth between side panels)
inner_w = W - 2*T
bottom_depth = D - T_back
bottom_y = -T_back / 2.0
bottom_z = H_plinth + T/2
bottom_panel = create_panel("Bottom_Panel", (inner_w, bottom_depth, T), (0, bottom_y, bottom_z))

# Plinth / Base Kickboard (Recessed slightly at front)
plinth_depth = 0.018
plinth_y = -D/2 + 0.015
plinth_z = H_plinth / 2.0
plinth = create_panel("Base_Plinth", (inner_w, plinth_depth, H_plinth), (0, plinth_y, plinth_z))

# Back Panel (Fits inside back frame recess)
back_h = H - T - H_plinth
back_z = H_plinth + back_h/2.0
back_y = D/2 - T_back/2.0
back_panel = create_panel("Back_Panel", (inner_w, T_back, back_h), (0, back_y, back_z), material=mat_back, bevel_width=0.0005)

# ---------------------------------------------------------
# 5. Internal Mounting Holes (32mm Cabinet System Grid)
# ---------------------------------------------------------
hole_radius = 0.0028  # ~5.5mm diameter mounting hole
hole_depth = 0.010   # 10mm depth into side panels
hole_y_front = -0.07
hole_y_back = 0.07

# Calculate vertical grid of hole positions
z_min = H_plinth + T + 0.07
z_max = H - T - 0.07
hole_z_positions = []
z_curr = z_min
while z_curr <= z_max:
    hole_z_positions.append(round(z_curr, 4))
    z_curr += 0.032  # 32mm spacing standard

def apply_hole_grid(side_obj, is_left=True):
    bm = bmesh.new()
    inner_surface_x = (-W/2 + T) if is_left else (W/2 - T)
    direction = 1.0 if is_left else -1.0
    cutter_center_x = inner_surface_x + (direction * hole_depth / 2.0)

    for hz in hole_z_positions:
        for hy in [hole_y_front, hole_y_back]:
            matrix = mathutils.Matrix.Translation((cutter_center_x, hy, hz)) @ \
                     mathutils.Matrix.Rotation(math.pi/2, 4, 'Y')
            bmesh.ops.create_cone(
                bm,
                cap_ends=True,
                cap_triangles=False,
                segments=12,
                radius1=hole_radius,
                radius2=hole_radius,
                depth=hole_depth + 0.002,
                matrix=matrix
            )

    cutter_mesh = bpy.data.meshes.new("HoleCutterMesh")
    bm.to_mesh(cutter_mesh)
    bm.free()

    cutter_obj = bpy.data.objects.new("HoleCutter", cutter_mesh)
    bpy.context.collection.objects.link(cutter_obj)

    # Boolean difference
    mod = side_obj.modifiers.new(name="MountingHoles", type='BOOLEAN')
    mod.object = cutter_obj
    mod.operation = 'DIFFERENCE'
    mod.solver = 'FAST'

    bpy.context.view_layer.objects.active = side_obj
    bpy.ops.object.modifier_apply(modifier=mod.name)

    bpy.data.objects.remove(cutter_obj, do_unlink=True)

# Cut pin holes into both side panels
apply_hole_grid(left_panel, is_left=True)
apply_hole_grid(right_panel, is_left=False)

# ---------------------------------------------------------
# 6. Internal Shelves & Shelf Support Pegs
# ---------------------------------------------------------
# Select 3 hole heights for 3 internal shelves (dividing box into 4 compartments)
target_shelf_indices = [7, 15, 23]
shelf_depth = D - T_back - 0.015
shelf_y = (-D/2 + (D/2 - T_back - 0.015)) / 2.0
shelf_w = inner_w - 0.002  # Slight clearance gap

for shelf_idx, h_idx in enumerate(target_shelf_indices):
    hole_z = hole_z_positions[h_idx]
    
    # Shelf rests directly on top of the peg in this hole
    peg_radius = hole_radius
    shelf_bottom_z = hole_z + peg_radius
    shelf_z = shelf_bottom_z + T/2.0
    
    # Create Shelf
    shelf = create_panel(f"Shelf_{shelf_idx+1}", (shelf_w, shelf_depth, T), (0, shelf_y, shelf_z))
    
    # Create 4 Shelf Support Pegs (2 left, 2 right)
    for is_left in [True, False]:
        x_base = (-W/2 + T) if is_left else (W/2 - T)
        peg_dir = 1.0 if is_left else -1.0
        
        for hy in [hole_y_front, hole_y_back]:
            peg_bm = bmesh.new()
            # Inserted stem + support flat top collar
            stem_len = 0.008
            collar_len = 0.006
            collar_r = 0.0045
            
            # Stem (inside hole)
            m_stem = mathutils.Matrix.Translation((x_base + peg_dir * stem_len/2.0, hy, hole_z)) @ \
                     mathutils.Matrix.Rotation(math.pi/2, 4, 'Y')
            bmesh.ops.create_cone(peg_bm, cap_ends=True, cap_triangles=False, segments=10, 
                                  radius1=peg_radius*0.95, radius2=peg_radius*0.95, depth=stem_len, matrix=m_stem)
            
            # Collar (supporting shelf bottom)
            m_collar = mathutils.Matrix.Translation((x_base - peg_dir * collar_len/2.0, hy, hole_z)) @ \
                       mathutils.Matrix.Rotation(math.pi/2, 4, 'Y')
            bmesh.ops.create_cone(peg_bm, cap_ends=True, cap_triangles=False, segments=12, 
                                  radius1=collar_r, radius2=collar_r, depth=collar_len, matrix=m_collar)
            
            peg_mesh = bpy.data.meshes.new(f"Peg_Mesh_{shelf_idx}_{is_left}_{hy}")
            peg_bm.to_mesh(peg_mesh)
            peg_bm.free()
            
            peg_obj = bpy.data.objects.new(f"Shelf_Peg_{shelf_idx+1}", peg_mesh)
            peg_obj.parent = root_obj
            peg_obj.data.materials.append(mat_metal)
            bpy.context.collection.objects.link(peg_obj)

# ---------------------------------------------------------
# 7. Safety Wall Mounting Corner Brackets (Top Rear Corners)
# ---------------------------------------------------------
for side_sign in [-1, 1]:
    bracket_bm = bmesh.new()
    bmesh.ops.create_cube(bracket_bm, size=1.0)
    bmesh.ops.scale(bracket_bm, vec=(0.025, 0.025, 0.02), verts=bracket_bm.verts)
    
    bracket_mesh = bpy.data.meshes.new("WallBracketMesh")
    bracket_bm.to_mesh(bracket_mesh)
    bracket_bm.free()
    
    bracket_obj = bpy.data.objects.new("Wall_Mount_Bracket", bracket_mesh)
    bracket_x = side_sign * (inner_w/2.0 - 0.02)
    bracket_y = D/2.0 - T_back - 0.0125
    bracket_z = H - T - 0.01
    bracket_obj.location = (bracket_x, bracket_y, bracket_z)
    bracket_obj.parent = root_obj
    bracket_obj.data.materials.append(mat_metal)
    bpy.context.collection.objects.link(bracket_obj)

# ---------------------------------------------------------
# 8. Ensure Clean Final Orientation & Selection
# ---------------------------------------------------------
# Select all generated objects
for obj in bpy.context.collection.objects:
    obj.select_set(True)

bpy.context.view_layer.objects.active = root_obj
