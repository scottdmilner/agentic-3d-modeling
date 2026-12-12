import bpy
import bmesh
import math
import random
from mathutils import Vector, Matrix

random.seed(42)

def clear_scene():
    if bpy.context.active_object and bpy.context.active_object.mode != 'OBJECT':
        bpy.ops.object.mode_set(mode='OBJECT')
    bpy.ops.object.select_all(action='SELECT')
    bpy.ops.object.delete()

def create_veratrum_material():
    mat = bpy.data.materials.new(name="Veratrum_Material")
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    links = mat.node_tree.links
    nodes.clear()
    
    node_out = nodes.new(type='ShaderNodeOutputMaterial')
    node_out.location = (300, 0)
    
    node_bsdf = nodes.new(type='ShaderNodeBsdfPrincipled')
    node_bsdf.location = (0, 0)
    node_bsdf.inputs['Roughness'].default_value = 0.35
    if 'Subsurface Weight' in node_bsdf.inputs:
        node_bsdf.inputs['Subsurface Weight'].default_value = 0.1
        
    node_attr = nodes.new(type='ShaderNodeAttribute')
    node_attr.attribute_name = "Color"
    node_attr.location = (-300, 0)
    
    links.new(node_attr.outputs['Color'], node_bsdf.inputs['Base Color'])
    links.new(node_bsdf.outputs['BSDF'], node_out.inputs['Surface'])
    
    return mat

def get_stem_pos_and_dir(z, total_h=1.2):
    t = z / total_h
    wx = math.sin(t * math.pi * 2.0) * 0.012 * t
    wy = math.cos(t * math.pi * 1.5) * 0.010 * t
    pos = Vector((wx, wy, z))
    
    dz = 0.001
    t2 = (z + dz) / total_h
    wx2 = math.sin(t2 * math.pi * 2.0) * 0.012 * t2
    wy2 = math.cos(t2 * math.pi * 1.5) * 0.010 * t2
    pos2 = Vector((wx2, wy2, z + dz))
    
    tangent = (pos2 - pos).normalized()
    return pos, tangent

def compute_transform_matrix(pos, stem_tangent, theta, tilt_up_rad, scale_vec):
    T = stem_tangent.normalized()
    N_raw = Vector((math.cos(theta), math.sin(theta), 0))
    proj = N_raw.dot(T)
    N = (N_raw - T * proj).normalized()
    S = T.cross(N).normalized()
    
    rot_up = Matrix.Rotation(tilt_up_rad, 3, S)
    
    Y_axis = rot_up @ N
    Z_axis = rot_up @ T
    X_axis = S
    
    mat_rot = Matrix((
        (X_axis.x, Y_axis.x, Z_axis.x, pos.x),
        (X_axis.y, Y_axis.y, Z_axis.y, pos.y),
        (X_axis.z, Y_axis.z, Z_axis.z, pos.z),
        (0,        0,        0,        1)
    ))
    
    mat_scale = Matrix.Diagonal((scale_vec.x, scale_vec.y, scale_vec.z, 1.0))
    return mat_rot @ mat_scale

def create_stem_mesh(height=1.2, base_r=0.018, top_r=0.004, segs_r=16, segs_h=40):
    bm = bmesh.new()
    color_layer = bm.loops.layers.color.new("Color")
    
    rings = []
    for i in range(segs_h + 1):
        t = i / segs_h
        z = t * height
        r = base_r * (1.0 - t * 0.75)
        pos, _ = get_stem_pos_and_dir(z, height)
        
        ring = []
        for j in range(segs_r):
            th = j * (2.0 * math.pi / segs_r)
            x = pos.x + r * math.cos(th)
            y = pos.y + r * math.sin(th)
            ring.append(bm.verts.new((x, y, z)))
        rings.append(ring)
        
    for i in range(segs_h):
        t_fac = i / segs_h
        r_col = 0.15 * (1 - t_fac) + 0.35 * t_fac
        g_col = 0.35 * (1 - t_fac) + 0.58 * t_fac
        b_col = 0.08 * (1 - t_fac) + 0.12 * t_fac
        
        for j in range(segs_r):
            j_next = (j + 1) % segs_r
            f = bm.faces.new((rings[i][j], rings[i+1][j], rings[i+1][j_next], rings[i][j_next]))
            for loop in f.loops:
                loop[color_layer] = (r_col, g_col, b_col, 1.0)
                
    f_bot = bm.faces.new(rings[0])
    for loop in f_bot.loops:
        loop[color_layer] = (0.15, 0.35, 0.08, 1.0)
        
    for f in bm.faces:
        f.smooth = True

    mesh = bpy.data.meshes.new("StemMesh")
    bm.to_mesh(mesh)
    bm.free()
    return mesh

def create_base_leaf_mesh(length=0.35, width=0.14, ribs=9):
    bm = bmesh.new()
    color_layer = bm.loops.layers.color.new("Color")
    
    seg_u = 16
    seg_v = 24
    
    grid = []
    for iv in range(seg_v + 1):
        v = iv / seg_v
        w_env = math.sin(math.pi * (v ** 0.55)) * (1.0 - 0.2 * v)
        w_curr = width * w_env
        
        y_pos = v * length
        z_pos = (math.sin(v * math.pi * 0.7) * 0.08 - (v ** 1.8) * 0.10) * (length / 0.35)
        
        row = []
        for iu in range(seg_u + 1):
            u = iu / seg_u
            u_norm = (u - 0.5) * 2.0
            x_pos = u_norm * w_curr * 0.5
            
            rib_wave = math.cos(u_norm * math.pi * ribs)
            rib_amp = 0.005 * (1.0 - abs(u_norm)**1.5) * math.sin(v * math.pi)
            cupping = -(u_norm ** 2) * 0.015 * math.sin(v * math.pi * 0.8)
            
            pt = Vector((x_pos, y_pos, z_pos + rib_wave * rib_amp + cupping))
            row.append(bm.verts.new(pt))
        grid.append(row)
        
    for iv in range(seg_v):
        v_fac = iv / seg_v
        for iu in range(seg_u):
            u_norm = abs(((iu + 0.5) / seg_u - 0.5) * 2.0)
            f = bm.faces.new((grid[iv][iu], grid[iv+1][iu], grid[iv+1][iu+1], grid[iv][iu+1]))
            
            r = 0.10 * (1 - v_fac) + 0.28 * v_fac + 0.08 * u_norm
            g = 0.32 * (1 - v_fac) + 0.55 * v_fac + 0.10 * u_norm
            b = 0.06 * (1 - v_fac) + 0.12 * v_fac
            
            for loop in f.loops:
                loop[color_layer] = (min(1.0, r), min(1.0, g), min(1.0, b), 1.0)
                
    for f in bm.faces:
        f.smooth = True

    mesh = bpy.data.meshes.new("BaseLeaf")
    bm.to_mesh(mesh)
    bm.free()
    return mesh

def create_bract_mesh(length=0.10, width=0.045):
    """Broad, boat-shaped, pointed leaf-like bract."""
    bm = bmesh.new()
    color_layer = bm.loops.layers.color.new("Color")
    
    seg_u = 10
    seg_v = 14
    
    grid = []
    for iv in range(seg_v + 1):
        v = iv / seg_v
        # Leaf profile: narrow base, wide middle, tapering point tip
        if v < 0.2:
            w_env = (v / 0.2) ** 0.7
        else:
            w_env = (1.0 - (v - 0.2) / 0.8) ** 0.85
            
        w_curr = width * w_env
        
        y_pos = v * length
        z_pos = math.sin(v * math.pi * 0.8) * 0.015
        
        row = []
        for iu in range(seg_u + 1):
            u = iu / seg_u
            u_norm = (u - 0.5) * 2.0
            x_pos = u_norm * w_curr * 0.5
            
            # Boat keel cupping
            keel = (1.0 - abs(u_norm) ** 1.5) * 0.008 * math.sin(v * math.pi * 0.9)
            
            pt = Vector((x_pos, y_pos, z_pos - keel))
            row.append(bm.verts.new(pt))
        grid.append(row)
        
    for iv in range(seg_v):
        v_fac = iv / seg_v
        for iu in range(seg_u):
            u_norm = abs(((iu + 0.5) / seg_u - 0.5) * 2.0)
            f = bm.faces.new((grid[iv][iu], grid[iv+1][iu], grid[iv+1][iu+1], grid[iv][iu+1]))
            
            # Bright leaf-green base to vivid yellowish-green tip/margin
            r = 0.18 * (1 - v_fac) + 0.48 * v_fac + 0.08 * u_norm
            g = 0.42 * (1 - v_fac) + 0.70 * v_fac + 0.08 * u_norm
            b = 0.08 * (1 - v_fac) + 0.15 * v_fac
            
            for loop in f.loops:
                loop[color_layer] = (min(1.0, r), min(1.0, g), min(1.0, b), 1.0)
                
    for f in bm.faces:
        f.smooth = True

    mesh = bpy.data.meshes.new("BractMesh")
    bm.to_mesh(mesh)
    bm.free()
    return mesh

def build_veratrum_branch():
    clear_scene()
    
    veratrum_mat = create_veratrum_material()
    objects_to_join = []
    
    # 1. Main Stem
    stem_h = 1.25
    stem_mesh = create_stem_mesh(height=stem_h)
    stem_obj = bpy.data.objects.new("Stem", stem_mesh)
    bpy.context.collection.objects.link(stem_obj)
    stem_obj.data.materials.append(veratrum_mat)
    objects_to_join.append(stem_obj)
    
    # 2. Large Spreading Base Leaves
    base_leaf_mesh = create_base_leaf_mesh()
    num_base_leaves = 7
    golden_angle = 2.39996
    
    for i in range(num_base_leaves):
        t = i / (num_base_leaves - 1)
        z = 0.03 + t * 0.16
        pos, tangent = get_stem_pos_and_dir(z, stem_h)
        theta = i * golden_angle + random.uniform(-0.05, 0.05)
        
        # Spreading outwards and curving down
        tilt_rad = math.radians(-15.0 + i * 8.0)
        
        scale_val = 0.9 + 0.25 * math.sin(t * math.pi)
        scale_vec = Vector((scale_val, scale_val, scale_val))
        
        mat_tf = compute_transform_matrix(pos, tangent, theta, tilt_rad, scale_vec)
        
        leaf_obj = bpy.data.objects.new(f"BaseLeaf_{i}", base_leaf_mesh)
        bpy.context.collection.objects.link(leaf_obj)
        leaf_obj.matrix_world = mat_tf
        leaf_obj.data.materials.append(veratrum_mat)
        objects_to_join.append(leaf_obj)
        
    # 3. Dense Spiral Inflorescence of Overlapping Bracts
    bract_mesh = create_bract_mesh(length=0.09, width=0.042)
    num_bracts = 220
    z_start = 0.18
    z_end = 1.22
    
    for i in range(num_bracts):
        t = i / (num_bracts - 1)
        z = z_start + t * (z_end - z_start)
        pos, tangent = get_stem_pos_and_dir(z, stem_h)
        
        theta = i * golden_angle
        
        # Bracts scale down near top, but stay wide enough to overlap heavily
        if t < 0.15:
            s_factor = 0.8 + (t / 0.15) * 0.4
        else:
            s_factor = (1.0 - (t - 0.15) / 0.85) ** 0.45 * 1.2
            
        s_factor = max(0.25, s_factor)
        scale_vec = Vector((s_factor * random.uniform(0.95, 1.05),
                            s_factor * random.uniform(0.95, 1.05),
                            s_factor))
        
        # Bracts angled upwards (45° at bottom to 25° at top) to cup and overlap stalk
        tilt_up_deg = 48.0 - t * 25.0
        tilt_rad = math.radians(tilt_up_deg)
        
        mat_tf = compute_transform_matrix(pos, tangent, theta, tilt_rad, scale_vec)
        
        bract_obj = bpy.data.objects.new(f"Bract_{i}", bract_mesh)
        bpy.context.collection.objects.link(bract_obj)
        bract_obj.matrix_world = mat_tf
        bract_obj.data.materials.append(veratrum_mat)
        objects_to_join.append(bract_obj)
        
    # Join into one single mesh
    for obj in objects_to_join:
        obj.select_set(True)
    bpy.context.view_layer.objects.active = objects_to_join[0]
    bpy.ops.object.join()
    
    final_obj = bpy.context.active_object
    final_obj.name = "Veratrum_Branch"
    bpy.ops.object.select_all(action='DESELECT')
    final_obj.select_set(True)

build_veratrum_branch()