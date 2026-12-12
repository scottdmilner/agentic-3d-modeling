import bpy
import bmesh
import math
from mathutils import Vector, Matrix

def clear_scene():
    """Clear default scene objects."""
    if bpy.context.object and bpy.context.object.mode != 'OBJECT':
        bpy.ops.object.mode_set(mode='OBJECT')
    bpy.ops.object.select_all(action='SELECT')
    bpy.ops.object.delete(confirm=False)

def build_fan_palm_mesh():
    bm = bmesh.new()
    
    num_segments = 26
    fan_angle = math.radians(210.0) # 210 degree spread
    r_inner = 0.06
    r_max_center = 0.95
    radial_steps = 20
    split_step = 8 # Steps 0..8 are fully webbed/connected, >8 split into tips
    
    half_fan = fan_angle / 2.0
    seg_angle = fan_angle / num_segments
    
    # Store vertices for shared mesh generation
    # For m <= split_step, boundary vertices are shared between adjacent segments.
    # Shared boundary vertices: key (m, boundary_idx) where boundary_idx in 0..num_segments
    shared_boundary_verts = {}
    shared_center_verts = {}
    
    # Generate vertices
    segment_grids = [] # For each segment k: list of (v_left, v_center, v_right) for each step m
    
    for k in range(num_segments):
        grid = []
        angle_c = -half_fan + (k + 0.5) * seg_angle
        angle_l = angle_c - 0.5 * seg_angle
        angle_r = angle_c + 0.5 * seg_angle
        
        # Outer length tapers at outer edges of fan
        norm_k = (k - (num_segments - 1) / 2.0) / ((num_segments - 1) / 2.0)
        seg_len = r_max_center * (0.72 + 0.28 * math.cos(norm_k * math.pi * 0.48))
        
        for m in range(radial_steps + 1):
            t = m / radial_steps
            r = r_inner + t * (seg_len - r_inner)
            
            # Spatial arching (cupping downward toward outer rim and sides)
            z_arch = -0.18 * math.pow(t, 1.6) - 0.06 * (norm_k ** 2) * t
            
            # Pleat height profile (accordion fold)
            pleat_h = 0.038 * math.sin(math.pi * math.pow(t, 0.65))
            
            if m <= split_step:
                # Connected webbed region: shared boundary angles
                al = angle_l
                ar = angle_r
            else:
                # Split region: segments taper independently toward tip
                t_split = (m - split_step) / (radial_steps - split_step)
                w_factor = math.pow(1.0 - t_split, 0.85)
                al = angle_c - 0.5 * seg_angle * w_factor
                ar = angle_c + 0.5 * seg_angle * w_factor
            
            # Vertex positions
            # Center ridge elevated (+)
            pt_c = Vector((
                r * math.sin(angle_c),
                r * math.cos(angle_c),
                z_arch + pleat_h
            ))
            
            # Left and Right valleys depressed (-)
            pt_l = Vector((
                r * math.sin(al),
                r * math.cos(al),
                z_arch - pleat_h * 0.6
            ))
            
            pt_r = Vector((
                r * math.sin(ar),
                r * math.cos(ar),
                z_arch - pleat_h * 0.6
            ))
            
            # Retrieve or create vertices
            if m <= split_step:
                # Shared left vertex
                if (m, k) in shared_boundary_verts:
                    v_l = shared_boundary_verts[(m, k)]
                else:
                    v_l = bm.verts.new(pt_l)
                    shared_boundary_verts[(m, k)] = v_l
                
                # Shared right vertex (boundary k+1)
                if (m, k + 1) in shared_boundary_verts:
                    v_r = shared_boundary_verts[(m, k + 1)]
                else:
                    v_r = bm.verts.new(pt_r)
                    shared_boundary_verts[(m, k + 1)] = v_r
                    
                v_c = bm.verts.new(pt_c)
            else:
                if m == radial_steps:
                    # Single sharp tip vertex at segment end
                    v_tip = bm.verts.new(pt_c)
                    v_l = v_tip
                    v_c = v_tip
                    v_r = v_tip
                else:
                    v_l = bm.verts.new(pt_l)
                    v_c = bm.verts.new(pt_c)
                    v_r = bm.verts.new(pt_r)
                    
            grid.append((v_l, v_c, v_r))
            
        segment_grids.append(grid)
        
    # Build faces for each segment
    for k in range(num_segments):
        grid = segment_grids[k]
        for m in range(radial_steps):
            vl0, vc0, vr0 = grid[m]
            vl1, vc1, vr1 = grid[m+1]
            
            if m == radial_steps - 1:
                # Tip triangles
                if vl0 != vc0 and vc0 != vc1:
                    bm.faces.new((vl0, vc0, vc1))
                if vc0 != vr0 and vc0 != vc1:
                    bm.faces.new((vc0, vr0, vc1))
            else:
                # Quad faces
                bm.faces.new((vl0, vc0, vc1, vl1))
                bm.faces.new((vc0, vr0, vr1, vc1))

    # --- Hastula (Central collar boss) ---
    hastula_steps = 20
    h_verts_bot = []
    h_verts_top = []
    h_radius = r_inner * 1.1
    
    for i in range(hastula_steps):
        t_h = i / (hastula_steps - 1)
        ang = -half_fan * 0.9 + t_h * (fan_angle * 0.9)
        
        # Base ring
        xb = h_radius * math.sin(ang)
        yb = h_radius * math.cos(ang)
        zb = -0.012
        
        # Upper hastula crest peak
        peak = math.pow(max(0.0, math.cos(ang * 1.1)), 2.0)
        xt = h_radius * 0.65 * math.sin(ang)
        yt = h_radius * 0.65 * math.cos(ang)
        zt = 0.01 + 0.035 * peak
        
        h_verts_bot.append(bm.verts.new((xb, yb, zb)))
        h_verts_top.append(bm.verts.new((xt, yt, zt)))
        
    for i in range(hastula_steps - 1):
        bm.faces.new((h_verts_bot[i], h_verts_bot[i+1], h_verts_top[i+1], h_verts_top[i]))
        
    # Cap hastula top
    h_top_center = bm.verts.new((0, r_inner * 0.25, 0.025))
    for i in range(hastula_steps - 1):
        bm.faces.new((h_verts_top[i], h_verts_top[i+1], h_top_center))

    # --- Petiole (Upright curved stem) ---
    petiole_steps = 30
    cs_num = 12
    p_length = 1.35
    p_radius = 0.022
    
    path_nodes = []
    for i in range(petiole_steps + 1):
        tp = i / petiole_steps
        # Graceful upright curve down to base
        yp = -p_length * (1.0 - tp) * 0.88
        zp = -p_length * (1.0 - tp) * 0.55 + 0.06 * math.sin(tp * math.pi)
        xp = 0.015 * math.sin(tp * math.pi)
        path_nodes.append(Vector((xp, yp, zp)))
        
    petiole_rings = []
    for i, p in enumerate(path_nodes):
        if i < petiole_steps:
            tangent = (path_nodes[i+1] - p).normalized()
        else:
            tangent = (p - path_nodes[i-1]).normalized()
            
        up_vec = Vector((0, 0, 1))
        side_vec = tangent.cross(up_vec).normalized()
        normal_vec = side_vec.cross(tangent).normalized()
        
        tp = i / petiole_steps
        r_curr = p_radius * (1.2 - 0.35 * tp)
        
        ring_v = []
        for j in range(cs_num):
            a_cs = j * (2.0 * math.pi / cs_num)
            cos_a = math.cos(a_cs)
            sin_a = math.sin(a_cs)
            
            # Flatten top side of petiole stem (D-shape)
            if sin_a > 0:
                sin_a *= 0.6
                
            offset = side_vec * (cos_a * r_curr * 1.15) + normal_vec * (sin_a * r_curr * 0.9)
            ring_v.append(bm.verts.new(p + offset))
            
        petiole_rings.append(ring_v)
        
    for i in range(petiole_steps):
        r1 = petiole_rings[i]
        r2 = petiole_rings[i+1]
        for j in range(cs_num):
            jn = (j + 1) % cs_num
            bm.faces.new((r1[j], r1[jn], r2[jn], r2[j]))
            
    # Bottom end cap
    bm.faces.new(petiole_rings[0])

    # Finalize BMesh into Object
    mesh = bpy.data.meshes.new("FanPalmMesh")
    bm.to_mesh(mesh)
    bm.free()
    
    obj = bpy.data.objects.new("Fan_Palm_Leaf", mesh)
    bpy.context.collection.objects.link(obj)
    
    # Modifiers
    solidify = obj.modifiers.new(name="Solidify", type='SOLIDIFY')
    solidify.thickness = 0.002
    solidify.offset = 0.0
    
    subsurf = obj.modifiers.new(name="Subdivision", type='SUBSURF')
    subsurf.levels = 1
    subsurf.render_levels = 2
    
    for poly in obj.data.polygons:
        poly.use_smooth = True
        
    # Tilt slightly to present blade naturally from elevated view
    obj.rotation_euler = (math.radians(22), math.radians(-5), math.radians(10))
    
    return obj

def main():
    clear_scene()
    build_fan_palm_mesh()

main()