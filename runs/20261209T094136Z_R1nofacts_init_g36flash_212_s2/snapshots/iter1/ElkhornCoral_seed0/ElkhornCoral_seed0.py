import bpy
import bmesh
import math
import random
from mathutils import Vector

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

def create_encrusting_base(name="CoralBase", radius=1.8, height=0.5):
    """Generates a solid grounded basal mound from which palmate branches emerge."""
    bm = bmesh.new()
    
    n_rings = 10
    n_seg = 32
    rings = []
    
    for r in range(n_rings):
        vf = r / (n_rings - 1)
        z = height * (1.0 - (vf ** 1.3))
        rad = radius * (0.35 + 0.65 * vf)
        
        ring = []
        for s in range(n_seg):
            ang = 2.0 * math.pi * s / n_seg
            r_noise = 1.0 + 0.08 * math.sin(5.0 * ang) + 0.05 * math.cos(7.0 * ang)
            x = math.cos(ang) * rad * r_noise
            y = math.sin(ang) * rad * r_noise
            vz = 0.0 if r == n_rings - 1 else z
            ring.append(bm.verts.new((x, y, vz)))
        rings.append(ring)
        
    for r in range(n_rings - 1):
        r1 = rings[r]
        r2 = rings[r+1]
        for s in range(n_seg):
            sn = (s + 1) % n_seg
            bm.faces.new((r1[s], r1[sn], r2[sn], r2[s]))
            
    v_top = bm.verts.new((0, 0, height))
    for s in range(n_seg):
        sn = (s + 1) % n_seg
        bm.faces.new((rings[0][s], rings[0][sn], v_top))
        
    bm.normal_update()
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    
    return bpy.data.objects.new(name, mesh)

def create_palmate_antler_branch(name, seed=0, pos=(0, 0, 0.3), dir_vec=(0, 0, 1), fan_normal=(0, 1, 0), scale=1.0, length=3.0, max_width=1.6, n_tines=5):
    """Generates a broad, flattened palmate antler blade that flares laterally and splits into finger tines."""
    random.seed(seed)
    bm = bmesh.new()
    
    pos = Vector(pos)
    dir_vec = Vector(dir_vec).normalized()
    fan_norm = Vector(fan_normal).normalized()
    fan_norm = (fan_norm - dir_vec * dir_vec.dot(fan_norm)).normalized()
    side_vec = dir_vec.cross(fan_norm).normalized()
    
    # 1. Main Flattened Blade Lofting (u from 0 to 0.70)
    nu = 24
    nv = 24
    u_split = 0.70
    
    rings = []
    for i in range(nu):
        u = (i / (nu - 1)) * u_split
        
        # Curving spine path
        s_pos = pos + dir_vec * (u * length)
        sway_side = 0.10 * math.sin(u * math.pi * 1.2 + seed) * scale
        sway_norm = 0.06 * math.cos(u * math.pi * 1.5 + seed) * scale
        s_pos += side_vec * sway_side + fan_norm * sway_norm
        
        # Palmate expansion: narrow trunk base flaring into wide paddle
        if u < 0.2:
            w_fac = 0.28 + 0.35 * (u / 0.2)
        else:
            w_fac = 0.63 + 0.37 * math.sin(((u - 0.2) / 0.5) * (math.pi / 2.0))
            
        w = max_width * scale * w_fac
        th = (0.26 * (1.0 - 0.5 * u) + 0.08) * scale
        ruffle = 0.04 * scale * u
        
        ring_verts = []
        for j in range(nv):
            angle = 2.0 * math.pi * j / nv
            ca = math.cos(angle)
            sa = math.sin(angle)
            
            # Stadium/flattened blade cross-section
            px = math.copysign(abs(ca) ** 0.65, ca) * (w * 0.5)
            py = sa * (th * 0.5)
            
            # Surface undulation along blade edges
            edge_weight = abs(ca) ** 2
            py += ruffle * edge_weight * math.sin(5.0 * angle + u * 10.0 + seed)
            
            v_coord = s_pos + side_vec * px + fan_norm * py
            ring_verts.append(bm.verts.new(v_coord))
            
        rings.append(ring_verts)
        
    for i in range(nu - 1):
        r1 = rings[i]
        r2 = rings[i+1]
        for j in range(nv):
            jn = (j + 1) % nv
            bm.faces.new((r1[j], r1[jn], r2[jn], r2[j]))
            
    # Bottom trunk cap
    v_bot = bm.verts.new(pos - dir_vec * (0.1 * scale))
    for j in range(nv):
        jn = (j + 1) % nv
        bm.faces.new((rings[0][jn], rings[0][j], v_bot))
        
    # 2. Palmate Tines (Antler points) along upper margin (u = 0.70 to 1.0)
    top_spine_pos = pos + dir_vec * (u_split * length)
    top_width = max_width * scale * 1.0
    
    tine_nu = 10
    tine_nv = 14
    
    for k in range(n_tines):
        frac = (k + 0.5) / n_tines
        offset_side = (-0.42 + 0.84 * frac) * top_width
        
        tine_base = top_spine_pos + side_vec * offset_side
        spread = (-0.45 + 0.90 * frac)
        tine_dir = (dir_vec + side_vec * spread + fan_norm * random.uniform(-0.1, 0.1)).normalized()
        tine_side = tine_dir.cross(fan_norm).normalized()
        
        tine_len = length * (1.0 - u_split) * random.uniform(0.9, 1.25)
        tine_rad = (top_width / (n_tines * 1.35)) * random.uniform(0.85, 1.15)
        
        tine_rings = []
        for ti in range(tine_nu):
            tu = ti / (tine_nu - 1)
            t_pos = tine_base + tine_dir * (tu * tine_len)
            
            # Smooth taper toward digitated tip
            r_curr = tine_rad * math.sqrt(max(0.01, 1.0 - tu * 0.85))
            
            t_ring = []
            for tj in range(tine_nv):
                ta = 2.0 * math.pi * tj / tine_nv
                tc = math.cos(ta)
                ts = math.sin(ta)
                
                t_px = tc * r_curr
                t_py = ts * (r_curr * 0.7)
                
                tv_coord = t_pos + tine_side * t_px + fan_norm * t_py
                t_ring.append(bm.verts.new(tv_coord))
            tine_rings.append(t_ring)
            
        for ti in range(tine_nu - 1):
            tr1 = tine_rings[ti]
            tr2 = tine_rings[ti+1]
            for tj in range(tine_nv):
                tjn = (tj + 1) % tine_nv
                bm.faces.new((tr1[tj], tr1[tjn], tr2[tjn], tr2[tj]))
                
        # Hemisphere cap on tine tip
        v_tip = bm.verts.new(tine_base + tine_dir * (tine_len + tine_rad * 0.2))
        for tj in range(tine_nv):
            tjn = (tj + 1) % tine_nv
            bm.faces.new((tine_rings[-1][tj], tine_rings[-1][tjn], v_tip))

    bm.normal_update()
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    
    return bpy.data.objects.new(name, mesh)

def apply_granular_surface_noise(obj, strength=0.015):
    """Applies geometric granular/corallite roughness displacement across all faces using BMesh."""
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    bm.normal_update()
    
    for v in bm.verts:
        x, y, z = v.co.x, v.co.y, v.co.z
        
        # Multi-frequency sine combination for organic granular texture
        n1 = math.sin(x * 35.0 + y * 27.0) * math.cos(z * 31.0)
        n2 = math.sin(y * 72.0 + z * 64.0) * 0.5
        n3 = math.cos(x * 125.0 + z * 115.0 + y * 95.0) * 0.25
        
        disp = (n1 + n2 + n3) * strength
        v.co += v.normal * disp
        
    bm.normal_update()
    bm.to_mesh(obj.data)
    bm.free()
    obj.data.update()

def build_elkhorn_coral():
    clear_scene()
    
    created_objects = []
    
    # 1. Base encrusting mound
    base_obj = create_encrusting_base("CoralBase", radius=1.7, height=0.45)
    bpy.context.collection.objects.link(base_obj)
    created_objects.append(base_obj)
    
    # 2. Main palmate antler branch configurations (sweeping upward and fanning outward)
    branch_configs = [
        # Center Primary Wide Fan
        {
            "pos": (0.0, -0.15, 0.25),
            "dir": (0.05, 0.30, 0.95),
            "norm": (0.0, 0.95, -0.30),
            "length": 3.2, "max_width": 1.7, "n_tines": 6, "scale": 1.05
        },
        # Major Left Sweeping Antler
        {
            "pos": (-0.40, 0.05, 0.28),
            "dir": (-0.60, 0.15, 0.78),
            "norm": (0.15, 0.96, 0.20),
            "length": 2.9, "max_width": 1.5, "n_tines": 5, "scale": 1.0
        },
        # Major Right Sweeping Antler
        {
            "pos": (0.40, 0.08, 0.28),
            "dir": (0.58, 0.18, 0.79),
            "norm": (-0.12, 0.96, 0.22),
            "length": 3.0, "max_width": 1.55, "n_tines": 5, "scale": 1.02
        },
        # Rear High Fan
        {
            "pos": (0.0, 0.35, 0.30),
            "dir": (-0.05, -0.35, 0.93),
            "norm": (0.96, -0.05, 0.25),
            "length": 2.7, "max_width": 1.35, "n_tines": 4, "scale": 0.95
        },
        # Secondary Inner Left Blade
        {
            "pos": (-0.25, -0.10, 0.32),
            "dir": (-0.35, 0.35, 0.86),
            "norm": (0.60, 0.76, 0.24),
            "length": 2.4, "max_width": 1.2, "n_tines": 4, "scale": 0.88
        },
        # Secondary Inner Right Blade
        {
            "pos": (0.25, -0.10, 0.32),
            "dir": (0.35, 0.35, 0.86),
            "norm": (-0.60, 0.76, 0.24),
            "length": 2.4, "max_width": 1.2, "n_tines": 4, "scale": 0.88
        },
        # Lower Front Lateral Spur
        {
            "pos": (0.10, -0.35, 0.22),
            "dir": (0.20, -0.50, 0.84),
            "norm": (-0.92, -0.20, 0.32),
            "length": 2.1, "max_width": 1.1, "n_tines": 3, "scale": 0.82
        }
    ]
    
    for idx, cfg in enumerate(branch_configs):
        b_obj = create_palmate_antler_branch(
            name=f"PalmateBranch_{idx}",
            seed=idx * 37 + 11,
            pos=cfg["pos"],
            dir_vec=cfg["dir"],
            fan_normal=cfg["norm"],
            scale=cfg["scale"],
            length=cfg["length"],
            max_width=cfg["max_width"],
            n_tines=cfg["n_tines"]
        )
        bpy.context.collection.objects.link(b_obj)
        created_objects.append(b_obj)
        
    # 3. Join all branch objects into a single mesh block
    bpy.ops.object.select_all(action='DESELECT')
    for obj in created_objects:
        obj.select_set(True)
        
    coral_obj = base_obj
    bpy.context.view_layer.objects.active = coral_obj
    bpy.ops.object.join()
    coral_obj.name = "Elkhorn_Coral"
    coral_obj.select_set(True)
    
    # 4. Seamlessly fuse all branches using Voxel Remesh
    remesh = coral_obj.modifiers.new(name="VoxelRemesh", type='REMESH')
    remesh.mode = 'VOXEL'
    remesh.voxel_size = 0.035
    remesh.adaptivity = 0.0
    
    bpy.ops.object.modifier_apply(modifier=remesh.name)
    
    # 5. Enable smooth shading across continuous mesh polygons
    bpy.ops.object.shade_smooth()
    
    # 6. Apply procedural geometric surface displacement for rough granular corallite detail
    apply_granular_surface_noise(coral_obj, strength=0.015)
    
    # 7. Position base flush at ground plane Z=0
    coral_obj.location = (0, 0, 0)
    bpy.context.view_layer.update()
    min_z = min((coral_obj.matrix_world @ v.co).z for v in coral_obj.data.vertices)
    coral_obj.location.z -= min_z

build_elkhorn_coral()