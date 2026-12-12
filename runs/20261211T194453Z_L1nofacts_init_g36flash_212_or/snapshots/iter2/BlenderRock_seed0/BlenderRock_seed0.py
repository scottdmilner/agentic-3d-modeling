import math
import bmesh
import bpy
from mathutils import Vector, noise

# Clear existing scene objects
for obj in list(bpy.data.objects):
    bpy.data.objects.remove(obj, do_unlink=True)

for mesh_data in list(bpy.data.meshes):
    bpy.data.meshes.remove(mesh_data)

# Create mesh container and object
mesh = bpy.data.meshes.new("NaturalRockMesh")
rock_obj = bpy.data.objects.new("NaturalRock", mesh)
bpy.context.collection.objects.link(rock_obj)

# Create base spherical geometry from subdivided cube for clean quad topology
bm = bmesh.new()
bmesh.ops.create_cube(bm, size=2.0)
for _ in range(4):
    bmesh.ops.subdivide(bm, edges=bm.edges[:], cuts=1)

# Spherize vertices
for v in bm.verts:
    v.co.normalize()
    v.co *= 1.2

# Procedural noise helpers
def fbm(p, octaves=4, lacunarity=2.0, gain=0.5):
    val = 0.0
    amp = 1.0
    freq = 1.0
    for _ in range(octaves):
        val += amp * noise.noise(p * freq)
        freq *= lacunarity
        amp *= gain
    return val

def ridge_noise(p, octaves=3):
    val = 0.0
    amp = 1.0
    freq = 1.2
    for _ in range(octaves):
        n = abs(noise.noise(p * freq))
        n = 1.0 - n
        n = n * n
        val += amp * n
        freq *= 2.1
        amp *= 0.5
    return val

# Non-uniform scale for initial irregular boulder shape
scale = Vector((1.4, 1.1, 0.85))

# Displace vertices to form ridges, crevices, strata, and surface roughness
for v in bm.verts:
    p = Vector((v.co.x * scale.x, v.co.y * scale.y, v.co.z * scale.z))
    
    # Macro shape irregularity
    macro_disp = fbm(p * 0.7 + Vector((1.2, 3.4, 0.5)), octaves=3) * 0.35
    
    # Layered horizontal strata ridges
    strata_coord = p.z * 3.5 + p.x * 0.5 + p.y * 0.3
    strata_coord += fbm(p * 1.5, octaves=2) * 0.4
    strata = math.sin(strata_coord * math.pi * 2.0)
    strata_disp = math.copysign(abs(strata) ** 0.6, strata) * 0.15
    
    # Angular ridges and fine roughness
    ridges = ridge_noise(p * 1.5, octaves=3) * 0.22
    micro = fbm(p * 5.0, octaves=3) * 0.05
    
    norm = p.normalized() if p.length > 0 else v.normal
    v.co = p + norm * (macro_disp + strata_disp + ridges + micro)

# Cut flat-bottomed base
z_coords = [v.co.z for v in bm.verts]
z_min = min(z_coords)
z_max = max(z_coords)
cut_z = z_min + (z_max - z_min) * 0.18

bmesh.ops.bisect_plane(
    bm,
    geom=bm.verts[:] + bm.edges[:] + bm.faces[:],
    plane_co=Vector((0.0, 0.0, cut_z)),
    plane_no=Vector((0.0, 0.0, -1.0)),
    clear_outer=True,
    clear_inner=False
)

# Cap the open cut plane
boundary_edges = [e for e in bm.edges if len(e.link_faces) < 2]
if boundary_edges:
    bmesh.ops.edgeloop_fill(bm, edges=boundary_edges)

# Position flat bottom on ground plane Z = 0
for v in bm.verts:
    v.co.z -= cut_z

bm.normal_update()
bm.to_mesh(mesh)
bm.free()

# Set smooth shading
for poly in mesh.polygons:
    poly.use_smooth = True

# Add subdivision and weighted normal modifiers for fine geometry rendering
subsurf = rock_obj.modifiers.new(name="Subsurf", type='SUBSURF')
subsurf.levels = 1
subsurf.render_levels = 1

wn = rock_obj.modifiers.new(name="WeightedNormal", type='WEIGHTED_NORMAL')
wn.keep_sharp = True