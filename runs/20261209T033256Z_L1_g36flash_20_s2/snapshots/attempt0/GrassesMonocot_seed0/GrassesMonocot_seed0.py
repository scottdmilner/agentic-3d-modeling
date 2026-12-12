import bpy
import bmesh
import math
import random
from mathutils import Vector, Matrix, Quaternion

def clear_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)

def create_grass_stalk():
    # Set random seed for consistent organic generation
    random.seed(42)

    # Create mesh and object
    mesh = bpy.data.meshes.new("GrassStalkMesh")
    obj = bpy.data.objects.new("GrassStalk", mesh)
    bpy.context.scene.collection.objects.link(obj)

    bm = bmesh.new()

    # Parametric stem curve definition
    stem_height = 1.4
    stem_segments = 60
    stem_radial_sides = 8

    def get_stem_point(t):
        # t in [0, 1]
        # Natural gentle S-curve / arching curve
        x = 0.12 * (t ** 1.8) + 0.03 * math.sin(t * math.pi * 1.5)
        y = 0.06 * (t ** 1.5) + 0.02 * math.cos(t * math.pi * 2.0)
        z = stem_height * t
        return Vector((x, y, z))

    def get_stem_radius(t):
        # Base is thicker, tapering to top, with swollen nodes at leaf joints
        base_r = 0.010
        top_r = 0.0018
        r = base_r * (1.0 - t) + top_r * t
        # Node swells
        for node_t in [0.12, 0.25, 0.40, 0.56, 0.72]:
            dist = abs(t - node_t)
            if dist < 0.025:
                r += 0.0025 * (1.0 - (dist / 0.025) ** 2)
        return r

    # Generate Stem Spine Points & Frames
    spine_pts = [get_stem_point(i / stem_segments) for i in range(stem_segments + 1)]
    
    # Compute frames along spine
    frames = []
    for i in range(len(spine_pts)):
        t = i / stem_segments
        p = spine_pts[i]
        
        if i < len(spine_pts) - 1:
            tangent = (spine_pts[i + 1] - p).normalized()
        else:
            tangent = (p - spine_pts[i - 1]).normalized()

        # Construct orthogonal frame
        up = Vector((0, 0, 1))
        side = tangent.cross(up)
        if side.length < 1e-4:
            side = Vector((1, 0, 0))
        side.normalize()
        normal = side.cross(tangent).normalize()
        
        frames.append((p, side, normal, tangent))

    # Build Stem Mesh
    stem_rings = []
    for i, (p, side, normal, tangent) in enumerate(frames):
        t = i / stem_segments
        r = get_stem_radius(t)
        ring_verts = []
        
        for j in range(stem_radial_sides):
            angle = (2.0 * math.pi * j) / stem_radial_sides
            offset = (side * math.cos(angle) + normal * math.sin(angle)) * r
            v = bm.verts.new(p + offset)
            ring_verts.append(v)
            
        stem_rings.append(ring_verts)

    # Stem Faces
    for i in range(len(stem_rings) - 1):
        r1 = stem_rings[i]
        r2 = stem_rings[i + 1]
        for j in range(stem_radial_sides):
            j_next = (j + 1) % stem_radial_sides
            bm.faces.new([r1[j], r1[j_next], r2[j_next], r2[j]])

    # Cap stem base
    bm.faces.new(reversed(stem_rings[0]))

    # Add Leaves
    # Attachment heights (t along stem), angles, and leaf dimensions
    leaf_configs = [
        {"t": 0.10, "angle": 15.0,  "length": 0.55, "width": 0.022, "droop": 1.3},
        {"t": 0.22, "angle": 170.0, "length": 0.60, "width": 0.024, "droop": 1.25},
        {"t": 0.35, "angle": 340.0, "length": 0.52, "width": 0.020, "droop": 1.15},
        {"t": 0.48, "angle": 140.0, "length": 0.45, "width": 0.018, "droop": 1.05},
        {"t": 0.62, "angle": 310.0, "length": 0.38, "width": 0.015, "droop": 0.95},
        {"t": 0.75, "angle": 120.0, "length": 0.28, "width": 0.011, "droop": 0.85},
    ]

    for config in leaf_configs:
        lt = config["t"]
        idx = int(lt * stem_segments)
        p_base, side, normal, tangent = frames[idx]
        
        base_angle_rad = math.radians(config["angle"])
        
        # Leaf radial direction vector
        leaf_dir_2d = Vector((math.cos(base_angle_rad), math.sin(base_angle_rad), 0)).normalized()
        
        # Build local coordinate frame for leaf growth
        leaf_out = leaf_dir_2d
        leaf_up = Vector((0, 0, 1))
        leaf_side = leaf_out.cross(leaf_up).normalized()

        u_steps = 18
        v_steps = 5  # 5 cross-section points to form midrib V-shape
        
        leaf_grid = []
        
        for u_idx in range(u_steps + 1):
            u = u_idx / u_steps  # 0 to 1 along length
            
            # Leaf width profile (narrow base, widens, tapers to fine point)
            if u < 0.15:
                w_factor = 0.4 + 0.6 * (u / 0.15)
            else:
                w_factor = math.sin(((1.0 - u) / 0.85) * (math.pi / 2.0))
            
            w = config["width"] * w_factor
            
            # Leaf curvature trajectory (grow up/out, bend down with gravity, slight twist)
            arch = math.sin(u * math.pi * 0.85)
            droop_factor = (u ** 1.8) * config["droop"]
            
            # Forward offset along leaf direction
            dist_out = config["length"] * (u * 0.75 + 0.15 * math.sin(u * math.pi))
            dist_up = config["length"] * (0.4 * u - 0.55 * droop_factor + 0.2 * arch)
            
            # Side wave / slight natural bend
            dist_side = config["length"] * 0.08 * math.sin(u * math.pi * 1.2)
            
            # Twist angle along blade
            twist = u * math.radians(35.0)
            
            pos_center = p_base + leaf_out * dist_out + leaf_up * dist_up + leaf_side * dist_side
            
            # Local binormal vector for width
            curr_side = (leaf_side * math.cos(twist) + leaf_up * math.sin(twist)).normalized()
            curr_norm = (leaf_out.cross(curr_side)).normalized()
            
            row_verts = []
            for v_idx in range(v_steps):
                v = (v_idx / (v_steps - 1)) - 0.5  # -0.5 to 0.5
                
                # Cross-section V-shape crease (midrib)
                crease = (0.5 - abs(v)) * 0.35 * w
                
                v_pos = pos_center + curr_side * (v * w) + curr_norm * crease
                vert = bm.verts.new(v_pos)
                row_verts.append(vert)
                
            leaf_grid.append(row_verts)

        # Create leaf faces
        for u_idx in range(u_steps):
            for v_idx in range(v_steps - 1):
                v00 = leaf_grid[u_idx][v_idx]
                v10 = leaf_grid[u_idx + 1][v_idx]
                v11 = leaf_grid[u_idx + 1][v_idx + 1]
                v01 = leaf_grid[u_idx][v_idx + 1]
                bm.faces.new([v00, v10, v11, v01])

    # Add Wild Grass Seed Head / Spikelets (Top 20% of stem)
    seed_start_t = 0.78
    num_spikelets = 24
    
    for i in range(num_spikelets):
        st = seed_start_t + (1.0 - seed_start_t) * (i / num_spikelets)
        idx = int(st * stem_segments)
        p_base, side, normal, tangent = frames[min(idx, stem_segments)]
        
        angle = i * 137.5 * (math.pi / 180.0)  # Golden angle distribution
        branch_dir = (side * math.cos(angle) + normal * math.sin(angle) + tangent * 0.8).normalized()
        
        pedicel_len = 0.02 + 0.025 * random.random()
        spikelet_center = p_base + branch_dir * pedicel_len
        
        # Tiny pedicel stem
        p_v1 = bm.verts.new(p_base)
        p_v2 = bm.verts.new(spikelet_center)
        
        # Spikelet grain (slender elongated ellipsoid)
        grain_len = 0.018
        grain_rad = 0.0022
        grain_dir = (branch_dir + Vector((0, 0, 0.5))).normalized()
        grain_side = grain_dir.cross(Vector((0, 0, 1))).normalized()
        if grain_side.length < 1e-4:
            grain_side = Vector((1, 0, 0))
        grain_norm = grain_side.cross(grain_dir).normalized()
        
        grain_rings = []
        grain_steps = 6
        grain_sides = 5
        
        for g_idx in range(grain_steps + 1):
            gu = g_idx / grain_steps
            g_pos = spikelet_center + grain_dir * (gu * grain_len)
            g_r = grain_rad * math.sin(gu * math.pi)
            
            g_ring = []
            for gs_idx in range(grain_sides):
                g_angle = (2.0 * math.pi * gs_idx) / grain_sides
                g_offset = (grain_side * math.cos(g_angle) + grain_norm * math.sin(g_angle)) * g_r
                gv = bm.verts.new(g_pos + g_offset)
                g_ring.append(gv)
            grain_rings.append(g_ring)
            
        for g_idx in range(grain_steps):
            gr1 = grain_rings[g_idx]
            gr2 = grain_rings[g_idx + 1]
            for gs_idx in range(grain_sides):
                gs_next = (gs_idx + 1) % grain_sides
                bm.faces.new([gr1[gs_idx], gr1[gs_next], gr2[gs_next], gr2[gs_idx]])

        # Awn (long thin bristle extending from tip of spikelet)
        awn_start = spikelet_center + grain_dir * grain_len
        awn_steps = 6
        awn_len = 0.045 + 0.025 * random.random()
        awn_verts = []
        
        for a_idx in range(awn_steps + 1):
            au = a_idx / awn_steps
            awn_pos = awn_start + grain_dir * (au * awn_len) + Vector((
                0.005 * math.sin(au * 3.0),
                0.005 * math.cos(au * 3.0),
                0.01 * au * au
            ))
            awn_r = 0.0006 * (1.0 - 0.8 * au)
            
            # Simple 3-sided micro tube for awn
            a_ring = []
            for as_idx in range(3):
                a_angle = (2.0 * math.pi * as_idx) / 3
                a_offset = (grain_side * math.cos(a_angle) + grain_norm * math.sin(a_angle)) * awn_r
                av = bm.verts.new(awn_pos + a_offset)
                a_ring.append(av)
            awn_verts.append(a_ring)
            
        for a_idx in range(awn_steps):
            ar1 = awn_verts[a_idx]
            ar2 = awn_verts[a_idx + 1]
            for as_idx in range(3):
                as_next = (as_idx + 1) % 3
                bm.faces.new([ar1[as_idx], ar1[as_next], ar2[as_next], ar2[as_idx]])

    # Update mesh topology
    bm.to_mesh(mesh)
    bm.free()

    # Modifiers for smooth high-fidelity geometry
    solidify = obj.modifiers.new(name="SolidifyLeaves", type='SOLIDIFY')
    solidify.thickness = 0.0006
    solidify.use_rim = True

    subsurf = obj.modifiers.new(name="Subsurf", type='SUBSURF')
    subsurf.levels = 2
    subsurf.render_levels = 2

    # Smooth shading
    for poly in mesh.polygons:
        poly.use_smooth = True

    # Center origin to base of stem
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    bpy.ops.object.origin_set(type='ORIGIN_CURSOR', center='MEDIAN')

clear_scene()
create_grass_stalk()
