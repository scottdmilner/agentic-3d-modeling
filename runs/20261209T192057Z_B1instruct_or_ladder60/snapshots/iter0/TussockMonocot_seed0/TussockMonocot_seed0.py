import bpy
import bmesh
import math
import random
from mathutils import Vector

# Clear existing scene geometry and objects
bpy.ops.wm.read_factory_settings(use_empty=True)

# Set random seed for deterministic generation of tussock grass distribution
random.seed(42)

def create_blade(bm, base_pos, heading, tilt_start, tilt_end, length, base_width, side_curl):

    segments = 7
    rows = []
    
    cos_h = math.cos(heading)
    sin_h = math.sin(heading)
    
    r_dir = Vector((cos_h, sin_h, 0.0))
    s_dir = Vector((-sin_h, cos_h, 0.0))
    
    p0 = Vector((0.0, 0.0))
    dir0 = Vector((math.sin(tilt_start), math.cos(tilt_start)))
    dir2 = Vector((math.sin(tilt_end), math.cos(tilt_end)))
    
    p1 = p0 + dir0 * (length * 0.45)
    p2 = p1 + dir2 * (length * 0.55)
    
    for i in range(segments + 1):
        t = i / segments
        
        # Curved path along blade using quadratic Bezier in (R, Z) space
        pt_2d = (1.0 - t)**2 * p0 + 2.0 * (1.0 - t) * t * p1 + t**2 * p2
        r_val = pt_2d.x
        z_val = pt_2d.y
        
        # Lateral sway along length
        s_val = side_curl * math.sin(math.pi * t)
        
        pos = base_pos + r_dir * r_val + s_dir * s_val + Vector((0.0, 0.0, z_val))
        
        # Local tangent vector
        if i < segments:
            t_next = (i + 1) / segments
            pt_next_2d = (1.0 - t_next)**2 * p0 + 2.0 * (1.0 - t_next) * t_next * p1 + t_next**2 * p2
            s_val_next = side_curl * math.sin(math.pi * t_next)
            pos_next = base_pos + r_dir * pt_next_2d.x + s_dir * s_val_next + Vector((0.0, 0.0, pt_next_2d.y))
            tangent = (pos_next - pos).normalized()
        else:
            prev_pos = rows[-1][1].co
            tangent = (pos - prev_pos).normalized()
            
        up_ref = Vector((0.0, 0.0, 1.0))
        side_norm = tangent.cross(up_ref)
        if side_norm.length < 1e-4:
            side_norm = s_dir
        else:
            side_norm.normalize()
            
        surf_norm = side_norm.cross(tangent).normalized()
        
        # Taper width and V-fold depth toward pointed tip
        w = max(0.0006, base_width * (1.0 - 0.94 * t))
        d = (base_width * 0.25) * (1.0 - t)
        
        v_mid = pos - surf_norm * d
        v_left = pos + side_norm * (w * 0.5)
        v_right = pos - side_norm * (w * 0.5)
        
        vert_l = bm.verts.new(v_left)
        vert_m = bm.verts.new(v_mid)
        vert_r = bm.verts.new(v_right)
        
        rows.append((vert_l, vert_m, vert_r))
        
    # Construct clean quad topology for blade surface
    for i in range(segments):
        r0 = rows[i]
        r1 = rows[i+1]
        
        bm.faces.new((r0[0], r1[0], r1[1], r0[1]))
        bm.faces.new((r0[1], r1[1], r1[2], r0[2]))

def build_tussock_grass():
    mesh = bpy.data.meshes.new("TussockGrassMesh")
    obj = bpy.data.objects.new("TussockGrass", mesh)
    bpy.context.scene.collection.objects.link(obj)
    
    bm = bmesh.new()
    
    # Layer definitions for compact spherical tussock mound
    layers_config = [
        # (count, min_r, max_r, tilt_start_deg, tilt_end_deg, min_len, max_len, min_w, max_w)
        (90,  0.00, 0.04, (5, 15),   (15, 35),   0.45, 0.55, 0.012, 0.015), # Inner upright core
        (190, 0.03, 0.08, (15, 30),  (35, 60),   0.48, 0.58, 0.011, 0.014), # Mid-inner dome
        (230, 0.07, 0.12, (30, 50),  (60, 85),   0.44, 0.54, 0.010, 0.013), # Mid-outer radiation
        (160, 0.10, 0.15, (45, 65),  (85, 110),  0.35, 0.46, 0.009, 0.012), # Lower arching skirt
        (80,  0.13, 0.17, (60, 80),  (100, 125), 0.20, 0.35, 0.007, 0.010), # Base fine shoots
    ]
    
    for count, min_r, max_r, (ts_min, ts_max), (te_min, te_max), l_min, l_max, w_min, w_max in layers_config:
        for _ in range(count):
            r = random.uniform(min_r, max_r)
            heading = random.uniform(0, 2.0 * math.pi)
            
            # Base height mound curvature
            z_base = max(0.0, 0.06 * (1.0 - (r / 0.18)**2))
            base_pos = Vector((r * math.cos(heading), r * math.sin(heading), z_base))
            
            tilt_start = math.radians(random.uniform(ts_min, ts_max))
            tilt_end = math.radians(random.uniform(te_min, te_max))
            
            length = random.uniform(l_min, l_max)
            width = random.uniform(w_min, w_max)
            side_curl = random.uniform(-0.04, 0.04) * length
            
            create_blade(bm, base_pos, heading, tilt_start, tilt_end, length, width, side_curl)
            
    # Recalculate normals and set smooth shading
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    for f in bm.faces:
        f.smooth = True
        
    bm.to_mesh(mesh)
    bm.free()
    
    # Assign vibrant green material
    mat = bpy.data.materials.new(name="TussockVibrantGreen")
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    bsdf = nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs["Base Color"].default_value = (0.12, 0.46, 0.08, 1.0)
        bsdf.inputs["Roughness"].default_value = 0.38
        
    obj.data.materials.append(mat)
    
    # Position object at origin
    obj.location = (0, 0, 0)
    
    return obj

# Execute creation
tussock_obj = build_tussock_grass()