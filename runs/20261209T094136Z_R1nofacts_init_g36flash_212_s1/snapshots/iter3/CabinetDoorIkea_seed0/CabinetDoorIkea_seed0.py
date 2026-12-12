import bpy
import math

# Clear default scene objects
if bpy.context.object and bpy.context.object.mode != 'OBJECT':
    bpy.ops.object.mode_set(mode='OBJECT')
bpy.ops.object.select_all(action='SELECT')
bpy.ops.object.delete(use_global=False)

# Cabinet Door Parameters (Tall narrow IKEA PAX / METOD style panel)
width = 0.40        # 40 cm wide
height = 2.00       # 200 cm tall
thickness = 0.018   # 18 mm thin profile

# 1. Create Base Door Mesh
bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0, 0, height / 2.0))
door = bpy.context.active_object
door.name = "IKEA_Cabinet_Door_Panel"
door.scale = (width, thickness, height)
bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)

# 2. Create Realistic Back-Side Hinge Recesses (35mm Euro-hinge cups)
# Back face is at Y = -thickness / 2 (-0.009). Front face is at Y = +0.009.
# Cutters must stay strictly within back side (depth 12.5mm) without penetrating front face.
cutters = []
hinge_z_positions = [0.15, 0.70, 1.30, 1.85]  # Standard 4-hinge pattern for 2m door
hinge_x = -width / 2.0 + 0.0215               # 21.5mm from left edge to center
hinge_y_back = -thickness / 2.0                # Back face plane (-0.009)

for z in hinge_z_positions:
    # Hinge Cup (35mm diameter = 0.0175m radius, 12.5mm depth)
    # Cutter extends from Y = -0.012 (slightly outside back face) to Y = +0.0035 (12.5mm inside door)
    cup_depth = 0.0155
    cup_y_center = hinge_y_back + (0.0125 / 2.0) - 0.0015
    bpy.ops.mesh.primitive_cylinder_add(
        radius=0.0175,
        depth=cup_depth,
        vertices=32,
        location=(hinge_x, cup_y_center, z)
    )
    cup = bpy.context.active_object
    cup.rotation_euler = (math.pi / 2, 0, 0)
    cutters.append(cup)

    # Screw Mounting Pilot Holes (2 per hinge, 5mm diameter = 0.0025m radius, 10mm depth)
    screw_depth = 0.013
    screw_y_center = hinge_y_back + (0.010 / 2.0) - 0.0015
    for side in [-1, 1]:
        bpy.ops.mesh.primitive_cylinder_add(
            radius=0.0025,
            depth=screw_depth,
            vertices=16,
            location=(hinge_x + 0.0095, screw_y_center, z + side * 0.0225)
        )
        screw = bpy.context.active_object
        screw.rotation_euler = (math.pi / 2, 0, 0)
        cutters.append(screw)

# Join all cutters into one object
bpy.ops.object.select_all(action='DESELECT')
for c in cutters:
    c.select_set(True)
bpy.context.view_layer.objects.active = cutters[0]
bpy.ops.object.join()
cutter_obj = bpy.context.active_object

# Perform Boolean Difference
bool_mod = door.modifiers.new(name="Hinge_Recesses", type='BOOLEAN')
bool_mod.object = cutter_obj
bool_mod.operation = 'DIFFERENCE'
bool_mod.solver = 'EXACT'

bpy.context.view_layer.objects.active = door
bpy.ops.object.modifier_apply(modifier="Hinge_Recesses")

# Delete temporary cutter object
bpy.ops.object.select_all(action='DESELECT')
cutter_obj.select_set(True)
bpy.ops.object.delete()

# 3. Add Micro-Bevel for Clean Crisp Edge Banding
bevel_mod = door.modifiers.new(name="Edge_Banding_Bevel", type='BEVEL')
bevel_mod.width = 0.0015  # 1.5mm subtle rounded edge typical of IKEA ABS edges
bevel_mod.segments = 3
bevel_mod.limit_method = 'ANGLE'
bevel_mod.angle_limit = math.radians(60)
bevel_mod.harden_normals = True

bpy.context.view_layer.objects.active = door
bpy.ops.object.modifier_apply(modifier="Edge_Banding_Bevel")

# 4. Add Corner Rubber Dampeners / Bumpers on the Back
bumpers = []
bumper_positions = [
    (width / 2.0 - 0.015, -thickness / 2.0 - 0.001, 0.015),
    (-width / 2.0 + 0.015, -thickness / 2.0 - 0.001, 0.015),
    (width / 2.0 - 0.015, -thickness / 2.0 - 0.001, height - 0.015),
    (-width / 2.0 + 0.015, -thickness / 2.0 - 0.001, height - 0.015),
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

# 5. Set Smooth Shading and Apply Weighted Normals for Flat Surface Fidelity
bpy.ops.object.shade_smooth()

# Weighted Normal modifier guarantees that large flat panel faces stay completely flat
# and free of diagonal triangulation shading artifacts from boolean cutouts.
wn_mod = door.modifiers.new(name="Weighted_Normal", type='WEIGHTED_NORMAL')
wn_mod.keep_sharp = True
wn_mod.weight = 50

bpy.ops.object.modifier_apply(modifier="Weighted_Normal")

# 6. Create Pale Cream-Beige Glossy Material
mat = bpy.data.materials.new(name="Pale_Cream_Beige_Glossy")
mat.use_nodes = True
nodes = mat.node_tree.nodes
bsdf = nodes.get("Principled BSDF")

if bsdf:
    # Pale Cream-Beige Color RGB
    bsdf.inputs["Base Color"].default_value = (0.93, 0.90, 0.84, 1.0)
    # High gloss finish
    bsdf.inputs["Roughness"].default_value = 0.12

door.data.materials.append(mat)

# Final Selection
bpy.ops.object.select_all(action='DESELECT')
door.select_set(True)
bpy.context.view_layer.objects.active = door
