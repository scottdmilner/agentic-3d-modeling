import bpy
import bmesh
import math
from mathutils import Vector

# Clear existing objects from the scene
bpy.ops.object.select_all(action='SELECT')
bpy.ops.object.delete()

# ---------------------------------------------------------
# 1. Create Raindrop Geometry (Dome sitting on a flat circular base)
# ---------------------------------------------------------

mesh = bpy.data.meshes.new("RaindropMesh")
raindrop_obj = bpy.data.objects.new("Raindrop", mesh)
bpy.context.collection.objects.link(raindrop_obj)

bm = bmesh.new()

# Dimensions and resolution parameters
radius = 1.0
height = 0.95
radial_segments = 64
rings = 32

ring_verts = []

# Generate dome vertices using a plump profile curve
for r_idx in range(rings + 1):
    u = r_idx / rings
    theta = u * (math.pi / 2.0)
    
    # Plump dome shape formula for fluid surface tension look
    z = height * math.sin(theta)
    r = radius * (math.cos(theta) ** 0.85)
    
    if r_idx == rings:
        # Apex vertex at top
        v_top = bm.verts.new((0.0, 0.0, height))
        ring_verts.append([v_top])
    else:
        current_ring = []
        for s in range(radial_segments):
            phi = 2.0 * math.pi * s / radial_segments
            x = r * math.cos(phi)
            y = r * math.sin(phi)
            v = bm.verts.new((x, y, z))
            current_ring.append(v)
        ring_verts.append(current_ring)

# Bottom center vertex for flat base
v_bottom_center = bm.verts.new((0.0, 0.0, 0.0))

# Create bottom disc faces
bottom_ring = ring_verts[0]
for s in range(radial_segments):
    s_next = (s + 1) % radial_segments
    bm.faces.new([v_bottom_center, bottom_ring[s_next], bottom_ring[s]])

# Create dome quad faces
for r_idx in range(rings - 1):
    r_curr = ring_verts[r_idx]
    r_next = ring_verts[r_idx + 1]
    for s in range(radial_segments):
        s_next = (s + 1) % radial_segments
        v1 = r_curr[s]
        v2 = r_curr[s_next]
        v3 = r_next[s_next]
        v4 = r_next[s]
        bm.faces.new([v1, v2, v3, v4])

# Create top cap triangular faces
r_last = ring_verts[rings - 1]
v_top = ring_verts[rings][0]
for s in range(radial_segments):
    s_next = (s + 1) % radial_segments
    bm.faces.new([r_last[s], r_last[s_next], v_top])

bm.to_mesh(mesh)
bm.free()

# Set smooth shading
for poly in mesh.polygons:
    poly.use_smooth = True

# Add Subdivision Surface modifier for curvature
subsurf = raindrop_obj.modifiers.new(name="Subsurf", type='SUBSURF')
subsurf.render_levels = 2
subsurf.levels = 2

# ---------------------------------------------------------
# 2. Material: Translucent Blue-Gray Glassy Appearance
# ---------------------------------------------------------

mat = bpy.data.materials.new(name="RaindropGlassMaterial")
mat.use_nodes = True
nodes = mat.node_tree.nodes
nodes.clear()

node_output = nodes.new(type='ShaderNodeOutputMaterial')
node_output.location = (300, 0)

bsdf = nodes.new(type='ShaderNodeBsdfPrincipled')
bsdf.location = (0, 0)

mat.node_tree.links.new(bsdf.outputs['BSDF'], node_output.inputs['Surface'])

def set_bsdf_input(node, possible_names, val):
    for name in possible_names:
        if name in node.inputs:
            node.inputs[name].default_value = val
            return True
    return False

# Translucent blue-gray tint
set_bsdf_input(bsdf, ['Base Color'], (0.52, 0.68, 0.78, 1.0))
set_bsdf_input(bsdf, ['Roughness'], 0.02)
set_bsdf_input(bsdf, ['IOR'], 1.333)
set_bsdf_input(bsdf, ['Transmission Weight', 'Transmission'], 0.92)
set_bsdf_input(bsdf, ['Specular IOR Level', 'Specular'], 0.6)

raindrop_obj.data.materials.append(mat)

# ---------------------------------------------------------
# 3. Camera Setup (Slightly Elevated Front Perspective)
# ---------------------------------------------------------

cam_data = bpy.data.cameras.new("Camera")
cam_obj = bpy.data.objects.new("Camera", cam_data)
bpy.context.collection.objects.link(cam_obj)
bpy.context.scene.camera = cam_obj

cam_obj.location = (0.0, -3.2, 1.7)
target_point = Vector((0.0, 0.0, 0.45))
direction = target_point - cam_obj.location
cam_obj.rotation_euler = direction.to_track_quat('-Z', 'Y').to_euler()

# ---------------------------------------------------------
# 4. Lighting Setup (For Specular Highlights on Curved Dome)
# ---------------------------------------------------------

# Key Light (Creates primary upper specular highlight)
key_light_data = bpy.data.lights.new(name="KeyLight", type='POINT')
key_light_data.energy = 400.0
key_light_obj = bpy.data.objects.new("KeyLight", key_light_data)
key_light_obj.location = (1.5, -2.0, 3.0)
bpy.context.collection.objects.link(key_light_obj)

# Highlight Light (Sharp specular highlight on upper dome surface)
hl_light_data = bpy.data.lights.new(name="HighlightLight", type='POINT')
hl_light_data.energy = 250.0
hl_light_obj = bpy.data.objects.new("HighlightLight", hl_light_data)
hl_light_obj.location = (-0.8, -1.8, 2.5)
bpy.context.collection.objects.link(hl_light_obj)

# Fill/Rim Light (Enhances glassy translucency)
rim_light_data = bpy.data.lights.new(name="RimLight", type='POINT')
rim_light_data.energy = 150.0
rim_light_data.color = (0.7, 0.85, 1.0)
rim_light_obj = bpy.data.objects.new("RimLight", rim_light_data)
rim_light_obj.location = (0.0, 2.2, 1.5)
bpy.context.collection.objects.link(rim_light_obj)
