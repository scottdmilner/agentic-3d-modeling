import bpy
import bmesh
import mathutils

# Clear existing objects from scene
bpy.ops.object.select_all(action='SELECT')
bpy.ops.object.delete(confirm=False)

# Create a temporary collision ground plane for natural resting deformation
bpy.ops.mesh.primitive_plane_add(size=4.0, location=(0, 0, -0.08))
ground = bpy.context.active_object
ground.name = "TempGround"
ground_coll = ground.modifiers.new(name="Collision", type='COLLISION')
ground_coll.settings.thickness_outer = 0.002
ground_coll.settings.friction = 0.8

# Create base cushion geometry (rectangular prism with rounded corners)
bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0, 0, 0.05))
pillow = bpy.context.active_object
pillow.name = "SoftLavenderPillow"
pillow.scale = (0.72, 0.52, 0.07)
bpy.ops.object.transform_apply(scale=True)

# Round vertical corner edges in bmesh
bm = bmesh.new()
bm.from_mesh(pillow.data)

corner_edges = []
for e in bm.edges:
    v1, v2 = e.verts
    if abs(v1.co.x - v2.co.x) < 0.001 and abs(v1.co.y - v2.co.y) < 0.001:
        corner_edges.append(e)

if corner_edges:
    bmesh.ops.bevel(bm, geom=corner_edges, offset=0.12, segments=4, profile=0.5)

bm.to_mesh(pillow.data)
bm.free()

# Subdivide mesh for simulation resolution
subsurf_init = pillow.modifiers.new(name="InitSubdiv", type='SUBSURF')
subsurf_init.levels = 3
subsurf_init.render_levels = 3
bpy.ops.object.modifier_apply(modifier="InitSubdiv")

# Add Cloth Simulation for realistic inflation, folds, and seam wrinkles
cloth_mod = pillow.modifiers.new(name="Cloth", type='CLOTH')
c_set = cloth_mod.settings

# Pressure & physical settings for a plump soft cushion
c_set.use_pressure = True
c_set.uniform_pressure_force = 3.8
c_set.mass = 0.25
c_set.tension_stiffness = 12.0
c_set.compression_stiffness = 12.0
c_set.shear_stiffness = 12.0
c_set.bending_stiffness = 0.15
c_set.air_resistance = 1.0
c_set.shrink_factor = 0.05

# Collision settings
coll_set = cloth_mod.collision_settings
coll_set.use_collision = True
coll_set.use_self_collision = True
coll_set.self_distance = 0.004

# Run simulation steps in background mode
scene = bpy.context.scene
scene.use_gravity = True
scene.gravity = (0, 0, -3.5)

for frame in range(1, 38):
    scene.frame_set(frame)

# Apply cloth simulation to bake the geometry
bpy.context.view_layer.objects.active = pillow
pillow.select_set(True)
bpy.ops.object.modifier_apply(modifier="Cloth")

# Remove temporary ground collider
bpy.ops.object.select_all(action='DESELECT')
ground.select_set(True)
bpy.ops.object.delete(confirm=False)

# Re-select pillow
pillow.select_set(True)
bpy.context.view_layer.objects.active = pillow

# Add micro-wrinkles via procedural displacement
disp_mod = pillow.modifiers.new(name="ClothWrinkles", type='DISPLACE')
disp_tex = bpy.data.textures.new(name="PillowWrinkleTexture", type='CLOUDS')
disp_tex.noise_scale = 0.16
disp_tex.noise_depth = 3

disp_mod.texture = disp_tex
disp_mod.strength = 0.005
disp_mod.mid_level = 0.5

# Final smooth subdivision
subsurf_final = pillow.modifiers.new(name="FinalSubdiv", type='SUBSURF')
subsurf_final.levels = 1
subsurf_final.render_levels = 2

# Apply smooth shading
bpy.ops.object.shade_smooth()

# Create Light Lavender Material
mat = bpy.data.materials.new(name="LightLavenderFabric")
mat.use_nodes = True
nodes = mat.node_tree.nodes
principled = nodes.get("Principled BSDF")

if principled:
    # Soft light lavender color (sRGB color space values)
    principled.inputs["Base Color"].default_value = (0.74, 0.68, 0.87, 1.0)
    principled.inputs["Roughness"].default_value = 0.70
    
    # Soft fabric sheen handling for Blender 5.0
    for sheen_prop in ["Sheen Weight", "Sheen"]:
        if sheen_prop in principled.inputs:
            principled.inputs[sheen_prop].default_value = 0.55
            break
    if "Sheen Tint" in principled.inputs:
        principled.inputs["Sheen Tint"].default_value = (0.90, 0.85, 0.98, 1.0)

pillow.data.materials.append(mat)

# Adjust object position to center properly at origin sitting nicely on Z=0
pillow.location = (0, 0, 0)
bpy.ops.object.origin_set(type='ORIGIN_GEOMETRY', center='BOUNDS')
bbox = [pillow.matrix_world @ mathutils.Vector(corner) for corner in pillow.bound_box]
min_z = min(c.z for c in bbox)
pillow.location.z -= min_z
