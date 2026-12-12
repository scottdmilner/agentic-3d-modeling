import math
import random
import bpy
import bmesh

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

mball_data.resolution = 0.045
mball_data.render_resolution = 0.04

# 1. Central Core Mass (guarantees solid interior with no floating internal elements)
num_core_elements = 35
for i in range(num_core_elements):
    r_core = random.uniform(0.0, 0.55)
    ang_core = random.uniform(0, 2.0 * math.pi)
    cx = r_core * math.cos(ang_core) * 1.15
    cy = r_core * math.sin(ang_core) * 0.95
    cz = random.uniform(0.1, 0.45)

    elem = mball_data.elements.new(type='BALL')
    elem.co = (cx, cy, cz)
    elem.radius = random.uniform(0.32, 0.48)

# 2. Base Attachment Ring (low, wide foundation)
num_base_elements = 30
for i in range(num_base_elements):
    angle = (i / num_base_elements) * 2.0 * math.pi
    rad = random.uniform(0.3, 1.05)
    bx = rad * math.cos(angle) * 1.2
    by = rad * math.sin(angle) * 0.98
    bz = random.uniform(0.04, 0.12)

    elem = mball_data.elements.new(type='BALL')
    elem.co = (bx, by, bz)
    elem.radius = random.uniform(0.24, 0.36)

# 3. Primary Branching Lobes radiating outward in a tight dome envelope
num_primary_lobes = 46
lobe_targets = []

for i in range(num_primary_lobes):
    # Fibonacci dome distribution for tight packing
    inclination = math.acos(1.0 - 0.75 * (i + 0.5) / num_primary_lobes)
    azimuth = i * 2.39996323  # Golden angle

    # Low and wide envelope
    r_xy = 1.38 * math.sin(inclination)
    z = 0.82 * math.cos(inclination) + 0.12

    x = r_xy * math.cos(azimuth) * 1.12
    y = r_xy * math.sin(azimuth) * 0.94

    lobe_targets.append((x, y, z))

# Internal filler lobes to ensure dense center
for i in range(22):
    r_fill = random.uniform(0.1, 0.75)
    ang = random.uniform(0, 2.0 * math.pi)
    fx = r_fill * math.cos(ang) * 1.1
    fy = r_fill * math.sin(ang) * 0.9
    fz = random.uniform(0.3, 0.72) * math.sqrt(max(0.05, 1.0 - (r_fill / 0.85) ** 2)) + 0.12
    lobe_targets.append((fx, fy, fz))

# 4. Construct Stems, Outer Lobes, and Multi-knobbed Floret Tips
for tx, ty, tz in lobe_targets:
    # Extend base origin deep inside the core mass (ensures zero detachment from main body)
    start_x = tx * 0.12
    start_y = ty * 0.12
    start_z = 0.12

    # High step count to guarantee solid overlapping tube along stem
    steps = 14
    for s in range(steps):
        t = s / float(steps - 1)
        jitter_x = random.uniform(-0.03, 0.03) * (1.0 - t * 0.5)
        jitter_y = random.uniform(-0.03, 0.03) * (1.0 - t * 0.5)
        jitter_z = random.uniform(-0.015, 0.015)

        px = start_x + (tx - start_x) * t + jitter_x
        py = start_y + (ty - start_y) * t + jitter_y
        pz = start_z + (tz - start_z) * t + jitter_z

        # Thick stem radius for continuous merging
        radius = 0.15 + 0.06 * math.sin(t * math.pi)

        elem = mball_data.elements.new(type='BALL')
        elem.co = (px, py, pz)
        elem.radius = radius

    # Split floret tip into 4 to 6 overlapping sub-knobs (cauliflower clusters)
    num_knobs = random.randint(4, 6)
    for k in range(num_knobs):
        k_angle = (k / float(num_knobs)) * 2.0 * math.pi + random.uniform(-0.25, 0.25)
        k_dist = random.uniform(0.07, 0.12)  # Kept close so knobs overlap heavily
        kx = tx + math.cos(k_angle) * k_dist
        ky = ty + math.sin(k_angle) * k_dist
        kz = tz + random.uniform(-0.02, 0.08)

        # Main knob center
        knob_elem = mball_data.elements.new(type='BALL')
        knob_elem.co = (kx, ky, kz)
        knob_elem.radius = random.uniform(0.12, 0.15)  # Large radius ensures full fusion

        # Micro verrucae bumps embedded tightly on the knob tip
        for mb in range(3):
            bx = kx + random.uniform(-0.035, 0.035)
            by = ky + random.uniform(-0.035, 0.035)
            bz = kz + random.uniform(0.01, 0.04)
            bump_elem = mball_data.elements.new(type='BALL')
            bump_elem.co = (bx, by, bz)
            bump_elem.radius = random.uniform(0.075, 0.095)

# Convert Metaball to Mesh object
bpy.context.view_layer.objects.active = mball_obj
mball_obj.select_set(True)
bpy.ops.object.convert(target='MESH')

coral_obj = bpy.context.active_object
coral_obj.name = "CauliflowerCoral"

# Ensure 100% contiguous mesh by removing any isolated mesh islands
bm = bmesh.new()
bm.from_mesh(coral_obj.data)

visited = set()
islands = []

for v in bm.verts:
    if v not in visited:
        island = []
        queue = [v]
        visited.add(v)
        for current in queue:
            island.append(current)
            for edge in current.link_edges:
                other = edge.other_vert(current)
                if other not in visited:
                    visited.add(other)
                    queue.append(other)
        islands.append(island)

# Keep only the single largest connected main body island
if len(islands) > 1:
    islands.sort(key=lambda isl: len(isl), reverse=True)
    verts_to_delete = []
    for isl in islands[1:]:
        verts_to_delete.extend(isl)
    bmesh.ops.delete(bm, geom=verts_to_delete, context='VERTS')

bm.to_mesh(coral_obj.data)
bm.free()
coral_obj.data.update()

# Ground the object so it sits precisely at Z=0
min_z = min(v.co.z for v in coral_obj.data.vertices)
for v in coral_obj.data.vertices:
    v.co.z -= min_z

# Enable Smooth Shading
for poly in coral_obj.data.polygons:
    poly.use_smooth = True

# Macro Organic Displacement (lobe undulations and ridges)
tex_macro = bpy.data.textures.new("CoralMacroNoise", type='CLOUDS')
tex_macro.noise_scale = 0.35
tex_macro.noise_depth = 3

mod_macro = coral_obj.modifiers.new(name="MacroDisplace", type='DISPLACE')
mod_macro.texture = tex_macro
mod_macro.strength = 0.035

# Granular Surface Displacement (verrucae / polyp bumps)
tex_verrucae = bpy.data.textures.new("VerrucaeGranular", type='CLOUDS')
tex_verrucae.noise_scale = 0.022
tex_verrucae.noise_depth = 4

mod_verrucae = coral_obj.modifiers.new(name="VerrucaeDisplace", type='DISPLACE')
mod_verrucae.texture = tex_verrucae
mod_verrucae.strength = 0.016

# Subdivision Surface Modifier for smooth high-resolution surface
mod_subsurf = coral_obj.modifiers.new(name="Subsurface", type='SUBSURF')
mod_subsurf.levels = 1
mod_subsurf.render_levels = 2

# Material with warm sandy beige, tan, and subtle green-gray undertones
mat = bpy.data.materials.new(name="CauliflowerCoralMaterial")
mat.use_nodes = True
nodes = mat.node_tree.nodes
links = mat.node_tree.links

nodes.clear()

node_out = nodes.new(type='ShaderNodeOutputMaterial')
node_bsdf = nodes.new(type='ShaderNodeBsdfPrincipled')

# Procedural noise for natural color variation
node_tex_coord = nodes.new(type='ShaderNodeTexCoord')
node_noise = nodes.new(type='ShaderNodeTexNoise')
node_noise.inputs['Scale'].default_value = 3.5
node_noise.inputs['Detail'].default_value = 4.0
node_noise.inputs['Roughness'].default_value = 0.65

node_ramp = nodes.new(type='ShaderNodeValToRGB')
ramp = node_ramp.color_ramp

# Palette: Deep Tan -> Sandy Beige -> Light Tan -> Green-Gray Tint
ramp.elements[0].position = 0.15
ramp.elements[0].color = (0.48, 0.38, 0.27, 1.0)  # Crevice tan/brown

elem1 = ramp.elements.new(0.45)
elem1.color = (0.78, 0.68, 0.53, 1.0)  # Main sandy beige

elem2 = ramp.elements.new(0.72)
elem2.color = (0.84, 0.76, 0.62, 1.0)  # Light tan floret highlights

ramp.elements[1].position = 0.92
ramp.elements[1].color = (0.47, 0.53, 0.45, 1.0)  # Faint green-gray undertone

# Shader connections
links.new(node_tex_coord.outputs['Object'], node_noise.inputs['Vector'])
links.new(node_noise.outputs['Factor'], node_ramp.inputs['Factor'])
links.new(node_ramp.outputs['Color'], node_bsdf.inputs['Base Color'])
links.new(node_bsdf.outputs['BSDF'], node_out.inputs['Surface'])

if 'Roughness' in node_bsdf.inputs:
    node_bsdf.inputs['Roughness'].default_value = 0.85
if 'Subsurface Weight' in node_bsdf.inputs:
    node_bsdf.inputs['Subsurface Weight'].default_value = 0.18
elif 'Subsurface' in node_bsdf.inputs:
    node_bsdf.inputs['Subsurface'].default_value = 0.18

if 'Subsurface Radius' in node_bsdf.inputs:
    node_bsdf.inputs['Subsurface Radius'].default_value = (0.8, 0.6, 0.4)

coral_obj.data.materials.append(mat)
