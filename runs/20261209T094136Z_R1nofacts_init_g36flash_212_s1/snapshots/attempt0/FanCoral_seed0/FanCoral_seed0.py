import bpy
import bmesh
import math
import random
from mathutils import Vector, Noise

# Set random seed for reproducible organic variation
random.seed(42)

# Clear existing objects in the scene
if bpy.context.object and bpy.context.object.mode != 'OBJECT':
    bpy.ops.object.mode_set(mode='OBJECT')

bpy.ops.object.select_all(action='SELECT')
bpy.ops.object.delete(confirm=False)

# ==========================================
# 1. GENERATE HOLDFAST / BASE TRUNK
# ==========================================

bm_base = bmesh.new()

rings = 16
segments = 32
base_height = 0.35

ring_verts = []
for r in range(rings):
    v_factor = r / (rings - 1)  # 0 at bottom, 1 at top
    z = v_factor * base_height
    
    # Base flares outward at bottom with root-like fluting
    base_radius = 0.035 + 0.12 * math.exp(-v_factor * 7.0)
    
    # Expand X more than Y to transition into planar fan shape
    x_stretch = 1.0 + v_factor * 2.2
    y_stretch = 1.0 - v_factor * 0.35
    
    current_ring = []
    for s in range(segments):
        angle = (s / segments) * 2.0 * math.pi
        
        # Organic fluting / root ridges near base
        flute_amplitude = (1.0 - v_factor) * 0.25
        flute = 1.0 + flute_amplitude * math.cos(7 * angle) + 0.1 * math.sin(13 * angle)
        
        # Noise displacement
        n_val = Noise.noise(Vector((math.cos(angle)*2, math.sin(angle)*2, z*5))) * 0.1
        
        rad = base_radius * flute * (1.0 + n_val)
        x = math.cos(angle) * rad * x_stretch
        y = math.sin(angle) * rad * y_stretch
        
        v = bm_base.verts.new((x, y, z))
        current_ring.append(v)
    
    ring_verts.append(current_ring)

# Create faces for base cylinder rings
for r in range(rings - 1):
    for s in range(segments):
        s_next = (s + 1) % segments
        v1 = ring_verts[r][s]
        v2 = ring_verts[r][s_next]
        v3 = ring_verts[r+1][s_next]
        v4 = ring_verts[r+1][s]
        bm_base.faces.new((v1, v2, v3, v4))

# Fill bottom cap
bottom_cap_verts = ring_verts[0]
bm_base.faces.new(reversed(bottom_cap_verts))

base_mesh = bpy.data.meshes.new("Holdfast_Mesh")
bm_base.to_mesh(base_mesh)
bm_base.free()

holdfast_obj = bpy.data.objects.new("SeaFan_Holdfast", base_mesh)
bpy.context.collection.objects.link(holdfast_obj)


# ==========================================
# 2. GENERATE DENSE LATTICE NET
# ==========================================

nu = 48  # Horizontal resolution across fan
nv = 58  # Vertical resolution along growth height

grid_verts = {}
lattice_bm = bmesh.new()

# Define fan shape envelope
def in_fan_envelope(u_norm, v_norm, x, z):
    # u_norm in [-0.5, 0.5], v_norm in [0, 1]
    dx = u_norm * 2.0  # Normalized X in [-1, 1]
    dz = (v_norm - 0.5) * 2.0  # Normalized Z in [-1, 1]
    
    # Distance in skewed ellipse space
    dist = math.sqrt(dx*dx * 0.85 + dz*dz * 0.7)
    
    # Bottom cut-off
    if v_norm < 0.08 and abs(u_norm) > 0.12:
        return False
    
    # Organic perimeter noise
    n = Noise.noise(Vector((x * 2.5, z * 2.5, 0.5))) * 0.18
    return dist <= (0.88 + n)

# Generate grid points
for j in range(nv):
    v_norm = j / (nv - 1)  # 0 to 1
    z = base_height + v_norm * 1.45
    
    # Fan spreads outward with height
    spread = 0.12 + 1.25 * math.pow(v_norm, 0.82)
    
    for i in range(nu):
        u_norm = (i / (nu - 1)) - 0.5  # -0.5 to 0.5
        
        # Base coordinate with fan curvature
        x = u_norm * spread
        
        # Organic wobble in Y (shallow planar depth)
        y_noise = (Noise.noise(Vector((x * 3.0, z * 3.0, 1.7))) - 0.5) * 0.09 * (1.0 + v_norm)
        # Slight backward/forward cupping of the overall fan
        y_cup = -0.08 * (u_norm * 2.0)**2 + 0.03 * v_norm
        y = y_noise + y_cup
        
        if in_fan_envelope(u_norm, v_norm, x, z):
            # Jitter grid coordinates for organic mesh structure
            j_x = (random.random() - 0.5) * (spread / nu) * 0.75
            j_z = (random.random() - 0.5) * (1.45 / nv) * 0.65
            
            vert = lattice_bm.verts.new((x + j_x, y, z + j_z))
            grid_verts[(i, j)] = vert

# Create interconnected lattice edges (bifurcating net structure)
for (i, j), v_curr in grid_verts.items():
    # Vertical upward connections (main growth paths)
    if (i, j+1) in grid_verts:
        if random.random() < 0.94:  # High continuity vertically
            lattice_bm.edges.new((v_curr, grid_verts[(i, j+1)]))
            
    # Horizontal cross-struts (lattice connections)
    if (i+1, j) in grid_verts:
        if random.random() < 0.62:  # Periodic cross links
            lattice_bm.edges.new((v_curr, grid_verts[(i+1, j)]))
            
    # Diagonal anastomosis (lattice network cross-bracing)
    if (i+1, j+1) in grid_verts:
        if random.random() < 0.28:
            lattice_bm.edges.new((v_curr, grid_verts[(i+1, j+1)]))
            
    if (i-1, j+1) in grid_verts:
        if random.random() < 0.22:
            lattice_bm.edges.new((v_curr, grid_verts[(i-1, j+1)]))

lattice_mesh = bpy.data.meshes.new("Lattice_Mesh")
lattice_bm.to_mesh(lattice_mesh)
lattice_bm.free()

lattice_obj = bpy.data.objects.new("SeaFan_Lattice", lattice_mesh)
bpy.context.collection.objects.link(lattice_obj)

# Convert lattice mesh edges into 3D curves/tubes
bpy.ops.object.select_all(action='DESELECT')
lattice_obj.select_set(True)
bpy.context.view_layer.objects.active = lattice_obj
bpy.ops.object.convert(target='CURVE')

lattice_curve = lattice_obj.data
lattice_curve.bevel_depth = 0.0032
lattice_curve.bevel_resolution = 2

# Convert back to mesh geometry
bpy.ops.object.convert(target='MESH')


# ==========================================
# 3. GENERATE MAIN STRUCTURAL RIBS
# ==========================================

ribs_bm = bmesh.new()
num_main_ribs = 10

for r_idx in range(num_main_ribs):
    t = (r_idx / (num_main_ribs - 1)) - 0.5  # -0.5 to 0.5
    
    # Path along height
    steps = 40
    prev_v = None
    
    curr_x = t * 0.15
    curr_y = 0.0
    curr_z = base_height * 0.8
    
    for s in range(steps):
        factor = s / (steps - 1)
        target_z = base_height + factor * 1.45
        target_x = t * (0.15 + 1.2 * math.pow(factor, 0.85))
        
        # Add random branching wobble
        wobble_x = (Noise.noise(Vector((r_idx * 1.5, factor * 4.0, 0.0))) - 0.5) * 0.04
        wobble_y = (Noise.noise(Vector((r_idx * 1.5, factor * 4.0, 2.5))) - 0.5) * 0.05
        
        x = target_x + wobble_x
        y = wobble_y
        z = target_z
        
        v = ribs_bm.verts.new((x, y, z))
        if prev_v:
            ribs_bm.edges.new((prev_v, v))
        prev_v = v

ribs_mesh = bpy.data.meshes.new("Ribs_Mesh")
ribs_bm.to_mesh(ribs_mesh)
ribs_bm.free()

ribs_obj = bpy.data.objects.new("SeaFan_Ribs", ribs_mesh)
bpy.context.collection.objects.link(ribs_obj)

bpy.ops.object.select_all(action='DESELECT')
ribs_obj.select_set(True)
bpy.context.view_layer.objects.active = ribs_obj
bpy.ops.object.convert(target='CURVE')

ribs_curve = ribs_obj.data
ribs_curve.bevel_depth = 0.0065  # Thicker primary structural branches
ribs_curve.bevel_resolution = 3

bpy.ops.object.convert(target='MESH')


# ==========================================
# 4. JOIN AND VOXEL REMESH INTO CONTINUOUS ORGANIC MESH
# ==========================================

bpy.ops.object.select_all(action='DESELECT')
holdfast_obj.select_set(True)
lattice_obj.select_set(True)
ribs_obj.select_set(True)

bpy.context.view_layer.objects.active = holdfast_obj
bpy.ops.object.join()

final_sea_fan = holdfast_obj
final_sea_fan.name = "Sea_Fan_Coral"

# Apply Voxel Remesh to weld all intersections into a single organic structure
remesh_mod = final_sea_fan.modifiers.new(name="VoxelRemesh", type='REMESH')
remesh_mod.mode = 'VOXEL'
remesh_mod.voxel_size = 0.0058  # Detailed lattice resolution
remesh_mod.adaptivity = 0.0
remesh_mod.use_smooth_shade = True

bpy.ops.object.modifier_apply(modifier="VoxelRemesh")

# Apply Smooth Modifier to soften voxel edges and enhance organic feel
smooth_mod = final_sea_fan.modifiers.new(name="Smooth", type='SMOOTH')
smooth_mod.factor = 0.6
smooth_mod.iterations = 2

bpy.ops.object.modifier_apply(modifier="Smooth")

# Ensure object is seated nicely at the origin
final_sea_fan.location = (0, 0, 0)
bpy.ops.object.select_all(action='DESELECT')
final_sea_fan.select_set(True)
bpy.context.view_layer.objects.active = final_sea_fan
