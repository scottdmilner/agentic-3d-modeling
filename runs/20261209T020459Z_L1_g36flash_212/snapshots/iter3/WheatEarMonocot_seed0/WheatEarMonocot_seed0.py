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
    z = z_norm * 0.26  # Total height 26 cm
    
    # Graceful upward curve math
    if z < 0.08:
        x = 0.0
        y = 0.0
        dx_dz = 0.0
        dy_dz = 0.0
    else:
        factor = (z - 0.08) / 0.18
        x = 0.024 * (factor ** 1.8)
        y = 0.006 * math.sin(factor * math.pi)
        dx_dz = 0.024 * 1.8 * (factor ** 0.8) / 0.18
        dy_dz = 0.006 * math.pi * math.cos(factor * math.pi) / 0.18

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
    stem_color = (0.46, 0.50, 0.22, 1.0)  # Fresh muted green-gold
    
    for i in range(segments + 1):
        z_norm = i / segments
        pos, rot_mat, _ = get_rachis_transform(z_norm)
        
        if z_norm < 0.30:
            rad = 0.0018 * (1.0 - 0.15 * (z_norm / 0.30))
        else:
            t_head = (z_norm - 0.30) / 0.70
            rad = 0.00153 * (1.0 - 0.60 * t_head)
            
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
    """Generates a rounded, boat-shaped glume or lemma scale with depth and central keel ridge."""
    rows = 8
    cols = 6
    verts_grid = []
    
    for r in range(rows):
        v = r / (rows - 1)
        row_verts = []
        # Plump bell-curve profile along height
        w = width * math.sin(math.pi * (v ** 0.55)) * (1.0 - 0.08 * v)
        d = depth * math.sin(math.pi * (v ** 0.45))
        
        for c in range(cols):
            u = (c / (cols - 1)) - 0.5  # -0.5 to 0.5
            x = u * w
            # Rounded hull curvature
            y = d * math.cos(u * math.pi)
            # Prominent keel ridge along central spine
            if abs(u) < 0.2:
                y += depth * 0.25 * (1.0 - 0.5 * v)
            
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
            
    return verts_grid[-1][cols // 2]  # Tip vertex


def add_grain(bm, matrix, size, color_layer):
    """Generates a plump wheat kernel/grain tucked inside the floret."""
    grain_color = (0.54, 0.44, 0.19, 1.0)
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
            if math.cos(u_ang) > 0.35:  # Deep ventral crease
                y *= 0.60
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
    """Generates a slender awn (bristle) extending from the lemma tip."""
    segments = 12
    sides = 4
    prev_ring = []
    
    path_points = []
    for i in range(segments + 1):
        t = i / segments
        pos = start_pos + direction * (length * t) + curve_dir * (0.012 * (t ** 1.5))
        rad = base_rad * (1.0 - 0.90 * t)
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
                    color[2] + (0.38 - color[2]) * t,
                    1.0
                )
                for loop in f.loops:
                    loop[color_layer] = awn_color
                    
        prev_ring = ring


# 1. Build Central Rachis
build_rachis(bm, color_layer)

# 2. Build Ear Spikelets arranged Radially around Rachis
num_spikelets = 48
ear_start_norm = 0.28
ear_end_norm = 0.93

glume_base_color = (0.58, 0.54, 0.26, 1.0)
lemma_base_color = (0.64, 0.58, 0.28, 1.0)

# Golden angle spiral for uniform 3D cylindrical distribution around central stem
golden_angle = math.radians(137.508)

for i in range(num_spikelets):
    t = i / (num_spikelets - 1)
    z_norm = ear_start_norm + t * (ear_end_norm - ear_start_norm)
    pos, rot_mat, _ = get_rachis_transform(z_norm)
    
    # Radial azimuth around the rachis
    azimuth = i * golden_angle + random.uniform(-0.08, 0.08)
    
    # Envelope scaling for ear head profile (thickest in middle, tapering at top/bottom)
    if t < 0.20:
        scale = 0.55 + 0.45 * (t / 0.20)
    else:
        scale = 1.0 - 0.55 * ((t - 0.20) / 0.80) ** 1.3
    scale = max(0.35, min(1.0, scale))
    
    # Radial transform around stem
    radial_rot = Matrix.Rotation(azimuth, 4, 'Z')
    radial_offset = Matrix.Translation(Vector((0.0010, 0, 0)))
    
    # Outward/upward flare from rachis
    tilt_up = math.radians(28 - 12 * t + random.uniform(-2, 2))
    tilt_rot = Matrix.Rotation(tilt_up, 4, 'Y')
    
    sp_matrix = Matrix.Translation(pos) @ rot_mat.to_4x4() @ radial_rot @ radial_offset @ tilt_rot
    
    # Outer Glumes (Left & Right - plump boat hull shapes wrapping base of spikelet)
    g_w = 0.0062 * scale
    g_h = 0.0135 * scale
    g_d = 0.0042 * scale
    
    g_left_mat = sp_matrix @ Matrix.Translation(Vector((-0.0018 * scale, 0.0006 * scale, 0))) @ Matrix.Rotation(math.radians(-20), 4, 'Y') @ Matrix.Rotation(math.radians(-15), 4, 'Z')
    add_chaff_leaf(bm, g_left_mat, width=g_w, height=g_h, depth=g_d, color=glume_base_color, color_layer=color_layer)
    
    g_right_mat = sp_matrix @ Matrix.Translation(Vector((0.0018 * scale, -0.0006 * scale, 0))) @ Matrix.Rotation(math.radians(20), 4, 'Y') @ Matrix.Rotation(math.radians(165), 4, 'Z')
    add_chaff_leaf(bm, g_right_mat, width=g_w, height=g_h, depth=g_d, color=glume_base_color, color_layer=color_layer)
    
    # Plump Inner Florets (2-3 florets per spikelet, each with Lemma, Grain kernel, and Awn)
    l_w = 0.0055 * scale
    l_h = 0.0150 * scale
    l_d = 0.0038 * scale
    
    # Floret 1 (Left)
    l1_mat = sp_matrix @ Matrix.Translation(Vector((-0.0012 * scale, 0.0012 * scale, 0.002 * scale))) @ Matrix.Rotation(math.radians(-12), 4, 'Y')
    l1_tip = add_chaff_leaf(bm, l1_mat, width=l_w, height=l_h, depth=l_d, color=lemma_base_color, color_layer=color_layer)
    add_grain(bm, l1_mat @ Matrix.Translation(Vector((0, 0.0015*scale, 0.006*scale))), size=Vector((0.0038*scale, 0.0032*scale, 0.0085*scale)), color_layer=color_layer)
    
    awn1_dir = (sp_matrix.to_3x3() @ Vector((-0.10, 0.15, 0.98))).normalized()
    curve1_dir = (sp_matrix.to_3x3() @ Vector((0.25, 0.20, 0.15))).normalized()
    add_awn(bm, l1_tip.co, awn1_dir, length=0.055*scale, base_rad=0.0004*scale, color=lemma_base_color, color_layer=color_layer, curve_dir=curve1_dir)
    
    # Floret 2 (Right)
    l2_mat = sp_matrix @ Matrix.Translation(Vector((0.0012 * scale, -0.0004 * scale, 0.002 * scale))) @ Matrix.Rotation(math.radians(12), 4, 'Y') @ Matrix.Rotation(math.radians(170), 4, 'Z')
    l2_tip = add_chaff_leaf(bm, l2_mat, width=l_w, height=l_h, depth=l_d, color=lemma_base_color, color_layer=color_layer)
    add_grain(bm, l2_mat @ Matrix.Translation(Vector((0, 0.0015*scale, 0.006*scale))), size=Vector((0.0038*scale, 0.0032*scale, 0.0085*scale)), color_layer=color_layer)
    
    awn2_dir = (sp_matrix.to_3x3() @ Vector((0.10, -0.15, 0.98))).normalized()
    curve2_dir = (sp_matrix.to_3x3() @ Vector((-0.25, -0.20, 0.15))).normalized()
    add_awn(bm, l2_tip.co, awn2_dir, length=0.058*scale, base_rad=0.0004*scale, color=lemma_base_color, color_layer=color_layer, curve_dir=curve2_dir)

# 3. Terminal Top Spikelet Cluster
top_pos, top_rot, _ = get_rachis_transform(0.95)
scale_top = 0.40

for top_i in range(3):
    top_azimuth = top_i * (2 * math.pi / 3)
    top_matrix = Matrix.Translation(top_pos) @ top_rot.to_4x4() @ Matrix.Rotation(top_azimuth, 4, 'Z') @ Matrix.Rotation(math.radians(12), 4, 'Y')
    
    term_tip = add_chaff_leaf(bm, top_matrix, width=0.005*scale_top, height=0.014*scale_top, depth=0.0035*scale_top, color=lemma_base_color, color_layer=color_layer)
    top_awn_dir = (top_matrix.to_3x3() @ Vector((0, 0.1, 0.98))).normalized()
    top_curve = (top_matrix.to_3x3() @ Vector((0.2, 0.2, 0.1))).normalized()
    add_awn(bm, term_tip.co, top_awn_dir, length=0.045, base_rad=0.00035, color=lemma_base_color, color_layer=color_layer, curve_dir=top_curve)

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

principled.inputs['Roughness'].default_value = 0.45

# Handle Subsurface inputs across Blender 5.0 versions
if 'Subsurface Weight' in principled.inputs:
    principled.inputs['Subsurface Weight'].default_value = 0.15
elif 'Subsurface' in principled.inputs:
    principled.inputs['Subsurface'].default_value = 0.15

links.new(attr_node.outputs['Color'], principled.inputs['Base Color'])
links.new(principled.outputs['BSDF'], output_node.inputs['Surface'])

mesh_obj.data.materials.append(mat)
mesh.update()
