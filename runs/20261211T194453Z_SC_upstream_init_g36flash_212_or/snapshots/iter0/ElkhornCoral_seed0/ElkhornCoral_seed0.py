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

def create_palmate_blade(name, length=2.6, max_width=0.9, n_tines=4, seed=0):
    """Generates a single broad, flattened palmate elkhorn blade with lobed/tined upper margins."""
    random.seed(seed)
    bm = bmesh.new()
    
    nu = 32  # Length resolution
    nv = 20  # Cross-section resolution
    
    rings = []
    
    for i in range(nu):
        u = i / (nu - 1)
        
        # Palmate expansion: narrow base, wide middle/upper section
        if u < 0.6:
            w_factor = math.sin(u / 0.6 * math.pi / 2.0)
            w = 0.16 + (max_width - 0.16) * w_factor
        else:
            u_top = (u - 0.6) / 0.4
            w = max_width * (1.0 - 0.12 * u_top)
            
        # Blade flattens significantly along length
        th = 0.15 * (1.0 - 0.6 * u) + 0.025
        
        # Upward and outward sweeping curve
        z_curr = u * length + 0.22 * (u ** 1.8)
        
        # Slight organic sway/drift along length
        x_drift = 0.07 * math.sin(u * math.pi * 1.5 + seed)
        y_drift = 0.04 * (1.0 - math.cos(u * math.pi))
        
        ring_verts = []
        for j in range(nv):
            angle = 2.0 * math.pi * j / nv
            cos_a = math.cos(angle)
            sin_a = math.sin(angle)
            
            w_curr = w
            # Form distinct tines/fingers at the blade margin
            if u > 0.5:
                u_tine = (u - 0.5) / 0.5
                tine_pattern = math.cos(n_tines * math.pi * cos_a)
                w_curr *= (1.0 + 0.3 * tine_pattern * (u_tine ** 1.3))
            
            # Surface ruffling along thin edges
            edge_factor = abs(cos_a) ** 2
            ruffle = 0.025 * edge_factor * math.sin(7.0 * u * math.pi + angle * 2.0 + seed)
            
            px = cos_a * (w_curr * 0.5) + x_drift
            py = sin_a * (th * 0.5) + y_drift + ruffle
            pz = z_curr
            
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
            
    # Cap bottom end with triangle fan
    v_bot_center = bm.verts.new((0, 0, 0))
    for j in range(nv):
        j_next = (j + 1) % nv
        bm.faces.new((rings[0][j_next], rings[0][j], v_bot_center))
        
    # Cap top end with triangle fan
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

def create_encrusting_base(name="CoralBase", radius=1.25, height=0.45):
    """Generates the solid encrusting basal mass from which all branches emerge."""
    bm = bmesh.new()
    
    n_rings = 10
    n_seg = 24
    
    rings = []
    for r in range(n_rings):
        v_factor = r / (n_rings - 1)
        z = height * (1.0 - (v_factor ** 1.5))
        curr_rad = radius * (0.3 + 0.7 * v_factor)
        
        ring_verts = []
        for s in range(n_seg):
            angle = 2.0 * math.pi * s / n_seg
            # Add irregular noise to base perimeter
            r_noise = 1.0 + 0.12 * math.sin(5.0 * angle + r * 0.5) + 0.08 * math.cos(3.0 * angle)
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
            
    # Cap top center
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

def add_corallite_tubes(bm, density=0.22):
    """Scatters tubular corallite structures across face normals to give authentic raspy texture."""
    random.seed(101)
    
    # Collect candidate faces and precompute transforms before modifying bmesh
    candidate_faces = [f for f in bm.faces if f.normal.z > -0.5 and f.calc_area() > 0.0003]
    num_to_sample = int(len(candidate_faces) * density)
    selected_faces = random.sample(candidate_faces, min(num_to_sample, len(candidate_faces)))
    
    tube_data = []
    for f in selected_faces:
        tube_data.append((f.calc_center_median(), f.normal.normalized()))
        
    c_r_base = 0.016
    c_r_top = 0.011
    c_height = 0.032
    n_sides = 6
    
    for center, normal in tube_data:
        up = Vector((0, 0, 1))
        if abs(normal.dot(up)) > 0.92:
            up = Vector((1, 0, 0))
            
        tangent = normal.cross(up).normalized()
        bitangent = tangent.cross(normal).normalized()
        
        # Tilt corallite slightly towards axial growth direction (+Z)
        dir_vec = (normal + Vector((0, 0, 0.35))).normalized()
        rot_mat = Matrix((tangent, bitangent, dir_vec)).transposed()
        scale = random.uniform(0.7, 1.3)
        
        base_verts = []
        top_verts = []
        inner_verts = []
        
        for i in range(n_sides):
            ang = 2.0 * math.pi * i / n_sides
            ca, sa = math.cos(ang), math.sin(ang)
            
            p_base = center + rot_mat @ Vector((ca * c_r_base * scale, sa * c_r_base * scale, 0))
            p_top = center + rot_mat @ Vector((ca * c_r_top * scale, sa * c_r_top * scale, c_height * scale))
            p_inner = center + rot_mat @ Vector((ca * c_r_top * 0.5 * scale, sa * c_r_top * 0.5 * scale, c_height * 0.45 * scale))
            
            base_verts.append(bm.verts.new(p_base))
            top_verts.append(bm.verts.new(p_top))
            inner_verts.append(bm.verts.new(p_inner))
            
        for i in range(n_sides):
            i_next = (i + 1) % n_sides
            bm.faces.new((base_verts[i], base_verts[i_next], top_verts[i_next], top_verts[i]))
            bm.faces.new((top_verts[i], top_verts[i_next], inner_verts[i_next], inner_verts[i]))
            
        v_in_bot = bm.verts.new(center + rot_mat @ Vector((0, 0, c_height * 0.3 * scale)))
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
    
    # Noise texture for subtle tan and beige variation across faces
    node_noise = nodes.new(type='ShaderNodeTexNoise')
    node_noise.location = (-500, 0)
    node_noise.inputs['Scale'].default_value = 10.0
    node_noise.inputs['Detail'].default_value = 4.0
    node_noise.inputs['Roughness'].default_value = 0.65
    
    node_ramp = nodes.new(type='ShaderNodeValToRGB')
    node_ramp.location = (-250, 0)
    # Warm Sandy Beige
    node_ramp.color_ramp.elements[0].color = (0.83, 0.72, 0.57, 1.0)
    # Subtle Tan
    node_ramp.color_ramp.elements[1].color = (0.69, 0.53, 0.39, 1.0)
    
    links.new(node_noise.outputs[0], node_ramp.inputs[0])
    links.new(node_ramp.outputs[0], node_bsdf.inputs['Base Color'])
    
    # Configure surface parameters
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
    
    # Create central encrusting base
    base_obj = create_encrusting_base("CoralBase", radius=1.25, height=0.45)
    bpy.context.collection.objects.link(base_obj)
    created_objects.append(base_obj)
    
    # Define primary broad palmate fan branches (Elk antler configuration)
    blade_configs = [
        # Outer major sweeping palmate blades
        {"length": 2.7, "max_width": 1.15, "n_tines": 5, "yaw": 0,   "tilt": 46, "roll": 8,  "pos": (0.15, 0, 0.1)},
        {"length": 2.4, "max_width": 0.90, "n_tines": 4, "yaw": 42,  "tilt": 54, "roll": -12,"pos": (0.1, 0.08, 0.1)},
        {"length": 2.8, "max_width": 1.20, "n_tines": 6, "yaw": 88,  "tilt": 40, "roll": 6,  "pos": (0, 0.15, 0.1)},
        {"length": 2.3, "max_width": 0.85, "n_tines": 4, "yaw": 132, "tilt": 56, "roll": -10,"pos": (-0.08, 0.1, 0.1)},
        {"length": 2.6, "max_width": 1.05, "n_tines": 5, "yaw": 175, "tilt": 44, "roll": 10, "pos": (-0.15, 0, 0.1)},
        {"length": 2.5, "max_width": 0.95, "n_tines": 4, "yaw": 220, "tilt": 50, "roll": -8, "pos": (-0.08, -0.08, 0.1)},
        {"length": 2.9, "max_width": 1.25, "n_tines": 6, "yaw": 265, "tilt": 38, "roll": 14, "pos": (0, -0.15, 0.1)},
        {"length": 2.2, "max_width": 0.80, "n_tines": 3, "yaw": 310, "tilt": 58, "roll": -6, "pos": (0.08, -0.08, 0.1)},
        
        # Inner secondary palmate blades filling the crown
        {"length": 1.8, "max_width": 0.65, "n_tines": 3, "yaw": 22,  "tilt": 28, "roll": 4,  "pos": (0.04, 0.04, 0.22)},
        {"length": 1.9, "max_width": 0.70, "n_tines": 4, "yaw": 105, "tilt": 32, "roll": -6, "pos": (-0.04, 0.05, 0.22)},
        {"length": 1.7, "max_width": 0.60, "n_tines": 3, "yaw": 195, "tilt": 26, "roll": 5,  "pos": (-0.05, -0.04, 0.22)},
        {"length": 2.0, "max_width": 0.75, "n_tines": 4, "yaw": 285, "tilt": 30, "roll": -4, "pos": (0.04, -0.05, 0.22)},
    ]
    
    for idx, cfg in enumerate(blade_configs):
        b_obj = create_palmate_blade(
            name=f"PalmateBlade_{idx}",
            length=cfg["length"],
            max_width=cfg["max_width"],
            n_tines=cfg["n_tines"],
            seed=idx * 17
        )
        bpy.context.collection.objects.link(b_obj)
        
        # Position and rotate each blade outward from base
        b_obj.location = Vector(cfg["pos"])
        b_obj.rotation_mode = 'ZYX'
        b_obj.rotation_euler = Euler((
            math.radians(cfg["yaw"]),
            math.radians(cfg["tilt"]),
            math.radians(cfg["roll"])
        ), 'ZYX')
        
        created_objects.append(b_obj)
        
    # Deselect all and join objects into one single master mesh
    bpy.ops.object.select_all(action='DESELECT')
    for o in created_objects:
        o.select_set(True)
        
    bpy.context.view_layer.objects.active = base_obj
    bpy.ops.object.join()
    
    coral_obj = base_obj
    coral_obj.name = "Elkhorn_Coral"
    
    # Add scattered corallites across combined faces
    bm = bmesh.new()
    bm.from_mesh(coral_obj.data)
    add_corallite_tubes(bm, density=0.22)
    bm.to_mesh(coral_obj.data)
    bm.free()
    coral_obj.data.update()
    
    # Apply Smooth Shading
    for poly in coral_obj.data.polygons:
        poly.use_smooth = True
        
    # Apply Subdivision Surface modifier for organic curvature
    subsurf = coral_obj.modifiers.new(name="Subsurf", type='SUBSURF')
    subsurf.levels = 1
    subsurf.render_levels = 2
    
    # Apply fine procedural Displacement modifier for rough granular surface texture across all faces
    disp_tex = bpy.data.textures.new(name="GranularTexture", type='CLOUDS')
    disp_tex.noise_scale = 0.025
    disp_tex.contrast = 1.25
    
    displace = coral_obj.modifiers.new(name="GranularDisplace", type='DISPLACE')
    displace.texture = disp_tex
    displace.strength = 0.014
    
    # Assign material
    mat = create_coral_material()
    coral_obj.data.materials.append(mat)
    
    coral_obj.location = (0, 0, 0)

build_elkhorn_coral()
