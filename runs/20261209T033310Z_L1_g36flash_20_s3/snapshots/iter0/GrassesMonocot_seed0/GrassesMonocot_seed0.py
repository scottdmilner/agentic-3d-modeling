import bpy
import bmesh
import math
from mathutils import Vector, Matrix, Quaternion

def clear_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)

def stem_path(t):
    """
    Returns stem position, tangent, and radius for parameter t in [0, 1].
    t=0 is base, t=1 is tip.
    """
    height = 1.45
    z = t * height
    # Gentle S-curve/wind bend
    x = 0.14 * (t ** 1.7) + 0.02 * math.sin(t * math.pi * 2)
    y = 0.05 * math.sin(t * math.pi * 1.5)
    
    pos = Vector((x, y, z))
    
    # Derivative for tangent calculation
    dx = 0.14 * 1.7 * (max(t, 0.001) ** 0.7) + 0.02 * math.pi * 2 * math.cos(t * math.pi * 2)
    dy = 0.05 * math.pi * 1.5 * math.cos(t * math.pi * 1.5)
    dz = height
    tangent = Vector((dx, dy, dz)).normalized()
    
    # Radius tapers from 0.004m at base to 0.0008m at tip
    r_base = 0.0042
    r_tip = 0.0009
    radius = r_base * (1.0 - t * 0.78)
    
    return pos, tangent, radius

def get_frame(tangent):
    """Generates a frame (normal, binormal) orthogonal to tangent."""
    up = Vector((0, 0, 1))
    if abs(tangent.dot(up)) > 0.95:
        up = Vector((1, 0, 0))
    normal = tangent.cross(up).normalized()
    binormal = tangent.cross(normal).normalized()
    return normal, binormal

def build_grass_stalk():
    clear_scene()
    
    bm = bmesh.new()
    
    # Parameters
    stem_subd_z = 80
    stem_subd_circ = 10
    
    # Define node positions along t parameter
    nodes_t = [0.12, 0.28, 0.46, 0.65, 0.82]
    
    # -------------------------------------------------------------
    # 1. GENERATE STEM GEOMETRY
    # -------------------------------------------------------------
    stem_rings = []
    
    for i in range(stem_subd_z + 1):
        t = i / stem_subd_z
        pos, tangent, radius = stem_path(t)
        normal, binormal = get_frame(tangent)
        
        # Node bulge calculation
        node_factor = 1.0
        for nt in nodes_t:
            dist = abs(t - nt)
            if dist < 0.025:
                # Swell around nodes
                node_factor += 0.35 * (1.0 - (dist / 0.025) ** 2)
        
        effective_radius = radius * node_factor
        
        ring_verts = []
        for j in range(stem_subd_circ):
            angle = (j / stem_subd_circ) * math.pi * 2.0
            cos_a = math.cos(angle)
            sin_a = math.sin(angle)
            
            v_pos = pos + (normal * cos_a + binormal * sin_a) * effective_radius
            vert = bm.verts.new(v_pos)
            ring_verts.append(vert)
            
        stem_rings.append(ring_verts)
        
    # Connect stem faces
    for i in range(stem_subd_z):
        r1 = stem_rings[i]
        r2 = stem_rings[i + 1]
        for j in range(stem_subd_circ):
            j_next = (j + 1) % stem_subd_circ
            bm.faces.new([r1[j], r1[j_next], r2[j_next], r2[j]])
            
    # Cap bottom of stem
    bm.faces.new(stem_rings[0])

    # -------------------------------------------------------------
    # 2. GENERATE LEAVES ALONG STEM NODES
    # -------------------------------------------------------------
    leaf_configs = [
        # (t_node, length, max_width, base_angle_deg, side_azimuth_deg, droop_factor)
        (0.12, 0.42, 0.015, 35, 0,    1.4),
        (0.28, 0.50, 0.016, 30, 165,  1.6),
        (0.46, 0.48, 0.014, 25, 25,   1.8),
        (0.65, 0.40, 0.012, 22, 190,  2.0),
        (0.82, 0.30, 0.009, 18, 10,   2.2),
    ]

    for t_node, l_length, max_w, base_angle, azimuth, droop in leaf_configs:
        pos_node, tang_node, r_node = stem_path(t_node)
        norm_node, binorm_node = get_frame(tang_node)
        
        # Rotate radial direction around tangent by azimuth
        az_rad = math.radians(azimuth)
        dir_out = (norm_node * math.cos(az_rad) + binorm_node * math.sin(az_rad)).normalized()
        dir_side = tang_node.cross(dir_out).normalized()
        
        leaf_subd_u = 24  # Along length
        leaf_subd_v = 6   # Across width (odd number of spans = midrib in center)
        
        grid_verts = []
        
        for iu in range(leaf_subd_u + 1):
            u = iu / leaf_subd_u
            
            # Width envelope: starts small (sheath transition), widens, tapers to sharp tip
            if u < 0.08:
                w_factor = (u / 0.08) * 0.7 + 0.3
            else:
                w_factor = math.sin(((1.0 - u) ** 0.85) * math.pi * 0.5) * 1.1
            
            cur_width = max_w * w_factor
            
            # Leaf centerline trajectory: grows outward and arches downward
            rad_angle = math.radians(base_angle)
            # Distance along local growth vector
            dist_along = u * l_length
            
            # Curve formula for natural leaf droop
            growth_vec = (tang_node * math.cos(rad_angle) + dir_out * math.sin(rad_angle)).normalized()
            
            # Sag downwards along Z as leaf extends
            sag_z = -droop * 0.15 * (u ** 2.2) * l_length
            # Slight lateral twist/drift
            drift_side = math.sin(u * math.pi * 1.2) * 0.015 * l_length
            
            center_pt = pos_node + dir_out * (r_node * 0.8) + growth_vec * dist_along
            center_pt.z += sag_z
            center_pt += dir_side * drift_side
            
            # V-shape cross section depth (midrib fold)
            v_depth = cur_width * 0.35 * (1.0 - u * 0.7)
            
            row_verts = []
            for iv in range(leaf_subd_v + 1):
                v = (iv / leaf_subd_v) * 2.0 - 1.0  # -1 to 1 across width
                
                # Distance from center rib
                abs_v = abs(v)
                
                # Cross-section profile: V-shape fold with thin edges
                offset_side = dir_side * (v * cur_width * 0.5)
                # Midrib dip (center is lower relative to leaf edge)
                offset_up = tang_node * ((abs_v - 1.0) * v_depth)
                
                # Sheath wrapping effect at the very base (u < 0.05)
                if u < 0.05:
                    wrap_angle = v * math.pi * 0.6
                    wrap_dir = (dir_out * math.cos(wrap_angle) + dir_side * math.sin(wrap_angle)).normalized()
                    v_pos = pos_node + wrap_dir * (r_node * 1.05) + tang_node * (u * l_length * 0.5)
                else:
                    v_pos = center_pt + offset_side + offset_up
                
                vert = bm.verts.new(v_pos)
                row_verts.append(vert)
                
            grid_verts.append(row_verts)
            
        # Connect leaf faces
        for iu in range(leaf_subd_u):
            r1 = grid_verts[iu]
            r2 = grid_verts[iu + 1]
            for iv in range(leaf_subd_v):
                bm.faces.new([r1[iv], r1[iv + 1], r2[iv + 1], r2[iv]])

    # -------------------------------------------------------------
    # 3. GENERATE SEED HEAD / SPIKELETS (WILD GRASS TOP)
    # -------------------------------------------------------------
    spikelet_count = 32
    head_start_t = 0.83
    head_end_t = 0.99
    
    for k in range(spikelet_count):
        frac = k / (spikelet_count - 1)
        t_sp = head_start_t + frac * (head_end_t - head_start_t)
        
        pos_sp, tang_sp, r_sp = stem_path(t_sp)
        norm_sp, binorm_sp = get_frame(tang_sp)
        
        # Spiral distribution of spikelets around upper stem
        angle_sp = k * 137.5 * (math.pi / 180.0)  # Golden angle
        dir_sp = (norm_sp * math.cos(angle_sp) + binorm_sp * math.sin(angle_sp)).normalized()
        
        # Spikelet dimensions (grain + long awn needle)
        grain_len = 0.012 - frac * 0.004  # Smaller towards top
        grain_rad = 0.0022 * (1.0 - frac * 0.3)
        awn_len = 0.045 - frac * 0.02
        
        # Attachment angle (pointing upward and slightly outward)
        sp_dir = (tang_sp * 0.8 + dir_sp * 0.4).normalized()
        sp_side = sp_dir.cross(Vector((0, 0, 1))).normalized()
        if sp_side.length < 0.001:
            sp_side = sp_dir.cross(Vector((1, 0, 0))).normalized()
        sp_up = sp_side.cross(sp_dir).normalized()
        
        # Build Grain Body (elongated diamond/ellipsoid shape)
        grain_segs = 6
        grain_rings = 5
        grain_grid = []
        
        base_pt = pos_sp + dir_sp * r_sp
        
        for g_i in range(grain_rings + 1):
            g_u = g_i / grain_rings
            g_pos = base_pt + sp_dir * (g_u * grain_len)
            
            # Radius envelope for grain spikelet
            g_r = math.sin(g_u * math.pi) * grain_rad
            
            ring = []
            for g_j in range(grain_segs):
                g_a = (g_j / grain_segs) * math.pi * 2.0
                g_off = (sp_side * math.cos(g_a) + sp_up * math.sin(g_a)) * g_r
                ring.append(bm.verts.new(g_pos + g_off))
            grain_grid.append(ring)
            
        for g_i in range(grain_rings):
            r1 = grain_grid[g_i]
            r2 = grain_grid[g_i + 1]
            for g_j in range(grain_segs):
                g_j_next = (g_j + 1) % grain_segs
                bm.faces.new([r1[g_j], r1[g_j_next], r2[g_j_next], r2[g_j]])
                
        # Build Awn (long thin needle extending from top of grain)
        awn_start = base_pt + sp_dir * grain_len
        awn_dir = (sp_dir + dir_sp * 0.25).normalized()  # Curves outward gently
        awn_segs = 6
        
        awn_verts = []
        for a_i in range(awn_segs + 1):
            a_u = a_i / awn_segs
            a_pos = awn_start + awn_dir * (a_u * awn_len)
            # Add slight curvature to awn needle
            a_pos += dir_sp * (0.003 * (a_u ** 1.5))
            
            a_r = 0.0006 * (1.0 - a_u)
            
            # Simple triangular cross section for awn
            t_ring = []
            for a_j in range(3):
                a_a = (a_j / 3.0) * math.pi * 2.0
                a_off = (sp_side * math.cos(a_a) + sp_up * math.sin(a_a)) * a_r
                t_ring.append(bm.verts.new(a_pos + a_off))
            awn_verts.append(t_ring)
            
        for a_i in range(awn_segs):
            r1 = awn_verts[a_i]
            r2 = awn_verts[a_i + 1]
            for a_j in range(3):
                a_j_next = (a_j + 1) % 3
                bm.faces.new([r1[a_j], r1[a_j_next], r2[a_j_next], r2[a_j]])

    # -------------------------------------------------------------
    # 4. FINALIZE MESH & OBJECT CREATION
    # -------------------------------------------------------------
    # Clean up duplicate vertices/normals
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=0.0001)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)

    mesh = bpy.data.meshes.new("WildGrassStalkMesh")
    bm.to_mesh(mesh)
    bm.free()

    # Enable smooth shading for natural appearance
    for poly in mesh.polygons:
        poly.use_smooth = True

    obj = bpy.data.objects.new("WildGrassStalk", mesh)
    bpy.context.scene.collection.objects.link(obj)

    # Apply Subdivision Surface modifier for smooth blade curvature
    subd_mod = obj.modifiers.new(name="Subdivision", type='SUBSURF')
    subd_mod.levels = 1
    subd_mod.render_levels = 2

    # Set selection active
    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)

build_grass_stalk()
