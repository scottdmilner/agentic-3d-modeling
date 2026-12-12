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

def build_encrusting_base(bm, radius=1.75, height=0.45):
    """Builds a solid, irregular basal mound from which main coral trunks rise."""
    n_rings = 10
    n_seg = 24
    rings = []
    
    for r in range(n_rings):
        vf = r / (n_rings - 1)
        z = height * (1.0 - (vf ** 1.6))
        curr_rad = radius * (0.2 + 0.8 * vf)
        
        ring_verts = []
        for s in range(n_seg):
            angle = 2.0 * math.pi * s / n_seg
            r_noise = 1.0 + 0.14 * math.sin(5.0 * angle + r * 0.4) + 0.08 * math.cos(3.0 * angle)
            x = math.cos(angle) * curr_rad * r_noise
            y = math.sin(angle) * curr_rad * r_noise
            ring_verts.append(bm.verts.new((x, y, z)))
        rings.append(ring_verts)
        
    for r in range(n_rings - 1):
        r1, r2 = rings[r], rings[r+1]
        for s in range(n_seg):
            sn = (s + 1) % n_seg
            bm.faces.new((r1[s], r1[sn], r2[sn], r2[s]))
            
    top_center = bm.verts.new((0, 0, height))
    for s in range(n_seg):
        sn = (s + 1) % n_seg
        bm.faces.new((rings[0][s], rings[0][sn], top_center))

def build_trunk(bm, start_pos, dir_vec, length=1.2, r_start=0.45, r_end=0.32, n_segs=8):
    """Builds a heavy structural trunk branch that splits into palmate blades."""
    dir_v = dir_vec.normalized()
    up_v = Vector((0, 0, 1))
    if abs(dir_v.dot(up_v)) > 0.9:
        up_v = Vector((1, 0, 0))
    x_v = dir_v.cross(up_v).normalized()
    y_v = x_v.cross(dir_v).normalized()
    
    n_sides = 14
    rings = []
    for i in range(n_segs):
        u = i / (n_segs - 1)
        rk = r_start * (1.0 - u) + r_end * u
        center = start_pos + dir_v * (u * length) + x_v * (0.04 * math.sin(u * math.pi))
        
        ring = []
        for j in range(n_sides):
            ang = 2.0 * math.pi * j / n_sides
            px = math.cos(ang) * rk
            py = math.sin(ang) * rk
            v = bm.verts.new(center + x_v * px + y_v * py)
            ring.append(v)
        rings.append(ring)
        
    for i in range(n_segs - 1):
        r1, r2 = rings[i], rings[i+1]
        for j in range(n_sides):
            jn = (j + 1) % n_sides
            bm.faces.new((r1[j], r1[jn], r2[jn], r2[j]))
            
    return start_pos + dir_v * length

def build_palmate_blade(bm, origin, direction_vec, up_vec, max_width=1.6, length=2.4, n_tines=6, seed=0):
    """Generates a broad, flattened palmate elkhorn blade with branching antler tines at the top."""
    random.seed(seed)
    
    z_dir = direction_vec.normalized()
    x_dir = z_dir.cross(up_vec)
    if x_dir.length < 0.001:
        x_dir = z_dir.cross(Vector((1, 0, 0)))
    x_dir.normalize()
    y_dir = x_dir.cross(z_dir).normalized()
    
    nu = 18
    nv = 18
    rings = []
    
    base_w = 0.35
    base_th = 0.30
    
    for i in range(nu):
        u = i / (nu - 1)
        
        # Dynamic palmate expansion: expands into wide fan blade
        w = base_w + (max_width - base_w) * (math.sin(u * math.pi * 0.5) ** 1.1)
        th = base_th * (1.0 - 0.58 * u) + 0.04
        
        # Organic curved sweep and cupping forward/backward
        curve_z = u * length + 0.12 * (u ** 1.8)
        curve_y = 0.16 * math.sin(u * math.pi * 0.85)
        curve_x = 0.09 * math.sin(u * math.pi * 1.3 + seed)
        
        p_center = origin + z_dir * curve_z + y_dir * curve_y + x_dir * curve_x
        
        ring = []
        for j in range(nv):
            angle = 2.0 * math.pi * j / nv
            cos_a = math.cos(angle)
            sin_a = math.sin(angle)
            
            px = cos_a * (w * 0.5)
            # Gentle cupping curvature across broad face
            cup = 0.08 * (1.0 - (px / (w * 0.5 + 1e-4))**2) * w
            py = sin_a * (th * 0.5) + (cup if sin_a >= 0 else -cup * 0.4)
            
            v_pos = p_center + x_dir * px + y_dir * py
            ring.append(bm.verts.new(v_pos))
        rings.append(ring)
        
    for i in range(nu - 1):
        r1, r2 = rings[i], rings[i+1]
        for j in range(nv):
            jn = (j + 1) % nv
            bm.faces.new((r1[j], r1[jn], r2[jn], r2[j]))
            
    # Cap bottom of blade
    v_bot = bm.verts.new(origin)
    for j in range(nv):
        jn = (j + 1) % nv
        bm.faces.new((rings[0][jn], rings[0][j], v_bot))
        
    # Cap top edge of blade
    top_center = sum((v.co for v in rings[-1]), Vector()) / nv
    v_top = bm.verts.new(top_center)
    for j in range(nv):
        jn = (j + 1) % nv
        bm.faces.new((rings[-1][j], rings[-1][jn], v_top))
        
    # Generate branching antler tines (fingers) along upper palmate margin
    top_w = base_w + (max_width - base_w) * (math.sin(1.0 * math.pi * 0.5) ** 1.1)
    
    for t in range(n_tines):
        frac = -0.82 + 1.64 * (t + 0.5) / n_tines
        tine_x_off = frac * (top_w * 0.5)
        
        tine_start = top_center + x_dir * tine_x_off
        
        fan_angle = frac * 0.42
        tine_dir = (z_dir * math.cos(fan_angle) + x_dir * math.sin(fan_angle) + y_dir * random.uniform(-0.12, 0.12)).normalized()
        
        tine_len = random.uniform(0.5, 0.9) * (1.0 - 0.22 * (frac ** 2))
        tine_r_base = random.uniform(0.09, 0.13)
        tine_r_top = random.uniform(0.03, 0.045)
        
        n_tine_segs = 7
        n_tine_sides = 9
        tine_rings = []
        
        for k in range(n_tine_segs):
            vk = k / (n_tine_segs - 1)
            rk = tine_r_base * (1.0 - vk) + tine_r_top * vk
            
            tine_p = tine_start + tine_dir * (vk * tine_len) + x_dir * (0.03 * math.sin(vk * math.pi))
            
            t_z = tine_dir
            t_x = x_dir
            t_y = t_z.cross(t_x).normalized()
            t_x = t_y.cross(t_z).normalized()
            
            t_ring = []
            for s in range(n_tine_sides):
                ang = 2.0 * math.pi * s / n_tine_sides
                vp = tine_p + t_x * (math.cos(ang) * rk) + t_y * (math.sin(ang) * rk)
                t_ring.append(bm.verts.new(vp))
            tine_rings.append(t_ring)
            
        for k in range(n_tine_segs - 1):
            tr1, tr2 = tine_rings[k], tine_rings[k+1]
            for s in range(n_tine_sides):
                sn = (s + 1) % n_tine_sides
                bm.faces.new((tr1[s], tr1[sn], tr2[sn], tr2[s]))
                
        # Cap tine tip
        tip_v = bm.verts.new(tine_start + tine_dir * tine_len)
        for s in range(n_tine_sides):
            sn = (s + 1) % n_tine_sides
            bm.faces.new((tine_rings[-1][s], tine_rings[-1][sn], tip_v))
            
        # Base tine cap inside blade volume
        base_v = bm.verts.new(tine_start - tine_dir * 0.08)
        for s in range(n_tine_sides):
            sn = (s + 1) % n_tine_sides
            bm.faces.new((tine_rings[0][sn], tine_rings[0][s], base_v))
            
        # Secondary tine forks on major central tines
        if (t == n_tines // 2 or t == n_tines // 2 - 1) and random.random() > 0.3:
            fork_start = tine_start + tine_dir * (tine_len * 0.55)
            fork_side = 1.0 if t >= n_tines // 2 else -1.0
            fork_dir = (tine_dir + x_dir * (0.35 * fork_side) + y_dir * 0.15).normalized()
            fork_len = tine_len * 0.5
            
            fork_rings = []
            for k in range(5):
                vk = k / 4
                rk = tine_r_base * 0.55 * (1.0 - vk) + 0.025 * vk
                fork_p = fork_start + fork_dir * (vk * fork_len)
                
                f_z = fork_dir
                f_x = x_dir
                f_y = f_z.cross(f_x).normalized()
                f_x = f_y.cross(f_z).normalized()
                
                f_ring = []
                for s in range(7):
                    ang = 2.0 * math.pi * s / 7
                    vp = fork_p + f_x * (math.cos(ang) * rk) + f_y * (math.sin(ang) * rk)
                    f_ring.append(bm.verts.new(vp))
                fork_rings.append(f_ring)
                
            for k in range(4):
                fr1, fr2 = fork_rings[k], fork_rings[k+1]
                for s in range(7):
                    sn = (s + 1) % 7
                    bm.faces.new((fr1[s], fr1[sn], fr2[sn], fr2[s]))
            fork_tip = bm.verts.new(fork_start + fork_dir * fork_len)
            for s in range(7):
                sn = (s + 1) % 7
                bm.faces.new((fork_rings[-1][s], fork_rings[-1][sn], fork_tip))

def build_connecting_strut(bm, p1, p2, radius=0.18):
    """Creates interconnecting/fused branch struts between adjacent palmate fans."""
    dir_vec = p2 - p1
    length = dir_vec.length
    if length < 0.001:
        return
    dir_v = dir_vec.normalized()
    up_v = Vector((0, 0, 1))
    if abs(dir_v.dot(up_v)) > 0.9:
        up_v = Vector((1, 0, 0))
    x_v = dir_v.cross(up_v).normalized()
    y_v = x_v.cross(dir_v).normalized()
    
    n_segs = 6
    n_sides = 8
    rings = []
    
    for i in range(n_segs):
        u = i / (n_segs - 1)
        center = p1 + dir_v * (u * length)
        ring = []
        for j in range(n_sides):
            ang = 2.0 * math.pi * j / n_sides
            vp = center + x_v * (math.cos(ang) * radius) + y_v * (math.sin(ang) * radius)
            ring.append(bm.verts.new(vp))
        rings.append(ring)
        
    for i in range(n_segs - 1):
        r1, r2 = rings[i], rings[i+1]
        for j in range(n_sides):
            jn = (j + 1) % n_sides
            bm.faces.new((r1[j], r1[jn], r2[jn], r2[j]))

def add_corallite_cups(bm, density=0.25):
    """Scatters raised tubular corallite cups across the surface for authentic coral texture."""
    random.seed(42)
    candidate_faces = [f for f in bm.faces if f.calc_area() > 0.0002 and f.normal.z > -0.6]
    num_sample = int(len(candidate_faces) * density)
    selected_faces = random.sample(candidate_faces, min(num_sample, len(candidate_faces)))
    
    cup_data = [(f.calc_center_median(), f.normal.normalized()) for f in selected_faces]
    
    c_r_base = 0.016
    c_r_top = 0.011
    c_height = 0.03
    n_sides = 6
    
    for center, normal in cup_data:
        up = Vector((0, 0, 1))
        if abs(normal.dot(up)) > 0.92:
            up = Vector((1, 0, 0))
        tangent = normal.cross(up).normalized()
        bitangent = tangent.cross(normal).normalized()
        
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
            p_inner = center + rot_mat @ Vector((ca * c_r_top * 0.55 * scale, sa * c_r_top * 0.55 * scale, c_height * 0.4 * scale))
            
            base_verts.append(bm.verts.new(p_base))
            top_verts.append(bm.verts.new(p_top))
            inner_verts.append(bm.verts.new(p_inner))
            
        for i in range(n_sides):
            inxt = (i + 1) % n_sides
            bm.faces.new((base_verts[i], base_verts[inxt], top_verts[inxt], top_verts[i]))
            bm.faces.new((top_verts[i], top_verts[inxt], inner_verts[inxt], inner_verts[i]))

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
    node_noise.inputs['Roughness'].default_value = 0.6
    
    node_ramp = nodes.new(type='ShaderNodeValToRGB')
    node_ramp.location = (-250, 0)
    node_ramp.color_ramp.elements[0].color = (0.84, 0.73, 0.58, 1.0)  # Warm Sandy Beige
    node_ramp.color_ramp.elements[1].color = (0.68, 0.52, 0.38, 1.0)  # Tan variation
    
    links.new(node_noise.outputs[0], node_ramp.inputs[0])
    links.new(node_ramp.outputs[0], node_bsdf.inputs['Base Color'])
    
    if 'Roughness' in node_bsdf.inputs:
        node_bsdf.inputs['Roughness'].default_value = 0.86
    if 'Subsurface Weight' in node_bsdf.inputs:
        node_bsdf.inputs['Subsurface Weight'].default_value = 0.12
    if 'Subsurface Radius' in node_bsdf.inputs:
        node_bsdf.inputs['Subsurface Radius'].default_value = (0.8, 0.6, 0.4)
        
    links.new(node_bsdf.outputs['BSDF'], node_output.inputs['Surface'])
    return mat

def build_elkhorn_coral():
    clear_scene()
    
    bm = bmesh.new()
    
    # 1. Encrusting basal mass
    build_encrusting_base(bm, radius=1.75, height=0.45)
    
    # 2. Main structural trunks rising outward from base
    trunk_configs = [
        {"start": Vector((0.25, 0.0, 0.2)),   "dir": Vector((0.45, 0.1, 0.88)),  "len": 1.25, "r1": 0.46, "r2": 0.34},
        {"start": Vector((-0.2, 0.3, 0.2)),   "dir": Vector((-0.35, 0.55, 0.75)),"len": 1.15, "r1": 0.44, "r2": 0.32},
        {"start": Vector((-0.35, -0.25, 0.2)),"dir": Vector((-0.5, -0.35, 0.78)),"len": 1.30, "r1": 0.48, "r2": 0.35},
        {"start": Vector((0.15, -0.4, 0.2)),  "dir": Vector((0.25, -0.65, 0.72)),"len": 1.10, "r1": 0.42, "r2": 0.30},
    ]
    
    trunk_tips = []
    for tc in trunk_configs:
        tip_pos = build_trunk(bm, tc["start"], tc["dir"], length=tc["len"], r_start=tc["r1"], r_end=tc["r2"])
        trunk_tips.append(tip_pos)
        
    # 3. Broad palmate antler blades branching from trunks
    blade_configs = [
        # Major outward sweeping broad antler fans
        {"origin": trunk_tips[0], "dir": Vector((0.7, 0.25, 0.68)),  "up": Vector((0, 1, 0)),  "w": 1.85, "len": 2.6, "tines": 7, "seed": 10},
        {"origin": trunk_tips[0], "dir": Vector((0.85, -0.3, 0.45)), "up": Vector((0, 0, 1)),  "w": 1.45, "len": 2.2, "tines": 5, "seed": 11},
        
        {"origin": trunk_tips[1], "dir": Vector((-0.45, 0.8, 0.5)),  "up": Vector((1, 0, 0)),  "w": 1.95, "len": 2.7, "tines": 8, "seed": 20},
        {"origin": trunk_tips[1], "dir": Vector((0.15, 0.85, 0.55)), "up": Vector((1, 0, 0)),  "w": 1.40, "len": 2.1, "tines": 5, "seed": 21},
        
        {"origin": trunk_tips[2], "dir": Vector((-0.75, -0.45, 0.5)),"up": Vector((0, 1, 0)),  "w": 1.80, "len": 2.5, "tines": 7, "seed": 30},
        {"origin": trunk_tips[2], "dir": Vector((-0.2, -0.85, 0.48)),"up": Vector((1, 0, 0)),  "w": 1.50, "len": 2.2, "tines": 6, "seed": 31},
        
        {"origin": trunk_tips[3], "dir": Vector((0.35, -0.85, 0.45)),"up": Vector((1, 0, 0)),  "w": 1.70, "len": 2.4, "tines": 6, "seed": 40},
        
        # Central filling palmate blades
        {"origin": Vector((0.0, 0.0, 0.4)),  "dir": Vector((0.05, 0.15, 0.98)), "up": Vector((1, 0, 0)),  "w": 1.60, "len": 2.3, "tines": 6, "seed": 50},
        {"origin": Vector((0.1, 0.15, 0.35)), "dir": Vector((0.3, 0.45, 0.83)),  "up": Vector((-1, 1, 0)), "w": 1.35, "len": 2.0, "tines": 5, "seed": 51},
    ]
    
    for bc in blade_configs:
        build_palmate_blade(
            bm,
            origin=bc["origin"],
            direction_vec=bc["dir"],
            up_vec=bc["up"],
            max_width=bc["w"],
            length=bc["len"],
            n_tines=bc["tines"],
            seed=bc["seed"]
        )
        
    # 4. Fused cross-struts linking adjacent main branches
    build_connecting_strut(bm, trunk_tips[0], trunk_tips[1], radius=0.20)
    build_connecting_strut(bm, trunk_tips[1], trunk_tips[2], radius=0.22)
    build_connecting_strut(bm, trunk_tips[2], trunk_tips[3], radius=0.19)
    
    bm.normal_update()
    
    mesh = bpy.data.meshes.new("ElkhornCoralMesh")
    bm.to_mesh(mesh)
    bm.free()
    
    coral_obj = bpy.data.objects.new("Elkhorn_Coral", mesh)
    bpy.context.collection.objects.link(coral_obj)
    bpy.context.view_layer.objects.active = coral_obj
    coral_obj.select_set(True)
    
    # 5. Voxel Remesh + Smooth to seamlessly fuse base, trunks, palmate blades, and tines
    remesh = coral_obj.modifiers.new(name="VoxelRemesh", type='REMESH')
    remesh.mode = 'VOXEL'
    remesh.voxel_size = 0.035
    remesh.adaptivity = 0.0
    
    smooth = coral_obj.modifiers.new(name="OrganicSmooth", type='CORRECTIVE_SMOOTH')
    smooth.iterations = 5
    smooth.smooth_type = 'LENGTH_WEIGHTED'
    
    # Bake remesh and smooth into primary mesh geometry via evaluated depsgraph
    depsgraph = bpy.context.evaluated_depsgraph_get()
    coral_eval = coral_obj.evaluated_get(depsgraph)
    mesh_eval = bpy.data.meshes.new_from_object(coral_eval)
    
    coral_obj.modifiers.clear()
    old_mesh = coral_obj.data
    coral_obj.data = mesh_eval
    bpy.data.meshes.remove(old_mesh)
    
    # 6. Add corallite cups scatter across outer surfaces
    bm_final = bmesh.new()
    bm_final.from_mesh(coral_obj.data)
    add_corallite_cups(bm_final, density=0.22)
    bm_final.to_mesh(coral_obj.data)
    bm_final.free()
    coral_obj.data.update()
    
    # Apply Smooth Shading across polygons
    for poly in coral_obj.data.polygons:
        poly.use_smooth = True
        
    # 7. Procedural Surface Texture Displacement for rough, granular coral surface
    disp_tex = bpy.data.textures.new(name="GranularCoralTexture", type='CLOUDS')
    disp_tex.noise_scale = 0.022
    disp_tex.contrast = 1.2
    
    displace = coral_obj.modifiers.new(name="GranularDisplace", type='DISPLACE')
    displace.texture = disp_tex
    displace.strength = 0.012
    
    # 8. Final Subdivision Surface for smooth organic curvature
    subsurf = coral_obj.modifiers.new(name="Subsurf", type='SUBSURF')
    subsurf.levels = 1
    subsurf.render_levels = 2
    
    # 9. Assign warm sandy beige material
    mat = create_coral_material()
    coral_obj.data.materials.append(mat)
    
    coral_obj.location = (0, 0, 0)

build_elkhorn_coral()