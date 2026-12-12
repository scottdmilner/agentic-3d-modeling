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
    """Create procedural material driven by Vertex Color Attribute."""
    mat = bpy.data.materials.new(name="Veratrum_Material")
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    links = mat.node_tree.links
    nodes.clear()
    
    node_out = nodes.new(type='ShaderNodeOutputMaterial')
    node_out.location = (300, 0)
    
    node_bsdf = nodes.new(type='ShaderNodeBsdfPrincipled')
    node_bsdf.location = (0, 0)
    node_bsdf.inputs['Roughness'].default_value = 0.30
    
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

def compute_bract_matrix(pos, stem_tangent, theta, tilt_out_angle, scale_vec, stem_radius=0.0):
    """Compute transformation matrix attaching bract to stem surface with upward curve."""
    T = stem_tangent.normalized()
    R_raw = Vector((math.cos(theta), math.sin(theta), 0))
    proj = R_raw.dot(T)
    R = (R_raw - T * proj)
    if R.length < 1e-5:
        R = Vector((1, 0, 0))
    else:
        R = R.normalized()
        
    C = T.cross(R).normalized()
    
    # Position at stem circumference
    attach_pos = pos + R * (stem_radius * 0.85)
    
    rot_tilt = Matrix.Rotation(tilt_out_angle, 3, C)
    
    Y_t = rot_tilt @ R
    Z_t = rot_tilt @ T
    X_t = C
    
    mat_rot = Matrix((
        (X_t.x, Y_t.x, Z_t.x, attach_pos.x),
        (X_t.y, Y_t.y, Z_t.y, attach_pos.y),
        (X_t.z, Y_t.z, Z_t.z, attach_pos.z),
        (0,     0,     0,     1)
    ))
    
    mat_scale = Matrix.Diagonal((scale_vec.x, scale_vec.y, scale_vec.z, 1.0))
    return mat_rot @ mat_scale

def cap_ring_quads(bm, ring_verts, reverse=False):
    """Cap a 16-vertex ring with a clean 4x4 quad grid (100% quads)."""
    grid = [[None for _ in range(5)] for _ in range(5)]
    boundary_indices = [
        (0,0), (1,0), (2,0), (3,0), (4,0),
        (4,1), (4,2), (4,3), (4,4),
        (3,4), (2,4), (1,4), (0,4),
        (0,3), (0,2), (0,1)
    ]
    
    for idx, (gx, gy) in enumerate(boundary_indices):
        grid[gy][gx] = ring_verts[idx]
        
    for gy in range(1, 4):
        for gx in range(1, 4):
            u = gx / 4.0
            v = gy / 4.0
            p00 = grid[0][0].co
            p10 = grid[0][4].co
            p11 = grid[4][4].co
            p01 = grid[4][0].co
            pos = (1-u)*(1-v)*p00 + u*(1-v)*p10 + u*v*p11 + (1-u)*v*p01
            grid[gy][gx] = bm.verts.new(pos)
            
    for gy in range(4):
        for gx in range(4):
            v00 = grid[gy][gx]
            v10 = grid[gy][gx+1]
            v11 = grid[gy+1][gx+1]
            v01 = grid[gy+1][gx]
            if reverse:
                bm.faces.new((v00, v01, v11, v10))
            else:
                bm.faces.new((v00, v10, v11, v01))

def create_stem_mesh(height=1.35, base_radius=0.016, top_radius=0.003, segs_r=16, segs_h=48):
    """Generate central stem mesh with pure quad topology and quad caps."""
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
        r_col = 0.16 * (1 - t_fac) + 0.40 * t_fac
        g_col = 0.36 * (1 - t_fac) + 0.60 * t_fac
        b_col = 0.08 * (1 - t_fac) + 0.14 * t_fac
        
        for j in range(segs_r):
            j_next = (j + 1) % segs_r
            f = bm.faces.new((rings[i][j], rings[i+1][j], rings[i+1][j_next], rings[i][j_next]))
            for loop in f.loops:
                loop[color_layer] = (r_col, g_col, b_col, 1.0)
                
    cap_ring_quads(bm, rings[0], reverse=True)
    cap_ring_quads(bm, rings[-1], reverse=False)
    
    for f in bm.faces:
        for loop in f.loops:
            if not loop[color_layer]:
                loop[color_layer] = (0.2, 0.4, 0.1, 1.0)
        f.smooth = True

    mesh = bpy.data.meshes.new("StemMesh")
    bm.to_mesh(mesh)
    bm.free()
    return mesh

def create_base_leaf_mesh(length=0.45, width=0.16, num_ribs=11):
    """Generate broad, deeply pleated lower leaf mesh with regular quad topology."""
    bm = bmesh.new()
    color_layer = bm.loops.layers.color.new("Color")
    
    seg_u = 16
    seg_v = 24
    
    grid = []
    for iv in range(seg_v + 1):
        v_fac = iv / seg_v
        if v_fac < 0.15:
            w_env = (v_fac / 0.15) ** 0.8
        else:
            w_env = math.sin(math.pi * ((v_fac - 0.15) / 0.85) ** 0.6)
            
        w_env = max(0.04, w_env)
        w_curr = width * w_env
        
        y_pos = math.sin(v_fac * math.pi * 0.45) * length * 0.95
        z_pos = (math.sin(v_fac * math.pi * 0.85) * 0.10 - (v_fac ** 2) * 0.12) * (length / 0.45)
        
        row = []
        for iu in range(seg_u + 1):
            u_fac = iu / seg_u
            u_norm = (u_fac - 0.5) * 2.0
            x_pos = u_norm * w_curr * 0.5
            
            rib_wave = math.cos(u_norm * math.pi * num_ribs)
            rib_amp = 0.006 * (1.0 - abs(u_norm)**1.8) * math.sin(v_fac * math.pi)
            cupping = (u_norm ** 2) * 0.012 * math.sin(v_fac * math.pi * 0.8)
            
            pt = Vector((x_pos, y_pos, z_pos + rib_wave * rib_amp + cupping))
            vert = bm.verts.new(pt)
            row.append(vert)
        grid.append(row)
        
    for iv in range(seg_v):
        v_fac = (iv + 0.5) / seg_v
        for iu in range(seg_u):
            u_norm = abs(((iu + 0.5) / seg_u - 0.5) * 2.0)
            f = bm.faces.new((grid[iv][iu], grid[iv+1][iu], grid[iv+1][iu+1], grid[iv][iu+1]))
            
            r = 0.10 * (1 - v_fac) + 0.26 * v_fac + 0.05 * u_norm
            g = 0.32 * (1 - v_fac) + 0.52 * v_fac + 0.08 * u_norm
            b = 0.07 * (1 - v_fac) + 0.14 * v_fac
            
            for loop in f.loops:
                loop[color_layer] = (min(1.0, r), min(1.0, g), min(1.0, b), 1.0)
                
    for f in bm.faces:
        f.smooth = True

    mesh = bpy.data.meshes.new("BaseLeaf")
    bm.to_mesh(mesh)
    bm.free()
    return mesh

def create_bract_unit_mesh(bract_len=0.085, bract_w=0.045):
    """Generate wide, boat-shaped, leaf-like bract with regular quad topology."""
    bm = bmesh.new()
    color_layer = bm.loops.layers.color.new("Color")
    
    seg_u = 12
    seg_v = 16
    
    grid = []
    for iv in range(seg_v + 1):
        v_fac = iv / seg_v
        
        # Sheathing base -> wide middle -> sharp pointed tip
        if v_fac < 0.25:
            w_env = 0.45 + 0.55 * math.sin((v_fac / 0.25) * (math.pi / 2.0))
        else:
            w_env = math.cos(((v_fac - 0.25) / 0.75) * (math.pi / 2.0))
            
        w_env = max(0.04, w_env)
        w_curr = bract_w * w_env
        
        # Outward curve (Y) and upward height (Z)
        y_pos = math.sin(v_fac * math.pi * 0.8) * 0.012
        z_pos = v_fac * bract_len
        
        row = []
        for iu in range(seg_u + 1):
            u_fac = iu / seg_u
            u_norm = (u_fac - 0.5) * 2.0
            
            x_pos = u_norm * w_curr * 0.5
            
            # Concave trough hugging the stem
            cupping = (1.0 - u_norm**2) * 0.007 * math.sin(v_fac * math.pi * 0.9)
            keel = (1.0 - abs(u_norm)) * 0.0025 * math.sin(v_fac * math.pi)
            
            pt = Vector((x_pos, y_pos - cupping, z_pos + keel))
            vert = bm.verts.new(pt)
            row.append(vert)
        grid.append(row)
        
    for iv in range(seg_v):
        v_fac = (iv + 0.5) / seg_v
        for iu in range(seg_u):
            u_norm = abs(((iu + 0.5) / seg_u - 0.5) * 2.0)
            f = bm.faces.new((grid[iv][iu], grid[iv+1][iu], grid[iv+1][iu+1], grid[iv][iu+1]))
            
            r = 0.28 * (1 - v_fac) + 0.48 * v_fac + 0.05 * u_norm
            g = 0.52 * (1 - v_fac) + 0.72 * v_fac + 0.05 * u_norm
            b = 0.10 * (1 - v_fac) + 0.18 * v_fac
            
            for loop in f.loops:
                loop[color_layer] = (min(1.0, r), min(1.0, g), min(1.0, b), 1.0)
                
    for f in bm.faces:
        f.smooth = True

    mesh = bpy.data.meshes.new("BractUnit")
    bm.to_mesh(mesh)
    bm.free()
    return mesh

def build_veratrum_branch():
    """Assemble stem, spreading base leaves, and dense upward-pointing spiral bract spike."""
    clear_scene()
    
    veratrum_mat = create_veratrum_material()
    objects_to_join = []
    
    stem_height = 1.35
    base_r = 0.016
    top_r = 0.003
    
    # 1. Main Central Stem
    stem_mesh = create_stem_mesh(height=stem_height, base_radius=base_r, top_radius=top_r)
    stem_obj = bpy.data.objects.new("Stem", stem_mesh)
    bpy.context.collection.objects.link(stem_obj)
    stem_obj.data.materials.append(veratrum_mat)
    objects_to_join.append(stem_obj)
    
    # 2. Spreading Lower Leaves
    base_leaf_mesh = create_base_leaf_mesh()
    num_base_leaves = 8
    golden_angle = 2.39996323
    
    for i in range(num_base_leaves):
        t = i / (num_base_leaves - 1)
        z = 0.04 + t * 0.20
        pos, tangent = get_stem_center_and_dir(z, stem_height)
        stem_radius = base_r * (1.0 - z / stem_height) + top_r * (z / stem_height)
        
        theta = i * golden_angle + random.uniform(-0.06, 0.06)
        tilt_out = math.radians(-38.0 + i * 4.5)
        
        s_len = 0.88 + 0.30 * math.sin(t * math.pi)
        s_w = 0.88 + 0.25 * math.sin(t * math.pi)
        scale_vec = Vector((s_w, s_len, s_len))
        
        mat_transform = compute_bract_matrix(pos, tangent, theta, tilt_out, scale_vec, stem_radius)
        
        leaf_obj = bpy.data.objects.new(f"BaseLeaf_{i}", base_leaf_mesh)
        bpy.context.collection.objects.link(leaf_obj)
        leaf_obj.matrix_world = mat_transform
        leaf_obj.data.materials.append(veratrum_mat)
        objects_to_join.append(leaf_obj)
        
    # 3. Dense Upper Spiral Bract Inflorescence
    bract_unit_mesh = create_bract_unit_mesh(bract_len=0.085, bract_w=0.045)
    num_bracts = 180
    z_start = 0.22
    z_end = 1.33
    
    for i in range(num_bracts):
        t = i / (num_bracts - 1)
        z = z_start + (t ** 0.92) * (z_end - z_start)
        pos, tangent = get_stem_center_and_dir(z, stem_height)
        stem_radius = base_r * (1.0 - z / stem_height) + top_r * (z / stem_height)
        
        theta = i * golden_angle
        
        # Bract scale decreases smoothly towards tip of central spike
        s_fac = (1.0 - t * 0.65) ** 0.75
        s_len = s_fac * random.uniform(0.95, 1.05)
        s_w = s_fac * random.uniform(0.95, 1.05)
        scale_vec = Vector((s_w, s_len, s_len))
        
        # Bracts angle slightly outward/upward, overlapping tightly around the stalk
        tilt_out = math.radians(24.0 * (1.0 - t * 0.5))
        
        mat_transform = compute_bract_matrix(pos, tangent, theta, tilt_out, scale_vec, stem_radius)
        
        bract_obj = bpy.data.objects.new(f"Bract_{i}", bract_unit_mesh)
        bpy.context.collection.objects.link(bract_obj)
        bract_obj.matrix_world = mat_transform
        bract_obj.data.materials.append(veratrum_mat)
        objects_to_join.append(bract_obj)

    # Join into single cohesive final model
    for obj in objects_to_join:
        obj.select_set(True)
        
    bpy.context.view_layer.objects.active = objects_to_join[0]
    bpy.ops.object.join()
    
    veratrum_obj = bpy.context.active_object
    veratrum_obj.name = "Veratrum_Branch"
    
    bpy.ops.object.select_all(action='DESELECT')
    veratrum_obj.select_set(True)

build_veratrum_branch()