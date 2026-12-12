import bpy
import bmesh
import math
import random
from mathutils import Vector, Euler, Matrix

def clear_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.scene.cursor.location = (0, 0, 0)

def create_cactus_stem_mesh(name, height, base_radius, num_ribs, rib_depth, num_rings, curve_factor=0.0):
    """
    Creates a ribbed cactus stem mesh using procedural bmesh operations.
    """
    bm = bmesh.new()
    
    # Generate vertices in concentric ribbed rings along Z axis
    verts_grid = []
    
    for ring_i in range(num_rings):
        t = ring_i / (num_rings - 1)
        z = t * height
        
        # Radii shaping (taper at top and bottom)
        radius_scale = 1.0
        if t < 0.1:
            # Rounded bottom base
            radius_scale = math.sin((t / 0.1) * (math.pi / 2)) * 0.8 + 0.2
        elif t > 0.8:
            # Rounded top cap
            cap_t = (t - 0.8) / 0.2
            radius_scale = math.cos(cap_t * (math.pi / 2))
        
        # Curvature along length (for branching arms)
        x_offset = (t ** 2) * curve_factor
        
        r_current = base_radius * radius_scale
        
        ring_verts = []
        total_sectors = num_ribs * 4
        
        for s in range(total_sectors):
            angle = (s / total_sectors) * 2.0 * math.pi
            rib_phase = math.cos(angle * num_ribs) # Creates peaks and valleys
            
            # Modulate radius for deep ribs
            r_rib = r_current + (rib_depth * radius_scale * rib_phase)
            if r_rib < 0.01:
                r_rib = 0.01
                
            x = math.cos(angle) * r_rib + x_offset
            y = math.sin(angle) * r_rib
            
            v = bm.verts.new((x, y, z))
            ring_verts.append(v)
            
        verts_grid.append(ring_verts)
    
    # Connect faces
    for ring_i in range(num_rings - 1):
        r1 = verts_grid[ring_i]
        r2 = verts_grid[ring_i + 1]
        n_verts = len(r1)
        for s in range(n_verts):
            s_next = (s + 1) % n_verts
            v1 = r1[s]
            v2 = r1[s_next]
            v3 = r2[s_next]
            v4 = r2[s]
            bm.faces.new((v1, v2, v3, v4))
            
    # Cap top vertex
    top_z = height + 0.02
    top_v = bm.verts.new((curve_factor, 0, top_z))
    top_ring = verts_grid[-1]
    n_verts = len(top_ring)
    for s in range(n_verts):
        s_next = (s + 1) % n_verts
        bm.faces.new((top_ring[s], top_ring[s_next], top_v))
        
    bm.verts.ensure_lookup_table()
    bm.faces.ensure_lookup_table()
    
    # Smooth shading
    for f in bm.faces:
        f.smooth = True
        
    mesh = bpy.data.meshes.new(name + "_mesh")
    bm.to_mesh(mesh)
    bm.free()
    
    obj = bpy.data.objects.new(name, mesh)
    return obj

def generate_spine_cluster_mesh(num_spines=24, cluster_radius=0.15, spine_length=0.22):
    """
    Creates a single starburst hair/spine cluster mesh.
    """
    bm = bmesh.new()
    
    # Dense central woolly mass base
    bmesh.ops.create_uvsphere(bm, u_segments=8, v_segments=6, diameter=cluster_radius * 0.7)
    
    # Create individual tapering spine needles radiating outward
    for i in range(num_spines):
        # Upper hemisphere oriented vectors
        phi = random.uniform(0, 2 * math.pi)
        theta = random.uniform(0.1, math.pi * 0.48)
        
        dx = math.sin(theta) * math.cos(phi)
        dy = math.sin(theta) * math.sin(phi)
        dz = math.cos(theta)
        
        dir_vec = Vector((dx, dy, dz)).normalized()
        
        # Cone/Needle parameters
        length = spine_length * random.uniform(0.7, 1.1)
        base_r = 0.012
        
        # Simple pyramid spine stem
        v_base1 = bm.verts.new(Vector((-dy, dx, 0)).normalized() * base_r)
        v_base2 = bm.verts.new(Vector((dy, -dx, 0)).normalized() * base_r)
        v_tip = bm.verts.new(dir_vec * length)
        
        bm.faces.new((v_base1, v_base2, v_tip))
        
    mesh = bpy.data.meshes.new("SpineClusterMesh")
    bm.to_mesh(mesh)
    bm.free()
    return mesh

def populate_spines_on_cactus(cactus_obj, spine_mesh, num_ribs, spacing_z=0.15):
    """
    Places spine clusters densely along the outer rib crests of the cactus.
    """
    spine_obj = bpy.data.objects.new("SpineClusterInstancer", spine_mesh)
    bpy.context.collection.objects.link(spine_obj)
    
    # Create parent container for spine cluster duplicates
    spines_group = bpy.data.objects.new(cactus_obj.name + "_Spines", None)
    bpy.context.collection.objects.link(spines_group)
    
    mesh = cactus_obj.data
    
    # Identify rib crest vertices (vertices with furthest radial distance locally)
    # We step along Z heights and find local maxima per rib
    bbox_min_z = min((cactus_obj.matrix_world @ v.co).z for v in mesh.vertices)
    bbox_max_z = max((cactus_obj.matrix_world @ v.co).z for v in mesh.vertices)
    
    z_steps = int((bbox_max_z - bbox_min_z) / spacing_z)
    
    for step in range(1, z_steps):
        target_z = bbox_min_z + step * spacing_z
        
        # Vertices near this target Z height
        matching_verts = [
            v for v in mesh.vertices 
            if abs((cactus_obj.matrix_world @ v.co).z - target_z) < (spacing_z * 0.4)
        ]
        
        if not matching_verts:
            continue
            
        # Group vertices by angle to find the crest of each rib
        rib_buckets = [[] for _ in range(num_ribs)]
        for v in matching_verts:
            local_pos = v.co
            angle = math.atan2(local_pos.y, local_pos.x) % (2 * math.pi)
            rib_idx = int((angle / (2 * math.pi)) * num_ribs) % num_ribs
            rib_buckets[rib_idx].append(v)
            
        for bucket in rib_buckets:
            if not bucket:
                continue
            # Crest is the vertex furthest from center axis (x=0, y=0)
            crest_v = max(bucket, key=lambda v: (v.co.x**2 + v.co.y**2))
            
            # Place spine cluster at crest
            world_pos = cactus_obj.matrix_world @ crest_v.co
            world_norm = cactus_obj.matrix_world.to_3x3() @ crest_v.normal
            world_norm.normalize()
            
            # Rotation alignment to surface normal
            rot_quat = Vector((0, 0, 1)).rotation_difference(world_norm)
            
            # Spawn cluster object instance
            cluster_instance = bpy.data.objects.new("Spine", spine_mesh)
            cluster_instance.location = world_pos
            cluster_instance.rotation_mode = 'QUATERNION'
            cluster_instance.rotation_quaternion = rot_quat
            
            # Random scale variation
            s = random.uniform(0.7, 1.1)
            cluster_instance.scale = (s, s, s)
            
            cluster_instance.parent = spines_group
            bpy.context.collection.objects.link(cluster_instance)
            
    # Clean up template instancer object
    bpy.data.objects.remove(spine_obj, do_unlink=True)
    return spines_group

def create_cactus_materials():
    # Cactus Green Body Material
    mat_body = bpy.data.materials.new(name="CactusBodyMat")
    nodes_body = mat_body.node_tree.nodes
    links_body = mat_body.node_tree.links
    nodes_body.clear()
    
    out_b = nodes_body.new('ShaderNodeOutputMaterial')
    bsdf_b = nodes_body.new('ShaderNodeBsdfPrincipled')
    
    # Deep desert green color with slight yellow tint in roughness
    bsdf_b.inputs['Base Color'].default_value = (0.04, 0.22, 0.06, 1.0)
    bsdf_b.inputs['Roughness'].default_value = 0.45
    
    links_body.new(bsdf_b.outputs['BSDF'], out_b.inputs['Surface'])
    
    # White Dense Spine Material
    mat_spine = bpy.data.materials.new(name="CactusSpineMat")
    nodes_spine = mat_spine.node_tree.nodes
    links_spine = mat_spine.node_tree.links
    nodes_spine.clear()
    
    out_s = nodes_spine.new('ShaderNodeOutputMaterial')
    bsdf_s = nodes_spine.new('ShaderNodeBsdfPrincipled')
    
    # Bright fuzzy white/cream spines
    bsdf_s.inputs['Base Color'].default_value = (0.92, 0.92, 0.88, 1.0)
    bsdf_s.inputs['Roughness'].default_value = 0.8
    
    links_spine.new(bsdf_s.outputs['BSDF'], out_s.inputs['Surface'])
    
    return mat_body, mat_spine

def build_scene():
    clear_scene()
    
    mat_body, mat_spine = create_cactus_materials()
    spine_mesh = generate_spine_cluster_mesh(num_spines=28, cluster_radius=0.12, spine_length=0.18)
    
    # Assign spine material to the shared spine mesh
    spine_mesh.materials.append(mat_spine)

    # -------------------------------------------------------------
    # 1. Main Central Cactus Stem
    # -------------------------------------------------------------
    num_ribs_main = 12
    main_stem = create_cactus_stem_mesh(
        name="CactusMainStem", 
        height=4.5, 
        base_radius=0.55, 
        num_ribs=num_ribs_main, 
        rib_depth=0.08, 
        num_rings=60
    )
    main_stem.location = (0, 0, 0)
    main_stem.data.materials.append(mat_body)
    bpy.context.collection.objects.link(main_stem)
    
    # Add Subdivision Surface Modifier for organic smoothness
    subsurf_main = main_stem.modifiers.new(name="Subsurf", type='SUBSURF')
    subsurf_main.levels = 2
    subsurf_main.render_levels = 2
    
    # Populate spines on main stem
    populate_spines_on_cactus(main_stem, spine_mesh, num_ribs=num_ribs_main, spacing_z=0.14)

    # -------------------------------------------------------------
    # 2. Lower-Left Curved Branch (Saguaro Arm)
    # -------------------------------------------------------------
    num_ribs_arm = 10
    arm_stem = create_cactus_stem_mesh(
        name="CactusArm", 
        height=2.2, 
        base_radius=0.38, 
        num_ribs=num_ribs_arm, 
        rib_depth=0.06, 
        num_rings=40,
        curve_factor=0.35
    )
    arm_stem.data.materials.append(mat_body)
    bpy.context.collection.objects.link(arm_stem)
    
    subsurf_arm = arm_stem.modifiers.new(name="Subsurf", type='SUBSURF')
    subsurf_arm.levels = 2
    subsurf_arm.render_levels = 2
    
    # Position and orient the arm to branch out from lower-left
    arm_stem.location = Vector((-0.35, 0.05, 0.7))
    arm_stem.rotation_euler = Euler((0.1, -math.radians(40), math.radians(15)), 'XYZ')
    
    # Connect arm visually with a smooth joint sphere
    joint_mesh = bpy.data.meshes.new("ArmJoint")
    bm_j = bmesh.new()
    bmesh.ops.create_uvsphere(bm_j, u_segments=16, v_segments=16, diameter=0.75)
    bm_j.to_mesh(joint_mesh)
    bm_j.free()
    
    joint_obj = bpy.data.objects.new("CactusArmJoint", joint_mesh)
    joint_obj.location = Vector((-0.25, 0.02, 0.95))
    joint_obj.scale = (1.0, 0.85, 1.1)
    joint_obj.data.materials.append(mat_body)
    bpy.context.collection.objects.link(joint_obj)
    
    # Populate spines on arm stem
    populate_spines_on_cactus(arm_stem, spine_mesh, num_ribs=num_ribs_arm, spacing_z=0.13)

    # -------------------------------------------------------------
    # Joint / Assembly into single structure container
    # -------------------------------------------------------------
    # Ensure active object is main stem sitting at origin
    bpy.context.view_layer.objects.active = main_stem
    main_stem.select_set(True)

if __name__ == "__main__":
    build_scene()
