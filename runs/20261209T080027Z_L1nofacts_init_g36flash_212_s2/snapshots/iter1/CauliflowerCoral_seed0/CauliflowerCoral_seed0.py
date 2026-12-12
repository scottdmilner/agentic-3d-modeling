import math
import random
import bpy

# Clear default scene
if bpy.context.object and bpy.context.object.mode != 'OBJECT':
    bpy.ops.object.mode_set(mode='OBJECT')
bpy.ops.object.select_all(action='SELECT')
bpy.ops.object.delete()

# Set seed for reproducible organic cluster structure
random.seed(101)

# Generate primary floret cluster directions across upper hemisphere
primary_centers = []
num_primary = 65

for i in range(num_primary):
    # Golden spiral distribution on dome
    z = 1.0 - 0.90 * (i / float(num_primary))
    z += random.uniform(-0.02, 0.02)
    z = max(0.06, z)
    r = math.sqrt(max(0.0, 1.0 - z * z))
    theta = i * 2.39996323 + random.uniform(-0.08, 0.08)

    x = r * math.cos(theta)
    y = r * math.sin(theta)

    length = math.sqrt(x * x + y * y + z * z)
    primary_centers.append((x / length, y / length, z / length))

# Construct floret clusters with primary lobes and secondary verrucae (sub-knobs)
clusters = []
for pc in primary_centers:
    p_radius = random.uniform(0.24, 0.32)
    p_amp = random.uniform(0.20, 0.28)

    px, py, pz = pc
    # Find orthogonal basis vectors
    vx = 1.0 if abs(px) < 0.8 else 0.0
    vy = 1.0 if abs(py) < 0.8 else 0.0
    vz = 0.0
    cx = py * vz - pz * vy
    cy = pz * vx - px * vz
    cz = px * vy - py * vx
    l1 = math.sqrt(cx * cx + cy * cy + cz * cz) + 1e-6
    u = (cx / l1, cy / l1, cz / l1)
    w = (py * u[2] - pz * u[1], pz * u[0] - px * u[2], px * u[1] - py * u[0])

    # Secondary verrucae around main floret tip
    sub_centers = []
    n_sub = random.randint(5, 8)
    for s in range(n_sub):
        ang = (s / float(n_sub)) * 2.0 * math.pi + random.uniform(-0.3, 0.3)
        off_rad = random.uniform(0.08, 0.18)
        ox = math.cos(ang) * u[0] + math.sin(ang) * w[0]
        oy = math.cos(ang) * u[1] + math.sin(ang) * w[1]
        oz = math.cos(ang) * u[2] + math.sin(ang) * w[2]

        sx = px + ox * off_rad
        sy = py + oy * off_rad
        sz = pz + oz * off_rad
        slen = math.sqrt(sx * sx + sy * sy + sz * sz)

        s_radius = random.uniform(0.09, 0.14)
        s_amp = random.uniform(0.05, 0.09)
        sub_centers.append((sx / slen, sy / slen, sz / slen, s_radius, s_amp))

    clusters.append({
        'center': pc,
        'radius': p_radius,
        'amp': p_amp,
        'subs': sub_centers
    })

# Add base Icosphere for dome foundation
bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=5, radius=1.0, location=(0, 0, 0))
coral_obj = bpy.context.active_object
coral_obj.name = "CauliflowerCoral"
mesh = coral_obj.data

# Deform Icosphere vertices to build cauliflower lobes and verrucae
base_radius = 0.78

for v in mesh.vertices:
    x, y, z = v.co
    length = math.sqrt(x * x + y * y + z * z)
    if length == 0:
        continue
    nx, ny, nz = x / length, y / length, z / length

    h_pri_max = 0.0
    h_sec_max = 0.0

    for clus in clusters:
        cx, cy, cz = clus['center']
        dot = nx * cx + ny * cy + nz * cz
        if dot > 0.82:
            dot_c = min(1.0, max(-1.0, dot))
            alpha = math.acos(dot_c)
            r_pri = clus['radius']
            if alpha < r_pri:
                val = (math.cos((alpha / r_pri) * (math.pi * 0.5)) ** 0.65) * clus['amp']
                if val > h_pri_max:
                    h_pri_max = val

            for sx, sy, sz, s_r, s_amp in clus['subs']:
                s_dot = nx * sx + ny * sy + nz * sz
                if s_dot > 0.92:
                    s_dot_c = min(1.0, max(-1.0, s_dot))
                    s_alpha = math.acos(s_dot_c)
                    if s_alpha < s_r:
                        s_val = (math.cos((s_alpha / s_r) * (math.pi * 0.5)) ** 0.8) * s_amp
                        if s_val > h_sec_max:
                            h_sec_max = s_val

    total_r = base_radius + h_pri_max + h_sec_max

    rx = nx * total_r
    ry = ny * total_r
    rz = nz * total_r

    # Proportions: low and wide mass
    fx = rx * 1.36
    fy = ry * 1.16
    fz = (rz - 0.04) * 0.76

    v.co.x = fx
    v.co.y = fy
    v.co.z = fz

mesh.update()

# Ground the mass so it sits flat at Z=0
min_z = min(v.co.z for v in mesh.vertices)
for v in mesh.vertices:
    v.co.z -= min_z

# Enable smooth shading
for poly in mesh.polygons:
    poly.use_smooth = True

# Add Macro Organic Displacement for main lobe undulations
tex_macro = bpy.data.textures.new("CoralMacroNoise", type='CLOUDS')
tex_macro.noise_scale = 0.28
tex_macro.noise_depth = 3

mod_macro = coral_obj.modifiers.new(name="MacroDisplace", type='DISPLACE')
mod_macro.texture = tex_macro
mod_macro.strength = 0.032

# Add Granular Surface Displacement for fine polyp bumps
tex_verrucae = bpy.data.textures.new("CoralGranularNoise", type='CLOUDS')
tex_verrucae.noise_scale = 0.016
tex_verrucae.noise_depth = 4

mod_verrucae = coral_obj.modifiers.new(name="VerrucaeDisplace", type='DISPLACE')
mod_verrucae.texture = tex_verrucae
mod_verrucae.strength = 0.015

# Add Subdivision Surface Modifier for high quality surface continuity
mod_subsurf = coral_obj.modifiers.new(name="Subsurface", type='SUBSURF')
mod_subsurf.levels = 1
mod_subsurf.render_levels = 2

# Create Material: warm sandy beige, tan, with faint green-gray undertones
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
node_noise.inputs['Scale'].default_value = 4.2
node_noise.inputs['Detail'].default_value = 4.0
node_noise.inputs['Roughness'].default_value = 0.65

node_ramp = nodes.new(type='ShaderNodeValToRGB')
ramp = node_ramp.color_ramp

# Palette setup
ramp.elements[0].position = 0.12
ramp.elements[0].color = (0.45, 0.35, 0.25, 1.0)  # Crevice tan/brown

elem1 = ramp.elements.new(0.42)
elem1.color = (0.76, 0.66, 0.51, 1.0)  # Warm sandy beige

elem2 = ramp.elements.new(0.72)
elem2.color = (0.85, 0.77, 0.64, 1.0)  # Light tan floret highlights

ramp.elements[1].position = 0.92
ramp.elements[1].color = (0.48, 0.53, 0.46, 1.0)  # Faint green-gray undertone

# Granular bump detail in shader
node_bump = nodes.new(type='ShaderNodeBump')
node_bump.inputs['Strength'].default_value = 0.32
node_bump.inputs['Distance'].default_value = 0.015

node_fine_noise = nodes.new(type='ShaderNodeTexNoise')
node_fine_noise.inputs['Scale'].default_value = 48.0
node_fine_noise.inputs['Detail'].default_value = 6.0

# Connect material nodes
links.new(node_tex_coord.outputs['Object'], node_noise.inputs['Vector'])
links.new(node_noise.outputs['Factor'], node_ramp.inputs['Factor'])
links.new(node_ramp.outputs['Color'], node_bsdf.inputs['Base Color'])

links.new(node_tex_coord.outputs['Object'], node_fine_noise.inputs['Vector'])
links.new(node_fine_noise.outputs['Factor'], node_bump.inputs['Height'])
links.new(node_bump.outputs['Normal'], node_bsdf.inputs['Normal'])

links.new(node_bsdf.outputs['BSDF'], node_out.inputs['Surface'])

# Surface parameters
if 'Roughness' in node_bsdf.inputs:
    node_bsdf.inputs['Roughness'].default_value = 0.85
if 'Subsurface Weight' in node_bsdf.inputs:
    node_bsdf.inputs['Subsurface Weight'].default_value = 0.20
elif 'Subsurface' in node_bsdf.inputs:
    node_bsdf.inputs['Subsurface'].default_value = 0.20

if 'Subsurface Radius' in node_bsdf.inputs:
    node_bsdf.inputs['Subsurface Radius'].default_value = (0.8, 0.6, 0.4)

coral_obj.data.materials.append(mat)
