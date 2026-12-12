import bpy
import bmesh
import math
from mathutils import Vector, Matrix

# ---------------------------------------------------------
# Clear Scene
# ---------------------------------------------------------
bpy.ops.object.select_all(action='SELECT')
bpy.ops.object.delete(confirm=False)

for block in bpy.data.meshes:
    bpy.data.meshes.remove(block)
for block in bpy.data.materials:
    bpy.data.materials.remove(block)

# ---------------------------------------------------------
# Materials Setup
# ---------------------------------------------------------
# Clean White Finish
mat_white = bpy.data.materials.new(name="Clean_White_Finish")
mat_white.use_nodes = True
nodes = mat_white.node_tree.nodes
bsdf = nodes.get("Principled BSDF")
if bsdf:
    bsdf.inputs["Base Color"].default_value = (0.95, 0.95, 0.95, 1.0)
    bsdf.inputs["Roughness"].default_value = 0.22

# Metallic Shelf Support Pins
mat_metal = bpy.data.materials.new(name="Shelf_Pin_Metal")
mat_metal.use_nodes = True
nodes_m = mat_metal.node_tree.nodes
bsdf_m = nodes_m.get("Principled BSDF")
if bsdf_m:
    bsdf_m.inputs["Base Color"].default_value = (0.75, 0.75, 0.77, 1.0)
    bsdf_m.inputs["Metallic"].default_value = 0.95
    bsdf_m.inputs["Roughness"].default_value = 0.15

# ---------------------------------------------------------
# Helper Functions for BMesh
# ---------------------------------------------------------
def add_block(bm, min_pt, max_pt):
    x0, y0, z0 = min_pt
    x1, y1, z1 = max_pt
    cx, cy, cz = (x0 + x1) * 0.5, (y0 + y1) * 0.5, (z0 + z1) * 0.5
    sx, sy, sz = abs(x1 - x0), abs(y1 - y0), abs(z1 - z0)
    mat = Matrix.Translation((cx, cy, cz)) @ Matrix.Diagonal((sx, sy, sz, 1.0))
    res = bmesh.ops.create_cube(bm, size=1.0, matrix=mat)
    return res['verts']

def add_cylinder(bm, center, radius, height, axis='Z', segments=16):
    if axis == 'X':
        rot = Matrix.Rotation(math.radians(90), 4, 'Y')
    elif axis == 'Y':
        rot = Matrix.Rotation(math.radians(90), 4, 'X')
    else:
        rot = Matrix.Identity(4)
    mat = Matrix.Translation(center) @ rot
    res = bmesh.ops.create_cone(
        bm,
        cap_ends=True,
        cap_tris=False,
        segments=segments,
        radius1=radius,
        radius2=radius,
        depth=height,
        matrix=mat
    )
    return res['verts']

# ---------------------------------------------------------
# Bookshelf Parameters
# ---------------------------------------------------------
W = 0.90         # Main frame width (m)
D = 0.32         # Main frame depth (m)
H = 2.05         # Main height (m)
T = 0.022        # Panel thickness (22mm)
B = 0.008        # Back panel thickness (8mm)
PLINTH_H = 0.08  # Height of base plinth / toe kick (m)
NUM_TIERS = 5    # 5 tiers => 4 intermediate shelves

bm_main = bmesh.new()
bm_pins = bmesh.new()

# 1. Side Panels (Left & Right)
add_block(bm_main, (-W/2, -D/2, 0.0), (-W/2 + T, D/2, H))
add_block(bm_main, (W/2 - T, -D/2, 0.0), (W/2, D/2, H))

# 2. Plinth / Toe Kick
# Front kickplate (recessed by 2cm)
add_block(bm_main, (-W/2 + T, D/2 - 0.03, 0.0), (W/2 - T, D/2 - 0.03 + T, PLINTH_H))
# Rear support rail
add_block(bm_main, (-W/2 + T, -D/2 + B, 0.0), (W/2 - T, -D/2 + B + T, PLINTH_H))

# 3. Bottom Shelf Surface Board
add_block(bm_main, (-W/2 + T, -D/2 + B, PLINTH_H), (W/2 - T, D/2, PLINTH_H + T))

# 4. Top Structural Panel
add_block(bm_main, (-W/2 + T, -D/2 + B, H - T), (W/2 - T, D/2, H))

# 5. Decorative Top Cap / Crown Molding
# Lower molding step
add_block(bm_main, (-W/2 - 0.012, -D/2 - 0.012, H), (W/2 + 0.012, D/2 + 0.012, H + 0.014))
# Upper top crown slab
add_block(bm_main, (-W/2 - 0.026, -D/2 - 0.026, H + 0.014), (W/2 + 0.026, D/2 + 0.026, H + 0.036))

# 6. Back Panel & Beadboard Detail
add_block(bm_main, (-W/2 + T, -D/2, PLINTH_H), (W/2 - T, -D/2 + B, H))

num_beads = 8
inner_w = W - 2 * T
bead_spacing = inner_w / (num_beads + 1)
for i in range(1, num_beads + 1):
    bx = -W/2 + T + i * bead_spacing
    add_block(bm_main, (bx - 0.002, -D/2 + B, PLINTH_H + 0.005), (bx + 0.002, -D/2 + B + 0.0025, H - T - 0.005))

# 7. Intermediate Shelves & Support Pins
z_start = PLINTH_H + T
z_end = H - T
step = (z_end - z_start) / NUM_TIERS

y_pin_rear = -D/2 + B + 0.065
y_pin_front = D/2 - 0.065

for k in range(1, NUM_TIERS):
    z_top = z_start + k * step
    z_bot = z_top - T
    
    # Main shelf board
    add_block(bm_main, (-W/2 + T + 0.001, -D/2 + B + 0.003, z_bot), (W/2 - T - 0.001, D/2 - 0.005, z_top))
    
    # Shelf front lip trim
    add_block(bm_main, (-W/2 + T, D/2 - 0.014, z_bot - 0.004), (W/2 - T, D/2, z_top))
    
    # Metal support pins under shelf corners
    z_pin = z_bot - 0.004
    pin_r = 0.004
    pin_len = 0.016
    
    add_cylinder(bm_pins, (-W/2 + T + pin_len*0.5 - 0.002, y_pin_front, z_pin), pin_r, pin_len, axis='X')
    add_cylinder(bm_pins, (-W/2 + T + pin_len*0.5 - 0.002, y_pin_rear, z_pin), pin_r, pin_len, axis='X')
    add_cylinder(bm_pins, (W/2 - T - pin_len*0.5 + 0.002, y_pin_front, z_pin), pin_r, pin_len, axis='X')
    add_cylinder(bm_pins, (W/2 - T - pin_len*0.5 + 0.002, y_pin_rear, z_pin), pin_r, pin_len, axis='X')

# 8. Shelf Adjustment Holes on Inside Side Faces
hole_z = PLINTH_H + 0.04
while hole_z < H - 0.04:
    hole_r = 0.0025
    hole_d = 0.003
    
    add_cylinder(bm_main, (-W/2 + T - hole_d*0.5, y_pin_front, hole_z), hole_r, hole_d, axis='X')
    add_cylinder(bm_main, (-W/2 + T - hole_d*0.5, y_pin_rear, hole_z), hole_r, hole_d, axis='X')
    add_cylinder(bm_main, (W/2 - T + hole_d*0.5, y_pin_front, hole_z), hole_r, hole_d, axis='X')
    add_cylinder(bm_main, (W/2 - T + hole_d*0.5, y_pin_rear, hole_z), hole_r, hole_d, axis='X')
    
    hole_z += 0.032

# ---------------------------------------------------------
# Build Mesh Objects
# ---------------------------------------------------------
bmesh.ops.recalc_face_normals(bm_main, faces=bm_main.faces)
bmesh.ops.recalc_face_normals(bm_pins, faces=bm_pins.faces)

# Main Bookshelf Object
mesh_main = bpy.data.meshes.new("Bookshelf_Mesh")
bm_main.to_mesh(mesh_main)
bm_main.free()
obj_main = bpy.data.objects.new("Bookshelf", mesh_main)
bpy.context.collection.objects.link(obj_main)
obj_main.data.materials.append(mat_white)

# Pins Object
mesh_pins = bpy.data.meshes.new("Shelf_Pins_Mesh")
bm_pins.to_mesh(mesh_pins)
bm_pins.free()
obj_pins = bpy.data.objects.new("Shelf_Pins", mesh_pins)
bpy.context.collection.objects.link(obj_pins)
obj_pins.data.materials.append(mat_metal)

# ---------------------------------------------------------
# Add Bevel Modifier to Main Frame
# ---------------------------------------------------------
bpy.context.view_layer.objects.active = obj_main
mod_bevel = obj_main.modifiers.new(name="Bevel", type='BEVEL')
mod_bevel.width = 0.0018
mod_bevel.segments = 2
mod_bevel.limit_method = 'ANGLE'
mod_bevel.angle_limit = math.radians(35)

for poly in mesh_pins.polygons:
    poly.use_smooth = True