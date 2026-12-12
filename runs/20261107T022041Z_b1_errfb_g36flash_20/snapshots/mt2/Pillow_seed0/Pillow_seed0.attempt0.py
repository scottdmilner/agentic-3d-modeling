import bpy
import bmesh
import math
from mathutils import Vector, Matrix, noise

# ------------------------------------------------------------------------------
# 1. Clear Default Scene
# ------------------------------------------------------------------------------
bpy.ops.object.select_all(action='SELECT')
bpy.ops.object.delete(confirm=False)

# Clear orphaned meshes, curves, materials, lights, cameras
for block in [bpy.data.meshes, bpy.data.curves, bpy.data.materials, bpy.data.lights, bpy.data.cameras]:
    for item in block:
        block.remove(item, do_unlink=True)

# ------------------------------------------------------------------------------
# 2. Material Definition (Light Lavender Fabric)
# ------------------------------------------------------------------------------
lavender_mat = bpy.data.materials.new(name="LightLavenderFabric")
lavender_mat.use_nodes = True
nodes = lavender_mat.node_tree.nodes
bsdf = nodes.get("Principled BSDF")

if bsdf:
    # Pastel Light Lavender: Soft violet-blue hue (Linear RGB)
    bsdf.inputs["Base Color"].default_value = (0.73, 0.69, 0.85, 1.0)
    bsdf.inputs["Roughness"].default_value = 0.78  # Soft matte fabric surface
    
    # Sheen / Fabric reflection handling across Blender API versions
    if "Sheen Weight" in bsdf.inputs:
        bsdf.inputs["Sheen Weight"].default_value = 0.65
    elif "Sheen" in bsdf.inputs:
        bsdf.inputs["Sheen"].default_value = 0.65

    if "Subsurface Weight" in bsdf.inputs:
        bsdf.inputs["Subsurface Weight"].default_value = 0.04

# ------------------------------------------------------------------------------
# 3. Pillow Base Geometry Generation
# ------------------------------------------------------------------------------
width = 0.62     # X dimension (m)
length = 0.42    # Y dimension (m)
thickness = 0.05 # Initial depth (m)
res_x = 54
res_y = 38
corner_r = 0.075 # Radius of rounded cushion corners

mesh = bpy.data.meshes.new("PillowMesh")
pillow_obj = bpy.data.objects.new("Pillow", mesh)
bpy.context.collection.objects.link(pillow_obj)

bm = bmesh.new()

def corner_round_xy(x, y, w, l, r):
    """Pill-shape corner rounding function for realistic cushion contours."""
    hw, hl = w / 2.0, l / 2.0
    cx = max(0.0, abs(x) - (hw - r))
    cy = max(0.0, abs(y) - (hl - r))
    if cx > 0 and cy > 0:
        d = math.hypot(cx, cy)
        if d > 0:
            factor = r / d
            sign_x = 1.0 if x >= 0 else -1.0
            sign_y = 1.0 if y >= 0 else -1.0
            return sign_x * (hw - r + cx * factor), sign_y * (hl - r + cy * factor)
    return x, y

xs = [-width/2.0 + i * (width / res_x) for i in range(res_x + 1)]
ys = [-length/2.0 + j * (length / res_y) for j in range(res_y + 1)]

top_verts = {}
bot_verts = {}

# Build dense grid of top and bottom fabric sheets with pre-formed plump curvature
for i in range(res_x + 1):
    for j in range(res_y + 1):
        rx, ry = corner_round_xy(xs[i], ys[j], width, length, corner_r)
        
        # Normalized central distance for doming
        nx = (xs[i] / (width / 2.0))
        ny = (ys[j] / (length / 2.0))
        dome = max(0.0, (1.0 - nx*nx)) * max(0.0, (1.0 - ny*ny))
        
        z_top = (thickness / 2.0) + dome * 0.045
        z_bot = -(thickness / 2.0) - dome * 0.045
        
        top_verts[(i, j)] = bm.verts.new((rx, ry, z_top))
        bot_verts[(i, j)] = bm.verts.new((rx, ry, z_bot))

# Create top face grid (+Z normal)
for i in range(res_x):
    for j in range(res_y):
        v1 = top_verts[(i, j)]
        v2 = top_verts[(i+1, j)]
        v3 = top_verts[(i+1, j+1)]
        v4 = top_verts[(i, j+1)]
        bm.faces.new((v1, v2, v3, v4))

# Create bottom face grid (-Z normal)
for i in range(res_x):
    for j in range(res_y):
        v1 = bot_verts[(i, j)]
        v2 = bot_verts[(i, j+1)]
        v3 = bot_verts[(i+1, j+1)]
        v4 = bot_verts[(i+1, j)]
        bm.faces.new((v1, v4, v3, v2))

# Connect perimeter boundary loop between top and bottom
border_indices = []
for i in range(res_x):
    border_indices.append(((i, 0), (i+1, 0)))
for j in range(res_y):
    border_indices.append(((res_x, j), (res_x, j+1)))
for i in range(res_x, 0, -1):
    border_indices.append(((i, res_y), (i-1, res_y)))
for j in range(res_y, 0, -1):
    border_indices.append(((0, j), (0, j-1)))

border_verts_mid = []
for (i1, j1), (i2, j2) in border_indices:
    t1 = top_verts[(i1, j1)]
    t2 = top_verts[(i2, j2)]
    b1 = bot_verts[(i1, j1)]
    b2 = bot_verts[(i2, j2)]
    bm.faces.new((t1, b1, b2, t2))
    
    # Save midpoint along seam for piping cord generation
    mx = (t1.co.x + t2.co.x) * 0.5
    my = (t1.co.y + t2.co.y) * 0.5
    border_verts_mid.append((mx, my, 0.0))

bm.to_mesh(mesh)
bm.free()

# ------------------------------------------------------------------------------
# 4. Create Seam Piping Rim (Stitched Cord Edge)
# ------------------------------------------------------------------------------
curve_data = bpy.data.curves.new('PipingCurve', type='CURVE')
curve_data.dimensions = '3D'
curve_data.bevel_depth = 0.005  # 5mm thick fabric cord
curve_data.bevel_resolution = 3

spline = curve_data.splines.new('POLY')
spline.use_cyclic_u = True
spline.points.add(len(border_verts_mid) - 1)

for idx, (px, py, pz) in enumerate(border_verts_mid):
    spline.points[idx].co = (px, py, pz, 1.0)

piping_obj = bpy.data.objects.new("PipingRim", curve_data)
bpy.context.collection.objects.link(piping_obj)

# Convert piping curve to mesh and join to pillow object
bpy.context.view_layer.objects.active = piping_obj
piping_obj.select_set(True)
bpy.ops.object.convert(target='MESH')

# Join piping into main pillow object
pillow_obj.select_set(True)
bpy.context.view_layer.objects.active = pillow_obj
bpy.ops.object.join()

# Assign Material
pillow_obj.data.materials.append(lavender_mat)

# ------------------------------------------------------------------------------
# 5. Physics Simulation (Cloth Inflation & Resting Flattening)
# ------------------------------------------------------------------------------
# Position pillow slightly above resting plane
pillow_obj.location.z = 0.048

# Create temporary ground plane for realistic bottom resting squish
temp_plane_mesh = bpy.data.meshes.new("TempPlane")
temp_plane = bpy.data.objects.new("TempPlane", temp_plane_mesh)
bpy.context.collection.objects.link(temp_plane)

bm_p = bmesh.new()
bmesh.ops.create_grid(bm_p, x_segments=2, y_segments=2, size=2.0)
bm_p.to_mesh(temp_plane_mesh)
bm_p.free()

temp_plane.location.z = 0.0
temp_plane.modifiers.new(name="Collision", type='COLLISION')

# Add Cloth Modifier to Pillow
cloth_mod = pillow_obj.modifiers.new(name="ClothSim", type='CLOTH')
cs = cloth_mod.settings

# Setup pressure parameters for plump swelling
if hasattr(cs, "use_pressure"):
    cs.use_pressure = True
if hasattr(cs, "uniform_pressure_force"):
    cs.uniform_pressure_force = 3.6
elif hasattr(cs, "pressure"):
    cs.pressure = 3.6

cs.mass = 0.22
cs.air_damping = 1.2
cs.bending_stiffness = 0.4
cs.tension_stiffness = 18.0
cs.compression_stiffness = 18.0
cs.shear_stiffness = 18.0
cs.quality = 6

# Step simulation frames to let pressure swell & gravity settle the cushion
for frame in range(1, 26):
    bpy.context.scene.frame_set(frame)

# Freeze cloth physics shape
bpy.context.view_layer.objects.active = pillow_obj
pillow_obj.select_set(True)
bpy.ops.object.modifier_apply(modifier="ClothSim")

# Delete temporary collision ground plane
bpy.data.objects.remove(temp_plane, do_unlink=True)

# ------------------------------------------------------------------------------
# 6. Procedural Multi-Scale Wrinkles & Cloth Creases
# ------------------------------------------------------------------------------
bm = bmesh.new()
bm.from_mesh(pillow_obj.data)
bm.verts.ensure_lookup_table()
bm.normal_update()

hw = width / 2.0
hl = length / 2.0

for v in bm.verts:
    pos = v.co
    norm = v.normal
    
    # 1. Large organic slumps / natural asymmetry
    n_macro = noise.noise(Vector((pos.x * 5.0, pos.y * 5.0, pos.z * 5.0))) * 0.009
    
    # 2. Diagonal corner pinch wrinkles radiating from stitched ends
    corner_x = math.copysign(hw, pos.x)
    corner_y = math.copysign(hl, pos.y)
    dist_corner = math.hypot(pos.x - corner_x, pos.y - corner_y)
    angle_corner = math.atan2(pos.y - corner_y, pos.x - corner_x)
    
    corner_decay = math.exp(-dist_corner * 9.0)
    corner_creases = math.sin(dist_corner * 85.0 + angle_corner * 5.0) * 0.0055 * corner_decay
    
    # 3. Surface fabric tension waves (directional pull across top & bottom)
    wave_x = math.sin(pos.x * 38.0 + noise.noise(Vector((pos.x * 12.0, pos.y * 12.0, 0.0))) * 3.5) * 0.0028
    wave_y = math.sin(pos.y * 46.0 + noise.noise(Vector((pos.y * 12.0, pos.x * 12.0, 0.0))) * 3.5) * 0.0024
    
    # 4. Fine fabric micro-grain chatter
    n_micro = noise.noise(Vector((pos.x * 45.0, pos.y * 45.0, pos.z * 45.0))) * 0.0012
    
    # 5. Natural resting asymmetry (slightly pressed down on one side)
    resting_tilt = math.sin(pos.x * 2.5 + pos.y * 3.2) * 0.003
    
    total_displacement = n_macro + corner_creases + wave_x + wave_y + n_micro + resting_tilt
    
    # Apply displacement along vertex normal vector
    v.co += norm * total_displacement

bm.to_mesh(pillow_obj.data)
bm.free()

# ------------------------------------------------------------------------------
# 7. Final Mesh Refinement & Subdivision
# ------------------------------------------------------------------------------
# Smooth shading
for poly in pillow_obj.data.polygons:
    poly.use_smooth = True

# Add Subdivision Surface Modifier for silky smooth cloth curves
subsurf = pillow_obj.modifiers.new(name="Subsurf", type='SUBSURF')
subsurf.levels = 2
subsurf.render_levels = 2

# Apply object transform matrix to ensure pillow is cleanly centered at origin
bpy.ops.object.transform_apply(location=False, rotation=True, scale=True)

# ------------------------------------------------------------------------------
# 8. Elevated Three-Quarter Perspective Camera & Studio Lighting
# ------------------------------------------------------------------------------
# Setup Camera
cam_data = bpy.data.cameras.new("Elevated34Camera")
cam_data.lens = 52  # 52mm focal length for pleasing realistic perspective
cam_obj = bpy.data.objects.new("Elevated34Camera", cam_data)
bpy.context.collection.objects.link(cam_obj)

# Elevated 3/4 position: offset in X, Y, Z looking down at cushion center
cam_obj.location = Vector((0.72, -0.88, 0.58))
target_point = Vector((0.0, 0.0, 0.035))

cam_direction = target_point - cam_obj.location
cam_rot = cam_direction.to_track_quat('-Z', 'Y')
cam_obj.rotation_euler = cam_rot.to_euler()

bpy.context.scene.camera = cam_obj

# Setup Soft Studio Lighting to highlight fabric curves and lavender tones
key_light_data = bpy.data.lights.new("KeyLight", type='AREA')
key_light_data.energy = 65.0
key_light_data.size = 1.2
key_light_data.color = (1.0, 0.97, 0.94)
key_light = bpy.data.objects.new("KeyLight", key_light_data)
key_light.location = (0.9, -0.7, 0.95)
key_light.rotation_euler = (math.radians(48), math.radians(18), math.radians(35))
bpy.context.collection.objects.link(key_light)

fill_light_data = bpy.data.lights.new("FillLight", type='AREA')
fill_light_data.energy = 28.0
fill_light_data.size = 1.6
fill_light_data.color = (0.86, 0.89, 1.0)
fill_light = bpy.data.objects.new("FillLight", fill_light_data)
fill_light.location = (-0.9, -0.6, 0.75)
fill_light.rotation_euler = (math.radians(52), math.radians(-25), math.radians(-38))
bpy.context.collection.objects.link(fill_light)

rim_light_data = bpy.data.lights.new("RimLight", type='SPOT')
rim_light_data.energy = 85.0
rim_light_data.spot_size = math.radians(55)
rim_light_data.color = (0.95, 0.93, 1.0)
rim_light = bpy.data.objects.new("RimLight", rim_light_data)
rim_light.location = (-0.4, 0.85, 0.65)
rim_light.rotation_euler = (math.radians(-42), math.radians(155), 0)
bpy.context.collection.objects.link(rim_light)
