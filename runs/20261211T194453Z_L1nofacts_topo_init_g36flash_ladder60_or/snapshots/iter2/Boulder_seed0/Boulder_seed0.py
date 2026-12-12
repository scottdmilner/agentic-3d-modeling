import bpy
import bmesh
import math
from mathutils import Vector
from mathutils.noise import noise

# Clear existing objects in the scene
for obj in list(bpy.data.objects):
    bpy.data.objects.remove(obj, do_unlink=True)

def fbm(p, octaves=4, lacunarity=2.0, gain=0.5):
    """Fractional Brownian Motion noise generator."""
    val = 0.0
    amp = 1.0
    total_amp = 0.0
    p_curr = p.copy()
    for _ in range(octaves):
        val += noise(p_curr) * amp
        total_amp += amp
        amp *= gain
        p_curr = p_curr * lacunarity
    return val / total_amp if total_amp > 0 else 0.0

def cell_noise(p, scale=0.65):
    """3D Voronoi cellular noise for generating angular blocky rock facets."""
    sp = p * scale
    ix = math.floor(sp.x)
    iy = math.floor(sp.y)
    iz = math.floor(sp.z)
    
    min_d1 = 10.0
    min_d2 = 10.0
    
    for dx in (-1, 0, 1):
        for dy in (-1, 0, 1):
            for dz in (-1, 0, 1):
                cx, cy, cz = ix + dx, iy + dy, iz + dz
                # Deterministic pseudo-random feature point per 3D cell
                h1 = math.sin(cx * 12.9898 + cy * 78.233 + cz * 37.719) * 43758.5453
                h2 = math.sin(cx * 93.9898 + cy * 67.345 + cz * 51.219) * 24634.6345
                h3 = math.sin(cx * 43.1234 + cy * 12.567 + cz * 89.123) * 56789.1234
                rx = cx + (h1 - math.floor(h1))
                ry = cy + (h2 - math.floor(h2))
                rz = cz + (h3 - math.floor(h3))
                
                dist = (Vector((rx, ry, rz)) - sp).length
                if dist < min_d1:
                    min_d2 = min_d1
                    min_d1 = dist
                elif dist < min_d2:
                    min_d2 = dist
                    
    return min_d1, min_d2 - min_d1

# ---------------------------------------------------------
# 1. CREATE BASE QUAD TOPOLOGY FROM SUBDIVIDED CUBE
# ---------------------------------------------------------
bm = bmesh.new()

# Start with a cube to guarantee 100% clean quad topology (no triangle poles)
bmesh.ops.create_cube(bm, size=2.0)
bmesh.ops.subdivide_edges(bm, edges=bm.edges, cuts=22, use_grid_fill=True)
bm.normal_update()

# Pass 1: Base proportions & rounded block mass
for v in bm.verts:
    p = v.co.copy()
    norm_p = p.normalized()
    
    # Blend cube into rounded squircle block
    p = p * 0.35 + norm_p * 0.65
    
    # Scale base proportions (wide low-profile silhouette with substantial vertical mass)
    p.x *= 2.2
    p.y *= 1.6
    p.z *= 1.15
    
    v.co = p

bm.normal_update()

# Pass 2: Domain warping & macro asymmetrical deformation
for v in bm.verts:
    p = v.co.copy()
    
    # Domain warping for organic asymmetry
    warp = Vector((
        fbm(p * 0.4 + Vector((1.2, 3.4, 5.6)), octaves=3),
        fbm(p * 0.4 + Vector((7.8, 9.0, 1.2)), octaves=3),
        fbm(p * 0.4 + Vector((3.4, 5.6, 7.8)), octaves=3)
    )) - Vector((0.5, 0.5, 0.5))
    
    p += warp * 0.65
    
    # Irregular mass shifts to break manufactured symmetry
    p.x += math.sin(p.y * 0.8) * 0.25
    p.y += math.cos(p.x * 0.7) * 0.20
    
    # Smooth broad top flattening without sharp edge rings
    if p.z > 0.4:
        top_factor = min(1.0, (p.z - 0.4) / 0.8)
        p.z -= top_factor * 0.22
        
    v.co = p

bm.normal_update()

# Pass 3: Rocky Voronoi facets, sedimentary strata, pitting, and granular erosion
for v in bm.verts:
    p = v.co.copy()
    n = v.normal.copy()
    
    # Angular Voronoi rock facets across top and sides
    d1, d_edge = cell_noise(p, scale=0.65)
    facet = (d1 - 0.5) * 0.35 + (1.0 - d_edge) * 0.08
    
    # Weathered horizontal sedimentary strata steps
    z_strata = p.z * 4.5 + fbm(p * 0.6, octaves=3) * 1.2
    strata = math.tanh(math.sin(z_strata * math.pi) * 2.5) * 0.07
    
    # Macro noise undulations for uneven rocky surface
    macro_undulation = (fbm(p * 0.5, octaves=3) - 0.5) * 0.30
    
    # Deep erosion pitting (sandstone pitting detail)
    pit_sample = noise(p * 6.5)
    pitting = -((max(0.0, pit_sample - 0.42) * 2.2) ** 2) * 0.16
    
    # Fine granular sandstone surface texture
    grain = (fbm(p * 16.0, octaves=2) - 0.5) * 0.03
    
    # Seamless continuous displacement along vertex normal
    total_disp = facet + strata + macro_undulation + pitting + grain
    v.co = p + n * total_disp

# Recalculate normals and center geometry at world origin
bm.normal_update()

min_x = min(v.co.x for v in bm.verts)
max_x = max(v.co.x for v in bm.verts)
min_y = min(v.co.y for v in bm.verts)
max_y = max(v.co.y for v in bm.verts)
min_z = min(v.co.z for v in bm.verts)
max_z = max(v.co.z for v in bm.verts)

center = Vector(((min_x + max_x) * 0.5, (min_y + max_y) * 0.5, (min_z + max_z) * 0.5))
for v in bm.verts:
    v.co -= center

# Ensure smooth face shading across quad mesh
for f in bm.faces:
    f.smooth = True

bm.normal_update()

# ---------------------------------------------------------
# 2. CONVERT BMESH TO OBJECT & ADD SUBDIVISION MODIFIER
# ---------------------------------------------------------
mesh = bpy.data.meshes.new("SandstoneBoulderMesh")
bm.to_mesh(mesh)
bm.free()

boulder_obj = bpy.data.objects.new("SandstoneBoulder", mesh)

# Link object to scene collection
bpy.context.scene.collection.objects.link(boulder_obj)

# Set active object and selection
boulder_obj.select_set(True)
bpy.context.view_layer.objects.active = boulder_obj

# Add Subdivision Surface modifier for refined quad surface evaluation
subsurf = boulder_obj.modifiers.new(name="Subdivision", type='SUBSURF')
subsurf.levels = 1
subsurf.render_levels = 2

mesh.update()