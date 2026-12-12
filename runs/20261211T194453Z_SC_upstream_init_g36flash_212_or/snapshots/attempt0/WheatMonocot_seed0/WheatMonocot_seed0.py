import bpy
import bmesh
import math
import random
from mathutils import Vector, Matrix

# Clear default scene objects
if bpy.context.object and bpy.context.object.mode != 'OBJECT':
    bpy.ops.object.mode_set(mode='OBJECT')
bpy.ops.object.select_all(action='SELECT')
bpy.ops.object.delete()

def interpolate_stem_path(control_points, num_samples=60):
    """Hermite / Catmull-Rom spline interpolation along stem control points."""
    pts = []
    n = len(control_points)
    for i in range(num_samples):
        t_global = (i / (num_samples - 1)) * (n - 1)
        idx = int(t_global)
        if idx >= n - 1:
            idx = n - 2
            t = 1.0
        else:
            t = t_global - idx
            
        p0 = control_points[max(0, idx - 1)]
        p1 = control_points[idx]
        p2 = control_points[min(n - 1, idx + 1)]
        p3 = control_points[min(n - 1, idx + 2)]
        
        pos = 0.5 * (
            (2.0 * p1) +
            (-p0 + p2) * t +
            (2.0 * p0 - 5.0 * p1 + 4.0 * p2 - p3) * t * t +
            (-p0 + 3.0 * p1 - 3.0 * p2 + p3) * t * t * t
        )
        pts.append(pos)
    return pts

def build_stem(bm, stem_pts, node_indices, base_radius=0.0032, top_radius=0.0018, segments=10):
    """Loft a circular stem tube with joint swellings at node indices."""
    num_pts = len(stem_pts)
    ring_verts_prev = None
    
    for i, pt in enumerate(stem_pts):
        t = i / (num_pts - 1)
        rad = base_radius * (1.0 - t) + top_radius * t
        
        # Calculate tangent
        if i < num_pts - 1:
            tangent = (stem_pts[i+1] - pt).normalized()
        else:
            tangent = (pt - stem_pts[i-1]).normalized()
            
        up = Vector((0, 0, 1))
        if abs(tangent.dot(up)) > 0.95:
            up = Vector((1, 0, 0))
        normal = tangent.cross(up).normalized()
        binormal = tangent.cross(normal).normalized()
        
        # Node swelling at specific indices
        node_factor = 1.0
        for n_idx in node_indices:
            if abs(i - n_idx) <= 1:
                node_factor = 1.38 - 0.15 * abs(i - n_idx)
                break
                
        r = rad * node_factor
        
        # Ring vertices
        ring_verts = []
        for s in range(segments):
            angle = 2.0 * math.pi * s / segments
            offset = (normal * math.cos(angle) + binormal * math.sin(angle)) * r
            v = bm.verts.new(pt + offset)
            ring_verts.append(v)
            
        # Connect quad faces
        if ring_verts_prev:
            for s in range(segments):
                s_next = (s + 1) % segments
                bm.faces.new([ring_verts_prev[s], ring_verts_prev[s_next], ring_verts[s_next], ring_verts[s]])
                
        ring_verts_prev = ring_verts

def build_leaf(bm, start_pos, start_dir, length=0.26, max_width=0.012, segments=20, twist=0.25):
    """Generates an arching, ribbon-like wheat leaf blade with a central V-crease."""
    tangent = Vector((start_dir.x, start_dir.y, 0.45)).normalized()
    side = tangent.cross(Vector((0, 0, 1))).normalized()
    
    pos = start_pos.copy()
    prev_left, prev_mid, prev_right = None, None, None
    twist_rate = (random.random() - 0.5) * twist / segments

    for i in range(segments + 1):
        t = i / segments
        
        # Leaf width profile (sheath -> widest -> pointed tip)
        if t < 0.12:
            w = max_width * (0.35 + 0.65 * (t / 0.12))
        else:
            w = max_width * (1.0 - ((t - 0.12) / 0.88)**1.4)
        w = max(w, 0.0003)
        
        # Gravity curvature bending leaf downward
        gravity_bend = Vector((0, 0, -0.095 * (t**1.7)))
        tangent = (tangent + gravity_bend).normalized()
        
        side = tangent.cross(Vector((0, 0, 1))).normalized()
        if side.length < 0.01:
            side = Vector((1, 0, 0))
            
        # Apply slight natural leaf twist
        rot_mat = Matrix.Rotation(twist_rate * i, 3, tangent)
        side = (rot_mat @ side).normalized()
        normal = tangent.cross(side).normalized()
        
        # Structural crease fold
        crease_depth = w * 0.28
        p_mid = pos - normal * crease_depth
        p_left = pos - side * (w * 0.5)
        p_right = pos + side * (w * 0.5)
        
        v_left = bm.verts.new(p_left)
        v_mid = bm.verts.new(p_mid)
        v_right = bm.verts.new(p_right)
        
        if prev_left:
            bm.faces.new([prev_left, v_left, v_mid, prev_mid])
            bm.faces.new([prev_mid, v_mid, v_right, prev_right])
            
        prev_left, prev_mid, prev_right = v_left, v_mid, v_right
        pos += tangent * (length / segments)

def build_grain(bm, center_pos, rot_matrix, scale=Vector((0.002, 0.0025, 0.0065))):
    """Constructs a plump mature wheat grain kernel with central longitudinal crease."""
    u_steps, v_steps = 8, 6
    grid = []
    
    for iv in range(v_steps + 1):
        v_frac = iv / v_steps
        z = (v_frac - 0.5) * scale.z
        rad_factor = math.sin(v_frac * math.pi)
        
        row = []
        for iu in range(u_steps):
            u_angle = iu * 2.0 * math.pi / u_steps
            x = math.cos(u_angle) * scale.x * rad_factor
            y = math.sin(u_angle) * scale.y * rad_factor
            
            # Inner groove fold
            if y < 0 and abs(x) < scale.x * 0.75 * rad_factor:
                y *= 0.35
                
            local_p = Vector((x, y, z))
            world_p = center_pos + rot_matrix @ local_p
            row.append(bm.verts.new(world_p))
        grid.append(row)
        
    for iv in range(v_steps):
        for iu in range(u_steps):
            iu_next = (iu + 1) % u_steps
            bm.faces.new([grid[iv][iu], grid[iv][iu_next], grid[iv+1][iu_next], grid[iv+1][iu]])

def build_glume(bm, center_pos, rot_matrix, width=0.004, height=0.0085, depth=0.0022):
    """Constructs a boat-shaped glume scale enclosing florets."""
    u_steps, v_steps = 4, 5
    grid = []
    
    for iv in range(v_steps + 1):
        v_frac = iv / v_steps
        z = (v_frac - 0.2) * height
        w_curr = width * (math.sin(v_frac * math.pi)**0.5)
        
        row = []
        for iu in range(u_steps + 1):
            u_frac = iu / u_steps - 0.5
            x = u_frac * w_curr
            y = (0.25 - u_frac**2) * depth * 2.2 * math.sin(v_frac * math.pi)
            
            local_p = Vector((x, y, z))
            world_p = center_pos + rot_matrix @ local_p
            row.append(bm.verts.new(world_p))
        grid.append(row)
        
    for iv in range(v_steps):
        for iu in range(u_steps):
            bm.faces.new([grid[iv][iu], grid[iv][iu+1], grid[iv+1][iu+1], grid[iv+1][iu]])

def build_awn(bm, base_pos, direction, length=0.065, base_radius=0.00045, segments=8):
    """Generates a slender, long bristle (awn) projecting from the grain apex."""
    dir_norm = direction.normalized()
    up = Vector((0, 0, 1))
    if abs(dir_norm.dot(up)) > 0.9:
        up = Vector((1, 0, 0))
    side1 = dir_norm.cross(up).normalized()
    side2 = dir_norm.cross(side1).normalized()
    
    pos = base_pos.copy()
    prev_ring = None
    wave_dir = (side1 * (random.random() - 0.5) + side2 * (random.random() - 0.5)).normalized()
    
    for i in range(segments + 1):
        t = i / segments
        r = base_radius * ((1.0 - t)**0.85)
        r = max(r, 0.00006)
        
        curve_offset = wave_dir * (0.0035 * (t**1.6))
        p = pos + curve_offset
        
        ring = []
        for k in range(4):
            ang = k * math.pi / 2.0
            v_pos = p + (side1 * math.cos(ang) + side2 * math.sin(ang)) * r
            ring.append(bm.verts.new(v_pos))
            
        if prev_ring:
            for k in range(4):
                k_next = (k + 1) % 4
                bm.faces.new([prev_ring[k], prev_ring[k_next], ring[k_next], ring[k]])
                
        prev_ring = ring
        pos += dir_norm * (length / segments)

def build_spikelet(bm, pos, facing_dir, up_dir, scale_factor=1.0):
    """Assembles a full spikelet unit (glumes + grains + sweeping awns)."""
    side_dir = facing_dir.cross(up_dir).normalized()
    rot_mat = Matrix([
        [side_dir.x, facing_dir.x, up_dir.x],
        [side_dir.y, facing_dir.y, up_dir.y],
        [side_dir.z, facing_dir.z, up_dir.z]
    ])
    
    # Outer chaff glumes
    g_left = side_dir * (0.0024 * scale_factor)
    g_right = -side_dir * (0.0024 * scale_factor)
    build_glume(bm, pos + g_left, rot_mat, width=0.0042*scale_factor, height=0.009*scale_factor, depth=0.002*scale_factor)
    build_glume(bm, pos + g_right, rot_mat, width=0.0042*scale_factor, height=0.009*scale_factor, depth=0.002*scale_factor)
    
    # 3 Plump Grains & Awn bristles per spikelet
    floret_offsets = [
        Vector((-0.0012, 0.0008, 0.002)) * scale_factor,
        Vector((0.0012, 0.0008, 0.002)) * scale_factor,
        Vector((0.0, 0.0014, 0.0052)) * scale_factor,
    ]
    
    for f_idx, f_off in enumerate(floret_offsets):
        f_world = pos + rot_mat @ f_off
        tilt_angle = 0.16 * (1.0 if f_idx == 0 else -1.0 if f_idx == 1 else 0.0)
        grain_rot = rot_mat @ Matrix.Rotation(tilt_angle, 3, 'Y')
        
        build_grain(bm, f_world, grain_rot, scale=Vector((0.0018, 0.0023, 0.0062)) * scale_factor)
        
        awn_base = f_world + grain_rot @ Vector((0, 0, 0.0035 * scale_factor))
        awn_dir = (up_dir * 0.82 + facing_dir * 0.28 + side_dir * (0.12 if f_idx==0 else -0.12 if f_idx==1 else 0)).normalized()
        awn_len = (0.058 + random.uniform(-0.008, 0.008)) * scale_factor
        
        build_awn(bm, awn_base, awn_dir, length=awn_len, base_radius=0.00038*scale_factor)

def build_wheat_ear(bm, ear_path_points):
    """Assembles the dense spike (ear) along the rachis at top of stalk."""
    num_levels = 17
    n_pts = len(ear_path_points)
    
    for lvl in range(num_levels):
        t = lvl / (num_levels - 1)
        idx = int(t * (n_pts - 1))
        pos = ear_path_points[idx]
        
        if idx < n_pts - 1:
            up_dir = (ear_path_points[idx+1] - ear_path_points[idx]).normalized()
        else:
            up_dir = (ear_path_points[idx] - ear_path_points[idx-1]).normalized()
            
        envelope = math.sin(t * math.pi)**0.45 if t > 0 else 0.45
        envelope = max(envelope, 0.42)
        
        # Alternating left-right spikelet arrangement along rachis
        facing_angle = (lvl * math.pi) + (lvl * 0.12)
        ref_vec = Vector((1, 0, 0)) if abs(up_dir.z) < 0.9 else Vector((0, 1, 0))
        ortho1 = up_dir.cross(ref_vec).normalized()
        ortho2 = up_dir.cross(ortho1).normalized()
        facing_dir = (ortho1 * math.cos(facing_angle) + ortho2 * math.sin(facing_angle)).normalized()
        
        sp_pos = pos + facing_dir * (0.0018 * envelope)
        build_spikelet(bm, sp_pos, facing_dir, up_dir, scale_factor=envelope)

def create_tiller(bm, base_pos, height=0.85, tilt_angle=0.0, tilt_dir_angle=0.0, seed=1):
    """Creates a single wheat stalk (culm + leaves + grain-bearing head)."""
    random.seed(seed)
    
    num_ctrl = 6
    ctrl_pts = []
    tilt_vec = Vector((math.cos(tilt_dir_angle), math.sin(tilt_dir_angle), 0.0))
    
    for k in range(num_ctrl):
        frac = k / (num_ctrl - 1)
        z = frac * height
        lean = (frac**1.85) * math.sin(tilt_angle) * height
        droop = 0.05 * (frac**3) * tilt_vec
        
        pt = base_pos + Vector((
            tilt_vec.x * lean + droop.x + (random.random() - 0.5) * 0.004,
            tilt_vec.y * lean + droop.y + (random.random() - 0.5) * 0.004,
            z
        ))
        ctrl_pts.append(pt)
        
    stalk_pts = interpolate_stem_path(ctrl_pts, num_samples=60)
    
    ear_start_idx = int(len(stalk_pts) * 0.81)
    stem_pts = stalk_pts[:ear_start_idx]
    ear_pts = stalk_pts[ear_start_idx:]
    
    node_indices = [12, 24, 36, 46]
    build_stem(bm, stem_pts, node_indices, base_radius=0.0033, top_radius=0.0017, segments=10)
    
    # Leaves at node positions
    leaf_angles = [0.0, 2.2, 4.3, 1.4]
    for n_i, idx in enumerate(node_indices):
        if idx < len(stem_pts):
            node_p = stem_pts[idx]
            l_ang = leaf_angles[n_i % len(leaf_angles)] + random.uniform(-0.25, 0.25) + tilt_dir_angle
            l_dir = Vector((math.cos(l_ang), math.sin(l_ang), 0.0))
            
            l_len = 0.23 + random.uniform(-0.03, 0.04)
            l_w = 0.011 + random.uniform(-0.0015, 0.002)
            build_leaf(bm, node_p, l_dir, length=l_len, max_width=l_w, segments=18)
            
    build_wheat_ear(bm, ear_pts)

def create_wheat_material():
    """Warm amber golden procedural material for mature wheat."""
    mat = bpy.data.materials.new(name="MatureWheatAmber")
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs['Base Color'].default_value = (0.84, 0.58, 0.22, 1.0)
        bsdf.inputs['Roughness'].default_value = 0.42
        if 'Subsurface Weight' in bsdf.inputs:
            bsdf.inputs['Subsurface Weight'].default_value = 0.18
            bsdf.inputs['Subsurface Color'].default_value = (0.91, 0.64, 0.22, 1.0)
    return mat

# Construct complete Wheat Plant Assembly
mesh = bpy.data.meshes.new("WheatPlantMesh")
bm = bmesh.new()

# Clump of mature wheat tillers (central main + secondary tillers)
create_tiller(bm, base_pos=Vector((0, 0, 0)), height=0.88, tilt_angle=0.10, tilt_dir_angle=0.5, seed=101)
create_tiller(bm, base_pos=Vector((-0.012, 0.008, 0)), height=0.79, tilt_angle=0.22, tilt_dir_angle=2.6, seed=202)
create_tiller(bm, base_pos=Vector((0.014, -0.010, 0)), height=0.74, tilt_angle=0.26, tilt_dir_angle=-0.9, seed=303)

bm.to_mesh(mesh)
bm.free()

# Set smooth shading on generated polygons
for poly in mesh.polygons:
    poly.use_smooth = True

obj = bpy.data.objects.new("WheatPlant", mesh)
bpy.context.collection.objects.link(obj)

# Assign Amber Wheat Material
mat = create_wheat_material()
obj.data.materials.append(mat)

# Center object and set active
bpy.context.view_layer.objects.active = obj
obj.select_set(True)
