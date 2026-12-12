import math
import random
import bpy
import bmesh

# Clear existing objects and data to avoid context errors
for obj in list(bpy.data.objects):
    bpy.data.objects.remove(obj, do_unlink=True)
for mesh in list(bpy.data.meshes):
    bpy.data.meshes.remove(mesh)
for mat in list(bpy.data.materials):
    bpy.data.materials.remove(mat)

# Create initial base Icosphere for uniform geometric face density
bpy.ops.mesh.primitive_icosphere_add(subdivisions=4, radius=1.0)
obj = bpy.context.active_object
mesh = obj.data
mesh.name = "DurianMesh"
obj.name = "Durian"

bm = bmesh.new()
bm.from_mesh(mesh)

# Durian base dimensions (meters)
radius_x = 0.105
radius_y = 0.098
height_z = 0.138

# Deform icosphere into 5-lobed organic durian ellipsoid
for v in bm.verts:
    vec = v.co.normalized()
    phi = math.atan2(vec.y, vec.x)
    z_norm = vec.z
    
    # 5 natural carpel lobes around azimuth
    lobe = 1.0 + 0.065 * math.cos(5 * phi) + 0.02 * math.sin(10 * phi)
    
    # Tapered vertical profile
    rad_factor = math.sqrt(max(0.001, 1.0 - (z_norm * 0.95) ** 2)) * (1.0 - 0.06 * z_norm)
    
    v.co.x = vec.x * radius_x * lobe * rad_factor
    v.co.y = vec.y * radius_y * lobe * rad_factor
    v.co.z = vec.z * height_z

bm.normal_update()

# Poke faces to generate central apex vertices for sharp pyramidal spines
poke_res = bmesh.ops.poke(bm, faces=list(bm.faces))
apex_set = set(poke_res['verts'])

# Extrude poked apex vertices outward to form dense pyramidal spines
for v in bm.verts:
    if v in apex_set:
        norm = v.normal.copy()
        if norm.length < 1e-4:
            norm = v.co.normalized()
        else:
            norm.normalize()
            
        z_rel = v.co.z / height_z
        pole_factor = math.sqrt(max(0.2, 1.0 - (z_rel * 0.95) ** 2))
        noise = 0.85 + 0.30 * (math.sin(v.co.x * 65.0 + v.co.y * 75.0 + v.co.z * 85.0) * 0.5 + 0.5)
        
        spine_len = 0.024 * pole_factor * noise
        v.co += norm * spine_len
    else:
        norm = v.normal.copy()
        if norm.length > 1e-4:
            v.co -= norm.normalized() * 0.002

# Generate Stem and Sepals (Calyx)
stem_base_z = height_z * 0.88
stem_height = 0.075
stem_rings = 14
stem_segments = 16

stem_ring_verts = []
for i in range(stem_rings):
    t = i / (stem_rings - 1)
    z = stem_base_z + t * stem_height
    
    # Organic S-curve bending for woody stalk
    cx = 0.010 * (t ** 1.6)
    cy = -0.005 * (t ** 1.4)
    
    # Stem radius with flared base and cut top
    r = 0.012 * (1.25 - 0.35 * t + 0.45 * (t ** 3.0))
    
    ring = []
    for j in range(stem_segments):
        ang = j * (2 * math.pi / stem_segments)
        # Longitudinal bark ridges
        ridge = 1.0 + 0.04 * math.cos(6 * ang)
        px = cx + r * ridge * math.cos(ang)
        py = cy + r * ridge * math.sin(ang)
        pz = z
        ring.append(bm.verts.new((px, py, pz)))
    stem_ring_verts.append(ring)

stem_faces = []
for i in range(stem_rings - 1):
    r1 = stem_ring_verts[i]
    r2 = stem_ring_verts[i + 1]
    for j in range(stem_segments):
        jn = (j + 1) % stem_segments
        stem_faces.append(bm.faces.new([r1[j], r1[jn], r2[jn], r2[j]]))

# Flat top cut surface of stem
top_ring = stem_ring_verts[-1]
top_center = bm.verts.new((top_ring[0].co.x * 0.5, top_ring[0].co.y * 0.5, stem_base_z + stem_height))
top_cut_faces = []
for j in range(stem_segments):
    jn = (j + 1) % stem_segments
    top_cut_faces.append(bm.faces.new([top_ring[j], top_ring[jn], top_center]))

# 5 Star Sepals (Calyx Cap) wrapping around stem base
base_ring = stem_ring_verts[0]
calyx_faces = []
for k in range(5):
    ang = k * (2 * math.pi / 5) + 0.15
    r_tip = 0.032
    tip_x = r_tip * math.cos(ang)
    tip_y = r_tip * math.sin(ang)
    tip_z = stem_base_z - 0.012
    
    tip_v = bm.verts.new((tip_x, tip_y, tip_z))
    idx = int((k / 5.0) * stem_segments) % stem_segments
    v0 = base_ring[idx]
    v1 = base_ring[(idx + 1) % stem_segments]
    v2 = base_ring[(idx + 2) % stem_segments]
    
    calyx_faces.append(bm.faces.new([tip_v, v1, v0]))
    calyx_faces.append(bm.faces.new([tip_v, v2, v1]))

# Assign Vertex Colors (Pale Yellow-Green tips, Dark Olive recesses, Tan-Brown stem)
color_layer = bm.loops.layers.color.get("Col") or bm.loops.layers.color.new("Col")

top_cut_set = set(top_cut_faces)
stem_set = set(stem_faces)
calyx_set = set(calyx_faces)

for f in bm.faces:
    f.smooth = True
    if f in top_cut_set:
        for loop in f.loops:
            loop[color_layer] = (0.72, 0.60, 0.42, 1.0)
    elif f in stem_set:
        for loop in f.loops:
            loop[color_layer] = (0.38, 0.27, 0.15, 1.0)
    elif f in calyx_set:
        for loop in f.loops:
            loop[color_layer] = (0.24, 0.28, 0.10, 1.0)
    else:
        for loop in f.loops:
            v = loop.vert
            if v in apex_set:
                px, py, pz = v.co.x, v.co.y, v.co.z
                ns = 0.04 * math.sin(px * 40.0 + py * 40.0 + pz * 40.0)
                loop[color_layer] = (0.74 + ns, 0.78 + ns, 0.26, 1.0)
            else:
                loop[color_layer] = (0.16, 0.24, 0.06, 1.0)

# Write back BMesh to object mesh
bm.to_mesh(mesh)
bm.free()

# Material setup with vertex color attributes
mat = bpy.data.materials.new(name="DurianMaterial")
mat.use_nodes = True
nodes = mat.node_tree.nodes
links = mat.node_tree.links
nodes.clear()

output_node = nodes.new(type='ShaderNodeOutputMaterial')
principled = nodes.new(type='ShaderNodeBsdfPrincipled')
attr_node = nodes.new(type='ShaderNodeAttribute')
attr_node.attribute_name = "Col"

output_node.location = (300, 0)
principled.location = (0, 0)
attr_node.location = (-300, 0)

links.new(attr_node.outputs['Color'], principled.inputs['Base Color'])
links.new(principled.outputs['BSDF'], output_node.inputs['Surface'])

if 'Roughness' in principled.inputs:
    principled.inputs['Roughness'].default_value = 0.70

obj.data.materials.append(mat)
bpy.context.view_layer.objects.active = obj
obj.select_set(True)
