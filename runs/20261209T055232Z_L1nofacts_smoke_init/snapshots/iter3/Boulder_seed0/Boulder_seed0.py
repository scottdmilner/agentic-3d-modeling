import bpy
import bmesh
import math
import random
from mathutils import Vector
from mathutils.noise import noise

# ---------------------------------------------------------
# CLEAR SCENE OBJECTS & DATA
# ---------------------------------------------------------
for obj in list(bpy.data.objects):
    bpy.data.objects.remove(obj, do_unlink=True)
for mesh in list(bpy.data.meshes):
    bpy.data.meshes.remove(mesh)
for mat in list(bpy.data.materials):
    bpy.data.materials.remove(mat)

# Seed for reproducible procedural rock formation
random.seed(101)

# ---------------------------------------------------------
# NOISE & CELLULAR UTILITY FUNCTIONS
# ---------------------------------------------------------
def snoise(p):
    """Wrapper for standard 3D Perlin noise."""
    return noise(p)

def fbm(p, octaves=4, lacunarity=2.0, gain=0.5):
    """Fractional Brownian Motion for organic fractal terrain."""
    val = 0.0
    amp = 1.0
    tot = 0.0
    cp = p.copy()
    for _ in range(octaves):
        val += snoise(cp) * amp
        tot += amp
        amp *= gain
        cp = cp * lacunarity
    return val / tot if tot > 0 else 0.0

def cell_noise_3d(p):
    """3D Cellular / Voronoi noise returning distance to 1st and 2nd nearest seeds."""
    xi = math.floor(p.x)
    yi = math.floor(p.y)
    zi = math.floor(p.z)
    
    min_d1 = 1e9
    min_d2 = 1e9
    
    for dx in (-1, 0, 1):
        for dy in (-1, 0, 1):
            for dz in (-1, 0, 1):
                cx, cy, cz = xi + dx, yi + dy, zi + dz
                # Hash function for pseudo-random seed point inside cell
                h1 = math.sin(cx * 12.9898 + cy * 78.233 + cz * 37.719) * 43758.5453
                hx = h1 - math.floor(h1)
                h2 = math.sin(cx * 39.346 + cy * 11.135 + cz * 83.156) * 43758.5453
                hy = h2 - math.floor(h2)
                h3 = math.sin(cx * 73.156 + cy * 52.123 + cz * 29.156) * 43758.5453
                hz = h3 - math.floor(h3)
                
                seed = Vector((cx + hx * 0.8 + 0.1, cy + hy * 0.8 + 0.1, cz + hz * 0.8 + 0.1))
                dist = (p - seed).length
                if dist < min_d1:
                    min_d2 = min_d1
                    min_d1 = dist
                elif dist < min_d2:
                    min_d2 = dist
                    
    return min_d1, min_d2

# ---------------------------------------------------------
# 1. CREATE GEOMETRY IN BMESH
# ---------------------------------------------------------
bm = bmesh.new()

# Create base block
bmesh.ops.create_cube(bm, size=2.0)

# Subdivide initial block so plane clipping cuts create crisp multi-faceted polyhedra
bmesh.ops.subdivide_edges(bm, edges=bm.edges, cuts=3)

# Initial broad scaling (low-profile wide sandstone mesa block)
for v in bm.verts:
    v.co.x *= 1.35
    v.co.y *= 1.00
    v.co.z *= 0.45

bm.normal_update()

# --- STEP 1: Planar Clipping Cuts (Geological Faceting & Cliff Ledges) ---
planes = []

# Top flat mesa cut with slight tilt
planes.append((Vector((0.0, 0.0, 0.36)), Vector((0.06, -0.04, 0.98)).normalized()))

# Asymmetrical side cliff faces (cutting around perimeter to eliminate roundness)
num_side_cuts = 18
for i in range(num_side_cuts):
    angle = (i / num_side_cuts) * 2.0 * math.pi + random.uniform(-0.12, 0.12)
    dist_x = 1.25 * math.cos(angle) + random.uniform(-0.12, 0.12)
    dist_y = 0.92 * math.sin(angle) + random.uniform(-0.12, 0.12)
    
    p_co = Vector((dist_x, dist_y, random.uniform(-0.1, 0.1)))
    p_no = Vector((math.cos(angle), math.sin(angle), random.uniform(-0.30, 0.30))).normalized()
    planes.append((p_co, p_no))

# Angled rock shelf ledges (step cuts across upper sections)
for _ in range(6):
    rx = random.uniform(-0.9, 0.9)
    ry = random.uniform(-0.7, 0.7)
    rz = random.uniform(0.05, 0.28)
    p_co = Vector((rx, ry, rz))
    p_no = Vector((random.uniform(-0.6, 0.6), random.uniform(-0.6, 0.6), random.uniform(0.6, 1.0))).normalized()
    planes.append((p_co, p_no))

# Grounding bottom cuts
for _ in range(6):
    angle = random.uniform(0, 2 * math.pi)
    p_co = Vector((1.1 * math.cos(angle), 0.8 * math.sin(angle), -0.32))
    p_no = Vector((math.cos(angle), math.sin(angle), -0.65)).normalized()
    planes.append((p_co, p_no))

# Project vertices outside clipping planes onto plane surfaces (creates sharp planar facets)
for p_co, p_no in planes:
    for v in bm.verts:
        d = (v.co - p_co).dot(p_no)
        if d > 0:
            v.co -= p_no * d

# --- STEP 2: Macro Warping & High-Density Subdivision ---
for v in bm.verts:
    p = v.co.copy()
    warp_x = (fbm(p * 0.9 + Vector((1.1, 2.2, 3.3)), octaves=3) - 0.5) * 0.25
    warp_y = (fbm(p * 0.9 + Vector((4.4, 5.5, 6.6)), octaves=3) - 0.5) * 0.22
    warp_z = (fbm(p * 0.9 + Vector((7.7, 8.8, 9.9)), octaves=3) - 0.5) * 0.12
    v.co += Vector((warp_x, warp_y, warp_z))

# Subdivide geometry to generate fine resolution for displacement details
bmesh.ops.subdivide_edges(bm, edges=bm.edges, cuts=3)
bm.normal_update()

# --- STEP 3: Multi-Scale Geological Surface Displacement ---
for v in bm.verts:
    p = v.co.copy()
    norm = v.normal.copy()
    if norm.length < 1e-5:
        norm = Vector((0.0, 0.0, 1.0))
    else:
        norm.normalize()
    
    # 1. Voronoi cell facets & sharp fracture lines
    v_scale = p * 1.6 + Vector((fbm(p * 0.8), fbm(p * 0.8 + Vector((3, 3, 3))), fbm(p * 0.8 + Vector((6, 6, 6))))) * 0.35
    d1, d2 = cell_noise_3d(v_scale)
    edge_dist = d2 - d1
    voronoi_disp = (0.07 - min(0.07, edge_dist)) * 0.22 - (d1 * 0.035)
    
    # 2. Terraced sandstone strata ledges (broken up spatially, non-uniform)
    horiz_factor = max(0.0, 1.0 - abs(norm.z) * 1.2)
    if horiz_factor > 0.05:
        z_warped = p.z * 5.5 + (fbm(p * 1.4, octaves=2) - 0.5) * 0.7
        step_idx = math.floor(z_warped)
        frac = z_warped - step_idx
        ledge = math.pow(frac, 3.5) * 0.038
        strata_mask = max(0.0, fbm(p * 2.2 + Vector((12, 5, 1)), octaves=2) - 0.25) * 1.8
        strata_disp = ledge * horiz_factor * min(1.0, strata_mask)
    else:
        strata_disp = 0.0
        
    # 3. Weathered wind/water erosion pitting (sharp negative cavities)
    pit_sample = fbm(p * 8.5 + Vector((2.1, 4.3, 1.5)), octaves=3)
    if pit_sample > 0.51:
        pitting = -pow((pit_sample - 0.51) * 2.2, 2) * 0.065
    else:
        pitting = 0.0
        
    # 4. Granular sandstone grit & micro roughness
    grit = (snoise(p * 26.0) - 0.5) * 0.015 + (snoise(p * 52.0) - 0.5) * 0.007
    
    # Total normal displacement
    total_disp = voronoi_disp + strata_disp + pitting + grit
    v.co = p + norm * total_disp

bm.normal_update()

# --- STEP 4: Center & Scale Bounding Box ---
min_x = min(v.co.x for v in bm.verts)
max_x = max(v.co.x for v in bm.verts)
min_y = min(v.co.y for v in bm.verts)
max_y = max(v.co.y for v in bm.verts)
min_z = min(v.co.z for v in bm.verts)
max_z = max(v.co.z for v in bm.verts)

center = Vector(((min_x + max_x) * 0.5, (min_y + max_y) * 0.5, (min_z + max_z) * 0.5))
for v in bm.verts:
    v.co -= center

max_dim = max(max_x - min_x, max_y - min_y, max_z - min_z)
if max_dim > 0:
    target_scale = 2.4 / max_dim
    for v in bm.verts:
        v.co *= target_scale

# Smooth shading across faces
for f in bm.faces:
    f.smooth = True

# ---------------------------------------------------------
# 2. CONVERT BMESH TO SCENE OBJECT
# ---------------------------------------------------------
mesh = bpy.data.meshes.new("SandstoneBoulderMesh")
bm.to_mesh(mesh)
bm.free()

boulder_obj = bpy.data.objects.new("SandstoneBoulder", mesh)
bpy.context.collection.objects.link(boulder_obj)

# Set active and selected object
bpy.context.view_layer.objects.active = boulder_obj
boulder_obj.select_set(True)

mesh.update()
