import math
import bmesh
import bpy

# Clear default scene objects safely
if bpy.context.object and bpy.context.object.mode != 'OBJECT':
    bpy.ops.object.mode_set(mode='OBJECT')
bpy.ops.object.select_all(action='SELECT')
bpy.ops.object.delete()

# Parameters for Auger Shell (Terebridae) morphology
num_turns = 14
theta_max = num_turns * 2.0 * math.pi
n_theta = 400  # Steps along spiral length
n_phi = 32     # Steps around whorl cross-section
height = 9.0
r_base = 1.15

verts = []
faces = []

# 1. Apex vertex (protoconch tip)
verts.append((0.0, 0.0, height))

grid_idx = []

# 2. Parametric spiral grid generation
for i in range(1, n_theta):
    t = i / (n_theta - 1)  # Parameter from 0 (apex) to 1 (base)
    theta = t * theta_max

    # Non-linear growth profile for realistic slender shell taper
    t_shape = math.pow(t, 1.06)
    r_c = r_base * t_shape
    z_c = height * (1.0 - math.pow(t, 0.93))

    # Whorl cross-section radii based on spiral pitch
    pitch = (height / num_turns) * (0.35 + 0.65 * math.pow(t, 0.35))
    r_z = pitch * 0.53
    r_r = r_c * 0.56

    row = []
    for j in range(n_phi):
        phi = (j / n_phi) * 2.0 * math.pi
        cos_p = math.cos(phi)
        sin_p = math.sin(phi)

        x_loc = r_r * cos_p
        z_loc = r_z * sin_p

        # Inner columella flattening towards central Z-axis
        if cos_p < 0:
            x_loc *= (1.0 + 0.28 * cos_p)

        # Geometric surface details:
        # A. Subsutural groove (characteristic spiral band near top of each whorl)
        d_sub = -0.16 * math.exp(-((phi - 0.78) ** 2) / 0.09) * r_r

        # B. Wavy axial growth ribs (18 per turn)
        rib_phase = 18.0 * theta + 1.8 * sin_p
        rib_mask = max(0.0, math.cos(phi - 0.25)) ** 1.3
        d_rib = 0.075 * r_r * math.sin(rib_phase) * rib_mask

        # C. Fine spiral striae / parallel ridges
        d_ridge = 0.02 * r_r * math.cos(10.0 * phi)

        dr = d_sub + d_rib + d_ridge
        x_loc += dr * cos_p
        z_loc += dr * sin_p

        # Aperture flaring and siphonal canal notch near the base
        if t > 0.86:
            w = (t - 0.86) / 0.14
            flare = 1.0 + 0.28 * (w ** 2)
            x_loc *= flare
            z_loc *= flare
            if sin_p < 0 and cos_p > -0.3:
                z_loc -= 0.18 * (w ** 2) * abs(sin_p)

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

# 4. Interior aperture & columella wall closure
last_row = grid_idx[-1]

inner1_idx = []
for j in range(n_phi):
    v = verts[last_row[j]]
    verts.append((v[0] * 0.72, v[1] * 0.72, v[2] + 0.25))
    inner1_idx.append(len(verts) - 1)

inner2_idx = []
for j in range(n_phi):
    v = verts[last_row[j]]
    verts.append((v[0] * 0.35, v[1] * 0.35, v[2] + 0.85))
    inner2_idx.append(len(verts) - 1)

columella_cap_idx = len(verts)
verts.append((0.0, 0.0, 1.3))

for j in range(n_phi):
    j_next = (j + 1) % n_phi
    faces.append([last_row[j], last_row[j_next], inner1_idx[j_next], inner1_idx[j]])

for j in range(n_phi):
    j_next = (j + 1) % n_phi
    faces.append([inner1_idx[j], inner1_idx[j_next], inner2_idx[j_next], inner2_idx[j]])

for j in range(n_phi):
    j_next = (j + 1) % n_phi
    faces.append([inner2_idx[j], inner2_idx[j_next], columella_cap_idx])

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

# Set smooth shading safely across Blender versions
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
obj.rotation_euler = (math.radians(15), math.radians(-10), math.radians(30))

# 6. Procedural Brown-and-Cream Pattern Material
mat = bpy.data.materials.new(name="AugerShellPattern")
mat.use_nodes = True
nodes = mat.node_tree.nodes
links = mat.node_tree.links
nodes.clear()

node_output = nodes.new(type='ShaderNodeOutputMaterial')
node_output.location = (800, 0)

node_bsdf = nodes.new(type='ShaderNodeBsdfPrincipled')
node_bsdf.location = (500, 0)
node_bsdf.inputs['Roughness'].default_value = 0.28
if 'Subsurface Weight' in node_bsdf.inputs:
    node_bsdf.inputs['Subsurface Weight'].default_value = 0.04

node_texcoord = nodes.new(type='ShaderNodeTexCoord')
node_texcoord.location = (-800, 0)

node_sep = nodes.new(type='ShaderNodeSeparateXYZ')
node_sep.location = (-600, 0)
links.new(node_texcoord.outputs['Object'], node_sep.inputs['Vector'])

# Calculate spiral angle around Z-axis (ARCTAN2 in Blender 5.0)
node_atan2 = nodes.new(type='ShaderNodeMath')
node_atan2.operation = 'ARCTAN2'
node_atan2.location = (-400, 100)
links.new(node_sep.outputs['Y'], node_atan2.inputs[0])
links.new(node_sep.outputs['X'], node_atan2.inputs[1])

node_scale_angle = nodes.new(type='ShaderNodeMath')
node_scale_angle.operation = 'MULTIPLY'
node_scale_angle.inputs[1].default_value = 2.5
node_scale_angle.location = (-200, 100)
links.new(node_atan2.outputs['Value'], node_scale_angle.inputs[0])

node_scale_z = nodes.new(type='ShaderNodeMath')
node_scale_z.operation = 'MULTIPLY'
node_scale_z.inputs[1].default_value = 3.2
node_scale_z.location = (-200, -100)
links.new(node_sep.outputs['Z'], node_scale_z.inputs[0])

node_add_spiral = nodes.new(type='ShaderNodeMath')
node_add_spiral.operation = 'ADD'
node_add_spiral.location = (0, 0)
links.new(node_scale_angle.outputs['Value'], node_add_spiral.inputs[0])
links.new(node_scale_z.outputs['Value'], node_add_spiral.inputs[1])

# Procedural noise to create organic wavy growth pattern
node_noise = nodes.new(type='ShaderNodeTexNoise')
node_noise.location = (-200, -300)
node_noise.inputs['Scale'].default_value = 7.5
node_noise.inputs['Detail'].default_value = 4.0
links.new(node_texcoord.outputs['Object'], node_noise.inputs['Vector'])

node_add_noise = nodes.new(type='ShaderNodeMath')
node_add_noise.operation = 'ADD'
node_add_noise.location = (160, 0)
links.new(node_add_spiral.outputs['Value'], node_add_noise.inputs[0])

noise_fac_output = node_noise.outputs['Factor'] if 'Factor' in node_noise.outputs else node_noise.outputs['Fac']
links.new(noise_fac_output, node_add_noise.inputs[1])

# Color Ramp for cream and rich brown spiral flames
node_ramp = nodes.new(type='ShaderNodeValToRGB')
node_ramp.location = (320, 0)
links.new(node_add_noise.outputs['Value'], node_ramp.inputs['Fac'])

ramp = node_ramp.color_ramp
ramp.interpolation = 'LINEAR'

ramp.elements[0].position = 0.0
ramp.elements[0].color = (0.95, 0.90, 0.81, 1.0)  # Cream / Ivory

ramp.elements[1].position = 1.0
ramp.elements[1].color = (0.92, 0.86, 0.76, 1.0)  # Pale cream

e1 = ramp.elements.new(0.32)
e1.color = (0.52, 0.32, 0.16, 1.0)  # Warm caramel brown

e2 = ramp.elements.new(0.62)
e2.color = (0.22, 0.10, 0.04, 1.0)  # Deep coffee brown

links.new(node_ramp.outputs['Color'], node_bsdf.inputs['Base Color'])
links.new(node_bsdf.outputs['BSDF'], node_output.inputs['Surface'])

obj.data.materials.append(mat)
