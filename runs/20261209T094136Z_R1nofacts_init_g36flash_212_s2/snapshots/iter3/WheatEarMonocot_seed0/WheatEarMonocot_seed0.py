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
    z = z_norm * 0.25  # Total height 25 cm
    
    # Graceful upward curve math
    if z < 0.08:
        x = 0.0
        y = 0.0
        dx_dz = 0.0
        dy_dz = 0.0
    else:
        factor = (z - 0.08) / 0.17
        x = 0.022 * (factor ** 1.8)
        y = 0.005 * math.sin(factor * math.pi)
        dx_dz = 0.022 * 1.8 * (factor ** 0.8) / 0.17
        dy_dz = 0.005 * math.pi * math.cos(factor * math.pi) / 0.17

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
    segments = 45
    sides = 10
    prev_ring = []
    stem_color = (0.45, 0.50, 0.22, 1.0)  # Fresh muted green-gold
    
    for i in range(segments + 1):
        z_norm = i / segments
        pos, rot_mat, _ = get_rachis_transform(z_norm)
        
        if z_norm < 0.30:
            rad = 0.0018 * (1.0 - 0.15 * (z_norm / 0.30))
        else:
            t_head = (z_norm - 0.30) / 0.70
            rad = 0.0015 * (1.0 - 0.50 * t_head)
            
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


def add_chaff_leaf(bm, matrix, width, height, depth, color, color_layer):
    """Generates a boat-shaped glume or lemma (chaff leaf) with central keel ridge and bulbous bulk."""
    rows = 8
    cols = 5
    verts_grid = []
    
    for r in range(rows):
        v = r / (rows - 1)
        row_verts = []
        w = width * math.sin(math.pi * (v ** 0.50)) * (1.0 - 0.10 * v)
        d = depth * math.sin(math.pi * (v ** 0.45))
        
        for c in range(cols):
            u = (c / (cols - 1)) - 0.5
            x = u * w
            y = d * (1.0 - 2.8 * (u ** 2))
            if y < 0:
                y = 0.0
            if abs(u) < 0.18:
                y += depth * 0.22 * (1.0 - v)  # Keel ridge along spine
            
            z = v * height
            local_p = Vector((x, y, z))
            world_p = matrix @ local_p
            vert = bm.verts.new(world_p)
            row_verts.append(vert)
        verts_grid.append(row_verts)
    
    faces = []
    for r in range(rows - 1):
        for c in range(cols - 1):
            v1 = verts_grid[r][c]
            v2 = verts_grid[r][c+1]
            v3 = verts_grid[r+1][c+1]
            v4 = verts_grid[r+1][c]
            f = bm.faces.new((v1, v2, v3, v4))
            faces.append(f)
            
    for f in faces:
        f.smooth = True
        for loop in f.loops:
            loop[color_layer] = color
            
    return verts_grid[-1][cols // 2]  # Return tip vertex


def add_grain(bm, matrix, size, color_layer):
    """Generates a wheat kernel/grain tucked inside the floret."""
    grain_color = (0.52, 0.42, 0.18, 1.0)
    top_v = bm.verts.new(matrix @ Vector((0, 0, size.z * 0.5)))
    bot_v = bm.verts.new(matrix @ Vector((0, 0, -size.z * 0.5)))
    
    rings = []
    subd_u = 8
    subd_v = 5
    
    for iv in range(1, subd_v):
        v_ang = (iv / subd_v) * math.pi
        z = size.z * math.cos(v_ang) * 0.5
        r_slice = math.sin(v_ang)
        ring = []
        for iu in range(subd_u):
            u_ang = (iu / subd_u) * 2 * math.pi
            x = size.x * r_slice * math.cos(u_ang) * 0.5
            y = size.y * r_slice * math.sin(u_ang) * 0.5
            if math.cos(u_ang) > 0.4:  # Ventral crease
                y *= 0.65
            v = bm.verts.new(matrix @ Vector((x, y, z)))
            ring.append(v)
        rings.append(ring)
        
    for iu in range(subd_u):
        iu_next = (iu + 1) % subd_u
        f = bm.faces.new((top_v, rings[0][iu], rings[0][iu_next]))
        f.smooth = True
        for loop in f.loops:
            loop[color_layer] = grain_color
            
    for iv in range(len(rings) - 1):
        for iu in range(subd_u):
            iu_next = (iu + 1) % subd_u
            f = bm.faces.new((rings[iv][iu], rings[iv+1][iu], rings[iv+1][iu_next], rings[iv][iu_next]))
            f.smooth = True
            for loop in f.loops:
                loop[color_layer] = grain_color
                
    last_ring = rings[-1]
    for iu in range(subd_u):
        iu_next = (iu + 1) % subd_u
        f = bm.faces.new((bot_v, last_ring[iu_next], last_ring[iu]))
        f.smooth = True
        for loop in f.loops:
            loop[color_layer] = grain_color


def add_awn(bm, start_pos, direction, length, base_rad, color, color_layer, curve_dir):
    """Generates a long slender awn (bristle / beard) extending upward close to the central axis."""
    segments = 14
    sides = 4
    prev_ring = []
    
    path_points = []
    for i in range(segments + 1):
        t = i / segments
        pos = start_pos + direction * (length * t) + curve_dir * (0.005 * (t ** 1.8))
        rad = base_rad * (1.0 - 0.88 * t)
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
                    color[2] + (0.36 - color[2]) * t,
                    1.0
                )
                for loop in f.loops:
                    loop[color_layer] = awn_color
                    
        prev_ring = ring


# 1. Build Central Rachis
build_rachis(bm, color_layer)

# 2. Build Ear Spikelets along Rachis
num_spikelets = 34
ear_start_norm = 0.28
ear_end_norm = 0.95

glume_base_color = (0.60, 0.54, 0.24, 1.0)
lemma_base_color = (0.66, 0.58, 0.26, 1.0)

for i in range(num_spikelets):
    t = i / (num_spikelets - 1)
    z_norm = ear_start_norm + t * (ear_end_norm - ear_start_norm)
    pos, rot_mat, _ = get_rachis_transform(z_norm)
    
    side = 1 if (i % 2 == 0) else -1
    
    # Scale envelope for thick, tightly packed head body
    if t < 0.15:
        scale = 0.65 + 0.35 * (t / 0.15)
    elif t > 0.82:
        scale = 1.0 - 0.45 * ((t - 0.82) / 0.18) ** 1.1
    else:
        scale = 1.0
    scale = max(0.55, min(1.0, scale))
    
    # Spikelet orientation angled upward for dense overlapping shingle effect
    out_angle = side * math.radians(20 + random.uniform(-1.5, 1.5))
    tilt_up = math.radians(45 - 18 * t)
    twist = side * math.radians(8)
    
    local_rot = Matrix.Rotation(out_angle, 4, 'Y') @ Matrix.Rotation(tilt_up, 4, 'X') @ Matrix.Rotation(twist, 4, 'Z')
    sp_matrix = Matrix.Translation(pos) @ rot_mat.to_4x4() @ local_rot
    
    # Outer Glumes (Enlarged and thick for realistic bulk)
    g_left_mat = sp_matrix @ Matrix.Translation(Vector((-0.0022 * scale, 0.0006 * scale, 0))) @ Matrix.Rotation(math.radians(-16), 4, 'Y')
    add_chaff_leaf(bm, g_left_mat, width=0.0075*scale, height=0.016*scale, depth=0.0042*scale, color=glume_base_color, color_layer=color_layer)
    
    g_right_mat = sp_matrix @ Matrix.Translation(Vector((0.0022 * scale, -0.0006 * scale, 0))) @ Matrix.Rotation(math.radians(16), 4, 'Y') @ Matrix.Rotation(math.radians(180), 4, 'Z')
    add_chaff_leaf(bm, g_right_mat, width=0.0075*scale, height=0.016*scale, depth=0.0042*scale, color=glume_base_color, color_layer=color_layer)
    
    # Inner Florets (3 Florets per spikelet for dense, plump spike structure)
    # Floret 1 (Left)
    l1_mat = sp_matrix @ Matrix.Translation(Vector((-0.0014 * scale, 0.0012 * scale, 0.0025 * scale))) @ Matrix.Rotation(math.radians(-10), 4, 'Y')
    l1_tip = add_chaff_leaf(bm, l1_mat, width=0.0068*scale, height=0.018*scale, depth=0.0038*scale, color=lemma_base_color, color_layer=color_layer)
    add_grain(bm, l1_mat @ Matrix.Translation(Vector((0, 0.0010*scale, 0.006*scale))), size=Vector((0.0038*scale, 0.0030*scale, 0.009*scale)), color_layer=color_layer)
    
    # Floret 2 (Right)
    l2_mat = sp_matrix @ Matrix.Translation(Vector((0.0014 * scale, -0.0004 * scale, 0.0025 * scale))) @ Matrix.Rotation(math.radians(10), 4, 'Y') @ Matrix.Rotation(math.radians(175), 4, 'Z')
    l2_tip = add_chaff_leaf(bm, l2_mat, width=0.0068*scale, height=0.018*scale, depth=0.0038*scale, color=lemma_base_color, color_layer=color_layer)
    add_grain(bm, l2_mat @ Matrix.Translation(Vector((0, 0.0010*scale, 0.006*scale))), size=Vector((0.0038*scale, 0.0030*scale, 0.009*scale)), color_layer=color_layer)

    # Floret 3 (Center Inner)
    l3_mat = sp_matrix @ Matrix.Translation(Vector((0, 0.0008 * scale, 0.0045 * scale))) @ Matrix.Rotation(math.radians(4), 4, 'X')
    l3_tip = add_chaff_leaf(bm, l3_mat, width=0.0058*scale, height=0.017*scale, depth=0.0032*scale, color=lemma_base_color, color_layer=color_layer)
    add_grain(bm, l3_mat @ Matrix.Translation(Vector((0, 0.0008*scale, 0.005*scale))), size=Vector((0.0032*scale, 0.0026*scale, 0.008*scale)), color_layer=color_layer)

    # Awns: Angled strictly upward closer to the central axis
    awn1_dir = (sp_matrix.to_3x3() @ Vector((-0.02 * side, 0.03, 0.995))).normalized()
    curve1_dir = (sp_matrix.to_3x3() @ Vector((0.05 * side, 0.04, 0.08))).normalized()
    add_awn(bm, l1_tip.co, awn1_dir, length=0.058*scale, base_rad=0.00042*scale, color=lemma_base_color, color_layer=color_layer, curve_dir=curve1_dir)
    
    awn2_dir = (sp_matrix.to_3x3() @ Vector((0.02 * side, -0.03, 0.995))).normalized()
    curve2_dir = (sp_matrix.to_3x3() @ Vector((-0.05 * side, -0.04, 0.08))).normalized()
    add_awn(bm, l2_tip.co, awn2_dir, length=0.060*scale, base_rad=0.00042*scale, color=lemma_base_color, color_layer=color_layer, curve_dir=curve2_dir)

    awn3_dir = (sp_matrix.to_3x3() @ Vector((0, 0.02, 0.998))).normalized()
    curve3_dir = (sp_matrix.to_3x3() @ Vector((0, 0.03, 0.08))).normalized()
    add_awn(bm, l3_tip.co, awn3_dir, length=0.062*scale, base_rad=0.00040*scale, color=lemma_base_color, color_layer=color_layer, curve_dir=curve3_dir)

# 3. Terminal Top Spikelet
top_pos, top_rot, _ = get_rachis_transform(0.96)
top_matrix = Matrix.Translation(top_pos) @ top_rot.to_4x4() @ Matrix.Rotation(math.radians(8), 4, 'X')
scale_top = 0.65

term_l = add_chaff_leaf(bm, top_matrix @ Matrix.Translation(Vector((-0.0008, 0, 0))), width=0.0055*scale_top, height=0.016*scale_top, depth=0.003*scale_top, color=lemma_base_color, color_layer=color_layer)
term_r = add_chaff_leaf(bm, top_matrix @ Matrix.Translation(Vector((0.0008, 0, 0))) @ Matrix.Rotation(math.radians(180), 4, 'Z'), width=0.0055*scale_top, height=0.016*scale_top, depth=0.003*scale_top, color=lemma_base_color, color_layer=color_layer)

top_awn_dir = (top_rot @ Vector((0, 0.02, 0.998))).normalized()
top_curve1 = (top_rot @ Vector((0.04, 0.04, 0.08))).normalized()
top_curve2 = (top_rot @ Vector((-0.04, -0.04, 0.08))).normalized()
add_awn(bm, term_l.co, top_awn_dir, length=0.052, base_rad=0.00038, color=lemma_base_color, color_layer=color_layer, curve_dir=top_curve1)
add_awn(bm, term_r.co, top_awn_dir, length=0.054, base_rad=0.00038, color=lemma_base_color, color_layer=color_layer, curve_dir=top_curve2)

# Convert BMesh to Mesh and Object
mesh = bpy.data.meshes.new("Wheat_Ear_Mesh")
bm.to_mesh(mesh)
bm.free()

mesh_obj = bpy.data.objects.new("Wheat_Ear", mesh)
bpy.context.collection.objects.link(mesh_obj)

# Create Material with Procedural Color Attribute Connection
mat = bpy.data.materials.new(name="Wheat_Gold_Green")
mat.use_nodes = True
nodes = mat.node_tree.nodes
links = mat.node_tree.links

nodes.clear()

output_node = nodes.new(type='ShaderNodeOutputMaterial')
principled = nodes.new(type='ShaderNodeBsdfPrincipled')
attr_node = nodes.new(type='ShaderNodeAttribute')
attr_node.attribute_name = "Color"

principled.inputs['Roughness'].default_value = 0.42

# Handle Subsurface inputs across Blender 5.0 versions gracefully
if 'Subsurface Weight' in principled.inputs:
    principled.inputs['Subsurface Weight'].default_value = 0.15
elif 'Subsurface' in principled.inputs:
    principled.inputs['Subsurface'].default_value = 0.15

links.new(attr_node.outputs['Color'], principled.inputs['Base Color'])
links.new(principled.outputs['BSDF'], output_node.inputs['Surface'])

mesh_obj.data.materials.append(mat)
mesh.update()
