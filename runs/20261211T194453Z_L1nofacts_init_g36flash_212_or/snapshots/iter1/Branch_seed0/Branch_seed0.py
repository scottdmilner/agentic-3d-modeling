import bpy
import bmesh
import math
import random
from mathutils import Vector, Matrix

# Clear default scene completely
bpy.ops.wm.read_factory_settings(use_empty=True)

# Deterministic seed for reproducible organic variation
random.seed(2025)

def get_orthonormal_frame(direction):
    """Generates an orthonormal basis (d, u, v) from a direction vector."""
    d = direction.normalized()
    ref = Vector((0, 0, 1)) if abs(d.z) < 0.85 else Vector((1, 0, 0))
    u = d.cross(ref).normalized()
    v = d.cross(u).normalized()
    return d, u, v

def generate_curved_path(start_pos, start_dir, length, steps, radius_start, radius_end,
                         curve_freq=1.2, curve_amp=0.025, noise_scale=0.002, node_indices=[]):
    """
    Generates path points and radii for a stem or branch with natural, organic 
    sine-wave curvature, node swellings, and smooth tapering.
    """
    d, u, v = get_orthonormal_frame(start_dir)
    
    phase_u = random.uniform(0, math.pi * 2)
    phase_v = random.uniform(0, math.pi * 2)
    
    points = []
    radii = []
    
    curr_p = start_pos.copy()
    curr_d = d.copy()
    step_len = length / steps
    
    for i in range(steps + 1):
        t = i / steps
        
        # Non-linear organic taper
        r = radius_start * ((1.0 - t) ** 0.8) + radius_end * t
        
        # Swelling / knotting at nodes where side branches emerge
        if i in node_indices or any(abs(i - ni) <= 1 for ni in node_indices):
            r *= 1.25
            
        points.append(curr_p.copy())
        radii.append(r)
        
        if i == steps:
            break
            
        # Continuous organic bending + random micro-knots
        macro_bend = (u * math.sin(t * math.pi * curve_freq + phase_u) +
                      v * math.cos(t * math.pi * curve_freq * 0.8 + phase_v)) * (curve_amp / length)
        
        micro_noise = Vector((
            random.uniform(-1, 1),
            random.uniform(-1, 1),
            random.uniform(-1, 1)
        )) * (noise_scale / step_len)
        
        curr_d = (curr_d + macro_bend + micro_noise).normalized()
        curr_p += curr_d * step_len
        
    return points, radii

def build_tube(bm, points, radii, sides=8):
    """Fleshes out a path of points and radii into a smooth cylindrical tube in bmesh."""
    if len(points) < 2:
        return []
        
    t0 = (points[1] - points[0]).normalized()
    _, prev_u, prev_v = get_orthonormal_frame(t0)
    prev_t = t0
    
    rings = []
    for i in range(len(points)):
        p = points[i]
        r = radii[i]
        
        if i < len(points) - 1:
            t = (points[i+1] - points[i]).normalized()
        else:
            t = (points[i] - points[i-1]).normalized()
            
        if abs(prev_t.dot(t)) > 0.9999:
            u, v = prev_u, prev_v
        else:
            q = prev_t.rotation_difference(t)
            u = (q @ prev_u).normalized()
            v = (q @ prev_v).normalized()
            
        prev_u, prev_v, prev_t = u, v, t
        
        ring = []
        for s in range(sides):
            angle = 2.0 * math.pi * s / sides
            offset = (math.cos(angle) * u + math.sin(angle) * v) * r
            v_mesh = bm.verts.new(p + offset)
            ring.append(v_mesh)
        rings.append(ring)
        
    for i in range(len(rings) - 1):
        r1 = rings[i]
        r2 = rings[i+1]
        for s in range(sides):
            sn = (s + 1) % sides
            bm.faces.new([r1[s], r1[sn], r2[sn], r2[s]])
            
    bm.faces.new(rings[0][::-1])
    bm.faces.new(rings[-1])
    
    return rings

def add_leaf(bm, pos, attach_dir, leaf_normal, scale=1.0):
    """
    Constructs a distinct 3D leaf blade with a slender petiole stem, 
    longitudinal curvature, V-shaped transverse fold, and real volumetric thickness.
    """
    length = 0.018 * scale
    width = 0.0065 * scale
    petiole_len = length * 0.22
    blade_len = length * 0.78
    
    z_axis = attach_dir.normalized()
    x_axis = leaf_normal.cross(z_axis).normalized()
    y_axis = z_axis.cross(x_axis).normalized()
    rot = Matrix((x_axis, y_axis, z_axis)).transposed()
    
    # 1. Petiole mini-tube connection
    petiole_pts = [pos + rot @ Vector((0, 0, t * petiole_len)) for t in [0.0, 0.5, 1.0]]
    petiole_radii = [width * 0.09, width * 0.07, width * 0.06]
    build_tube(bm, petiole_pts, petiole_radii, sides=5)
    
    # 2. Leaf Blade volume (Top & Bottom surface grid)
    l_steps = 6
    w_steps = 4
    
    top_grid = []
    bot_grid = []
    
    for i in range(l_steps + 1):
        u = i / l_steps  # 0 to 1 along blade length
        z_local = petiole_len + u * blade_len
        
        # Blade contour: tapered base, broad middle, acute tip
        if u < 0.12:
            w_factor = u / 0.12
        else:
            w_factor = math.sin(((1.0 - u) / 0.88) ** 0.65 * math.pi)
            
        w_curr = width * w_factor
        
        # Natural droop curving down along length
        y_arch = -0.16 * blade_len * (u ** 1.7)
        
        # Blade volumetric thickness profile
        thick = width * 0.05 * (1.0 - u * 0.6)
        
        top_row = []
        bot_row = []
        
        for j in range(w_steps + 1):
            v_frac = (j / w_steps) - 0.5  # -0.5 to 0.5 across blade width
            x_local = v_frac * w_curr
            
            # Central midrib fold (V-shape / cupping)
            y_fold = (0.5 - abs(v_frac)) * width * 0.14
            
            p_top = pos + rot @ Vector((x_local, y_arch + y_fold + thick * 0.5, z_local))
            p_bot = pos + rot @ Vector((x_local, y_arch + y_fold - thick * 0.5, z_local))
            
            top_row.append(bm.verts.new(p_top))
            bot_row.append(bm.verts.new(p_bot))
            
        top_grid.append(top_row)
        bot_grid.append(bot_row)
        
    # Stitch top faces
    for i in range(l_steps):
        for j in range(w_steps):
            bm.faces.new([top_grid[i][j], top_grid[i][j+1], top_grid[i+1][j+1], top_grid[i+1][j]])
            
    # Stitch bottom faces
    for i in range(l_steps):
        for j in range(w_steps):
            bm.faces.new([bot_grid[i][j], bot_grid[i+1][j], bot_grid[i+1][j+1], bot_grid[i][j+1]])
            
    # Stitch border rim around leaf edge
    for i in range(l_steps):
        bm.faces.new([top_grid[i][0], top_grid[i+1][0], bot_grid[i+1][0], bot_grid[i][0]])
        bm.faces.new([top_grid[i][w_steps], bot_grid[i][w_steps], bot_grid[i+1][w_steps], top_grid[i+1][w_steps]])
    for j in range(w_steps):
        bm.faces.new([top_grid[0][j], bot_grid[0][j], bot_grid[0][j+1], top_grid[0][j+1]])
        bm.faces.new([top_grid[l_steps][j], top_grid[l_steps][j+1], bot_grid[l_steps][j+1], bot_grid[l_steps][j]])

def add_bud(bm, pos, growth_dir, scale=1.0):
    """Adds a small dormant node bud."""
    d, u, v = get_orthonormal_frame(growth_dir)
    rot = Matrix((u, v, d)).transposed()
    r = 0.0009 * scale
    h = 0.0026 * scale
    sides = 5
    
    base = []
    for s in range(sides):
        a = 2 * math.pi * s / sides
        p = pos + rot @ Vector((math.cos(a)*r, math.sin(a)*r, 0))
        base.append(bm.verts.new(p))
    tip = bm.verts.new(pos + rot @ Vector((0, 0, h)))
    
    for s in range(sides):
        sn = (s + 1) % sides
        bm.faces.new([base[s], base[sn], tip])

# Build complete twig assembly in BMesh
bm = bmesh.new()

# Main trunk parameters: elegant organic curvature, node bumps, and clear tapering
main_nodes = [8, 16, 23, 29]
stem_pts, stem_radii = generate_curved_path(
    start_pos=Vector((0, 0, -0.13)),
    start_dir=Vector((0.06, 0.03, 0.96)),
    length=0.27,
    steps=34,
    radius_start=0.0030,
    radius_end=0.0007,
    curve_freq=1.4,
    curve_amp=0.026,
    noise_scale=0.0018,
    node_indices=main_nodes
)

build_tube(bm, stem_pts, stem_radii, sides=8)

# Define offshoots springing from nodes along the stem
branches_config = [
    # (node_idx, initial_dir, length, r_start, r_end, steps)
    (main_nodes[0], Vector((0.70, 0.15, 0.45)),  0.095, 0.0016, 0.0005, 14),
    (main_nodes[1], Vector((-0.65, 0.35, 0.40)), 0.080, 0.0014, 0.0004, 12),
    (main_nodes[2], Vector((0.45, -0.60, 0.50)), 0.055, 0.0012, 0.0004, 10),
    (main_nodes[3], Vector((-0.35, -0.45, 0.65)), 0.038, 0.0009, 0.0003, 8),
]

leaf_attachment_list = []

for node_idx, dir_vec, b_length, r_start, r_end, b_steps in branches_config:
    attach_p = stem_pts[node_idx]
    
    # Generate gently arcing side branch path
    b_pts, b_radii = generate_curved_path(
        start_pos=attach_p,
        start_dir=dir_vec,
        length=b_length,
        steps=b_steps,
        radius_start=r_start,
        radius_end=r_end,
        curve_freq=0.9,
        curve_amp=0.012,
        noise_scale=0.0015
    )
    
    build_tube(bm, b_pts, b_radii, sides=7)
    add_bud(bm, attach_p, dir_vec, scale=1.0)
    
    # Leaves on branch tip
    tip_p = b_pts[-1]
    tip_d = (b_pts[-1] - b_pts[-2]).normalized()
    n1 = Vector((random.uniform(-1, 1), random.uniform(-1, 1), random.uniform(0.3, 1))).normalized()
    leaf_attachment_list.append((tip_p, tip_d, n1, random.uniform(0.85, 1.1)))
    
    alt_d = (tip_d + Vector((random.uniform(-0.3, 0.3), random.uniform(-0.3, 0.3), random.uniform(-0.2, 0.2)))).normalized()
    n2 = n1.cross(tip_d).normalized()
    leaf_attachment_list.append((tip_p, alt_d, n2, random.uniform(0.75, 0.95)))
    
    # Intermediate node leaf on longer branches
    if b_steps >= 12:
        mid_i = b_steps // 2
        mid_p = b_pts[mid_i]
        mid_d = (b_pts[mid_i] - b_pts[mid_i-1]).normalized()
        side_growth = (mid_d + Vector((random.uniform(-0.5, 0.5), random.uniform(-0.5, 0.5), 0.2))).normalized()
        mid_norm = side_growth.cross(mid_d).normalized()
        leaf_attachment_list.append((mid_p, side_growth, mid_norm, random.uniform(0.7, 0.9)))
        add_bud(bm, mid_p, side_growth, scale=0.85)

# Leaves and terminal bud at the apex of the main stem
stem_tip_p = stem_pts[-1]
stem_tip_d = (stem_pts[-1] - stem_pts[-2]).normalized()

leaf_attachment_list.append((stem_tip_p, (stem_tip_d + Vector((0.25, 0.1, 0.2))).normalized(), Vector((0, 1, 0)), 1.05))
leaf_attachment_list.append((stem_tip_p, (stem_tip_d + Vector((-0.3, -0.2, 0.15))).normalized(), Vector((1, 0, 0)), 0.85))
add_bud(bm, stem_tip_p, stem_tip_d, scale=1.1)

# Generate individual leaves
for pos, l_dir, l_norm, l_scale in leaf_attachment_list:
    add_leaf(bm, pos, l_dir, l_norm, scale=l_scale)

# Convert BMesh to Scene Object
mesh = bpy.data.meshes.new("TwigMesh")
bm.to_mesh(mesh)
bm.free()

obj = bpy.data.objects.new("Twig", mesh)
bpy.context.collection.objects.link(obj)

# Enable smooth shading across all polygons
for poly in mesh.polygons:
    poly.use_smooth = True

# Add Subdivision Surface modifier for high-fidelity organic smoothness
subsurf = obj.modifiers.new(name="Subsurf", type='SUBSURF')
subsurf.levels = 2
subsurf.render_levels = 2

# Activate object
bpy.context.view_layer.objects.active = obj
obj.select_set(True)
