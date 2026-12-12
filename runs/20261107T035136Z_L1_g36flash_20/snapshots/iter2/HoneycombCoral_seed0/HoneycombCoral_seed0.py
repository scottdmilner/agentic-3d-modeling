import bpy
import bmesh
import math
import mathutils
import random

# Clear existing objects and data
bpy.ops.object.select_all(action='SELECT')
bpy.ops.object.delete()

for block in bpy.data.meshes:
    bpy.data.meshes.remove(block)
for block in bpy.data.materials:
    bpy.data.materials.remove(block)

# Create base dome geometry using BMesh
bm = bmesh.new()

# High-resolution icosphere for organic surface detail
bmesh.ops.create_icosphere(bm, subdivisions=6, radius=1.4)

# Set face smooth shading directly in BMesh
for f in bm.faces:
    f.smooth = True

# Translate sphere so bottom rests near Z = 0
bmesh.ops.translate(bm, vec=mathutils.Vector((0.0, 0.0, 0.7)), verts=bm.verts)

# Shape sphere into a natural dome sitting on a flattened base
for v in bm.verts:
    p = v.co.copy()
    
    # Low-frequency organic mound asymmetry
    macro_noise = mathutils.noise.noise(p * 0.65) * 0.14
    p.x += macro_noise * (p.x / 1.4)
    p.y += macro_noise * (p.y / 1.4)
    
    # Vertical flattening for characteristic coral head dome proportion
    p.z *= 0.78
    
    # Flatten base at bottom plane (Z <= 0.05) and create flared rim
    if p.z <= 0.05:
        p.z = 0.0
    elif p.z < 0.30:
        flare = 1.0 + 0.16 * (((0.30 - p.z) / 0.30) ** 1.4)
        p.x *= flare
        p.y *= flare
        
    v.co = p

# Generate cell center seeds (corallite layout) distributed across the dome
random.seed(42)
seeds = []
num_seeds = 220
phi = math.pi * (math.sqrt(5.0) - 1.0)

for i in range(num_seeds):
    y = 1.0 - (i / float(num_seeds - 1))
    if y < -0.25:
        continue
    radius = math.sqrt(max(0.0, 1.0 - y * y))
    theta = phi * i
    
    x = math.cos(theta) * radius * 1.45
    y_coord = math.sin(theta) * radius * 1.45
    z = (y + 0.3) * 0.95
    
    # Random jitter for natural organic cell arrangement
    jitter = mathutils.Vector((
        random.uniform(-0.07, 0.07),
        random.uniform(-0.07, 0.07),
        random.uniform(-0.04, 0.04)
    ))
    seeds.append(mathutils.Vector((x, y_coord, z)) + jitter)

# Spatial KDTree for fast 3D Voronoi cell distance computation
kd = mathutils.kdtree.KDTree(len(seeds))
for i, s in enumerate(seeds):
    kd.insert(s, i)
kd.balance()

# Transfer BMesh to Mesh object for displacement and attribute calculation
mesh = bpy.data.meshes.new("HoneycombCoralMesh")
bm.to_mesh(mesh)
bm.free()

obj = bpy.data.objects.new("HoneycombCoral", mesh)
bpy.context.collection.objects.link(obj)
bpy.context.view_layer.objects.active = obj
obj.select_set(True)

vertex_colors = []

# Process vertices to deform honeycomb pits, septa walls, and polyp clusters
for v in mesh.vertices:
    pos = v.co.copy()
    norm = v.normal.copy()
    
    # Base transition factor (taper features near flat bottom)
    base_factor = min(1.0, max(0.0, pos.z / 0.18))
    base_factor = base_factor * base_factor * (3.0 - 2.0 * base_factor) # smoothstep
    
    c_val = 0.0
    if base_factor > 0.001:
        res = kd.find_n(pos, 2)
        if len(res) >= 2:
            co1, idx1, d1 = res[0]
            co2, idx2, d2 = res[1]
            
            # Voronoi distance to edge (0 at boundary wall, 1 in pit center)
            edge_dist = d2 - d1
            cell_t = min(1.0, max(0.0, edge_dist / 0.165))
            
            # Concave corallite pit depression
            pit = -0.155 * (cell_t ** 1.35)
            
            # Radial septa ridges inside each pit
            vec = pos - co1
            angle = math.atan2(vec.y, vec.x)
            septa = math.sin(12.0 * angle) * 0.011 * cell_t * (1.0 - cell_t * 0.45)
            
            # Bumpy polyp center (columella) knob inside deep pits
            columella = max(0.0, (cell_t - 0.65) / 0.35)
            polyp_bump = math.sin(columella * math.pi) * 0.024
            
            # Micro sponge porous texture noise
            micro_noise = (mathutils.noise.noise(pos * 24.0) - 0.5) * 0.014
            
            total_disp = (pit + septa + polyp_bump + micro_noise) * base_factor
            
            # Apply normal displacement
            v.co += norm * total_disp
            
            # Vertex color factor (0.0 = ridge top, 1.0 = deep pit center)
            c_val = min(1.0, max(0.0, cell_t + (mathutils.noise.noise(pos * 15.0) - 0.5) * 0.14))
            c_val *= base_factor
            
    # Organic color mapping: warm sandy beige on ridges, muted green in deep pits
    c_ridge = mathutils.Vector((0.88, 0.81, 0.68))  # Warm sandy beige
    c_tan   = mathutils.Vector((0.58, 0.52, 0.38))  # Muted tan slope
    c_green = mathutils.Vector((0.23, 0.31, 0.19))  # Muted dark algae green
    
    if c_val < 0.45:
        factor = c_val / 0.45
        col = c_ridge.lerp(c_tan, factor)
    else:
        factor = (c_val - 0.45) / 0.55
        col = c_tan.lerp(c_green, factor)
        
    vertex_colors.append(col)

# Store color attribute on mesh
color_attr = mesh.color_attributes.new(name="Color", type='FLOAT_COLOR', domain='POINT')
for i, col in enumerate(vertex_colors):
    color_attr.data[i].color = (col.x, col.y, col.z, 1.0)

# Update mesh topology and recalculate bounds
mesh.update()

# Ensure object smooth shading mode
bpy.ops.object.shade_smooth()

# Create procedural shader material
mat = bpy.data.materials.new(name="HoneycombCoralMaterial")
mat.use_nodes = True
nodes = mat.node_tree.nodes
links = mat.node_tree.links

nodes.clear()

output_node = nodes.new(type='ShaderNodeOutputMaterial')
principled_node = nodes.new(type='ShaderNodeBsdfPrincipled')
attr_node = nodes.new(type='ShaderNodeAttribute')
attr_node.attribute_name = "Color"

# Micro porous skeleton bump mapping
noise_node = nodes.new(type='ShaderNodeTexNoise')
noise_node.inputs['Scale'].default_value = 55.0
noise_node.inputs['Detail'].default_value = 6.0
noise_node.inputs['Roughness'].default_value = 0.75

bump_node = nodes.new(type='ShaderNodeBump')
bump_node.inputs['Strength'].default_value = 0.12
bump_node.inputs['Distance'].default_value = 0.015

links.new(noise_node.outputs['Factor'], bump_node.inputs['Height'])
links.new(bump_node.outputs['Normal'], principled_node.inputs['Normal'])

links.new(attr_node.outputs['Color'], principled_node.inputs['Base Color'])
principled_node.inputs['Roughness'].default_value = 0.85

links.new(principled_node.outputs['BSDF'], output_node.inputs['Surface'])

obj.data.materials.append(mat)
