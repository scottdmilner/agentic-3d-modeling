import bpy
import bmesh
import math
import mathutils
from mathutils import Vector

# Clear existing objects and meshes
if bpy.context.object and bpy.context.object.mode != 'OBJECT':
    bpy.ops.object.mode_set(mode='OBJECT')

bpy.ops.object.select_all(action='SELECT')
bpy.ops.object.delete(confirm=False)

for mesh in bpy.data.meshes:
    bpy.data.meshes.remove(mesh)

# ---------------------------------------------------------
# NOISE FUNCTIONS
# ---------------------------------------------------------
def raw_noise(v):
    return mathutils.noise.noise(v)

def fbm(p, octaves=4, lacunarity=2.0, gain=0.5):
    val = 0.0
    amp = 1.0
    total_amp = 0.0
    p_curr = p.copy()
    for _ in range(octaves):
        val += raw_noise(p_curr) * amp
        total_amp += amp
        amp *= gain
        p_curr = p_curr * lacunarity
    return val / total_amp if total_amp > 0 else 0.0

def ridge_noise(p, octaves=3):
    val = 0.0
    amp = 1.0
    total_amp = 0.0
    p_curr = p.copy()
    for _ in range(octaves):
        n = abs((raw_noise(p_curr) - 0.5) * 2.0)
        n = 1.0 - n
        val += n * n * amp
        total_amp += amp
        amp *= 0.5
        p_curr = p_curr * 2.0
    return val / total_amp if total_amp > 0 else 0.0

# ---------------------------------------------------------
# GEOMETRY CREATION
# ---------------------------------------------------------
bm = bmesh.new()

# Create base icosphere (subdivisions=5 -> 10,242 vertices)
bmesh.ops.create_icosphere(bm, subdivisions=5, radius=1.0)
bm.normal_update()

# Macro shaping: low-profile, wide flat-topped slab with asymmetrical warping
for v in bm.verts:
    p = v.co.copy()

    # Scale base shape into a wide, flattened boulder
    p.x *= 2.5
    p.y *= 1.8
    p.z *= 0.75

    # Asymmetric directional distortion
    p.x += math.sin(p.y * 1.2 + p.z * 1.5) * 0.25
    p.y += math.cos(p.x * 0.9 + p.z * 1.3) * 0.20

    # Flat-topped plateau flattening
    if p.z > 0.0:
        flatten = math.tanh(p.z * 2.5) * 0.35
        p.z = p.z * 0.3 + flatten * 0.7

    # Slight flare around the lower base for a grounded silhouette
    if p.z < -0.05:
        flare = 1.0 + min(0.3, (-p.z - 0.05) * 0.6)
        p.x *= flare
        p.y *= flare

    v.co = p

bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
bm.normal_update()

# Detail pass: sedimentary strata, pitting, granular texture, ridges
for v in bm.verts:
    p = v.co.copy()
    n = v.normal.copy()

    # Macro landscape variation
    macro = (fbm(p * 0.6, octaves=3) - 0.5) * 0.25

    # Horizontal sedimentary rock strata (layered stepping)
    z_strata = p.z * 5.5 + (fbm(p * 0.8, octaves=3) - 0.5) * 0.5
    strata = math.tanh(math.sin(z_strata) * 2.5) * 0.06
    shelf = max(0.0, math.sin(z_strata + 0.3)) ** 4 * 0.04

    # Erosion pitting
    pit_sample = raw_noise(p * 7.5)
    pitting = 0.0
    if pit_sample > 0.53:
        pitting = -(((pit_sample - 0.53) * 2.1) ** 2) * 0.12

    # Fine granular surface sandstone roughness
    grain = (fbm(p * 15.0, octaves=2) - 0.5) * 0.02

    # Sharp fracture lines & weathered facets
    ridges = ridge_noise(p * 1.4, octaves=3) * 0.05

    total_disp = macro + strata + shelf + pitting + grain + ridges
    v.co = p + n * total_disp

# Recalculate face normals and smooth faces
bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
for f in bm.faces:
    f.smooth = True
bm.normal_update()

# Convert bmesh to mesh object
mesh = bpy.data.meshes.new("SandstoneBoulderMesh")
bm.to_mesh(mesh)
bm.free()

boulder_obj = bpy.data.objects.new("SandstoneBoulder", mesh)
bpy.context.collection.objects.link(boulder_obj)

# Ensure object is selected and active
boulder_obj.select_set(True)
bpy.context.view_layer.objects.active = boulder_obj

# Position bottom of boulder near origin Z=0
bbox = [boulder_obj.matrix_world @ Vector(corner) for corner in boulder_obj.bound_box]
min_z = min(c.z for c in bbox)
boulder_obj.location.z -= min_z

mesh.update()
