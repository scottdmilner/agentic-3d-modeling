import bpy
import bmesh
import math
import random
from mathutils import Vector

def clear_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    for obj in list(bpy.data.objects):
        bpy.data.objects.remove(obj, do_unlink=True)
    bpy.context.scene.cursor.location = (0, 0, 0)

def build_saguaro_cactus():
    clear_scene()

    bm = bmesh.new()
    spine_bm = bmesh.new()
    
    # Create procedural materials
    mat_body = bpy.data.materials.new(name="CactusGreen")
    nodes_b = mat_body.node_tree.nodes
    bsdf_b = nodes_b.get("Principled BSDF")
    if bsdf_b:
        bsdf_b.inputs["Base Color"].default_value = (0.05, 0.22, 0.07, 1.0)
        bsdf_b.inputs["Roughness"].default_value = 0.5
        
    mat_spine = bpy.data.materials.new(name="SpineWhite")
    nodes_s = mat_spine.node_tree.nodes
    bsdf_s = nodes_s.get("Principled BSDF")
    if bsdf_s:
        bsdf_s.inputs["Base Color"].default_value = (0.95, 0.95, 0.90, 1.0)
        bsdf_s.inputs["Roughness"].default_value = 0.8

    areole_points = []  # tuple: (position_vector, normal_vector)

    # -------------------------------------------------------------
    # 1. Main Vertical Stem
    # -------------------------------------------------------------
    height = 4.2
    base_r = 0.48
    num_ribs = 14
    rib_depth = 0.07
    num_rings = 70

    stem_grid = []
    for ring_i in range(num_rings):
        t = ring_i / (num_rings - 1)
        z = t * height
        
        # Radial taper profile at base and top dome
        if t < 0.08:
            r_scale = math.sin((t / 0.08) * (math.pi / 2)) * 0.75 + 0.25
        elif t > 0.85:
            r_scale = math.cos(((t - 0.85) / 0.15) * (math.pi / 2))
        else:
            r_scale = 1.0
            
        r_curr = base_r * r_scale
        ring_verts = []
        total_sectors = num_ribs * 4
        
        for s in range(total_sectors):
            angle = (s / total_sectors) * 2.0 * math.pi
            rib_phase = math.cos(angle * num_ribs)
            r = r_curr + (rib_depth * r_scale * rib_phase)
            if r < 0.01:
                r = 0.01
                
            x = math.cos(angle) * r
            y = math.sin(angle) * r
            v = bm.verts.new((x, y, z))
            ring_verts.append(v)
            
            # Collect rib crest points for spine clusters
            if 2 < ring_i < num_rings - 2 and (ring_i % 2 == 0):
                if rib_phase > 0.95 and (s % 4 == 0):
                    norm = Vector((math.cos(angle), math.sin(angle), 0.0)).normalized()
                    areole_points.append((Vector((x, y, z)), norm))

        stem_grid.append(ring_verts)

    # Quad faces for main stem mesh
    for ring_i in range(num_rings - 1):
        r1 = stem_grid[ring_i]
        r2 = stem_grid[ring_i + 1]
        n_v = len(r1)
        for s in range(n_v):
            s_next = (s + 1) % n_v
            bm.faces.new((r1[s], r1[s_next], r2[s_next], r2[s]))

    # Dome tip closure for main stem
    top_v = bm.verts.new((0, 0, height))
    r_top = stem_grid[-1]
    n_v = len(r_top)
    for s in range(n_v):
        s_next = (s + 1) % n_v
        bm.faces.new((r_top[s], r_top[s_next], top_v))

    # -------------------------------------------------------------
    # 2. Lower-Left Curved Branch (Saguaro Arm)
    # -------------------------------------------------------------
    p0 = Vector((-0.3, 0.0, 1.3))
    p1 = Vector((-1.25, 0.0, 1.3))
    p2 = Vector((-1.25, 0.0, 2.9))
    
    arm_rings = 45
    arm_ribs = 10
    arm_rib_depth = 0.055
    arm_base_r = 0.36
    
    arm_grid = []
    
    for i in range(arm_rings):
        t = i / (arm_rings - 1)
        
        # Smooth Bezier path curve for arm trajectory
        pos = (1 - t)**2 * p0 + 2 * (1 - t) * t * p1 + t**2 * p2
        tangent = 2 * (1 - t) * (p1 - p0) + 2 * t * (p2 - p1)
        tangent.normalize()
        
        up = Vector((0, 1, 0))
        normal = tangent.cross(up).normalized()
        binormal = tangent.cross(normal).normalized()
        
        if t < 0.1:
            r_scale = 0.7 + 0.3 * (t / 0.1)
        elif t > 0.85:
            r_scale = math.cos(((t - 0.85) / 0.15) * (math.pi / 2))
        else:
            r_scale = 1.0
            
        r_curr = arm_base_r * r_scale
        ring_verts = []
        total_sectors = arm_ribs * 4
        
        for s in range(total_sectors):
            angle = (s / total_sectors) * 2.0 * math.pi
            rib_phase = math.cos(angle * arm_ribs)
            r = r_curr + (arm_rib_depth * r_scale * rib_phase)
            if r < 0.01:
                r = 0.01
                
            cos_a = math.cos(angle)
            sin_a = math.sin(angle)
            
            offset = normal * (cos_a * r) + binormal * (sin_a * r)
            v_co = pos + offset
            v = bm.verts.new(v_co)
            ring_verts.append(v)
            
            out_norm = (normal * cos_a + binormal * sin_a).normalized()
            
            if 2 < i < arm_rings - 2 and (i % 2 == 0):
                if rib_phase > 0.95 and (s % 4 == 0):
                    areole_points.append((v_co, out_norm))
                    
        arm_grid.append(ring_verts)

    # Faces for arm
    for ring_i in range(arm_rings - 1):
        r1 = arm_grid[ring_i]
        r2 = arm_grid[ring_i + 1]
        n_v = len(r1)
        for s in range(n_v):
            s_next = (s + 1) % n_v
            bm.faces.new((r1[s], r1[s_next], r2[s_next], r2[s]))

    # Tip closure for arm stem
    arm_top_pos = p2 + Vector((0, 0, 0.05))
    top_v_arm = bm.verts.new(arm_top_pos)
    r_top_arm = arm_grid[-1]
    n_v = len(r_top_arm)
    for s in range(n_v):
        s_next = (s + 1) % n_v
        bm.faces.new((r_top_arm[s], r_top_arm[s_next], top_v_arm))

    # Enable smooth shading for cactus body
    for f in bm.faces:
        f.smooth = True

    # -------------------------------------------------------------
    # 3. Dense White Spine Clusters
    # -------------------------------------------------------------
    random.seed(101)
    spine_len = 0.14
    spine_r = 0.005
    
    for origin, main_norm in areole_points:
        if abs(main_norm.z) < 0.9:
            ref = Vector((0, 0, 1))
        else:
            ref = Vector((1, 0, 0))
        t1 = main_norm.cross(ref).normalized()
        t2 = main_norm.cross(t1).normalized()
        
        num_spines = random.randint(14, 20)
        for _ in range(num_spines):
            theta = random.uniform(0.08, math.pi * 0.44)
            phi = random.uniform(0, 2 * math.pi)
            
            dir_vec = (main_norm * math.cos(theta) + 
                       t1 * (math.sin(theta) * math.cos(phi)) + 
                       t2 * (math.sin(theta) * math.sin(phi))).normalized()
            
            length = spine_len * random.uniform(0.75, 1.2)
            tip = origin + dir_vec * length
            
            perp1 = dir_vec.cross(t1).normalized() * spine_r
            if perp1.length == 0:
                perp1 = dir_vec.cross(t2).normalized() * spine_r
            perp2 = dir_vec.cross(perp1).normalized() * spine_r
            
            v1 = spine_bm.verts.new(origin + perp1)
            v2 = spine_bm.verts.new(origin + perp2)
            v3 = spine_bm.verts.new(origin - perp1)
            v4 = spine_bm.verts.new(origin - perp2)
            v_tip = spine_bm.verts.new(tip)
            
            f1 = spine_bm.faces.new((v1, v2, v_tip))
            f2 = spine_bm.faces.new((v2, v3, v_tip))
            f3 = spine_bm.faces.new((v3, v4, v_tip))
            f4 = spine_bm.faces.new((v4, v1, v_tip))
            
            for f in (f1, f2, f3, f4):
                f.smooth = True

    # -------------------------------------------------------------
    # Build Mesh Objects & Scene Graph
    # -------------------------------------------------------------
    mesh_body = bpy.data.meshes.new("CactusBodyMesh")
    bm.to_mesh(mesh_body)
    bm.free()
    
    obj_body = bpy.data.objects.new("CactusBody", mesh_body)
    obj_body.data.materials.append(mat_body)
    bpy.context.collection.objects.link(obj_body)
    
    subsurf = obj_body.modifiers.new(name="Subsurf", type='SUBSURF')
    subsurf.levels = 1
    subsurf.render_levels = 1

    mesh_spines = bpy.data.meshes.new("CactusSpinesMesh")
    spine_bm.to_mesh(mesh_spines)
    spine_bm.free()
    
    obj_spines = bpy.data.objects.new("CactusSpines", mesh_spines)
    obj_spines.data.materials.append(mat_spine)
    bpy.context.collection.objects.link(obj_spines)
    
    obj_spines.parent = obj_body

    bpy.context.view_layer.objects.active = obj_body
    obj_body.select_set(True)

if __name__ == "__main__":
    build_saguaro_cactus()
