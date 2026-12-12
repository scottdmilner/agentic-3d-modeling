import bpy
import mathutils
import math

# Clear default scene completely
for obj in list(bpy.data.objects):
    bpy.data.objects.remove(obj, do_unlink=True)
for mesh in list(bpy.data.meshes):
    bpy.data.meshes.remove(mesh)
for mat in list(bpy.data.materials):
    bpy.data.materials.remove(mat)

# 1. Create base box geometry for the rectangular cushion
bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0, 0, 0.06))
pillow = bpy.context.active_object
pillow.name = "Soft_Lavender_Pillow"

# Scale to realistic pillow dimensions (approx 70cm x 50cm x 10cm)
pillow.scale = (0.35, 0.25, 0.05)
bpy.ops.object.transform_apply(scale=True)

# Rounded corners before subdivision
bev = pillow.modifiers.new(name="Bevel", type='BEVEL')
bev.width = 0.04
bev.segments = 4
bpy.ops.object.modifier_apply(modifier="Bevel")

# High subdivision density to support detailed cloth physics simulation
sub = pillow.modifiers.new(name="Subsurf", type='SUBSURF')
sub.levels = 3
sub.render_levels = 3
bpy.ops.object.modifier_apply(modifier="Subsurf")

# 2. Setup temporary collision floor to give natural bottom flattening during sim
bpy.ops.mesh.primitive_plane_add(size=4.0, location=(0, 0, 0))
floor = bpy.context.active_object
floor.name = "TempFloor"
floor.modifiers.new(name="Collision", type='COLLISION')

# 3. Setup Cloth Simulation on Pillow (Inflation + Creasing)
bpy.context.view_layer.objects.active = pillow
pillow.select_set(True)

cloth = pillow.modifiers.new(name="Cloth", type='CLOTH')
cs = cloth.settings

# Internal pressure inflates the cushion while gravity settles it
cs.use_pressure = True
cs.uniform_pressure_force = 2.8
cs.mass = 0.18

# Mechanical properties tuned for soft fabric creasing
cs.tension_stiffness = 6.0
cs.compression_stiffness = 6.0
cs.shear_stiffness = 4.0
cs.bending_stiffness = 0.12

cs.tension_damping = 5.0
cs.compression_damping = 5.0
cs.shear_damping = 5.0
cs.bending_damping = 0.4

scene = bpy.context.scene
scene.use_gravity = True
scene.gravity = (0, 0, -3.5)

# Step frames forward to allow pressure to pump up and folds to settle organically
for frame in range(1, 32):
    scene.frame_set(frame)

# Freeze the simulated pillow shape
bpy.ops.object.modifier_apply(modifier="Cloth")

# Remove temporary collision plane
bpy.data.objects.remove(floor, do_unlink=True)

# 4. Add stitched edge piping around the perimeter seam
curve_data = bpy.data.curves.new(name="PipingCurve", type='CURVE')
curve_data.dimensions = '3D'
curve_data.bevel_depth = 0.005
curve_data.bevel_resolution = 3

spline = curve_data.splines.new('BEZIER')
piping_pts = [
    (0.33, 0.23, 0.045),
    (0.33, -0.23, 0.045),
    (-0.33, -0.23, 0.045),
    (-0.33, 0.23, 0.045)
]
spline.use_cyclic_u = True
spline.bezier_points.add(len(piping_pts) - 1)

for i, pt in enumerate(piping_pts):
    bp = spline.bezier_points[i]
    bp.co = pt
    bp.handle_left_type = 'AUTO'
    bp.handle_right_type = 'AUTO'

piping_obj = bpy.data.objects.new("Piping", curve_data)
bpy.context.collection.objects.link(piping_obj)

# Convert piping to mesh and join to main pillow object
bpy.context.view_layer.objects.active = piping_obj
piping_obj.select_set(True)
bpy.ops.object.convert(target='MESH')

pillow.select_set(True)
piping_obj.select_set(True)
bpy.context.view_layer.objects.active = pillow
bpy.ops.object.join()

# 5. Add micro surface wrinkles & subtle cloth distortion via Displace
disp = pillow.modifiers.new(name="MicroWrinkles", type='DISPLACE')
tex = bpy.data.textures.new("WrinkleNoise", type='CLOUDS')
tex.noise_scale = 0.12
tex.noise_depth = 4
disp.texture = tex
disp.strength = 0.0045
disp.mid_level = 0.5

# Final smoothing subdivision
sub_final = pillow.modifiers.new(name="SubsurfFinal", type='SUBSURF')
sub_final.levels = 1
sub_final.render_levels = 2

# Shade Smooth
pillow.select_set(True)
bpy.ops.object.shade_smooth()

# 6. Light Lavender Soft Fabric Material
mat = bpy.data.materials.new(name="LightLavenderFabric")
mat.use_nodes = True
nodes = mat.node_tree.nodes
links = mat.node_tree.links

bsdf = nodes.get("Principled BSDF")

# Soft pastel light lavender color
if "Base Color" in bsdf.inputs:
    bsdf.inputs["Base Color"].default_value = (0.72, 0.68, 0.85, 1.0)

# Fabric roughness
if "Roughness" in bsdf.inputs:
    bsdf.inputs["Roughness"].default_value = 0.75

# Velvet/fabric sheen effect
if "Sheen Weight" in bsdf.inputs:
    bsdf.inputs["Sheen Weight"].default_value = 0.65

# Procedural weave bump map
tex_noise = nodes.new("ShaderNodeTexNoise")
tex_noise.inputs["Scale"].default_value = 140.0
tex_noise.inputs["Detail"].default_value = 4.0

bump = nodes.new("ShaderNodeBump")
bump.inputs["Strength"].default_value = 0.02
bump.inputs["Distance"].default_value = 0.01

links.new(tex_noise.outputs["Factor"], bump.inputs["Height"])
links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])

pillow.data.materials.append(mat)

# 7. Setup Camera at an Elevated Three-Quarter Perspective
cam_data = bpy.data.cameras.new("Elevated34Camera")
cam_obj = bpy.data.objects.new("Elevated34Camera", cam_data)
bpy.context.collection.objects.link(cam_obj)
bpy.context.scene.camera = cam_obj

# Elevated 3/4 positioning
cam_obj.location = (0.85, -0.85, 0.65)
target_loc = mathutils.Vector((0.0, 0.0, 0.06))
dir_vec = target_loc - cam_obj.location
cam_obj.rotation_euler = dir_vec.to_track_quat('-Z', 'U').to_euler()
cam_data.lens = 50

# 8. Soft Lighting Setup
key_light_data = bpy.data.lights.new("KeyLight", type='AREA')
key_light_data.energy = 85
key_light_data.size = 1.2
key_light = bpy.data.objects.new("KeyLight", key_light_data)
key_light.location = (1.2, -0.8, 1.4)
key_light.rotation_euler = (0.7, 0.3, 0.6)
bpy.context.collection.objects.link(key_light)

fill_light_data = bpy.data.lights.new("FillLight", type='AREA')
fill_light_data.energy = 35
fill_light_data.size = 1.8
fill_light = bpy.data.objects.new("FillLight", fill_light_data)
fill_light.location = (-1.0, -0.6, 1.0)
fill_light.rotation_euler = (0.8, -0.4, -0.5)
bpy.context.collection.objects.link(fill_light)

rim_light_data = bpy.data.lights.new("RimLight", type='POINT')
rim_light_data.energy = 40
rim_light = bpy.data.objects.new("RimLight", rim_light_data)
rim_light.location = (-0.4, 0.9, 0.8)
bpy.context.collection.objects.link(rim_light)