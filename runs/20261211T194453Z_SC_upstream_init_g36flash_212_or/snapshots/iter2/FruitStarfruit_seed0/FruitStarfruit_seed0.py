import bpy
import math

# Clear existing scene
bpy.ops.wm.read_factory_settings(use_empty=True)

# ---------------------------------------------------------
# PARAMETERS FOR STARFRUIT GEOMETRY
# ---------------------------------------------------------
N_RINGS = 64          # Longitudinal resolution
N_SEGS_PER_LOBE = 16  # 5 lobes * 16 = 80 radial segments
N_SEGS = 5 * N_SEGS_PER_LOBE
LENGTH = 0.150        # 15 cm total length

R_OUTER_MAX = 0.054   # Wing tip radius (5.4 cm)
R_INNER_MAX = 0.017   # Deep valley radius (1.7 cm)

vertices = []
faces = []
weights = []

for i in range(N_RINGS + 1):
    u = i / N_RINGS  # 0 to 1 along Z
    
    # Radius profile along length: plump center, smooth end tapers
    env = math.sin(math.pi * u) ** 0.55 if 0.0 < u < 1.0 else 0.0
    shape_env = env * (1.0 + 0.12 * math.sin(math.pi * u * 0.8))
    
    z_pos = (u - 0.5) * LENGTH
    
    # Top stem cavity depression
    if u > 0.94:
        t_top = (u - 0.94) / 0.06
        z_pos -= 0.006 * (t_top ** 2)
        
    for j in range(N_SEGS):
        theta = (j / N_SEGS) * 2.0 * math.pi
        
        # 5-lobe star profile calculation
        sector_angle = 2.0 * math.pi / 5.0
        local_angle = math.fmod(theta + sector_angle / 2.0, sector_angle)
        if local_angle < 0:
            local_angle += sector_angle
            
        # Map to [-1, 1], where 0 is crest (wing tip)
        norm_phase = (local_angle - sector_angle / 2.0) / (sector_angle / 2.0)
        abs_p = abs(norm_phase)
        
        # Sharp wing crest, deep smooth valley profile
        crest_factor = math.pow(1.0 - abs_p, 1.85)
        
        r_out = R_OUTER_MAX * shape_env
        r_in = R_INNER_MAX * shape_env
        r_local = r_in + (r_out - r_in) * crest_factor
        
        # Organic surface variation
        wobble = 1.0 + 0.012 * math.sin(5.0 * theta + u * 4.0)
        r_local *= wobble
        
        vx = r_local * math.cos(theta)
        vy = r_local * math.sin(theta)
        vz = z_pos
        
        vertices.append((vx, vy, vz))
        
        # Weight for green ridge edges (1.0 at crests, 0.0 in valleys)
        edge_weight = math.pow(crest_factor, 2.8) * (0.3 + 0.7 * shape_env)
        weights.append(edge_weight)

# Build quad faces for body
for i in range(N_RINGS):
    for j in range(N_SEGS):
        j_next = (j + 1) % N_SEGS
        v1 = i * N_SEGS + j
        v2 = i * N_SEGS + j_next
        v3 = (i + 1) * N_SEGS + j_next
        v4 = (i + 1) * N_SEGS + j
        faces.append((v1, v2, v3, v4))

# Bottom end cap
bot_center = (0.0, 0.0, -0.5 * LENGTH - 0.001)
bot_idx = len(vertices)
vertices.append(bot_center)
weights.append(0.0)
for j in range(N_SEGS):
    j_next = (j + 1) % N_SEGS
    faces.append((bot_idx, j_next, j))

# Top cavity cap
top_center = (0.0, 0.0, 0.5 * LENGTH - 0.006)
top_idx = len(vertices)
vertices.append(top_center)
weights.append(0.0)
top_ring_start = N_RINGS * N_SEGS
for j in range(N_SEGS):
    j_next = (j + 1) % N_SEGS
    faces.append((top_idx, top_ring_start + j, top_ring_start + j_next))

# Create Body Mesh
fruit_mesh = bpy.data.meshes.new("Starfruit_Mesh")
fruit_mesh.from_pydata(vertices, [], faces)
fruit_mesh.update()

fruit_obj = bpy.data.objects.new("Starfruit", fruit_mesh)
bpy.context.collection.objects.link(fruit_obj)

# Store Ridge Highlight Weight in Color Attribute
color_attr = fruit_mesh.color_attributes.new(
    name="RidgeWeight",
    type='FLOAT_COLOR',
    domain='POINT'
)
for i, w in enumerate(weights):
    color_attr.data[i].color = (w, w, w, 1.0)

# ---------------------------------------------------------
# STEM GEOMETRY
# ---------------------------------------------------------
stem_verts = []
stem_faces = []
stem_rings = 12
stem_segs = 12
stem_length = 0.024
stem_radius = 0.003

for s_i in range(stem_rings + 1):
    st = s_i / stem_rings
    sz = (0.5 * LENGTH - 0.005) + st * stem_length
    sx = 0.004 * (st ** 1.5)
    sy = 0.002 * math.sin(st * math.pi)
    sr = stem_radius * (1.0 - 0.25 * st)
    
    for s_j in range(stem_segs):
        s_angle = (s_j / stem_segs) * 2.0 * math.pi
        px = sx + sr * math.cos(s_angle)
        py = sy + sr * math.sin(s_angle)
        pz = sz
        stem_verts.append((px, py, pz))

for s_i in range(stem_rings):
    for s_j in range(stem_segs):
        s_jn = (s_j + 1) % stem_segs
        v1 = s_i * stem_segs + s_j
        v2 = s_i * stem_segs + s_jn
        v3 = (s_i + 1) * stem_segs + s_jn
        v4 = (s_i + 1) * stem_segs + s_j
        stem_faces.append((v1, v2, v3, v4))

# Stem top cap
stem_top_center = (0.004, 0.002, 0.5 * LENGTH - 0.005 + stem_length)
stem_top_idx = len(stem_verts)
stem_verts.append(stem_top_center)
stem_top_start = stem_rings * stem_segs
for s_j in range(stem_segs):
    s_jn = (s_j + 1) % stem_segs
    stem_faces.append((stem_top_idx, stem_top_start + s_j, stem_top_start + s_jn))

stem_mesh = bpy.data.meshes.new("Stem_Mesh")
stem_mesh.from_pydata(stem_verts, [], stem_faces)
stem_mesh.update()

stem_obj = bpy.data.objects.new("Stem", stem_mesh)
bpy.context.collection.objects.link(stem_obj)

stem_color_attr = stem_mesh.color_attributes.new(
    name="RidgeWeight",
    type='FLOAT_COLOR',
    domain='POINT'
)
for i in range(len(stem_verts)):
    stem_color_attr.data[i].color = (0.0, 0.0, 0.0, 1.0)

# ---------------------------------------------------------
# SHADER SETUP
# ---------------------------------------------------------
mat_fruit = bpy.data.materials.new(name="Starfruit_Skin")
mat_fruit.use_nodes = True
nodes_f = mat_fruit.node_tree.nodes
links_f = mat_fruit.node_tree.links
nodes_f.clear()

output_f = nodes_f.new(type='ShaderNodeOutputMaterial')
bsdf_f = nodes_f.new(type='ShaderNodeBsdfPrincipled')
attr_f = nodes_f.new(type='ShaderNodeAttribute')
ramp_f = nodes_f.new(type='ShaderNodeValToRGB')
noise_f = nodes_f.new(type='ShaderNodeTexNoise')
bump_f = nodes_f.new(type='ShaderNodeBump')

attr_f.attribute_name = "RidgeWeight"

# Tuned color brightness to avoid overexposure clipping
ramp_f.color_ramp.elements[0].position = 0.0
ramp_f.color_ramp.elements[0].color = (0.24, 0.20, 0.03, 1.0)  # Pale cream groove

elem_mid = ramp_f.color_ramp.elements.new(0.40)
elem_mid.color = (0.28, 0.18, 0.01, 1.0)  # Main waxy yellow

ramp_f.color_ramp.elements[-1].position = 0.82
ramp_f.color_ramp.elements[-1].color = (0.03, 0.12, 0.01, 1.0)  # Green ridge highlight

links_f.new(attr_f.outputs['Color'], ramp_f.inputs['Fac'])
links_f.new(ramp_f.outputs['Color'], bsdf_f.inputs['Base Color'])

if 'Roughness' in bsdf_f.inputs:
    bsdf_f.inputs['Roughness'].default_value = 0.38
if 'Subsurface Weight' in bsdf_f.inputs:
    bsdf_f.inputs['Subsurface Weight'].default_value = 0.03
elif 'Subsurface' in bsdf_f.inputs:
    bsdf_f.inputs['Subsurface'].default_value = 0.03

if 'Coat Weight' in bsdf_f.inputs:
    bsdf_f.inputs['Coat Weight'].default_value = 0.15
if 'Coat Roughness' in bsdf_f.inputs:
    bsdf_f.inputs['Coat Roughness'].default_value = 0.3

if 'Scale' in noise_f.inputs:
    noise_f.inputs['Scale'].default_value = 90.0
if 'Strength' in bump_f.inputs:
    bump_f.inputs['Strength'].default_value = 0.008

links_f.new(noise_f.outputs['Fac'], bump_f.inputs['Height'])
links_f.new(bump_f.outputs['Normal'], bsdf_f.inputs['Normal'])
links_f.new(bsdf_f.outputs['BSDF'], output_f.inputs['Surface'])

# Stem Material
mat_stem = bpy.data.materials.new(name="Starfruit_Stem")
mat_stem.use_nodes = True
nodes_s = mat_stem.node_tree.nodes
links_s = mat_stem.node_tree.links
nodes_s.clear()

output_s = nodes_s.new(type='ShaderNodeOutputMaterial')
bsdf_s = nodes_s.new(type='ShaderNodeBsdfPrincipled')
if 'Base Color' in bsdf_s.inputs:
    bsdf_s.inputs['Base Color'].default_value = (0.06, 0.03, 0.01, 1.0)
if 'Roughness' in bsdf_s.inputs:
    bsdf_s.inputs['Roughness'].default_value = 0.85

links_s.new(bsdf_s.outputs['BSDF'], output_s.inputs['Surface'])

# Assign materials
fruit_obj.data.materials.append(mat_fruit)
stem_obj.data.materials.append(mat_stem)

# Smooth Shading & Join
for poly in fruit_mesh.polygons:
    poly.use_smooth = True
for poly in stem_mesh.polygons:
    poly.use_smooth = True

bpy.ops.object.select_all(action='DESELECT')
fruit_obj.select_set(True)
stem_obj.select_set(True)
bpy.context.view_layer.objects.active = fruit_obj
bpy.ops.object.join()

# Subdivision modifier for smooth curved surfaces
subsurf = fruit_obj.modifiers.new(name="Subdivision", type='SUBSURF')
subsurf.levels = 2
subsurf.render_levels = 2

# Final rotation
fruit_obj.rotation_euler = (math.radians(25), math.radians(-20), math.radians(15))
fruit_obj.location = (0.0, 0.0, 0.0)