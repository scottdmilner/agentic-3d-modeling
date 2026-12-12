import bpy
import bmesh
import mathutils
import math
import random

# Clear existing objects in scene
if bpy.context.object and bpy.context.object.mode != 'OBJECT':
    bpy.ops.object.mode_set(mode='OBJECT')
bpy.ops.object.select_all(action='SELECT')
bpy.ops.object.delete()

# Set seed for deterministic organic generation
random.seed(42)

# Create base icosphere dome with moderate vertex count for fast procedural displacement
bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=5, radius=1.0, location=(0, 0, 0))
obj = bpy.context.active_object
obj.name = "Honeycomb_Coral"
mesh = obj.data

# Edit mesh using bmesh
bm = bmesh.new()
bm.from_mesh(mesh)

# Flatten bottom: delete vertices below z = 0
verts_to_delete = [v for v in bm.verts if v.co.z < 0.0]
bmesh.ops.delete(bm, geom=verts_to_delete, context='VERTS')

# Align bottom boundary vertices precisely to ground z = 0
for v in bm.verts:
    if v.co.z < 0.03:
        v.co.z = 0.0

# Fill bottom boundary loop to close mesh
boundary_edges = [e for e in bm.edges if e.is_boundary]
if boundary_edges:
    bmesh.ops.edgenet_prepare(bm, edges=boundary_edges)
    bmesh.ops.contextual_create(bm, geom=boundary_edges)

# Apply dome scaling to vertices directly
scale_factor = mathutils.Vector((1.5, 1.4, 1.1))
for v in bm.verts:
    v.co.x *= scale_factor.x
    v.co.y *= scale_factor.y
    v.co.z *= scale_factor.z

# Update normals after deformation
bm.normal_update()

# Generate distributed Voronoi seed points for cell pits on the dome surface
num_cells = 220
golden_ratio = (1.0 + math.sqrt(5.0)) / 2.0
seed_points = []

for i in range(num_cells):
    theta = 2.0 * math.pi * i / golden_ratio
    z_frac = (i + 0.5) / num_cells
    z = 1.0 - z_frac * 0.94
    if z < 0.02:
        continue
    r = math.sqrt(max(0.0, 1.0 - z * z))
    
    x = r * math.cos(theta) * scale_factor.x
    y = r * math.sin(theta) * scale_factor.y
    z_val = z * scale_factor.z
    
    # Organic jittering for irregular cell sizes
    jx = (random.random() - 0.5) * 0.08
    jy = (random.random() - 0.5) * 0.08
    jz = (random.random() - 0.5) * 0.04
    
    seed_points.append(mathutils.Vector((x + jx, y + jy, z_val + jz)))

# Build spatial KDTree for fast distance evaluation
kd = mathutils.kdtree.KDTree(len(seed_points))
for i, p in enumerate(seed_points):
    kd.insert(p, i)
kd.balance()

# Sculpt cellular honeycomb pits, sharp wall ridges, septa ribs, and columella bumps
cell_radius = 0.13

for v in bm.verts:
    if v.co.z <= 0.001:
        v.co.z = 0.0
        continue
        
    pos = v.co
    norm = v.normal.normalized() if v.normal.length > 1e-4 else mathutils.Vector((0, 0, 1))
    
    near = kd.find_n(pos, 2)
    if len(near) < 2:
        continue
        
    pos1, idx1, dist1 = near[0]
    pos2, idx2, dist2 = near[1]
    
    # Voronoi cell boundary distance
    wall_metric = dist2 - dist1
    wall_disp = math.exp(-wall_metric / 0.035) * 0.048
    
    # Sunken cell pit cup
    pit_factor = max(0.0, 1.0 - (dist1 / cell_radius))
    pit_disp = -math.pow(pit_factor, 1.6) * 0.068
    
    # Internal radiating septa ribs inside each pit
    rel = pos - pos1
    angle = math.atan2(rel.y, rel.x)
    septa_wave = math.sin(10.0 * angle) * 0.5 + 0.5
    septa_disp = septa_wave * pit_factor * 0.014
    
    # Central polyp columella bump inside pit cup
    columella_disp = math.exp(-((dist1 / 0.035) ** 2)) * 0.026
    
    # Fine porous sponge-like micro-structure
    noise_coarse = mathutils.noise.noise(pos * 12.0) * 0.018
    noise_fine = mathutils.noise.noise(pos * 48.0) * 0.006
    
    # Smooth blending to flat base at ground level
    height_fade = min(1.0, max(0.0, pos.z / 0.12))
    
    total_disp = (wall_disp + pit_disp + septa_disp + columella_disp + noise_coarse + noise_fine) * height_fade
    v.co += norm * total_disp

# Write bmesh back to mesh
bm.normal_update()
bm.to_mesh(mesh)
bm.free()

# Set smooth shading on faces
for poly in mesh.polygons:
    poly.use_smooth = True

mesh.update()

# Add Subdivision Surface modifier for smooth render presentation
subsurf = obj.modifiers.new(name="Subsurf", type='SUBSURF')
subsurf.levels = 1
subsurf.render_levels = 2
subsurf.quality = 3