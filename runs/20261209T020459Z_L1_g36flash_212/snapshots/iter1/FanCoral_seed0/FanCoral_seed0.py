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
# 1. HOLDFAST BASE (ORGANIC ENCRUSTING ROOT & TRUNK)
# ==============================================================================

bm_base = bmesh.new()

rings = 16
segments = 32
base_height = 0.18

ring_verts = []
for r in range(rings):
    v_factor = r / (rings - 1)  # 0 at bottom floor plane, 1 at top trunk transition
    z = v_factor * base_height
    
    # Root flare expanding outward near ground plane (z=0)
    flare = math.exp(-v_factor * 6.5)
    
    # Base radius tapers from wide anchor disk to trunk
    base_radius = 0.025 + 0.12 * flare
    
    # Flatten in Y to match planar fan growth
    x_stretch = 1.0 + v_factor * 0.6
    y_stretch = max(0.35, 1.0 - v_factor * 0.55)
    
    current_ring = []
    for s in range(segments):
        angle = (s / segments) * 2.0 * math.pi
        
        # Organic, asymmetrical encrusting root lobes (smooth low-frequency variation)
        n_angle = math.sin(angle * 3 + 0.7) * 0.22 + math.cos(angle * 5 - 1.2) * 0.12 + noise2d(math.cos(angle)*2.0, z*4.0) * 0.08
        flute = 1.0 + flare * n_angle
        
        rad = base_radius * flute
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

# Fill bottom face flush on floor plane (z=0)
bm_base.faces.new(reversed(ring_verts[0]))

base_mesh = bpy.data.meshes.new("Holdfast_Mesh")
bm_base.to_mesh(base_mesh)
bm_base.free()

holdfast_obj = bpy.data.objects.new("SeaFan_Holdfast", base_mesh)
bpy.context.collection.objects.link(holdfast_obj)

# ==============================================================================
# 2. CURVE DATA SETUP FOR PLANAR FAN LATTICE & MAIN RIBS
# ==============================================================================

curve_data = bpy.data.curves.new('SeaFan_Curves', type='CURVE')
curve_data.dimensions = '3D'
curve_data.fill_mode = 'FULL'
curve_data.bevel_depth = 0.001  # Base unit conversion depth
curve_data.bevel_resolution = 2 # Smooth 8-sided tube cross-sections

def add_spline_path(pts):
    """ Helper to add a poly spline path with point position and radius (in meters) """
    spline = curve_data.splines.new('POLY')
    spline.points.add(len(pts) - 1)
    for idx, (x, y, z, r_meters) in enumerate(pts):
        spline.points[idx].co = (x, y, z, 1.0)
        spline.points[idx].radius = max(0.8, r_meters / curve_data.bevel_depth)

# ------------------------------------------------------------------------------
# 2A. Primary Structural Ribs (Thicker Radial Trunk Branches)
# ------------------------------------------------------------------------------

num_main_ribs = 14
z_start = base_height * 0.70  # Embedded inside holdfast base for seamless join
z_max = 1.70
fan_height = z_max - z_start

for r_idx in range(num_main_ribs):
    t = (r_idx / (num_main_ribs - 1)) * 2.0 - 1.0  # -1.0 to 1.0
    
    steps = 18
    rib_pts = []
    for s in range(steps):
        fv = s / (steps - 1)  # 0.0 to 1.0
        z = z_start + fv * fan_height
        
        # Fan envelope width
        fw = 0.08 + 0.74 * math.pow(fv, 0.75) if fv < 0.2 else 0.82 * math.sin(math.pi * math.pow(fv, 0.72))
        x_target = t * fw * 0.88
        
        # Organic wobble & strict shallow planar depth profile
        wobble_x = noise2d(r_idx * 1.5, fv * 4.0) * 0.035 * fv
        wobble_y = noise3d(t * 3.0, fv * 3.0, r_idx) * 0.012
        y_cup = -0.015 * (t ** 2) + 0.008 * fv
        
        x = x_target + wobble_x
        y = wobble_y + y_cup
        
        radius_m = (0.014 * (1.0 - fv * 0.60)) * (1.0 + 0.15 * noise2d(r_idx, fv * 8.0))
        rib_pts.append((x, y, z, radius_m))
        
    add_spline_path(rib_pts)

# ------------------------------------------------------------------------------
# 2B. Planar Interconnected Anastomosis Lattice Network
# ------------------------------------------------------------------------------

nu = 48  # Horizontal grid points
nv = 58  # Vertical grid points

grid_nodes = {}

for j in range(nv):
    v_norm = j / (nv - 1)
    z = z_start + v_norm * fan_height
    
    # Envelope width calculation
    if v_norm < 0.15:
        width = 0.06 + 0.72 * math.pow(v_norm / 0.15, 0.8)
    else:
        width = 0.82 * math.sin(math.pi * math.pow(v_norm, 0.72))
        
    for i in range(nu):
        u_norm = (i / (nu - 1)) * 2.0 - 1.0  # -1.0 to 1.0
        
        # Shape clipping check
        n_edge = noise2d(u_norm * 3.5, v_norm * 3.5) * 0.08
        if abs(u_norm) > (0.95 + n_edge):
            continue
            
        x_base = u_norm * width
        
        # Shallow planar surface displacement
        y_noise = noise3d(x_base * 2.5, u_norm * 2.0, z * 2.5) * 0.010
        y_cup = -0.015 * (u_norm ** 2) + 0.008 * v_norm
        y_base = y_noise + y_cup
        
        # Organic position jitter
        jx = random.uniform(-0.005, 0.005) * width
        jz = random.uniform(-0.005, 0.005) * (fan_height / nv)
        
        grid_nodes[(i, j)] = (x_base + jx, y_base, z + jz)

# Guarantee 100% connectivity without floating islands using BFS/growth tracking
connected_nodes = set()
edges = []

# Layer j=0 starts connected to the base trunk
for (i, j) in grid_nodes:
    if j == 0:
        connected_nodes.add((i, j))

# Upward vertical and diagonal growth propagation
for j in range(1, nv):
    for i in range(nu):
        if (i, j) not in grid_nodes:
            continue
            
        # Candidates for lower parent nodes
        candidates = [(i, j-1), (i-1, j-1), (i+1, j-1)]
        valid_parents = [p for p in candidates if p in connected_nodes]
        
        if valid_parents:
            connected_nodes.add((i, j))
            
            # Primary upward connection
            if (i, j-1) in valid_parents and random.random() < 0.75:
                p_main = (i, j-1)
            else:
                p_main = random.choice(valid_parents)
                
            edges.append(((i, j), p_main))
            
            # Secondary bifurcation / cross-connection (30% chance)
            other_parents = [p for p in valid_parents if p != p_main]
            if other_parents and random.random() < 0.35:
                p_sec = random.choice(other_parents)
                edges.append(((i, j), p_sec))

# Horizontal cross-struts between adjacent connected nodes
for j in range(nv):
    for i in range(nu - 1):
        if (i, j) in connected_nodes and (i+1, j) in connected_nodes:
            if random.random() < 0.55:
                edges.append(((i, j), (i+1, j)))

# Diagonal cross-bracing web links
for j in range(nv - 1):
    for i in range(nu - 1):
        if (i, j) in connected_nodes and (i+1, j+1) in connected_nodes:
            if random.random() < 0.22:
                edges.append(((i, j), (i+1, j+1)))
        if (i+1, j) in connected_nodes and (i, j+1) in connected_nodes:
            if random.random() < 0.22:
                edges.append(((i+1, j), (i, j+1)))

# Add generated connected lattice edges to curve data
for (nodeA, nodeB) in edges:
    pA = grid_nodes[nodeA]
    pB = grid_nodes[nodeB]
    
    v_normA = nodeA[1] / (nv - 1)
    u_normA = (nodeA[0] / (nu - 1)) * 2.0 - 1.0
    rA = max(0.0018, (0.0040 - 0.0018 * v_normA) * (1.0 - 0.25 * abs(u_normA)))
    
    v_normB = nodeB[1] / (nv - 1)
    u_normB = (nodeB[0] / (nu - 1)) * 2.0 - 1.0
    rB = max(0.0018, (0.0040 - 0.0018 * v_normB) * (1.0 - 0.25 * abs(u_normB)))
    
    add_spline_path([(pA[0], pA[1], pA[2], rA), (pB[0], pB[1], pB[2], rB)])

# Instantiate Lattice Curve Object
lattice_obj = bpy.data.objects.new("SeaFan_Lattice", curve_data)
bpy.context.collection.objects.link(lattice_obj)

# ==============================================================================
# 3. CONVERT CURVES TO MESH & COMBINE INTO SINGLE MODEL
# ==============================================================================

bpy.ops.object.select_all(action='DESELECT')
lattice_obj.select_set(True)
bpy.context.view_layer.objects.active = lattice_obj
bpy.ops.object.convert(target='MESH')

# Join Holdfast base mesh and Lattice branch mesh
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

# Ensure object is positioned properly at origin
final_sea_fan.location = (0.0, 0.0, 0.0)

# Final Selection
bpy.ops.object.select_all(action='DESELECT')
final_sea_fan.select_set(True)
bpy.context.view_layer.objects.active = final_sea_fan