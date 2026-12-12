import bpy
import bmesh
import mathutils
from mathutils import Vector
import math

# Clear existing objects in the scene
bpy.ops.wm.read_factory_settings(use_empty=True)

# -----------------------------------------------------------------------------
# 1. Curve Path & Parallel Transport Frame Generation
# -----------------------------------------------------------------------------

def catmull_rom(p0, p1, p2, p3, t):
    """Calculates Catmull-Rom spline point for parameter t in [0, 1]."""
    t2 = t * t
    t3 = t2 * t
    return 0.5 * (
        (2 * p1) +
        (-p0 + p2) * t +
        (2 * p0 - 5 * p1 + 4 * p2 - p3) * t2 +
        (-p0 + 3 * p1 - 3 * p2 + p3) * t3
    )

def generate_spine_points(control_points, samples_per_segment=25):
    """Generates smooth spine points along control points with Catmull-Rom spline."""
    pts = [control_points[0]] + list(control_points) + [control_points[-1]]
    spine = []
    
    for i in range(1, len(pts) - 2):
        p0, p1, p2, p3 = pts[i-1], pts[i], pts[i+1], pts[i+2]
        for s in range(samples_per_segment):
            t = s / float(samples_per_segment)
            spine.append(catmull_rom(p0, p1, p2, p3, t))
            
    spine.append(pts[-2]) # Add last point
    return spine

def compute_parallel_transport_frames(points):
    """Computes smooth, non-twisting reference frames along a 3D path."""
    n_pts = len(points)
    tangents = []
    
    for i in range(n_pts):
        if i == 0:
            t = (points[1] - points[0]).normalized()
        elif i == n_pts - 1:
            t = (points[-1] - points[-2]).normalized()
        else:
            t = (points[i+1] - points[i-1]).normalized()
        tangents.append(t)
        
    # Initial normal vector
    t0 = tangents[0]
    up = Vector((0, 0, 1))
    if abs(t0.dot(up)) > 0.9:
        up = Vector((0, 1, 0))
    n0 = (up - t0.dot(up) * t0).normalized()
    
    normals = [n0]
    binormals = [t0.cross(n0).normalized()]
    
    # Parallel transport method
    for i in range(n_pts - 1):
        p_i, p_next = points[i], points[i+1]
        t_i, t_next = tangents[i], tangents[i+1]
        
        v1 = p_next - p_i
        c1 = v1.dot(v1)
        
        if c1 < 1e-12:
            n_next = normals[-1]
        else:
            r_l = normals[-1] - (2.0 / c1) * (v1.dot(normals[-1])) * v1
            t_l = t_i - (2.0 / c1) * (v1.dot(t_i)) * v1
            v2 = t_next - t_l
            c2 = v2.dot(v2)
            if c2 < 1e-12:
                n_next = r_l
            else:
                n_next = r_l - (2.0 / c2) * (v2.dot(r_l)) * v2
                
        n_next = (n_next - t_next.dot(n_next) * t_next).normalized()
        b_next = t_next.cross(n_next).normalized()
        
        normals.append(n_next)
        binormals.append(b_next)
        
    return tangents, normals, binormals

# -----------------------------------------------------------------------------
# 2. Cross-Section & Anatomical Profile
# -----------------------------------------------------------------------------

def get_snake_dimensions(u):
    """
    Returns (width, height, ventral_flattening) along length u in [0, 1].
    u = 0 (Snout / Head) to u = 1 (Tail tip).
    Safely clamped to prevent domain errors.
    """
    u = max(0.0, min(1.0, float(u)))
    
    if u < 0.035: # Blunt Snout to Head Peak
        t = u / 0.035
        t = max(0.0, min(1.0, t))
        w = 0.05 + (0.17 - 0.05) * math.sin(t * math.pi * 0.5)
        h = 0.035 + (0.095 - 0.035) * math.sin(t * math.pi * 0.5)
        flat = 0.95
    elif u < 0.07: # Head Peak to Neck Constriction
        t = (u - 0.035) / 0.035
        t = max(0.0, min(1.0, t))
        w = 0.17 - (0.17 - 0.10) * math.sin(t * math.pi * 0.5)
        h = 0.095 - (0.095 - 0.075) * math.sin(t * math.pi * 0.5)
        flat = 0.90
    elif u < 0.22: # Neck to Maximum Body Girth
        t = (u - 0.07) / 0.15
        t = max(0.0, min(1.0, t))
        w = 0.10 + (0.155 - 0.10) * math.sin(t * math.pi * 0.5)
        h = 0.075 + (0.125 - 0.075) * math.sin(t * math.pi * 0.5)
        flat = 0.82
    elif u < 0.70: # Body Taper
        t = (u - 0.22) / 0.48
        t = max(0.0, min(1.0, t))
        w = 0.155 - (0.155 - 0.07) * t
        h = 0.125 - (0.125 - 0.055) * t
        flat = 0.82 + 0.10 * t
    else: # Tail Taper to Fine Tip
        t = (u - 0.70) / 0.30
        t = max(0.0, min(1.0, t))
        rem = max(0.0, 1.0 - t)
        w = 0.07 * math.pow(rem, 1.25) + 0.003
        h = 0.055 * math.pow(rem, 1.25) + 0.003
        flat = 0.92 + 0.08 * t
        
    return w, h, flat

# -----------------------------------------------------------------------------
# 3. Quad Mesh Capping (Clean 4x4 Quad Patch)
# -----------------------------------------------------------------------------

def cap_ring_grid_16(bm, boundary_verts, cap_pos, normal, binormal, tangent, radius, reverse=False):
    """Caps a 16-vertex ring with a clean 4x4 grid of quads."""
    grid = [[None for _ in range(5)] for _ in range(5)]
    
    perimeter_coords = [
        (0,4), (1,4), (2,4), (3,4),
        (4,4), (4,3), (4,2), (4,1),
        (4,0), (3,0), (2,0), (1,0),
        (0,0), (0,1), (0,2), (0,3)
    ]
    
    for idx, (i, j) in enumerate(perimeter_coords):
        grid[i][j] = boundary_verts[idx]
        
    dir_sign = -1.0 if reverse else 1.0
    for i in range(1, 4):
        for j in range(1, 4):
            u_coord = (i / 4.0 - 0.5) * 2.0
            v_coord = (j / 4.0 - 0.5) * 2.0
            dist_sq = u_coord * u_coord + v_coord * v_coord
            dome = math.sqrt(max(0.0, 1.0 - 0.4 * dist_sq))
            
            pos = (cap_pos + 
                   (u_coord * binormal + v_coord * normal) * radius * 0.65 + 
                   tangent * dir_sign * (dome - 1.0) * radius * 0.4)
            grid[i][j] = bm.verts.new(pos)
            
    for i in range(4):
        for j in range(4):
            v0 = grid[i][j]
            v1 = grid[i+1][j]
            v2 = grid[i+1][j+1]
            v3 = grid[i][j+1]
            if reverse:
                bm.faces.new((v0, v3, v2, v1))
            else:
                bm.faces.new((v0, v1, v2, v3))

# -----------------------------------------------------------------------------
# 4. Snake Construction
# -----------------------------------------------------------------------------

def build_snake():
    # S-curve control points (Elevated head upper-left, sinuous curve down to thin tail)
    control_points = [
        Vector((-1.55, -0.10, 1.25)),  # Snout Tip
        Vector((-1.35,  0.35, 1.10)),  # Elevated Neck Arch
        Vector((-0.80,  0.75, 0.70)),  # Upper Curve Peak
        Vector((-0.10,  0.10, 0.35)),  # Mid Descent
        Vector(( 0.55, -0.65, 0.05)),  # Lower S-Curve Sweep
        Vector(( 1.30, -0.15, -0.25)), # Tail Base Curve
        Vector(( 1.95,  0.45, -0.50)), # Thin Tail Tip
    ]
    
    spine = generate_spine_points(control_points, samples_per_segment=25)
    tangents, normals, binormals = compute_parallel_transport_frames(spine)
    
    n_rings = len(spine)
    n_seg = 16  # Vertices per ring
    
    bm = bmesh.new()
    rings = []
    
    for i in range(n_rings):
        pos = spine[i]
        T, N, B = tangents[i], normals[i], binormals[i]
        u = i / float(n_rings - 1)
        
        width, height, ventral_flat = get_snake_dimensions(u)
        ring_verts = []
        
        for j in range(n_seg):
            angle = (2.0 * math.pi * j) / float(n_seg)
            cos_a = math.cos(angle)
            sin_a = math.sin(angle)
            
            # Local cross-section coordinates with ventral (belly) flattening
            x_loc = cos_a * width
            y_loc = sin_a * height
            if sin_a < 0.0:  # Belly side
                y_loc *= ventral_flat
                
            v_pos = pos + x_loc * B + y_loc * N
            vert = bm.verts.new(v_pos)
            ring_verts.append(vert)
            
        rings.append(ring_verts)
        
    # Connect rings with clean quads
    for i in range(n_rings - 1):
        r1 = rings[i]
        r2 = rings[i+1]
        for j in range(n_seg):
            j_next = (j + 1) % n_seg
            v1, v2 = r1[j], r1[j_next]
            v3, v4 = r2[j_next], r2[j]
            bm.faces.new((v1, v2, v3, v4))
            
    # Cap snout and tail tip with quad grids
    w_head, h_head, _ = get_snake_dimensions(0.0)
    cap_ring_grid_16(bm, rings[0], spine[0], normals[0], binormals[0], tangents[0], 
                     radius=min(w_head, h_head), reverse=True)
                     
    w_tail, h_tail, _ = get_snake_dimensions(1.0)
    cap_ring_grid_16(bm, rings[-1], spine[-1], normals[-1], binormals[-1], tangents[-1], 
                     radius=min(w_tail, h_tail), reverse=False)
                     
    # Create Object
    mesh = bpy.data.meshes.new("SnakeMesh")
    bm.to_mesh(mesh)
    bm.free()
    
    snake_obj = bpy.data.objects.new("Snake", mesh)
    bpy.context.collection.objects.link(snake_obj)
    
    # Smooth Shading
    for poly in mesh.polygons:
        poly.use_smooth = True
        
    # Subdivision Surface Modifier for pristine smooth geometry
    subd = snake_obj.modifiers.new(name="Subdivision", type='SUBSURF')
    subd.levels = 2
    subd.render_levels = 2
    
    # Material setup: Uniform deep olive-green, smooth matte surface
    mat = bpy.data.materials.new(name="OliveGreenMatte")
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    bsdf = nodes.get("Principled BSDF")
    
    if bsdf:
        # Deep olive green color
        bsdf.inputs['Base Color'].default_value = (0.12, 0.16, 0.04, 1.0)
        bsdf.inputs['Roughness'].default_value = 0.55
        
    snake_obj.data.materials.append(mat)
    
    return snake_obj

# Execute snake creation
snake_object = build_snake()
