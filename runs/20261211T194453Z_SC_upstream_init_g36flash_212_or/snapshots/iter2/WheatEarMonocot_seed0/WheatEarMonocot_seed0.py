import bpy
import bmesh
import math
import random
from mathutils import Vector, Matrix

# Clear existing scene objects and materials
for obj in list(bpy.data.objects):
    bpy.data.objects.remove(obj, do_unlink=True)

for mat in list(bpy.data.materials):
    bpy.data.materials.remove(mat, do_unlink=True)

random.seed(42)

# Material setup (muted green-gold palette)
def create_wheat_material(name, color, roughness=0.45):
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    nodes.clear()
    
    node_out = nodes.new(type='ShaderNodeOutputMaterial')
    node_bsdf = nodes.new(type='ShaderNodeBsdfPrincipled')
    
    node_bsdf.inputs['Base Color'].default_value = color
    node_bsdf.inputs['Roughness'].default_value = roughness
    
    mat.node_tree.links.new(node_bsdf.outputs['BSDF'], node_out.inputs['Surface'])
    return mat

mat_stem  = create_wheat_material("Wheat_Stem",  (0.42, 0.48, 0.22, 1.0), roughness=0.5)
mat_chaff = create_wheat_material("Wheat_Chaff", (0.68, 0.58, 0.28, 1.0), roughness=0.4)
mat_awn   = create_wheat_material("Wheat_Awn",   (0.72, 0.62, 0.30, 1.0), roughness=0.35)

bm = bmesh.new()

# Rachis curve (central stem with natural slight upward arc)
def get_spine_point(t):
    """t from 0.0 (stem base) to 1.0 (top tip). Total height ~22cm."""
    z = t * 0.22
    x = 0.012 * (t ** 1.5)
    y = 0.003 * math.sin(t * math.pi)
    
    dt = 0.001
    z_next = (t + dt) * 0.22
    x_next = 0.012 * ((t + dt) ** 1.5)
    y_next = 0.003 * math.sin((t + dt) * math.pi)
    
    pos = Vector((x, y, z))
    tangent = (Vector((x_next, y_next, z_next)) - pos).normalized()
    
    up = tangent
    ref = Vector((1, 0, 0))
    right = ref.cross(up).normalized()
    forward = up.cross(right).normalized()
    
    rot_mat = Matrix((
        (right.x, forward.x, up.x),
        (right.y, forward.y, up.y),
        (right.z, forward.z, up.z)
    )).to_4x4()
    
    return pos, rot_mat

# 1. Stem / Rachis Stalk
stem_segments = 40
stem_sides = 8
prev_ring = []

for i in range(stem_segments + 1):
    t = i / stem_segments
    pos, rot = get_spine_point(t)
    r = 0.0016 * (1.0 - 0.35 * t)
    
    ring = []
    for s in range(stem_sides):
        angle = s * 2.0 * math.pi / stem_sides
        local_p = Vector((r * math.cos(angle), r * math.sin(angle), 0, 1))
        world_p = (Matrix.Translation(pos) @ rot @ local_p).to_3d()
        ring.append(bm.verts.new(world_p))
        
    if prev_ring:
        for s in range(stem_sides):
            s_next = (s + 1) % stem_sides
            f = bm.faces.new((prev_ring[s], prev_ring[s_next], ring[s_next], ring[s]))
            f.smooth = True
            f.material_index = 0  # mat_stem
            
    prev_ring = ring

# 2. Chaff / Glume / Lemma boat-shaped hull
def add_chaff_hull(bm, matrix, length, width, depth, mat_idx=1):
    u_steps = 5
    v_steps = 6
    grid = []
    
    for vi in range(v_steps + 1):
        v = vi / v_steps
        w = width * math.sin(v * math.pi * 0.85)
        d = depth * math.sin(v * math.pi)
        
        row = []
        for ui in range(u_steps + 1):
            u = (ui / u_steps) - 0.5
            x = u * w
            y = d * (1.0 - 2.5 * (u ** 2))
            z = v * length
            
            p = matrix @ Vector((x, y, z))
            row.append(bm.verts.new(p))
        grid.append(row)
        
    for vi in range(v_steps):
        for ui in range(u_steps):
            f = bm.faces.new((grid[vi][ui], grid[vi][ui+1], grid[vi+1][ui+1], grid[vi+1][ui]))
            f.smooth = True
            f.material_index = mat_idx
            
    apex_p = matrix @ Vector((0, depth * 0.2, length))
    apex_dir = (matrix.to_3x3() @ Vector((0, 0.1, 1.0))).normalized()
    return apex_p, apex_dir

# 3. Slender Awn Bristle (curves gently upwards)
def add_awn_bristle(bm, start_p, base_dir, length, thickness=0.00035, mat_idx=2):
    steps = 8
    sides = 4
    prev_ring = []
    
    curr_p = Vector(start_p)
    curr_dir = Vector(base_dir).normalized()
    step_len = length / steps
    
    for i in range(steps + 1):
        t = i / steps
        r = thickness * (1.0 - 0.82 * t)
        
        up = curr_dir
        ref = Vector((0, 0, 1)) if abs(up.z) < 0.9 else Vector((1, 0, 0))
        right = ref.cross(up).normalized()
        forward = up.cross(right).normalized()
        
        ring = []
        for s in range(sides):
            angle = s * 2.0 * math.pi / sides + math.pi/4
            offset = (right * math.cos(angle) + forward * math.sin(angle)) * r
            ring.append(bm.verts.new(curr_p + offset))
            
        if prev_ring:
            for s in range(sides):
                s_next = (s + 1) % sides
                f = bm.faces.new((prev_ring[s], prev_ring[s_next], ring[s_next], ring[s]))
                f.smooth = True
                f.material_index = mat_idx
        prev_ring = ring
        
        curr_p = curr_p + curr_dir * step_len
        curr_dir = (curr_dir + Vector((0, 0, 0.06))).normalized()

# 4. Dense overlapping spikelets forming the ear head
num_spikelets = 30
t_start = 0.35
t_end = 0.96

for i in range(num_spikelets):
    t_factor = i / (num_spikelets - 1)
    t_spine = t_start + t_factor * (t_end - t_start)
    pos, rot = get_spine_point(t_spine)
    
    # Plump envelope in middle, tapered ends
    env = math.sin(t_factor * math.pi * 0.88 + 0.18)
    env = max(0.45, env)
    
    side = 1 if (i % 2 == 0) else -1
    
    # Offset from central axis
    offset_local = Vector((side * 0.0028 * env, 0, 0, 1))
    sp_pos = (Matrix.Translation(pos) @ rot @ offset_local).to_3d()
    
    # Orientation facing mostly UPWARDS and outwards
    ang_out = side * math.radians(16)
    ang_up = math.radians(26 - 12 * t_factor)
    ang_twist = side * math.radians(5)
    
    local_rot = (
        Matrix.Rotation(ang_out, 4, 'Y') @
        Matrix.Rotation(ang_up, 4, 'X') @
        Matrix.Rotation(ang_twist, 4, 'Z')
    )
    
    sp_matrix = Matrix.Translation(sp_pos) @ rot @ local_rot
    
    sp_len = 0.015 * env
    sp_wid = 0.008 * env
    sp_dep = 0.005 * env
    
    # Outer Glumes
    g1_m = sp_matrix @ Matrix.Translation(Vector((-0.0014 * env, 0, 0))) @ Matrix.Rotation(math.radians(-10), 4, 'Y')
    add_chaff_hull(bm, g1_m, length=sp_len*0.82, width=sp_wid, depth=sp_dep, mat_idx=1)
    
    g2_m = sp_matrix @ Matrix.Translation(Vector((0.0014 * env, 0, 0))) @ Matrix.Rotation(math.radians(10), 4, 'Y') @ Matrix.Rotation(math.radians(180), 4, 'Z')
    add_chaff_hull(bm, g2_m, length=sp_len*0.82, width=sp_wid, depth=sp_dep, mat_idx=1)
    
    # Inner Florets
    f1_m = sp_matrix @ Matrix.Translation(Vector((-0.0009 * env, 0.0008 * env, 0.002 * env))) @ Matrix.Rotation(math.radians(-5), 4, 'Y')
    apex1, dir1 = add_chaff_hull(bm, f1_m, length=sp_len, width=sp_wid*0.88, depth=sp_dep*0.88, mat_idx=1)
    
    f2_m = sp_matrix @ Matrix.Translation(Vector((0.0009 * env, -0.0008 * env, 0.002 * env))) @ Matrix.Rotation(math.radians(5), 4, 'Y') @ Matrix.Rotation(math.radians(180), 4, 'Z')
    apex2, dir2 = add_chaff_hull(bm, f2_m, length=sp_len, width=sp_wid*0.88, depth=sp_dep*0.88, mat_idx=1)
    
    # Awns directed predominantly skyward
    awn_len = (0.040 + 0.025 * env) * (0.85 + 0.3 * random.random())
    
    awn1_dir = (Vector((side * 0.1, 0.05, 0.95)) + dir1 * 0.25).normalized()
    awn2_dir = (Vector((-side * 0.1, -0.05, 0.95)) + dir2 * 0.25).normalized()
    
    add_awn_bristle(bm, apex1, awn1_dir, length=awn_len, thickness=0.00038*env, mat_idx=2)
    add_awn_bristle(bm, apex2, awn2_dir, length=awn_len, thickness=0.00038*env, mat_idx=2)

# Top terminal spikelet
top_pos, top_rot = get_spine_point(0.97)
top_m = Matrix.Translation(top_pos) @ top_rot
apex_top, _ = add_chaff_hull(bm, top_m, length=0.011, width=0.005, depth=0.003, mat_idx=1)
add_awn_bristle(bm, apex_top, Vector((0, 0, 1)), length=0.045, thickness=0.00032, mat_idx=2)

# Build mesh object
mesh = bpy.data.meshes.new("Wheat_Ear_Mesh")
bm.to_mesh(mesh)
bm.free()

mesh_obj = bpy.data.objects.new("Wheat_Ear", mesh)
bpy.context.collection.objects.link(mesh_obj)

mesh_obj.data.materials.append(mat_stem)
mesh_obj.data.materials.append(mat_chaff)
mesh_obj.data.materials.append(mat_awn)

mesh.update()