import bpy
import bmesh
import math
import random
from mathutils import Vector, Matrix, Euler

def clear_scene():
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

def create_palmate_blade(name, length=2.5, max_width=1.2, n_tines=4, seed=0):
    """Generates a broad, flattened palmate elkhorn blade with distinct antler-like tines at the top."""
    random.seed(seed)
    bm = bmesh.new()
    
    nu = 30  # Longitudinal resolution
    nv = 24  # Circumferential resolution
    
    rings = []
    
    for i in range(nu):
        u = i / (nu - 1)
        
        # Palmate widening: starts narrow at base, expands into wide blade
        if u < 0.25:
            w = 0.22 + (max_width * 0.45 - 0.22) * (u / 0.25)
        else:
            w_factor = math.sin((u - 0.25) / 0.75 * math.pi * 0.5)
            w = max_width * (0.45 + 0.55 * w_factor)
            
        # Flattening along length
        th = 0.20 * (1.0 - 0.7 * u) + 0.035
        
        # Slight organic sweep/curve along blade axis
        z_curr = u * length
        x_drift = 0.08 * (u ** 1.6) * math.sin(seed * 0.7)
        y_drift = 0.04 * math.sin(u * math.pi)
        
        ring_verts = []
        for j in range(nv):
            angle = 2.0 * math.pi * j / nv
            cos_a = math.cos(angle)
            sin_a = math.sin(angle)
            
            w_curr = w
            pz = z_curr
            
            # Form distinct antler-like tines at upper margin (u > 0.5)
            if u > 0.5:
                u_tine = (u - 0.5) / 0.5
                # Oscillate width and height across blade width (cos_a)
                tine_wave = math.cos(n_tines * math.pi * cos_a)
                w_curr *= (1.0 + 0.25 * tine_wave * (u_tine ** 1.2))
                
                # Height modulation creates separated finger-like tips
                if tine_wave < -0.1:
                    pz -= 0.30 * length * (u_tine ** 1.5) * (-tine_wave)
                else:
                    pz += 0.12 * length * (u_tine ** 1.2) * tine_wave
            
            # Surface ruffling along thin outer edges
            ruffle = 0.02 * math.sin(6.0 * u * math.pi + angle * 2.0 + seed)
            
            px = cos_a * (w_curr * 0.5) + x_drift
            py = sin_a * (th * 0.5) + y_drift + ruffle
            
            v = bm.verts.new((px, py, pz))
            ring_verts.append(v)
            
        rings.append(ring_verts)
        
    # Connect rings with quad faces
    for i in range(nu - 1):
        r1 = rings[i]
        r2 = rings[i+1]
        for j in range(nv):
            j_next = (j + 1) % nv
            bm.faces.new((r1[j], r1[j_next], r2[j_next], r2[j]))
            
    # Cap bottom end
    v_bot_center = bm.verts.new((0, 0, 0))
    for j in range(nv):
        j_next = (j + 1) % nv
        bm.faces.new((rings[0][j_next], rings[0][j], v_bot_center))
        
    # Cap top end
    top_center_pos = sum((v.co for v in rings[-1]), Vector()) / nv
    v_top_center = bm.verts.new(top_center_pos)
    for j in range(nv):
        j_next = (j + 1) % nv
        bm.faces.new((rings[-1][j], rings[-1][j_next], v_top_center))
        
    bm.normal_update()
    
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    
    obj = bpy.data.objects.new(name, mesh)
    return obj

def create_encrusting_base(name="CoralBase", radius=1.1, height=0.35):
    """Generates an organic basal mound from which all branches emerge."""
    bm = bmesh.new()
    n_rings = 8
    n_seg = 24
    
    rings = []
    for r in range(n_rings):
        v_factor = r / (n_rings - 1)
        z = height * (1.0 - (v_factor ** 1.8))
        curr_rad = radius * (0.2 + 0.8 * (v_factor ** 0.6))
        
        ring_verts = []
        for s in range(n_seg):
            angle = 2.0 * math.pi * s / n_seg
            r_noise = 1.0 + 0.14 * math.sin(4.0 * angle + r * 0.5) + 0.08 * math.cos(6.0 * angle)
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
            
    # Cap top dome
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

def add_corallite_tubes(bm, density=0.25):
    """Scatters raised tubular corallites across faces for realistic raspy surface texture."""
    random.seed(202)
    
    candidate_faces = [f for f in bm.faces if f.calc_area() > 0.0002]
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
        
        dir_vec = (normal + Vector((0, 0, 0.25))).normalized()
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

def create_coral_material():
    """Creates material for warm sandy beige coral with subtle tan variation."""
    mat = bpy.data.materials.new(name="ElkhornCoralMaterial")
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    links = mat.node_tree.links
    
    nodes.clear()
    
    node_output = nodes.new(type='ShaderNodeOutputMaterial')
    node_output.location = (400, 0)
    
    node_bsdf = nodes.new(type='ShaderNodeBsdfPrincipled')
    node_bsdf.location = (100, 0)
    
    # Noise texture for subtle tan and beige variation
    node_noise = nodes.new(type='ShaderNodeTexNoise')
    node_noise.location = (-500, 0)
    node_noise.inputs['Scale'].default_value = 12.0
    node_noise.inputs['Detail'].default_value = 5.0
    node_noise.inputs['Roughness'].default_value = 0.65
    
    node_ramp = nodes.new(type='ShaderNodeValToRGB')
    node_ramp.location = (-250, 0)
    # Light warm sandy beige
    node_ramp.color_ramp.elements[0].color = (0.84, 0.74, 0.59, 1.0)
    # Subtle tan variation
    node_ramp.color_ramp.elements[1].color = (0.68, 0.52, 0.38, 1.0)
    
    links.new(node_noise.outputs['Color'], node_ramp.inputs['Fac'])
    links.new(node_ramp.outputs['Color'], node_bsdf.inputs['Base Color'])
    
    if 'Roughness' in node_bsdf.inputs:
        node_bsdf.inputs['Roughness'].default_value = 0.85
    if 'Subsurface Weight' in node_bsdf.inputs:
        node_bsdf.inputs['Subsurface Weight'].default_value = 0.12
    if 'Subsurface Radius' in node_bsdf.inputs:
        node_bsdf.inputs['Subsurface Radius'].default_value = (0.8, 0.6, 0.4)
        
    links.new(node_bsdf.outputs['BSDF'], node_output.inputs['Surface'])
    return mat

def build_elkhorn_coral():
    clear_scene()
    
    created_objects = []
    
    # Create central basal mound
    base_obj = create_encrusting_base("CoralBase", radius=1.0, height=0.3)
    bpy.context.collection.objects.link(base_obj)
    created_objects.append(base_obj)
    
    # Define primary sweeping palmate branches (all growing UPWARD and fanning OUTWARD)
    blade_configs = [
        # Outer major sweeping antler fan blades
        {"length": 2.7, "max_width": 1.35, "n_tines": 5, "azimuth": 0,   "tilt": 34, "roll": 12,  "pos": (0.18, 0, 0.12)},
        {"length": 2.4, "max_width": 1.10, "n_tines": 4, "azimuth": 52,  "tilt": 40, "roll": -15, "pos": (0.12, 0.14, 0.12)},
        {"length": 2.9, "max_width": 1.40, "n_tines": 6, "azimuth": 102, "tilt": 28, "roll": 8,   "pos": (-0.04, 0.18, 0.12)},
        {"length": 2.5, "max_width": 1.20, "n_tines": 4, "azimuth": 154, "tilt": 36, "roll": -12, "pos": (-0.16, 0.10, 0.12)},
        {"length": 2.8, "max_width": 1.30, "n_tines": 5, "azimuth": 205, "tilt": 32, "roll": 14,  "pos": (-0.18, -0.06, 0.12)},
        {"length": 2.3, "max_width": 1.05, "n_tines": 4, "azimuth": 255, "tilt": 42, "roll": -10, "pos": (-0.06, -0.16, 0.12)},
        {"length": 2.6, "max_width": 1.25, "n_tines": 5, "azimuth": 308, "tilt": 35, "roll": 10,  "pos": (0.10, -0.14, 0.12)},
        
        # Inner secondary palmate blades filling upper crown
        {"length": 2.0, "max_width": 0.85, "n_tines": 3, "azimuth": 25,  "tilt": 18, "roll": 6,   "pos": (0.06, 0.05, 0.20)},
        {"length": 2.1, "max_width": 0.90, "n_tines": 4, "azimuth": 128, "tilt": 20, "roll": -6,  "pos": (-0.05, 0.06, 0.20)},
        {"length": 2.0, "max_width": 0.80, "n_tines": 3, "azimuth": 230, "tilt": 16, "roll": 8,   "pos": (-0.06, -0.05, 0.20)},
        {"length": 1.8, "max_width": 0.75, "n_tines": 3, "azimuth": 320, "tilt": 22, "roll": -5,  "pos": (0.05, -0.04, 0.20)},
    ]
    
    for idx, cfg in enumerate(blade_configs):
        b_obj = create_palmate_blade(
            name=f"PalmateBlade_{idx}",
            length=cfg["length"],
            max_width=cfg["max_width"],
            n_tines=cfg["n_tines"],
            seed=idx * 23
        )
        bpy.context.collection.objects.link(b_obj)
        
        b_obj.location = Vector(cfg["pos"])
        
        # Apply Euler rotations: tilt outward around X, roll around Y, rotate azimuth around Z
        tilt_r = math.radians(cfg["tilt"])
        roll_r = math.radians(cfg["roll"])
        azim_r = math.radians(cfg["azimuth"])
        
        b_obj.rotation_mode = 'XYZ'
        b_obj.rotation_euler = Euler((tilt_r, roll_r, azim_r), 'XYZ')
        
        created_objects.append(b_obj)
        
    # Join all components into one unified coral structure
    bpy.ops.object.select_all(action='DESELECT')
    for o in created_objects:
        o.select_set(True)
        
    bpy.context.view_layer.objects.active = base_obj
    bpy.ops.object.join()
    
    coral_obj = base_obj
    coral_obj.name = "Elkhorn_Coral"
    
    # Scatter corallite details across combined mesh surface
    bm = bmesh.new()
    bm.from_mesh(coral_obj.data)
    add_corallite_tubes(bm, density=0.22)
    bm.to_mesh(coral_obj.data)
    bm.free()
    coral_obj.data.update()
    
    # Apply Smooth Shading
    for poly in coral_obj.data.polygons:
        poly.use_smooth = True
        
    # Subdivision surface for organic curvature
    subsurf = coral_obj.modifiers.new(name="Subsurf", type='SUBSURF')
    subsurf.levels = 1
    subsurf.render_levels = 2
    
    # Fine procedural noise displacement for rough granular texture
    disp_tex = bpy.data.textures.new(name="GranularTexture", type='CLOUDS')
    disp_tex.noise_scale = 0.02
    disp_tex.contrast = 1.3
    
    displace = coral_obj.modifiers.new(name="GranularDisplace", type='DISPLACE')
    displace.texture = disp_tex
    displace.strength = 0.012
    
    # Assign material
    mat = create_coral_material()
    coral_obj.data.materials.append(mat)
    
    # Ensure centered placement
    coral_obj.location = (0, 0, 0)

build_elkhorn_coral()