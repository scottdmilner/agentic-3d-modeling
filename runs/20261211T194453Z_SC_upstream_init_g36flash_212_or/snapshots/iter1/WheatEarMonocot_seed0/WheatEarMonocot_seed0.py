import bpy
import bmesh
import math
import random
from mathutils import Vector, Matrix

# Clear existing objects in scene
for obj in list(bpy.data.objects):
    bpy.data.objects.remove(obj, do_unlink=True)

random.seed(101)

# Materials setup (Muted Green-Gold Palette)
def create_material(name, color, roughness=0.45):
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

mat_stem  = create_material("Wheat_Stem",  (0.38, 0.45, 0.20, 1.0), roughness=0.5)
mat_chaff = create_material("Wheat_Chaff", (0.58, 0.52, 0.27, 1.0), roughness=0.4)
mat_awn   = create_material("Wheat_Awn",   (0.62, 0.55, 0.30, 1.0), roughness=0.35)

bm = bmesh.new()

MAT_STEM_IDX = 0
MAT_CHAFF_IDX = 1
MAT_AWN_IDX = 2

# Curve parameterization for curved rachis (stem)
def get_rachis_frame(t_total):
    """t_total from 0.0 (stem base) to 1.0 (ear tip). Total length ~28cm."""
    z = t_total * 0.28
    
    # Gentle natural upward curve
    x = 0.025 * (t_total ** 1.8)
    y = 0.006 * math.sin(t_total * math.pi)
    
    dx_dt = 0.025 * 1.8 * (t_total ** 0.8)
    dy_dt = 0.006 * math.pi * math.cos(t_total * math.pi)
    dz_dt = 0.28
    
    pos = Vector((x, y, z))
    tangent = Vector((dx_dt, dy_dt, dz_dt)).normalized()
    
    up = Vector((0, 0, 1))
    norm = tangent.cross(Vector((0, 1, 0)))
    if norm.length < 0.001:
        norm = Vector((1, 0, 0))
    else:
        norm = norm.normalized()
    binorm = tangent.cross(norm).normalized()
    
    rot_mat = Matrix((
        (norm.x, binorm.x, tangent.x),
        (norm.y, binorm.y, tangent.y),
        (norm.z, binorm.z, tangent.z)
    ))
    return pos, rot_mat, tangent

# 1. Build Central Rachis / Stalk
def build_rachis(bm):
    segments = 50
    sides = 10
    prev_ring = []
    
    for i in range(segments + 1):
        t = i / segments
        pos, rot_mat, _ = get_rachis_frame(t)
        
        # Radius tapers from stem base to ear tip
        if t < 0.4:
            rad = 0.0020 * (1.0 - 0.1 * (t / 0.4))
        else:
            rad = 0.0018 * (1.0 - 0.5 * ((t - 0.4) / 0.6))
            
        norm = rot_mat @ Vector((1, 0, 0))
        binorm = rot_mat @ Vector((0, 1, 0))
        
        ring = []
        for s in range(sides):
            angle = (s / sides) * 2 * math.pi
            offset = (norm * math.cos(angle) + binorm * math.sin(angle)) * rad
            v = bm.verts.new(pos + offset)
            ring.append(v)
            
        if prev_ring:
            for s in range(sides):
                s_next = (s + 1) % sides
                f = bm.faces.new((prev_ring[s], prev_ring[s_next], ring[s_next], ring[s]))
                f.smooth = True
                f.material_index = MAT_STEM_IDX
        prev_ring = ring

build_rachis(bm)

# Helper: Add boat-shaped Chaff Leaf (Glume or Lemma)
def add_chaff_leaf(bm, matrix, width, height, depth, mat_idx):
    rows = 7
    cols = 5
    grid = []
    
    for r in range(rows):
        v = r / (rows - 1)
        w = width * math.sin(math.pi * (v ** 0.55)) * (1.0 - 0.18 * v)
        d = depth * math.sin(math.pi * (v ** 0.5))
        
        row_verts = []
        for c in range(cols):
            u = (c / (cols - 1)) - 0.5
            x = u * w
            y = d * (1.0 - 3.2 * (u ** 2))
            if y < 0:
                y = 0.0
            if abs(u) < 0.2:
                y += depth * 0.15 * (1.0 - v)  # Central ridge / keel
            z = v * height
            
            world_p = matrix @ Vector((x, y, z))
            row_verts.append(bm.verts.new(world_p))
        grid.append(row_verts)
        
    for r in range(rows - 1):
        for c in range(cols - 1):
            f = bm.faces.new((grid[r][c], grid[r][c+1], grid[r+1][c+1], grid[r+1][c]))
            f.smooth = True
            f.material_index = mat_idx
            
    return grid[-1][cols // 2].co  # Return tip position

# Helper: Add slender tapering Awn
def add_awn(bm, start_pos, direction, length, base_rad, mat_idx):
    segments = 12
    sides = 4
    prev_ring = []
    
    path = []
    for i in range(segments + 1):
        t = i / segments
        # Sweep awn smoothly upward toward global Z
        blend_dir = (direction * (1.0 - 0.55 * t) + Vector((0, 0, 0.75 * t))).normalized()
        p = start_pos + blend_dir * (length * t) + Vector((0, 0, 0.006 * (t ** 1.8)))
        r = base_rad * (1.0 - 0.88 * t)
        path.append((p, r))
        
    for i in range(segments + 1):
        p, r = path[i]
        if i < segments:
            tangent = (path[i+1][0] - p).normalized()
        else:
            tangent = (p - path[i-1][0]).normalized()
            
        up = Vector((0, 0, 1))
        if abs(tangent.dot(up)) > 0.95:
            norm = Vector((1, 0, 0))
        else:
            norm = tangent.cross(up).normalized()
        binorm = tangent.cross(norm).normalized()
        
        ring = []
        for s in range(sides):
            angle = (s / sides) * 2 * math.pi + (math.pi / 4)
            offset = (norm * math.cos(angle) + binorm * math.sin(angle)) * r
            ring.append(bm.verts.new(p + offset))
            
        if prev_ring:
            for s in range(sides):
                s_next = (s + 1) % sides
                f = bm.faces.new((prev_ring[s], prev_ring[s_next], ring[s_next], ring[s]))
                f.smooth = True
                f.material_index = mat_idx
        prev_ring = ring

# 2. Build Ear Spikelets along Rachis
num_spikelets = 34
ear_t_start = 0.42
ear_t_end = 0.96

for i in range(num_spikelets):
    t_ratio = i / (num_spikelets - 1)
    t_rachis = ear_t_start + t_ratio * (ear_t_end - ear_t_start)
    pos, rot_mat, _ = get_rachis_frame(t_rachis)
    
    # Envelope profile for plump wheat head (tapered top/bottom, full middle)
    if t_ratio < 0.2:
        scale = 0.6 + 0.4 * (t_ratio / 0.2)
    else:
        scale = 1.0 - 0.55 * ((t_ratio - 0.2) / 0.8) ** 1.3
    scale = max(0.35, min(1.0, scale))
    
    side = 1 if (i % 2 == 0) else -1
    
    # Alternating angles with upward tilt
    out_angle = side * math.radians(22 + random.uniform(-2, 2))
    tilt_up = math.radians(38 - 14 * t_ratio)
    twist = side * math.radians(8)
    
    local_rot = Matrix.Rotation(out_angle, 4, 'Y') @ Matrix.Rotation(tilt_up, 4, 'X') @ Matrix.Rotation(twist, 4, 'Z')
    sp_matrix = Matrix.Translation(pos) @ rot_mat.to_4x4() @ local_rot
    
    sp_width = 0.0075 * scale
    sp_height = 0.015 * scale
    sp_depth = 0.0045 * scale
    
    # Outer Glumes (Left & Right Hulls wrapping spikelet)
    g_left_mat = sp_matrix @ Matrix.Translation(Vector((-0.0018 * scale, 0.0005 * scale, 0))) @ Matrix.Rotation(math.radians(-18), 4, 'Y')
    add_chaff_leaf(bm, g_left_mat, width=sp_width, height=sp_height * 0.85, depth=sp_depth, mat_idx=MAT_CHAFF_IDX)
    
    g_right_mat = sp_matrix @ Matrix.Translation(Vector((0.0018 * scale, -0.0005 * scale, 0))) @ Matrix.Rotation(math.radians(18), 4, 'Y') @ Matrix.Rotation(math.radians(180), 4, 'Z')
    add_chaff_leaf(bm, g_right_mat, width=sp_width, height=sp_height * 0.85, depth=sp_depth, mat_idx=MAT_CHAFF_IDX)
    
    # Inner Florets (Lemmas + Awns)
    # Floret 1 (Left)
    l1_mat = sp_matrix @ Matrix.Translation(Vector((-0.0010 * scale, 0.0012 * scale, 0.0025 * scale))) @ Matrix.Rotation(math.radians(-10), 4, 'Y')
    l1_tip = add_chaff_leaf(bm, l1_mat, width=sp_width * 0.9, height=sp_height, depth=sp_depth * 0.9, mat_idx=MAT_CHAFF_IDX)
    
    awn1_dir = (sp_matrix.to_3x3() @ Vector((-0.05 * side, 0.1, 0.98))).normalized()
    add_awn(bm, l1_tip, awn1_dir, length=0.055 * scale, base_rad=0.0004 * scale, mat_idx=MAT_AWN_IDX)
    
    # Floret 2 (Right)
    l2_mat = sp_matrix @ Matrix.Translation(Vector((0.0010 * scale, -0.0004 * scale, 0.0025 * scale))) @ Matrix.Rotation(math.radians(10), 4, 'Y') @ Matrix.Rotation(math.radians(175), 4, 'Z')
    l2_tip = add_chaff_leaf(bm, l2_mat, width=sp_width * 0.9, height=sp_height, depth=sp_depth * 0.9, mat_idx=MAT_CHAFF_IDX)
    
    awn2_dir = (sp_matrix.to_3x3() @ Vector((0.05 * side, -0.1, 0.98))).normalized()
    add_awn(bm, l2_tip, awn2_dir, length=0.058 * scale, base_rad=0.0004 * scale, mat_idx=MAT_AWN_IDX)

# 3. Terminal Tip Spikelet
top_pos, top_rot, _ = get_rachis_frame(0.98)
top_matrix = Matrix.Translation(top_pos) @ top_rot.to_4x4() @ Matrix.Rotation(math.radians(8), 4, 'X')
top_scale = 0.42

term_l = add_chaff_leaf(bm, top_matrix @ Matrix.Translation(Vector((-0.0006, 0, 0))), width=0.005*top_scale, height=0.014*top_scale, depth=0.003*top_scale, mat_idx=MAT_CHAFF_IDX)
term_r = add_chaff_leaf(bm, top_matrix @ Matrix.Translation(Vector((0.0006, 0, 0))) @ Matrix.Rotation(math.radians(180), 4, 'Z'), width=0.005*top_scale, height=0.014*top_scale, depth=0.003*top_scale, mat_idx=MAT_CHAFF_IDX)

top_awn_dir = (top_rot @ Vector((0, 0.05, 0.99))).normalized()
add_awn(bm, term_l, top_awn_dir, length=0.048, base_rad=0.00035, mat_idx=MAT_AWN_IDX)
add_awn(bm, term_r, top_awn_dir, length=0.050, base_rad=0.00035, mat_idx=MAT_AWN_IDX)

# Finalize Mesh and Object
mesh = bpy.data.meshes.new("Wheat_Ear_Mesh")
bm.to_mesh(mesh)
bm.free()

mesh_obj = bpy.data.objects.new("Wheat_Ear", mesh)
bpy.context.collection.objects.link(mesh_obj)

# Append Materials to Object
mesh_obj.data.materials.append(mat_stem)
mesh_obj.data.materials.append(mat_chaff)
mesh_obj.data.materials.append(mat_awn)

mesh.update()