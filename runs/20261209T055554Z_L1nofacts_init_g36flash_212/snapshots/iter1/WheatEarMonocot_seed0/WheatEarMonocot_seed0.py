import bpy
import bmesh
import math
import random
from mathutils import Vector, Matrix

# Clear existing objects in scene
for obj in list(bpy.data.objects):
    bpy.data.objects.remove(obj, do_unlink=True)

# Set random seed for natural subtle variations
random.seed(101)

# Create new BMesh for procedural assembly
bm = bmesh.new()
color_layer = bm.loops.layers.color.new("Color")

def get_rachis_transform(z_norm):
    """Calculates position, rotation matrix, and tangent for the curved rachis (stem)."""
    total_h = 0.26  # Total height 26 cm
    z = z_norm * total_h
    
    # Graceful upward curve
    if z < 0.07:
        x = 0.0
        y = 0.0
        dx_dz = 0.0
        dy_dz = 0.0
    else:
        t = (z - 0.07) / (total_h - 0.07)
        x = 0.018 * (t ** 1.6)
        y = 0.006 * math.sin(t * math.pi)
        dx_dz = 0.018 * 1.6 * (t ** 0.6) / (total_h - 0.07)
        dy_dz = 0.006 * math.pi * math.cos(t * math.pi) / (total_h - 0.07)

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
    sides = 12
    prev_ring = []
    stem_color = (0.42, 0.48, 0.22, 1.0)  # Fresh muted green-gold
    
    for i in range(segments + 1):
        z_norm = i / segments
        pos, rot_mat, _ = get_rachis_transform(z_norm)
        
        if z_norm < 0.30:
            rad = 0.0018 * (1.0 - 0.1 * (z_norm / 0.30))
        else:
            rad = 0.0016 * (1.0 - 0.5 * ((z_norm - 0.30) / 0.70))
            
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


def create_chaff_shell(bm, matrix, width, height, depth, color, color_layer):
    """Generates a curved boat-shaped 3D shell for glumes and lemmas."""
    rows = 8
    cols = 6
    verts_grid = []
    
    for r in range(rows):
        v = r / (rows - 1)
        # Width profile (widest in lower-middle)
        w = width * math.sin(math.pi * (v ** 0.6))
        # Deep boat-hull curvature
        d = depth * math.sin(math.pi * (v ** 0.5))
        
        row_verts = []
        for c in range(cols):
            u_norm = (c / (cols - 1)) - 0.5  # -0.5 to 0.5
            x = u_norm * 2.0 * w
            # Parabolic curve creates convex boat hull
            y = d * (1.0 - 4.0 * (u_norm ** 2))
            if y < 0:
                y = 0.0
            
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
            
    return verts_grid[-1][cols // 2]  # Return tip vertex for awn attachment


def create_wheat_kernel(bm, matrix, length, width, thickness, color_layer):
    """Generates a bulbous 3D wheat grain kernel featuring a central ventral crease."""
    kernel_color = (0.55, 0.45, 0.20, 1.0)  # Golden grain color
    
    rings = 8
    cols = 10
    vert_rings = []
    
    for r in range(1, rings):
        v_frac = r / rings
        v_angle = v_frac * math.pi
        z = (v_frac - 0.5) * length
        
        # Plump belly factor
        rad_scale = math.sin(v_angle) ** 0.65
        
        ring = []
        for c in range(cols):
            u_angle = (c / cols) * 2 * math.pi
            
            # Base ellipsoid coordinates
            x = (width * 0.5) * rad_scale * math.cos(u_angle)
            y = (thickness * 0.5) * rad_scale * math.sin(u_angle)
            
            # Ventral crease indentation along front (y > 0)
            if math.sin(u_angle) > 0.1:
                indent = 1.0 - 0.45 * math.exp(-12.0 * (math.cos(u_angle) ** 2))
                x *= indent
                y *= indent * 0.75
                
            local_p = Vector((x, y, z))
            world_p = matrix @ local_p
            vert = bm.verts.new(world_p)
            ring.append(vert)
        vert_rings.append(ring)
        
    top_p = matrix @ Vector((0, 0, length * 0.5))
    bot_p = matrix @ Vector((0, 0, -length * 0.5))
    top_v = bm.verts.new(top_p)
    bot_v = bm.verts.new(bot_p)
    
    # Cap top
    for c in range(cols):
        c_next = (c + 1) % cols
        f = bm.faces.new((top_v, vert_rings[0][c], vert_rings[0][c_next]))
        f.smooth = True
        for loop in f.loops:
            loop[color_layer] = kernel_color
            
    # Body rings
    for r in range(len(vert_rings) - 1):
        for c in range(cols):
            c_next = (c + 1) % cols
            v1 = vert_rings[r][c]
            v2 = vert_rings[r+1][c]
            v3 = vert_rings[r+1][c_next]
            v4 = vert_rings[r][c_next]
            f = bm.faces.new((v1, v2, v3, v4))
            f.smooth = True
            for loop in f.loops:
                loop[color_layer] = kernel_color
                
    # Cap bottom
    last_ring = vert_rings[-1]
    for c in range(cols):
        c_next = (c + 1) % cols
        f = bm.faces.new((bot_v, last_ring[c_next], last_ring[c]))
        f.smooth = True
        for loop in f.loops:
            loop[color_layer] = kernel_color


def add_awn_bristle(bm, start_pos, dir_vec, length, base_rad, color_layer):
    """Generates a slender, upward-sweeping awn bristle extending from lemma tip."""
    segments = 10
    sides = 4
    prev_ring = []
    
    base_color = (0.65, 0.58, 0.28, 1.0)
    tip_color = (0.78, 0.72, 0.40, 1.0)
    
    # Gentle outward curvature vector
    curve_offset = Vector((dir_vec.x * 0.15, dir_vec.y * 0.15, 0.05)).normalized()
    
    path = []
    for i in range(segments + 1):
        t = i / segments
        pos = start_pos + dir_vec * (length * t) + curve_offset * (0.012 * (t ** 1.5))
        rad = base_rad * ((1.0 - t) ** 0.8)
        path.append((pos, rad, t))
        
    for i, (pos, rad, t) in enumerate(path):
        if i < segments:
            tangent = (path[i+1][0] - pos).normalized()
        else:
            tangent = (pos - path[i-1][0]).normalized()
            
        up = Vector((0, 0, 1))
        if abs(tangent.dot(up)) > 0.95:
            normal = Vector((1, 0, 0))
        else:
            normal = tangent.cross(up).normalized()
        binormal = tangent.cross(normal).normalized()
        
        ring = []
        for s in range(sides):
            ang = (s / sides) * 2 * math.pi + math.pi/4
            offset = (normal * math.cos(ang) + binormal * math.sin(ang)) * rad
            v = bm.verts.new(pos + offset)
            ring.append(v)
            
        if prev_ring:
            curr_col = (
                base_color[0] + (tip_color[0] - base_color[0]) * t,
                base_color[1] + (tip_color[1] - base_color[1]) * t,
                base_color[2] + (tip_color[2] - base_color[2]) * t,
                1.0
            )
            for s in range(sides):
                s_next = (s + 1) % sides
                f = bm.faces.new((prev_ring[s], prev_ring[s_next], ring[s_next], ring[s]))
                f.smooth = True
                for loop in f.loops:
                    loop[color_layer] = curr_col
                    
        prev_ring = ring


# 1. Build Central Rachis
build_rachis(bm, color_layer)

# 2. Build Dense 3D Cylindrical Ear with Overlapping Spikelets
num_layers = 22
ear_start = 0.30
ear_end = 0.95

glume_color = (0.58, 0.52, 0.24, 1.0)  # Muted green-gold chaff
lemma_color = (0.64, 0.56, 0.26, 1.0)

for layer in range(num_layers):
    t_layer = layer / (num_layers - 1)
    z_norm = ear_start + t_layer * (ear_end - ear_start)
    pos, rot_mat, stem_tangent = get_rachis_transform(z_norm)
    
    # Profile envelope (full belly in middle, tapered ends)
    if t_layer < 0.20:
        envelope = 0.6 + 0.4 * (t_layer / 0.20)
    else:
        envelope = 1.0 - 0.6 * ((t_layer - 0.20) / 0.80) ** 1.3
    envelope = max(0.35, min(1.0, envelope))
    
    # Staggered 4-column arrangement around central axis (90-degree offset per layer)
    base_rot_z = (layer % 2) * (math.pi / 2.0)
    
    for side in range(2):
        angle = base_rot_z + side * math.pi + random.uniform(-0.06, 0.06)
        
        # Radial vector around Z-axis forming full cylindrical volume
        radial_dir = Vector((math.cos(angle), math.sin(angle), 0.0))
        radial_world = rot_mat @ radial_dir
        
        # Upward tilt angle (spikelets overlap upward like shingles)
        tilt_up = math.radians(35 - 12 * t_layer)
        
        # Build local orientation matrix for spikelet
        z_axis = (rot_mat @ Vector((0, 0, 1)) * math.cos(tilt_up) + radial_world * math.sin(tilt_up)).normalized()
        x_axis = radial_world.cross(z_axis).normalized()
        y_axis = z_axis.cross(x_axis).normalized()
        
        sp_rot = Matrix((
            (x_axis.x, y_axis.x, z_axis.x),
            (x_axis.y, y_axis.y, z_axis.y),
            (x_axis.z, y_axis.z, z_axis.z)
        )).to_4x4()
        
        sp_pos = pos + radial_world * (0.0018 * envelope)
        sp_mat = Matrix.Translation(sp_pos) @ sp_rot
        
        # Outer Glumes (Boat-shaped protective scales on sides of spikelet)
        g_w = 0.0040 * envelope
        g_h = 0.0100 * envelope
        g_d = 0.0025 * envelope
        
        g1_mat = sp_mat @ Matrix.Translation(Vector((-0.0015 * envelope, 0, 0))) @ Matrix.Rotation(math.radians(-12), 4, 'Y')
        create_chaff_shell(bm, g1_mat, width=g_w, height=g_h, depth=g_d, color=glume_color, color_layer=color_layer)
        
        g2_mat = sp_mat @ Matrix.Translation(Vector((0.0015 * envelope, 0, 0))) @ Matrix.Rotation(math.radians(12), 4, 'Y') @ Matrix.Rotation(math.radians(180), 4, 'Z')
        create_chaff_shell(bm, g2_mat, width=g_w, height=g_h, depth=g_d, color=glume_color, color_layer=color_layer)
        
        # Inner Florets (Plump 3D Wheat Kernels tucked inside Lemma scales)
        floret_count = 2
        for f in range(floret_count):
            f_side = -1 if f == 0 else 1
            f_offset_x = 0.0010 * envelope * f_side
            f_offset_z = 0.0012 * envelope
            
            floret_mat = sp_mat @ Matrix.Translation(Vector((f_offset_x, 0.0005 * envelope, f_offset_z))) @ Matrix.Rotation(math.radians(f_side * -8), 4, 'Y')
            
            # Bulbous 3D Grain Kernel
            k_len = 0.0065 * envelope
            k_wid = 0.0032 * envelope
            k_thk = 0.0030 * envelope
            k_mat = floret_mat @ Matrix.Translation(Vector((0, 0.0012 * envelope, k_len * 0.45))) @ Matrix.Rotation(math.radians(180), 4, 'Y')
            create_wheat_kernel(bm, k_mat, length=k_len, width=k_wid, thickness=k_thk, color_layer=color_layer)
            
            # Outer Lemma chaff scale
            lemma_tip = create_chaff_shell(bm, floret_mat, width=0.0036*envelope, height=0.0115*envelope, depth=0.0024*envelope, color=lemma_color, color_layer=color_layer)
            
            # Long upward-pointing Awn bristle
            awn_dir = (z_axis + radial_world * 0.25 + Vector((f_side * 0.15, 0, 0))).normalized()
            awn_len = (0.055 + random.uniform(-0.005, 0.005)) * (0.5 + 0.5 * envelope)
            add_awn_bristle(bm, lemma_tip.co, awn_dir, length=awn_len, base_rad=0.00038*envelope, color_layer=color_layer)

# 3. Terminal Tip Spikelet Cluster
top_pos, top_rot, _ = get_rachis_transform(0.97)
top_mat = Matrix.Translation(top_pos) @ top_rot.to_4x4()
top_scale = 0.4

term_tip1 = create_chaff_shell(bm, top_mat @ Matrix.Translation(Vector((-0.0006, 0, 0))), width=0.003*top_scale, height=0.009*top_scale, depth=0.002*top_scale, color=lemma_color, color_layer=color_layer)
term_tip2 = create_chaff_shell(bm, top_mat @ Matrix.Translation(Vector((0.0006, 0, 0))) @ Matrix.Rotation(math.radians(180), 4, 'Z'), width=0.003*top_scale, height=0.009*top_scale, depth=0.002*top_scale, color=lemma_color, color_layer=color_layer)

top_dir = (top_rot @ Vector((0, 0.1, 0.98))).normalized()
add_awn_bristle(bm, term_tip1.co, top_dir, length=0.040, base_rad=0.0003, color_layer=color_layer)
add_awn_bristle(bm, term_tip2.co, top_dir, length=0.042, base_rad=0.0003, color_layer=color_layer)

# Convert BMesh to Mesh and Object
mesh = bpy.data.meshes.new("Wheat_Ear_Mesh")
bm.to_mesh(mesh)
bm.free()

mesh_obj = bpy.data.objects.new("Wheat_Ear", mesh)
bpy.context.collection.objects.link(mesh_obj)

# Material with Procedural Color Attribute Connection
mat = bpy.data.materials.new(name="Wheat_Muted_Gold")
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