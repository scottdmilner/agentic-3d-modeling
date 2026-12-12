import bpy
import bmesh
import math
import random
from mathutils import Vector, Euler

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

def keep_largest_component(obj):
    """Purges any disconnected floating mesh fragments, keeping only the single main body."""
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    
    verts = set(bm.verts)
    components = []
    
    while verts:
        start_v = next(iter(verts))
        component = set()
        queue = [start_v]
        component.add(start_v)
        while queue:
            curr = queue.pop()
            for edge in curr.link_edges:
                other = edge.other_vert(curr)
                if other in verts and other not in component:
                    component.add(other)
                    queue.append(other)
        verts -= component
        components.append(component)
        
    if len(components) > 1:
        components.sort(key=len, reverse=True)
        largest = components[0]
        to_delete = [v for v in bm.verts if v not in largest]
        bmesh.ops.delete(bm, geom=to_delete, context='VERTS')
        
    bm.to_mesh(obj.data)
    bm.free()
    obj.data.update()

def create_palmate_antler_branch(name, length=3.0, max_width=2.0, thickness=0.25, tine_count=6, seed=0):
    """Generates a broad, flattened palmate antler blade with organic lobed tines along top margin."""
    random.seed(seed)
    bm = bmesh.new()
    
    nu = 30  # Longitudinal rings
    nv = 32  # Radial resolution
    
    rings = []
    
    for i in range(nu):
        u = i / (nu - 1)
        
        # Palmate expansion profile: stout trunk expanding into wide blade
        if u < 0.18:
            w = 0.40 + (max_width * 0.48 - 0.40) * (u / 0.18)
        elif u < 0.75:
            u_rel = (u - 0.18) / 0.57
            w = max_width * (0.48 + 0.52 * math.sin(u_rel * math.pi * 0.5))
        else:
            u_rel = (u - 0.75) / 0.25
            w = max_width * (1.0 - 0.08 * u_rel)
            
        # Structural blade thickness
        th = thickness * (1.30 - 0.55 * u)
        
        # Upward trajectory, subtle curvature and cupping across blade face
        z_base = u * length
        y_cup = 0.10 * (w / max_width) * math.sin(u * math.pi)
        x_drift = 0.08 * math.sin(u * math.pi * 1.2 + seed)
        
        ring_verts = []
        for j in range(nv):
            angle = 2.0 * math.pi * j / nv
            cos_a = math.cos(angle)
            sin_a = math.sin(angle)
            
            # Lobed tines along upper fan margin
            if u > 0.45:
                u_tine = (u - 0.45) / 0.55
                lobe_wave = 0.16 * length * (u_tine ** 1.4) * math.cos(tine_count * math.pi * cos_a)
            else:
                lobe_wave = 0.0
                
            edge_ruffle = 0.015 * math.sin(6.0 * angle + u * 10.0 + seed)
            
            px = cos_a * (w * 0.5) + x_drift
            py = sin_a * (th * 0.5) + (cos_a ** 2) * y_cup + edge_ruffle
            pz = z_base + lobe_wave
            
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
            
    # Bottom cap
    v_bot = bm.verts.new((0, 0, -0.05))
    for j in range(nv):
        j_next = (j + 1) % nv
        bm.faces.new((rings[0][j_next], rings[0][j], v_bot))
        
    # Top cap
    v_top = bm.verts.new((0, 0, length * 1.05))
    for j in range(nv):
        j_next = (j + 1) % nv
        bm.faces.new((rings[-1][j], rings[-1][j_next], v_top))

    bm.normal_update()
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    
    return bpy.data.objects.new(name, mesh)

def create_encrusting_base(name="CoralBase", radius=2.2, height=0.7):
    """Generates the solid basal mound from which main palmate branches originate."""
    bm = bmesh.new()
    n_rings = 12
    n_seg = 32
    
    rings = []
    for r in range(n_rings):
        v_factor = r / (n_rings - 1)
        z = height * (1.0 - (v_factor ** 1.5))
        curr_rad = radius * (0.35 + 0.65 * v_factor)
        
        ring_verts = []
        for s in range(n_seg):
            angle = 2.0 * math.pi * s / n_seg
            r_noise = 1.0 + 0.12 * math.sin(4.0 * angle + r * 0.5) + 0.05 * math.cos(7.0 * angle)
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

def build_elkhorn_coral():
    clear_scene()
    
    created_objects = []
    
    # 1. Encrusting central basal mass
    base_obj = create_encrusting_base("CoralBase", radius=2.2, height=0.7)
    bpy.context.collection.objects.link(base_obj)
    created_objects.append(base_obj)
    
    # 2. Major broad palmate antler branches (fanning outward)
    antler_configs = [
        # Primary outer sweeping palmate antlers
        {"length": 3.2, "max_width": 2.2, "thickness": 0.26, "n_tines": 6, "yaw": 0,   "tilt": 40, "roll": 5,   "pos": (0.20, 0.05, 0.10)},
        {"length": 3.0, "max_width": 2.0, "thickness": 0.24, "n_tines": 5, "yaw": 55,  "tilt": 48, "roll": -8,  "pos": (0.15, 0.18, 0.10)},
        {"length": 3.5, "max_width": 2.4, "thickness": 0.28, "n_tines": 7, "yaw": 115, "tilt": 35, "roll": 10,  "pos": (-0.05, 0.22, 0.10)},
        {"length": 3.1, "max_width": 2.1, "thickness": 0.25, "n_tines": 6, "yaw": 170, "tilt": 42, "roll": -6,  "pos": (-0.22, 0.08, 0.10)},
        {"length": 3.3, "max_width": 2.3, "thickness": 0.27, "n_tines": 6, "yaw": 230, "tilt": 38, "roll": 12,  "pos": (-0.15, -0.18, 0.10)},
        {"length": 2.9, "max_width": 1.9, "thickness": 0.23, "n_tines": 5, "yaw": 290, "tilt": 50, "roll": -5,  "pos": (0.12, -0.15, 0.10)},
        
        # Secondary inner filling palmate antlers
        {"length": 2.4, "max_width": 1.5, "thickness": 0.22, "n_tines": 4, "yaw": 30,  "tilt": 25, "roll": 0,   "pos": (0.06, 0.06, 0.25)},
        {"length": 2.6, "max_width": 1.6, "thickness": 0.22, "n_tines": 5, "yaw": 145, "tilt": 28, "roll": -4,  "pos": (-0.08, 0.08, 0.25)},
        {"length": 2.5, "max_width": 1.5, "thickness": 0.21, "n_tines": 4, "yaw": 250, "tilt": 22, "roll": 6,   "pos": (0.02, -0.08, 0.25)},
    ]
    
    for idx, cfg in enumerate(antler_configs):
        a_obj = create_palmate_antler_branch(
            name=f"PalmateAntler_{idx}",
            length=cfg["length"],
            max_width=cfg["max_width"],
            thickness=cfg["thickness"],
            tine_count=cfg["n_tines"],
            seed=idx * 17 + 3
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
        
    # 3. Join all separate objects into a single mesh for volumetric fusion
    bpy.ops.object.select_all(action='DESELECT')
    for o in created_objects:
        o.select_set(True)
        
    bpy.context.view_layer.objects.active = base_obj
    bpy.ops.object.join()
    
    coral_obj = base_obj
    coral_obj.name = "Elkhorn_Coral"
    
    # 4. Seamless Voxel Remesh to weld all overlapping palmate branches into one continuous volume
    remesh_mod = coral_obj.modifiers.new(name="VoxelRemesh", type='REMESH')
    remesh_mod.mode = 'VOXEL'
    remesh_mod.voxel_size = 0.025
    remesh_mod.adaptivity = 0.0
    
    bpy.ops.object.modifier_apply(modifier=remesh_mod.name)
    
    # 5. Purge any disconnected geometric fragments to guarantee 100% solid single manifold body
    keep_largest_component(coral_obj)
    
    # 6. Apply Smooth Shading
    for poly in coral_obj.data.polygons:
        poly.use_smooth = True
        
    # 7. Apply Subdivision Surface for organic curvature
    subsurf = coral_obj.modifiers.new(name="Subsurf", type='SUBSURF')
    subsurf.levels = 1
    subsurf.render_levels = 2
    
    # 8. Apply procedural skeleton texture via Displacement modifier
    disp_tex = bpy.data.textures.new(name="GranularTexture", type='CLOUDS')
    disp_tex.noise_scale = 0.02
    disp_tex.contrast = 1.3
    
    displace = coral_obj.modifiers.new(name="GranularDisplace", type='DISPLACE')
    displace.texture = disp_tex
    displace.strength = 0.015
    
    coral_obj.location = (0, 0, 0)

build_elkhorn_coral()