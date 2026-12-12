import bpy
import bmesh
import math
import random
from mathutils import Vector, Matrix

# Clear existing objects in scene safely
for obj in list(bpy.data.objects):
    bpy.data.objects.remove(obj, do_unlink=True)
for m in list(bpy.data.meshes):
    bpy.data.meshes.remove(m, do_unlink=True)
for mat in list(bpy.data.materials):
    bpy.data.materials.remove(mat, do_unlink=True)

# Create mesh and object
mesh = bpy.data.meshes.new("DurianMesh")
obj = bpy.data.objects.new("Durian", mesh)
bpy.context.scene.collection.objects.link(obj)

bm = bmesh.new()

# Resolution of base durian sphere
u_segments = 46
v_segments = 32

# Create base UV sphere for durian body
bmesh.ops.create_uvsphere(bm, u_segments=u_segments, v_segments=v_segments, radius=1.0)

# Custom float layer to store spine/valley factor for procedural shading
factor_layer = bm.verts.layers.float.new("spine_factor")

# Durian dimensions (in meters)
durian_rx = 0.11
durian_ry = 0.105
durian_rz = 0.145

def procedural_noise(p):
    """Custom procedural 3D noise replacement using trigonometric functions."""
    val = math.sin(p.x * 14.0 + p.y * 9.0) * math.cos(p.z * 16.0 + p.x * 4.0)
    val += math.sin(p.y * 22.0 + p.z * 17.0) * 0.5
    return val * 0.02

# Deform sphere into organic 5-lobed durian shape
for v in bm.verts:
    p = v.co.copy()
    zn = p.z  # normalized height (-1 to +1)
    
    # 5-lobed cross-sectional carpel shape characteristic of durians
    angle = math.atan2(p.y, p.x)
    carpels = 1.0 + 0.045 * math.cos(5 * angle) + 0.015 * math.cos(10 * angle)
    
    # Vertical profile (tapered top and bottom, fullest around middle/lower section)
    profile = math.cos(zn * math.pi * 0.46) ** 0.8
    
    # Organic noise modulation
    n_val = procedural_noise(p * 3.2)
    
    scale_xy = profile * carpels + n_val
    
    v.co.x = p.x * durian_rx * scale_xy
    v.co.y = p.y * durian_ry * scale_xy
    v.co.z = p.z * durian_rz * (1.0 + n_val * 0.5)
    
    v[factor_layer] = 0.0

bm.verts.ensure_lookup_table()
bm.faces.ensure_lookup_table()

# Identify top pole faces for stem socket insertion
top_socket_cutoff = durian_rz * 0.86
body_faces = []
socket_faces = []

for f in bm.faces:
    if f.calc_center_median().z >= top_socket_cutoff:
        socket_faces.append(f)
    else:
        body_faces.append(f)

# Depress socket faces slightly to form stem insertion cavity
for f in socket_faces:
    for v in f.verts:
        v.co.z -= 0.007
        v[factor_layer] = -1.0

# Inset body faces to form base rims for individual pyramidal spines
inset_res = bmesh.ops.inset_individual(
    bm,
    faces=body_faces,
    thickness=0.0026,
    use_even_offset=True
)

inner_faces = inset_res['faces']

# Mark inner inset vertices with mid-spine factor
for f in inner_faces:
    for v in f.verts:
        if v[factor_layer] == 0.0:
            v[factor_layer] = 0.4

# Poke inner faces to generate sharp pyramidal spine apexes
random.seed(101)

for f in inner_faces:
    center = f.calc_center_median()
    normal = f.normal.copy()
    
    z_rel = center.z / durian_rz
    
    # Spines are longest around equator and slightly shorter near poles
    h_factor = math.cos(z_rel * 1.25)
    spine_len = (0.016 + 0.008 * max(0.0, h_factor)) * random.uniform(0.88, 1.12)
    
    # Tilt spines slightly outward
    tilt = Vector((0.0, 0.0, z_rel * 0.12))
    spine_dir = (normal + tilt).normalized()
    
    # Poke face to create peak vertex
    poke_res = bmesh.ops.poke(bm, faces=[f])
    apex_v = poke_res['verts'][0]
    
    # Displace apex vertex outward along normal vector
    apex_v.co = center + spine_dir * spine_len
    apex_v[factor_layer] = 1.0  # Tip factor

# Generate woody stem
stem_base_center = Vector((0.0, 0.0, durian_rz * 0.84))
stem_height = 0.072
stem_segments_radial = 20

stem_bm = bmesh.new()
bmesh.ops.create_cone(
    stem_bm,
    cap_ends=True,
    cap_subdiv=2,
    segments=stem_segments_radial,
    radius1=0.012,
    radius2=0.0075,
    depth=stem_height
)

stem_factor_layer = stem_bm.verts.layers.float.new("spine_factor")

# Deform stem cylinder with natural curvature and bark texture
for v in stem_bm.verts:
    z_local = v.co.z + (stem_height / 2.0)
    t = z_local / stem_height  # 0.0 at base to 1.0 at cut top
    
    # Organic curve along X/Y
    curve_x = math.sin(t * 1.3) * 0.011
    curve_y = (1.0 - math.cos(t * 1.1)) * 0.007
    
    # Longitudinal bark ridges
    ang = math.atan2(v.co.y, v.co.x)
    bark = 1.0 + 0.07 * math.cos(7 * ang) + 0.03 * math.sin(11 * ang)
    
    # Cut end flare
    flare = 1.0 + (0.22 * (t ** 4)) if t > 0.8 else 1.0
    
    v.co.x = (v.co.x * bark * flare) + curve_x + stem_base_center.x
    v.co.y = (v.co.y * bark * flare) + curve_y + stem_base_center.y
    v.co.z = z_local + stem_base_center.z
    
    if t >= 0.98 and abs(v.normal.z) > 0.5:
        v[stem_factor_layer] = -2.0  # Stem cut end top disc
    else:
        v[stem_factor_layer] = -1.0  # Stem bark

# Merge stem into main bmesh
bmesh.ops.insert_mesh(bm, mesh=stem_bm)
stem_bm.free()

# Recalculate normals
bmesh.ops.recalc_face_normals(bm, faces=bm.faces)

bm.verts.ensure_lookup_table()
factors = [v[factor_layer] for v in bm.verts]

bm.to_mesh(mesh)
bm.free()

# Smooth shading
if hasattr(mesh, "shade_smooth"):
    mesh.shade_smooth()
else:
    for p in mesh.polygons:
        p.use_smooth = True

# Apply procedural vertex colors
color_attr = mesh.color_attributes.new(name="Color", type='FLOAT_COLOR', domain='POINT')

random.seed(202)
for i, f in enumerate(factors):
    if f >= 0.0:
        # Interpolate color from dark olive green (valleys) -> mid olive -> pale yellow-green (spine tips)
        if f <= 0.4:
            t = f / 0.4
            r = 0.16 + t * (0.38 - 0.16)
            g = 0.22 + t * (0.46 - 0.22)
            b = 0.08 + t * (0.16 - 0.08)
        else:
            t = (f - 0.4) / 0.6
            r = 0.38 + t * (0.82 - 0.38)
            g = 0.46 + t * (0.86 - 0.46)
            b = 0.16 + t * (0.50 - 0.16)
            
        # Per-vertex organic noise variation
        nv = (random.random() - 0.5) * 0.025
        r = max(0.0, min(1.0, r + nv))
        g = max(0.0, min(1.0, g + nv * 1.2))
        b = max(0.0, min(1.0, b + nv * 0.8))
        
    elif f == -1.0:  # Woody stem bark
        r = 0.32 + random.uniform(-0.02, 0.02)
        g = 0.25 + random.uniform(-0.02, 0.02)
        b = 0.16 + random.uniform(-0.01, 0.01)
    elif f == -2.0:  # Stem cut top plane
        r = 0.68 + random.uniform(-0.03, 0.03)
        g = 0.58 + random.uniform(-0.03, 0.03)
        b = 0.42 + random.uniform(-0.02, 0.02)
    else:
        r, g, b = 0.3, 0.3, 0.2
        
    color_attr.data[i].color = (r, g, b, 1.0)

# Create Durian Material
mat = bpy.data.materials.new(name="DurianMaterial")
mat.use_nodes = True
nodes = mat.node_tree.nodes
links = mat.node_tree.links

nodes.clear()

output_node = nodes.new(type='ShaderNodeOutputMaterial')
principled_node = nodes.new(type='ShaderNodeBsdfPrincipled')

# Attribute node for Vertex Color
color_attr_node = nodes.new(type='ShaderNodeAttribute')
color_attr_node.attribute_name = "Color"

# Noise & Bump for micro-texture detail
bump_node = nodes.new(type='ShaderNodeBump')
bump_node.inputs['Strength'].default_value = 0.15
bump_node.inputs['Distance'].default_value = 0.005

noise_node = nodes.new(type='ShaderNodeTexNoise')
noise_node.inputs['Scale'].default_value = 80.0
noise_node.inputs['Detail'].default_value = 4.0

# Node connections
links.new(color_attr_node.outputs['Color'], principled_node.inputs['Base Color'])
links.new(noise_node.outputs['Factor'], bump_node.inputs['Height'])
links.new(bump_node.outputs['Normal'], principled_node.inputs['Normal'])

principled_node.inputs['Roughness'].default_value = 0.68

links.new(principled_node.outputs['BSDF'], output_node.inputs['Surface'])

# Assign material to durian object
obj.data.materials.append(mat)