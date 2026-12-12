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
    output.location = (600, 0)

    bsdf = nodes.new('ShaderNodeBsdfPrincipled')
    bsdf.location = (300, 0)

    if 'Roughness' in bsdf.inputs:
        bsdf.inputs['Roughness'].default_value = 0.25

    if 'Subsurface Weight' in bsdf.inputs:
        bsdf.inputs['Subsurface Weight'].default_value = 0.20
    elif 'Subsurface' in bsdf.inputs:
        bsdf.inputs['Subsurface'].default_value = 0.20

    if 'Subsurface Color' in bsdf.inputs:
        bsdf.inputs['Subsurface Color'].default_value = (0.95, 0.40, 0.35, 1.0)

    # Texture Coordinates & Mapping for VERTICAL radiating streaks
    tex_coord = nodes.new('ShaderNodeTexCoord')
    tex_coord.location = (-900, 0)

    mapping = nodes.new('ShaderNodeMapping')
    mapping.location = (-700, 0)
    # Scale X,Y higher and Z lower to stretch noise vertically along Z axis
    mapping.inputs['Scale'].default_value = (8.0, 8.0, 0.15)

    noise = nodes.new('ShaderNodeTexNoise')
    noise.location = (-480, 100)
    noise.inputs['Scale'].default_value = 4.0
    noise.inputs['Detail'].default_value = 3.0
    noise.inputs['Roughness'].default_value = 0.50

    # Color Ramp: Soft peachy pink base with lighter cream vertical streaks
    ramp = nodes.new('ShaderNodeValToRGB')
    ramp.location = (-220, 100)
    
    ramp.color_ramp.elements[0].position = 0.25
    ramp.color_ramp.elements[0].color = (0.88, 0.32, 0.30, 1.0)  # Soft Warm Peachy Pink

    ramp.color_ramp.elements.new(0.55)
    ramp.color_ramp.elements[1].color = (0.95, 0.52, 0.42, 1.0)  # Peach Highlight Accent

    ramp.color_ramp.elements[2].position = 0.80
    ramp.color_ramp.elements[2].color = (0.98, 0.88, 0.76, 1.0)  # Lighter Cream Streak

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
    bsdf.inputs['Base Color'].default_value = (0.12, 0.07, 0.04, 1.0)  # Warm Dark Brown
    if 'Roughness' in bsdf.inputs:
        bsdf.inputs['Roughness'].default_value = 0.65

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

# Apple silhouette shaping: slightly flattened classic apple shape
z_scaled = z * 0.82
profile = 1.0 + 0.18 * z_scaled - 0.12 * (z_scaled ** 2)

# Indentations at top (stem basin) and bottom (calyx basin)
top_indent = np.where(z > 0, -0.35 * np.exp(-(r_cyl / 0.38)**2), 0.0)
bot_indent = np.where(z < 0, 0.18 * np.exp(-(r_cyl / 0.35)**2), 0.0)

# Natural 5-fold radial lobing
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

# Position apple sitting on top of ground plane (Z = 0)
min_z = np.min(new_coords[:, 2])
apple_obj.location = (0.0, 0.0, -min_z + 0.008)

# Find center height in top dimple for stem attachment
center_mask = (z > 0) & (r_cyl < 0.05)
dimple_local_z = float(np.min(new_z[center_mask])) if np.any(center_mask) else 0.45

# --- 4. Generate Stem Geometry ---
# Stem: taller and slightly flared at top to protrude distinctly
bpy.ops.mesh.primitive_cylinder_add(radius=0.022, depth=0.38, vertices=16, location=(0, 0, 0))
stem_obj = bpy.context.active_object
stem_obj.name = "Stem"

stem_mesh = stem_obj.data
stem_coords = np.empty((len(stem_mesh.vertices), 3), dtype=np.float32)
stem_mesh.vertices.foreach_get('co', stem_coords.ravel())

sz = stem_coords[:, 2]
sz_norm = (sz - sz.min()) / (sz.max() - sz.min())

# Subtle top flare & gentle natural curve
r_factor = 1.0 + 0.5 * ((1.0 - sz_norm) ** 2) + 0.2 * (sz_norm ** 3)
stem_coords[:, 0] = stem_coords[:, 0] * r_factor + 0.02 * (sz_norm ** 1.5)
stem_coords[:, 1] = stem_coords[:, 1] * r_factor + 0.01 * (sz_norm ** 1.5)

# Shift mesh local Z so bottom is at Z=0
stem_coords[:, 2] += 0.19

stem_mesh.vertices.foreach_set('co', stem_coords.ravel())
stem_mesh.update()

for poly in stem_mesh.polygons:
    poly.use_smooth = True

stem_obj.data.materials.append(stem_mat)

# Position stem anchored inside top dimple, protruding cleanly
stem_world_z = apple_obj.location.z + dimple_local_z - 0.02
stem_obj.location = (0.0, 0.0, stem_world_z)

stem_obj.parent = apple_obj
stem_obj.matrix_parent_inverse = apple_obj.matrix_world.inverted()

# --- 5. Generate Base Disc Geometry ---
bpy.ops.mesh.primitive_cylinder_add(radius=0.45, depth=0.012, vertices=32, location=(0, 0, 0.006))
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