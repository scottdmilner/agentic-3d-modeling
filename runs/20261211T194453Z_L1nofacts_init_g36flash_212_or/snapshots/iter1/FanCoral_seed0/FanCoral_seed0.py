import bpy
import bmesh
import math
import random

# Set random seed for reproducible organic generation
random.seed(101)

# Clear existing objects in scene
if bpy.context.object and bpy.context.object.mode != 'OBJECT':
    bpy.ops.object.mode_set(mode='OBJECT')

bpy.ops.object.select_all(action='SELECT')
bpy.ops.object.delete(confirm=False)

# ==============================================================================
# Helper Pseudo-Noise Functions (Pure Python Math)
# ==============================================================================

def noise2d(x, z):
    return (
        math.sin(x * 3.7 + z * 2.3) * 0.4 +
        math.sin(x * 8.1 - z * 5.7) * 0.3 +
        math.cos(x * 14.3 + z * 11.1) * 0.2 +
        math.sin(x * 27.5 - z * 23.1) * 0.1
    )

def noise3d(x, y, z):
    return (
        math.sin(x * 4.1 + y * 3.3 + z * 2.7) * 0.4 +
        math.cos(x * 7.9 - y * 5.1 + z * 6.3) * 0.3 +
        math.sin(x * 15.3 + y * 13.7 - z * 11.9) * 0.2 +
        math.cos(x * 31.1 - y * 27.3 + z * 29.7) * 0.1
    )

# ==============================================================================
# 1. HOLDFAST BASE (ORGANIC FLARED ROOT & TAPERING TRUNK)
# ==============================================================================

bm_base = bmesh.new()

rings = 16
segments = 32
base_height = 0.26

ring_verts = []
for r in range(rings):
    v_factor = r / (rings - 1)  # 0 at ground contact, 1 at trunk top transition
    z = v_factor * base_height
    
    # Smooth organic flare spreading out at ground level
    flare = math.exp(-v_factor * 5.5)
    
    # Radius tapers smoothly from wide attachment foot to flattened trunk
    base_radius = 0.022 + 0.10 * flare
    
    # Smooth transition from round foot at base to laterally compressed oval trunk at top
    x_stretch = 1.0 + v_factor * 0.45
    y_stretch = 1.0 - v_factor * 0.45
    
    current_ring = []
    for s in range(segments):
        angle = (s / segments) * 2.0 * math.pi
        
        # Soft organic undulating contours for rock attachment (no harsh geometric stars)
        soft_lobes = 1.0 + 0.08 * flare * (math.cos(3 * angle + 0.4) + 0.5 * math.sin(5 * angle))
        
        # Fine surface noise for natural texture
        n_val = noise2d(math.cos(angle) * 2.0, z * 5.0 + v_factor) * 0.05
        
        rad = base_radius * soft_lobes * (1.0 + n_val)
        x = math.cos(angle) * rad * x_stretch
        y = math.sin(angle) * rad * y_stretch
        
        v = bm_base.verts.new((x, y, z))
        current_ring.append(v)
        
    ring_verts.append(current_ring)

# Build quad faces between rings
for r in range(rings - 1):
    for s in range(segments):
        s_next = (s + 1) % segments
        v1 = ring_verts[r][s]
        v2 = ring_verts[r][s_next]
        v3 = ring_verts[r+1][s_next]
        v4 = ring_verts[r+1][s]
        bm_base.faces.new((v1, v2, v3, v4))

# Cap bottom face at ground plane
bm_base.faces.new(reversed(ring_verts[0]))

base_mesh = bpy.data.meshes.new("Holdfast_Mesh")
bm_base.to_mesh(base_mesh)
bm_base.free()

holdfast_obj = bpy.data.objects.new("SeaFan_Holdfast", base_mesh)
bpy.context.collection.objects.link(holdfast_obj)

# ==============================================================================
# 2. CURVE DATA SETUP FOR FAN LATTICE & MAIN RIBS
# ==============================================================================

curve_data = bpy.data.curves.new('SeaFan_Curves', type='CURVE')
curve_data.dimensions = '3D'
curve_data.fill_mode = 'FULL'
curve_data.bevel_depth = 0.001  # Base scale factor for point radii
curve_data.bevel_resolution = 2  # Octagonal cross-section

def add_spline_path(pts):
    """ Helper to add a poly spline path with custom position and radius (in meters) """
    spline = curve_data.splines.new('POLY')
    spline.points.add(len(pts) - 1)
    for idx, (x, y, z, r_meters) in enumerate(pts):
        spline.points[idx].co = (x, y, z, 1.0)
        spline.points[idx].radius = max(0.8, r_meters / curve_data.bevel_depth)

# ------------------------------------------------------------------------------
# 2A. Main Structural Ribs (Thick Primary Vertical Branches)
# ------------------------------------------------------------------------------

num_main_ribs = 14
z_start = base_height * 0.85  # Emerge smoothly from inside top of holdfast
z_max = 1.75
fan_height = z_max - z_start

for r_idx in range(num_main_ribs):
    t = (r_idx / (num_main_ribs - 1)) * 2.0 - 1.0  # -1.0 to 1.0
    
    steps = 20
    rib_pts = []
    for s in range(steps):
        fv = s / (steps - 1)  # 0.0 to 1.0
        z = z_start + fv * fan_height
        
        # Outer boundary width - narrow near base, expanding upward in fan shape
        if fv < 0.2:
            fw = 0.025 + 0.75 * math.pow(fv / 0.2, 0.9) * 0.2
        else:
            fw = 0.025 + 0.15 + 0.65 * math.sin(math.pi * math.pow((fv - 0.2) / 0.8, 0.75))
            
        x_target = t * fw * 0.88
        
        # Organic wobble (scaled by height so branches start centered at trunk top)
        wobble_x = noise2d(r_idx * 1.5, fv * 4.0) * 0.035 * fv
        wobble_y = noise3d(t * 3.0, fv * 3.0, r_idx) * 0.035 * fv
        
        # Gentle planar cupping curve
        y_cup = (-0.04 * (t ** 2) + 0.02 * fv) * fv
        
        x = x_target + wobble_x
        y = wobble_y + y_cup
        
        # Taper radius from main trunk connection to branch tips
        radius_m = (0.014 * (1.0 - fv * 0.6)) * (1.0 + 0.12 * noise2d(r_idx, fv * 8.0))
        
        rib_pts.append((x, y, z, radius_m))
        
    add_spline_path(rib_pts)

# ------------------------------------------------------------------------------
# 2B. Dense Interconnected Lattice Net (Bifurcating Anastomosis Mesh)
# ------------------------------------------------------------------------------

nu = 48  # Horizontal resolution across fan width
nv = 60  # Vertical resolution along fan height

grid_nodes = {}

for j in range(nv):
    v_norm = j / (nv - 1)
    z = z_start + v_norm * fan_height
    
    # Fan shape width envelope - tightly bound at lower base, spreading into full fan
    if v_norm < 0.25:
        width = 0.025 + 0.75 * math.pow(v_norm, 0.85)
    else:
        width = 0.025 + 0.75 * math.pow(0.25, 0.85) + 0.60 * math.sin(math.pi * math.pow((v_norm - 0.25) / 0.75, 0.75))
        
    for i in range(nu):
        u_norm = (i / (nu - 1)) * 2.0 - 1.0  # -1.0 to 1.0
        
        # Organic edge contour clipping
        n_edge = noise2d(u_norm * 3.5, v_norm * 3.5) * 0.08
        if abs(u_norm) > (0.94 + n_edge):
            continue
            
        x_base = u_norm * width
        
        # Planar surface depth (scaled near base so branches emerge neatly vertically)
        y_noise = noise3d(x_base * 3.0, u_norm * 2.0, z * 3.0) * 0.03 * math.sqrt(v_norm)
        y_cup = (-0.05 * (u_norm ** 2) + 0.02 * v_norm) * math.sqrt(v_norm)
        y_base = y_noise + y_cup
        
        # Subtle node jitter for organic non-uniformity
        jx = random.uniform(-0.005, 0.005) * width
        jz = random.uniform(-0.005, 0.005) * (fan_height / nv)
        
        grid_nodes[(i, j)] = (x_base + jx, y_base, z + jz)

# Generate branching & cross-linking lattice connections
for (i, j), p_curr in grid_nodes.items():
    v_norm = j / (nv - 1)
    u_norm = (i / (nu - 1)) * 2.0 - 1.0
    
    # Calculate local branch thickness
    dist_center = abs(u_norm)
    base_r = (0.0038 - 0.0016 * v_norm) * (1.0 - 0.25 * dist_center)
    r1 = max(0.0016, base_r + random.uniform(-0.0003, 0.0004))
    
    # 1. Main vertical upward growth branches (high probability throughout)
    target_ij = None
    if (i, j+1) in grid_nodes and random.random() < 0.92:
        target_ij = (i, j+1)
    elif (i + random.choice([-1, 1]), j+1) in grid_nodes and random.random() < 0.68:
        target_ij = (i + random.choice([-1, 1]), j+1)
        
    if target_ij and target_ij in grid_nodes:
        p_next = grid_nodes[target_ij]
        r2 = max(0.0016, r1 - 0.00015)
        add_spline_path([(p_curr[0], p_curr[1], p_curr[2], r1), (p_next[0], p_next[1], p_next[2], r2)])
        
    # 2. Horizontal cross-struts (ONLY in upper fan, v_norm > 0.12, to avoid horizontal bottom bars)
    if v_norm > 0.12 and (i+1, j) in grid_nodes and random.random() < 0.52:
        p_next = grid_nodes[(i+1, j)]
        r_cross = r1 * 0.82
        add_spline_path([(p_curr[0], p_curr[1], p_curr[2], r_cross), (p_next[0], p_next[1], p_next[2], r_cross)])
        
    # 3. Diagonal anastomosis (cross-bracing net)
    if v_norm > 0.08 and (i+1, j+1) in grid_nodes and random.random() < 0.25:
        p_next = grid_nodes[(i+1, j+1)]
        r_diag = r1 * 0.75
        add_spline_path([(p_curr[0], p_curr[1], p_curr[2], r_diag), (p_next[0], p_next[1], p_next[2], r_diag)])
        
    if v_norm > 0.08 and (i-1, j+1) in grid_nodes and random.random() < 0.22:
        p_next = grid_nodes[(i-1, j+1)]
        r_diag = r1 * 0.75
        add_spline_path([(p_curr[0], p_curr[1], p_curr[2], r_diag), (p_next[0], p_next[1], p_next[2], r_diag)])

# Instantiate Lattice Curve Object
lattice_obj = bpy.data.objects.new("SeaFan_Lattice", curve_data)
bpy.context.collection.objects.link(lattice_obj)

# ==============================================================================
# 3. CONVERT CURVES TO MESH & COMBINE INTO SINGLE MODEL
# ==============================================================================

# Convert Curve object into standard Mesh geometry
bpy.ops.object.select_all(action='DESELECT')
lattice_obj.select_set(True)
bpy.context.view_layer.objects.active = lattice_obj
bpy.ops.object.convert(target='MESH')

# Join Holdfast base mesh and Lattice branch mesh together
bpy.ops.object.select_all(action='DESELECT')
holdfast_obj.select_set(True)
lattice_obj.select_set(True)
bpy.context.view_layer.objects.active = holdfast_obj
bpy.ops.object.join()

final_sea_fan = holdfast_obj
final_sea_fan.name = "Sea_Fan_Coral"

# Apply smooth shading across all polygons
for poly in final_sea_fan.data.polygons:
    poly.use_smooth = True

# Center object location at origin
final_sea_fan.location = (0.0, 0.0, 0.0)

# Final Selection
bpy.ops.object.select_all(action='DESELECT')
final_sea_fan.select_set(True)
bpy.context.view_layer.objects.active = final_sea_fan