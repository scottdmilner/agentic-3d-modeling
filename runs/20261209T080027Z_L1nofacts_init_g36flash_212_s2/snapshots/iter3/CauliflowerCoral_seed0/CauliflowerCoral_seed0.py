import math
import random
import bpy
import mathutils

# Clear default scene
if bpy.context.object and bpy.context.object.mode != 'OBJECT':
    bpy.ops.object.mode_set(mode='OBJECT')
bpy.ops.object.select_all(action='SELECT')
bpy.ops.object.delete()

# Set seed for reproducible organic cluster structure
random.seed(101)

created_objects = []

# ==============================================================================
# 1. BASE ATTACHMENT PEDESTAL / STEM
# ==============================================================================
# Create tapered organic base pedestal sitting flat on Z=0
bpy.ops.mesh.primitive_cylinder_add(
    vertices=24,
    radius=0.30,
    depth=0.50,
    location=(0, 0, 0.25)
)
base_obj = bpy.context.active_object
base_obj.name = "CoralBasePedestal"
base_mesh = base_obj.data

# Deform base cylinder into a tapered, organic attachment foot
for v in base_mesh.vertices:
    z_norm = (v.co.z + 0.25) / 0.50  # 0.0 at bottom, 1.0 at top
    
    # Organic taper: narrower base at Z=0 (radius ~0.22), widening up to central core (radius ~0.48)
    r_factor = 0.65 + 0.85 * (z_norm ** 1.2)
    
    # Organic flaring and undulating irregularities around circumference
    angle = math.atan2(v.co.y, v.co.x)
    wobble = 1.0 + 0.08 * math.sin(5 * angle) + 0.05 * math.cos(3 * angle + z_norm * 4.0)
    
    v.co.x *= r_factor * wobble
    v.co.y *= r_factor * wobble
    
    # Flare out bottom skirt right near Z=0
    if z_norm < 0.15:
        flare = 1.0 + 0.35 * (1.0 - z_norm / 0.15)
        v.co.x *= flare
        v.co.y *= flare
        v.co.z = max(0.0, v.co.z + 0.25)  # Align bottom rim flush to Z=0
    else:
        v.co.z += 0.25

base_mesh.update()
created_objects.append(base_obj)

# ==============================================================================
# 2. UPRIGHT KNOBBY BRANCH LOBES & VERRUCAE CLUSTERS
# ==============================================================================
num_lobes = 75

# Distribute lobes across upper dome using a golden-spiral hemisphere sampling
for i in range(num_lobes):
    z_norm = 1.0 - 0.86 * (i / float(num_lobes))  # Upper hemisphere down to near base
    r_norm = math.sqrt(max(0.0, 1.0 - z_norm * z_norm))
    theta = i * 2.39996323  # Golden angle

    # Radial target on dome
    dir_x = r_norm * math.cos(theta)
    dir_y = r_norm * math.sin(theta)
    dir_z = z_norm

    # Low and wide dome proportions
    scale_x = 1.35
    scale_y = 1.12
    scale_z = 0.75

    target_x = dir_x * scale_x
    target_y = dir_y * scale_y
    target_z = dir_z * scale_z

    # Vector direction for upright branch orientation
    b_dir = mathutils.Vector((target_x, target_y, target_z)).normalized()

    # Lobe root origin inside central core
    origin_dist = random.uniform(0.18, 0.42)
    origin = b_dir * origin_dist
    origin.z = max(0.22, origin.z)  # Attach firmly to central base stem

    # Parametric branch dimensions
    lobe_len = random.uniform(0.48, 0.72)
    lobe_rad_xy = random.uniform(0.14, 0.22)

    # Primitive icosphere for high quality rounded lobe head
    bpy.ops.mesh.primitive_ico_sphere_add(
        subdivisions=3,
        radius=1.0,
        location=(0, 0, 0)
    )
    lobe_obj = bpy.context.active_object
    lobe_mesh = lobe_obj.data

    # Frequency and phase variations for unique verrucae polyp bumps per lobe
    freq1 = random.uniform(8.5, 12.5)
    freq2 = random.uniform(13.0, 17.0)
    phase1 = random.uniform(0.0, math.pi * 2.0)
    phase2 = random.uniform(0.0, math.pi * 2.0)

    # Deform icosphere vertices into upright, knobby verrucae lobes
    for v in lobe_mesh.vertices:
        vx, vy, vz = v.co
        v_len = math.sqrt(vx * vx + vy * vy + vz * vz)
        if v_len < 1e-5:
            continue
        nx, ny, nz = vx / v_len, vy / v_len, vz / v_len

        # Normalized Z mapped along lobe height
        t = (nz + 1.0) * 0.5  # 0 at base, 1 at tip

        # Lobe radius profile along height t: tapered stem base, widening towards top tip
        rad_t = (math.sin(t * math.pi * 0.75 + 0.25)) ** 0.8
        if t < 0.35:
            rad_t *= (0.35 + 0.65 * (t / 0.35))

        # Multi-frequency verrucae (knobby surface bumps)
        polar_angle = math.acos(max(-1.0, min(1.0, nz)))
        azimuth = math.atan2(ny, nx)

        verrucae = 0.24 * math.sin(freq1 * polar_angle + phase1) * math.cos(freq1 * azimuth + phase2)
        verrucae += 0.14 * math.cos(freq2 * polar_angle - phase1) * math.sin(freq2 * azimuth)
        
        # Pronounce outward knobby bumps
        verrucae_bump = max(0.0, verrucae) ** 1.25 * 0.28 + verrucae * 0.06

        # Additional small verrucae clusters on top head
        tip_bump = 0.0
        if t > 0.55:
            tip_bump = 0.16 * math.sin(15.0 * azimuth) * math.sin(13.0 * polar_angle)

        r_total = lobe_rad_xy * rad_t * (1.0 + verrucae_bump + tip_bump)

        # Scale local shape: lengthen Z axis and deform radial XY
        length_factor = lobe_len * 0.5
        v.co.x = nx * r_total
        v.co.y = ny * r_total
        v.co.z = nz * length_factor + length_factor * 0.85

    lobe_mesh.update()

    # Align lobe axis to branch direction vector
    rot_quat = mathutils.Vector((0, 0, 1)).rotation_difference(b_dir)
    lobe_obj.rotation_mode = 'QUATERNION'
    lobe_obj.rotation_quaternion = rot_quat
    lobe_obj.location = origin

    created_objects.append(lobe_obj)

# ==============================================================================
# 3. COMBINE BRANCHES AND BASE INTO SINGLE OBJECT
# ==============================================================================
bpy.ops.object.select_all(action='DESELECT')
for obj in created_objects:
    obj.select_set(True)

bpy.context.view_layer.objects.active = base_obj
bpy.ops.object.join()

coral_obj = bpy.context.active_object
coral_obj.name = "CauliflowerCoral"
mesh = coral_obj.data

# Ground the coral mass so it rests flush at Z=0
min_z = min(v.co.z for v in mesh.vertices)
for v in mesh.vertices:
    v.co.z -= min_z

# Enable smooth shading
for poly in mesh.polygons:
    poly.use_smooth = True

# ==============================================================================
# 4. MODIFIERS (SURFACE CONTINUITY & GRANULAR DETAIL)
# ==============================================================================
# Fine granular surface bump modifier for realistic tactile polyp texture
tex_gran = bpy.data.textures.new("CoralGranularNoise", type='CLOUDS')
tex_gran.noise_scale = 0.022
tex_gran.noise_depth = 4

mod_displace = coral_obj.modifiers.new(name="GranularDisplace", type='DISPLACE')
mod_displace.texture = tex_gran
mod_displace.strength = 0.012

# Subdivision Surface Modifier for smooth organic transitions between knobby lobes
mod_subsurf = coral_obj.modifiers.new(name="Subsurface", type='SUBSURF')
mod_subsurf.levels = 1
mod_subsurf.render_levels = 2

# ==============================================================================
# 5. MATERIAL (WARM SANDY BEIGE, TAN & FAINT GREEN-GRAY UNDERTONES)
# ==============================================================================
mat = bpy.data.materials.new(name="CauliflowerCoralMaterial")
mat.use_nodes = True
nodes = mat.node_tree.nodes
links = mat.node_tree.links

nodes.clear()

node_out = nodes.new(type='ShaderNodeOutputMaterial')
node_bsdf = nodes.new(type='ShaderNodeBsdfPrincipled')

# Organic noise texture for color variation across lobes and crevices
node_tex_coord = nodes.new(type='ShaderNodeTexCoord')
node_noise = nodes.new(type='ShaderNodeTexNoise')
node_noise.inputs['Scale'].default_value = 5.5
node_noise.inputs['Detail'].default_value = 4.0
node_noise.inputs['Roughness'].default_value = 0.70

node_ramp = nodes.new(type='ShaderNodeValToRGB')
ramp = node_ramp.color_ramp

# Coral Color Palette
ramp.elements[0].position = 0.10
ramp.elements[0].color = (0.42, 0.33, 0.23, 1.0)  # Crevice shadow tan/brown

elem1 = ramp.elements.new(0.38)
elem1.color = (0.76, 0.65, 0.50, 1.0)  # Warm sandy beige

elem2 = ramp.elements.new(0.68)
elem2.color = (0.87, 0.79, 0.66, 1.0)  # Light tan knob highlights

ramp.elements[1].position = 0.92
ramp.elements[1].color = (0.46, 0.52, 0.43, 1.0)  # Faint green-gray undertone

# Micro bump detail in shader
node_bump = nodes.new(type='ShaderNodeBump')
node_bump.inputs['Strength'].default_value = 0.35
node_bump.inputs['Distance'].default_value = 0.012

node_fine_noise = nodes.new(type='ShaderNodeTexNoise')
node_fine_noise.inputs['Scale'].default_value = 52.0
node_fine_noise.inputs['Detail'].default_value = 6.0

# Connect shader nodes
links.new(node_tex_coord.outputs['Object'], node_noise.inputs['Vector'])
links.new(node_noise.outputs['Factor'], node_ramp.inputs['Factor'])
links.new(node_ramp.outputs['Color'], node_bsdf.inputs['Base Color'])

links.new(node_tex_coord.outputs['Object'], node_fine_noise.inputs['Vector'])
links.new(node_fine_noise.outputs['Factor'], node_bump.inputs['Height'])
links.new(node_bump.outputs['Normal'], node_bsdf.inputs['Normal'])

links.new(node_bsdf.outputs['BSDF'], node_out.inputs['Surface'])

# Surface finish properties
if 'Roughness' in node_bsdf.inputs:
    node_bsdf.inputs['Roughness'].default_value = 0.85
if 'Subsurface Weight' in node_bsdf.inputs:
    node_bsdf.inputs['Subsurface Weight'].default_value = 0.20
elif 'Subsurface' in node_bsdf.inputs:
    node_bsdf.inputs['Subsurface'].default_value = 0.20

if 'Subsurface Radius' in node_bsdf.inputs:
    node_bsdf.inputs['Subsurface Radius'].default_value = (0.8, 0.6, 0.4)

coral_obj.data.materials.append(mat)
