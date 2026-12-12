import math
import bmesh
import bpy

# Clear default scene objects safely
if bpy.context.object and bpy.context.object.mode != 'OBJECT':
    bpy.ops.object.mode_set(mode='OBJECT')
bpy.ops.object.select_all(action='SELECT')
bpy.ops.object.delete()

# Parameters for Auger Shell (Terebridae) morphology
num_turns = 13
n_theta = 380  # Steps along spiral length
n_phi = 32     # Steps around whorl cross-section
height = 8.8
r_base = 1.2

verts = []
faces = []

# 1. Apex vertex (protoconch tip)
verts.append((0.0, 0.0, height))

grid_idx = []

# 2. Parametric spiral grid generation
for i in range(1, n_theta):
    t = i / (n_theta - 1)  # Parameter from 0 (apex) to 1 (base)
    theta = t * num_turns * 2.0 * math.pi

    # Non-linear growth profile for slender conical shell taper
    t_shape = math.pow(t, 1.05)
    r_c = r_base * t_shape
    z_c = height * (1.0 - math.pow(t, 0.92))

    # Whorl cross-section radii based on spiral pitch
    pitch = (height / num_turns) * (0.35 + 0.65 * math.pow(t, 0.4))
    r_z = pitch * 0.52
    r_r = r_c * 0.52

    row = []
    for j in range(n_phi):
        phi = (j / n_phi) * 2.0 * math.pi
        cos_p = math.cos(phi)
        sin_p = math.sin(phi)

        x_loc = r_r * cos_p
        z_loc = r_z * sin_p

        # Inner columella flattening towards central axis
        if cos_p < 0:
            x_loc *= (1.0 + 0.25 * cos_p)

        # Geometric surface details
        # A. Subsutural groove band
        d_sub = -0.15 * math.exp(-((phi - 0.8) ** 2) / 0.10) * r_r

        # B. Wavy axial growth ribs
        rib_phase = 18.0 * theta + 1.5 * sin_p
        rib_mask = max(0.0, math.cos(phi - 0.2)) ** 1.2
        d_rib = 0.08 * r_r * math.sin(rib_phase) * rib_mask

        dr = d_sub + d_rib
        x_loc += dr * cos_p
        z_loc += dr * sin_p

        # Aperture flaring and siphonal canal notch near the base
        if t > 0.88:
            w = (t - 0.88) / 0.12
            flare = 1.0 + 0.35 * (w ** 2)
            x_loc *= flare
            z_loc *= flare
            if sin_p < 0 and cos_p > -0.2:
                z_loc -= 0.22 * (w ** 2)

        # World coordinates (spiral transformation)
        x = (r_c + x_loc) * math.cos(theta)
        y = (r_c + x_loc) * math.sin(theta)
        z = z_c + z_loc

        verts.append((x, y, z))
        row.append(len(verts) - 1)

    grid_idx.append(row)

# 3. Build faces
# Apex fan
for j in range(n_phi):
    j_next = (j + 1) % n_phi
    faces.append([0, grid_idx[0][j_next], grid_idx[0][j]])

# Main spire body quad grid
for i in range(len(grid_idx) - 1):
    r1 = grid_idx[i]
    r2 = grid_idx[i + 1]
    for j in range(n_phi):
        j_next = (j + 1) % n_phi
        faces.append([r1[j], r1[j_next], r2[j_next], r2[j]])

# 4. Interior aperture & columella closure
last_row = grid_idx[-1]
inner_idx = []
for j in range(n_phi):
    v = verts[last_row[j]]
    verts.append((v[0] * 0.65, v[1] * 0.65, v[2] + 0.3))
    inner_idx.append(len(verts) - 1)

center_cap = len(verts)
verts.append((0.0, 0.0, 0.8))

for j in range(n_phi):
    j_next = (j + 1) % n_phi
    faces.append([last_row[j], last_row[j_next], inner_idx[j_next], inner_idx[j]])
    faces.append([inner_idx[j], inner_idx[j_next], center_cap])

# 5. Create Object and Mesh
mesh = bpy.data.meshes.new("AugerShellMesh")
obj = bpy.data.objects.new("AugerShell", mesh)

bpy.context.collection.objects.link(obj)
bpy.context.view_layer.objects.active = obj
obj.select_set(True)

mesh.from_pydata(verts, [], faces)
mesh.update()

# Recalculate mesh normals
bm = bmesh.new()
bm.from_mesh(mesh)
bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
bm.to_mesh(mesh)
bm.free()

# Set smooth shading safely
try:
    mesh.shade_smooth()
except AttributeError:
    bpy.ops.object.shade_smooth()

# Add Subdivision Surface Modifier
subsurf = obj.modifiers.new(name="Subsurface", type='SUBSURF')
subsurf.levels = 2
subsurf.render_levels = 2

# Position object centered at origin with three-quarter presentation tilt
bpy.ops.object.origin_set(type='ORIGIN_GEOMETRY', center='BOUNDS')
obj.location = (0.0, 0.0, 0.0)
obj.rotation_euler = (math.radians(12), math.radians(-8), math.radians(25))

# 6. Procedural Brown-and-Cream Wavy Pattern Material
mat = bpy.data.materials.new(name="AugerShellPattern")
mat.use_nodes = True
nodes = mat.node_tree.nodes
links = mat.node_tree.links
nodes.clear()

node_output = nodes.new(type='ShaderNodeOutputMaterial')
node_output.location = (1000, 0)

node_bsdf = nodes.new(type='ShaderNodeBsdfPrincipled')
node_bsdf.location = (700, 0)
node_bsdf.inputs['Roughness'].default_value = 0.25

node_texcoord = nodes.new(type='ShaderNodeTexCoord')
node_texcoord.location = (-1000, 0)

node_sep = nodes.new(type='ShaderNodeSeparateXYZ')
node_sep.location = (-800, 0)
links.new(node_texcoord.outputs['Object'], node_sep.inputs['Vector'])

# Calculate spiral angle around Z-axis
node_atan2 = nodes.new(type='ShaderNodeMath')
node_atan2.operation = 'ARCTAN2'
node_atan2.location = (-600, 100)
links.new(node_sep.outputs['Y'], node_atan2.inputs[0])
links.new(node_sep.outputs['X'], node_atan2.inputs[1])

# Axial flame band frequency
node_scale_angle = nodes.new(type='ShaderNodeMath')
node_scale_angle.operation = 'MULTIPLY'
node_scale_angle.inputs[1].default_value = 16.0
node_scale_angle.location = (-400, 100)
links.new(node_atan2.outputs['Value'], node_scale_angle.inputs[0])

# Growth line Z progression
node_scale_z = nodes.new(type='ShaderNodeMath')
node_scale_z.operation = 'MULTIPLY'
node_scale_z.inputs[1].default_value = 3.5
node_scale_z.location = (-400, -100)
links.new(node_sep.outputs['Z'], node_scale_z.inputs[0])

# Organic noise distortion for wavy flames
node_noise = nodes.new(type='ShaderNodeTexNoise')
node_noise.location = (-600, -300)
node_noise.inputs['Scale'].default_value = 4.0
node_noise.inputs['Detail'].default_value = 3.0
links.new(node_texcoord.outputs['Object'], node_noise.inputs['Vector'])

node_noise_scale = nodes.new(type='ShaderNodeMath')
node_noise_scale.operation = 'MULTIPLY'
node_noise_scale.inputs[1].default_value = 3.0
node_noise_scale.location = (-400, -300)
noise_fac = node_noise.outputs['Factor'] if 'Factor' in node_noise.outputs else node_noise.outputs['Fac']
links.new(noise_fac, node_noise_scale.inputs[0])

# Combine coordinates
node_add1 = nodes.new(type='ShaderNodeMath')
node_add1.operation = 'ADD'
node_add1.location = (-200, 0)
links.new(node_scale_angle.outputs['Value'], node_add1.inputs[0])
links.new(node_scale_z.outputs['Value'], node_add1.inputs[1])

node_add2 = nodes.new(type='ShaderNodeMath')
node_add2.operation = 'ADD'
node_add2.location = (0, 0)
links.new(node_add1.outputs['Value'], node_add2.inputs[0])
links.new(node_noise_scale.outputs['Value'], node_add2.inputs[1])

# Periodic Sine wrapping to generate infinite repeating growth markings
node_sine = nodes.new(type='ShaderNodeMath')
node_sine.operation = 'SINE'
node_sine.location = (180, 0)
links.new(node_add2.outputs['Value'], node_sine.inputs[0])

# Map [-1..1] -> [0..1]
node_madd = nodes.new(type='ShaderNodeMath')
node_madd.operation = 'MULTIPLY_ADD'
node_madd.inputs[1].default_value = 0.5
node_madd.inputs[2].default_value = 0.5
node_madd.location = (340, 0)
links.new(node_sine.outputs['Value'], node_madd.inputs[0])

# Color Ramp for cream background and rich brown flames
node_ramp = nodes.new(type='ShaderNodeValToRGB')
node_ramp.location = (480, 0)
links.new(node_madd.outputs['Value'], node_ramp.inputs['Fac'])

ramp = node_ramp.color_ramp
ramp.interpolation = 'LINEAR'

ramp.elements[0].position = 0.15
ramp.elements[0].color = (0.95, 0.90, 0.81, 1.0)  # Cream / Ivory

ramp.elements[1].position = 0.85
ramp.elements[1].color = (0.92, 0.86, 0.76, 1.0)  # Light Ivory

e1 = ramp.elements.new(0.38)
e1.color = (0.48, 0.26, 0.11, 1.0)  # Warm Chestnut Brown

e2 = ramp.elements.new(0.65)
e2.color = (0.22, 0.09, 0.03, 1.0)  # Dark Chocolate Brown

links.new(node_ramp.outputs['Color'], node_bsdf.inputs['Base Color'])
links.new(node_bsdf.outputs['BSDF'], node_output.inputs['Surface'])

obj.data.materials.append(mat)