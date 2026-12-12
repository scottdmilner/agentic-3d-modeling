import bpy
import bmesh
import mathutils
import math
import random

# Clear existing objects in the scene
if bpy.context.object:
    bpy.ops.object.mode_set(mode='OBJECT')
bpy.ops.object.select_all(action='SELECT')
bpy.ops.object.delete()

# Set seed for deterministic procedural generation
random.seed(42)

# 1. Create base icosphere for the dome
bpy.ops.mesh.primitive_icosphere_add(subdivisions=6, radius=1.0, location=(0, 0, 0))
obj = bpy.context.active_object
obj.name = "Honeycomb_Coral"
mesh = obj.data

# 2. Modify base shape: truncate bottom to form a flattened base with a flared rim
bm = bmesh.new()
bm.from_mesh(mesh)

# Remove lower hemisphere vertices (below z = -0.01)
verts_to_delete = [v for v in bm.verts if v.co.z < -0.01]
bmesh.ops.delete(bm, geom=verts_to_delete, context='VERTS')

# Flatten bottom rim and flare outwards slightly for realistic substrate attachment
for v in bm.verts:
    if v.co.z < 0.08:
        factor = (0.08 - v.co.z) / 0.08
        v.co.z = 0.0
        v.co.x *= (1.0 + factor * 0.18)
        v.co.y *= (1.0 + factor * 0.18)

# Close bottom opening with a flat face
boundary_edges = [e for e in bm.edges if e.is_boundary]
if boundary_edges:
    bmesh.ops.edgenet_prepare(bm, edges=boundary_edges)
    bmesh.ops.contextual_create(bm, geom=boundary_edges)

bm.to_mesh(mesh)
bm.free()

# Apply non-uniform scaling to give an organic, substantial dome form
obj.scale = (1.55, 1.45, 1.05)
bpy.ops.object.transform_apply(scale=True)

# 3. Apply macro organic shape variations (uneven surface mounds)
bm = bmesh.new()
bm.from_mesh(mesh)
bm.verts.ensure_lookup_table()

for v in bm.verts:
    if v.co.z > 0.02:
        macro_n = mathutils.noise.noise(v.co * 1.1) * 0.14
        v.co += v.normal * macro_n

# 4. Generate seed points for corallite cell distribution across the dome
seed_points = []
num_cells = 320
golden_ratio = (1 + math.sqrt(5)) / 2

for i in range(num_cells):
    theta = 2 * math.pi * i / golden_ratio
    z_frac = (i + 0.5) / num_cells
    z = 1.0 - z_frac * 0.94
    if z < 0.04:
        continue
    r = math.sqrt(max(0.0, 1.0 - z * z))
    
    x = r * math.cos(theta) * 1.55
    y = r * math.sin(theta) * 1.45
    z_val = z * 1.05
    
    # Add random jitter for natural irregular cell sizes
    jx = (random.random() - 0.5) * 0.14
    jy = (random.random() - 0.5) * 0.14
    jz = (random.random() - 0.5) * 0.07
    
    seed_points.append(mathutils.Vector((x + jx, y + jy, z_val + jz)))

# Build Spatial KDTree for fast distance queries
kd = mathutils.kdtree.KDTree(len(seed_points))
for i, p in enumerate(seed_points):
    kd.insert(p, i)
kd.balance()

# 5. Sculpt pitted honeycomb corallites, septa ribs, columella polyp bumps & porous texture
for v in bm.verts:
    if v.co.z < 0.015:
        continue  # Keep flattened bottom flush with ground
        
    pos = v.co
    norm = v.normal.normalized()
    
    # Find 2 nearest cell seeds
    near = kd.find_n(pos, 2)
    if len(near) < 2:
        continue
        
    pos1, idx1, dist1 = near[0]
    pos2, idx2, dist2 = near[1]
    
    wall_metric = dist2 - dist1  # Close to 0 along cell boundaries
    center_metric = dist1        # Distance from cell center
    
    # Raised cell wall boundaries
    wall_factor = math.exp(-wall_metric / 0.026)
    wall_disp = wall_factor * 0.048
    
    # Sunken cell pits (corallite cups)
    pit_factor = 1.0 - math.tanh(center_metric / 0.068)
    pit_disp = -pit_factor * 0.052
    
    # Radiating internal septa (ribs inside pits)
    rel = pos - pos1
    ref = mathutils.Vector((0, 0, 1)) if abs(norm.z) < 0.85 else mathutils.Vector((1, 0, 0))
    t1 = norm.cross(ref).normalized()
    t2 = norm.cross(t1).normalized()
    polar_angle = math.atan2(rel.dot(t2), rel.dot(t1))
    
    septa_count = 14
    septa_wave = (math.sin(septa_count * polar_angle) * 0.5 + 0.5) ** 2.5
    septa_mask = math.exp(-((center_metric - 0.052) ** 2) / 0.0009)
    septa_disp = septa_wave * septa_mask * 0.018
    
    # Central polyp cluster / columella bump in bottom of pits
    columella_mask = math.exp(-(center_metric ** 2) / 0.00038)
    columella_noise = mathutils.noise.noise(pos * 48.0) * 0.5 + 0.5
    columella_disp = columella_mask * columella_noise * 0.02
    
    # Micro-sponge porous surface texture
    sponge_noise_coarse = mathutils.noise.noise(pos * 28.0) * 0.009
    sponge_noise_fine = mathutils.noise.noise(pos * 75.0) * 0.004
    
    # Smooth fade out near the flat base
    height_fade = min(1.0, v.co.z / 0.14)
    
    total_disp = (wall_disp + pit_disp + septa_disp + columella_disp + sponge_noise_coarse + sponge_noise_fine) * height_fade
    
    v.co += norm * total_disp

# Recalculate mesh normals
bm.normal_update()
bm.to_mesh(mesh)
bm.free()

# Set smooth shading
mesh.polygons.foreach_set("use_smooth", [True] * len(mesh.polygons))
mesh.update()

# Add Subdivision Surface modifier for ultra-smooth organic rendering
subsurf = obj.modifiers.new(name="Subsurf", type='SUBSURF')
subsurf.levels = 1
subsurf.render_levels = 2
subsurf.quality = 3