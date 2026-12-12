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
    """Calculates position, rotation matrix, and tangent for the curved rachis (stem)."""
    z = z_norm * 0.28  # Total height 28 cm
    
    # Graceful slight upward curve
    if z_norm < 0.22:
        x = 0.0
        y = 0.0
        dx_dz = 0.0
        dy_dz = 0.0
    else:
        t = (z_norm - 0.22) / 0.78
        x = 0.022 * (t ** 1.8)
        y = 0.006 * math.sin(t * math.pi)
        dx_dz = 0.022 * 1.8 * (t ** 0.8) / 0.78
        dy_dz = 0.006 * math.pi * math.cos(t * math.pi) / 0.78

    pos = Vector((x, y, z))
    tangent = Vector((dx_dz, dy_dz, 1.0)).normalized()
    
    up = Vector((0, 0, 1))
    if abs(tangent.dot(up)) > 0.999:
        normal = Vector((1, 0, 0))
    else:
        normal = tangent.cross(up).cross(tangent).normalized()
    binormal = tangent.cross(normal).normalized()
    
    rot_mat = Matrix((
        (normal.x, binormal.x, tangent.x),
        (normal.y, binormal.y, tangent.y),
        (normal.z, binormal.z, tangent.z)
    ))
    return pos, rot_mat, tangent


def build_rachis(bm, color_layer):
    """Generates the central stem (rachis)."""
    segments = 50
    sides = 10
    prev_ring = []
    stem_color = (0.42, 0.48, 0.20, 1.0)  # Muted stem green
    
    for i in range(segments + 1):
        z_norm = i / segments
        pos, rot_mat, _ = get_rachis_transform(z_norm)
        
        if z_norm < 0.25:
            rad = 0.0018 * (1.0 - 0.15 * (z_norm / 0.25))
        else:
            t_head = (z_norm - 0.25) / 0.75
            rad = 0.0015 * (1.0 - 0.60 * t_head)
            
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
    """Generates a bulbous, 3D boat-hull shaped husk (glume/lemma/chaff hull)."""
    rings = 8
    sectors = 8
    grid = []
    
    for r in range(rings + 1):
        v = r / rings  # 0 at base, 1 at tip
        
        # Envelope profile for a plump teardrop hull
        w_factor = math.sin(math.pi * (v ** 0.55)) * (1.0 - 0.15 * v)
        d_factor = math.sin(math.pi * (v ** 0.50)) * (1.0 - 0.10 * v)
        
        cur_w = width * w_factor
        cur_d = depth * d_factor
        cur_z = v * length
        
        ring_verts = []
        for s in range(sectors):
            u = (s / sectors) * 2.0 * math.pi
            cos_u = math.cos(u)
            sin_u = math.sin(u)
            
            # Convex outer hull with flattened inner face
            d_scale = 1.0 if sin_u >= 0 else 0.5
            x = cos_u * (cur_w * 0.5)
            y = sin_u * (cur_d * d_scale)
            
            # Central keel ridge on the exterior curve
            if sin_u > 0.6:
                y += cur_d * 0.25 * ((sin_u - 0.6) / 0.4)
                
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
    """Generates a long slender awn (beard bristle) extending from the husk tip."""
    segments = 10
    sides = 4
    prev_ring = []
    
    path_points = []
    for i in range(segments + 1):
        t = i / segments
        pos = start_pos + direction * (length * t) + curve_dir * (0.009 * (t ** 1.5))
        rad = base_rad * (1.0 - 0.85 * t)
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
                    color[0] + (0.76 - color[0]) * t,
                    color[1] + (0.68 - color[1]) * t,
                    color[2] + (0.35 - color[2]) * t,
                    1.0
                )
                for loop in f.loops:
                    loop[color_layer] = awn_color
                    
        prev_ring = ring


def add_spikelet_unit(bm, matrix, scale, base_color, awn_color, color_layer):
    """Generates a plump, 3D multi-floret spikelet with glumes, lemmas, and awns."""
    # Outer Glume Left
    g_left_mat = matrix @ Matrix.Translation(Vector((-0.0016 * scale, 0, 0))) @ Matrix.Rotation(math.radians(-14), 4, 'Y')
    create_husk(bm, g_left_mat, length=0.0125*scale, width=0.0055*scale, depth=0.0048*scale, color=base_color, color_layer=color_layer)
    
    # Outer Glume Right
    g_right_mat = matrix @ Matrix.Translation(Vector((0.0016 * scale, 0, 0))) @ Matrix.Rotation(math.radians(14), 4, 'Y') @ Matrix.Rotation(math.radians(180), 4, 'Z')
    create_husk(bm, g_right_mat, length=0.0125*scale, width=0.0055*scale, depth=0.0048*scale, color=base_color, color_layer=color_layer)
    
    # Inner Lemma 1 (Left)
    l1_mat = matrix @ Matrix.Translation(Vector((-0.0009 * scale, 0.0006 * scale, 0.002 * scale))) @ Matrix.Rotation(math.radians(-7), 4, 'Y')
    tip1 = create_husk(bm, l1_mat, length=0.0145*scale, width=0.0048*scale, depth=0.0042*scale, color=base_color, color_layer=color_layer)
    
    # Inner Lemma 2 (Right)
    l2_mat = matrix @ Matrix.Translation(Vector((0.0009 * scale, -0.0006 * scale, 0.002 * scale))) @ Matrix.Rotation(math.radians(7), 4, 'Y') @ Matrix.Rotation(math.radians(180), 4, 'Z')
    tip2 = create_husk(bm, l2_mat, length=0.0145*scale, width=0.0048*scale, depth=0.0042*scale, color=base_color, color_layer=color_layer)
    
    # Central Lemma 3 (Plump central grain hull)
    l3_mat = matrix @ Matrix.Translation(Vector((0, 0, 0.003 * scale)))
    tip3 = create_husk(bm, l3_mat, length=0.0135*scale, width=0.0042*scale, depth=0.0039*scale, color=base_color, color_layer=color_layer)
    
    # Upward sweeping awns from each lemma tip
    awn_len = 0.058 * scale
    
    dir1 = (matrix.to_3x3() @ Vector((-0.06, 0.10, 0.98))).normalized()
    dir2 = (matrix.to_3x3() @ Vector((0.06, -0.10, 0.98))).normalized()
    dir3 = (matrix.to_3x3() @ Vector((0.0, 0.05, 0.99))).normalized()
    
    curv1 = (matrix.to_3x3() @ Vector((-0.20, 0.20, 0.10))).normalized()
    curv2 = (matrix.to_3x3() @ Vector((0.20, -0.20, 0.10))).normalized()
    curv3 = (matrix.to_3x3() @ Vector((0.0, 0.25, 0.10))).normalized()
    
    add_awn(bm, tip1.co, dir1, awn_len, 0.00045 * scale, awn_color, color_layer, curv1)
    add_awn(bm, tip2.co, dir2, awn_len, 0.00045 * scale, awn_color, color_layer, curv2)
    add_awn(bm, tip3.co, dir3, awn_len * 1.1, 0.00045 * scale, awn_color, color_layer, curv3)


# 1. Build Central Rachis
build_rachis(bm, color_layer)

# 2. Build 3D Column of Overlapping Spikelets arranged radially around Rachis
num_spikelets = 52
ear_start_norm = 0.25
ear_end_norm = 0.93

base_gold_green = (0.56, 0.51, 0.23, 1.0)
awn_gold = (0.68, 0.59, 0.28, 1.0)

for i in range(num_spikelets):
    t = i / (num_spikelets - 1)
    z_norm = ear_start_norm + t * (ear_end_norm - ear_start_norm)
    pos, rot_mat, tangent = get_rachis_transform(z_norm)
    
    # Radial placement around rachis (4-row staggered pattern around Z axis)
    row_angle = (i * 94.0 + random.uniform(-4.0, 4.0)) * (math.pi / 180.0)
    
    # Head shape envelope: full in middle, tapering at bottom & top
    if t < 0.16:
        scale = 0.50 + 0.50 * (t / 0.16)
    elif t > 0.78:
        scale = 1.0 - 0.62 * ((t - 0.78) / 0.22)
    else:
        scale = 1.0
    scale = max(0.35, min(1.0, scale))
    
    # Upward pitch (tight steep packing against stem)
    tilt_up = math.radians(36 - 14 * t)
    roll = math.radians(random.uniform(-4, 4))
    
    local_rot = Matrix.Rotation(row_angle, 4, 'Z') @ Matrix.Rotation(tilt_up, 4, 'X') @ Matrix.Rotation(roll, 4, 'Y')
    sp_matrix = Matrix.Translation(pos) @ rot_mat.to_4x4() @ local_rot
    
    add_spikelet_unit(bm, sp_matrix, scale, base_gold_green, awn_gold, color_layer)

# 3. Terminal Top Spikelet
top_pos, top_rot, _ = get_rachis_transform(0.95)
top_matrix = Matrix.Translation(top_pos) @ top_rot.to_4x4() @ Matrix.Rotation(math.radians(12), 4, 'X')
add_spikelet_unit(bm, top_matrix, 0.45, base_gold_green, awn_gold, color_layer)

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
