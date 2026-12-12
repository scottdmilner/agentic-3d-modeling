import bpy
import bmesh
import math
import random
from mathutils import Vector, noise

# 1. Clear existing scene
if bpy.context.object and bpy.context.object.mode != 'OBJECT':
    bpy.ops.object.mode_set(mode='OBJECT')

bpy.ops.object.select_all(action='SELECT')
bpy.ops.object.delete(confirm=False)

random.seed(2024)

# 2. Setup Procedural Materials
# Bark Material
bark_mat = bpy.data.materials.new(name="Bark_TanBrown")
bark_mat.use_nodes = True
nodes_bark = bark_mat.node_tree.nodes
links_bark = bark_mat.node_tree.links
nodes_bark.clear()

node_output_b = nodes_bark.new('ShaderNodeOutputMaterial')
bsdf_bark = nodes_bark.new('ShaderNodeBsdfPrincipled')
bsdf_bark.inputs['Roughness'].default_value = 0.95

tex_coord_b = nodes_bark.new('ShaderNodeTexCoord')
mapping_b = nodes_bark.new('ShaderNodeMapping')
mapping_b.inputs['Scale'].default_value = (1.0, 1.0, 4.0)  # Stretch vertically for bark

tex_noise_b = nodes_bark.new('ShaderNodeTexNoise')
tex_noise_b.inputs['Scale'].default_value = 12.0
tex_noise_b.inputs['Detail'].default_value = 12.0
tex_noise_b.inputs['Roughness'].default_value = 0.8

color_ramp_b = nodes_bark.new('ShaderNodeValToRGB')
color_ramp_b.color_ramp.elements[0].position = 0.2
color_ramp_b.color_ramp.elements[0].color = (0.22, 0.14, 0.07, 1.0)  # Deep bark crack brown
color_ramp_b.color_ramp.elements[1].position = 0.8
color_ramp_b.color_ramp.elements[1].color = (0.52, 0.38, 0.24, 1.0)  # Sandy tan-brown

bump_b = nodes_bark.new('ShaderNodeBump')
bump_b.inputs['Strength'].default_value = 0.85
bump_b.inputs['Distance'].default_value = 0.08

links_bark.new(tex_coord_b.outputs['Object'], mapping_b.inputs['Vector'])
links_bark.new(mapping_b.outputs['Vector'], tex_noise_b.inputs['Vector'])
links_bark.new(tex_noise_b.outputs['Factor'], color_ramp_b.inputs['Fac'])
links_bark.new(color_ramp_b.outputs['Color'], bsdf_bark.inputs['Base Color'])
links_bark.new(tex_noise_b.outputs['Factor'], bump_b.inputs['Height'])
links_bark.new(bump_b.outputs['Normal'], bsdf_bark.inputs['Normal'])
links_bark.new(bsdf_bark.outputs['BSDF'], node_output_b.inputs['Surface'])


# Cream Wood Material
wood_mat = bpy.data.materials.new(name="Wood_CreamSplinters")
wood_mat.use_nodes = True
nodes_wood = wood_mat.node_tree.nodes
links_wood = wood_mat.node_tree.links
nodes_wood.clear()

node_output_w = nodes_wood.new('ShaderNodeOutputMaterial')
bsdf_wood = nodes_wood.new('ShaderNodeBsdfPrincipled')
bsdf_wood.inputs['Base Color'].default_value = (0.92, 0.85, 0.70, 1.0)  # Pale cream wood
bsdf_wood.inputs['Roughness'].default_value = 0.65

tex_coord_w = nodes_wood.new('ShaderNodeTexCoord')
mapping_w = nodes_wood.new('ShaderNodeMapping')
mapping_w.inputs['Scale'].default_value = (0.5, 0.5, 8.0)  # Fine grain along fiber length

tex_noise_w = nodes_wood.new('ShaderNodeTexNoise')
tex_noise_w.inputs['Scale'].default_value = 20.0
tex_noise_w.inputs['Detail'].default_value = 8.0

bump_w = nodes_wood.new('ShaderNodeBump')
bump_w.inputs['Strength'].default_value = 0.3
bump_w.inputs['Distance'].default_value = 0.02

links_wood.new(tex_coord_w.outputs['Object'], mapping_w.inputs['Vector'])
links_wood.new(mapping_w.outputs['Vector'], tex_noise_w.inputs['Vector'])
links_wood.new(tex_noise_w.outputs['Factor'], bump_w.inputs['Height'])
links_wood.new(bump_w.outputs['Normal'], bsdf_wood.inputs['Normal'])
links_wood.new(bsdf_wood.outputs['BSDF'], node_output_w.inputs['Surface'])


# 3. Create Trunk Base Geometry
bm = bmesh.new()

rings = 40
sectors = 64
trunk_height = 1.0
base_radius = 0.85

def get_radius(angle, z):
    # Root flare near ground (z=0)
    flare = math.exp(-z * 4.0) * (0.25 * math.cos(3 * angle)**2 + 0.15 * math.sin(5 * angle)**2)
    # Bark ridges (vertical deep furrows)
    ridges = 0.05 * math.sin(16 * angle) + 0.025 * math.cos(32 * angle)
    # Rough noise displacement
    n = noise.noise(Vector((math.cos(angle)*2.5, math.sin(angle)*2.5, z*3.0))) * 0.06
    return base_radius + flare + ridges + n

def get_break_z(angle):
    # Irregular jagged top boundary
    return trunk_height + 0.25 * math.sin(2 * angle + 0.4) + 0.15 * math.cos(5 * angle) + 0.08 * math.sin(11 * angle)

# Generate grid of vertices for the trunk shell
grid = []
for r_idx in range(rings + 1):
    z_factor = r_idx / rings
    ring_verts = []
    for s_idx in range(sectors):
        angle = (s_idx / sectors) * 2.0 * math.pi
        z_top = get_break_z(angle)
        z = z_factor * z_top
        rad = get_radius(angle, z)
        
        x = rad * math.cos(angle)
        y = rad * math.sin(angle)
        v = bm.verts.new((x, y, z))
        ring_verts.append(v)
    grid.append(ring_verts)

# Build bark faces (outer wall)
for r_idx in range(rings):
    for s_idx in range(sectors):
        s_next = (s_idx + 1) % sectors
        v1 = grid[r_idx][s_idx]
        v2 = grid[r_idx][s_next]
        v3 = grid[r_idx + 1][s_next]
        v4 = grid[r_idx + 1][s_idx]
        f = bm.faces.new([v1, v2, v3, v4])
        f.material_index = 0  # Bark

# Bottom Cap
bottom_center = bm.verts.new((0, 0, 0))
for s_idx in range(sectors):
    s_next = (s_idx + 1) % sectors
    f = bm.faces.new([bottom_center, grid[0][s_next], grid[0][s_idx]])
    f.material_index = 0

# Jagged Inner Wood Floor
top_ring = grid[rings]
center_top_z = sum(v.co.z for v in top_ring) / sectors - 0.25
inner_center = bm.verts.new((0, 0, center_top_z))

for s_idx in range(sectors):
    s_next = (s_idx + 1) % sectors
    f = bm.faces.new([inner_center, top_ring[s_idx], top_ring[s_next]])
    f.material_index = 1  # Wood material inside break

# 4. Generate Splinters & Torn Wood Fiber Geometry
def add_flat_splinter(bm, base_pos, height, width, thickness, dir_vec, mat_idx=1):
    """Generates blade/ribbon-like flat jagged wooden splinters."""
    num_steps = 4
    up_vec = dir_vec.normalized()
    
    # Calculate orth vectors for width and thickness
    ref = Vector((0, 0, 1)) if abs(up_vec.z) < 0.9 else Vector((1, 0, 0))
    w_vec = up_vec.cross(ref).normalized()
    t_vec = up_vec.cross(w_vec).normalized()
    
    prev_verts = []
    
    for i in range(num_steps + 1):
        t = i / num_steps
        curr_z = height * t
        
        # Taper width slightly towards tip, thickness rapidly to sharp edge
        w_factor = (1.0 - 0.7 * t) + random.uniform(-0.1, 0.1)
        t_factor = (1.0 - t ** 0.5)
        
        # Add random jitter for torn fiber look
        jitter = Vector((random.uniform(-0.02, 0.02), random.uniform(-0.02, 0.02), 0.0))
        center = base_pos + up_vec * curr_z + jitter
        
        w_curr = max(0.002, width * 0.5 * w_factor)
        t_curr = max(0.001, thickness * 0.5 * t_factor)
        
        p0 = center - w_vec * w_curr - t_vec * t_curr
        p1 = center + w_vec * w_curr - t_vec * t_curr
        p2 = center + w_vec * w_curr + t_vec * t_curr
        p3 = center - w_vec * w_curr + t_vec * t_curr
        
        curr_verts = [bm.verts.new(p) for p in (p0, p1, p2, p3)]
        
        if prev_verts:
            for j in range(4):
                f = bm.faces.new([prev_verts[j], prev_verts[(j + 1) % 4], curr_verts[(j + 1) % 4], curr_verts[j]])
                f.material_index = mat_idx
        
        prev_verts = curr_verts
        
    try:
        f_top = bm.faces.new(prev_verts)
        f_top.material_index = mat_idx
    except:
        pass

# Outer Rim Large Splinters (Main explosive outline)
for s_idx in range(sectors):
    if random.random() < 0.7:  # High density around rim
        v = top_ring[s_idx]
        angle = math.atan2(v.co.y, v.co.x)
        
        # Heights vary dramatically
        h = random.uniform(0.4, 1.3)
        w = random.uniform(0.06, 0.14)
        th = random.uniform(0.015, 0.035)
        
        # Slight outward tilt
        tilt_out = random.uniform(0.05, 0.25)
        tilt_tangent = random.uniform(-0.15, 0.15)
        
        dir_x = math.cos(angle) * (1.0 + tilt_out)
        dir_y = math.sin(angle) * (1.0 + tilt_out)
        dir_z = 1.0
        
        dir_vec = Vector((dir_x + tilt_tangent * math.sin(angle), dir_y - tilt_tangent * math.cos(angle), dir_z))
        
        add_flat_splinter(bm, v.co - Vector((0,0,0.05)), h, w, th, dir_vec)

# Interior Mid-sized Splinters & Fibers
for _ in range(90):
    rad_ratio = math.sqrt(random.uniform(0.05, 0.85))
    angle = random.uniform(0, 2 * math.pi)
    
    r_trunk = get_radius(angle, trunk_height)
    r = r_trunk * rad_ratio
    
    x = r * math.cos(angle)
    y = r * math.sin(angle)
    z_base = center_top_z + (get_break_z(angle) - center_top_z) * (rad_ratio ** 1.5)
    
    h = random.uniform(0.25, 0.9) * (0.5 + 0.5 * rad_ratio)
    w = random.uniform(0.03, 0.09)
    th = random.uniform(0.01, 0.025)
    
    dir_vec = Vector((random.uniform(-0.15, 0.15), random.uniform(-0.15, 0.15), 1.0))
    
    add_flat_splinter(bm, Vector((x, y, z_base - 0.03)), h, w, th, dir_vec)

# Core Fine Fibers
for _ in range(120):
    r_ratio = random.uniform(0.0, 0.5)
    angle = random.uniform(0, 2 * math.pi)
    r = base_radius * 0.7 * r_ratio
    
    x = r * math.cos(angle)
    y = r * math.sin(angle)
    z_base = center_top_z + random.uniform(0.0, 0.15)
    
    h = random.uniform(0.15, 0.5)
    w = random.uniform(0.015, 0.04)
    th = random.uniform(0.005, 0.015)
    
    dir_vec = Vector((random.uniform(-0.1, 0.1), random.uniform(-0.1, 0.1), 1.0))
    
    add_flat_splinter(bm, Vector((x, y, z_base)), h, w, th, dir_vec)

# 5. Build Final Object
stump_mesh = bpy.data.meshes.new("TruncatedStumpMesh")
bm.to_mesh(stump_mesh)
bm.free()

stump_object = bpy.data.objects.new("Truncated_Stump", stump_mesh)
bpy.context.collection.objects.link(stump_object)

stump_object.data.materials.append(bark_mat)
stump_object.data.materials.append(wood_mat)

bpy.context.view_layer.objects.active = stump_object
stump_object.select_set(True)

# Set smooth shading selectively
for poly in stump_mesh.polygons:
    poly.use_smooth = (poly.material_index == 0)

stump_mesh.update()