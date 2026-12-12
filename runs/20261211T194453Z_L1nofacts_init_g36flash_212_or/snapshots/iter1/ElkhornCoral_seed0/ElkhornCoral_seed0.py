import bpy
import bmesh
import math
import random
from mathutils import Vector, Matrix, Euler

def clear_scene():
    """Clear all existing objects, meshes, and materials from the scene."""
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

def create_encrusting_base_and_trunk(name="CoralTrunk", base_radius=1.35, trunk_height=0.85):
    """Generates a heavy, flared encrusting base with radial root ridges and a thick central trunk."""
    bm = bmesh.new()
    
    n_rings = 16
    n_seg = 32
    
    rings = []
    for r in range(n_rings):
        v_factor = r / (n_rings - 1)
        z = trunk_height * (v_factor ** 1.2)
        
        # Radius tapers from broad encrusting base to sturdy trunk top
        if v_factor < 0.3:
            t_base = v_factor / 0.3
            curr_rad = base_radius * (1.0 - 0.55 * (t_base ** 0.5))
        else:
            t_trunk = (v_factor - 0.3) / 0.7
            curr_rad = base_radius * 0.45 * (1.0 - 0.25 * t_trunk)
            
        ring_verts = []
        for s in range(n_seg):
            angle = 2.0 * math.pi * s / n_seg
            
            # Heavy organic fluting/ridges near the basal skirt
            flute_mag = (1.0 - v_factor) ** 2 * 0.18
            flute = 1.0 + flute_mag * math.cos(8.0 * angle) + 0.08 * math.sin(3.0 * angle)
            
            x = math.cos(angle) * curr_rad * flute
            y = math.sin(angle) * curr_rad * flute
            
            # Subtle organic wobble
            x += 0.04 * math.sin(z * 4.0)
            y += 0.03 * math.cos(z * 3.5)
            
            ring_verts.append(bm.verts.new((x, y, z)))
        rings.append(ring_verts)
        
    for r in range(n_rings - 1):
        r1, r2 = rings[r], rings[r+1]
        for s in range(n_seg):
            s_next = (s + 1) % n_seg
            bm.faces.new((r1[s], r1[s_next], r2[s_next], r2[s]))
            
    # Bottom cap
    v_bot = bm.verts.new((0, 0, 0))
    for s in range(n_seg):
        s_next = (s + 1) % n_seg
        bm.faces.new((rings[0][s_next], rings[0][s], v_bot))
        
    # Top cap
    v_top = bm.verts.new((0, 0, trunk_height))
    for s in range(n_seg):
        s_next = (s + 1) % n_seg
        bm.faces.new((rings[-1][s], rings[-1][s_next], v_top))
        
    bm.normal_update()
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    
    return bpy.data.objects.new(name, mesh)

def create_palmate_antler_blade(name, length=2.2, max_width=1.1, yaw_deg=0.0, tilt_deg=35.0, seed=0):
    """Generates a broad, cupped, fanning palmate elkhorn blade with rounded edge profiles."""
    random.seed(seed)
    bm = bmesh.new()
    
    yaw = math.radians(yaw_deg)
    tilt = math.radians(tilt_deg)
    dir_h = Vector((math.cos(yaw), math.sin(yaw), 0.0))
    width_dir = Vector((-math.sin(yaw), math.cos(yaw), 0.0))
    
    nu = 30  # Longitudinal resolution
    nv = 20  # Cross-sectional resolution
    
    rings = []
    tine_attachment_points = []
    
    for i in range(nu):
        u = i / (nu - 1)
        
        # Outward arc and height progression starting deep in trunk
        rad = 0.12 + 1.45 * (u ** 0.92)
        height = 0.45 + length * (u ** 0.85) * math.cos(tilt * 0.7)
        
        # Organic sway along path
        sway_w = 0.07 * math.sin(u * math.pi * 1.8 + seed)
        sway_n = 0.05 * math.cos(u * math.pi * 1.3 + seed)
        
        center = Vector((
            dir_h.x * rad + width_dir.x * sway_w,
            dir_h.y * rad + width_dir.y * sway_w,
            height + sway_n
        ))
        
        tangent = Vector((
            dir_h.x * math.sin(tilt),
            dir_h.y * math.sin(tilt),
            math.cos(tilt)
        )).normalized()
        
        norm_dir = tangent.cross(width_dir).normalized()
        
        # Palmate expansion: starts narrow at trunk connection, swells into broad palm
        if u < 0.2:
            w = 0.28 + (max_width * 0.45 - 0.28) * (u / 0.2)
        elif u < 0.75:
            u_p = (u - 0.2) / 0.55
            w = max_width * 0.45 + (max_width - max_width * 0.45) * math.sin(u_p * math.pi / 2.0)
        else:
            u_t = (u - 0.75) / 0.25
            w = max_width * (1.0 - 0.12 * u_t)
            
        # Smooth thick-to-thin organic cross-section (substantial thickness at center)
        th = 0.18 * (1.0 - 0.68 * u) + 0.045
        
        ring_verts = []
        for j in range(nv):
            ang = 2.0 * math.pi * j / nv
            ca = math.cos(ang)
            sa = math.sin(ang)
            
            px = ca * (w * 0.5)
            py = sa * (th * 0.5)
            
            # Transverse dish/cupping curvature (creates realistic fan profile)
            dish = -0.12 * w * (1.0 - ca**2) * math.sin(u * math.pi * 0.95)
            
            # Organic edge ruffling
            ruffle = 0.022 * w * (ca**4) * math.sin(5.0 * u * math.pi + ang * 2.0 + seed)
            
            pos = center + width_dir * px + norm_dir * (py + dish) + tangent * ruffle
            v = bm.verts.new(pos)
            ring_verts.append(v)
            
            # Sample connection points for branching tines along top edge
            if i == nu - 1 and j in [0, nv//5, nv//2, 3*nv//5, 4*nv//5]:
                tine_dir = (tangent + width_dir * (ca * 0.6) + norm_dir * 0.2).normalized()
                tine_attachment_points.append((pos, tine_dir))
                
        rings.append(ring_verts)
        
    for i in range(nu - 1):
        r1, r2 = rings[i], rings[i+1]
        for j in range(nv):
            j_next = (j + 1) % nv
            bm.faces.new((r1[j], r1[j_next], r2[j_next], r2[j]))
            
    # Bottom cap
    v_bot = bm.verts.new(center - tangent * 0.2)
    for j in range(nv):
        j_next = (j + 1) % nv
        bm.faces.new((rings[0][j_next], rings[0][j], v_bot))
        
    # Top cap
    v_top = bm.verts.new(sum((v.co for v in rings[-1]), Vector()) / nv)
    for j in range(nv):
        j_next = (j + 1) % nv
        bm.faces.new((rings[-1][j], rings[-1][j_next], v_top))
        
    bm.normal_update()
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    
    obj = bpy.data.objects.new(name, mesh)
    return obj, tine_attachment_points

def create_antler_tine(name, start_pos, direction, length=0.55, r_base=0.06, r_tip=0.018, seed=0):
    """Generates an organic tapering finger/tine growing from the upper edge of a palmate blade."""
    random.seed(seed)
    bm = bmesh.new()
    
    n_seg = 10
    n_sides = 12
    
    z_axis = direction.normalized()
    up = Vector((0, 0, 1))
    if abs(z_axis.dot(up)) > 0.88:
        up = Vector((1, 0, 0))
    x_axis = z_axis.cross(up).normalized()
    y_axis = x_axis.cross(z_axis).normalized()
    
    rings = []
    for i in range(n_seg):
        t = i / (n_seg - 1)
        r = r_base * (1.0 - 0.75 * t) + r_tip * (1.0 - t)
        
        # Upward and outward curving tine trajectory
        curve = x_axis * (0.08 * (t ** 1.4) * math.sin(seed)) + y_axis * (0.05 * (t ** 1.3))
        center = start_pos + z_axis * (length * t) + curve
        
        ring = []
        for j in range(n_sides):
            ang = 2.0 * math.pi * j / n_sides
            ca, sa = math.cos(ang), math.sin(ang)
            px = center.x + r * (ca * x_axis.x + sa * y_axis.x)
            py = center.y + r * (ca * x_axis.y + sa * y_axis.y)
            pz = center.z + r * (ca * x_axis.z + sa * y_axis.z)
            ring.append(bm.verts.new((px, py, pz)))
        rings.append(ring)
        
    for i in range(n_seg - 1):
        r1, r2 = rings[i], rings[i+1]
        for j in range(n_sides):
            j_next = (j + 1) % n_sides
            bm.faces.new((r1[j], r1[j_next], r2[j_next], r2[j]))
            
    # Cap tip
    v_tip = bm.verts.new(start_pos + z_axis * (length * 1.05) + x_axis * 0.04)
    for j in range(n_sides):
        j_next = (j + 1) % n_sides
        bm.faces.new((rings[-1][j], rings[-1][j_next], v_tip))
        
    bm.normal_update()
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    
    return bpy.data.objects.new(name, mesh)

def add_corallite_calices(bm, density=0.18):
    """Scatters tubular corallite calices across upper faces for authentic rough granular coral texture."""
    random.seed(42)
    candidate_faces = [f for f in bm.faces if f.normal.z > -0.4 and f.calc_area() > 0.0002]
    num_to_sample = int(len(candidate_faces) * density)
    selected_faces = random.sample(candidate_faces, min(num_to_sample, len(candidate_faces)))
    
    tube_specs = []
    for f in selected_faces:
        tube_specs.append((f.calc_center_median(), f.normal.normalized()))
        
    c_r_base = 0.015
    c_r_top = 0.010
    c_height = 0.028
    n_sides = 6
    
    for center, normal in tube_specs:
        up = Vector((0, 0, 1))
        if abs(normal.dot(up)) > 0.9:
            up = Vector((1, 0, 0))
            
        tangent = normal.cross(up).normalized()
        bitangent = tangent.cross(normal).normalized()
        
        # Angle corallite calices slightly upward along growth direction (+Z)
        growth_dir = (normal + Vector((0, 0, 0.4))).normalized()
        rot_mat = Matrix((tangent, bitangent, growth_dir)).transposed()
        scale = random.uniform(0.75, 1.25)
        
        base_v = []
        top_v = []
        
        for i in range(n_sides):
            ang = 2.0 * math.pi * i / n_sides
            ca, sa = math.cos(ang), math.sin(ang)
            
            p_b = center + rot_mat @ Vector((ca * c_r_base * scale, sa * c_r_base * scale, 0))
            p_t = center + rot_mat @ Vector((ca * c_r_top * scale, sa * c_r_top * scale, c_height * scale))
            
            base_v.append(bm.verts.new(p_b))
            top_v.append(bm.verts.new(p_t))
            
        for i in range(n_sides):
            i_next = (i + 1) % n_sides
            bm.faces.new((base_v[i], base_v[i_next], top_v[i_next], top_v[i]))
            
        v_inner = bm.verts.new(center + rot_mat @ Vector((0, 0, c_height * 0.4 * scale)))
        for i in range(n_sides):
            i_next = (i + 1) % n_sides
            bm.faces.new((top_v[i_next], top_v[i], v_inner))

def create_coral_material():
    """Creates a procedural warm sandy beige material with subtle tan variation."""
    mat = bpy.data.materials.new(name="ElkhornCoralMaterial")
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    links = mat.node_tree.links
    nodes.clear()
    
    out_node = nodes.new(type='ShaderNodeOutputMaterial')
    out_node.location = (400, 0)
    
    bsdf = nodes.new(type='ShaderNodeBsdfPrincipled')
    bsdf.location = (100, 0)
    
    noise = nodes.new(type='ShaderNodeTexNoise')
    noise.location = (-500, 0)
    noise.inputs['Scale'].default_value = 12.0
    noise.inputs['Detail'].default_value = 5.0
    noise.inputs['Roughness'].default_value = 0.70
    
    ramp = nodes.new(type='ShaderNodeValToRGB')
    ramp.location = (-250, 0)
    # Warm Sandy Beige
    ramp.color_ramp.elements[0].color = (0.83, 0.73, 0.58, 1.0)
    # Subtle Tan
    ramp.color_ramp.elements[1].color = (0.66, 0.51, 0.38, 1.0)
    
    links.new(noise.outputs[0], ramp.inputs[0])
    links.new(ramp.outputs[0], bsdf.inputs['Base Color'])
    
    if 'Roughness' in bsdf.inputs:
        bsdf.inputs['Roughness'].default_value = 0.88
    if 'Subsurface Weight' in bsdf.inputs:
        bsdf.inputs['Subsurface Weight'].default_value = 0.12
    if 'Subsurface Radius' in bsdf.inputs:
        bsdf.inputs['Subsurface Radius'].default_value = (0.7, 0.5, 0.3)
        
    links.new(bsdf.outputs['BSDF'], out_node.inputs['Surface'])
    return mat

def build_elkhorn_coral():
    clear_scene()
    
    created_objects = []
    
    # 1. Generate sturdy central encrusting base and trunk
    trunk_obj = create_encrusting_base_and_trunk("CoralTrunk", base_radius=1.30, trunk_height=0.80)
    bpy.context.collection.objects.link(trunk_obj)
    created_objects.append(trunk_obj)
    
    # 2. Define primary broad palmate antler blades fanning outward from base
    blade_configs = [
        # Outer major sweeping palmate fan blades
        {"length": 2.2, "max_width": 1.25, "yaw": 0.0,   "tilt": 42.0},
        {"length": 2.4, "max_width": 1.35, "yaw": 55.0,  "tilt": 38.0},
        {"length": 2.1, "max_width": 1.15, "yaw": 115.0, "tilt": 45.0},
        {"length": 2.5, "max_width": 1.40, "yaw": 175.0, "tilt": 36.0},
        {"length": 2.2, "max_width": 1.20, "yaw": 230.0, "tilt": 40.0},
        {"length": 2.3, "max_width": 1.30, "yaw": 290.0, "tilt": 44.0},
        
        # Inner secondary palmate blades filling upper crown
        {"length": 1.7, "max_width": 0.85, "yaw": 30.0,  "tilt": 24.0},
        {"length": 1.8, "max_width": 0.90, "yaw": 145.0, "tilt": 28.0},
        {"length": 1.6, "max_width": 0.80, "yaw": 260.0, "tilt": 22.0},
    ]
    
    for idx, cfg in enumerate(blade_configs):
        b_obj, tine_pts = create_palmate_antler_blade(
            name=f"PalmateBlade_{idx}",
            length=cfg["length"],
            max_width=cfg["max_width"],
            yaw_deg=cfg["yaw"],
            tilt_deg=cfg["tilt"],
            seed=idx * 23
        )
        bpy.context.collection.objects.link(b_obj)
        created_objects.append(b_obj)
        
        # 3. Attach finger-like antler tines to top edges of palmate blades
        for t_idx, (pos, dir_vec) in enumerate(tine_pts):
            t_obj = create_antler_tine(
                name=f"Tine_{idx}_{t_idx}",
                start_pos=pos,
                direction=dir_vec,
                length=random.uniform(0.35, 0.65),
                r_base=random.uniform(0.04, 0.07),
                r_tip=0.015,
                seed=idx * 100 + t_idx
            )
            bpy.context.collection.objects.link(t_obj)
            created_objects.append(t_obj)
            
    # 4. Join all base, trunk, blade, and tine components into one active object
    bpy.ops.object.select_all(action='DESELECT')
    for obj in created_objects:
        obj.select_set(True)
    
    master_obj = trunk_obj
    bpy.context.view_layer.objects.active = master_obj
    bpy.ops.object.join()
    master_obj.name = "Elkhorn_Coral"
    
    # 5. Apply Voxel Remesh to seamlessly merge all branches into a single organic trunk/base junction
    remesh_mod = master_obj.modifiers.new(name="VoxelRemesh", type='REMESH')
    remesh_mod.mode = 'VOXEL'
    remesh_mod.voxel_size = 0.024
    remesh_mod.use_smooth_shade = True
    
    bpy.context.view_layer.objects.active = master_obj
    bpy.ops.object.modifier_apply(modifier=remesh_mod.name)
    
    # 6. Smooth surface transitions
    smooth_mod = master_obj.modifiers.new(name="Smooth", type='SMOOTH')
    smooth_mod.factor = 0.5
    smooth_mod.iterations = 3
    bpy.ops.object.modifier_apply(modifier=smooth_mod.name)
    
    # 7. Add tubular corallite calices onto merged surface
    bm = bmesh.new()
    bm.from_mesh(master_obj.data)
    add_corallite_calices(bm, density=0.18)
    bm.to_mesh(master_obj.data)
    bm.free()
    master_obj.data.update()
    
    # Enable smooth shading
    for poly in master_obj.data.polygons:
        poly.use_smooth = True
        
    # 8. Apply fine organic displacement for granular surface texture across all faces
    disp_tex = bpy.data.textures.new(name="CoralGranularTexture", type='CLOUDS')
    disp_tex.noise_scale = 0.02
    disp_tex.contrast = 1.3
    
    displace_mod = master_obj.modifiers.new(name="GranularDisplace", type='DISPLACE')
    displace_mod.texture = disp_tex
    displace_mod.strength = 0.012
    
    # 9. Assign material
    mat = create_coral_material()
    master_obj.data.materials.append(mat)
    
    master_obj.location = (0, 0, 0)

build_elkhorn_coral()
