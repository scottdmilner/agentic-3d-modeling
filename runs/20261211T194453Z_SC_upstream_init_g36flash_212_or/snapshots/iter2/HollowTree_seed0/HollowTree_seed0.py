import math
import random
import bpy
import bmesh
import mathutils

random.seed(2024)

def clear_scene():
    if bpy.context.active_object and bpy.context.active_object.mode != 'OBJECT':
        bpy.ops.object.mode_set(mode='OBJECT')
    bpy.ops.object.select_all(action='SELECT')
    bpy.ops.object.delete(use_global=False)

clear_scene()

verts = []
edges = []
radii = []

def add_node(pos, radius_x, radius_y=None):
    if radius_y is None:
        radius_y = radius_x
    idx = len(verts)
    verts.append(mathutils.Vector(pos))
    radii.append((max(0.002, radius_x), max(0.002, radius_y)))
    return idx

def add_edge(i1, i2):
    edges.append((i1, i2))

# 1. ROOT BASE & FLARE
base_center = add_node((0, 0, 0.05), 0.42, 0.42)

num_roots = 8
for i in range(num_roots):
    angle = (i / num_roots) * 2 * math.pi + random.uniform(-0.15, 0.15)
    dx, dy = math.cos(angle), math.sin(angle)
    length = random.uniform(0.6, 1.0)
    
    prev_idx = base_center
    steps = 4
    for s in range(1, steps + 1):
        t = s / steps
        r = 0.38 * (1.0 - t * 0.85)
        px = dx * (t * length) + random.uniform(-0.03, 0.03)
        py = dy * (t * length) + random.uniform(-0.03, 0.03)
        pz = max(0.0, 0.05 * (1.0 - t))
        curr_idx = add_node((px, py, pz), r * random.uniform(1.0, 1.3), r * 0.7)
        add_edge(prev_idx, curr_idx)
        prev_idx = curr_idx

# 2. MAIN TRUNK
trunk_steps = 10
trunk_height = 3.2
curr_pos = mathutils.Vector((0, 0, 0.05))
prev_idx = base_center

trunk_nodes = [base_center]

for s in range(1, trunk_steps + 1):
    t = s / trunk_steps
    r = 0.38 * (1.0 - t * 0.55)
    
    # Angular, gnarled shifts
    dx = math.sin(t * math.pi * 2.5) * 0.12 + random.uniform(-0.04, 0.04)
    dy = math.cos(t * math.pi * 1.8) * 0.10 + random.uniform(-0.04, 0.04)
    dz = trunk_height / trunk_steps
    
    curr_pos = curr_pos + mathutils.Vector((dx, dy, dz))
    curr_idx = add_node(curr_pos, r * random.uniform(0.9, 1.1), r * random.uniform(0.85, 1.15))
    add_edge(prev_idx, curr_idx)
    prev_idx = curr_idx
    trunk_nodes.append(curr_idx)

# Dead broken stubs on trunk
for stub_height_idx in [3, 6]:
    st_pos = verts[trunk_nodes[stub_height_idx]]
    st_dir = mathutils.Vector((random.uniform(-1, 1), random.uniform(-1, 1), random.uniform(-0.2, 0.3))).normalized()
    s1 = add_node(st_pos + st_dir * 0.25, 0.12, 0.10)
    s2 = add_node(st_pos + st_dir * 0.45, 0.05, 0.04)
    add_edge(trunk_nodes[stub_height_idx], s1)
    add_edge(s1, s2)

# 3. BRANCHING NETWORK
def grow_tree(parent_idx, start_pos, direction, length, radius, depth, max_depth):
    if depth >= max_depth or radius < 0.003:
        return

    # Knobby swollen joint at branching origin
    radii[parent_idx] = (radii[parent_idx][0] * 1.25, radii[parent_idx][1] * 1.25)

    num_segs = random.randint(2, 3)
    seg_len = length / num_segs
    curr_idx = parent_idx
    curr_pos = mathutils.Vector(start_pos)
    curr_dir = mathutils.Vector(direction).normalized()

    for seg in range(num_segs):
        wobble = mathutils.Vector((
            random.uniform(-0.3, 0.3),
            random.uniform(-0.3, 0.3),
            random.uniform(-0.2, 0.2)
        ))
        curr_dir = (curr_dir + wobble * 0.35).normalized()
        curr_pos += curr_dir * seg_len
        
        # Tapering radius along branch length
        seg_t = (seg + 1) / num_segs
        seg_r = radius * (1.0 - seg_t * 0.3)
        
        next_idx = add_node(curr_pos, seg_r, seg_r * random.uniform(0.8, 1.1))
        add_edge(curr_idx, next_idx)
        curr_idx = next_idx

    if depth >= 2 and random.random() < 0.25:
        # Snapped dead branch end
        return

    num_children = random.choice([2, 3]) if depth < 2 else random.choice([1, 2, 2])
    for c in range(num_children):
        angle_off = (c / num_children) * 2 * math.pi + random.uniform(-0.5, 0.5)
        split_angle = random.uniform(0.4, 0.85)

        ref_up = mathutils.Vector((0, 0, 1)) if abs(curr_dir.z) < 0.85 else mathutils.Vector((1, 0, 0))
        p1 = curr_dir.cross(ref_up).normalized()
        p2 = curr_dir.cross(p1).normalized()

        child_dir = (
            curr_dir * math.cos(split_angle) +
            (p1 * math.cos(angle_off) + p2 * math.sin(angle_off)) * math.sin(split_angle)
        ).normalized()

        if child_dir.z < -0.15:
            child_dir.z += 0.25
            child_dir = child_dir.normalized()

        child_len = length * random.uniform(0.65, 0.82)
        child_r = radius * random.uniform(0.52, 0.68)

        grow_tree(curr_idx, curr_pos, child_dir, child_len, child_r, depth + 1, max_depth)

# Primary scaffold boughs
scaffold_configs = [
    (mathutils.Vector((0.8, 0.2, 0.55)), 1.6, 0.16),
    (mathutils.Vector((-0.7, 0.6, 0.5)), 1.5, 0.15),
    (mathutils.Vector((-0.5, -0.8, 0.45)), 1.5, 0.15),
    (mathutils.Vector((0.6, -0.6, 0.6)), 1.4, 0.14),
    (mathutils.Vector((0.1, 0.8, 0.7)), 1.3, 0.13),
]

top_node = trunk_nodes[-1]
top_pos = verts[top_node]
for vec, l, r in scaffold_configs:
    grow_tree(top_node, top_pos, vec.normalized(), length=l, radius=r, depth=0, max_depth=4)

# Mid-trunk boughs
grow_tree(trunk_nodes[-3], verts[trunk_nodes[-3]], mathutils.Vector((0.75, -0.4, 0.35)).normalized(), 1.2, 0.12, 1, 4)
grow_tree(trunk_nodes[-5], verts[trunk_nodes[-5]], mathutils.Vector((-0.8, -0.3, 0.25)).normalized(), 1.1, 0.11, 1, 4)

# 4. BUILD MESH & MODIFIERS
skel_mesh = bpy.data.meshes.new("TreeSkel")
skel_obj = bpy.data.objects.new("TreeSkelObj", skel_mesh)
bpy.context.scene.collection.objects.link(skel_obj)

skel_mesh.from_pydata(verts, edges, [])
skel_mesh.update()

bpy.context.view_layer.objects.active = skel_obj
skel_obj.select_set(True)

skin_mod = skel_obj.modifiers.new(name="Skin", type='SKIN')
skin_layer = skel_mesh.skin_vertices[0]
for i, r in enumerate(radii):
    skin_layer.data[i].radius = r

sub_mod = skel_obj.modifiers.new(name="Subsurf", type='SUBSURF')
sub_mod.levels = 2
sub_mod.render_levels = 2

# Evaluate mesh
depsgraph = bpy.context.evaluated_depsgraph_get()
eval_obj = skel_obj.evaluated_get(depsgraph)
final_mesh = bpy.data.meshes.new_from_object(eval_obj)

bpy.data.objects.remove(skel_obj, do_unlink=True)
bpy.data.meshes.remove(skel_mesh, do_unlink=True)

tree_obj = bpy.data.objects.new("DeadTree", final_mesh)
bpy.context.scene.collection.objects.link(tree_obj)
bpy.context.view_layer.objects.active = tree_obj
tree_obj.select_set(True)

# 5. BARK GEOMETRY DISPLACEMENT
bm = bmesh.new()
bm.from_mesh(tree_obj.data)
bm.verts.ensure_lookup_table()
bm.normal_update()

for v in bm.verts:
    p = v.co
    n = v.normal
    
    # Keep absolute base grounded
    if p.z < 0.02:
        v.co.z = max(0.0, p.z)
        continue

    # Vertical bark furrows (stretched noise along Z)
    stretch_p = mathutils.Vector((p.x * 6.0, p.y * 6.0, p.z * 0.8))
    furrow = mathutils.noise.noise(stretch_p)
    
    # Medium and fine surface roughness
    n_med = mathutils.noise.noise(p * 4.5)
    n_fine = mathutils.noise.noise(p * 14.0)
    
    disp = (furrow * 0.018) + (n_med * 0.01) + (n_fine * 0.005)
    
    # Extra knobby trunk bulging
    if p.z < 3.2:
        gnarl = mathutils.noise.noise(p * 2.0)
        disp += gnarl * 0.015

    v.co += n * disp

for f in bm.faces:
    f.smooth = True

bm.to_mesh(tree_obj.data)
bm.free()
tree_obj.data.update()

# 6. PROCEDURAL MATERIAL
mat = bpy.data.materials.new(name="DeadWood")
mat.use_nodes = True
nodes = mat.node_tree.nodes
links = mat.node_tree.links
nodes.clear()

out_node = nodes.new('ShaderNodeOutputMaterial')
bsdf = nodes.new('ShaderNodeBsdfPrincipled')
links.new(bsdf.outputs['BSDF'], out_node.inputs['Surface'])

bsdf.inputs['Roughness'].default_value = 0.95

# Coordinate & Mapping
tex_coord = nodes.new('ShaderNodeTexCoord')
mapping = nodes.new('ShaderNodeMapping')
mapping.inputs['Scale'].default_value = (1.5, 1.5, 0.2)
links.new(tex_coord.outputs['Object'], mapping.inputs['Vector'])

# Color Noise
noise_color = nodes.new('ShaderNodeTexNoise')
noise_color.inputs['Scale'].default_value = 4.0
noise_color.inputs['Detail'].default_value = 8.0
links.new(mapping.outputs['Vector'], noise_color.inputs['Vector'])

ramp = nodes.new('ShaderNodeValToRGB')
els = ramp.color_ramp.elements
els[0].position = 0.15
els[0].color = (0.13, 0.08, 0.04, 1.0) # Dark umber

els[1].position = 0.50
els[1].color = (0.38, 0.16, 0.06, 1.0) # Russet brown

el3 = ramp.color_ramp.elements.new(0.80)
el3.color = (0.32, 0.27, 0.22, 1.0)    # Weathered dry grey

links.new(noise_color.outputs['Factor'], ramp.inputs['Factor'])
links.new(ramp.outputs['Color'], bsdf.inputs['Base Color'])

# Bark Normal / Bump Map
bump_noise = nodes.new('ShaderNodeTexNoise')
bump_noise.inputs['Scale'].default_value = 35.0
bump_noise.inputs['Detail'].default_value = 6.0
links.new(tex_coord.outputs['Object'], bump_noise.inputs['Vector'])

bump = nodes.new('ShaderNodeBump')
bump.inputs['Strength'].default_value = 0.6
bump.inputs['Distance'].default_value = 0.03
links.new(bump_noise.outputs['Factor'], bump.inputs['Height'])
links.new(bump.outputs['Normal'], bsdf.inputs['Normal'])

tree_obj.data.materials.append(mat)
tree_obj.location = (0, 0, 0)