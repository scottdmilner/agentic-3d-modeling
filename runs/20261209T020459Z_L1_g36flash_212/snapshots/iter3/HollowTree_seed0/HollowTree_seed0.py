import math
import random
import bpy
import bmesh
import mathutils

# Set fixed seed for consistent organic structure
random.seed(101)

def clear_scene():
    """Remove default objects from scene."""
    if bpy.context.active_object and bpy.context.active_object.mode != 'OBJECT':
        bpy.ops.object.mode_set(mode='OBJECT')
    bpy.ops.object.select_all(action='SELECT')
    bpy.ops.object.delete(use_global=False)

clear_scene()

# Data structures for tree skeleton graph
verts = []
edges = []
radii = []

def add_node(pos, radius):
    idx = len(verts)
    verts.append(mathutils.Vector(pos))
    # Slight anisotropy in cross section for organic gnarled trunk/branches
    rx = max(0.003, radius * random.uniform(0.88, 1.12))
    ry = max(0.003, radius * random.uniform(0.85, 1.10))
    radii.append((rx, ry))
    return idx

def add_edge(idx1, idx2):
    edges.append((idx1, idx2))

# -------------------------------------------------------------------------
# 1. GENERATE TREE SKELETON
# -------------------------------------------------------------------------

# Base center at Z=0.15
base_center_idx = add_node((0, 0, 0.15), 0.55)

# Root System (Flared base widening at the ground)
num_roots = 8
for i in range(num_roots):
    angle = (i / num_roots) * 2 * math.pi + random.uniform(-0.15, 0.15)
    dir_x = math.cos(angle)
    dir_y = math.sin(angle)
    
    prev_idx = base_center_idx
    length = random.uniform(0.8, 1.4)
    steps = 4
    for s in range(1, steps + 1):
        t = s / steps
        r = 0.52 * (1.0 - t * 0.65)
        px = dir_x * (t * length) + random.uniform(-0.04, 0.04)
        py = dir_y * (t * length) + random.uniform(-0.04, 0.04)
        pz = max(0.0, 0.15 * (1.0 - t) - 0.02)
        curr_idx = add_node((px, py, pz), r)
        add_edge(prev_idx, curr_idx)
        prev_idx = curr_idx

# Gnarled Trunk (Extended vertical height for slender balance)
trunk_steps = 14
trunk_height = 4.8
prev_idx = base_center_idx
curr_pos = mathutils.Vector((0, 0, 0.15))

trunk_nodes = [base_center_idx]

for s in range(1, trunk_steps + 1):
    t = s / trunk_steps
    r = 0.52 * (1.0 - t * 0.62)  # Taper from flared base to upper trunk
    
    # Irregular gnarled bend along trunk
    dx = math.sin(t * math.pi * 2.2) * 0.16 + random.uniform(-0.04, 0.04)
    dy = math.cos(t * math.pi * 1.7) * 0.13 + random.uniform(-0.04, 0.04)
    dz = trunk_height / trunk_steps
    
    curr_pos = curr_pos + mathutils.Vector((dx, dy, dz))
    curr_idx = add_node(curr_pos, r)
    add_edge(prev_idx, curr_idx)
    prev_idx = curr_idx
    trunk_nodes.append(curr_idx)
    
    # Dead trunk stubs (broken off low branches)
    if s in (4, 7, 10):
        stub_dir = mathutils.Vector((
            random.uniform(-1.0, 1.0),
            random.uniform(-1.0, 1.0),
            random.uniform(-0.1, 0.3)
        )).normalized()
        stub_len = random.uniform(0.40, 0.70)
        s_idx1 = add_node(curr_pos + stub_dir * (stub_len * 0.5), r * 0.45)
        s_idx2 = add_node(curr_pos + stub_dir * stub_len, r * 0.22)
        add_edge(curr_idx, s_idx1)
        add_edge(s_idx1, s_idx2)

# Recursive Branching Network with fine outer twigs
def grow_branches(start_idx, start_pos, start_dir, length, radius, depth, max_depth):
    if depth >= max_depth or radius < 0.004:
        return
        
    num_sub_segments = random.randint(2, 3)
    seg_length = length / num_sub_segments
    
    curr_idx = start_idx
    curr_pos = mathutils.Vector(start_pos)
    curr_dir = mathutils.Vector(start_dir).normalized()
    
    for seg in range(num_sub_segments):
        # Crooked angular shifts characteristic of dead wood
        wobble = mathutils.Vector((
            random.uniform(-0.35, 0.35),
            random.uniform(-0.35, 0.35),
            random.uniform(-0.25, 0.25)
        ))
        curr_dir = (curr_dir + wobble * 0.38).normalized()
        
        curr_pos = curr_pos + curr_dir * seg_length
        # Tapering along segment length
        seg_r = radius * (1.0 - (seg + 1) / (num_sub_segments + 1) * 0.30)
        seg_r = max(0.003, seg_r)
        
        next_idx = add_node(curr_pos, seg_r)
        add_edge(curr_idx, next_idx)
        curr_idx = next_idx
        
    # KNOBBY JOINT: Swell the radius slightly at branching points/nodes
    radii[curr_idx] = (radii[curr_idx][0] * 1.35, radii[curr_idx][1] * 1.35)
    
    # Early termination for snapped/broken branches
    if depth >= 3 and random.random() < 0.18:
        return
        
    num_children = random.choice([2, 3]) if depth < 3 else random.choice([2, 3, 3])
    
    for c in range(num_children):
        angle_offset = (c / num_children) * 2 * math.pi + random.uniform(-0.5, 0.5)
        split_angle = random.uniform(0.40, 0.88)
        
        up_ref = mathutils.Vector((0, 0, 1)) if abs(curr_dir.z) < 0.88 else mathutils.Vector((1, 0, 0))
        perp1 = curr_dir.cross(up_ref).normalized()
        perp2 = curr_dir.cross(perp1).normalized()
        
        child_dir = (
            curr_dir * math.cos(split_angle) + 
            (perp1 * math.cos(angle_offset) + perp2 * math.sin(angle_offset)) * math.sin(split_angle)
        ).normalized()
        
        # Dead tree outward spreading angle adjustment
        if child_dir.z < -0.25:
            child_dir.z += 0.3
            child_dir = child_dir.normalized()
            
        child_len = length * random.uniform(0.60, 0.76)
        # Stronger radius reduction for slender outer twigs
        child_r = radius * random.uniform(0.45, 0.58)
        
        grow_branches(curr_idx, curr_pos, child_dir, child_len, child_r, depth + 1, max_depth)

# Upper scaffold limbs from upper trunk
top_pos = verts[trunk_nodes[-1]]
scaffold_dirs = [
    mathutils.Vector((0.75, 0.25, 0.65)).normalized(),
    mathutils.Vector((-0.65, 0.55, 0.55)).normalized(),
    mathutils.Vector((-0.45, -0.75, 0.60)).normalized(),
    mathutils.Vector((0.55, -0.65, 0.50)).normalized(),
    mathutils.Vector((0.10, 0.80, 0.70)).normalized(),
]

for d in scaffold_dirs:
    grow_branches(trunk_nodes[-1], top_pos, d, length=1.85, radius=0.17, depth=0, max_depth=5)

# Mid-trunk secondary limbs
grow_branches(
    trunk_nodes[-3], verts[trunk_nodes[-3]], 
    mathutils.Vector((0.80, -0.35, 0.40)).normalized(), 
    length=1.45, radius=0.14, depth=1, max_depth=5
)

grow_branches(
    trunk_nodes[-5], verts[trunk_nodes[-5]], 
    mathutils.Vector((-0.75, -0.45, 0.35)).normalized(), 
    length=1.35, radius=0.13, depth=1, max_depth=5
)

grow_branches(
    trunk_nodes[-8], verts[trunk_nodes[-8]], 
    mathutils.Vector((-0.40, 0.85, 0.30)).normalized(), 
    length=1.20, radius=0.12, depth=1, max_depth=5
)

# -------------------------------------------------------------------------
# 2. CREATE MESH AND APPLY SKIN & SUBSURF MODIFIERS
# -------------------------------------------------------------------------

skel_mesh = bpy.data.meshes.new("DeadTreeSkeletonMesh")
skel_obj = bpy.data.objects.new("DeadTreeSkeleton", skel_mesh)
bpy.context.scene.collection.objects.link(skel_obj)

skel_mesh.from_pydata(verts, edges, [])
skel_mesh.update()

bpy.context.view_layer.objects.active = skel_obj
skel_obj.select_set(True)

# Add Skin modifier
skin_mod = skel_obj.modifiers.new(name="Skin", type='SKIN')

# Apply radii to skin layer
skin_layer = skel_mesh.skin_vertices[0]
for i, r in enumerate(radii):
    skin_layer.data[i].radius = r

# Add Subdivision Surface modifier for smooth joint geometry
subsurf_mod = skel_obj.modifiers.new(name="Subsurf", type='SUBSURF')
subsurf_mod.levels = 2
subsurf_mod.render_levels = 2

# Bake modifiers into a new mesh object safely via evaluated depsgraph
depsgraph = bpy.context.evaluated_depsgraph_get()
eval_obj = skel_obj.evaluated_get(depsgraph)
final_mesh = bpy.data.meshes.new_from_object(eval_obj)

# Clean up skeleton generator object
bpy.data.objects.remove(skel_obj, do_unlink=True)
bpy.data.meshes.remove(skel_mesh, do_unlink=True)

# Instantiate final tree object
obj = bpy.data.objects.new("DeadTree", final_mesh)
bpy.context.scene.collection.objects.link(obj)
bpy.context.view_layer.objects.active = obj
obj.select_set(True)

# -------------------------------------------------------------------------
# 3. PROCEDURAL BARK DISPLACEMENT & DETAIL (BMESH)
# -------------------------------------------------------------------------

bm = bmesh.new()
bm.from_mesh(obj.data)
bm.verts.ensure_lookup_table()
bm.normal_update()

for v in bm.verts:
    pos = v.co
    norm = v.normal
    
    # Flatten absolute ground level base vertices
    if pos.z < 0.015:
        v.co.z = max(0.0, pos.z)
        continue
    
    # Scale displacement intensity by height to prevent distorting delicate outer twigs
    disp_factor = max(0.15, 1.0 - (pos.z / 6.0) * 0.75)
    
    # Procedural 3D noise for bark ridges and wood texture
    n1 = mathutils.noise.noise(pos * 2.8)
    n2 = mathutils.noise.noise(pos * 8.5)
    
    # Longitudinal bark furrows stretched along Z axis
    stretch_pos = mathutils.Vector((pos.x * 4.5, pos.y * 4.5, pos.z * 1.1))
    furrow = mathutils.noise.noise(stretch_pos)
    
    disp = (0.012 * n1 + 0.005 * n2 + 0.009 * furrow) * disp_factor
    
    # Extra gnarled displacement for main trunk base
    if pos.z < 4.8:
        gnarl = mathutils.noise.noise(pos * 1.6)
        disp += gnarl * 0.018 * max(0.0, 1.0 - pos.z / 4.8)
        
    v.co += norm * disp

# Set face smooth shading
for f in bm.faces:
    f.smooth = True

bm.to_mesh(obj.data)
bm.free()
obj.data.update()

# -------------------------------------------------------------------------
# 4. MATERIAL CREATION (BROWN-AND-RUSSET WOOD)
# -------------------------------------------------------------------------

mat = bpy.data.materials.new(name="DeadWoodMaterial")
mat.use_nodes = True
nodes = mat.node_tree.nodes
links = mat.node_tree.links

nodes.clear()

node_output = nodes.new(type='ShaderNodeOutputMaterial')
node_output.location = (400, 0)

node_bsdf = nodes.new(type='ShaderNodeBsdfPrincipled')
node_bsdf.location = (100, 0)
links.new(node_bsdf.outputs['BSDF'], node_output.inputs['Surface'])

if 'Roughness' in node_bsdf.inputs:
    node_bsdf.inputs['Roughness'].default_value = 0.92

# Coordinates & Mapping
node_tex_coord = nodes.new(type='ShaderNodeTexCoord')
node_tex_coord.location = (-800, 0)

node_mapping = nodes.new(type='ShaderNodeMapping')
node_mapping.location = (-600, 0)
node_mapping.inputs['Scale'].default_value = (1.0, 1.0, 0.35)
links.new(node_tex_coord.outputs['Object'], node_mapping.inputs['Vector'])

# Noise Texture for Wood Color Variation
node_noise = nodes.new(type='ShaderNodeTexNoise')
node_noise.location = (-400, 100)
node_noise.inputs['Scale'].default_value = 3.5
node_noise.inputs['Detail'].default_value = 6.0
links.new(node_mapping.outputs['Vector'], node_noise.inputs['Vector'])

# Color Ramp: Deep Brown -> Russet -> Weathered Grey-Brown
node_ramp = nodes.new(type='ShaderNodeValToRGB')
node_ramp.location = (-150, 100)
elements = node_ramp.color_ramp.elements

elements[0].position = 0.12
elements[0].color = (0.16, 0.10, 0.06, 1.0)  # Dark umber brown

elements[1].position = 0.48
elements[1].color = (0.43, 0.19, 0.09, 1.0)  # Russet / reddish brown

el3 = node_ramp.color_ramp.elements.new(0.82)
el3.color = (0.36, 0.31, 0.26, 1.0)  # Weathered dry grey-brown

links.new(node_noise.outputs['Factor'], node_ramp.inputs['Factor'])
links.new(node_ramp.outputs['Color'], node_bsdf.inputs['Base Color'])

# Fine Bark Bump Normal
node_bump_noise = nodes.new(type='ShaderNodeTexNoise')
node_bump_noise.location = (-400, -200)
node_bump_noise.inputs['Scale'].default_value = 22.0
node_bump_noise.inputs['Detail'].default_value = 4.0
links.new(node_tex_coord.outputs['Object'], node_bump_noise.inputs['Vector'])

node_bump = nodes.new(type='ShaderNodeBump')
node_bump.location = (-150, -200)
node_bump.inputs['Strength'].default_value = 0.35
node_bump.inputs['Distance'].default_value = 0.04
links.new(node_bump_noise.outputs['Factor'], node_bump.inputs['Height'])
links.new(node_bump.outputs['Normal'], node_bsdf.inputs['Normal'])

# Assign Material to Tree Object
if obj.data.materials:
    obj.data.materials[0] = mat
else:
    obj.data.materials.append(mat)

# Ensure tree is situated cleanly at origin
obj.location = (0, 0, 0)
