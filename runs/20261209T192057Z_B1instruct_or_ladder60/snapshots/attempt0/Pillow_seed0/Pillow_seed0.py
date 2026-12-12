import bpy
import bmesh
import math

# Clear existing objects in the scene
bpy.ops.object.select_all(action='SELECT')
bpy.ops.object.delete(confirm=False)

# Set zero gravity for symmetric, natural cloth pressure inflation
scene = bpy.context.scene
scene.use_gravity = True
scene.gravity = (0.0, 0.0, 0.0)

# Create base pillow mesh with initial rectangular dimensions
mesh = bpy.data.meshes.new("PillowMesh")
pillow_obj = bpy.data.objects.new("LightLavenderPillow", mesh)
scene.collection.objects.link(pillow_obj)

bm = bmesh.new()
bmesh.ops.create_cube(bm, size=1.0)

# Scale base cube to rectangular cushion proportions
for v in bm.verts:
    v.co.x *= 0.55  # Length
    v.co.y *= 0.40  # Width
    v.co.z *= 0.05  # Initial flat height before cloth inflation

bm.to_mesh(mesh)
bm.free()

bpy.context.view_layer.objects.active = pillow_obj
pillow_obj.select_set(True)

# Round the corners using Catmull-Clark subdivision
sub1 = pillow_obj.modifiers.new(name="Subdiv_Shape", type='SUBSURF')
sub1.subdivision_type = 'CATMULL_CLARK'
sub1.levels = 2
sub1.render_levels = 2
bpy.ops.object.modifier_apply(modifier="Subdiv_Shape")

# Subdivide into dense quad grid for cloth simulation physics
sub2 = pillow_obj.modifiers.new(name="Subdiv_Grid", type='SUBSURF')
sub2.subdivision_type = 'SIMPLE'
sub2.levels = 3
sub2.render_levels = 3
bpy.ops.object.modifier_apply(modifier="Subdiv_Grid")

# Add Cloth simulation for realistic plump pressure inflation
cloth_mod = pillow_obj.modifiers.new(name="Cloth", type='CLOTH')
c_settings = cloth_mod.settings
c_settings.use_pressure = True
c_settings.uniform_pressure_force = 4.2
c_settings.mass = 0.35
c_settings.tension_stiffness = 18.0
c_settings.compression_stiffness = 18.0
c_settings.shear_stiffness = 12.0
c_settings.bending_stiffness = 1.2
c_settings.air_resistance = 0.8

c_coll = cloth_mod.collision_settings
c_coll.use_self_collision = True
c_coll.self_distance_min = 0.004

# Step simulation forward to inflate pillow cushion
for f in range(1, 26):
    scene.frame_set(f)

# Freeze inflated cloth shape
bpy.ops.object.modifier_apply(modifier="Cloth")
scene.frame_set(1)

# Apply procedural surface wrinkles, seam puckering, and resting irregularities
bm = bmesh.new()
bm.from_mesh(pillow_obj.data)
bm.verts.ensure_lookup_table()

for v in bm.verts:
    x, y, z = v.co.x, v.co.y, v.co.z
    norm = v.normal
    
    # Slight central impression on top surface (resting crease)
    if z > 0:
        indent = 0.016 * math.exp(- (x * 2.2)**2 - (y * 2.8)**2)
        v.co.z -= indent

    # Stitched edge seam puckering around perimeter
    if abs(z) < 0.038:
        angle = math.atan2(y, x)
        pucker = 0.0035 * math.sin(angle * 30.0) + 0.002 * math.cos(angle * 46.0)
        v.co += norm * pucker

    # Natural cloth surface creases and organic folds
    w1 = math.sin(x * 15.0 + y * 13.0) * math.cos(y * 17.0 - x * 9.0)
    w2 = math.sin(x * 30.0 - y * 22.0) * 0.45
    w3 = math.cos(x * 7.5 + z * 24.0) * 0.8
    
    wrinkle = (w1 * 0.0042 + w2 * 0.002 + w3 * 0.0022)
    v.co += norm * wrinkle

    # Slight irregular relaxed outline for organic resting appearance
    v.co.x += 0.003 * math.sin(y * 7.0)
    v.co.y += 0.003 * math.cos(x * 7.0)
    v.co.z += 0.0025 * math.sin(x * 4.5 + y * 5.5)

bm.to_mesh(pillow_obj.data)
bm.free()
pillow_obj.data.update()

# Final smooth quad subdivision modifier
sub_final = pillow_obj.modifiers.new(name="Subdiv_Final", type='SUBSURF')
sub_final.subdivision_type = 'CATMULL_CLARK'
sub_final.levels = 2
sub_final.render_levels = 2

# Enable smooth shading
for poly in pillow_obj.data.polygons:
    poly.use_smooth = True

# Create Light Lavender Fabric Material
mat = bpy.data.materials.new(name="LightLavenderFabric")
mat.use_nodes = True
bsdf = mat.node_tree.nodes.get("Principled BSDF")

if bsdf:
    # Soft light lavender hue
    bsdf.inputs['Base Color'].default_value = (0.74, 0.68, 0.86, 1.0)
    bsdf.inputs['Roughness'].default_value = 0.68
    
    # Fabric sheen for soft cloth texture look (Blender 5.0 compatible)
    if 'Sheen Weight' in bsdf.inputs:
        bsdf.inputs['Sheen Weight'].default_value = 0.6
    elif 'Sheen' in bsdf.inputs:
        bsdf.inputs['Sheen'].default_value = 0.6
        
    if 'Subsurface Weight' in bsdf.inputs:
        bsdf.inputs['Subsurface Weight'].default_value = 0.05

pillow_obj.data.materials.append(mat)

# Setup Camera for Elevated Three-Quarter Perspective
cam_data = bpy.data.cameras.new("Camera")
cam_obj = bpy.data.objects.new("Camera", cam_data)
scene.collection.objects.link(cam_obj)
scene.camera = cam_obj

# Position camera for an elevated three-quarter view
cam_obj.location = (0.95, -1.10, 0.80)

track = cam_obj.constraints.new(type='TRACK_TO')
track.target = pillow_obj
track.track_axis = 'TRACK_NEGATIVE_Z'
track.up_axis = 'UP_Y'

# Setup Lighting for soft cloth highlighting
key_light_data = bpy.data.lights.new(name="KeyLight", type='AREA')
key_light_data.energy = 130
key_light_data.size = 1.2
key_light_data.color = (1.0, 0.96, 0.92)
key_light_obj = bpy.data.objects.new(name="KeyLight", object_data=key_light_data)
key_light_obj.location = (1.2, -0.9, 1.4)
scene.collection.objects.link(key_light_obj)

fill_light_data = bpy.data.lights.new(name="FillLight", type='AREA')
fill_light_data.energy = 50
fill_light_data.size = 1.5
fill_light_data.color = (0.85, 0.85, 1.0)
fill_light_obj = bpy.data.objects.new(name="FillLight", object_data=fill_light_data)
fill_light_obj.location = (-1.1, -0.6, 0.9)
scene.collection.objects.link(fill_light_obj)

rim_light_data = bpy.data.lights.new(name="RimLight", type='POINT')
rim_light_data.energy = 65
rim_light_obj = bpy.data.objects.new(name="RimLight", object_data=rim_light_data)
rim_light_obj.location = (-0.4, 1.1, 1.0)
scene.collection.objects.link(rim_light_obj)