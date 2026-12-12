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

# Create base high-resolution icosphere dome for sharp cellular pitting
bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=6, radius=1.0, location=(0, 0, 0))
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

# Fill bottom boundary loop to close mesh cleanly
boundary_edges = [e for e in bm.edges if e.is_boundary]
if boundary_edges:
    res = bmesh.ops.contextual_create(bm, geom=boundary_edges)
    faces_created = [f for f in res.get('faces', []) if isinstance(f, bmesh.types.BMFace)]
    if faces_created:
        bmesh.ops.poke(bm, faces=faces_created)

# Apply dome scaling to vertices directly
scale_factor = mathutils.Vector((1.5, 1.4, 1.1))
for v in bm.verts:
    v.co.x *= scale_factor.x
    v.co.y *= scale_factor.y
    v.co.z *= scale_factor.z

# Update normals before Voronoi calculations
bm.normal_update()

# Generate distributed Voronoi seed points for honeycomb corallite cells
num_cells = 320
golden_ratio = (1.0 + math.sqrt(5.0)) / 2.0
seed_points = []

for i in range(num_cells):
    theta = 2.0 * math.pi * i / golden_ratio
    z_frac = (i + 0.5) / num_cells
    z = 1.0 - z_frac * 0.96
    if z < 0.02:
        continue
    r = math.sqrt(max(0.0, 1.0 - z * z))
    
    x = r * math.cos(theta) * scale_factor.x
    y = r * math.sin(theta) * scale_factor.y
    z_val = z * scale_factor.z
    
    # Irregular organic jittering for varying cell sizes
    jx = (random.random() - 0.5) * 0.09
    jy = (random.random() - 0.5) * 0.09
    jz = (random.random() - 0.5) * 0.05
    
    seed_points.append(mathutils.Vector((x + jx, y + jy, z_val + jz)))

# Build spatial KDTree for fast cell distance queries
kd = mathutils.kdtree.KDTree(len(seed_points))
for i, p in enumerate(seed_points):
    kd.insert(p, i)
kd.balance()

# Sculpt cellular honeycomb pits, sharp corallite walls, internal septa, and polyp bumps
cell_radius = 0.12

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
    
    # Cell boundary metric (distance to Voronoi edge)
    wall_metric = dist2 - dist1
    # Raised sharp corallite wall ridges along cell perimeters
    wall_disp = math.exp(-((wall_metric / 0.028) ** 2)) * 0.075
    
    # Deep sunken pitted cell cup
    pit_factor = max(0.0, 1.0 - (dist1 / cell_radius))
    pit_disp = -math.pow(pit_factor, 1.3) * 0.11
    
    # Internal radiating septa ribs inside each cell cup
    rel = pos - pos1
    ang = math.atan2(rel.y, rel.x)
    septa_wave = math.sin(10.0 * ang) * 0.5 + 0.5
    septa_disp = septa_wave * pit_factor * (1.0 - pit_factor) * 4.0 * 0.018
    
    # Central polyp columella bump inside pit floor
    columella_disp = math.exp(-((dist1 / 0.025) ** 2)) * 0.032
    
    # Porous sponge-like surface micro-texture
    n_coarse = (mathutils.noise.noise(pos * 16.0) - 0.5) * 0.025
    n_fine = (mathutils.noise.noise(pos * 48.0) - 0.5) * 0.010
    
    # Smooth blending towards flat base
    height_fade = min(1.0, max(0.0, pos.z / 0.15))
    
    total_disp = (wall_disp + pit_disp + septa_disp + columella_disp + n_coarse + n_fine) * height_fade
    v.co += norm * total_disp

# Write updated geometry back to mesh
bm.normal_update()
bm.to_mesh(mesh)
bm.free()

# Set smooth shading on polygons
for poly in mesh.polygons:
    poly.use_smooth = True

mesh.update()

# Add Subdivision Surface modifier to complete organic render quality
subsurf = obj.modifiers.new(name="Subsurf", type='SUBSURF')
subsurf.levels = 1
subsurf.render_levels = 2
subsurf.quality = 3