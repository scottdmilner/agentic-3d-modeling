import bpy
import bmesh
import math
from mathutils import Vector, noise

# ---------------------------------------------------------
# 1. CLEAR EXISTING SCENE
# ---------------------------------------------------------
for obj in list(bpy.data.objects):
    bpy.data.objects.remove(obj, do_unlink=True)

# ---------------------------------------------------------
# NOISE HELPER FUNCTIONS
# ---------------------------------------------------------
def fbm3d(p, octaves=4, H=0.5, lacunarity=2.1):
    """Multi-octave FBM noise using mathutils.noise."""
    val = 0.0
    amp = 1.0
    freq = 1.0
    tot = 0.0
    for i in range(octaves):
        offset = Vector((i * 13.17, i * 7.53, i * 19.41))
        sp = p * freq + offset
        n = noise.noise(sp) - 0.5
        val += n * amp
        tot += amp
        amp *= H
        freq *= lacunarity
    return val / tot if tot > 0 else 0.0

def sharp_noise(p, freq=14.0):
    """Creates sharp ridge/pit noise by taking absolute values."""
    n = noise.noise(p * freq) - 0.5
    return 1.0 - abs(n) * 2.0

# ---------------------------------------------------------
# 2. CREATE BASE MESH & BMESH
# ---------------------------------------------------------
# Subdivisions=5 gives high initial vertex count for smooth deformation
bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=5, radius=1.0, location=(0, 0, 0))
boulder_obj = bpy.context.active_object
boulder_obj.name = "SandstoneBoulder"
mesh = boulder_obj.data
mesh.name = "SandstoneBoulderMesh"

bm = bmesh.new()
bm.from_mesh(mesh)

# ---------------------------------------------------------
# 3. PASS 1: MACRO SHAPE & ASYMMETRIC BLOCKY CLIFFS
# ---------------------------------------------------------
for v in bm.verts:
    p = v.co.copy()
    
    # 1. Broad, low-profile proportion (~2.6m x 1.9m x 1.1m)
    p.x *= 1.30
    p.y *= 0.95
    p.z *= 0.50
    
    # 2. Large-scale asymmetrical warp (completely eliminates circular/macaron symmetry)
    warp_x = fbm3d(p * 0.7, octaves=3) * 0.45
    warp_y = fbm3d(p * 0.7 + Vector((5.2, 1.3, 3.7)), octaves=3) * 0.40
    warp_z = fbm3d(p * 0.7 + Vector((1.8, 8.4, 0.5)), octaves=3) * 0.20
    p.x += warp_x
    p.y += warp_y
    p.z += warp_z
    
    # 3. Broad flat-topped table profile
    if p.z > 0.05:
        top_factor = min(1.0, (p.z - 0.05) / 0.35)
        # Flatten top surface into an uneven plateau
        flat_z = 0.38 + fbm3d(Vector((p.x * 0.6, p.y * 0.6, 0.2)), octaves=2) * 0.12
        p.z = p.z * (1.0 - top_factor * 0.75) + flat_z * (top_factor * 0.75)
    
    # 4. Asymmetrical base flaring (steep cliff on one side, sloped skirt on other)
    if p.z < 0.0:
        side_bias = math.sin(math.atan2(p.y, p.x) + 0.5)
        flare = 1.0 - p.z * (0.2 + 0.25 * (side_bias + 1.0))
        p.x *= flare
        p.y *= flare

    v.co = p

bmesh.ops.recalc_face_normals(bm, faces=bm.faces)

# ---------------------------------------------------------
# 4. PASS 2: BROKEN STRATA & BLOCKY CLIFF FACETS
# ---------------------------------------------------------
for v in bm.verts:
    p = v.co.copy()
    n = v.normal.copy()
    
    # Tilted strata plane (15-degree tilt so strata cut unevenly across the body)
    strata_coord = p.z * 3.5 + p.x * 0.6 - p.y * 0.4 + fbm3d(p * 0.8, octaves=2) * 0.5
    
    # Step/terraced strata shelves
    strata_step = math.floor(strata_coord) + math.pow(math.sin((strata_coord % 1.0) * math.pi * 0.5), 3.0)
    strata_disp = (strata_step - strata_coord) * 0.06
    
    # MASK STRATA: only present in localized cliff faces, absent elsewhere
    strata_mask = max(0.0, fbm3d(p * 1.1 + Vector((2.0, -1.0, 4.0)), octaves=2) * 2.0)
    strata_disp *= min(1.0, strata_mask)
    
    # Angular rock facet cutouts (creates blocky planar fractures)
    facet_noise = fbm3d(p * 1.5, octaves=3)
    blocky_facets = math.sin(facet_noise * 8.0) * 0.08
    
    # Apply secondary macro structure
    p += n * (strata_disp + blocky_facets)
    v.co = p

# Subdivide mesh to double vertex count (~40,000 verts) for fine micro-detail
bmesh.ops.subdivide_edges(bm, edges=bm.edges, cuts=1)
bmesh.ops.recalc_face_normals(bm, faces=bm.faces)

# ---------------------------------------------------------
# 5. PASS 3: HIGH-FREQUENCY GRANULAR TEXTURE & FINE PITTING
# ---------------------------------------------------------
for v in bm.verts:
    p = v.co.copy()
    n = v.normal.copy()
    
    # 1. Honeycomb / cavernous micro pitting (sharp negative erosion cavities)
    pit_sample = fbm3d(p * 8.0, octaves=3, H=0.6)
    pitting = -max(0.0, pit_sample - 0.15) ** 2 * 0.35
    
    # 2. V-shaped sharp erosion crevices
    crevice_sample = sharp_noise(p, freq=14.0)
    crevices = -max(0.0, crevice_sample - 0.6) * 0.04
    
    # 3. Sandstone surface grain / rough micro-grit
    grit = (fbm3d(p * 26.0, octaves=2) - 0.5) * 0.035
    
    # Combined surface displacement
    v.co = p + n * (pitting + crevices + grit)

# ---------------------------------------------------------
# 6. ALIGNMENT & FINALIZATION
# ---------------------------------------------------------
# Center object bounding box X/Y to origin and sit flat on Z=0
bbox_min = Vector((min(v.co.x for v in bm.verts), min(v.co.y for v in bm.verts), min(v.co.z for v in bm.verts)))
bbox_max = Vector((max(v.co.x for v in bm.verts), max(v.co.y for v in bm.verts), max(v.co.z for v in bm.verts)))

center_xy = Vector(((bbox_min.x + bbox_max.x) * 0.5, (bbox_min.y + bbox_max.y) * 0.5, bbox_min.z))

for v in bm.verts:
    v.co -= center_xy

bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
for f in bm.faces:
    f.smooth = True

bm.to_mesh(mesh)
bm.free()

mesh.update(calc_edges=True)
bpy.ops.object.shade_smooth()
