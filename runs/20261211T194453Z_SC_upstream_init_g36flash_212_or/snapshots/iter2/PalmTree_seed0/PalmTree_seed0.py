import bpy
import bmesh
import math
import random
from mathutils import Vector, Matrix, Euler

# Set random seed for reproducible geometry
random.seed(42)

def clear_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)

def create_materials():
    # Trunk Bark Material
    mat_trunk = bpy.data.materials.new(name="Mat_Trunk")
    mat_trunk.use_nodes = True
    bsdf = mat_trunk.node_tree.nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs["Base Color"].default_value = (0.38, 0.28, 0.20, 1.0)
        bsdf.inputs["Roughness"].default_value = 0.85

    # Fibrous Stubs Material
    mat_stubs = bpy.data.materials.new(name="Mat_Stubs")
    mat_stubs.use_nodes = True
    bsdf = mat_stubs.node_tree.nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs["Base Color"].default_value = (0.24, 0.15, 0.09, 1.0)
        bsdf.inputs["Roughness"].default_value = 0.9

    # Fresh Frond Leaf Material
    mat_frond = bpy.data.materials.new(name="Mat_Frond")
    mat_frond.use_nodes = True
    bsdf = mat_frond.node_tree.nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs["Base Color"].default_value = (0.12, 0.48, 0.10, 1.0)
        bsdf.inputs["Roughness"].default_value = 0.35

    # Dry Lower Frond Material
    mat_dry = bpy.data.materials.new(name="Mat_DryFrond")
    mat_dry.use_nodes = True
    bsdf = mat_dry.node_tree.nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs["Base Color"].default_value = (0.50, 0.36, 0.18, 1.0)
        bsdf.inputs["Roughness"].default_value = 0.8

    return mat_trunk, mat_stubs, mat_frond, mat_dry

def build_trunk(height=11.5, base_r=0.42, bulge_r=0.68, bulge_z=4.8, top_r=0.28, mat=None):
    mesh = bpy.data.meshes.new("TrunkMesh")
    obj = bpy.data.objects.new("Trunk", mesh)
    bpy.context.collection.objects.link(obj)
    
    if mat:
        obj.data.materials.append(mat)
        
    bm = bmesh.new()
    
    n_rings = 160
    n_seg = 32
    ring_verts = []
    
    for i in range(n_rings + 1):
        t = i / n_rings
        z = t * height
        
        # Mid-section Gaussian bulge
        bulge_weight = math.exp(-((z - bulge_z) ** 2) / 3.2)
        r_base_shape = base_r * (1.0 - t * 0.55) + top_r * (t * 0.55)
        r = r_base_shape + (bulge_r - r_base_shape) * bulge_weight
        
        # Pronounced horizontal ridges
        ridge_freq = 36.0
        ridge_amp = 0.032 * (1.0 - t * 0.2)
        r += math.cos(z * ridge_freq) * ridge_amp
        
        row = []
        for j in range(n_seg):
            angle = (j / n_seg) * 2 * math.pi
            r_noise = r * (1.0 + 0.01 * math.sin(angle * 5 + z * 2))
            x = r_noise * math.cos(angle)
            y = r_noise * math.sin(angle)
            v = bm.verts.new((x, y, z))
            row.append(v)
        ring_verts.append(row)
        
    for i in range(n_rings):
        r1 = ring_verts[i]
        r2 = ring_verts[i+1]
        for j in range(n_seg):
            j_next = (j + 1) % n_seg
            bm.faces.new([r1[j], r1[j_next], r2[j_next], r2[j]])
            
    # Cap bottom
    bm.faces.new(ring_verts[0])
    
    bm.to_mesh(mesh)
    bm.free()
    
    for poly in mesh.polygons:
        poly.use_smooth = True
        
    return obj

def build_stubs(height=11.5, bulge_z=4.8, bulge_r=0.68, base_r=0.42, top_r=0.28, mat=None):
    bm = bmesh.new()
    
    num_stubs = 320
    golden_ratio = (1 + math.sqrt(5)) / 2
    
    for i in range(num_stubs):
        t = i / num_stubs
        z = 2.2 + t * 8.0  # Dense cluster on middle/upper trunk bulge
        
        bulge_weight = math.exp(-((z - bulge_z) ** 2) / 3.2)
        r_base_shape = base_r * (1.0 - (z/height) * 0.55) + top_r * ((z/height) * 0.55)
        r = r_base_shape + (bulge_r - r_base_shape) * bulge_weight
        
        angle = i * 2.0 * math.pi / (golden_ratio ** 2)
        
        x = r * math.cos(angle)
        y = r * math.sin(angle)
        
        out_dir = Vector((math.cos(angle), math.sin(angle), 0.0)).normalized()
        norm_dir = Vector((math.cos(angle), math.sin(angle), 0.3)).normalized()
        up_dir = Vector((0, 0, 1))
        tangent = out_dir.cross(up_dir).normalized()
        
        stub_len = 0.22 + random.uniform(-0.02, 0.04)
        if 3.5 <= z <= 7.0:
            stub_len *= 1.4
            
        w = 0.07 * (1.0 + random.uniform(-0.1, 0.1))
        
        p_base_l = Vector((x, y, z)) - tangent * w
        p_base_r = Vector((x, y, z)) + tangent * w
        p_base_top = Vector((x, y, z + 0.07))
        
        p_tip_l = Vector((x, y, z)) + norm_dir * stub_len - tangent * (w * 0.4) + Vector((0, 0, 0.05))
        p_tip_r = Vector((x, y, z)) + norm_dir * stub_len + tangent * (w * 0.4) + Vector((0, 0, 0.05))
        p_tip_mid = Vector((x, y, z)) + norm_dir * (stub_len * 1.15) + Vector((0, 0, 0.02))
        
        v0 = bm.verts.new(p_base_l)
        v1 = bm.verts.new(p_base_r)
        v2 = bm.verts.new(p_base_top)
        v3 = bm.verts.new(p_tip_l)
        v4 = bm.verts.new(p_tip_r)
        v5 = bm.verts.new(p_tip_mid)
        
        bm.faces.new([v0, v1, v4, v3])
        bm.faces.new([v0, v2, v3])
        bm.faces.new([v1, v2, v4])
        bm.faces.new([v3, v4, v5])

    mesh = bpy.data.meshes.new("StubsMesh")
    bm.to_mesh(mesh)
    bm.free()
    
    obj = bpy.data.objects.new("Trunk_Stubs", mesh)
    if mat:
        obj.data.materials.append(mat)
    bpy.context.collection.objects.link(obj)
    
    for poly in mesh.polygons:
        poly.use_smooth = True
        
    return obj

def create_fan_frond_mesh(
    fan_radius=2.2, 
    n_segments=26, 
    fan_angle_deg=160.0,
    petiole_len=2.5,
    petiole_curve=0.35
):
    bm = bmesh.new()
    
    # 1. Petiole (Stem)
    p_steps = 18
    prev_ring = None
    
    for i in range(p_steps + 1):
        t = i / p_steps
        y = t * petiole_len
        z = math.sin(t * math.pi * 0.5) * petiole_curve - (t ** 2.0) * 0.15
        
        w = 0.05 * (1.0 - t * 0.4)
        h = 0.022 * (1.0 - t * 0.3)
        
        v_bl = bm.verts.new((-w, y, z - h))
        v_br = bm.verts.new((w, y, z - h))
        v_tr = bm.verts.new((w * 0.7, y, z + h))
        v_tl = bm.verts.new((-w * 0.7, y, z + h))
        
        ring = [v_bl, v_br, v_tr, v_tl]
        
        if prev_ring:
            bm.faces.new([prev_ring[0], prev_ring[1], ring[1], ring[0]])
            bm.faces.new([prev_ring[1], prev_ring[2], ring[2], ring[1]])
            bm.faces.new([prev_ring[2], prev_ring[3], ring[3], ring[2]])
            bm.faces.new([prev_ring[3], prev_ring[0], ring[0], ring[3]])

        prev_ring = ring

    h_z = math.sin(math.pi * 0.5) * petiole_curve - 0.15
    hastula_pos = Vector((0, petiole_len, h_z))
    
    # 2. Fan Blade (Palmate pleated segments)
    fan_angle = math.radians(fan_angle_deg)
    start_angle = -fan_angle / 2.0
    
    n_rays = n_segments * 2 + 1
    ray_grid = []
    r_ratios = [0.05, 0.35, 0.68, 1.0]
    
    for r_idx in range(n_rays):
        t_ray = r_idx / (n_rays - 1)
        angle = start_angle + t_ray * fan_angle
        
        dx = math.sin(angle)
        dy = math.cos(angle)
        
        center_factor = math.cos((t_ray - 0.5) * math.pi * 0.65)
        cur_radius = fan_radius * (0.68 + 0.32 * center_factor)
        
        is_ridge = (r_idx % 2 == 0)
        pleat_z = 0.075 if is_ridge else -0.075
        
        ray_nodes = []
        for step_idx, r_frac in enumerate(r_ratios):
            dist = cur_radius * r_frac
            droop = -0.32 * (r_frac ** 2.0)
            p_z = pleat_z * math.sin(math.pi * min(1.0, r_frac * 1.2))
            
            px = hastula_pos.x + dx * dist
            py = hastula_pos.y + dy * dist
            pz = hastula_pos.z + droop + p_z
            
            # Notched split tip between segments
            if step_idx == 3 and not is_ridge:
                dist_notch = cur_radius * 0.72
                px = hastula_pos.x + dx * dist_notch
                py = hastula_pos.y + dy * dist_notch
                pz = hastula_pos.z - 0.32 * (0.72 ** 2.0)
            
            v = bm.verts.new((px, py, pz))
            ray_nodes.append(v)
            
        ray_grid.append(ray_nodes)
        
    for r_idx in range(n_rays - 1):
        col1 = ray_grid[r_idx]
        col2 = ray_grid[r_idx + 1]
        
        bm.faces.new([col1[0], col2[0], col2[1], col1[1]])
        bm.faces.new([col1[1], col2[1], col2[2], col1[2]])
        bm.faces.new([col1[2], col2[2], col2[3], col1[3]])
        
    mesh = bpy.data.meshes.new("FanFrond")
    bm.to_mesh(mesh)
    bm.free()
    
    for poly in mesh.polygons:
        poly.use_smooth = True
        
    return mesh

def build_crown_collar(trunk_top_z=11.5, mat=None):
    bm = bmesh.new()
    
    n_fibers = 100
    r_top = 0.28
    r_bottom = 0.44
    h = 0.8
    
    for i in range(n_fibers):
        angle = (i / n_fibers) * 2 * math.pi
        ca = math.cos(angle)
        sa = math.sin(angle)
        
        p0 = Vector((ca * r_top, sa * r_top, trunk_top_z))
        p1 = Vector((ca * r_bottom * 1.1, sa * r_bottom * 1.1, trunk_top_z - h))
        
        tangent = Vector((-sa, ca, 0)) * 0.035
        
        v0 = bm.verts.new(p0 - tangent)
        v1 = bm.verts.new(p0 + tangent)
        v2 = bm.verts.new(p1 + tangent * 1.3 + Vector((0, 0, random.uniform(-0.05, 0.05))))
        v3 = bm.verts.new(p1 - tangent * 1.3 + Vector((0, 0, random.uniform(-0.05, 0.05))))
        
        bm.faces.new([v0, v1, v2, v3])
        
    mesh = bpy.data.meshes.new("CrownCollarMesh")
    bm.to_mesh(mesh)
    bm.free()
    
    obj = bpy.data.objects.new("Crown_Collar", mesh)
    if mat:
        obj.data.materials.append(mat)
    bpy.context.collection.objects.link(obj)
    
    for poly in mesh.polygons:
        poly.use_smooth = True
        
    return obj

def build_crown(trunk_top_z=11.5, mat_frond=None, mat_dry=None):
    mesh_large = create_fan_frond_mesh(fan_radius=2.3, n_segments=26, fan_angle_deg=170.0, petiole_len=2.7, petiole_curve=0.38)
    mesh_medium = create_fan_frond_mesh(fan_radius=1.85, n_segments=22, fan_angle_deg=150.0, petiole_len=2.2, petiole_curve=0.28)
    mesh_small = create_fan_frond_mesh(fan_radius=1.4, n_segments=18, fan_angle_deg=135.0, petiole_len=1.6, petiole_curve=0.18)
    
    # All fronds emerge tightly around single growing top apex
    tiers = [
        # Top spear/young fronds (pointing up)
        (mesh_small, 5, 68.0, 0.08, (0.85, 0.95), False),
        # Upper tier
        (mesh_medium, 7, 42.0, 0.04, (0.95, 1.05), False),
        # Main spreading middle tier
        (mesh_large, 9, 12.0, 0.00, (1.0, 1.15), False),
        # Lower drooping tier
        (mesh_large, 8, -22.0, -0.04, (0.95, 1.1), False),
        # Steeply drooping lower fronds
        (mesh_medium, 6, -55.0, -0.08, (0.9, 1.0), False),
        # Dry skirt fronds hanging down around top trunk
        (mesh_small, 5, -82.0, -0.12, (0.8, 0.95), True),
    ]
    
    phi = 0.0
    golden_angle = 137.508
    crown_group = []
    
    for mesh, count, base_pitch, z_off, s_range, is_dry in tiers:
        for i in range(count):
            azimuth = phi + random.uniform(-10.0, 10.0)
            pitch = base_pitch + random.uniform(-4.0, 4.0)
            roll = random.uniform(-6.0, 6.0)
            s = random.uniform(s_range[0], s_range[1])
            
            obj = bpy.data.objects.new(f"Frond_{len(crown_group)}", mesh)
            bpy.context.collection.objects.link(obj)
            
            if is_dry and mat_dry:
                obj.data.materials.append(mat_dry)
            elif mat_frond:
                obj.data.materials.append(mat_frond)
                
            mod_sol = obj.modifiers.new(name="Solidify", type='SOLIDIFY')
            mod_sol.thickness = 0.008
            
            # Position at top apex with slight vertical offset inside dense crown
            obj.location = (0, 0, trunk_top_z + z_off)
            obj.rotation_mode = 'XYZ'
            obj.rotation_euler = (
                math.radians(pitch),
                math.radians(roll),
                math.radians(azimuth)
            )
            obj.scale = (s, s, s)
            
            phi += golden_angle
            crown_group.append(obj)
            
    return crown_group

def generate_palm_tree():
    clear_scene()
    
    mat_trunk, mat_stubs, mat_frond, mat_dry = create_materials()
    
    trunk_top_z = 11.5
    
    trunk_obj = build_trunk(height=trunk_top_z, base_r=0.42, bulge_r=0.68, bulge_z=4.8, top_r=0.28, mat=mat_trunk)
    stubs_obj = build_stubs(height=trunk_top_z, bulge_z=4.8, bulge_r=0.68, base_r=0.42, top_r=0.28, mat=mat_stubs)
    collar_obj = build_crown_collar(trunk_top_z=trunk_top_z, mat=mat_stubs)
    crown_objs = build_crown(trunk_top_z=trunk_top_z, mat_frond=mat_frond, mat_dry=mat_dry)
    
    # Parent all components to the main trunk
    stubs_obj.parent = trunk_obj
    collar_obj.parent = trunk_obj
    for frond in crown_objs:
        frond.parent = trunk_obj
        
    # Select trunk as active object
    bpy.ops.object.select_all(action='DESELECT')
    trunk_obj.select_set(True)
    bpy.context.view_layer.objects.active = trunk_obj

if __name__ == "__main__":
    generate_palm_tree()