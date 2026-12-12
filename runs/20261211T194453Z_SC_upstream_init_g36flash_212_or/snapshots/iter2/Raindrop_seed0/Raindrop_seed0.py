import bpy
import bmesh
import math

# Clear existing scene objects
bpy.ops.object.select_all(action='SELECT')
bpy.ops.object.delete()

# ---------------------------------------------------------
# 1. Create Hemispherical Raindrop Geometry
# ---------------------------------------------------------

mesh = bpy.data.meshes.new("RaindropDome")
raindrop_obj = bpy.data.objects.new("Raindrop", mesh)
bpy.context.collection.objects.link(raindrop_obj)

bm = bmesh.new()

radius = 1.0
segments = 64
rings = 32

# Create hemisphere vertices
# theta from 0 (top) to pi/2 (equator/base)
ring_verts = []

for i in range(rings + 1):
    u = i / rings
    theta = u * (math.pi / 2.0)
    z = radius * math.cos(theta)
    r = radius * math.sin(theta)
    
    if i == 0:
        # Top vertex
        v_top = bm.verts.new((0.0, 0.0, radius))
        ring_verts.append([v_top])
    else:
        current_ring = []
        for j in range(segments):
            phi = 2.0 * math.pi * j / segments
            x = r * math.cos(phi)
            y = r * math.sin(phi)
            v = bm.verts.new((x, y, z))
            current_ring.append(v)
        ring_verts.append(current_ring)

# Bottom center vertex for flat circular base at z = 0
v_bottom_center = bm.verts.new((0.0, 0.0, 0.0))

# Connect bottom face fan
equator_ring = ring_verts[rings]
for j in range(segments):
    j_next = (j + 1) % segments
    bm.faces.new([v_bottom_center, equator_ring[j_next], equator_ring[j]])

# Connect top cap
top_ring = ring_verts[1]
v_top = ring_verts[0][0]
for j in range(segments):
    j_next = (j + 1) % segments
    bm.faces.new([top_ring[j], top_ring[j_next], v_top])

# Connect side quads
for i in range(1, rings):
    r_curr = ring_verts[i]
    r_next = ring_verts[i + 1]
    for j in range(segments):
        j_next = (j + 1) % segments
        bm.faces.new([r_curr[j], r_curr[j_next], r_next[j_next], r_next[j]])

bm.to_mesh(mesh)
bm.free()

# Set smooth shading
for poly in mesh.polygons:
    poly.use_smooth = True

# Add Subdivision Surface modifier for ultra-smooth water dome
subsurf = raindrop_obj.modifiers.new(name="Subsurf", type='SUBSURF')
subsurf.render_levels = 2
subsurf.levels = 2

# ---------------------------------------------------------
# 2. Material: Translucent Blue-Gray Glassy Surface
# ---------------------------------------------------------

mat = bpy.data.materials.new(name="RaindropGlass")
mat.use_nodes = True
nodes = mat.node_tree.nodes
nodes.clear()

node_output = nodes.new(type='ShaderNodeOutputMaterial')
node_output.location = (300, 0)

bsdf = nodes.new(type='ShaderNodeBsdfPrincipled')
bsdf.location = (0, 0)

mat.node_tree.links.new(bsdf.outputs['BSDF'], node_output.inputs['Surface'])

def set_input(node, names, val):
    for name in names:
        if name in node.inputs:
            node.inputs[name].default_value = val
            return True
    return False

# Setup glass/water parameters
set_input(bsdf, ['Base Color'], (0.55, 0.68, 0.78, 1.0))
set_input(bsdf, ['Roughness'], 0.03)
set_input(bsdf, ['IOR'], 1.333)
set_input(bsdf, ['Transmission Weight', 'Transmission'], 0.88)
set_input(bsdf, ['Specular IOR Level', 'Specular'], 0.5)

raindrop_obj.data.materials.append(mat)

# ---------------------------------------------------------
# 3. Soft Studio Lighting Setup for Gentle Highlights
# ---------------------------------------------------------

# Main key light (soft area light above-front)
key_light = bpy.data.lights.new(name="KeyArea", type='AREA')
key_light.energy = 35.0
key_light.size = 1.2
key_obj = bpy.data.objects.new("KeyArea", key_light)
key_obj.location = (1.2, -2.0, 2.5)
key_obj.rotation_euler = (math.radians(40), math.radians(15), math.radians(20))
bpy.context.collection.objects.link(key_obj)

# Soft rim/fill light (top side highlight)
fill_light = bpy.data.lights.new(name="FillArea", type='AREA')
fill_light.energy = 15.0
fill_light.size = 1.5
fill_obj = bpy.data.objects.new("FillArea", fill_light)
fill_obj.location = (-1.8, -1.2, 2.0)
fill_obj.rotation_euler = (math.radians(35), math.radians(-30), math.radians(-30))
bpy.context.collection.objects.link(fill_obj)

# Subtle environment dark background tint for clean refraction
if bpy.context.scene.world:
    bpy.context.scene.world.use_nodes = True
    bg_node = bpy.context.scene.world.node_tree.nodes.get("Background")
    if bg_node:
        bg_node.inputs['Color'].default_value = (0.04, 0.05, 0.07, 1.0)
        bg_node.inputs['Strength'].default_value = 0.5