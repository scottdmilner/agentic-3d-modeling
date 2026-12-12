import bpy
import math

# Clear default scene
if bpy.context.object and bpy.context.object.mode != 'OBJECT':
    bpy.ops.object.mode_set(mode='OBJECT')
bpy.ops.object.select_all(action='SELECT')
bpy.ops.object.delete(use_global=False)

# ----------------------------------------------------
# Parameters (IKEA cabinet door: 40cm x 200cm x 1.8cm)
# ----------------------------------------------------
width = 0.40
height = 2.00
thickness = 0.018

# 1. Create Main Door Slab
bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0, 0, 0))
door = bpy.context.active_object
door.name = "IKEA_Cabinet_Door"
door.scale = (width, thickness, height)
bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)

# 2. Hinge Recesses on BACK FACE ONLY (Blind holes)
# Back face is at Y = -thickness / 2 (-0.009)
# Hinge cup diameter = 35mm (radius 0.0175m), depth = 0.011m (leaves 7mm solid on front)
cutters = []
hinge_z_coords = [-0.85, -0.30, 0.30, 0.85]  # Relative to center origin
hinge_x = -width / 2.0 + 0.0225              # 22.5mm from left edge

for z in hinge_z_coords:
    # Hinge cup cutter (placed on back side)
    cup_depth = 0.011
    cup_y = -thickness / 2.0 + (cup_depth / 2.0) - 0.0001
    bpy.ops.mesh.primitive_cylinder_add(
        radius=0.0175,
        depth=cup_depth + 0.001,
        vertices=32,
        location=(hinge_x, cup_y, z)
    )
    cup = bpy.context.active_object
    cup.rotation_euler = (math.pi / 2, 0, 0)
    cutters.append(cup)

    # Pilot screw holes (depth 0.008m, radius 0.002m)
    for z_offset in [-0.0225, 0.0225]:
        bpy.ops.mesh.primitive_cylinder_add(
            radius=0.002,
            depth=0.008,
            vertices=16,
            location=(hinge_x + 0.0095, -thickness / 2.0 + 0.004, z + z_offset)
        )
        screw = bpy.context.active_object
        screw.rotation_euler = (math.pi / 2, 0, 0)
        cutters.append(screw)

# Combine cutters and subtract
bpy.ops.object.select_all(action='DESELECT')
for c in cutters:
    c.select_set(True)
bpy.context.view_layer.objects.active = cutters[0]
bpy.ops.object.join()
cutter_obj = bpy.context.active_object

bool_mod = door.modifiers.new(name="Hinge_Recesses", type='BOOLEAN')
bool_mod.object = cutter_obj
bool_mod.operation = 'DIFFERENCE'
bool_mod.solver = 'EXACT'

bpy.context.view_layer.objects.active = door
bpy.ops.object.modifier_apply(modifier="Hinge_Recesses")

bpy.ops.object.select_all(action='DESELECT')
cutter_obj.select_set(True)
bpy.ops.object.delete()

# 3. Corner Rubber Bumpers (Back face corners)
bumpers = []
bumper_positions = [
    (width/2.0 - 0.015, -thickness/2.0 - 0.001, height/2.0 - 0.015),
    (-width/2.0 + 0.015, -thickness/2.0 - 0.001, height/2.0 - 0.015),
    (width/2.0 - 0.015, -thickness/2.0 - 0.001, -height/2.0 + 0.015),
    (-width/2.0 + 0.015, -thickness/2.0 - 0.001, -height/2.0 + 0.015),
]

for pos in bumper_positions:
    bpy.ops.mesh.primitive_cylinder_add(
        radius=0.004,
        depth=0.002,
        vertices=16,
        location=pos
    )
    bmp = bpy.context.active_object
    bmp.rotation_euler = (math.pi / 2, 0, 0)
    bumpers.append(bmp)

bpy.ops.object.select_all(action='DESELECT')
for b in bumpers:
    b.select_set(True)
door.select_set(True)
bpy.context.view_layer.objects.active = door
bpy.ops.object.join()

# 4. Bevel Modifier for Edge Banding & Crisp Highlights
bevel_mod = door.modifiers.new(name="Bevel", type='BEVEL')
bevel_mod.width = 0.0012
bevel_mod.segments = 3
bevel_mod.limit_method = 'ANGLE'
bevel_mod.angle_limit = math.radians(60)
bevel_mod.harden_normals = True

bpy.ops.object.modifier_apply(modifier="Bevel")
bpy.ops.object.shade_smooth()

# 5. Pale Cream-Beige Glossy Material
mat = bpy.data.materials.new(name="Cream_Beige_Glossy")
mat.use_nodes = True
nodes = mat.node_tree.nodes
bsdf = nodes.get("Principled BSDF")

if bsdf:
    # Warm pale cream-beige
    bsdf.inputs["Base Color"].default_value = (0.92, 0.88, 0.81, 1.0)
    bsdf.inputs["Roughness"].default_value = 0.10

door.data.materials.append(mat)

# Final selection check
bpy.ops.object.select_all(action='DESELECT')
door.select_set(True)
bpy.context.view_layer.objects.active = door