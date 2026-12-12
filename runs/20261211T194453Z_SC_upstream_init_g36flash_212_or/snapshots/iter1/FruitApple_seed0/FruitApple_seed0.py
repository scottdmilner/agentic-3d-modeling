import bpy
import numpy as np

# --- 1. Clear Default Scene ---
if bpy.context.object and bpy.context.object.mode != 'OBJECT':
    bpy.ops.object.mode_set(mode='OBJECT')

bpy.ops.object.select_all(action='SELECT')
bpy.ops.object.delete(use_global=False)

# --- 2. Material Definitions ---
def create_apple_material():
    mat = bpy.data.materials.new(name="Apple_Peachy_Material")
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    links = mat.node_tree.links
    nodes.clear()

    output = nodes.new('ShaderNodeOutputMaterial')
    output.location = (500, 0)

    bsdf = nodes.new('ShaderNodeBsdfPrincipled')
    bsdf.location = (200, 0)

    if 'Roughness' in bsdf.inputs:
        bsdf.inputs['Roughness'].default_value = 0.22

    if 'Subsurface Weight' in bsdf.inputs:
        bsdf.inputs['Subsurface Weight'].default_value = 0.15
    elif 'Subsurface' in bsdf.inputs:
        bsdf.inputs['Subsurface'].default_value = 0.15

    if 'Subsurface Color' in bsdf.inputs:
        bsdf.inputs['Subsurface Color'].default_value = (0.95, 0.35, 0.30, 1.0)

    # Texture Coordinate & Mapping for vertical radiating streaks
    tex_coord = nodes.new('ShaderNodeTexCoord')
    tex_coord.location = (-900, 0)

    mapping = nodes.new('ShaderNodeMapping')
    mapping.location = (-700, 0)
    mapping.inputs['Scale'].default_value = (1.0, 1.0, 8.0)

    # Noise Texture for subtle natural vertical streaks
    noise = nodes.new('ShaderNodeTexNoise')
    noise.location = (-480, 100)
    noise.inputs['Scale'].default_value = 10.0
    noise.inputs['Detail'].default_value = 4.0
    noise.inputs['Roughness'].default_value = 0.60

    # Color Ramp: Warm Peachy Pink base with lighter cream streaks
    ramp = nodes.new('ShaderNodeValToRGB')
    ramp.location = (-220, 100)
    
    ramp.color_ramp.elements[0].position = 0.20
    ramp.color_ramp.elements[0].color = (0.88, 0.28, 0.24, 1.0)  # Rich Peachy Pink Blush

    ramp.color_ramp.elements.new(0.55)
    ramp.color_ramp.elements[1].color = (0.94, 0.45, 0.35, 1.0)  # Soft Peach Accent

    ramp.color_ramp.elements[2].position = 0.85
    ramp.color_ramp.elements[2].color = (0.98, 0.86, 0.72, 1.0)  # Light Cream Streak

    links.new(tex_coord.outputs['Object'], mapping.inputs['Vector'])
    links.new(mapping.outputs['Vector'], noise.inputs['Vector'])
    links.new(noise.outputs['Fac'], ramp.inputs['Fac'])
    links.new(ramp.outputs['Color'], bsdf.inputs['Base Color'])
    links.new(bsdf.outputs['BSDF'], output.inputs['Surface'])

    return mat

def create_stem_material():
    mat = bpy.data.materials.new(name="Stem_Material")
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    links = mat.node_tree.links
    nodes.clear()

    output = nodes.new('ShaderNodeOutputMaterial')
    bsdf = nodes.new('ShaderNodeBsdfPrincipled')
    bsdf.inputs['Base Color'].default_value = (0.10, 0.05, 0.02, 1.0)  # Dark Brown stem
    if 'Roughness' in bsdf.inputs:
        bsdf.inputs['Roughness'].default_value = 0.70

    links.new(bsdf.outputs['BSDF'], output.inputs['Surface'])
    return mat

def create_disc_material():
    mat = bpy.data.materials.new(name="Base_Disc_Material")
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    links = mat.node_tree.links
    nodes.clear()

    output = nodes.new('ShaderNodeOutputMaterial')
    bsdf = nodes.new('ShaderNodeBsdfPrincipled')
    bsdf.inputs['Base Color'].default_value = (0.01, 0.01, 0.01, 1.0)  # Black base disc
    if 'Roughness' in bsdf.inputs:
        bsdf.inputs['Roughness'].default_value = 0.50

    links.new(bsdf.outputs['BSDF'], output.inputs['Surface'])
    return mat

apple_mat = create_apple_material()
stem_mat = create_stem_material()
disc_mat = create_disc_material()

# --- 3. Generate Apple Geometry ---
bpy.ops.mesh.primitive_uv_sphere_add(segments=64, ring_count=32, radius=1.0, location=(0, 0, 0))
apple_obj = bpy.context.active_object
apple_obj.name = "Apple"

mesh = apple_obj.data
coords = np.empty((len(mesh.vertices), 3), dtype=np.float32)
mesh.vertices.foreach_get('co', coords.ravel())

x, y, z = coords[:, 0], coords[:, 1], coords[:, 2]
r_cyl = np.sqrt(x**2 + y**2)
theta = np.arctan2(y, x)

# Apple silhouette shaping
z_scaled = z * 0.84
profile = 1.0 + 0.16 * z_scaled - 0.10 * (z_scaled ** 2)

# Stem basin (top) & Calyx basin (bottom)
top_indent = np.where(z > 0, -0.36 * np.exp(-(r_cyl / 0.40)**2), 0.0)
bot_indent = np.where(z < 0, 0.20 * np.exp(-(r_cyl / 0.36)**2), 0.0)

# Subtle 5-fold radial lobing
lobes = 1.0 + 0.02 * np.cos(5.0 * theta) * (1.0 - z**2)

new_x = x * profile * lobes
new_y = y * profile * lobes
new_z = z_scaled + top_indent + bot_indent

new_coords = np.column_stack((new_x, new_y, new_z))
mesh.vertices.foreach_set('co', new_coords.ravel())
mesh.update()

for poly in mesh.polygons:
    poly.use_smooth = True

subsurf = apple_obj.modifiers.new(name="Subsurf", type='SUBSURF')
subsurf.levels = 2
subsurf.render_levels = 2

apple_obj.data.materials.append(apple_mat)

# Position apple on top of disc at Z = 0.01
min_z = np.min(new_coords[:, 2])
apple_obj.location = (0.0, 0.0, -min_z + 0.01)

# Find exact Z height of the top indented dimple center
center_mask = (z > 0) & (r_cyl < 0.05)
dimple_local_z = float(np.min(new_z[center_mask])) if np.any(center_mask) else 0.48

# --- 4. Generate Stem Geometry ---
bpy.ops.mesh.primitive_cylinder_add(radius=0.018, depth=0.26, vertices=16, location=(0, 0, 0))
stem_obj = bpy.context.active_object
stem_obj.name = "Stem"

stem_mesh = stem_obj.data
stem_coords = np.empty((len(stem_mesh.vertices), 3), dtype=np.float32)
stem_mesh.vertices.foreach_get('co', stem_coords.ravel())

sz = stem_coords[:, 2]
sz_norm = (sz - sz.min()) / (sz.max() - sz.min())

# Taper and subtle curve
r_factor = 1.0 + 0.45 * ((1.0 - sz_norm) ** 2)
stem_coords[:, 0] = stem_coords[:, 0] * r_factor + 0.025 * (sz_norm ** 1.5)
stem_coords[:, 1] = stem_coords[:, 1] * r_factor + 0.010 * (sz_norm ** 1.5)

# Offset local origin so bottom of stem is at Z = 0
stem_coords[:, 2] += 0.13

stem_mesh.vertices.foreach_set('co', stem_coords.ravel())
stem_mesh.update()

for poly in stem_mesh.polygons:
    poly.use_smooth = True

stem_obj.data.materials.append(stem_mat)

# Position stem anchored inside top dimple
stem_world_z = apple_obj.location.z + dimple_local_z - 0.03
stem_obj.location = (0.0, 0.0, stem_world_z)

# Parent while maintaining correct relative world positions
stem_obj.parent = apple_obj
stem_obj.matrix_parent_inverse = apple_obj.matrix_world.inverted()

# --- 5. Generate Base Disc Geometry ---
bpy.ops.mesh.primitive_cylinder_add(radius=0.46, depth=0.01, vertices=32, location=(0, 0, 0.005))
disc_obj = bpy.context.active_object
disc_obj.name = "Base_Disc"

bevel = disc_obj.modifiers.new(name="Bevel", type='BEVEL')
bevel.width = 0.002
bevel.segments = 2

for poly in disc_obj.data.polygons:
    poly.use_smooth = True

disc_obj.data.materials.append(disc_mat)

disc_obj.parent = apple_obj
disc_obj.matrix_parent_inverse = apple_obj.matrix_world.inverted()

bpy.context.view_layer.objects.active = apple_obj