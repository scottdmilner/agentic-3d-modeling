import bpy
import math
import mathutils

# Clear existing objects from scene
bpy.ops.object.select_all(action='SELECT')
bpy.ops.object.delete(confirm=False)

# Create base cube object
bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0, 0, 0))
pillow = bpy.context.active_object
pillow.name = "SoftLavenderPillow"

# Subdivide cube in Edit Mode to get a uniform quad grid
bpy.ops.object.mode_set(mode='EDIT')
bpy.ops.mesh.select_all(action='SELECT')
bpy.ops.mesh.subdivide(number_cuts=24)
bpy.ops.object.mode_set(mode='OBJECT')

mesh = pillow.data

# Pillow target dimensions (meters)
width = 0.72   # X dimension
length = 0.52  # Y dimension
height = 0.22  # Z max thickness

half_w = width / 2.0
half_l = length / 2.0
half_h = height / 2.0

# Parametrically shape vertices into a plump cushion with realistic seams and wrinkles
for v in mesh.vertices:
    # Normalized local coordinates in range [-1, 1]
    u = max(-1.0, min(1.0, v.co.x / 0.5))
    vy = max(-1.0, min(1.0, v.co.y / 0.5))
    w = max(-1.0, min(1.0, v.co.z / 0.5))

    # Plump cushion envelope: center inflates, edges taper down
    cx = math.cos(u * math.pi * 0.5)
    cy = math.cos(vy * math.pi * 0.5)
    puff = (cx * cy) ** 0.58

    # Corner flares outward slightly from cloth corner tension
    corner_boost = (u ** 4) * (vy ** 4)
    flare_x = 1.0 + 0.06 * corner_boost
    flare_y = 1.0 + 0.06 * corner_boost

    # Perimeter seam indentation along the equator (w approx 0)
    seam_indent = 1.0 - 0.10 * math.exp(-((w * 5.0) ** 2))

    new_x = u * half_w * flare_x * seam_indent
    new_y = vy * half_l * flare_y * seam_indent

    # Height profile (thicker center, thin around edge seam)
    edge_thickness = 0.03
    z_scale = edge_thickness + (half_h - edge_thickness) * puff
    new_z = w * z_scale

    # Perlin noise for organic cloth surface deformation
    pos = mathutils.Vector((new_x * 7.0, new_y * 7.0, new_z * 7.0))
    n_val = mathutils.noise.noise(pos, mathutils.noise.types.STDPERLIN)

    # Tension creases radiating from corners across the cushion face
    diag1 = u + vy
    diag2 = u - vy
    tension_wrinkles = (math.sin(diag1 * 12.0) + math.sin(diag2 * 12.0)) * 0.003 * (1.0 - puff * 0.6)

    # Soft surface folds
    surface_wrinkles = (n_val - 0.5) * 0.010 * (0.3 + 0.7 * puff)

    dir_sign = 1.0 if w >= 0 else -1.0
    if abs(w) < 0.1:
        dir_sign = w * 10.0

    # Slight irregular edge waviness for resting realistic appearance
    edge_wobble_x = math.sin(vy * 8.0) * 0.004 * (1.0 - abs(u))
    edge_wobble_y = math.cos(u * 8.0) * 0.004 * (1.0 - abs(vy))

    final_x = new_x + edge_wobble_x + (u * 0.002 * n_val)
    final_y = new_y + edge_wobble_y + (vy * 0.002 * n_val)
    final_z = new_z + (surface_wrinkles + tension_wrinkles) * dir_sign

    # Flatten bottom slightly to simulate resting on a flat surface
    if w < -0.3:
        bottom_flat = (w + 0.3) * 0.15
        final_z += bottom_flat

    v.co = mathutils.Vector((final_x, final_y, final_z))

mesh.update()

# Enable smooth shading across all polygons
for poly in mesh.polygons:
    poly.use_smooth = True

# Add Subdivision Surface modifier for smooth curved topology
subsurf = pillow.modifiers.new(name="Subsurf", type='SUBSURF')
subsurf.levels = 2
subsurf.render_levels = 2

# Add procedural displacement modifier for fine micro-fabric wrinkles
disp_mod = pillow.modifiers.new(name="ClothWrinkles", type='DISPLACE')
disp_tex = bpy.data.textures.new(name="PillowWrinkleNoise", type='CLOUDS')
disp_tex.noise_scale = 0.12
disp_tex.noise_depth = 3

disp_mod.texture = disp_tex
disp_mod.strength = 0.003
disp_mod.mid_level = 0.5

# Material Setup - Light Lavender Fabric
mat = bpy.data.materials.new(name="LightLavenderFabric")
mat.use_nodes = True
nodes = mat.node_tree.nodes
principled = nodes.get("Principled BSDF")

if principled:
    # Light lavender color (sRGB)
    principled.inputs["Base Color"].default_value = (0.76, 0.70, 0.88, 1.0)
    principled.inputs["Roughness"].default_value = 0.70

    # Apply sheen property safely across Blender API variants
    for sheen_name in ["Sheen Weight", "Sheen"]:
        if sheen_name in principled.inputs:
            principled.inputs[sheen_name].default_value = 0.60
            break
    if "Sheen Tint" in principled.inputs:
        principled.inputs["Sheen Tint"].default_value = (0.90, 0.85, 0.98, 1.0)

pillow.data.materials.append(mat)

# Position pillow resting cleanly on Z=0 baseline plane
bpy.context.view_layer.objects.active = pillow
pillow.select_set(True)
bpy.ops.object.origin_set(type='ORIGIN_GEOMETRY', center='BOUNDS')

bbox = [pillow.matrix_world @ mathutils.Vector(corner) for corner in pillow.bound_box]
min_z = min(c.z for c in bbox)
pillow.location = (0, 0, -min_z)