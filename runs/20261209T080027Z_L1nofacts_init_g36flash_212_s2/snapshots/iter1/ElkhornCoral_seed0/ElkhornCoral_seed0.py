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

def create_tine(bm, start_pos, direction, length, r_base, r_tip, n_sides=8, seed=0):
    """Generates a finger-like tine/prong extending outward from a palmate blade tip."""
    random.seed(seed)
    n_rings = 7
    
    dir_norm = direction.normalized()
    up = Vector((0, 0, 1)) if abs(dir_norm.z) < 0.9 else Vector((1, 0, 0))
    tangent = dir_norm.cross(up).normalized()
    bitangent = tangent.cross(dir_norm).normalized()
    
    rings = []
    for r in range(n_rings):
        t = r / (n_rings - 1)
        curve_offset = tangent * (0.04 * math.sin(t * math.pi * 0.8)) + bitangent * (0.02 * (t ** 1.3))
        pos = start_pos + dir_norm * (length * t) + curve_offset
        
        rad = r_base * (1.0 - t) + r_tip * t
        rad_x = rad * 1.2
        rad_y = rad * 0.8
        
        ring_verts = []
        for s in range(n_sides):
            angle = 2.0 * math.pi * s / n_sides
            offset = tangent * (math.cos(angle) * rad_x) + bitangent * (math.sin(angle) * rad_y)
            v = bm.verts.new(pos + offset)
            ring_verts.append(v)
        rings.append(ring_verts)
        
    for r in range(n_rings - 1):
        r1 = rings[r]
        r2 = rings[r + 1]
        for s in range(n_sides):
            s_next = (s + 1) % n_sides
            bm.faces.new((r1[s], r1[s_next], r2[s_next], r2[s]))
            
    # Rounded tip cap
    tip_center = start_pos + dir_norm * (length + r_tip * 0.4)
    v_tip = bm.verts.new(tip_center)
    for s in range(n_sides):
        s_next = (s + 1) % n_sides
        bm.faces.new((rings[-1][s], rings[-1][s_next], v_tip))

def create_palmate_antler_mesh(name, length=2.8, max_width=1.4, thickness=0.24, tine_count=5, seed=0):
    """Generates a thick, broad palmate antler branch with irregular lobed tines along upper margin."""
    random.seed(seed)
    bm = bmesh.new()
    
    nu = 22  # Rings along branch length
    nv = 18  # Cross-section resolution
    
    rings = []
    
    for i in range(nu):
        u = i / (nu - 1)
        
        # Palmate expansion: thick narrow trunk at base, rapidly fanning out into broad antler blade
        if u < 0.3:
            w_factor = (u / 0.3) ** 0.85
            w = 0.38 + (max_width * 0.65 - 0.38) * w_factor
        elif u < 0.8:
            u_p = (u - 0.3) / 0.5
            w = max_width * 0.65 + (max_width * 0.35) * math.sin(u_p * math.pi * 0.85)
        else:
            u_t = (u - 0.8) / 0.2
            w = max_width * (1.0 - 0.12 * u_t)
            
        # Structural thickness: robust rounded oval, not thin flat ribbon
        th = thickness * (1.35 * (1.0 - 0.45 * u))
        
        # Upward and outward sweeping curve
        z_curr = u * length
        x_drift = 0.10 * math.sin(u * math.pi * 1.3 + seed)
        y_drift = 0.09 * (u ** 1.6)
        
        # Gentle cupping / bowl shape across blade face
        cup = 0.05 * (w / max_width) * math.sin(u * math.pi)
        
        ring_verts = []
        for j in range(nv):
            angle = 2.0 * math.pi * j / nv
            cos_a = math.cos(angle)
            sin_a = math.sin(angle)
            
            # Organic surface ruffling along blade margins
            edge_ruffle = 0.025 * (abs(cos_a) ** 2.5) * math.sin(6.0 * u * math.pi + angle + seed)
            
            px = cos_a * (w * 0.5) + x_drift
            py = sin_a * (th * 0.5) + y_drift + edge_ruffle + (cos_a ** 2) * cup
            pz = z_curr
            
            v = bm.verts.new((px, py, pz))
            ring_verts.append(v)
            
        rings.append(ring_verts)
        
    # Face lofting
    for i in range(nu - 1):
        r1 = rings[i]
        r2 = rings[i + 1]
        for j in range(nv):
            j_next = (j + 1) % nv
            bm.faces.new((r1[j], r1[j_next], r2[j_next], r2[j]))
            
    # Base cap
    v_bot = bm.verts.new((0, 0, -0.06))
    for j in range(nv):
        j_next = (j + 1) % nv
        bm.faces.new((rings[0][j_next], rings[0][j], v_bot))
        
    # Top edge tine/prong extrusions
    top_z = length
    for t_idx in range(tine_count):
        frac = (t_idx + 0.5) / tine_count
        x_pos = (frac - 0.5) * max_width * 0.82 + 0.08 * math.sin(seed + t_idx)
        y_pos = 0.09 + 0.03 * math.sin(t_idx * 2.1)
        start_pos = Vector((x_pos, y_pos, top_z))
        
        fan_angle = (frac - 0.5) * 0.75
        tine_dir = Vector((math.sin(fan_angle), 0.12 * (frac - 0.5), math.cos(fan_angle))).normalized()
        
        tine_len = random.uniform(0.45, 0.85) * (length * 0.35)
        tine_r_base = random.uniform(0.09, 0.13) * max_width
        tine_r_tip = tine_r_base * random.uniform(0.35, 0.55)
        
        create_tine(bm, start_pos, tine_dir, tine_len, tine_r_base, tine_r_tip, n_sides=8, seed=seed + t_idx * 17)

    # Side spurs along blade margins
    for side in [-1, 1]:
        if random.random() > 0.25:
            u_spur = random.uniform(0.5, 0.75)
            w_at_spur = max_width * 0.55 * side
            spur_pos = Vector((w_at_spur, 0.05, u_spur * length))
            spur_dir = Vector((side * 0.85, 0.2, 0.5)).normalized()
            create_tine(bm, spur_pos, spur_dir, length * 0.28, 0.11, 0.045, n_sides=8, seed=seed + int(side * 37))

    bm.normal_update()
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    
    return bpy.data.objects.new(name, mesh)

def create_encrusting_base(name="CoralBase", radius=1.8, height=0.65):
    """Generates the solid encrusting basal mound from which main branches originate."""
    bm = bmesh.new()
    
    n_rings = 10
    n_seg = 28
    
    rings = []
    for r in range(n_rings):
        v_factor = r / (n_rings - 1)
        z = height * (1.0 - (v_factor ** 1.6))
        curr_rad = radius * (0.35 + 0.65 * v_factor)
        
        ring_verts = []
        for s in range(n_seg):
            angle = 2.0 * math.pi * s / n_seg
            r_noise = 1.0 + 0.14 * math.sin(4.0 * angle + r * 0.4) + 0.07 * math.cos(6.0 * angle)
            x = math.cos(angle) * curr_rad * r_noise
            y = math.sin(angle) * curr_rad * r_noise
            ring_verts.append(bm.verts.new((x, y, z)))
        rings.append(ring_verts)
        
    for r in range(n_rings - 1):
        r1 = rings[r]
        r2 = rings[r + 1]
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
    
    return bpy.data.objects.new(name, mesh)

def add_corallite_tubes(bm, density=0.18):
    """Scatters tubular corallite structures across outward/upward faces."""
    random.seed(202)
    
    candidate_faces = [f for f in bm.faces if f.normal.z > -0.3 and f.calc_area() > 0.0002]
    num_to_sample = int(len(candidate_faces) * density)
    selected_faces = random.sample(candidate_faces, min(num_to_sample, len(candidate_faces)))
    
    tube_data = [(f.calc_center_median(), f.normal.normalized()) for f in selected_faces]
    
    c_r_base = 0.018
    c_r_top = 0.012
    c_height = 0.035
    n_sides = 6
    
    for center, normal in tube_data:
        up = Vector((0, 0, 1))
        if abs(normal.dot(up)) > 0.92:
            up = Vector((1, 0, 0))
            
        tangent = normal.cross(up).normalized()
        bitangent = tangent.cross(normal).normalized()
        
        # Tilt corallite slightly towards axial growth direction
        dir_vec = (normal + Vector((0, 0, 0.3))).normalized()
        rot_mat = Matrix((tangent, bitangent, dir_vec)).transposed()
        scale = random.uniform(0.75, 1.25)
        
        base_verts = []
        top_verts = []
        inner_verts = []
        
        for i in range(n_sides):
            ang = 2.0 * math.pi * i / n_sides
            ca, sa = math.cos(ang), math.sin(ang)
            
            p_base = center + rot_mat @ Vector((ca * c_r_base * scale, sa * c_r_base * scale, 0))
            p_top = center + rot_mat @ Vector((ca * c_r_top * scale, sa * c_r_top * scale, c_height * scale))
            p_inner = center + rot_mat @ Vector((ca * c_r_top * 0.55 * scale, sa * c_r_top * 0.55 * scale, c_height * 0.5 * scale))
            
            base_verts.append(bm.verts.new(p_base))
            top_verts.append(bm.verts.new(p_top))
            inner_verts.append(bm.verts.new(p_inner))
            
        for i in range(n_sides):
            i_next = (i + 1) % n_sides
            bm.faces.new((base_verts[i], base_verts[i_next], top_verts[i_next], top_verts[i]))
            bm.faces.new((top_verts[i], top_verts[i_next], inner_verts[i_next], inner_verts[i]))
            
        v_in_bot = bm.verts.new(center + rot_mat @ Vector((0, 0, c_height * 0.35 * scale)))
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
    
    # 1. Encrusting central basal mass
    base_obj = create_encrusting_base("CoralBase", radius=1.75, height=0.6)
    bpy.context.collection.objects.link(base_obj)
    created_objects.append(base_obj)
    
    # 2. Major palmate antler branches (fused broad limbs)
    antler_configs = [
        # Primary outer sweeping palmate antlers
        {"length": 2.9, "max_width": 1.50, "thickness": 0.25, "n_tines": 6, "yaw": 10,  "tilt": 42, "roll": 6,   "pos": (0.2, 0.05, 0.15)},
        {"length": 2.6, "max_width": 1.35, "thickness": 0.22, "n_tines": 5, "yaw": 65,  "tilt": 48, "roll": -10, "pos": (0.15, 0.18, 0.15)},
        {"length": 3.1, "max_width": 1.65, "thickness": 0.26, "n_tines": 7, "yaw": 120, "tilt": 38, "roll": 8,   "pos": (-0.05, 0.22, 0.15)},
        {"length": 2.7, "max_width": 1.40, "thickness": 0.23, "n_tines": 5, "yaw": 175, "tilt": 44, "roll": -8,  "pos": (-0.22, 0.08, 0.15)},
        {"length": 3.0, "max_width": 1.60, "thickness": 0.25, "n_tines": 6, "yaw": 235, "tilt": 40, "roll": 12,  "pos": (-0.15, -0.18, 0.15)},
        {"length": 2.5, "max_width": 1.30, "thickness": 0.22, "n_tines": 5, "yaw": 295, "tilt": 50, "roll": -6,  "pos": (0.12, -0.15, 0.15)},
        
        # Secondary inner filling palmate antlers
        {"length": 2.1, "max_width": 0.95, "thickness": 0.20, "n_tines": 4, "yaw": 35,  "tilt": 26, "roll": 4,   "pos": (0.06, 0.06, 0.32)},
        {"length": 2.2, "max_width": 1.05, "thickness": 0.21, "n_tines": 4, "yaw": 145, "tilt": 28, "roll": -5,  "pos": (-0.08, 0.08, 0.32)},
        {"length": 2.0, "max_width": 0.90, "thickness": 0.19, "n_tines": 3, "yaw": 265, "tilt": 24, "roll": 6,   "pos": (0.02, -0.08, 0.32)},
        
        # Interconnecting scaffold bridges fusing adjacent limbs
        {"length": 1.8, "max_width": 0.75, "thickness": 0.18, "n_tines": 3, "yaw": 90,  "tilt": 62, "roll": 15,  "pos": (0.05, 0.2, 0.45)},
        {"length": 1.7, "max_width": 0.70, "thickness": 0.17, "n_tines": 3, "yaw": 210, "tilt": 58, "roll": -12, "pos": (-0.18, -0.05, 0.45)},
    ]
    
    for idx, cfg in enumerate(antler_configs):
        a_obj = create_palmate_antler_mesh(
            name=f"PalmateAntler_{idx}",
            length=cfg["length"],
            max_width=cfg["max_width"],
            thickness=cfg["thickness"],
            tine_count=cfg["n_tines"],
            seed=idx * 23 + 5
        )
        bpy.context.collection.objects.link(a_obj)
        
        a_obj.location = Vector(cfg["pos"])
        a_obj.rotation_mode = 'ZYX'
        a_obj.rotation_euler = Euler((
            math.radians(cfg["yaw"]),
            math.radians(cfg["tilt"]),
            math.radians(cfg["roll"])
        ), 'ZYX')
        
        created_objects.append(a_obj)
        
    # Join all separate parts into single object for unified remeshing
    bpy.ops.object.select_all(action='DESELECT')
    for o in created_objects:
        o.select_set(True)
        
    bpy.context.view_layer.objects.active = base_obj
    bpy.ops.object.join()
    
    coral_obj = base_obj
    coral_obj.name = "Elkhorn_Coral"
    
    # 3. Apply Voxel Remesh to seamlessly fuse all overlapping broad branches & base into one continuous volume
    remesh_mod = coral_obj.modifiers.new(name="VoxelRemesh", type='REMESH')
    remesh_mod.mode = 'VOXEL'
    remesh_mod.voxel_size = 0.032
    remesh_mod.adaptivity = 0.0
    
    bpy.ops.object.modifier_apply(modifier=remesh_mod.name)
    
    # 4. Scatter raspy corallite tubes on the fused geometry
    bm = bmesh.new()
    bm.from_mesh(coral_obj.data)
    add_corallite_tubes(bm, density=0.18)
    bm.to_mesh(coral_obj.data)
    bm.free()
    coral_obj.data.update()
    
    # 5. Apply Smooth Shading
    for poly in coral_obj.data.polygons:
        poly.use_smooth = True
        
    # 6. Apply Subdivision Surface for organic curvature
    subsurf = coral_obj.modifiers.new(name="Subsurf", type='SUBSURF')
    subsurf.levels = 1
    subsurf.render_levels = 2
    
    # 7. Apply fine procedural Displacement modifier for granular coral skeleton texture
    disp_tex = bpy.data.textures.new(name="GranularTexture", type='CLOUDS')
    disp_tex.noise_scale = 0.025
    disp_tex.contrast = 1.2
    
    displace = coral_obj.modifiers.new(name="GranularDisplace", type='DISPLACE')
    displace.texture = disp_tex
    displace.strength = 0.012
    
    # 8. Assign material
    mat = create_coral_material()
    coral_obj.data.materials.append(mat)
    
    coral_obj.location = (0, 0, 0)

build_elkhorn_coral()
