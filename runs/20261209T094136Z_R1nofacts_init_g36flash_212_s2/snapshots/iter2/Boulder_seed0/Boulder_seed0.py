import bpy
import bmesh
import math
from mathutils import Vector

# Clear all existing objects in the scene safely
for obj in list(bpy.data.objects):
    bpy.data.objects.remove(obj, do_unlink=True)

def noise3d(x, y, z):
    """Harmonic 3D pseudo-noise generator using rotated sine functions."""
    x1 =  0.8 * x + 0.6 * y
    y1 = -0.6 * x + 0.8 * y
    z1 = z
    
    x2 =  0.8 * x1 + 0.6 * z1
    z2 = -0.6 * x1 + 0.8 * z1
    y2 = y1
    
    return (math.sin(x1 * 1.3 + math.cos(y1 * 1.7)) +
            math.sin(y2 * 1.9 + math.cos(z2 * 1.4)) +
            math.sin(z1 * 1.1 + math.cos(x2 * 1.5))) / 3.0

def fbm3d(p, octaves=4):
    """Multi-octave fractal noise generator."""
    x, y, z = p.x, p.y, p.z
    val = 0.0
    amp = 1.0
    total_amp = 0.0
    
    rot_matrices = [
        (0.8,  0.6,  0.0, -0.6,  0.8,  0.0,  0.0,  0.0,  1.0),
        (0.8,  0.0,  0.6,  0.0,  1.0,  0.0, -0.6,  0.0,  0.8),
        (1.0,  0.0,  0.0,  0.0,  0.8,  0.6,  0.0, -0.6,  0.8),
        (0.6,  0.8,  0.0, -0.8,  0.6,  0.0,  0.0,  0.0,  1.0),
    ]
    
    for i in range(octaves):
        m = rot_matrices[i % len(rot_matrices)]
        rx = x * m[0] + y * m[1] + z * m[2]
        ry = x * m[3] + y * m[4] + z * m[5]
        rz = x * m[6] + y * m[7] + z * m[8]
        
        n = noise3d(rx, ry, rz)
        val += n * amp
        total_amp += amp
        amp *= 0.5
        x *= 2.03
        y *= 2.03
        z *= 2.03
        
    return val / total_amp if total_amp > 0 else 0.0

# ---------------------------------------------------------
# 1. CREATE BASE ICOSPHERE IN SCENE
# ---------------------------------------------------------
bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=5, radius=1.0, location=(0, 0, 0))
boulder_obj = bpy.context.active_object
boulder_obj.name = "SandstoneBoulder"
mesh = boulder_obj.data
mesh.name = "SandstoneBoulderMesh"

# ---------------------------------------------------------
# 2. PROCEDURAL DEFORMATION IN BMESH
# ---------------------------------------------------------
bm = bmesh.new()
bm.from_mesh(mesh)

# First Pass: Primary low-profile, broad proportions
for v in bm.verts:
    p = v.co.copy()
    
    # Scale to wide, low-profile boulder dimensions (~2.4m x 1.8m x 1.1m)
    p.x *= 1.25
    p.y *= 0.95
    p.z *= 0.55
    
    # Asymmetric mass distortion
    p.x += math.sin(p.y * 1.2) * 0.25 + math.cos(p.z * 2.0) * 0.15
    p.y += math.cos(p.x * 1.1) * 0.20 + math.sin(p.z * 1.8) * 0.12
    
    # Grounded base flare out
    if p.z < 0.0:
        flare = 1.0 - p.z * 0.35
        p.x *= flare
        p.y *= flare
        
    v.co = p

bmesh.ops.recalc_face_normals(bm, faces=bm.faces)

# Second Pass: Flat-topped profile, sedimentary strata, pitting, and erosion detail
for v in bm.verts:
    p = v.co.copy()
    n = v.normal.copy()
    
    # 1. Macro structural undulating noise
    macro = fbm3d(p * 0.7, octaves=3) * 0.30
    
    # 2. Broad flat-topped table profile flattening
    if p.z > 0.08:
        height_factor = min(1.0, (p.z - 0.08) / 0.35)
        flat_target_z = 0.40 + fbm3d(Vector((p.x * 0.5, p.y * 0.5, 0.5)), octaves=2) * 0.08
        p.z = p.z * (1.0 - height_factor * 0.72) + flat_target_z * (height_factor * 0.72)
    
    # 3. Weathered horizontal sedimentary strata bands
    z_warped = p.z * 5.5 + fbm3d(p * 1.0, octaves=2) * 0.7
    strata_wave = math.sin(z_warped * math.pi)
    strata = math.tanh(strata_wave * 2.2) * 0.07
    shelf_lip = max(0.0, math.sin(z_warped * math.pi + 0.25)) ** 4 * 0.05
    
    # 4. Honeycombed erosion pitting detail
    pit_sample = fbm3d(p * 4.2, octaves=3)
    pitting = -((max(0.0, pit_sample - 0.2) * 2.0) ** 2) * 0.18
    
    # 5. Granular sandstone surface grit
    grain = fbm3d(p * 10.0, octaves=2) * 0.025
    
    # Apply total normal displacement
    disp = macro + strata + shelf_lip + pitting + grain
    v.co = p + n * disp

# Center object bounding box precisely at origin (0, 0, 0)
bbox_min = Vector((min(v.co.x for v in bm.verts), min(v.co.y for v in bm.verts), min(v.co.z for v in bm.verts)))
bbox_max = Vector((max(v.co.x for v in bm.verts), max(v.co.y for v in bm.verts), max(v.co.z for v in bm.verts)))
center_offset = (bbox_min + bbox_max) * 0.5

for v in bm.verts:
    v.co -= center_offset

# Recalculate face normals outward and apply smooth face flag
bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
for f in bm.faces:
    f.smooth = True

# Update mesh object geometry
bm.to_mesh(mesh)
bm.free()

mesh.update(calc_edges=True)
bpy.ops.object.shade_smooth()
