import bpy
import bmesh
import math
import random
from mathutils import Vector, Matrix

# Clear existing objects in scene
for obj in list(bpy.data.objects):
    bpy.data.objects.remove(obj, do_unlink=True)

# Set random seed for natural subtle variations
random.seed(42)

# Create new BMesh for procedural assembly
bm = bmesh.new()
color_layer = bm.loops.layers.color.new("Color")

def get_rachis_transform(z_norm):
    """Calculates position, rotation matrix, and tangent for the gracefully arched rachis."""
    z = z_norm * 0.28  # Total height 28 cm
    
    # Graceful upward arching curve along X axis with subtle Y sway
    x = 0.055 * (z_norm ** 2.2)
    y = 0.012 * math.sin(z_norm * math.pi * 0.9)
    
    # Tangent calculation via exact derivatives
    dx_dz = 0.055 * 2.2 * (z_norm ** 1.2) / 0.28
    dy_dz = 0.012 * (math.pi * 0.9) * math.cos(z_norm * math.pi * 0.9) / 0.28

    pos = Vector((x, y, z))
    tangent = Vector((dx_dz, dy_dz, 1.0)).normalized()
    
    ref = Vector((0, 1, 0))
    if abs(tangent.dot(ref)) > 0.9:
        ref = Vector((1, 0, 0))
    normal = tangent.cross(ref).normalized()
    binormal = tangent.cross(normal).normalized()
    
    rot_mat = Matrix((
        (normal.x, binormal.x, tangent.x),
        (normal.y, binormal.y, tangent.y),
        (normal.z, binormal.z, tangent.z)
    ))
    return pos, rot_mat, tangent


def build_rachis(bm, color_layer):
    """Generates the central stem (rachis)."""
    segments = 60
    sides = 10
    prev_ring = []
    stem_color = (0.40, 0.46, 0.22, 1.0)  # Muted stem green
    
    for i in range(segments + 1):
        z_norm = i / segments
        pos, rot_mat, _ = get_rachis_transform(z_norm)
        
        if z_norm < 0.25:
            rad = 0.0022 * (1.0 - 0.15 * (z_norm / 0.25))
        else:
            t_head = (z_norm - 0.25) / 0.75
            rad = 0.0018 * (1.0 - 0.55 * t_head)
            
        normal = rot_mat @ Vector((1, 0, 0))
        binormal = rot_mat @ Vector((0, 1, 0))
        
        ring = []
        for s in range(sides):
            angle = (s / sides) * 2 * math.pi
            offset = (normal * math.cos(angle) + binormal * math.sin(angle)) * rad
            v = bm.verts.new(pos + offset)
            ring.append(v)
            
        if prev_ring:
            for s in range(sides):
                s_next = (s + 1) % sides
                f = bm.faces.new((prev_ring[s], prev_ring[s_next], ring[s_next], ring[s]))
                f.smooth = True
                for loop in f.loops:
                    loop[color_layer] = stem_color
                    
        prev_ring = ring


def create_husk(bm, matrix, length, width, depth, color, color_layer):
    """Generates a bulky, plump, 3D teardrop/boat hull (grain/glume/lemma body)."""
    rings = 10
    sectors = 10
    grid = []
    
    for r in range(rings + 1):
        v = r / rings  # 0 at base, 1 at tip
        
        # Plump, convex envelope profile for full wheat grain/chaff shape
        w_factor = math.sin(math.pi * (v ** 0.55)) * (1.05 - 0.15 * v)
        d_factor = math.sin(math.pi * (v ** 0.45)) * (1.05 - 0.15 * v)
        
        cur_w = width * w_factor
        cur_d = depth * d_factor
        cur_z = v * length
        
        ring_verts = []
        for s in range(sectors):
            u = (s / sectors) * 2.0 * math.pi
            cos_u = math.cos(u)
            sin_u = math.sin(u)
            
            # Convex rounded outer hull, slightly flattened inner face
            d_scale = 1.0 if sin_u >= 0 else 0.65
            x = cos_u * (cur_w * 0.5)
            y = sin_u * (cur_d * d_scale)
            
            # Central keel line along the outer bulge
            if sin_u > 0.5:
                y += cur_d * 0.20 * ((sin_u - 0.5) / 0.5)
                
            local_p = Vector((x, y, cur_z))
            world_p = matrix @ local_p
            vert = bm.verts.new(world_p)
            ring_verts.append(vert)
        grid.append(ring_verts)
        
    tip_v = bm.verts.new(matrix @ Vector((0, 0, length)))
    bot_v = bm.verts.new(matrix @ Vector((0, 0, 0)))
    
    faces = []
    # Body quads
    for r in range(rings):
        for s in range(sectors):
            s_next = (s + 1) % sectors
            v1 = grid[r][s]
            v2 = grid[r][s_next]
            v3 = grid[r+1][s_next]
            v4 = grid[r+1][s]
            f = bm.faces.new((v1, v2, v3, v4))
            faces.append(f)
            
    # Tip cone tris
    last_ring = grid[-1]
    for s in range(sectors):
        s_next = (s + 1) % sectors
        f = bm.faces.new((last_ring[s], last_ring[s_next], tip_v))
        faces.append(f)
        
    # Base cap tris
    first_ring = grid[0]
    for s in range(sectors):
        s_next = (s + 1) % sectors
        f = bm.faces.new((bot_v, first_ring[s_next], first_ring[s]))
        faces.append(f)
        
    for f in faces:
        f.smooth = True
        for loop in f.loops:
            loop[color_layer] = color
            
    return tip_v


def add_awn(bm, start_pos, direction, length, base_rad, color, color_layer, curve_dir):
    """Generates a slender awn (beard bristle) extending upward from a grain tip."""
    segments = 10
    sides = 4
    prev_ring = []
    
    path_points = []
    for i in range(segments + 1):
        t = i / segments
        pos = start_pos + direction * (length * t) + curve_dir * (0.008 * (t ** 1.4))
        rad = base_rad * (1.0 - 0.82 * t)
        path_points.append((pos, rad, t))
        
    for i, (pos, rad, t) in enumerate(path_points):
        if i < segments:
            tangent = (path_points[i+1][0] - pos).normalized()
        else:
            tangent = (pos - path_points[i-1][0]).normalized()
            
        up = Vector((0, 0, 1))
        if abs(tangent.dot(up)) > 0.9:
            normal = Vector((1, 0, 0))
        else:
            normal = tangent.cross(up).normalized()
        binormal = tangent.cross(normal).normalized()
        
        ring = []
        for s in range(sides):
            angle = (s / sides) * 2 * math.pi + (math.pi / 4)
            offset = (normal * math.cos(angle) + binormal * math.sin(angle)) * rad
            v = bm.verts.new(pos + offset)
            ring.append(v)
            
        if prev_ring:
            for s in range(sides):
                s_next = (s + 1) % sides
                f = bm.faces.new((prev_ring[s], prev_ring[s_next], ring[s_next], ring[s]))
                f.smooth = True
                awn_color = (
                    color[0] + (0.78 - color[0]) * t,
                    color[1] + (0.70 - color[1]) * t,
                    color[2] + (0.35 - color[2]) * t,
                    1.0
                )
                for loop in f.loops:
                    loop[color_layer] = awn_color
                    
        prev_ring = ring


def add_spikelet_unit(bm, matrix, scale, base_color, awn_color, color_layer):
    """Generates a dense, plump spikelet cluster with broad glumes and grain hulls."""
    # Outer Glume Left (broad protective hull)
    g_left_mat = matrix @ Matrix.Translation(Vector((-0.0028 * scale, -0.001 * scale, 0))) @ Matrix.Rotation(math.radians(-16), 4, 'Y')
    create_husk(bm, g_left_mat, length=0.017*scale, width=0.0105*scale, depth=0.0085*scale, color=base_color, color_layer=color_layer)
    
    # Outer Glume Right
    g_right_mat = matrix @ Matrix.Translation(Vector((0.0028 * scale, -0.001 * scale, 0))) @ Matrix.Rotation(math.radians(16), 4, 'Y') @ Matrix.Rotation(math.radians(180), 4, 'Z')
    create_husk(bm, g_right_mat, length=0.017*scale, width=0.0105*scale, depth=0.0085*scale, color=base_color, color_layer=color_layer)
    
    # Primary Floret Lemma / Grain 1 (Left interior)
    l1_mat = matrix @ Matrix.Translation(Vector((-0.0015 * scale, 0.001 * scale, 0.0025 * scale))) @ Matrix.Rotation(math.radians(-8), 4, 'Y')
    tip1 = create_husk(bm, l1_mat, length=0.020*scale, width=0.0095*scale, depth=0.0080*scale, color=base_color, color_layer=color_layer)
    
    # Primary Floret Lemma / Grain 2 (Right interior)
    l2_mat = matrix @ Matrix.Translation(Vector((0.0015 * scale, -0.001 * scale, 0.0025 * scale))) @ Matrix.Rotation(math.radians(8), 4, 'Y') @ Matrix.Rotation(math.radians(180), 4, 'Z')
    tip2 = create_husk(bm, l2_mat, length=0.020*scale, width=0.0095*scale, depth=0.0080*scale, color=base_color, color_layer=color_layer)
    
    # Central Floret Lemma / Grain 3 (Plump center)
    l3_mat = matrix @ Matrix.Translation(Vector((0, 0.0005 * scale, 0.0045 * scale)))
    tip3 = create_husk(bm, l3_mat, length=0.018*scale, width=0.0085*scale, depth=0.0075*scale, color=base_color, color_layer=color_layer)
    
    # Upward-sweeping beard awns extending from lemma tips
    awn_len = 0.052 * scale
    
    dir1 = (matrix.to_3x3() @ Vector((-0.05, 0.08, 0.99))).normalized()
    dir2 = (matrix.to_3x3() @ Vector((0.05, -0.08, 0.99))).normalized()
    dir3 = (matrix.to_3x3() @ Vector((0.0, 0.06, 0.99))).normalized()
    
    curv1 = (matrix.to_3x3() @ Vector((-0.15, 0.15, 0.10))).normalized()
    curv2 = (matrix.to_3x3() @ Vector((0.15, -0.15, 0.10))).normalized()
    curv3 = (matrix.to_3x3() @ Vector((0.0, 0.20, 0.10))).normalized()
    
    add_awn(bm, tip1.co, dir1, awn_len, 0.0005 * scale, awn_color, color_layer, curv1)
    add_awn(bm, tip2.co, dir2, awn_len, 0.0005 * scale, awn_color, color_layer, curv2)
    add_awn(bm, tip3.co, dir3, awn_len * 1.1, 0.0005 * scale, awn_color, color_layer, curv3)


# 1. Build Central Rachis
build_rachis(bm, color_layer)

# 2. Build Tightly Overlapping 2-Row Distichous Grain Head
num_spikelets = 42
ear_start_norm = 0.25
ear_end_norm = 0.92

base_gold_green = (0.54, 0.50, 0.22, 1.0)
awn_gold = (0.66, 0.58, 0.27, 1.0)

for i in range(num_spikelets):
    t = i / (num_spikelets - 1)
    z_norm = ear_start_norm + t * (ear_end_norm - ear_start_norm)
    pos, rot_mat, tangent = get_rachis_transform(z_norm)
    
    # Alternating 2-row distichous arrangement (classic wheat ear layout)
    side = 1.0 if (i % 2 == 0) else -1.0
    side_angle = 0.0 if side > 0 else math.pi
    side_angle += random.uniform(-0.05, 0.05)
    
    # Head taper envelope: plump middle, tapered base & top
    if t < 0.15:
        scale = 0.55 + 0.45 * (t / 0.15)
    elif t > 0.78:
        scale = 1.0 - 0.58 * ((t - 0.78) / 0.22)
    else:
        scale = 1.0
    scale = max(0.40, min(1.0, scale))
    
    # Steep upward pitch for tight imbricated overlapping against stem
    tilt_up = math.radians(26.0 - 8.0 * t)
    roll = math.radians(side * 6.0 + random.uniform(-2.0, 2.0))
    
    # Offset slightly from rachis center to embrace stem
    offset_vec = Vector((side * 0.0028 * scale, 0.0, 0.0))
    
    local_rot = Matrix.Rotation(side_angle, 4, 'Z') @ Matrix.Rotation(tilt_up, 4, 'X') @ Matrix.Rotation(roll, 4, 'Y')
    sp_matrix = Matrix.Translation(pos) @ rot_mat.to_4x4() @ Matrix.Translation(offset_vec) @ local_rot
    
    add_spikelet_unit(bm, sp_matrix, scale, base_gold_green, awn_gold, color_layer)

# 3. Terminal Top Spikelet
top_pos, top_rot, _ = get_rachis_transform(0.94)
top_matrix = Matrix.Translation(top_pos) @ top_rot.to_4x4() @ Matrix.Rotation(math.radians(10), 4, 'X')
add_spikelet_unit(bm, top_matrix, 0.48, base_gold_green, awn_gold, color_layer)

# Convert BMesh to Mesh and Object
mesh = bpy.data.meshes.new("Wheat_Ear_Mesh")
bm.to_mesh(mesh)
bm.free()

mesh_obj = bpy.data.objects.new("Wheat_Ear", mesh)
bpy.context.collection.objects.link(mesh_obj)

# Create Material with Procedural Color Attribute Connection
mat = bpy.data.materials.new(name="Wheat_Muted_Gold_Green")
mat.use_nodes = True
nodes = mat.node_tree.nodes
links = mat.node_tree.links

nodes.clear()

output_node = nodes.new(type='ShaderNodeOutputMaterial')
principled = nodes.new(type='ShaderNodeBsdfPrincipled')
attr_node = nodes.new(type='ShaderNodeAttribute')
attr_node.attribute_name = "Color"

principled.inputs['Roughness'].default_value = 0.45

if 'Subsurface Weight' in principled.inputs:
    principled.inputs['Subsurface Weight'].default_value = 0.12
elif 'Subsurface' in principled.inputs:
    principled.inputs['Subsurface'].default_value = 0.12

links.new(attr_node.outputs['Color'], principled.inputs['Base Color'])
links.new(principled.outputs['BSDF'], output_node.inputs['Surface'])

mesh_obj.data.materials.append(mat)
mesh.update()