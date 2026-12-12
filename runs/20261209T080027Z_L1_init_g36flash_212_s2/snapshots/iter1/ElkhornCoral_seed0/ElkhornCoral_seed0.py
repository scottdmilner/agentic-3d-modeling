import bpy
import bmesh
import math
import random
from mathutils import Vector, Matrix, Euler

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

def create_palmate_branch(name, base_angle, length=2.8, max_width=1.2, max_thickness=0.18, n_tines=4, seed=0):
    """
    Generates an organic broad, flattened palmate elkhorn branch with smooth rounded cross-sections
    that arches upward and splits into finger-like tines at the tip.
    """
    random.seed(seed)
    bm = bmesh.new()
    
    nu = 38  # Longitudinal rings
    nv = 24  # Cross-section vertices
    
    # Pre-calculate tine centers along width axis [-0.75, 0.75]
    if n_tines <= 1:
        tine_centers = [0.0]
    else:
        tine_centers = [-0.75 + 1.5 * k / (n_tines - 1) for k in range(n_tines)]
        
    rings = []
    
    for i in range(nu):
        u = i / (nu - 1)
        
        # Sweeping arch trajectory (outward and upward curve)
        arch = math.sin(u * math.pi * 0.85)
        z_curr = u * length * 0.65 + arch * 0.4 * length
        r_dist = u * length * 0.48 + 0.06 * math.sin(u * math.pi * 2 + seed)
        ang_curr = base_angle + 0.1 * math.sin(u * math.pi * 1.4 + seed)
        
        center_pos = Vector((
            r_dist * math.cos(ang_curr),
            r_dist * math.sin(ang_curr),
            z_curr
        ))
        
        # Compute tangent along growth path
        u_next = min(1.0, u + 0.01)
        arch_n = math.sin(u_next * math.pi * 0.85)
        z_next = u_next * length * 0.65 + arch_n * 0.4 * length
        r_next = u_next * length * 0.48 + 0.06 * math.sin(u_next * math.pi * 2 + seed)
        ang_next = base_angle + 0.1 * math.sin(u_next * math.pi * 1.4 + seed)
        
        next_pos = Vector((
            r_next * math.cos(ang_next),
            r_next * math.sin(ang_next),
            z_next
        ))
        
        tangent = (next_pos - center_pos).normalized()
        if tangent.length == 0:
            tangent = Vector((0, 0, 1))
            
        up_ref = Vector((0, 0, 1))
        if abs(tangent.dot(up_ref)) > 0.95:
            up_ref = Vector((1, 0, 0))
            
        side = tangent.cross(up_ref).normalized()
        normal = side.cross(tangent).normalized()
        
        # Apply organic roll twist along path
        roll = 0.2 * math.sin(u * math.pi + seed)
        cos_r, sin_r = math.cos(roll), math.sin(roll)
        x_dir = (side * cos_r + normal * sin_r).normalized()
        y_dir = (-side * sin_r + normal * cos_r).normalized()
        
        # Width and Thickness profile (round stem at base -> broad flat palmate blade -> tapered tines)
        if u < 0.2:
            w_u = 0.32 + (max_width * 0.5 - 0.32) * (u / 0.2)
            th_u = 0.32 + (max_thickness - 0.32) * (u / 0.2)
        elif u < 0.7:
            factor = (u - 0.2) / 0.5
            w_u = max_width * (0.5 + 0.5 * math.sin(factor * math.pi * 0.5))
            th_u = max_thickness * (1.0 - 0.3 * factor)
        else:
            factor = (u - 0.7) / 0.3
            w_u = max_width * (1.0 - 0.18 * factor)
            th_u = max_thickness * 0.7 * (1.0 - 0.35 * factor)
            
        ring_verts = []
        for j in range(nv):
            v_ang = 2.0 * math.pi * j / nv
            cos_v = math.cos(v_ang)
            sin_v = math.sin(v_ang)
            
            # Smooth rounded superellipse profile (avoids sharp planar boxy edges)
            x_val = math.copysign(abs(cos_v) ** 0.85, cos_v) * (w_u * 0.5)
            y_val = sin_v * (th_u * 0.5) * (1.0 - 0.22 * (cos_v ** 2))
            
            # Bifurcating tine modulation on upper branch
            forward_shift = 0.0
            if u > 0.35:
                u_tine = (u - 0.35) / 0.65
                pos_norm = cos_v  # -1 to 1 across width
                
                tine_weights = [math.exp(-((pos_norm - c) / 0.36) ** 2) for c in tine_centers]
                max_t_w = max(tine_weights)
                
                # Valley indentation between tines
                valley_factor = 1.0 - 0.32 * (1.0 - max_t_w)
                x_val *= valley_factor
                y_val *= valley_factor
                
                forward_shift = 0.38 * (u_tine ** 1.5) * max_t_w * length * 0.25
                
            vert_pos = center_pos + x_dir * x_val + y_dir * y_val + tangent * forward_shift
            ring_verts.append(bm.verts.new(vert_pos))
            
        rings.append(ring_verts)
        
    # Connect rings into quad grid
    for i in range(nu - 1):
        r1 = rings[i]
        r2 = rings[i+1]
        for j in range(nv):
            j_next = (j + 1) % nv
            bm.faces.new((r1[j], r1[j_next], r2[j_next], r2[j]))
            
    # Cap stem base
    v_bot = bm.verts.new(sum((v.co for v in rings[0]), Vector()) / nv)
    for j in range(nv):
        j_next = (j + 1) % nv
        bm.faces.new((rings[0][j_next], rings[0][j], v_bot))
        
    # Cap tip end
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

def create_encrusting_base(name="CoralBase", radius=1.35, height=0.45):
    """Generates the solid encrusting basal mass from which all branches emerge."""
    bm = bmesh.new()
    
    n_rings = 10
    n_seg = 28
    
    rings = []
    for r in range(n_rings):
        v_factor = r / (n_rings - 1)
        z = height * (1.0 - (v_factor ** 1.6))
        curr_rad = radius * (0.25 + 0.75 * v_factor)
        
        ring_verts = []
        for s in range(n_seg):
            angle = 2.0 * math.pi * s / n_seg
            r_noise = 1.0 + 0.14 * math.sin(5.0 * angle + r * 0.4) + 0.08 * math.cos(3.0 * angle)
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

def add_corallite_tubes(bm, density=0.20):
    """Scatters small tubular corallite cups across face normals for authentic raspy coral surface texture."""
    random.seed(101)
    
    candidate_faces = [f for f in bm.faces if f.normal.z > -0.6 and f.calc_area() > 0.0002]
    num_to_sample = int(len(candidate_faces) * density)
    selected_faces = random.sample(candidate_faces, min(num_to_sample, len(candidate_faces)))
    
    tube_data = [(f.calc_center_median(), f.normal.normalized()) for f in selected_faces]
    
    c_r_base = 0.015
    c_r_top = 0.010
    c_height = 0.028
    n_sides = 6
    
    for center, normal in tube_data:
        up = Vector((0, 0, 1))
        if abs(normal.dot(up)) > 0.92:
            up = Vector((1, 0, 0))
            
        tangent = normal.cross(up).normalized()
        bitangent = tangent.cross(normal).normalized()
        
        dir_vec = (normal + Vector((0, 0, 0.3))).normalized()
        rot_mat = Matrix((tangent, bitangent, dir_vec)).transposed()
        scale = random.uniform(0.7, 1.25)
        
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
            
        v_in_bot = bm.verts.new(center + rot_mat @ Vector((0, 0, c_height * 0.25 * scale)))
        for i in range(n_sides):
            i_next = (i + 1) % n_sides
            bm.faces.new((inner_verts[i_next], inner_verts[i], v_in_bot))

def create_coral_material():
    """Creates procedural material for warm sandy beige coral with subtle tan variation."""
    mat = bpy.data.materials.new(name="ElkhornCoralMaterial")
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    links = mat.node_tree.links
    
    nodes.clear()
    
    node_output = nodes.new(type='ShaderNodeOutputMaterial')
    node_output.location = (400, 0)
    
    node_bsdf = nodes.new(type='ShaderNodeBsdfPrincipled')
    node_bsdf.location = (100, 0)
    
    node_noise = nodes.new(type='ShaderNodeTexNoise')
    node_noise.location = (-500, 0)
    node_noise.inputs['Scale'].default_value = 8.0
    node_noise.inputs['Detail'].default_value = 4.0
    node_noise.inputs['Roughness'].default_value = 0.65
    
    node_ramp = nodes.new(type='ShaderNodeValToRGB')
    node_ramp.location = (-250, 0)
    # Warm Sandy Beige
    node_ramp.color_ramp.elements[0].color = (0.84, 0.73, 0.58, 1.0)
    # Subtle Tan
    node_ramp.color_ramp.elements[1].color = (0.68, 0.52, 0.38, 1.0)
    
    links.new(node_noise.outputs[0], node_ramp.inputs[0])
    links.new(node_ramp.outputs[0], node_bsdf.inputs['Base Color'])
    
    if 'Roughness' in node_bsdf.inputs:
        node_bsdf.inputs['Roughness'].default_value = 0.88
    if 'Subsurface Weight' in node_bsdf.inputs:
        node_bsdf.inputs['Subsurface Weight'].default_value = 0.15
    if 'Subsurface Radius' in node_bsdf.inputs:
        node_bsdf.inputs['Subsurface Radius'].default_value = (0.8, 0.6, 0.4)
        
    links.new(node_bsdf.outputs['BSDF'], node_output.inputs['Surface'])
    return mat

def build_elkhorn_coral():
    clear_scene()
    
    created_objects = []
    
    # Encrusting base object
    base_obj = create_encrusting_base("CoralBase", radius=1.35, height=0.45)
    bpy.context.collection.objects.link(base_obj)
    created_objects.append(base_obj)
    
    # Radial configurations for broad palmate Elkhorn branches
    branch_configs = [
        # Major outer palmate fan blades
        {"angle": math.radians(0),   "length": 2.8, "max_width": 1.25, "n_tines": 5, "seed": 10},
        {"angle": math.radians(45),  "length": 2.5, "max_width": 1.00, "n_tines": 4, "seed": 25},
        {"angle": math.radians(90),  "length": 3.0, "max_width": 1.30, "n_tines": 5, "seed": 40},
        {"angle": math.radians(135), "length": 2.6, "max_width": 1.10, "n_tines": 4, "seed": 55},
        {"angle": math.radians(180), "length": 2.9, "max_width": 1.20, "n_tines": 5, "seed": 70},
        {"angle": math.radians(225), "length": 2.4, "max_width": 0.95, "n_tines": 3, "seed": 85},
        {"angle": math.radians(270), "length": 3.1, "max_width": 1.35, "n_tines": 6, "seed": 100},
        {"angle": math.radians(315), "length": 2.7, "max_width": 1.15, "n_tines": 4, "seed": 115},
        
        # Inner secondary palmate blades filling the crown
        {"angle": math.radians(20),  "length": 2.0, "max_width": 0.80, "n_tines": 3, "seed": 130},
        {"angle": math.radians(105), "length": 2.2, "max_width": 0.85, "n_tines": 4, "seed": 145},
        {"angle": math.radians(165), "length": 1.9, "max_width": 0.75, "n_tines": 3, "seed": 160},
        {"angle": math.radians(240), "length": 2.1, "max_width": 0.80, "n_tines": 3, "seed": 175},
        {"angle": math.radians(295), "length": 2.3, "max_width": 0.90, "n_tines": 4, "seed": 190},
    ]
    
    for idx, cfg in enumerate(branch_configs):
        b_obj = create_palmate_branch(
            name=f"PalmateBranch_{idx}",
            base_angle=cfg["angle"],
            length=cfg["length"],
            max_width=cfg["max_width"],
            max_thickness=0.18,
            n_tines=cfg["n_tines"],
            seed=cfg["seed"]
        )
        bpy.context.collection.objects.link(b_obj)
        created_objects.append(b_obj)
        
    # Join base and all branches into a single continuous coral structure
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
    add_corallite_tubes(bm, density=0.20)
    bm.to_mesh(coral_obj.data)
    bm.free()
    coral_obj.data.update()
    
    # Apply Smooth Shading across faces
    for poly in coral_obj.data.polygons:
        poly.use_smooth = True
        
    # Subdivision surface for organic curvature
    subsurf = coral_obj.modifiers.new(name="Subsurf", type='SUBSURF')
    subsurf.levels = 2
    subsurf.render_levels = 2
    
    # Procedural granular surface displacement across all faces
    disp_tex = bpy.data.textures.new(name="GranularTexture", type='CLOUDS')
    disp_tex.noise_scale = 0.025
    disp_tex.contrast = 1.2
    
    displace = coral_obj.modifiers.new(name="GranularDisplace", type='DISPLACE')
    displace.texture = disp_tex
    displace.strength = 0.012
    
    # Material assignment
    mat = create_coral_material()
    coral_obj.data.materials.append(mat)
    
    coral_obj.location = (0, 0, 0)

build_elkhorn_coral()
