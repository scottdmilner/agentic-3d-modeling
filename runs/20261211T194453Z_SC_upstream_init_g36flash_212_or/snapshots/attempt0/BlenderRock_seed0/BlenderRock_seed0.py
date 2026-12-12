import math
import bmesh
import bpy
from mathutils import Vector, noise

# 1. Clear existing mesh objects from the scene
bpy.ops.object.select_all(action="SELECT")
bpy.ops.object.delete(confirm=False)

# 2. Create mesh and object
mesh = bpy.data.meshes.new("NaturalRockMesh")
rock_obj = bpy.data.objects.new("NaturalRock", mesh)
bpy.context.collection.objects.link(rock_obj)
bpy.context.view_layer.objects.active = rock_obj
rock_obj.select_set(True)

# 3. Build dense base mesh in bmesh
bm = bmesh.new()
bmesh.ops.create_cube(bm, size=2.0)
bmesh.ops.subdivide(bm, edges=bm.edges, cuts=6, use_grid_fill=True)

# Spherize base shape slightly for rounded block form
for v in bm.verts:
    sphere_co = v.co.normalized() * 1.25
    v.co = v.co.lerp(sphere_co, 0.65)

# Non-uniform scaling for compact boulder proportions
scale_vec = Vector((1.4, 1.05, 0.82))
for v in bm.verts:
    v.co.x *= scale_vec.x
    v.co.y *= scale_vec.y
    v.co.z *= scale_vec.z

bm.normal_update()

# 4. Procedural noise functions for realistic rock strata and surface weathering
def fbm(p, octaves=4, lacunarity=2.0, gain=0.5):
    val = 0.0
    amp = 1.0
    freq = 1.0
    for _ in range(octaves):
        val += amp * noise.noise(p * freq)
        freq *= lacunarity
        amp *= gain
    return val

def ridge_fbm(p, octaves=3, lacunarity=2.1, gain=0.5):
    val = 0.0
    amp = 1.0
    freq = 1.0
    for _ in range(octaves):
        n = abs(noise.noise(p * freq))
        n = 1.0 - n
        n = n * n
        val += amp * n
        freq *= lacunarity
        amp *= gain
    return val

offset_a = Vector((1.5, 2.7, 3.1))
offset_b = Vector((8.2, 4.3, 1.9))

# Apply multi-layered procedural displacement
for v in bm.verts:
    p = v.co.copy()

    # Macro shape irregularity
    macro = fbm(p * 0.6 + offset_a, octaves=3) * 0.42

    # Sedimentary strata / horizontal layered ridges (tilted coordinate plane)
    strata_coord = p.z * 3.6 + p.x * 0.4 + p.y * 0.3
    strata_coord += fbm(p * 1.4 + offset_b, octaves=3) * 0.55

    # Stepped terraced ridge profile
    strata_sin = math.sin(strata_coord * math.pi * 2.0)
    strata_step = math.copysign(math.pow(abs(strata_sin), 0.55), strata_sin) * 0.16

    # Horizontal slots / erosion overhangs
    strata_phase = strata_coord % 1.0
    notch = 0.0
    if 0.75 < strata_phase < 0.92:
        notch = -0.11 * math.sin((strata_phase - 0.75) / 0.17 * math.pi)

    # Sharp angular rock ridges
    ridges = ridge_fbm(p * 1.6, octaves=3) * 0.18

    # Crevices and deep fractures
    crack_n = noise.noise(p * 2.2 + Vector((20.0, 20.0, 20.0)))
    crevice = 0.0
    if crack_n > 0.26:
        crevice = -math.pow((crack_n - 0.26) / 0.74, 2.0) * 0.32

    # Micro surface roughness
    micro = fbm(p * 5.5, octaves=4) * 0.045

    # Combined displacement along vertex normal
    total_disp = macro + strata_step + notch + ridges + crevice + micro
    v.co += v.normal * total_disp

# 5. Flatten the bottom base
bm.normal_update()
z_coords = [v.co.z for v in bm.verts]
z_min = min(z_coords)
z_max = max(z_coords)

# Slice plane at bottom 12% height of the rock mesh
cut_z = z_min + (z_max - z_min) * 0.12

bmesh.ops.bisect_plane(
    bm,
    geom=bm.verts[:] + bm.edges[:] + bm.faces[:],
    plane_co=Vector((0.0, 0.0, cut_z)),
    plane_no=Vector((0.0, 0.0, -1.0)),
    clear_outer=True,
    clear_inner=False,
)

# Cap the flat base face
free_edges = [e for e in bm.edges if len(e.link_faces) == 0]
if free_edges:
    bmesh.ops.edgeloop_fill(bm, edges=free_edges)

# Align flat base exactly to z = 0
for v in bm.verts:
    v.co.z -= cut_z

bm.normal_update()
bm.to_mesh(mesh)
bm.free()

# 6. Apply smooth shading & modifiers for realistic rock surface structure
for poly in mesh.polygons:
    poly.use_smooth = True

subsurf = rock_obj.modifiers.new(name="Subsurf", type="SUBSURF")
subsurf.levels = 1
subsurf.render_levels = 2

wn = rock_obj.modifiers.new(name="WeightedNormal", type="WEIGHTED_NORMAL")
wn.keep_sharp = True

# 7. Procedural gray stone material with lighter and darker tonal variation
mat = bpy.data.materials.new(name="WeatheredStoneMat")
mat.use_nodes = True
nodes = mat.node_tree.nodes
links = mat.node_tree.links
nodes.clear()

output_node = nodes.new(type="ShaderNodeOutputMaterial")
bsdf = nodes.new(type="ShaderNodeBsdfPrincipled")

tex_coord = nodes.new(type="ShaderNodeTexCoord")
mapping = nodes.new(type="ShaderNodeMapping")

# Tonal color variation noise
noise_var = nodes.new(type="ShaderNodeTexNoise")
noise_var.inputs["Scale"].default_value = 3.2
noise_var.inputs["Detail"].default_value = 7.0
noise_var.inputs["Roughness"].default_value = 0.65

color_ramp = nodes.new(type="ShaderNodeValToRGB")
color_ramp.color_ramp.elements[0].position = 0.25
color_ramp.color_ramp.elements[0].color = (0.12, 0.13, 0.14, 1.0)
color_ramp.color_ramp.elements[1].position = 0.75
color_ramp.color_ramp.elements[1].color = (0.34, 0.35, 0.36, 1.0)

# Surface bump micro-detail
noise_bump = nodes.new(type="ShaderNodeTexNoise")
noise_bump.inputs["Scale"].default_value = 22.0
noise_bump.inputs["Detail"].default_value = 8.0

bump = nodes.new(type="ShaderNodeBump")
bump.inputs["Strength"].default_value = 0.14

# Node connections
links.new(tex_coord.outputs["Object"], mapping.inputs["Vector"])
links.new(mapping.outputs["Vector"], noise_var.inputs["Vector"])
links.new(noise_var.outputs["Fac"], color_ramp.inputs["Fac"])
links.new(color_ramp.outputs["Color"], bsdf.inputs["Base Color"])

links.new(mapping.outputs["Vector"], noise_bump.inputs["Vector"])
links.new(noise_bump.outputs["Fac"], bump.inputs["Height"])
links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])

bsdf.inputs["Roughness"].default_value = 0.88
links.new(bsdf.outputs["BSDF"], output_node.inputs["Surface"])

rock_obj.data.materials.append(mat)