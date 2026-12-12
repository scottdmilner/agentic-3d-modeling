import bpy
import bmesh
import math
import random
from mathutils import Vector
from mathutils.noise import noise, seed_set

# Set seeds for consistent procedural generation
seed_set(101)
random.seed(101)

# Clear existing objects in the scene
for obj in list(bpy.data.objects):
    bpy.data.objects.remove(obj, do_unlink=True)

# ---------------------------------------------------------
# NOISE HELPER FUNCTIONS
# ---------------------------------------------------------
def fbm(p, octaves=4, lacunarity=2.0, gain=0.5):
    """Fractional Brownian Motion noise."""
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

def ridge_noise(p, octaves=3):
    """Ridged noise for sharp erosion cracks and cliff fractures."""
    val = 0.0
    amp = 1.0
    total_amp = 0.0
    p_curr = p.copy()
    for _ in range(octaves):
        n = 1.0 - abs((noise(p_curr) - 0.5) * 2.0)
        val += n * n * amp
        total_amp += amp
        amp *= 0.5
        p_curr = p_curr * 2.0
    return val / total_amp if total_amp > 0 else 0.0

# ---------------------------------------------------------
# 1. CREATE FACETED BLOCKY BASE GEOMETRY
# ---------------------------------------------------------
bm = bmesh.new()

# Start with a cube and scale asymmetrically (broad low-profile boulder base)
bmesh.ops.create_cube(bm, size=1.0)

for v in bm.verts:
    p = v.co
    # Variable height and width to break pancake symmetry
    height_factor = 0.45 + (p.x + 0.5) * 0.25
    width_factor = 1.25 + (p.y + 0.5) * 0.35
    v.co = Vector((p.x * 2.4 * width_factor, p.y * 1.7, p.z * height_factor))

bm.normal_update()

# Slice the mesh with random angled planes to create sharp, blocky, rocky cliff facets
cuts = [
    # Top flat/sloped table cuts
    (Vector((0, 0, 0.42)), Vector((0.15, 0.1, 0.95))),
    (Vector((0, 0, 0.52)), Vector((-0.25, -0.1, 0.9))),
    # Cliff face side cuts (steep rock walls)
    (Vector((1.6, 0.4, 0)), Vector((0.9, 0.25, -0.1))),
    (Vector((-1.6, -0.3, 0)), Vector((-0.85, -0.35, 0.15))),
    (Vector((0.3, 1.3, 0)), Vector((0.1, 0.95, -0.15))),
    (Vector((-0.2, -1.2, 0)), Vector((-0.15, -0.9, 0.1))),
    (Vector((1.1, -1.1, 0)), Vector((0.75, -0.65, 0.1))),
    (Vector((-1.3, 0.9, 0)), Vector((-0.7, 0.7, -0.1))),
    # Undercut base slices
    (Vector((0, 0, -0.32)), Vector((0.05, 0.05, -0.98))),
    (Vector((0.9, 0, -0.28)), Vector((0.75, 0.2, -0.55))),
    (Vector((-0.9, 0, -0.28)), Vector((-0.7, -0.25, -0.6))),
]

# Add randomized angled slicing planes for natural rock irregularity
for _ in range(14):
    ang = random.uniform(0, 2 * math.pi)
    tilt = random.uniform(-0.4, 0.7)
    dist = random.uniform(0.85, 1.3)
    p_co = Vector((math.cos(ang) * dist * 1.4, math.sin(ang) * dist * 1.0, tilt * 0.35))
    p_no = p_co.normalized()
    cuts.append((p_co, p_no))

for p_co, p_no in cuts:
    bmesh.ops.bisect_plane(
        bm,
        geom=bm.verts[:] + bm.edges[:] + bm.faces[:],
        plane_co=p_co,
        plane_no=p_no,
        clear_outer=True,
        clear_inner=False
    )

# Cap any open boundary edges from bisects
boundary_edges = [e for e in bm.edges if e.is_boundary]
if boundary_edges:
    bmesh.ops.holes_fill(bm, edges=boundary_edges)

# ---------------------------------------------------------
# 2. SUBDIVIDE & APPLY MEDIUM-SCALE ROCK DEFORMATION
# ---------------------------------------------------------
# First subdivision pass to enable surface warping
bmesh.ops.subdivide_edges(bm, edges=bm.edges[:], cuts=4, use_grid_fill=True)
bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
bm.normal_update()

for v in bm.verts:
    p = v.co.copy()
    n = v.normal.copy()
    
    # Large scale rock body distortion
    macro = (fbm(p * 0.55, octaves=3) - 0.5) * 0.38
    
    # Horizontal sedimentary strata steps (terracing)
    z_scaled = p.z * 5.5 + fbm(p * 1.1, octaves=2) * 0.55
    strata_frac = z_scaled - math.floor(z_scaled)
    step_shape = math.pow(strata_frac, 0.35) if strata_frac > 0 else 0
    strata_disp = (step_shape - 0.5) * 0.095
    
    # Ridge fractures on vertical cliff faces
    is_vertical = 1.0 - abs(n.z)
    cracks = ridge_noise(p * 1.7, octaves=3) * 0.085 * is_vertical
    
    v.co = p + n * (macro + strata_disp + cracks)

bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
bm.normal_update()

# ---------------------------------------------------------
# 3. HIGH-DENSITY SUBDIVISION & MICRO-GEOMETRY DISPLACEMENT
# ---------------------------------------------------------
# Second subdivision pass to create dense mesh (~60k-80k verts) for micro-pitting
bmesh.ops.subdivide_edges(bm, edges=bm.edges[:], cuts=3, use_grid_fill=True)
bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
bm.normal_update()

for v in bm.verts:
    p = v.co.copy()
    n = v.normal.copy()
    
    # Weathered honeycomb erosion pitting detail
    pit_raw = noise(p * 11.5)
    pitting = 0.0
    if pit_raw > 0.50:
        pitting = -math.pow((pit_raw - 0.50) * 2.4, 1.8) * 0.085
        
    # Secondary medium surface erosion roughness
    rough = (fbm(p * 7.5, octaves=3) - 0.5) * 0.035
    
    # Granular sandstone surface grit
    grain = (noise(p * 36.0) - 0.5) * 0.022
    
    # Gentle top surface erosion wash
    top_wash = 0.0
    if n.z > 0.35:
        top_wash = (fbm(p * 3.8, octaves=2) - 0.5) * 0.025
        
    disp = pitting + rough + grain + top_wash
    v.co = p + n * disp

bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
bm.normal_update()

# ---------------------------------------------------------
# 4. CENTER & CONVERT TO SCENE OBJECT
# ---------------------------------------------------------
# Center bounding box precisely at origin (0, 0, 0)
min_co = Vector((min(v.co.x for v in bm.verts), min(v.co.y for v in bm.verts), min(v.co.z for v in bm.verts)))
max_co = Vector((max(v.co.x for v in bm.verts), max(v.co.y for v in bm.verts), max(v.co.z for v in bm.verts)))
center = (min_co + max_co) * 0.5

for v in bm.verts:
    v.co -= center

bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
bm.normal_update()

mesh = bpy.data.meshes.new("SandstoneBoulderMesh")
bm.to_mesh(mesh)
bm.free()

# Set smooth face shading to display granular micro-geometry cleanly
for poly in mesh.polygons:
    poly.use_smooth = True

boulder_obj = bpy.data.objects.new("SandstoneBoulder", mesh)

# Link explicitly to current scene collection
bpy.context.scene.collection.objects.link(boulder_obj)

# Set active and selected
bpy.context.view_layer.objects.active = boulder_obj
boulder_obj.select_set(True)

mesh.update()