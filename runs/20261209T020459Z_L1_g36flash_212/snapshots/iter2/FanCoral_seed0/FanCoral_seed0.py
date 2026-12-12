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
        
        # Organic, asymmetrical encrusting root lobes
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

def add_edge_path(pA, pB, rA, rB, arch_bias=0.0):
    """ Helper to add a curved, multi-point path between 2 nodes to avoid straight geometry """
    dx = pB[0] - pA[0]
    dy = pB[1] - pA[1]
    dz = pB[2] - pA[2]
    dist = math.sqrt(dx*dx + dy*dy + dz*dz)
    if dist < 1e-6:
        return
    
    n_sub = 4
    pts = []
    for k in range(n_sub):
        t = k / (n_sub - 1)
        x = pA[0] + dx * t
        y = pA[1] + dy * t
        z = pA[2] + dz * t
        r = rA + (rB - rA) * t
        
        mid_factor = math.sin(t * math.pi)
        
        # Organic wobble
        nx = noise3d(x * 12.0, y * 12.0 + 1.1, z * 12.0) * 0.005 * mid_factor
        ny = noise3d(x * 14.0 + 2.3, y * 14.0, z * 14.0) * 0.005 * mid_factor
        nz = noise2d(x * 13.0 + 3.7, z * 13.0) * 0.004 * mid_factor
        
        # Natural arching for near-horizontal or lower connections
        if abs(dz) < abs(dx) * 0.8:
            arch = (math.sin(x * 18.0 + z * 5.0) * 0.005 + arch_bias) * mid_factor
            nz += arch
            
        pts.append((x + nx, y + ny, z + nz, r))
        
    add_spline_path(pts)

# ------------------------------------------------------------------------------
# 2A. Primary Structural Ribs (Thicker Radial Trunk Branches)
# ------------------------------------------------------------------------------

num_main_ribs = 16
z_start = base_height * 0.70  # Embedded inside holdfast base for seamless join
z_max = 1.65
fan_height = z_max - z_start

for r_idx in range(num_main_ribs):
    t = (r_idx / (num_main_ribs - 1)) * 2.0 - 1.0  # -1.0 to 1.0
    
    steps = 22
    rib_pts = []
    top_reach = 0.88 + 0.12 * noise2d(r_idx * 2.3, 5.1)
    
    for s in range(steps):
        fv = (s / (steps - 1)) * top_reach  # 0.0 to top_reach
        z = z_start + fv * fan_height
        
        # Broad fan envelope expanding outward smoothly to the top
        fw = 0.04 + 0.78 * math.pow(fv, 0.65)
        x_target = t * fw * (0.86 + 0.08 * math.cos(t * math.pi))
        
        wobble_x = noise2d(r_idx * 1.7 + 10.0, fv * 3.5) * 0.035 * (fv + 0.1)
        wobble_y = noise3d(t * 3.0, fv * 3.0, r_idx * 2.5) * 0.014 * fv
        y_cup = -0.012 * (t ** 2) + 0.008 * fv
        
        x = x_target + wobble_x
        y = wobble_y + y_cup
        
        radius_m = (0.013 * (1.0 - fv * 0.55)) * (1.0 + 0.15 * noise2d(r_idx, fv * 8.0))
        rib_pts.append((x, y, z, radius_m))
        
    add_spline_path(rib_pts)

# ------------------------------------------------------------------------------
# 2B. Planar Interconnected Anastomosis Lattice Network
# ------------------------------------------------------------------------------

nu = 52  # Horizontal grid points
nv = 60  # Vertical grid points

grid_nodes = {}

for j in range(nv):
    v_norm = j / (nv - 1)
    z = z_start + v_norm * fan_height
    
    # Fan width profile: expands smoothly outward, staying wide at top
    width = 0.05 + 0.80 * math.pow(v_norm, 0.65)
    
    for i in range(nu):
        u_norm = (i / (nu - 1)) * 2.0 - 1.0  # -1.0 to 1.0
        
        # Organic top boundary irregularity (open fan upper edge)
        top_cut = 0.85 + 0.14 * (0.5 + 0.5 * math.cos(u_norm * math.pi * 0.8)) + noise2d(u_norm * 3.0, 1.2) * 0.06
        if v_norm > top_cut:
            continue
            
        # Shape clipping on side edges
        n_edge = noise2d(u_norm * 3.5, v_norm * 3.5) * 0.06
        if abs(u_norm) > (0.95 + n_edge):
            continue
            
        x_base = u_norm * width
        
        # Shallow planar surface displacement
        y_noise = noise3d(x_base * 2.5, u_norm * 2.0, z * 2.5) * 0.012
        y_cup = -0.015 * (u_norm ** 2) + 0.008 * v_norm
        y_base = y_noise + y_cup
        
        # Organic position jitter
        jx = random.uniform(-0.004, 0.004) * width
        jz = random.uniform(-0.004, 0.004) * (fan_height / nv)
        
        grid_nodes[(i, j)] = (x_base + jx, y_base, z + jz)

connected_nodes = set()
edges = []
has_children = set()

# Base connection layer starts connected to holdfast
for (i, j) in grid_nodes:
    if j <= 1:
        connected_nodes.add((i, j))

# Upward vertical and diagonal growth propagation
for j in range(1, nv):
    for i in range(nu):
        if (i, j) not in grid_nodes:
            continue
            
        candidates = [(i, j-1), (i-1, j-1), (i+1, j-1)]
        valid_parents = [p for p in candidates if p in connected_nodes]
        
        if valid_parents:
            connected_nodes.add((i, j))
            
            # Primary upward connection
            if (i, j-1) in valid_parents and random.random() < 0.70:
                p_main = (i, j-1)
            else:
                p_main = random.choice(valid_parents)
                
            edges.append(((i, j), p_main))
            has_children.add(p_main)
            
            # Secondary bifurcation / cross-connection
            other_parents = [p for p in valid_parents if p != p_main]
            if other_parents and random.random() < 0.30:
                p_sec = random.choice(other_parents)
                edges.append(((i, j), p_sec))
                has_children.add(p_sec)

# Cross links: reduced/curved near base to eliminate straight horizontal struts
for j in range(nv):
    v_n = j / (nv - 1)
    h_prob = 0.20 if v_n < 0.25 else 0.45
    for i in range(nu - 1):
        if (i, j) in connected_nodes and (i+1, j) in connected_nodes:
            if random.random() < h_prob:
                edges.append(((i, j), (i+1, j)))

# Diagonal cross-bracing web links
for j in range(nv - 1):
    for i in range(nu - 1):
        if (i, j) in connected_nodes and (i+1, j+1) in connected_nodes:
            if random.random() < 0.25:
                edges.append(((i, j), (i+1, j+1)))
                has_children.add((i, j))
        if (i+1, j) in connected_nodes and (i, j+1) in connected_nodes:
            if random.random() < 0.25:
                edges.append(((i+1, j), (i, j+1)))
                has_children.add((i+1, j))

# Render all lattice edges using curved multi-point paths
for (nodeA, nodeB) in edges:
    pA = grid_nodes[nodeA]
    pB = grid_nodes[nodeB]
    
    v_normA = nodeA[1] / (nv - 1)
    u_normA = (nodeA[0] / (nu - 1)) * 2.0 - 1.0
    rA = max(0.0016, (0.0038 - 0.0020 * v_normA) * (1.0 - 0.20 * abs(u_normA)))
    
    v_normB = nodeB[1] / (nv - 1)
    u_normB = (nodeB[0] / (nu - 1)) * 2.0 - 1.0
    rB = max(0.0016, (0.0038 - 0.0020 * v_normB) * (1.0 - 0.20 * abs(u_normB)))
    
    add_edge_path(pA, pB, rA, rB)

# ------------------------------------------------------------------------------
# 2C. Free Terminal Branch Tips at Top Boundary
# ------------------------------------------------------------------------------

for node in connected_nodes:
    if node[1] > nv * 0.40 and node not in has_children:
        p_base = grid_nodes[node]
        u_norm = (node[0] / (nu - 1)) * 2.0 - 1.0
        v_norm = node[1] / (nv - 1)
        
        # Extend small free branch tips upward and outward
        num_tips = 2 if random.random() < 0.4 else 1
        for t_idx in range(num_tips):
            tip_len = random.uniform(0.015, 0.040)
            angle = (u_norm * 0.5) + random.uniform(-0.35, 0.35)
            
            dx_tip = math.sin(angle) * tip_len
            dz_tip = math.cos(angle) * tip_len
            dy_tip = random.uniform(-0.003, 0.003)
            
            p_tip = (p_base[0] + dx_tip, p_base[1] + dy_tip, p_base[2] + dz_tip)
            r_base = max(0.0016, 0.0030 - 0.0015 * v_norm)
            r_tip = 0.0010
            
            add_edge_path(p_base, p_tip, r_base, r_tip)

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
