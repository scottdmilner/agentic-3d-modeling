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

def create_encrusting_base(name="CoralBase", radius=2.2, height=0.55):
    """Generates a solid grounded basal mound from which palmate branches emerge."""
    bm = bmesh.new()
    
    n_rings = 10
    n_seg = 36
    rings = []
    
    for r in range(n_rings):
        vf = r / (n_rings - 1)
        z = height * (1.0 - (vf ** 1.4))
        rad = radius * (0.3 + 0.7 * vf)
        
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

def create_palmate_antler_branch(name, seed=0, pos=(0, 0, 0.3), dir_vec=(0, 0, 1), fan_normal=(0, 1, 0), scale=1.0, length=3.2, max_width=2.1, n_tines=5):
    """Generates a broad, flattened palmate antler blade with fully integrated/overlapping digitated tines."""
    random.seed(seed)
    bm = bmesh.new()
    
    pos = Vector(pos)
    dir_v = Vector(dir_vec).normalized()
    fan_n = Vector(fan_normal).normalized()
    fan_n = (fan_n - dir_v * dir_v.dot(fan_n)).normalized()
    side_v = dir_v.cross(fan_n).normalized()
    
    # 1. Main Flattened Blade Lofting
    nu = 28
    nv = 24
    
    rings = []
    for i in range(nu):
        u = i / (nu - 1)
        
        # Curving spine path outward and upward
        sway_side = 0.18 * math.sin(u * math.pi * 0.9 + seed) * scale
        sway_norm = 0.10 * math.cos(u * math.pi * 1.1 + seed) * scale
        spine_p = pos + dir_v * (u * length) + side_v * sway_side + fan_n * sway_norm
        
        # Width profile: narrow basal trunk rapidly expanding into broad, flat palmate antler blade
        if u < 0.25:
            w_fac = 0.30 + 0.50 * (u / 0.25)
        elif u < 0.82:
            w_fac = 0.80 + 0.20 * math.sin(((u - 0.25) / 0.57) * (math.pi / 2.0))
        else:
            w_fac = 1.0 - 0.15 * ((u - 0.82) / 0.18)**2
            
        w = max_width * scale * w_fac
        th = (0.32 * (1.0 - 0.65 * u) + 0.11) * scale
        ruffle_amp = 0.05 * scale * (u ** 1.2)
        
        ring = []
        for j in range(nv):
            angle = 2.0 * math.pi * j / nv
            ca = math.cos(angle)
            sa = math.sin(angle)
            
            # Superellipse cross-section to form blade-like broad ribbon
            px = math.copysign(abs(ca) ** 0.58, ca) * (w * 0.5)
            py = sa * (th * 0.5)
            
            # Natural wavy edge undulation
            edge_factor = abs(ca) ** 2.5
            py += ruffle_amp * edge_factor * math.sin(6.0 * angle + u * 8.0 + seed)
            
            v_coord = spine_p + side_v * px + fan_n * py
            ring.append(bm.verts.new(v_coord))
        rings.append(ring)
        
    for i in range(nu - 1):
        r1 = rings[i]
        r2 = rings[i+1]
        for j in range(nv):
            jn = (j + 1) % nv
            bm.faces.new((r1[j], r1[jn], r2[jn], r2[j]))
            
    # Bottom trunk cap (submerged in base)
    v_bot = bm.verts.new(pos - dir_v * (0.15 * scale))
    for j in range(nv):
        jn = (j + 1) % nv
        bm.faces.new((rings[0][jn], rings[0][j], v_bot))
        
    # Top blade dome cap
    spine_top = pos + dir_v * length
    v_top = bm.verts.new(spine_top + dir_v * (0.12 * scale))
    for j in range(nv):
        jn = (j + 1) % nv
        bm.faces.new((rings[-1][j], rings[-1][jn], v_top))
        
    # 2. Digitated Tines (Antler points) deeply anchored inside upper blade body to avoid floating islands
    if n_tines > 0:
        tine_nu = 12
        tine_nv = 16
        blade_top_width = max_width * scale * 0.90
        
        for k in range(n_tines):
            frac = (k + 0.5) / n_tines
            side_offset = (-0.42 + 0.84 * frac) * blade_top_width
            
            # Base anchored inside upper blade volume at u ~ 0.55
            u_anchor = 0.55
            anchor_pos = pos + dir_v * (u_anchor * length) + side_v * side_offset
            
            spread_angle = (-0.55 + 1.10 * frac)
            tine_dir = (dir_v + side_v * spread_angle * 0.65 + fan_n * random.uniform(-0.12, 0.12)).normalized()
            tine_side = tine_dir.cross(fan_n).normalized()
            
            tine_len = length * 0.58 * random.uniform(0.9, 1.2)
            tine_rad_base = (blade_top_width / (n_tines * 1.15)) * random.uniform(0.85, 1.12)
            
            tine_rings = []
            for ti in range(tine_nu):
                tu = ti / (tine_nu - 1)
                t_pos = anchor_pos + tine_dir * (tu * tine_len)
                
                # Smooth tapering tip
                r_curr = tine_rad_base * math.sqrt(max(0.02, 1.0 - tu * 0.85))
                
                t_ring = []
                for tj in range(tine_nv):
                    ta = 2.0 * math.pi * tj / tine_nv
                    tc = math.cos(ta)
                    ts = math.sin(ta)
                    
                    t_px = tc * r_curr
                    t_py = ts * (r_curr * 0.75)
                    
                    tv_coord = t_pos + tine_side * t_px + fan_n * t_py
                    t_ring.append(bm.verts.new(tv_coord))
                tine_rings.append(t_ring)
                
            for ti in range(tine_nu - 1):
                tr1 = tine_rings[ti]
                tr2 = tine_rings[ti+1]
                for tj in range(tine_nv):
                    tjn = (tj + 1) % tine_nv
                    bm.faces.new((tr1[tj], tr1[tjn], tr2[tjn], tr2[tj]))
                    
            # Tine bottom inner cap
            v_tine_bot = bm.verts.new(anchor_pos - tine_dir * 0.1)
            for tj in range(tine_nv):
                tjn = (tj + 1) % tine_nv
                bm.faces.new((tine_rings[0][tjn], tine_rings[0][tj], v_tine_bot))
                
            # Tine top tip cap
            v_tine_top = bm.verts.new(anchor_pos + tine_dir * (tine_len + tine_rad_base * 0.2))
            for tj in range(tine_nv):
                tjn = (tj + 1) % tine_nv
                bm.faces.new((tine_rings[-1][tj], tine_rings[-1][tjn], v_tine_top))

    bm.normal_update()
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    
    return bpy.data.objects.new(name, mesh)

def keep_largest_component(obj):
    """Deletes all isolated/floating mesh fragments, keeping strictly the single main continuous coral structure."""
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    
    verts = set(bm.verts)
    components = []
    
    while verts:
        start_v = next(iter(verts))
        component = set()
        queue = [start_v]
        verts.remove(start_v)
        
        while queue:
            v = queue.pop()
            component.add(v)
            for e in v.link_edges:
                other = e.other_vert(v)
                if other in verts:
                    verts.remove(other)
                    queue.append(other)
        components.append(component)
        
    if len(components) > 1:
        components.sort(key=lambda c: len(c), reverse=True)
        for comp in components[1:]:
            bmesh.ops.delete(bm, geom=list(comp), context='VERTS')
            
        bm.to_mesh(obj.data)
        obj.data.update()
        
    bm.free()

def apply_granular_surface_noise(obj, strength=0.014):
    """Applies realistic geometric granular corallite roughness displacement across all continuous surfaces."""
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    bm.normal_update()
    
    for v in bm.verts:
        x, y, z = v.co.x, v.co.y, v.co.z
        
        n1 = math.sin(x * 32.0 + y * 26.0) * math.cos(z * 29.0)
        n2 = math.sin(y * 64.0 + z * 58.0) * 0.45
        n3 = math.cos(x * 110.0 + z * 95.0 + y * 85.0) * 0.22
        
        disp = (n1 + n2 + n3) * strength
        v.co += v.normal * disp
        
    bm.normal_update()
    bm.to_mesh(obj.data)
    bm.free()
    obj.data.update()

def build_elkhorn_coral():
    clear_scene()
    
    created_objects = []
    
    # 1. Heavy grounded encrusting base
    base_obj = create_encrusting_base("CoralBase", radius=2.1, height=0.55)
    bpy.context.collection.objects.link(base_obj)
    created_objects.append(base_obj)
    
    # 2. Main broad, sweeping palmate antler branch configurations
    branch_configs = [
        # Center broad palmate fan
        {
            "pos": (0.0, -0.10, 0.20),
            "dir": (0.08, 0.28, 0.95),
            "norm": (0.0, 0.95, -0.28),
            "length": 3.4, "max_width": 2.2, "n_tines": 6, "scale": 1.10
        },
        # Major Left Sweeping Antler
        {
            "pos": (-0.45, 0.05, 0.22),
            "dir": (-0.68, 0.20, 0.70),
            "norm": (0.18, 0.95, 0.20),
            "length": 3.1, "max_width": 1.95, "n_tines": 5, "scale": 1.05
        },
        # Major Right Sweeping Antler
        {
            "pos": (0.45, 0.08, 0.22),
            "dir": (0.68, 0.22, 0.70),
            "norm": (-0.18, 0.95, 0.20),
            "length": 3.2, "max_width": 2.0, "n_tines": 5, "scale": 1.05
        },
        # Rear High Fan Blade
        {
            "pos": (0.0, 0.40, 0.25),
            "dir": (-0.05, -0.45, 0.89),
            "norm": (0.95, -0.05, 0.25),
            "length": 2.9, "max_width": 1.8, "n_tines": 5, "scale": 1.0
        },
        # Secondary Inner Left Fan
        {
            "pos": (-0.30, -0.15, 0.25),
            "dir": (-0.40, 0.40, 0.82),
            "norm": (0.65, 0.70, 0.25),
            "length": 2.6, "max_width": 1.5, "n_tines": 4, "scale": 0.90
        },
        # Secondary Inner Right Fan
        {
            "pos": (0.30, -0.15, 0.25),
            "dir": (0.40, 0.40, 0.82),
            "norm": (-0.65, 0.70, 0.25),
            "length": 2.6, "max_width": 1.5, "n_tines": 4, "scale": 0.90
        },
        # Lower Front Lateral Blade Extension
        {
            "pos": (0.05, -0.40, 0.18),
            "dir": (0.15, -0.65, 0.74),
            "norm": (-0.95, -0.15, 0.28),
            "length": 2.3, "max_width": 1.4, "n_tines": 3, "scale": 0.85
        }
    ]
    
    for idx, cfg in enumerate(branch_configs):
        b_obj = create_palmate_antler_branch(
            name=f"PalmateBranch_{idx}",
            seed=idx * 43 + 17,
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
    
    # 4. Seamlessly fuse all branches and tines using Voxel Remesh
    remesh = coral_obj.modifiers.new(name="VoxelRemesh", type='REMESH')
    remesh.mode = 'VOXEL'
    remesh.voxel_size = 0.03
    remesh.adaptivity = 0.0
    
    bpy.ops.object.modifier_apply(modifier=remesh.name)
    
    # 5. Clean up any loose voxel artifacts to guarantee 100% single connected mesh structure
    keep_largest_component(coral_obj)
    
    # 6. Enable smooth shading
    bpy.ops.object.shade_smooth()
    
    # 7. Apply procedural surface displacement for rough granular corallite texture
    apply_granular_surface_noise(coral_obj, strength=0.014)
    
    # 8. Align object base flush at ground Z=0
    coral_obj.location = (0, 0, 0)
    bpy.context.view_layer.update()
    min_z = min((coral_obj.matrix_world @ v.co).z for v in coral_obj.data.vertices)
    coral_obj.location.z -= min_z

build_elkhorn_coral()
