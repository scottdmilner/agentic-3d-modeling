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

def create_organic_base_mound(name="CoralBase", radius=1.75, height=0.45):
    """Generates a smooth, natural rounded encrusting rock/coral base mound sitting on the ground."""
    bm = bmesh.new()
    n_rings = 14
    n_seg = 32
    
    rings = []
    for r in range(n_rings):
        v_factor = r / (n_rings - 1)
        # Dome profile tapering Z smoothly near outer perimeter
        z = height * (1.0 - v_factor ** 1.8)
        
        # Encrusting radius expands smoothly outward
        curr_rad = radius * (0.2 + 0.8 * (v_factor ** 0.6))
        
        ring_verts = []
        for s in range(n_seg):
            angle = 2.0 * math.pi * s / n_seg
            
            # Smooth organic contour (avoids artificial star/pedestal shapes)
            org_wobble = (1.0 
                          + 0.08 * math.sin(2.0 * angle + 0.5) 
                          + 0.05 * math.cos(3.0 * angle - 0.8) 
                          + 0.03 * math.sin(5.0 * angle))
            
            x = math.cos(angle) * curr_rad * org_wobble
            y = math.sin(angle) * curr_rad * org_wobble
            
            z_mod = z + 0.03 * (1.0 - v_factor) * math.sin(4.0 * angle)
            if r == n_rings - 1:
                z_mod = 0.0  # Flatten flush with ground plane Z=0
                
            ring_verts.append(bm.verts.new((x, y, max(0.0, z_mod))))
        rings.append(ring_verts)
        
    for r in range(n_rings - 1):
        r1, r2 = rings[r], rings[r+1]
        for s in range(n_seg):
            s_next = (s + 1) % n_seg
            bm.faces.new((r1[s], r1[s_next], r2[s_next], r2[s]))
            
    # Bottom cap flush with Z=0
    v_bot = bm.verts.new((0, 0, 0))
    for s in range(n_seg):
        s_next = (s + 1) % n_seg
        bm.faces.new((rings[-1][s_next], rings[-1][s], v_bot))
        
    bm.normal_update()
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    return bpy.data.objects.new(name, mesh)

def create_trunk(name="CoralTrunk", radius_bottom=0.75, radius_top=0.45, height=0.8):
    """Generates the central sturdy coral trunk connecting the base mound to primary branches."""
    bm = bmesh.new()
    n_rings = 10
    n_seg = 24
    rings = []
    
    for r in range(n_rings):
        t = r / (n_rings - 1)
        z = height * t
        rad = radius_bottom * (1.0 - t) + radius_top * t
        
        ring = []
        for s in range(n_seg):
            ang = 2.0 * math.pi * s / n_seg
            wobble = 1.0 + 0.05 * math.cos(3.0 * ang) + 0.03 * math.sin(2.0 * ang)
            x = math.cos(ang) * rad * wobble
            y = math.sin(ang) * rad * wobble
            ring.append(bm.verts.new((x, y, z)))
        rings.append(ring)
        
    for r in range(n_rings - 1):
        r1, r2 = rings[r], rings[r+1]
        for s in range(n_seg):
            s_next = (s + 1) % n_seg
            bm.faces.new((r1[s], r1[s_next], r2[s_next], r2[s]))
            
    v_top = bm.verts.new((0, 0, height))
    for s in range(n_seg):
        s_next = (s + 1) % n_seg
        bm.faces.new((rings[-1][s], rings[-1][s_next], v_top))
        
    v_bot = bm.verts.new((0, 0, 0))
    for s in range(n_seg):
        s_next = (s + 1) % n_seg
        bm.faces.new((rings[0][s_next], rings[0][s], v_bot))
        
    bm.normal_update()
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    return bpy.data.objects.new(name, mesh)

def create_palmate_blade_mesh(name, start_pos, yaw_deg, tilt_deg, length=2.2, max_width=1.4, thickness=0.18, seed=0):
    """Generates a wide, flattened, cupped palmate elkhorn blade radiating diagonally/horizontally."""
    random.seed(seed)
    bm = bmesh.new()
    
    yaw = math.radians(yaw_deg)
    tilt = math.radians(tilt_deg)
    
    dir_vec = Vector((
        math.cos(yaw) * math.sin(tilt),
        math.sin(yaw) * math.sin(tilt),
        math.cos(tilt)
    )).normalized()
    
    up_ref = Vector((0, 0, 1))
    if abs(dir_vec.dot(up_ref)) > 0.95:
        up_ref = Vector((0, 1, 0))
        
    width_dir = dir_vec.cross(up_ref).normalized()
    norm_dir = dir_vec.cross(width_dir).normalized()
    
    n_length = 24
    n_cross = 16
    rings = []
    
    for i in range(n_length):
        u = i / (n_length - 1)
        
        sway_w = 0.10 * math.sin(u * math.pi * 1.2 + seed) * length
        sway_n = 0.06 * (u ** 1.4) * length
        center = start_pos + dir_vec * (length * u) + width_dir * sway_w + norm_dir * sway_n
        
        # Palmate width expansion (narrow at junction, swelling into broad antler fan)
        if u < 0.15:
            w = 0.28 * max_width + (0.48 * max_width - 0.28 * max_width) * (u / 0.15)
        elif u < 0.7:
            t_w = (u - 0.15) / 0.55
            w = 0.48 * max_width + (max_width - 0.48 * max_width) * math.sin(t_w * math.pi / 2.0)
        else:
            t_w = (u - 0.7) / 0.3
            w = max_width * (1.0 - 0.14 * t_w)
            
        th = thickness * (1.0 - 0.45 * u)
        dish_depth = 0.14 * w * math.sin(u * math.pi * 0.9)
        
        ring = []
        for j in range(n_cross):
            ang = 2.0 * math.pi * j / n_cross
            ca, sa = math.cos(ang), math.sin(ang)
            
            px = ca * (w * 0.5)
            py = sa * (th * 0.5)
            dish = -dish_depth * (1.0 - ca**2)
            edge_ruffle = 0.025 * w * (ca**4) * math.sin(4.0 * u * math.pi + ang * 2.0)
            
            pos = center + width_dir * (px + edge_ruffle) + norm_dir * (py + dish)
            ring.append(bm.verts.new(pos))
            
        rings.append(ring)
        
    for i in range(n_length - 1):
        r1, r2 = rings[i], rings[i+1]
        for j in range(n_cross):
            j_next = (j + 1) % n_cross
            bm.faces.new((r1[j], r1[j_next], r2[j_next], r2[j]))
            
    # Cap root
    v_root = bm.verts.new(start_pos - dir_vec * 0.1)
    for j in range(n_cross):
        j_next = (j + 1) % n_cross
        bm.faces.new((rings[0][j_next], rings[0][j], v_root))
        
    # Cap tip
    tip_center = sum((v.co for v in rings[-1]), Vector()) / n_cross
    v_tip = bm.verts.new(tip_center + dir_vec * 0.05)
    for j in range(n_cross):
        j_next = (j + 1) % n_cross
        bm.faces.new((rings[-1][j], rings[-1][j_next], v_tip))
        
    bm.normal_update()
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    return bpy.data.objects.new(name, mesh)

def create_antler_tine_mesh(name, start_pos, yaw_deg, tilt_deg, length=0.45, r_base=0.05, r_tip=0.018, seed=0):
    """Generates finger-like tines tapering off upper margins of sub-blades."""
    random.seed(seed)
    bm = bmesh.new()
    
    yaw = math.radians(yaw_deg)
    tilt = math.radians(tilt_deg)
    
    dir_vec = Vector((
        math.cos(yaw) * math.sin(tilt),
        math.sin(yaw) * math.sin(tilt),
        math.cos(tilt)
    )).normalized()
    
    up = Vector((0, 0, 1))
    if abs(dir_vec.dot(up)) > 0.9:
        up = Vector((1, 0, 0))
    x_axis = dir_vec.cross(up).normalized()
    y_axis = x_axis.cross(dir_vec).normalized()
    
    n_seg = 8
    n_sides = 10
    rings = []
    
    for i in range(n_seg):
        t = i / (n_seg - 1)
        r = r_base * (1.0 - t) + r_tip * t
        center = start_pos + dir_vec * (length * t) + x_axis * (0.02 * (t**1.4) * math.sin(seed))
        
        ring = []
        for j in range(n_sides):
            ang = 2.0 * math.pi * j / n_sides
            ca, sa = math.cos(ang), math.sin(ang)
            pos = center + x_axis * (ca * r) + y_axis * (sa * r)
            ring.append(bm.verts.new(pos))
        rings.append(ring)
        
    for i in range(n_seg - 1):
        r1, r2 = rings[i], rings[i+1]
        for j in range(n_sides):
            j_next = (j + 1) % n_sides
            bm.faces.new((r1[j], r1[j_next], r2[j_next], r2[j]))
            
    v_tip = bm.verts.new(start_pos + dir_vec * (length * 1.04))
    for j in range(n_sides):
        j_next = (j + 1) % n_sides
        bm.faces.new((rings[-1][j], rings[-1][j_next], v_tip))
        
    bm.normal_update()
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    return bpy.data.objects.new(name, mesh)

def build_elkhorn_coral():
    clear_scene()
    random.seed(101)
    
    created_objects = []
    
    # 1. Natural rounded encrusting base mound
    base_obj = create_organic_base_mound("CoralBase", radius=1.75, height=0.45)
    bpy.context.collection.objects.link(base_obj)
    created_objects.append(base_obj)
    
    # 2. Central trunk
    trunk_obj = create_trunk("CoralTrunk", radius_bottom=0.75, radius_top=0.45, height=0.75)
    bpy.context.collection.objects.link(trunk_obj)
    created_objects.append(trunk_obj)
    
    # 3. Asymmetric primary palmate branches (broad antler fan layout)
    primary_branches = [
        {"yaw": 15.0,  "tilt": 48.0, "length": 2.2, "width": 1.45, "z_off": 0.50, "seed": 10},
        {"yaw": 85.0,  "tilt": 42.0, "length": 2.5, "width": 1.65, "z_off": 0.60, "seed": 20},
        {"yaw": 160.0, "tilt": 55.0, "length": 2.1, "width": 1.35, "z_off": 0.45, "seed": 30},
        {"yaw": 240.0, "tilt": 46.0, "length": 2.4, "width": 1.50, "z_off": 0.55, "seed": 40},
        {"yaw": 315.0, "tilt": 50.0, "length": 2.0, "width": 1.30, "z_off": 0.50, "seed": 50},
    ]
    
    for idx, p_cfg in enumerate(primary_branches):
        yaw = p_cfg["yaw"]
        tilt = p_cfg["tilt"]
        length = p_cfg["length"]
        width = p_cfg["width"]
        z_off = p_cfg["z_off"]
        seed = p_cfg["seed"]
        
        start_pos = Vector((0.15 * math.cos(math.radians(yaw)), 0.15 * math.sin(math.radians(yaw)), z_off))
        
        # Primary main blade
        b_obj = create_palmate_blade_mesh(f"Blade_P{idx}", start_pos, yaw, tilt, length, width, thickness=0.18, seed=seed)
        bpy.context.collection.objects.link(b_obj)
        created_objects.append(b_obj)
        
        # Branch fork split into two secondary palmate sub-blades
        growth_dir = Vector((
            math.cos(math.radians(yaw)) * math.sin(math.radians(tilt)),
            math.sin(math.radians(yaw)) * math.sin(math.radians(tilt)),
            math.cos(math.radians(tilt))
        )).normalized()
        fork_pos = start_pos + growth_dir * (length * 0.58)
        
        sub1_yaw = yaw - random.uniform(20.0, 35.0)
        sub1_tilt = tilt - random.uniform(5.0, 15.0)
        b_sub1 = create_palmate_blade_mesh(f"Blade_S{idx}_1", fork_pos, sub1_yaw, sub1_tilt, length=length*0.55, max_width=width*0.65, thickness=0.14, seed=seed+1)
        bpy.context.collection.objects.link(b_sub1)
        created_objects.append(b_sub1)
        
        sub2_yaw = yaw + random.uniform(20.0, 35.0)
        sub2_tilt = tilt + random.uniform(5.0, 15.0)
        b_sub2 = create_palmate_blade_mesh(f"Blade_S{idx}_2", fork_pos, sub2_yaw, sub2_tilt, length=length*0.60, max_width=width*0.70, thickness=0.14, seed=seed+2)
        bpy.context.collection.objects.link(b_sub2)
        created_objects.append(b_sub2)
        
        # Attach solid tines at ends of sub-blades
        for sub_idx, (sb_yaw, sb_tilt, sb_len) in enumerate([(sub1_yaw, sub1_tilt, length*0.55), (sub2_yaw, sub2_tilt, length*0.60)]):
            sb_dir = Vector((
                math.cos(math.radians(sb_yaw)) * math.sin(math.radians(sb_tilt)),
                math.sin(math.radians(sb_yaw)) * math.sin(math.radians(sb_tilt)),
                math.cos(math.radians(sb_tilt))
            )).normalized()
            tine_start = fork_pos + sb_dir * (sb_len * 0.88)
            
            for t_i in range(3):
                t_yaw = sb_yaw + (t_i - 1) * 16.0
                t_tilt = sb_tilt + random.uniform(-6.0, 6.0)
                t_obj = create_antler_tine_mesh(f"Tine_{idx}_{sub_idx}_{t_i}", tine_start, t_yaw, t_tilt, length=0.45, r_base=0.05, r_tip=0.018, seed=seed+10+t_i)
                bpy.context.collection.objects.link(t_obj)
                created_objects.append(t_obj)
                
    # 4. Join all base, trunk, blade, and tine objects into one active object
    bpy.ops.object.select_all(action='DESELECT')
    for obj in created_objects:
        obj.select_set(True)
        
    master_obj = base_obj
    bpy.context.view_layer.objects.active = master_obj
    bpy.ops.object.join()
    master_obj.name = "Elkhorn_Coral"
    
    # 5. Voxel remesh to fuse base, trunk, branches, and tines into a single continuous manifold mesh
    remesh_mod = master_obj.modifiers.new(name="VoxelRemesh", type='REMESH')
    remesh_mod.mode = 'VOXEL'
    remesh_mod.voxel_size = 0.022
    remesh_mod.use_smooth_shade = True
    bpy.ops.object.modifier_apply(modifier=remesh_mod.name)
    
    # 6. Smooth organic transitions
    smooth_mod = master_obj.modifiers.new(name="Smooth", type='SMOOTH')
    smooth_mod.factor = 0.5
    smooth_mod.iterations = 2
    bpy.ops.object.modifier_apply(modifier=smooth_mod.name)
    
    # 7. Add rough, granular surface texture across all faces via displacement
    disp_tex = bpy.data.textures.new(name="GranularCoralTexture", type='CLOUDS')
    disp_tex.noise_scale = 0.02
    disp_tex.contrast = 1.2
    
    displace_mod = master_obj.modifiers.new(name="GranularDisplace", type='DISPLACE')
    displace_mod.texture = disp_tex
    displace_mod.strength = 0.014
    bpy.ops.object.modifier_apply(modifier=displace_mod.name)
    
    # Ensure smooth shading
    for poly in master_obj.data.polygons:
        poly.use_smooth = True
        
    master_obj.location = (0, 0, 0)

build_elkhorn_coral()
