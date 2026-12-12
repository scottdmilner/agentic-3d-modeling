import bpy
import numpy as np
import math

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
        bsdf.inputs['Roughness'].default_value = 0.28
    
    if 'Subsurface Weight' in bsdf.inputs:
        bsdf.inputs['Subsurface Weight'].default_value = 0.20
    elif 'Subsurface' in bsdf.inputs:
        bsdf.inputs['Subsurface'].default_value = 0.20

    if 'Subsurface Color' in bsdf.inputs:
        bsdf.inputs['Subsurface Color'].default_value = (0.95, 0.45, 0.38, 1.0)

    tex_coord = nodes.new('ShaderNodeTexCoord')
    tex_coord.location = (-900, 0)

    mapping = nodes.new('ShaderNodeMapping')
    mapping.location = (-700, 0)
    mapping.inputs['Scale'].default_value = (1.0, 1.0, 14.0)

    noise = nodes.new('ShaderNodeTexNoise')
    noise.location = (-480, 100)
    noise.inputs['Scale'].default_value = 7.0
    noise.inputs['Detail'].default_value = 3.0
    noise.inputs['Roughness'].default_value = 0.55

    ramp = nodes.new('ShaderNodeValToRGB')
    ramp.location = (-220, 100)
    
    ramp.color_ramp.elements[0].position = 0.25
    ramp.color_ramp.elements[0].color = (0.93, 0.48, 0.40, 1.0)
    
    ramp.color_ramp.elements.new(0.60)
    ramp.color_ramp.elements[1].color = (0.95, 0.58, 0.48, 1.0)

    ramp.color_ramp.elements[2].position = 0.88
    ramp.color_ramp.elements[2].color = (0.97, 0.88, 0.76, 1.0)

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
    output.location = (300, 0)

    bsdf = nodes.new('ShaderNodeBsdfPrincipled')
    bsdf.location = (0, 0)
    bsdf.inputs['Base Color'].default_value = (0.22, 0.13, 0.08, 1.0)
    if 'Roughness' in bsdf.inputs:
        bsdf.inputs['Roughness'].default_value = 0.75

    links.new(bsdf.outputs['BSDF'], output.inputs['Surface'])
    return mat

def create_disc_material():
    mat = bpy.data.materials.new(name="Base_Disc_Material")
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    links = mat.node_tree.links
    nodes.clear()

    output = nodes.new('ShaderNodeOutputMaterial')
    output.location = (300, 0)

    bsdf = nodes.new('ShaderNodeBsdfPrincipled')
    bsdf.location = (0, 0)
    bsdf.inputs['Base Color'].default_value = (0.02, 0.02, 0.02, 1.0)
    if 'Roughness' in bsdf.inputs:
        bsdf.inputs['Roughness'].default_value = 0.45

    links.new(bsdf.outputs['BSDF'], output.inputs['Surface'])
    return mat

apple_mat = create_apple_material()
stem_mat = create_stem_material()
disc_mat = create_disc_material()

# --- 3. Generate Apple Geometry ---
bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0, 0, 0))
apple_obj = bpy.context.active_object
apple_obj.name = "Apple"

subsurf_init = apple_obj.modifiers.new(name="Subsurf_Init", type='SUBSURF')
subsurf_init.levels = 4
subsurf_init.render_levels = 4
bpy.ops.object.modifier_apply(modifier="Subsurf_Init")

mesh = apple_obj.data
coords = np.empty((len(mesh.vertices), 3), dtype=np.float32)
mesh.vertices.foreach_get('co', coords.ravel())

norms = np.linalg.norm(coords, axis=1, keepdims=True)
coords_unit = coords / np.maximum(norms, 1e-6)

x = coords_unit[:, 0]
y = coords_unit[:, 1]
z = coords_unit[:, 2]

r_cyl = np.sqrt(x**2 + y**2)
theta = np.arctan2(y, x)

height_factor = 0.86
profile_taper = 1.0 + 0.16 * z - 0.09 * (z ** 2)
lobes = 1.0 + 0.022 * np.cos(5.0 * theta) * (1.0 - z**2)

top_mask = np.maximum(0.0, z)
top_indent = -0.38 * np.exp(-((r_cyl / 0.42) ** 2)) * top_mask

bot_mask = np.maximum(0.0, -z)
bot_indent = 0.22 * np.exp(-((r_cyl / 0.38) ** 2)) * bot_mask

scale_factor = 0.85
new_x = x * profile_taper * lobes * scale_factor
new_y = y * profile_taper * lobes * scale_factor
new_z = (z * height_factor + top_indent + bot_indent) * scale_factor

new_coords = np.column_stack((new_x, new_y, new_z))

# Shift Z so apple base rests right at Z = 0.008 (on top of thin grounding disc)
min_z = np.min(new_coords[:, 2])
new_coords[:, 2] -= (min_z - 0.008)

mesh.vertices.foreach_set('co', new_coords.ravel())
mesh.update()

bpy.ops.object.mode_set(mode='EDIT')
bpy.ops.mesh.select_all(action='SELECT')
bpy.ops.mesh.normals_make_consistent(inside=False)
bpy.ops.object.mode_set(mode='OBJECT')

for poly in mesh.polygons:
    poly.use_smooth = True

subsurf_final = apple_obj.modifiers.new(name="Subsurf_Smooth", type='SUBSURF')
subsurf_final.levels = 2
subsurf_final.render_levels = 2

apple_obj.data.materials.append(apple_mat)

# --- 4. Generate Stem Geometry ---
# Find exact local height of top dimple center
xy_dist = np.sqrt(new_coords[:, 0]**2 + new_coords[:, 1]**2)
center_mask = (xy_dist < 0.06) & (new_coords[:, 2] > np.mean(new_coords[:, 2]))
top_dimple_z = np.min(new_coords[center_mask, 2]) if np.any(center_mask) else 0.8

bpy.ops.mesh.primitive_cylinder_add(
    radius=0.018,
    depth=0.26,
    vertices=16,
    location=(0, 0, 0)
)
stem_obj = bpy.context.active_object
stem_obj.name = "Stem"

stem_mesh = stem_obj.data
stem_coords = np.empty((len(stem_mesh.vertices), 3), dtype=np.float32)
stem_mesh.vertices.foreach_get('co', stem_coords.ravel())

# Move stem mesh so its bottom base is at Z = 0
stem_coords[:, 2] -= stem_coords[:, 2].min()

z_stem = stem_coords[:, 2]
stem_len = z_stem.max()
z_norm = z_stem / np.maximum(stem_len, 1e-6)

# Taper & organic curve
r_factor = 1.0 + 0.45 * ((1.0 - z_norm) ** 2) + 0.18 * (z_norm ** 2)
stem_coords[:, 0] *= r_factor
stem_coords[:, 1] *= r_factor

bend_x = 0.032 * (z_norm ** 1.3)
bend_y = 0.014 * (z_norm ** 1.3)
stem_coords[:, 0] += bend_x
stem_coords[:, 1] += bend_y

stem_mesh.vertices.foreach_set('co', stem_coords.ravel())
stem_mesh.update()

for poly in stem_mesh.polygons:
    poly.use_smooth = True

stem_subsurf = stem_obj.modifiers.new(name="Subsurf", type='SUBSURF')
stem_subsurf.levels = 1

stem_obj.data.materials.append(stem_mat)

# Anchor stem inside the top dimple crown
stem_obj.location = (0.0, 0.0, top_dimple_z - 0.035)

# --- 5. Generate Base Disc Geometry ---
bpy.ops.mesh.primitive_cylinder_add(
    radius=0.45,
    depth=0.008,
    vertices=32,
    location=(0, 0, 0.004)
)
disc_obj = bpy.context.active_object
disc_obj.name = "Base_Disc"

bevel = disc_obj.modifiers.new(name="Bevel", type='BEVEL')
bevel.width = 0.002
bevel.segments = 3

for poly in disc_obj.data.polygons:
    poly.use_smooth = True

disc_obj.data.materials.append(disc_mat)

# --- 6. Assemble Scene Hierarchy ---
stem_obj.parent = apple_obj
disc_obj.parent = apple_obj

bpy.context.view_layer.objects.active = apple_obj
apple_obj.select_set(True)
stem_obj.select_set(True)
disc_obj.select_set(True)
