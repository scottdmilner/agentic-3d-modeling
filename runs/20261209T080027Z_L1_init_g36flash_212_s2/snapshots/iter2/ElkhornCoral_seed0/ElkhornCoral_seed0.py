import bpy
import bmesh
import math
import random
from mathutils import Vector, Matrix

def clear_scene():
    """Clear all existing objects and data blocks from the scene."""
    if bpy.context.object and bpy.context.object.mode != 'OBJECT':
        bpy.ops.object.mode_set(mode='OBJECT')
    bpy.ops.object.select_all(action='SELECT')
    bpy.ops.object.delete(use_global=False)
    
    for mesh in list(bpy.data.meshes):
        bpy.data.meshes.remove(mesh)
    for mat in list(bpy.data.materials):
        bpy.data.materials.remove(mat)
    for tex in list(bpy.data.textures):
        bpy.data.textures.remove(tex)

def create_palmate_branch(name, base_angle, length=2.5, max_width=1.4, max_thickness=0.14, n_tines=4, seed=0):
    """
    Generates an upright, outward-fanning flattened palmate elkhorn blade that splits
    into finger-like tines at the upper tip.
    """
    random.seed(seed)
    bm = bmesh.new()
    
    nu = 34  # Longitudinal rings along height
    nv = 24  # Cross-section vertices around blade profile
    
    # Pre-calculate tine centers across normalized width axis [-0.75, 0.75]
    if n_tines <= 1:
        tine_centers = [0.0]
    else:
        tine_centers = [-0.75 + 1.5 * k / (n_tines - 1) for k in range(n_tines)]
        
    rad_dir = Vector((math.cos(base_angle), math.sin(base_angle), 0.0))
    tang_dir = Vector((-math.sin(base_angle), math.cos(base_angle), 0.0))
    
    r_start = 0.25 + 0.08 * random.random()
    base_pos = Vector((r_start * rad_dir.x, r_start * rad_dir.y, 0.06))
    
    rings = []
    
    for i in range(nu):
        u = i / (nu - 1)
        
        # Upward and outward growth trajectory (strictly monotonic height, no downward curling)
        outward_dist = u * length * 0.42
        upward_dist = u * length * 0.85 + 0.1 * math.sin(u * math.pi)
        side_offset = 0.06 * math.sin(u * math.pi * 1.5 + seed)
        
        center_pos = base_pos + rad_dir * outward_dist + tang_dir * side_offset + Vector((0, 0, upward_dist))
        
        # Tangent vector along growth path
        u_next = min(1.0, u + 0.02)
        out_next = u_next * length * 0.42
        up_next = u_next * length * 0.85 + 0.1 * math.sin(u_next * math.pi)
        side_next = 0.06 * math.sin(u_next * math.pi * 1.5 + seed)
        next_pos = base_pos + rad_dir * out_next + tang_dir * side_next + Vector((0, 0, up_next))
        
        tangent = (next_pos - center_pos).normalized()
        if tangent.length == 0:
            tangent = Vector((0, 0, 1))
            
        # Blade width vector: oriented tangentially to fan outward in a broad blade
        w_dir = tang_dir - tangent * (tang_dir.dot(tangent))
        if w_dir.length < 1e-4:
            w_dir = Vector((1, 0, 0)) - tangent * tangent.x
        w_dir.normalize()
        
        # Blade thickness vector: perpendicular to width and tangent
        n_dir = tangent.cross(w_dir).normalized()
        
        # Width & thickness profile (narrow round base -> broad flat blade paddle -> tapered tines)
        if u < 0.2:
            w_u = 0.35 + (max_width * 0.55 - 0.35) * (u / 0.2)
            th_u = max_thickness * (1.25 - 0.25 * (u / 0.2))
        elif u < 0.75:
            factor = (u - 0.2) / 0.55
            w_u = max_width * (0.55 + 0.45 * math.sin(factor * math.pi * 0.5))
            th_u = max_thickness * (1.0 - 0.3 * factor)
        else:
            factor = (u - 0.75) / 0.25
            w_u = max_width * (1.0 - 0.12 * factor)
            th_u = max_thickness * 0.7 * (1.0 - 0.25 * factor)
            
        ring_verts = []
        for j in range(nv):
            phi = 2.0 * math.pi * j / nv
            cos_p = math.cos(phi)
            sin_p = math.sin(phi)
            
            x_norm = cos_p  # -1 to 1 across blade width
            
            # Tine modulation on upper blade portion (u > 0.4)
            fwd_shift = 0.0
            valley_pinch = 1.0
            
            if u > 0.4:
                u_tine = (u - 0.4) / 0.6
                tine_weights = [math.exp(-((x_norm - c) / 0.22) ** 2) for c in tine_centers]
                max_t_w = max(tine_weights)
                
                # Forward extension along growth tangent for finger tips
                fwd_shift = (u_tine ** 1.3) * max_t_w * 0.35 * length
                
                # Pinch thickness between tines to form distinct finger lobes
                if u > 0.55:
                    valley_pinch = 0.35 + 0.65 * max_t_w
            
            x_val = cos_p * (w_u * 0.5)
            y_val = sin_p * (th_u * 0.5) * valley_pinch
            
            vert_pos = center_pos + w_dir * x_val + n_dir * y_val + tangent * fwd_shift
            ring_verts.append(bm.verts.new(vert_pos))
            
        rings.append(ring_verts)
        
    # Connect rings into quad grid
    for i in range(nu - 1):
        r1 = rings[i]
        r2 = rings[i+1]
        for j in range(nv):
            j_next = (j + 1) % nv
            bm.faces.new((r1[j], r1[j_next], r2[j_next], r2[j]))
            
    # Cap bottom ring
    v_bot = bm.verts.new(sum((v.co for v in rings[0]), Vector()) / nv)
    for j in range(nv):
        j_next = (j + 1) % nv
        bm.faces.new((rings[0][j_next], rings[0][j], v_bot))
        
    # Cap top tip ring
    v_top = bm.verts.new(sum((v.co for v in rings[-1]), Vector()) / nv)
    for j in range(nv):
        j_next = (j + 1) % nv
        bm.faces.new((rings[-1][j], rings[-1][j_next], v_top))
        
    bm.normal_update()
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    
    obj = bpy.data.objects.new(name, mesh)
    return obj

def create_encrusting_base(name="CoralBase", radius=0.8, height=0.18):
    """Generates a compact, low-profile encrusting basal mass integrated smoothly with the branches."""
    bm = bmesh.new()
    
    n_rings = 7
    n_seg = 24
    
    rings = []
    for r in range(n_rings):
        v_factor = r / (n_rings - 1)
        z = height * (1.0 - (v_factor ** 1.8))
        curr_rad = radius * (0.25 + 0.75 * v_factor)
        
        ring_verts = []
        for s in range(n_seg):
            angle = 2.0 * math.pi * s / n_seg
            r_noise = 1.0 + 0.08 * math.sin(4.0 * angle + r * 0.5)
            x = math.cos(angle) * curr_rad * r_noise
            y = math.sin(angle) * curr_rad * r_noise
            ring_verts.append(bm.verts.new((x, y, z)))
        rings.append(ring_verts)
        
    for r in range(n_rings - 1):
        r1 = rings[r]
        r2 = rings[r+1]
        for s in range(n_seg):
            s_next = (s + 1) % n_seg
            bm.faces.new((r1[s], r1[s_next], r2[s_next], r2[s]))
            
    top_center = bm.verts.new((0, 0, height))
    for s in range(n_seg):
        s_next = (s + 1) % n_seg
        bm.faces.new((rings[0][s], rings[0][s_next], top_center))
        
    bm.normal_update()
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    
    obj = bpy.data.objects.new(name, mesh)
    return obj

def add_corallite_tubes(bm, density=0.14):
    """Scatters small tubular corallites across face normals for authentic raspy coral surface texture."""
    random.seed(42)
    
    candidate_faces = [f for f in bm.faces if f.normal.z > -0.6 and f.calc_area() > 0.00015]
    num_to_sample = int(len(candidate_faces) * density)
    selected_faces = random.sample(candidate_faces, min(num_to_sample, len(candidate_faces)))
    
    tube_data = [(f.calc_center_median(), f.normal.normalized()) for f in selected_faces]
    
    c_r_base = 0.013
    c_r_top = 0.009
    c_height = 0.022
    n_sides = 6
    
    for center, normal in tube_data:
        up = Vector((0, 0, 1))
        if abs(normal.dot(up)) > 0.92:
            up = Vector((1, 0, 0))
            
        tangent = normal.cross(up).normalized()
        bitangent = tangent.cross(normal).normalized()
        
        dir_vec = (normal + Vector((0, 0, 0.25))).normalized()
        rot_mat = Matrix((tangent, bitangent, dir_vec)).transposed()
        scale = random.uniform(0.75, 1.2)
        
        base_verts = []
        top_verts = []
        inner_verts = []
        
        for i in range(n_sides):
            ang = 2.0 * math.pi * i / n_sides
            ca, sa = math.cos(ang), math.sin(ang)
            
            p_base = center + rot_mat @ Vector((ca * c_r_base * scale, sa * c_r_base * scale, 0))
            p_top = center + rot_mat @ Vector((ca * c_r_top * scale, sa * c_r_top * scale, c_height * scale))
            p_inner = center + rot_mat @ Vector((ca * c_r_top * 0.5 * scale, sa * c_r_top * 0.5 * scale, c_height * 0.4 * scale))
            
            base_verts.append(bm.verts.new(p_base))
            top_verts.append(bm.verts.new(p_top))
            inner_verts.append(bm.verts.new(p_inner))
            
        for i in range(n_sides):
            i_next = (i + 1) % n_sides
            bm.faces.new((base_verts[i], base_verts[i_next], top_verts[i_next], top_verts[i]))
            bm.faces.new((top_verts[i], top_verts[i_next], inner_verts[i_next], inner_verts[i]))
            
        v_in_bot = bm.verts.new(center + rot_mat @ Vector((0, 0, c_height * 0.2 * scale)))
        for i in range(n_sides):
            i_next = (i + 1) % n_sides
            bm.faces.new((inner_verts[i_next], inner_verts[i], v_in_bot))

def build_elkhorn_coral():
    clear_scene()
    
    created_objects = []
    
    # Compact encrusting base object
    base_obj = create_encrusting_base("CoralBase", radius=0.8, height=0.18)
    bpy.context.collection.objects.link(base_obj)
    created_objects.append(base_obj)
    
    # Radial configurations for broad palmate Elkhorn branches spreading outward and upward
    branch_configs = [
        # Primary outer broad palmate blades
        {"angle": math.radians(0),   "length": 2.5, "max_width": 1.40, "n_tines": 4, "seed": 10},
        {"angle": math.radians(65),  "length": 2.7, "max_width": 1.55, "n_tines": 5, "seed": 25},
        {"angle": math.radians(135), "length": 2.4, "max_width": 1.30, "n_tines": 4, "seed": 40},
        {"angle": math.radians(205), "length": 2.8, "max_width": 1.60, "n_tines": 5, "seed": 55},
        {"angle": math.radians(275), "length": 2.6, "max_width": 1.45, "n_tines": 4, "seed": 70},
        
        # Secondary inner palmate blades filling the crown structure
        {"angle": math.radians(35),  "length": 1.9, "max_width": 0.95, "n_tines": 3, "seed": 85},
        {"angle": math.radians(170), "length": 2.0, "max_width": 1.05, "n_tines": 3, "seed": 100},
        {"angle": math.radians(315), "length": 1.8, "max_width": 0.90, "n_tines": 3, "seed": 115},
    ]
    
    for idx, cfg in enumerate(branch_configs):
        b_obj = create_palmate_branch(
            name=f"PalmateBranch_{idx}",
            base_angle=cfg["angle"],
            length=cfg["length"],
            max_width=cfg["max_width"],
            max_thickness=0.14,
            n_tines=cfg["n_tines"],
            seed=cfg["seed"]
        )
        bpy.context.collection.objects.link(b_obj)
        created_objects.append(b_obj)
        
    # Join base and all broad branches into a single continuous coral structure
    bpy.ops.object.select_all(action='DESELECT')
    for o in created_objects:
        o.select_set(True)
        
    bpy.context.view_layer.objects.active = base_obj
    bpy.ops.object.join()
    
    coral_obj = base_obj
    coral_obj.name = "Elkhorn_Coral"
    
    # Scatter tubular corallites on surface
    bm = bmesh.new()
    bm.from_mesh(coral_obj.data)
    add_corallite_tubes(bm, density=0.14)
    bm.to_mesh(coral_obj.data)
    bm.free()
    coral_obj.data.update()
    
    # Apply Smooth Shading
    for poly in coral_obj.data.polygons:
        poly.use_smooth = True
        
    # Subdivision surface modifier for smooth organic blade curvature
    subsurf = coral_obj.modifiers.new(name="Subsurf", type='SUBSURF')
    subsurf.levels = 2
    subsurf.render_levels = 2
    
    # Procedural granular surface displacement modifier
    disp_tex = bpy.data.textures.new(name="GranularTexture", type='CLOUDS')
    disp_tex.noise_scale = 0.02
    disp_tex.contrast = 1.15
    
    displace = coral_obj.modifiers.new(name="GranularDisplace", type='DISPLACE')
    displace.texture = disp_tex
    displace.strength = 0.012
    
    coral_obj.location = (0, 0, 0)

build_elkhorn_coral()
