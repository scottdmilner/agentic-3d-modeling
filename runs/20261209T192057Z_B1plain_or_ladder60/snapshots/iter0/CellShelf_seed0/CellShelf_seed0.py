import bpy
import bmesh
import math
from mathutils import Vector, Euler

# Clear all existing mesh objects and scene defaults
bpy.ops.wm.read_factory_settings(use_empty=True)

scene = bpy.context.scene
collection = scene.collection

# -----------------------------------------------------------------------------
# Parameters for Wide Rectangular Cell Shelf Unit
# -----------------------------------------------------------------------------
cols = 6               # Number of horizontal cell columns
rows = 3               # Number of vertical cell rows
total_w = 2.40         # Overall unit width (meters)
total_h = 1.35         # Overall unit height (meters)
depth = 0.36           # Unit depth (meters)

plinth_h = 0.05        # Recessed base plinth height
frame_t = 0.032        # Outer frame panel thickness
grid_t = 0.022         # Main grid shelf & divider thickness
cross_t = 0.014        # Diagonal X-divider board thickness
cross_recess = 0.012   # Front/back recess setback for diagonal dividers

# Computed inner dimensions
frame_h = total_h - plinth_h
inner_w = total_w - 2 * frame_t
inner_h = frame_h - 2 * frame_t

cell_w = (inner_w - (cols - 1) * grid_t) / cols
cell_h = (inner_h - (rows - 1) * grid_t) / rows

# -----------------------------------------------------------------------------
# Materials Setup (Light Wood & Dark Metal accents)
# -----------------------------------------------------------------------------
def create_wood_material():
    mat = bpy.data.materials.new(name="LightWood")
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    bsdf = nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs['Base Color'].default_value = (0.82, 0.68, 0.50, 1.0)
        bsdf.inputs['Roughness'].default_value = 0.35
    return mat

def create_metal_material():
    mat = bpy.data.materials.new(name="DarkMetal")
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    bsdf = nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs['Base Color'].default_value = (0.12, 0.12, 0.14, 1.0)
        bsdf.inputs['Metallic'].default_value = 0.85
        bsdf.inputs['Roughness'].default_value = 0.30
    return mat

wood_mat = create_wood_material()
metal_mat = create_metal_material()

# -----------------------------------------------------------------------------
# Helper Function for Primitive Box Creation
# -----------------------------------------------------------------------------
created_objects = []

def add_box(name, size, location, rotation=(0, 0, 0), material=wood_mat):
    mesh = bpy.data.meshes.new(name + "_mesh")
    obj = bpy.data.objects.new(name, mesh)
    
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    
    sx, sy, sz = size
    for v in bm.verts:
        v.co.x *= sx
        v.co.y *= sy
        v.co.z *= sz
        
    bm.to_mesh(mesh)
    bm.free()
    
    obj.location = location
    obj.rotation_euler = rotation
    
    if material:
        obj.data.materials.append(material)
        
    collection.objects.link(obj)
    created_objects.append(obj)
    return obj

# -----------------------------------------------------------------------------
# Geometry Generation
# -----------------------------------------------------------------------------

# 1. Base Plinth (recessed platform)
plinth_w = total_w - 0.08
plinth_d = depth - 0.05
add_box("Plinth", (plinth_w, plinth_d, plinth_h), (0, 0, plinth_h / 2))

# 2. Outer Rectangular Frame
# Bottom board
add_box("Frame_Bottom", (total_w, depth, frame_t), (0, 0, plinth_h + frame_t / 2))

# Top board
add_box("Frame_Top", (total_w, depth, frame_t), (0, 0, total_h - frame_t / 2))

# Left side panel
add_box("Frame_Left", (frame_t, depth, frame_h - 2 * frame_t), 
        (-total_w / 2 + frame_t / 2, 0, plinth_h + frame_h / 2))

# Right side panel
add_box("Frame_Right", (frame_t, depth, frame_h - 2 * frame_t), 
        (total_w / 2 - frame_t / 2, 0, plinth_h + frame_h / 2))

# 3. Horizontal Grid Shelves
for r in range(1, rows):
    z_pos = plinth_h + frame_t + r * cell_h + (r - 0.5) * grid_t
    add_box(f"Shelf_H_{r}", (inner_w, depth, grid_t), (0, 0, z_pos))

# 4. Vertical Grid Dividers
for r in range(rows):
    z_center = plinth_h + frame_t + r * (cell_h + grid_t) + cell_h / 2
    for c in range(1, cols):
        x_pos = -total_w / 2 + frame_t + c * cell_w + (c - 0.5) * grid_t
        add_box(f"Divider_V_{r}_{c}", (grid_t, depth, cell_h), (x_pos, 0, z_center))

# 5. Diagonal Cross Dividers inside every cell (X-shape)
angle = math.atan2(cell_h, cell_w)
diag_len = math.sqrt(cell_w**2 + cell_h**2) - 0.006  # Clean corner fitting
cross_d = depth - 2 * cross_recess

arm_len = (diag_len - cross_t) / 2
arm_offset = (diag_len + cross_t) / 4

for r in range(rows):
    cz = plinth_h + frame_t + r * (cell_h + grid_t) + cell_h / 2
    for c in range(cols):
        cx = -total_w / 2 + frame_t + c * (cell_w + grid_t) + cell_w / 2
        
        # Continuous primary diagonal (Bottom-Left to Top-Right)
        add_box(
            f"Cross_Main_{r}_{c}",
            (diag_len, cross_d, cross_t),
            (cx, 0, cz),
            rotation=(0, -angle, 0)
        )
        
        # Interlocking upper arm (Center to Top-Left)
        arm1_cx = cx - arm_offset * math.cos(angle)
        arm1_cz = cz + arm_offset * math.sin(angle)
        add_box(
            f"Cross_Arm1_{r}_{c}",
            (arm_len, cross_d, cross_t),
            (arm1_cx, 0, arm1_cz),
            rotation=(0, angle, 0)
        )
        
        # Interlocking lower arm (Center to Bottom-Right)
        arm2_cx = cx + arm_offset * math.cos(angle)
        arm2_cz = cz - arm_offset * math.sin(angle)
        add_box(
            f"Cross_Arm2_{r}_{c}",
            (arm_len, cross_d, cross_t),
            (arm2_cx, 0, arm2_cz),
            rotation=(0, angle, 0)
        )

# 6. Rear Reinforcement Support Slats
back_slat_h = 0.06
back_slat_t = 0.015
back_y = -depth / 2 + back_slat_t / 2

for z_ratio in [0.33, 0.67]:
    slat_z = plinth_h + frame_h * z_ratio
    add_box(
        "BackSlat",
        (inner_w, back_slat_t, back_slat_h),
        (0, back_y, slat_z)
    )

# 7. Corner Metal Joinery Hardware (Rear brackets)
bracket_size = 0.04
bracket_t = 0.004

bracket_positions = [
    (-total_w / 2 + frame_t + bracket_size / 2, plinth_h + frame_t + bracket_size / 2),
    (total_w / 2 - frame_t - bracket_size / 2, plinth_h + frame_t + bracket_size / 2),
    (-total_w / 2 + frame_t + bracket_size / 2, total_h - frame_t - bracket_size / 2),
    (total_w / 2 - frame_t - bracket_size / 2, total_h - frame_t - bracket_size / 2),
]

for i, (bx, bz) in enumerate(bracket_positions):
    add_box(
        f"Bracket_{i}",
        (bracket_size, bracket_t, bracket_size),
        (bx, back_y, bz),
        material=metal_mat
    )

# -----------------------------------------------------------------------------
# Consolidation & Finishing
# -----------------------------------------------------------------------------
bpy.ops.object.select_all(action='DESELECT')
for obj in created_objects:
    obj.select_set(True)

main_obj = created_objects[0]
bpy.context.view_layer.objects.active = main_obj
bpy.ops.object.join()

main_obj.name = "Wide_Cell_Shelf_Unit"

# Bevel modifier for smooth realism on board edges
bevel_mod = main_obj.modifiers.new(name="Bevel", type='BEVEL')
bevel_mod.width = 0.002
bevel_mod.segments = 2
bevel_mod.limit_method = 'ANGLE'
bevel_mod.angle_limit = math.radians(30)
bevel_mod.use_clamp_overlap = True
bevel_mod.harden_normals = True

# Smooth shading via standard operator
bpy.ops.object.shade_smooth()
try:
    bpy.ops.object.shade_smooth_by_angle(angle=math.radians(40))
except AttributeError:
    pass
