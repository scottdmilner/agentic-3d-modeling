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
        # Transition from rich green to lighter yellow-green up stem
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

def create_base_leaf_mesh(length=0.42, width=0.15, num_ribs=11):
    """Generate broad, deeply pleated lower leaf mesh with smooth sheathing base."""
    bm = bmesh.new()
    color_layer = bm.loops.layers.color.new("Color")
    
    seg_u = 24
    seg_v = 32
    
    grid = []
    r_sheath = 0.017  # Radius of tubular stem wrap at base
    
    for iv in range(seg_v + 1):
        v = iv / seg_v
        
        # Sheath weight: 1.0 at v=0 (fully wrapped sheath), transitioning to 0.0 by v=0.28
        if v < 0.28:
            sheath_w = (1.0 - (v / 0.28)) ** 1.5
        else:
            sheath_w = 0.0
            
        # Leaf blade width envelope along length v
        if v < 0.25:
            # Transition from sheath width to max blade width
            t_v = v / 0.25
            w_env = 0.28 + 0.72 * math.sin(t_v * math.pi * 0.5)
        else:
            t_v = (v - 0.25) / 0.75
            w_env = math.cos(t_v * math.pi * 0.5) ** 0.65
            
        w_curr = width * w_env
        
        # Longitudinal trajectory of leaf blade
        y_blade = math.sin(v * math.pi * 0.45) * length * 0.95
        z_blade = (math.sin(v * math.pi * 0.85) * 0.12 - (v ** 2) * 0.10) * (length / 0.42)
        
        row = []
        for iu in range(seg_u + 1):
            u = iu / seg_u
            u_norm = (u - 0.5) * 2.0  # -1.0 to +1.0
            
            # --- Flat / Pleated Blade Coordinates ---
            x_flat = u_norm * w_curr * 0.5
            y_flat = y_blade
            z_flat = z_blade
            
            # Pleated longitudinal accordion ribs and cupping on blade
            rib_wave = math.cos(u_norm * math.pi * num_ribs)
            rib_amp = 0.0055 * (1.0 - abs(u_norm)**1.8) * math.sin(v * math.pi)
            cupping = (u_norm ** 2) * 0.011 * math.sin(v * math.pi * 0.8)
            z_blade_detail = z_flat + (rib_wave * rib_amp + cupping) * (1.0 - sheath_w * 0.8)
            
            # --- Sheath Tubular Curved Coordinates ---
            # Smoothly wrap around central stalk at base
            max_wrap_angle = math.radians(115.0)  # Wraps ~230 degrees around stem at v=0
            angle = u_norm * max_wrap_angle
            
            x_sheath = r_sheath * math.sin(angle)
            y_sheath = r_sheath * math.cos(angle)
            z_sheath = v * length * 0.15  # Vertical rise along sheath
            
            # --- Smooth Blend between Sheath and Blade ---
            x_pos = x_flat * (1.0 - sheath_w) + x_sheath * sheath_w
            y_pos = y_flat * (1.0 - sheath_w) + y_sheath * sheath_w
            z_pos = z_blade_detail * (1.0 - sheath_w) + z_sheath * sheath_w
            
            pt = Vector((x_pos, y_pos, z_pos))
            vert = bm.verts.new(pt)
            row.append(vert)
        grid.append(row)
        
    for iv in range(seg_v):
        v_fac = (iv + 0.5) / seg_v
        for iu in range(seg_u):
            u_norm = abs(((iu + 0.5) / seg_u - 0.5) * 2.0)
            f = bm.faces.new((grid[iv][iu], grid[iv+1][iu], grid[iv+1][iu+1], grid[iv][iu+1]))
            
            # Rich leaf green fading to yellowish green at edges/ribs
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

def create_bract_unit_mesh(bract_len=0.075, bract_w=0.024):
    """Generate detailed pointed bract with nested 6-petaled star flower."""
    bm = bmesh.new()
    color_layer = bm.loops.layers.color.new("Color")
    
    seg_u = 10
    seg_v = 14
    
    # 1. Boat-shaped keeled leaf-bract
    grid = []
    for iv in range(seg_v + 1):
        v = iv / seg_v
        w_env = math.sin(math.pi * (v ** 0.5)) * (1.0 - v * 0.35)
        w_curr = bract_w * w_env
        
        y_pos = v * bract_len
        z_pos = (v ** 1.4) * 0.012
        
        row = []
        for iu in range(seg_u + 1):
            u = iu / seg_u
            u_norm = (u - 0.5) * 2.0
            
            x_pos = u_norm * w_curr * 0.5
            keel = (1.0 - abs(u_norm)) * 0.004 * math.sin(v * math.pi)
            pt = Vector((x_pos, y_pos, z_pos + keel))
            vert = bm.verts.new(pt)
            row.append(vert)
        grid.append(row)
        
    for iv in range(seg_v):
        for iu in range(seg_u):
            f = bm.faces.new((grid[iv][iu], grid[iv+1][iu], grid[iv+1][iu+1], grid[iv][iu+1]))
            v_fac = (iv + 0.5) / seg_v
            
            # Yellowish-green bract coloration
            r = 0.30 * (1 - v_fac) + 0.56 * v_fac
            g = 0.50 * (1 - v_fac) + 0.76 * v_fac
            b = 0.12 * (1 - v_fac) + 0.18 * v_fac
            for loop in f.loops:
                loop[color_layer] = (r, g, b, 1.0)
                
    # 2. Small 6-petaled star flower in axil
    flower_center = Vector((0, 0.008, 0.003))
    num_tepals = 6
    tepal_len = 0.013
    tepal_w = 0.0038
    
    for k in range(num_tepals):
        angle = k * (2.0 * math.pi / num_tepals) + math.pi / 6.0
        t_dir = Vector((math.cos(angle), math.sin(angle), 0.25)).normalized()
        t_side = Vector((-math.sin(angle), math.cos(angle), 0)).normalized()
        
        v0 = bm.verts.new(flower_center)
        v1 = bm.verts.new(flower_center + t_dir * (tepal_len * 0.5) + t_side * (tepal_w * 0.5))
        v2 = bm.verts.new(flower_center + t_dir * tepal_len)
        v3 = bm.verts.new(flower_center + t_dir * (tepal_len * 0.5) - t_side * (tepal_w * 0.5))
        f_tepal = bm.faces.new((v0, v1, v2, v3))
        
        # Bright chartreuse tepal color
        for loop in f_tepal.loops:
            loop[color_layer] = (0.60, 0.78, 0.22, 1.0)
            
        # Yellow anther dot
        stamen_tip = flower_center + t_dir * (tepal_len * 0.45) + Vector((0, 0, 0.0025))
        a_size = 0.0011
        v_a0 = bm.verts.new(stamen_tip + Vector((-a_size, -a_size, 0)))
        v_a1 = bm.verts.new(stamen_tip + Vector((a_size, -a_size, 0)))
        v_a2 = bm.verts.new(stamen_tip + Vector((0, a_size, a_size * 1.5)))
        f_anth = bm.faces.new((v_a0, v_a1, v_a2))
        
        for loop in f_anth.loops:
            loop[color_layer] = (0.86, 0.85, 0.12, 1.0)

    for f in bm.faces:
        f.smooth = True

    mesh = bpy.data.meshes.new("BractUnit")
    bm.to_mesh(mesh)
    bm.free()
    return mesh

def build_veratrum_branch():
    """Assemble stem, spreading base leaves with tubular sheath, and dense spiral bract spike."""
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
    num_base_leaves = 8
    golden_angle = 2.39996323
    
    for i in range(num_base_leaves):
        t = i / (num_base_leaves - 1)
        z = 0.04 + t * 0.22
        pos, tangent = get_stem_center_and_dir(z)
        
        theta = i * golden_angle + random.uniform(-0.08, 0.08)
        # Lower leaves droop outward and down
        tilt_out = math.radians(-38.0 + i * 4.5)
        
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
    num_bracts = 175
    z_start = 0.24
    z_end = 1.33
    
    for i in range(num_bracts):
        t = i / (num_bracts - 1)
        z = z_start + (t ** 0.94) * (z_end - z_start)
        pos, tangent = get_stem_center_and_dir(z)
        
        theta = i * golden_angle
        
        if t < 0.1:
            s_fac = 0.6 + (t / 0.1) * 0.4
        else:
            s_fac = math.sin(math.pi * ((1.0 - t) ** 0.55)) * 1.05 + 0.15
            
        s_len = s_fac * random.uniform(0.93, 1.07)
        s_w = s_fac * random.uniform(0.93, 1.07)
        scale_vec = Vector((s_w, s_len, s_fac))
        
        # Upper bracts tilt outward and transition upward near top
        tilt_out = math.radians(38.0 * (1.0 - t * 0.72))
        
        mat_transform = compute_bract_matrix(pos, tangent, theta, tilt_out, scale_vec)
        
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
    
    # Ensure origin is at base
    bpy.ops.object.select_all(action='DESELECT')
    veratrum_obj.select_set(True)

# Generate the 3D model
build_veratrum_branch()