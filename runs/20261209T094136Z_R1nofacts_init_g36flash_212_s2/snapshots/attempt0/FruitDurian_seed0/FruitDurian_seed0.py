import math
import random
import bpy
import bmesh
from mathutils import Vector

# Clear existing objects from scene
if bpy.context.object:
    bpy.ops.object.mode_set(mode='OBJECT')
bpy.ops.object.select_all(action='SELECT')
bpy.ops.object.delete(do_unlink=True)

# Create BMesh for Durian Fruit
bm = bmesh.new()

# Create initial base cube to turn into a high-density Quad Sphere
bmesh.ops.create_cube(bm, size=1.0)

# Subdivide cube faces: 17 cuts -> 18x18 quads per face = 1944 quad faces (1944 spines)
bmesh.ops.subdivide(bm, edges=bm.edges, cuts=17)

# Durian Dimensions
radius_x = 0.098
radius_y = 0.092
height_z = 0.140

# Shape vertices into 5-lobed organic durian ellipsoid
for v in bm.verts:
    vec = v.co.normalized()
    x, y, z = vec.x, vec.y, vec.z
    
    phi = math.atan2(y, x)
    
    # 5 natural durian carpel lobes
    lobe = 1.0 + 0.055 * math.cos(5 * phi) + 0.015 * math.sin(10 * phi)
    
    # Vertical profile (slightly wider lower belly)
    belly = 1.0 + 0.09 * (1.0 - z**2) - 0.04 * z
    
    r_factor = lobe * belly
    
    v.co.x = vec.x * radius_x * r_factor
    v.co.y = vec.y * radius_y * r_factor
    v.co.z = vec.z * height_z

# Re-calculate normals after deformation
bm.normal_update()

# Poke all quad faces to create center apex vertices for pyramidal spines
poke_res = bmesh.ops.poke(bm, faces=bm.faces)
apex_verts = set(poke_res['verts'])

# Transform poked center vertices outward to form sharp pyramidal spines
for v in bm.verts:
    if v in apex_verts:
        norm = v.normal.normalized()
        z_pos = v.co.z
        
        # Scale spine height based on vertical position (taper near top and bottom poles)
        pole_factor = max(0.25, math.sqrt(max(0.0, 1.0 - (z_pos / (height_z * 1.04))**2)))
        
        # Deterministic pseudo-random variation per spine for natural texture
        noise = 0.85 + 0.30 * (math.sin(v.co.x * 65.0 + v.co.y * 75.0 + v.co.z * 85.0) * 0.5 + 0.5)
        
        spine_len = 0.026 * pole_factor * noise
        v.co += norm * spine_len
    else:
        # Pull valley vertices slightly inward to accentuate sharp recesses between spines
        v.co -= v.normal.normalized() * 0.002

# Generate Stem and Sepal Cap at Top Pole
stem_base_z = height_z * 0.88
stem_length = 0.078
stem_segments = 16
stem_rings = 10

stem_ring_verts = []
for i in range(stem_rings):
    t = i / (stem_rings - 1)
    z = stem_base_z + t * stem_length
    
    # Natural curvature of woody stalk
    cx = 0.011 * (t ** 1.8)
    cy = -0.005 * (t ** 1.5)
    
    # Stem diameter taper & flared joint top
    r = 0.011 * (1.18 - 0.28 * t + 0.35 * (t ** 3.5))
    
    ring = []
    for j in range(stem_segments):
        angle = (j / stem_segments) * 2 * math.pi
        # Bark longitudinal ridges
        bark = 1.0 + 0.05 * math.cos(6 * angle) + 0.03 * math.sin(12 * angle)
        
        px = cx + r * bark * math.cos(angle)
        py = cy + r * bark * math.sin(angle)
        pz = z
        
        v = bm.verts.new((px, py, pz))
        ring.append(v)
    
    stem_ring_verts.append(ring)

# Connect stem cylinder faces
for i in range(stem_rings - 1):
    r1 = stem_ring_verts[i]
    r2 = stem_ring_verts[i+1]
    for j in range(stem_segments):
        jn = (j + 1) % stem_segments
        bm.faces.new([r1[j], r1[jn], r2[jn], r2[j]])

# Flat cut top end of stem
top_ring = stem_ring_verts[-1]
top_center = bm.verts.new((0.011, -0.005, stem_base_z + stem_length))
for j in range(stem_segments):
    jn = (j + 1) % stem_segments
    bm.faces.new([top_ring[j], top_ring[jn], top_center])

# 5 Star Sepals (Calyx Cap) wrapping around the top of the fruit
base_ring = stem_ring_verts[0]
for k in range(5):
    angle = k * (2 * math.pi / 5) + 0.2
    r_tip = 0.027
    tip_x = r_tip * math.cos(angle)
    tip_y = r_tip * math.sin(angle)
    tip_z = stem_base_z - 0.007
    
    sepal_tip = bm.verts.new((tip_x, tip_y, tip_z))
    
    stem_idx = int((angle / (2 * math.pi)) * stem_segments) % stem_segments
    v_stem1 = base_ring[stem_idx]
    v_stem2 = base_ring[(stem_idx + 1) % stem_segments]
    v_stem3 = base_ring[(stem_idx + 2) % stem_segments]
    
    bm.faces.new([sepal_tip, v_stem2, v_stem1])
    bm.faces.new([sepal_tip, v_stem3, v_stem2])

# Assign Vertex Colors for realistic shading gradient (Pale Yellow-Green to Dark Olive & Tan Stem)
color_layer = bm.loops.layers.color.new("Col")

for f in bm.faces:
    f.smooth = True
    for loop in f.loops:
        v = loop.vert
        pos = v.co
        
        if v in apex_verts:
            # Spine tips: Pale yellow-green with subtle color shift
            noise_c = 0.04 * math.sin(pos.x * 40.0 + pos.y * 30.0)
            r_col = 0.77 + noise_c
            g_col = 0.82 + noise_c
            b_col = 0.35
            loop[color_layer] = (r_col, g_col, b_col, 1.0)
            
        elif pos.z > stem_base_z - 0.008 and math.hypot(pos.x, pos.y) < 0.038:
            # Stem stalk and sepal cap
            if pos.z >= stem_base_z + stem_length - 0.002:
                # Freshly cut stem core (pale woody tan)
                loop[color_layer] = (0.64, 0.53, 0.37, 1.0)
            elif pos.z < stem_base_z + 0.002:
                # Sepals / calyx (dark woody green)
                loop[color_layer] = (0.26, 0.30, 0.13, 1.0)
            else:
                # Stem bark (tan-brown)
                loop[color_layer] = (0.43, 0.32, 0.19, 1.0)
                
        else:
            # Recesses and valleys between spine clusters: Dark olive-green
            loop[color_layer] = (0.16, 0.24, 0.07, 1.0)

# Finalize Mesh and Object
mesh = bpy.data.meshes.new("DurianMesh")
bm.to_mesh(mesh)
bm.free()

obj = bpy.data.objects.new("Durian", mesh)
bpy.context.collection.objects.link(obj)
bpy.context.view_layer.objects.active = obj
obj.select_set(True)

# Build Procedural Shader Material using Vertex Color Attribute
mat = bpy.data.materials.new(name="DurianMaterial")
mat.use_nodes = True
nodes = mat.node_tree.nodes
links = mat.node_tree.links

nodes.clear()

output_node = nodes.new(type='ShaderNodeOutputMaterial')
principled_node = nodes.new(type='ShaderNodeBsdfPrincipled')
attr_node = nodes.new(type='ShaderNodeAttribute')

attr_node.attribute_name = "Col"

output_node.location = (300, 0)
principled_node.location = (0, 0)
attr_node.location = (-300, 0)

links.new(attr_node.outputs['Color'], principled_node.inputs['Base Color'])
links.new(principled_node.outputs['BSDF'], output_node.inputs['Surface'])

if 'Roughness' in principled_node.inputs:
    principled_node.inputs['Roughness'].default_value = 0.65

obj.data.materials.append(mat)