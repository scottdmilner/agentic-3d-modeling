import bpy
import bmesh
import math
import random
from mathutils import Vector, Matrix

# Set random seed for reproducible organic generation
random.seed(42)

def clear_scene():
    """Clear existing scene objects and meshes."""
    if bpy.context.active_object and bpy.context.active_object.mode != 'OBJECT':
        bpy.ops.object.mode_set(mode='OBJECT')
    bpy.ops.object.select_all(action='SELECT')
    bpy.ops.object.delete()

def create_veratrum_material():
    """Create a procedural material using Vertex Color Attribute for green to yellowish-green shading."""
    mat = bpy.data.materials.new(name="Veratrum_Material")
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    links = mat.node_tree.links
    nodes.clear()
    
    node_out = nodes.new(type='ShaderNodeOutputMaterial')
    node_out.location = (300, 0)
    
    node_bsdf = nodes.new(type='ShaderNodeBsdfPrincipled')
    node_bsdf.location = (0, 0)
    node_bsdf.inputs['Roughness'].default_value = 0.32
    
    if 'Subsurface Weight' in node_bsdf.inputs:
        node_bsdf.inputs['Subsurface Weight'].default_value = 0.15
    elif 'Subsurface' in node_bsdf.inputs:
        node_bsdf.inputs['Subsurface'].default_value = 0.15
        
    node_attr = nodes.new(type='ShaderNodeAttribute')
    node_attr.attribute_name = "Color"
    node_attr.location = (-300, 0)
    
    links.new(node_attr.outputs['Color'], node_bsdf.inputs['Base Color'])
    links.new(node_bsdf.outputs['BSDF'], node_out.inputs['Surface'])
    
    return mat

def get_stem_center_and_dir(z, height=1.35):
    """Calculate stem position and tangent vector at height z."""
    t = z / height
    wobble_x = math.sin(t * math.pi * 1.5) * 0.015 * (1.0 - (1.0 - t)**2)
    wobble_y = math.cos(t * math.pi * 1.2) * 0.012 * (1.0 - (1.0 - t)**2)
    pos = Vector((wobble_x, wobble_y, z))
    
    dz = 0.001
    t2 = (z + dz) / height
    wx2 = math.sin(t2 * math.pi * 1.5) * 0.015 * (1.0 - (1.0 - t2)**2)
    wy2 = math.cos(t2 * math.pi * 1.2) * 0.012 * (1.0 - (1.0 - t2)**2)
    pos2 = Vector((wx2, wy2, z + dz))
    
    tangent = (pos2 - pos).normalized()
    return pos, tangent

def compute_bract_matrix(pos, stem_tangent, theta, tilt_out_angle, scale_vec):
    """Compute local-to-world transformation matrix for leaves and bracts."""
    T = stem_tangent.normalized()
    R_raw = Vector((math.cos(theta), math.sin(theta), 0))
    proj = R_raw.dot(T)
    R = (R_raw - T * proj)
    if R.length < 1e-5:
        R = Vector((1, 0, 0))
    else:
        R = R.normalized()
        
    C = T.cross(R).normalized()
    
    rot_tilt = Matrix.Rotation(tilt_out_angle, 3, C)
    
    Y_t = rot_tilt @ R
    Z_t = rot_tilt @ T
    X_t = C
    
    mat_rot = Matrix((
        (X_t.x, Y_t.x, Z_t.x, pos.x),
        (X_t.y, Y_t.y, Z_t.y, pos.y),
        (X_t.z, Y_t.z, Z_t.z, pos.z),
        (0,     0,     0,     1)
    ))
    
    mat_scale = Matrix.Diagonal((scale_vec.x, scale_vec.y, scale_vec.z, 1.0))
    return mat_rot @ mat_scale

def create_stem_mesh(height=1.35, base_radius=0.016, top_radius=0.003, segs_r=24, segs_h=50):
    """Generate main central stem mesh with color gradient."""
    bm = bmesh.new()
    color_layer = bm.loops.layers.color.new("Color")
    
    rings = []
    for i in range(segs_h + 1):
        t = i / segs_h
        z = t * height
        r = base_radius * (1.0 - t) + top_radius * t
        
        pos, _ = get_stem_center_and_dir(z, height)
        
        ring = []
        for j in range(segs_r):
            theta = j * (2.0 * math.pi / segs_r)
            x = pos.x + r * math.cos(theta)
            y = pos.y + r * math.sin(theta)
            v = bm.verts.new((x, y, z))
            ring.append(v)
        rings.append(ring)
        
    for i in range(segs_h):
        t_fac = (i + 0.5) / segs_h
        r_col = 0.18 * (1 - t_fac) + 0.42 * t_fac
        g_col = 0.38 * (1 - t_fac) + 0.62 * t_fac
        b_col = 0.10 * (1 - t_fac) + 0.15 * t_fac
        
        for j in range(segs_r):
            j_next = (j + 1) % segs_r
            f = bm.faces.new((rings[i][j], rings[i+1][j], rings[i+1][j_next], rings[i][j_next]))
            for loop in f.loops:
                loop[color_layer] = (r_col, g_col, b_col, 1.0)
                
    f_bot = bm.faces.new(rings[0])
    for loop in f_bot.loops:
        loop[color_layer] = (0.18, 0.38, 0.10, 1.0)
        
    f_top = bm.faces.new(list(reversed(rings[-1])))
    for loop in f_top.loops:
        loop[color_layer] = (0.42, 0.62, 0.15, 1.0)
        
    for f in bm.faces:
        f.smooth = True

    mesh = bpy.data.meshes.new("StemMesh")
    bm.to_mesh(mesh)
    bm.free()
    return mesh

def create_base_leaf_mesh(length=0.42, width=0.16, num_ribs=11):
    """Generate broad, deeply pleated lower leaf mesh."""
    bm = bmesh.new()
    color_layer = bm.loops.layers.color.new("Color")
    
    seg_u = 20
    seg_v = 28
    
    grid = []
    for iv in range(seg_v + 1):
        v = iv / seg_v
        if v < 0.15:
            w_env = (v / 0.15) ** 0.8
        else:
            w_env = math.sin(math.pi * ((v - 0.15) / 0.85) ** 0.6)
            
        w_curr = width * w_env
        
        y_pos = math.sin(v * math.pi * 0.45) * length * 0.95
        z_pos = (math.sin(v * math.pi * 0.85) * 0.12 - (v ** 2) * 0.10) * (length / 0.42)
        
        row = []
        for iu in range(seg_u + 1):
            u = iu / seg_u
            u_norm = (u - 0.5) * 2.0
            x_pos = u_norm * w_curr * 0.5
            
            rib_wave = math.cos(u_norm * math.pi * num_ribs)
            rib_amp = 0.006 * (1.0 - abs(u_norm)**1.8) * math.sin(v * math.pi)
            cupping = (u_norm ** 2) * 0.012 * math.sin(v * math.pi * 0.8)
            
            pt = Vector((x_pos, y_pos, z_pos + rib_wave * rib_amp + cupping))
            vert = bm.verts.new(pt)
            row.append(vert)
        grid.append(row)
        
    for iv in range(seg_v):
        v_fac = (iv + 0.5) / seg_v
        for iu in range(seg_u):
            u_norm = abs(((iu + 0.5) / seg_u - 0.5) * 2.0)
            f = bm.faces.new((grid[iv][iu], grid[iv+1][iu], grid[iv+1][iu+1], grid[iv][iu+1]))
            
            r = 0.12 * (1 - v_fac) + 0.28 * v_fac + 0.06 * u_norm
            g = 0.32 * (1 - v_fac) + 0.52 * v_fac + 0.09 * u_norm
            b = 0.08 * (1 - v_fac) + 0.14 * v_fac
            
            for loop in f.loops:
                loop[color_layer] = (min(1.0, r), min(1.0, g), min(1.0, b), 1.0)
                
    for f in bm.faces:
        f.smooth = True

    mesh = bpy.data.meshes.new("BaseLeaf")
    bm.to_mesh(mesh)
    bm.free()
    return mesh

def create_bract_unit_mesh(bract_len=0.085, bract_w=0.048, num_pleats=5):
    """Generate broad, leaf-like pointed bract with pleating, cupped curve, and star flower in axil."""
    bm = bmesh.new()
    color_layer = bm.loops.layers.color.new("Color")
    
    seg_u = 12
    seg_v = 16
    
    # 1. Broad, leaf-like, pleated bract blade curving smoothly upward
    grid = []
    for iv in range(seg_v + 1):
        v = iv / seg_v
        # Broad near lower-middle, tapering to a sharp pointed tip
        w_env = math.sin(math.pi * (v ** 0.55)) * (1.0 - 0.25 * v)
        w_curr = bract_w * w_env
        
        y_pos = v * bract_len * 0.85
        z_pos = (v ** 1.5) * (bract_len * 0.38)
        
        row = []
        for iu in range(seg_u + 1):
            u = iu / seg_u
            u_norm = (u - 0.5) * 2.0
            
            x_pos = u_norm * w_curr * 0.5
            
            # Concave cupping curving around the central stem
            cupping = (u_norm ** 2) * 0.007 * (1.0 - 0.5 * v)
            
            # Fine longitudinal parallel pleats characteristic of Veratrum leaves/bracts
            pleat = math.cos(u_norm * math.pi * num_pleats) * 0.0022 * (1.0 - (u_norm**4)) * math.sin(v * math.pi)
            
            pt = Vector((x_pos, y_pos, z_pos + cupping + pleat))
            vert = bm.verts.new(pt)
            row.append(vert)
        grid.append(row)
        
    for iv in range(seg_v):
        v_fac = (iv + 0.5) / seg_v
        for iu in range(seg_u):
            u_norm = abs(((iu + 0.5) / seg_u - 0.5) * 2.0)
            f = bm.faces.new((grid[iv][iu], grid[iv+1][iu], grid[iv+1][iu+1], grid[iv][iu+1]))
            
            # Yellowish-green bract coloration (darker green at sheath base, bright yellow-green towards tip)
            r = 0.20 * (1 - v_fac) + 0.46 * v_fac + 0.07 * u_norm
            g = 0.42 * (1 - v_fac) + 0.70 * v_fac + 0.07 * u_norm
            b = 0.08 * (1 - v_fac) + 0.16 * v_fac
            for loop in f.loops:
                loop[color_layer] = (min(1.0, r), min(1.0, g), min(1.0, b), 1.0)
                
    # 2. Small 6-petaled star flower nestled in the bract axil
    flower_center = Vector((0, 0.010, 0.006))
    num_tepals = 6
    tepal_len = 0.014
    tepal_w = 0.0045
    
    for k in range(num_tepals):
        angle = k * (2.0 * math.pi / num_tepals) + math.pi / 6.0
        t_dir = Vector((math.cos(angle), math.sin(angle), 0.3)).normalized()
        t_side = Vector((-math.sin(angle), math.cos(angle), 0)).normalized()
        
        v0 = bm.verts.new(flower_center)
        v1 = bm.verts.new(flower_center + t_dir * (tepal_len * 0.5) + t_side * (tepal_w * 0.5))
        v2 = bm.verts.new(flower_center + t_dir * tepal_len)
        v3 = bm.verts.new(flower_center + t_dir * (tepal_len * 0.5) - t_side * (tepal_w * 0.5))
        f_tepal = bm.faces.new((v0, v1, v2, v3))
        
        for loop in f_tepal.loops:
            loop[color_layer] = (0.55, 0.76, 0.20, 1.0)
            
        stamen_tip = flower_center + t_dir * (tepal_len * 0.42) + Vector((0, 0, 0.002))
        a_size = 0.0012
        v_a0 = bm.verts.new(stamen_tip + Vector((-a_size, -a_size, 0)))
        v_a1 = bm.verts.new(stamen_tip + Vector((a_size, -a_size, 0)))
        v_a2 = bm.verts.new(stamen_tip + Vector((0, a_size, a_size * 1.5)))
        f_anth = bm.faces.new((v_a0, v_a1, v_a2))
        
        for loop in f_anth.loops:
            loop[color_layer] = (0.85, 0.82, 0.15, 1.0)

    for f in bm.faces:
        f.smooth = True

    mesh = bpy.data.meshes.new("BractUnit")
    bm.to_mesh(mesh)
    bm.free()
    return mesh

def build_veratrum_branch():
    """Assemble stem, spreading base leaves, and dense spiral bract spike."""
    clear_scene()
    
    veratrum_mat = create_veratrum_material()
    objects_to_join = []
    
    # Stem
    stem_mesh = create_stem_mesh(height=1.35)
    stem_obj = bpy.data.objects.new("Stem", stem_mesh)
    bpy.context.collection.objects.link(stem_obj)
    stem_obj.data.materials.append(veratrum_mat)
    objects_to_join.append(stem_obj)
    
    # Spreading Lower Leaves
    base_leaf_mesh = create_base_leaf_mesh()
    num_base_leaves = 9
    golden_angle = 2.39996323
    
    for i in range(num_base_leaves):
        t = i / (num_base_leaves - 1)
        z = 0.03 + t * 0.20
        pos, tangent = get_stem_center_and_dir(z)
        
        theta = i * golden_angle + random.uniform(-0.06, 0.06)
        tilt_out = math.radians(16.0 + i * 3.5)
        
        s_len = 0.88 + 0.32 * math.sin(t * math.pi)
        s_w = 0.88 + 0.28 * math.sin(t * math.pi)
        scale_vec = Vector((s_w, s_len, s_len))
        
        mat_transform = compute_bract_matrix(pos, tangent, theta, tilt_out, scale_vec)
        
        leaf_obj = bpy.data.objects.new(f"BaseLeaf_{i}", base_leaf_mesh)
        bpy.context.collection.objects.link(leaf_obj)
        leaf_obj.matrix_world = mat_transform
        leaf_obj.data.materials.append(veratrum_mat)
        objects_to_join.append(leaf_obj)
        
    # Dense Upper Spiral Bract Inflorescence
    bract_unit_mesh = create_bract_unit_mesh()
    num_bracts = 200
    z_start = 0.21
    z_end = 1.34
    
    for i in range(num_bracts):
        t = i / (num_bracts - 1)
        z = z_start + (t ** 0.92) * (z_end - z_start)
        pos, tangent = get_stem_center_and_dir(z)
        
        theta = i * golden_angle
        
        if t < 0.15:
            s_fac = 0.65 + (t / 0.15) * 0.45
        else:
            s_fac = (1.0 - 0.68 * (t ** 0.8)) * 1.10
            s_fac = max(0.25, s_fac)
            
        s_len = s_fac * random.uniform(0.95, 1.05)
        s_w = s_fac * random.uniform(0.95, 1.05)
        scale_vec = Vector((s_w, s_len, s_fac))
        
        # High upward tilt angle makes broad bracts hug stem and overlap densely
        tilt_out = math.radians(64.0 - 24.0 * t + random.uniform(-2.0, 2.0))
        
        mat_transform = compute_bract_matrix(pos, tangent, theta, tilt_out, scale_vec)
        
        bract_obj = bpy.data.objects.new(f"Bract_{i}", bract_unit_mesh)
        bpy.context.collection.objects.link(bract_obj)
        bract_obj.matrix_world = mat_transform
        bract_obj.data.materials.append(veratrum_mat)
        objects_to_join.append(bract_obj)

    # Join all elements into single final model
    for obj in objects_to_join:
        obj.select_set(True)
        
    bpy.context.view_layer.objects.active = objects_to_join[0]
    bpy.ops.object.join()
    
    veratrum_obj = bpy.context.active_object
    veratrum_obj.name = "Veratrum_Branch"
    
    bpy.ops.object.select_all(action='DESELECT')
    veratrum_obj.select_set(True)

# Generate the 3D model
build_veratrum_branch()
