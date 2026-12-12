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
# 1. HOLDFAST BASE (ENCRUSTING ROOT & MAIN TRUNK)
# ==============================================================================

bm_base = bmesh.new()

rings = 14
segments = 32
base_height = 0.28

ring_verts = []
for r in range(rings):
    v_factor = r / (rings - 1)  # 0 at bottom floor, 1 at top trunk transition
    z = v_factor * base_height
    
    # Root flare near ground (z=0)
    flare = math.exp(-v_factor * 8.0)
    
    # Radius tapers from wide anchor disk to tight trunk
    base_radius = 0.03 + 0.14 * flare
    
    # Flatten slightly in Y near top to merge into planar fan shape
    x_stretch = 1.0 + v_factor * 1.2
    y_stretch = 1.0 - v_factor * 0.35
    
    current_ring = []
    for s in range(segments):
        angle = (s / segments) * 2.0 * math.pi
        
        # Organic root fluting ridges at base
        flute_amplitude = flare * 0.3
        flute = 1.0 + flute_amplitude * math.cos(8 * angle) + (flute_amplitude * 0.5) * math.sin(13 * angle)
        
        # Surface noise jitter
        n_val = noise2d(math.cos(angle)*3.0, z*6.0) * 0.08
        
        rad = base_radius * flute * (1.0 + n_val)
        x = math.cos(angle) * rad * x_stretch
        y = math.sin(angle) * rad * y_stretch
        
        v = bm_base.verts.new((x, y, z))
        current_ring.append(v)
    
    ring_verts.append(current_ring)

# Build quads between rings
for r in range(rings - 1):
    for s in range(segments):
        s_next = (s + 1) % segments
        v1 = ring_verts[r][s]
        v2 = ring_verts[r][s_next]
        v3 = ring_verts[r+1][s_next]
        v4 = ring_verts[r+1][s]
        bm_base.faces.new((v1, v2, v3, v4))

# Fill bottom face at floor plane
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
curve_data.bevel_resolution = 2 # 8 cross-section sides

def add_spline_path(pts):
    """ Helper to add a poly spline path with custom position and radius (in meters) """
    spline = curve_data.splines.new('POLY')
    spline.points.add(len(pts) - 1)
    for idx, (x, y, z, r_meters) in enumerate(pts):
        spline.points[idx].co = (x, y, z, 1.0)
        # Point radius scaled by bevel_depth (0.001)
        spline.points[idx].radius = max(0.8, r_meters / curve_data.bevel_depth)

# ------------------------------------------------------------------------------
# 2A. Main Structural Ribs (Thick Primary Branches)
# ------------------------------------------------------------------------------

num_main_ribs = 14
z_start = base_height * 0.75
z_max = 1.75
fan_height = z_max - z_start

for r_idx in range(num_main_ribs):
    t = (r_idx / (num_main_ribs - 1)) * 2.0 - 1.0  # -1.0 to 1.0
    
    steps = 18
    rib_pts = []
    for s in range(steps):
        fv = s / (steps - 1)  # 0.0 to 1.0
        z = z_start + fv * fan_height
        
        # Outer boundary width at this height
        fw = 0.09 + 0.76 * math.pow(fv, 0.75) if fv < 0.2 else 0.82 * math.sin(math.pi * math.pow(fv, 0.72))
        
        # Radial fan distribution
        x_target = t * fw * 0.88
        
        # Organic wobble
        wobble_x = noise2d(r_idx * 1.5, fv * 4.0) * 0.04 * fv
        wobble_y = noise3d(t * 3.0, fv * 3.0, r_idx) * 0.045
        
        # Planar cupping
        y_cup = -0.05 * (t ** 2) + 0.02 * fv
        
        x = x_target + wobble_x
        y = wobble_y + y_cup
        
        # Thickness tapers from thick main branch at base to medium near top
        radius_m = (0.015 * (1.0 - fv * 0.65)) * (1.0 + 0.15 * noise2d(r_idx, fv * 8.0))
        
        rib_pts.append((x, y, z, radius_m))
        
    add_spline_path(rib_pts)

# ------------------------------------------------------------------------------
# 2B. Dense Interconnected Lattice Net (Bifurcating Anastomosis Mesh)
# ------------------------------------------------------------------------------

nu = 48  # Horizontal resolution across fan width
nv = 58  # Vertical resolution along fan height

grid_nodes = {}

for j in range(nv):
    v_norm = j / (nv - 1)
    z = z_start + v_norm * fan_height
    
    # Fan shape width envelope
    if v_norm < 0.15:
        width = 0.07 + 0.72 * math.pow(v_norm / 0.15, 0.8)
    else:
        width = 0.84 * math.sin(math.pi * math.pow(v_norm, 0.72))
        
    for i in range(nu):
        u_norm = (i / (nu - 1)) * 2.0 - 1.0  # -1.0 to 1.0
        
        # Envelope clip check
        n_edge = noise2d(u_norm * 3.5, v_norm * 3.5) * 0.1
        if abs(u_norm) > (0.95 + n_edge):
            continue
            
        x_base = u_norm * width
        
        # Undulating planar surface depth
        y_noise = noise3d(x_base * 3.0, u_norm * 2.0, z * 3.0) * 0.035
        y_cup = -0.06 * (u_norm ** 2) + 0.025 * v_norm
        y_base = y_noise + y_cup
        
        # Jitter coordinates for organic growth irregularity
        jx = random.uniform(-0.007, 0.007) * width
        jz = random.uniform(-0.007, 0.007) * (fan_height / nv)
        
        grid_nodes[(i, j)] = (x_base + jx, y_base, z + jz)

# Generate branching & cross-linking lattice connections
for (i, j), p_curr in grid_nodes.items():
    v_norm = j / (nv - 1)
    u_norm = (i / (nu - 1)) * 2.0 - 1.0
    
    # Calculate local branch thickness (thinner near tips, thicker near center trunk)
    dist_center = abs(u_norm)
    base_r = (0.0042 - 0.0018 * v_norm) * (1.0 - 0.3 * dist_center)
    r1 = max(0.0018, base_r + random.uniform(-0.0003, 0.0005))
    
    # 1. Main vertical upward growth branches (high probability)
    target_ij = None
    if (i, j+1) in grid_nodes and random.random() < 0.92:
        target_ij = (i, j+1)
    elif (i + random.choice([-1, 1]), j+1) in grid_nodes and random.random() < 0.65:
        target_ij = (i + random.choice([-1, 1]), j+1)
        
    if target_ij and target_ij in grid_nodes:
        p_next = grid_nodes[target_ij]
        r2 = max(0.0018, r1 - 0.0002)
        add_spline_path([(p_curr[0], p_curr[1], p_curr[2], r1), (p_next[0], p_next[1], p_next[2], r2)])
        
    # 2. Horizontal cross-struts (lattice web connections)
    if (i+1, j) in grid_nodes and random.random() < 0.58:
        p_next = grid_nodes[(i+1, j)]
        r_cross = r1 * 0.85
        add_spline_path([(p_curr[0], p_curr[1], p_curr[2], r_cross), (p_next[0], p_next[1], p_next[2], r_cross)])
        
    # 3. Diagonal anastomosis (cross-bracing net)
    if (i+1, j+1) in grid_nodes and random.random() < 0.26:
        p_next = grid_nodes[(i+1, j+1)]
        r_diag = r1 * 0.78
        add_spline_path([(p_curr[0], p_curr[1], p_curr[2], r_diag), (p_next[0], p_next[1], p_next[2], r_diag)])
        
    if (i-1, j+1) in grid_nodes and random.random() < 0.22:
        p_next = grid_nodes[(i-1, j+1)]
        r_diag = r1 * 0.78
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

# Ensure object is centered properly at the origin
final_sea_fan.location = (0.0, 0.0, 0.0)

# Final Selection
bpy.ops.object.select_all(action='DESELECT')
final_sea_fan.select_set(True)
bpy.context.view_layer.objects.active = final_sea_fan
