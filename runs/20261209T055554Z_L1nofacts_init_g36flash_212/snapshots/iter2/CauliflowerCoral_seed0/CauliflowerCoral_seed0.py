import math
import random
import bpy

# Clear default scene
if bpy.context.object and bpy.context.object.mode != 'OBJECT':
    bpy.ops.object.mode_set(mode='OBJECT')
bpy.ops.object.select_all(action='SELECT')
bpy.ops.object.delete()

# Set seed for reproducible organic structure
random.seed(101)

# Create Metaball container for organic lobe fusion
mball_data = bpy.data.metaballs.new("CauliflowerCoralMeta")
mball_obj = bpy.data.objects.new("CauliflowerCoral", mball_data)
bpy.context.collection.objects.link(mball_obj)

mball_data.resolution = 0.035
mball_data.render_resolution = 0.035

# 1. Solid Central Core & Base Attachment (creates compact continuous mass)
num_core_elements = 30
for i in range(num_core_elements):
    r = random.uniform(0.0, 0.65)
    ang = random.uniform(0, 2.0 * math.pi)
    cx = r * math.cos(ang) * 1.1
    cy = r * math.sin(ang) * 0.95
    cz = random.uniform(0.05, 0.35)
    
    elem = mball_data.elements.new(type='BALL')
    elem.co = (cx, cy, cz)
    elem.radius = random.uniform(0.25, 0.40)

# 2. Main Lobes (Tightly packed dome)
num_primary_lobes = 64
lobe_targets = []

for i in range(num_primary_lobes):
    # Fibonacci dome distribution for tight packing
    inclination = math.acos(1.0 - 0.75 * (i + 0.5) / num_primary_lobes)
    azimuth = i * 2.39996323  # Golden angle

    # Low and wide envelope
    r_xy = 1.30 * math.sin(inclination)
    z = 0.75 * math.cos(inclination) + 0.15

    x = r_xy * math.cos(azimuth) * 1.10
    y = r_xy * math.sin(azimuth) * 0.95

    lobe_targets.append((x, y, z))

# Add inner filling targets for compactness
for i in range(30):
    r_fill = random.uniform(0.1, 0.75)
    ang = random.uniform(0, 2.0 * math.pi)
    fx = r_fill * math.cos(ang) * 1.05
    fy = r_fill * math.sin(ang) * 0.92
    fz = random.uniform(0.2, 0.65)
    lobe_targets.append((fx, fy, fz))

# Build main continuous stems and tightly integrated floret tips
for tx, ty, tz in lobe_targets:
    # Stems originate inside the core
    start_x = tx * 0.25
    start_y = ty * 0.25
    start_z = 0.12

    steps = 8  # Dense steps along stem path to prevent gaps
    for s in range(steps):
        t = s / float(steps - 1)
        jitter_x = random.uniform(-0.02, 0.02) * (1.0 - t)
        jitter_y = random.uniform(-0.02, 0.02) * (1.0 - t)
        jitter_z = random.uniform(-0.01, 0.01)

        px = start_x + (tx - start_x) * t + jitter_x
        py = start_y + (ty - start_y) * t + jitter_y
        pz = start_z + (tz - start_z) * t + jitter_z

        # Thick overlapping stems
        radius = 0.14 + 0.04 * math.sin(t * math.pi)

        elem = mball_data.elements.new(type='BALL')
        elem.co = (px, py, pz)
        elem.radius = radius

    # Anchor tip node
    tip_elem = mball_data.elements.new(type='BALL')
    tip_elem.co = (tx, ty, tz)
    tip_elem.radius = random.uniform(0.12, 0.15)

    # Sub-knobs tightly bound to the tip (small offsets guarantee seamless fusion)
    num_knobs = random.randint(3, 5)
    for k in range(num_knobs):
        k_angle = (k / float(num_knobs)) * 2.0 * math.pi + random.uniform(-0.2, 0.2)
        k_dist = random.uniform(0.04, 0.07)  # Small offset prevents detached metaballs
        kx = tx + math.cos(k_angle) * k_dist
        ky = ty + math.sin(k_angle) * k_dist
        kz = tz + random.uniform(0.01, 0.05)

        knob_elem = mball_data.elements.new(type='BALL')
        knob_elem.co = (kx, ky, kz)
        knob_elem.radius = random.uniform(0.08, 0.11)

        # Micro surface bumps directly attached to knobs
        for mb in range(2):
            bx = kx + random.uniform(-0.02, 0.02)
            by = ky + random.uniform(-0.02, 0.02)
            bz = kz + random.uniform(0.01, 0.03)
            bump_elem = mball_data.elements.new(type='BALL')
            bump_elem.co = (bx, by, bz)
            bump_elem.radius = random.uniform(0.05, 0.07)

# Convert Metaball to Mesh object
bpy.context.view_layer.objects.active = mball_obj
mball_obj.select_set(True)
bpy.ops.object.convert(target='MESH')

coral_obj = bpy.context.active_object
coral_obj.name = "CauliflowerCoral"

# Ground the object so it sits precisely at Z=0
min_z = min(v.co.z for v in coral_obj.data.vertices)
for v in coral_obj.data.vertices:
    v.co.z -= min_z

# Enable Smooth Shading
for poly in coral_obj.data.polygons:
    poly.use_smooth = True

# Add Macro Organic Displacement (lobe undulations and ridges)
tex_macro = bpy.data.textures.new("CoralMacroNoise", type='CLOUDS')
tex_macro.noise_scale = 0.32
tex_macro.noise_depth = 3

mod_macro = coral_obj.modifiers.new(name="MacroDisplace", type='DISPLACE')
mod_macro.texture = tex_macro
mod_macro.strength = 0.035

# Add Granular Surface Displacement (verrucae / polyp bumps)
tex_verrucae = bpy.data.textures.new("VerrucaeGranular", type='CLOUDS')
tex_verrucae.noise_scale = 0.022
tex_verrucae.noise_depth = 4

mod_verrucae = coral_obj.modifiers.new(name="VerrucaeDisplace", type='DISPLACE')
mod_verrucae.texture = tex_verrucae
mod_verrucae.strength = 0.015

# Add Subdivision Surface Modifier for smooth high-resolution surface
mod_subsurf = coral_obj.modifiers.new(name="Subsurface", type='SUBSURF')
mod_subsurf.levels = 1
mod_subsurf.render_levels = 2

# Create Material with warm sandy beige, tan, and subtle green-gray undertones
mat = bpy.data.materials.new(name="CauliflowerCoralMaterial")
mat.use_nodes = True
nodes = mat.node_tree.nodes
links = mat.node_tree.links

nodes.clear()

node_out = nodes.new(type='ShaderNodeOutputMaterial')
node_bsdf = nodes.new(type='ShaderNodeBsdfPrincipled')

# Procedural noise for color distribution
node_tex_coord = nodes.new(type='ShaderNodeTexCoord')
node_noise = nodes.new(type='ShaderNodeTexNoise')
node_noise.inputs['Scale'].default_value = 3.5
node_noise.inputs['Detail'].default_value = 4.0
node_noise.inputs['Roughness'].default_value = 0.65

node_ramp = nodes.new(type='ShaderNodeValToRGB')
ramp = node_ramp.color_ramp

# Color Palette: Deep Tan -> Sandy Beige -> Light Tan -> Green-Gray Tint
ramp.elements[0].position = 0.15
ramp.elements[0].color = (0.48, 0.38, 0.27, 1.0)  # Crevice tan/brown

elem1 = ramp.elements.new(0.45)
elem1.color = (0.78, 0.68, 0.53, 1.0)  # Main sandy beige

elem2 = ramp.elements.new(0.72)
elem2.color = (0.84, 0.76, 0.62, 1.0)  # Light tan floret highlights

ramp.elements[1].position = 0.92
ramp.elements[1].color = (0.47, 0.53, 0.45, 1.0)  # Faint green-gray undertone

# Link texture and color ramp to BSDF
links.new(node_tex_coord.outputs['Object'], node_noise.inputs['Vector'])
links.new(node_noise.outputs['Factor'], node_ramp.inputs['Factor'])
links.new(node_ramp.outputs['Color'], node_bsdf.inputs['Base Color'])
links.new(node_bsdf.outputs['BSDF'], node_out.inputs['Surface'])

# Set material properties compatible across Blender versions
if 'Roughness' in node_bsdf.inputs:
    node_bsdf.inputs['Roughness'].default_value = 0.85
if 'Subsurface Weight' in node_bsdf.inputs:
    node_bsdf.inputs['Subsurface Weight'].default_value = 0.18
elif 'Subsurface' in node_bsdf.inputs:
    node_bsdf.inputs['Subsurface'].default_value = 0.18

if 'Subsurface Radius' in node_bsdf.inputs:
    node_bsdf.inputs['Subsurface Radius'].default_value = (0.8, 0.6, 0.4)

coral_obj.data.materials.append(mat)