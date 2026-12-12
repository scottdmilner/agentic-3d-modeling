import bpy
import bmesh
import math
import random
from mathutils import Vector, Matrix, Quaternion

# Clear default scene
bpy.ops.wm.read_factory_settings(use_empty=True)

def create_reed_stem():
    # Parameters
    height = 2.1
    stem_segments = 90
    radial_cuts = 10
    base_radius = 0.0085
    top_radius = 0.0012
    
    # Node heights along stem (relative 0.0 to 1.0)
    node_positions = [0.10, 0.18, 0.26, 0.34, 0.42, 0.50, 0.58, 0.66, 0.74, 0.82, 0.89]
    
    bm = bmesh.new()
    
    # --- STEM GENERATION ---
    stem_rings = []
    
    for i in range(stem_segments + 1):
        t = i / stem_segments
        z = t * height
        
        # Natural curve/bend along stem
        bend_x = 0.04 * (t ** 1.8) + 0.01 * math.sin(t * math.pi * 2)
        bend_y = 0.02 * math.sin(t * math.pi * 1.5)
        center = Vector((bend_x, bend_y, z))
        
        # Check node proximity for stem bulging at leaf attachments
        node_factor = 1.0
        for n_pos in node_positions:
            dist = abs(t - n_pos)
            if dist < 0.015:
                node_factor += 0.25 * math.cos((dist / 0.015) * (math.pi / 2))
        
        radius = (base_radius * (1.0 - t * 0.88)) * node_factor
        
        # Create ring vertices
        ring_verts = []
        for r in range(radial_cuts):
            angle = (2.0 * math.pi * r) / radial_cuts
            local_pos = Vector((radius * math.cos(angle), radius * math.sin(angle), 0.0))
            v = bm.verts.new(center + local_pos)
            ring_verts.append(v)
            
        stem_rings.append((t, center, ring_verts))
        
    # Bridge stem rings with faces
    for i in range(len(stem_rings) - 1):
        r1 = stem_rings[i][2]
        r2 = stem_rings[i+1][2]
        for j in range(radial_cuts):
            j_next = (j + 1) % radial_cuts
            bm.faces.new([r1[j], r1[j_next], r2[j_next], r2[j]])
            
    # Cap the top of the stem
    top_ring = stem_rings[-1][2]
    bm.faces.new(top_ring)

    # --- LEAF GENERATION FUNCTION ---
    def generate_leaf(attach_pos, base_angle, length, max_width, arch_factor, node_height_t):
        leaf_length_segs = 16
        
        # Calculate tangent along stem to align leaf sheath correctly
        dir_xy = Vector((math.cos(base_angle), math.sin(base_angle), 0.0)).normalized()
        
        leaf_verts_grid = [] # 3 columns: Left, Center, Right
        
        for seg in range(leaf_length_segs + 1):
            lt = seg / leaf_length_segs  # 0 to 1 along leaf length
            
            # Width profile: narrow base, swells, tapers to fine point
            if lt < 0.15:
                w_factor = (lt / 0.15) * 0.7 + 0.3
            else:
                w_factor = math.sin((1.0 - (lt - 0.15) / 0.85) * (math.pi / 2)) ** 1.2
            
            width = max_width * w_factor * (1.0 - lt * 0.95)
            
            # Curvature profile (droop down due to gravity, more pronounced at tips)
            forward_dist = lt * length
            droop = (lt ** 2.2) * arch_factor * length
            
            # Slight twisting/wind displacement
            side_drift = 0.015 * math.sin(lt * math.pi) * (1.0 if base_angle > 0 else -1.0)
            
            # Center point of this segment
            pos = attach_pos + dir_xy * forward_dist
            pos.z -= droop
            pos.x += side_drift
            
            # Cross section shape (V-channel / creased ribbon)
            perp_dir = Vector((-dir_xy.y, dir_xy.x, 0.0)).normalized()
            up_dir = Vector((0.0, 0.0, 1.0))
            
            # Slight tilt up at edges for V-shape blade cross-section
            v_depth = width * 0.35
            
            v_center = bm.verts.new(pos - up_dir * v_depth)
            v_left   = bm.verts.new(pos + perp_dir * width)
            v_right  = bm.verts.new(pos - perp_dir * width)
            
            leaf_verts_grid.append((v_left, v_center, v_right))
            
        # Create faces for leaf ribbon
        for seg in range(leaf_length_segs):
            l1, c1, r1 = leaf_verts_grid[seg]
            l2, c2, r2 = leaf_verts_grid[seg + 1]
            
            bm.faces.new([l1, c1, c2, l2])
            bm.faces.new([c1, r1, r2, c2])

    # --- ATTACH LEAF PAIRS AT NODES ---
    random.seed(42) # Deterministic organic feel
    base_orientation = 0.0
    
    for n_idx, n_pos in enumerate(node_positions):
        # Find closest stem ring center
        ring_idx = int(n_pos * stem_segments)
        t, center, _ = stem_rings[ring_idx]
        
        # Spiral leaf pair placement up the stalk
        base_orientation += 1.25 + random.uniform(-0.15, 0.15)
        
        # Leaf dimensions depend on height along stem
        height_factor = math.sin(n_pos * math.pi) # Bigger leaves mid-stem
        leaf_len = 0.28 + 0.22 * height_factor
        leaf_width = 0.011 + 0.007 * height_factor
        arch = 0.35 + 0.25 * (1.0 - n_pos) # Lower leaves droop more
        
        # Generate opposite leaf pair with slight natural asymmetry
        angle1 = base_orientation + random.uniform(-0.1, 0.1)
        angle2 = base_orientation + math.pi + random.uniform(-0.2, 0.2)
        
        # Attach pair
        generate_leaf(center.copy(), angle1, leaf_len, leaf_width, arch, n_pos)
        generate_leaf(center.copy(), angle2, leaf_len * 0.92, leaf_width * 0.95, arch * 1.05, n_pos)

    # Clean up mesh structure
    bm.normal_update()
    
    # Create Object and assign Mesh
    mesh_data = bpy.data.meshes.new("ReedStemMesh")
    bm.to_mesh(mesh_data)
    bm.free()
    
    reed_obj = bpy.data.objects.new("ReedStem", mesh_data)
    bpy.context.collection.objects.link(reed_obj)
    
    # Smooth shading
    for poly in mesh_data.polygons:
        poly.use_smooth = True
        
    # --- MODIFIERS ---
    # Solidify to give ultra-thin leaf faces physical thickness
    solid = reed_obj.modifiers.new(name="Solidify", type='SOLIDIFY')
    solid.thickness = 0.0006
    
    # Subdivision surface for smooth graceful curves
    subsurf = reed_obj.modifiers.new(name="Subsurf", type='SUBSURF')
    subsurf.levels = 2
    subsurf.render_levels = 2
    
    # --- MATERIAL ---
    mat = bpy.data.materials.new(name="MutedReedGreen")
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    
    # Clear default nodes to build explicit clean Principled BSDF setup
    nodes.clear()
    
    bsdf = nodes.new(type='ShaderNodeBsdfPrincipled')
    # Muted, slightly yellowed/desaturated aquatic grass green
    bsdf.inputs['Base Color'].default_value = (0.22, 0.29, 0.14, 1.0)
    bsdf.inputs['Roughness'].default_value = 0.38
    
    # Enable subsurface scatter if supported by shader node inputs (Blender 5.0 compatible)
    if 'Subsurface Weight' in bsdf.inputs:
        bsdf.inputs['Subsurface Weight'].default_value = 0.2
        if 'Subsurface Color' in bsdf.inputs:
            bsdf.inputs['Subsurface Color'].default_value = (0.3, 0.4, 0.12, 1.0)
            
    output = nodes.new(type='ShaderNodeOutputMaterial')
    mat.node_tree.links.new(bsdf.outputs['BSDF'], output.inputs['Surface'])
    
    reed_obj.data.materials.append(mat)
    
    # Center origin to base of stem
    reed_obj.select_set(True)
    bpy.context.view_layer.objects.active = reed_obj
    
    return reed_obj

# Execute generator
create_reed_stem()
