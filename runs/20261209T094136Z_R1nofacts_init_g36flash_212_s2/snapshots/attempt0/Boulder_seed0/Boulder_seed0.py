import bpy
import bmesh
import math
from mathutils import Vector, Matrix
from mathutils.noise import noise

# Clear all existing objects in the scene
bpy.ops.wm.read_factory_settings(use_empty=True)

# ---------------------------------------------------------
# 1. SCENE SETUP (Camera & Lighting)
# ---------------------------------------------------------
# Set up scene render units
scene = bpy.context.scene
scene.unit_settings.system = 'METRIC'

# Create Camera positioned at a slightly elevated 3/4 perspective
cam_data = bpy.data.cameras.new("MainCamera")
cam_data.lens = 50
cam_obj = bpy.data.objects.new("MainCamera", cam_data)
scene.collection.objects.link(cam_obj)
scene.camera = cam_obj

# Elevated 3/4 perspective looking at the center of the boulder
cam_obj.location = (6.0, -6.5, 4.2)
target_point = Vector((0.0, 0.0, 0.3))
direction = target_point - cam_obj.location
cam_obj.rotation_euler = direction.to_track_quat('-Z', 'Y').to_euler()

# Main Sunlight (Key light emphasizing erosion relief and flat top)
sun_data = bpy.data.lights.new("SunKey", type='SUN')
sun_data.energy = 3.5
sun_data.color = (1.0, 0.92, 0.82)
sun_obj = bpy.data.objects.new("SunKey", sun_data)
scene.collection.objects.link(sun_obj)
sun_obj.rotation_euler = (math.radians(52), math.radians(15), math.radians(35))

# Secondary Fill Light (Cool sky tones for shadows)
fill_data = bpy.data.lights.new("SunFill", type='SUN')
fill_data.energy = 1.2
fill_data.color = (0.65, 0.75, 0.9)
fill_obj = bpy.data.objects.new("SunFill", fill_data)
scene.collection.objects.link(fill_obj)
fill_obj.rotation_euler = (math.radians(-35), math.radians(-30), math.radians(-130))


# ---------------------------------------------------------
# 2. HELPER NOISE FUNCTIONS
# ---------------------------------------------------------
def fbm(p, octaves=4, lacunarity=2.0, gain=0.5):
    """Fractional Brownian Motion using mathutils.noise."""
    val = 0.0
    amp = 1.0
    freq = 1.0
    total_amp = 0.0
    for _ in range(octaves):
        val += noise(p * freq) * amp
        total_amp += amp
        amp *= gain
        freq *= lacunarity
    return val / total_amp


# ---------------------------------------------------------
# 3. BASE GEOMETRY CREATION (Broad Low-Profile Block)
# ---------------------------------------------------------
# Start with a mesh box scaled to low-profile boulder dimensions (wide X/Y, reduced Z)
mesh = bpy.data.meshes.new("BoulderMesh")
boulder = bpy.data.objects.new("Sandstone_Boulder", mesh)
scene.collection.objects.link(boulder)

bm = bmesh.new()
# Create initial box: Width ~ 4.4m, Depth ~ 3.4m, Height ~ 1.4m
bmesh.ops.create_cube(bm, size=2.0)

# Scale base vertices into a wide, low-profile silhouette
for v in bm.verts:
    v.co.x *= 2.2
    v.co.y *= 1.7
    v.co.z *= 0.70

# Distort low-poly box shape into an irregular asymmetric mass
for v in bm.verts:
    # Asymmetric bulge and shear
    v.co.x += math.sin(v.co.y * 1.2) * 0.35
    v.co.y += math.cos(v.co.x * 0.9) * 0.30
    
    # Flare out the lower base for a grounded, eroded look
    if v.co.z < 0:
        v.co.x *= 1.15
        v.co.y *= 1.12
    # Flatten and broaden top edge overhangs slightly
    else:
        v.co.x *= 1.05
        v.co.y *= 1.05

bm.to_mesh(mesh)
bm.free()

# Set active object
bpy.context.view_layer.objects.active = boulder
boulder.select_set(True)

# Apply Bevel modifier to round block edges before subdivision
bevel = boulder.modifiers.new("Bevel", "BEVEL")
bevel.width = 0.45
bevel.segments = 3
bevel.limit_method = 'NONE'
bpy.ops.object.modifier_apply(modifier="Bevel")

# Apply high-level Subdivision Surface for dense micro-geometry detail
subsurf = boulder.modifiers.new("Subsurf", "SUBSURF")
subsurf.levels = 5
subsurf.render_levels = 5
bpy.ops.object.modifier_apply(modifier="Subsurf")


# ---------------------------------------------------------
# 4. PROCEDURAL VERTEX DISPLACEMENT (Sedimentary Strata & Pitting)
# ---------------------------------------------------------
mesh = boulder.data
mesh.calc_normals()

# Work directly on subdivided mesh vertex positions
verts = mesh.vertices
num_verts = len(verts)

for v in verts:
    p = v.co.copy()
    n = v.normal.copy()
    
    # 1. Macro organic shaping (large structural undulations)
    macro_noise = fbm(p * 0.35, octaves=4, lacunarity=2.1) * 0.50
    
    # 2. Weathered Sedimentary Strata (Horizontal terraces & shelves)
    # Warped Z coordinate creates non-uniform, natural tilt to sedimentary rock layers
    z_warped = p.z + fbm(p * 0.65, octaves=3) * 0.30
    strata_freq = 5.5
    strata_raw = math.sin(z_warped * strata_freq)
    
    # Step/terrace profile using non-linear mapping
    strata_ledges = math.tanh(strata_raw * 2.8) * 0.16
    
    # Overhanging shelf lips along strata lines
    shelf_lip = math.pow(max(0.0, math.sin(z_warped * strata_freq + 0.3)), 4) * 0.09
    
    # 3. Erosion fractures & blocky chips
    fracture = fbm(p * 1.6, octaves=3) * 0.14
    
    # 4. Fine Pitting (Salt weathering / honeycomb erosion pockets)
    pit_raw = noise(p * 11.0)
    pitting = -math.pow(max(0.0, pit_raw), 2.2) * 0.22 if pit_raw > 0 else 0.0
    
    # 5. High-frequency Granular Sandstone Grit
    grit = fbm(p * 32.0, octaves=2) * 0.016
    
    # Combine radial & normal displacements
    total_disp = macro_noise + strata_ledges + shelf_lip + fracture + pitting + grit
    p_new = p + n * total_disp
    
    # 6. Flat-topped profile constraint
    # Flatten Z movement on the upper section to preserve broad table-top silhouette
    if p.z > 0.15:
        height_mask = min(1.0, (p.z - 0.15) / 0.55)
        height_mask = height_mask * height_mask # Ease-in curve
        
        # Soft target height for the flat upper table
        target_z = 0.72 + fbm(Vector((p.x, p.y, 0.0)) * 0.75, octaves=3) * 0.10
        p_new.z = p_new.z * (1.0 - height_mask * 0.65) + target_z * (height_mask * 0.65)
    
    v.co = p_new

# Update normals and set smooth shading
mesh.calc_normals()
mesh.update()
for f in mesh.polygons:
    f.use_smooth = True


# ---------------------------------------------------------
# 5. MATERIAL SETUP (Warm Reddish-Brown Sandstone Shader)
# ---------------------------------------------------------
mat = bpy.data.materials.new(name="Warm_Sandstone_Mat")
mat.use_nodes = True
nodes = mat.node_tree.nodes
links = mat.node_tree.links

# Clear default nodes
nodes.clear()

# Create Shader Nodes
output_node = nodes.new(type='ShaderNodeOutputMaterial')
bsdf = nodes.new(type='ShaderNodeBsdfPrincipled')

tex_coord = nodes.new(type='ShaderNodeTexCoord')
mapping = nodes.new(type='ShaderNodeMapping')
mapping.inputs['Scale'].default_value = (1.2, 1.2, 1.2)

# Macro color noise (Strata banding and iron-oxide staining)
noise_macro = nodes.new(type='ShaderNodeTexNoise')
noise_macro.inputs['Scale'].default_value = 2.5
noise_macro.inputs['Detail'].default_value = 4.0
noise_macro.inputs['Roughness'].default_value = 0.65

color_ramp = nodes.new(type='ShaderNodeValToRGB')
# Earthy reddish-brown sandstone palette
elements = color_ramp.color_ramp.elements
elements[0].position = 0.0
elements[0].color = (0.28, 0.09, 0.04, 1.0) # Deep iron oxide crevice brown

el1 = color_ramp.color_ramp.elements.new(0.38)
el1.color = (0.48, 0.18, 0.08, 1.0) # Warm terracotta brown

el2 = color_ramp.color_ramp.elements.new(0.72)
el2.color = (0.62, 0.28, 0.13, 1.0) # Weathered reddish sand

elements[1].position = 1.0
elements[1].color = (0.74, 0.42, 0.22, 1.0) # Light ochre highlight

# Micro surface bump for fine sandstone grain render detail
noise_micro = nodes.new(type='ShaderNodeTexNoise')
noise_micro.inputs['Scale'].default_value = 45.0
noise_micro.inputs['Detail'].default_value = 6.0

bump = nodes.new(type='ShaderNodeBump')
bump.inputs['Strength'].default_value = 0.25
bump.inputs['Distance'].default_value = 0.05

# Connect Shader Nodes
links.new(tex_coord.outputs['Object'], mapping.inputs['Vector'])
links.new(mapping.outputs['Vector'], noise_macro.inputs['Vector'])
links.new(noise_macro.outputs['Fac'], color_ramp.inputs['Fac'])
links.new(color_ramp.outputs['Color'], bsdf.inputs['Base Color'])

links.new(mapping.outputs['Vector'], noise_micro.inputs['Vector'])
links.new(noise_micro.outputs['Fac'], bump.inputs['Height'])
links.new(bump.outputs['Normal'], bsdf.inputs['Normal'])

# Set rough matte sandstone surface properties
bsdf.inputs['Roughness'].default_value = 0.92

links.new(bsdf.outputs['BSDF'], output_node.inputs['Surface'])

# Assign material to boulder
boulder.data.materials.append(mat)
