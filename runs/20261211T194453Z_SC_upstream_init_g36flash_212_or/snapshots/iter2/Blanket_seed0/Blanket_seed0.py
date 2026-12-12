import bpy
import bmesh
import math
import random
import mathutils

# Clear existing objects in the scene
bpy.ops.wm.read_factory_settings(use_empty=True)

# ---------------------------------------------------------
# Parameters
# ---------------------------------------------------------
WIDTH = 2.4        # X size (meters)
HEIGHT = 1.8       # Y size (meters)
SUBD_X = 100       # Grid divisions along X
SUBD_Y = 75        # Grid divisions along Y
THICKNESS = 0.008  # Blanket thickness

# ---------------------------------------------------------
# Main Blanket Object
# ---------------------------------------------------------
mesh = bpy.data.meshes.new("BlanketMesh")
blanket_obj = bpy.data.objects.new("Blanket", mesh)
bpy.context.scene.collection.objects.link(blanket_obj)

bm = bmesh.new()
random.seed(101)

grid_verts = []
for j in range(SUBD_Y + 1):
    v_row = []
    v_fac = j / SUBD_Y
    y = (v_fac - 0.5) * HEIGHT
    for i in range(SUBD_X + 1):
        u_fac = i / SUBD_X
        x = (u_fac - 0.5) * WIDTH

        # Edge damping so edges lie close to the surface plane
        nx = x / (WIDTH * 0.5)
        ny = y / (HEIGHT * 0.5)
        edge_damp = math.pow(math.cos(nx * (math.pi * 0.48)), 0.4) * math.pow(math.cos(ny * (math.pi * 0.48)), 0.4)

        # Soft rumpling undulations
        z = 0.045 * math.sin(x * 2.2 + y * 1.8) * math.cos(y * 2.8 - x * 0.9)
        z += 0.022 * math.sin(x * 5.2 - y * 3.7) * math.cos(x * 3.1 + y * 4.4)
        z += 0.010 * math.sin(x * 11.0 + y * 9.5)
        z *= edge_damp

        # Lifted corner detail
        c_dist = math.hypot(x - WIDTH * 0.4, y - HEIGHT * 0.38)
        if c_dist < 0.6:
            z += ((0.6 - c_dist) / 0.6) ** 2 * 0.045

        # Organic lateral wrinkle displacements
        dx = 0.012 * math.sin(y * 4.5) * math.cos(x * 3.0) * edge_damp
        dy = 0.012 * math.cos(x * 5.0) * math.sin(y * 3.5) * edge_damp

        v = bm.verts.new((x + dx, y + dy, z))
        v_row.append(v)
    grid_verts.append(v_row)

# Build quads
for j in range(SUBD_Y):
    for i in range(SUBD_X):
        v1 = grid_verts[j][i]
        v2 = grid_verts[j][i + 1]
        v3 = grid_verts[j + 1][i + 1]
        v4 = grid_verts[j + 1][i]
        bm.faces.new((v1, v2, v3, v4))

bm.to_mesh(mesh)
bm.free()

# Smooth shading
for poly in mesh.polygons:
    poly.use_smooth = True

# Modifiers
solid_mod = blanket_obj.modifiers.new(name="Solidify", type='SOLIDIFY')
solid_mod.thickness = THICKNESS
solid_mod.offset = -1.0

subsurf_mod = blanket_obj.modifiers.new(name="Subsurf", type='SUBSURF')
subsurf_mod.levels = 2
subsurf_mod.render_levels = 2

# ---------------------------------------------------------
# Fringes / Tassels on short ends
# ---------------------------------------------------------
fringe_mesh = bpy.data.meshes.new("FringeMesh")
fringe_obj = bpy.data.objects.new("Fringes", fringe_mesh)
bpy.context.scene.collection.objects.link(fringe_obj)

bm_fringe = bmesh.new()

def add_fringe_strand(bm_target, start_pos, direction, length=0.075, segments=4, radius=0.0025):
    prev_ring = []
    norm_dir = direction.normalized()
    perp = norm_dir.cross(mathutils.Vector((0, 0, 1)))
    if perp.length < 0.01:
        perp = norm_dir.cross(mathutils.Vector((0, 1, 0)))
    perp.normalize()
    binorm = norm_dir.cross(perp).normalized()

    curr = start_pos.copy()
    for s in range(segments + 1):
        t = s / segments
        r = radius * (1.0 - 0.35 * t)
        
        step = norm_dir * (length / segments)
        step.z -= 0.003 * (s ** 1.2)
        curr += step

        ring = []
        for a in range(4):
            ang = a * (math.pi / 2.0)
            v_off = (perp * math.cos(ang) + binorm * math.sin(ang)) * r
            v = bm_target.verts.new(curr + v_off)
            ring.append(v)

        if prev_ring:
            for a in range(4):
                na = (a + 1) % 4
                bm_target.faces.new((prev_ring[a], prev_ring[na], ring[na], ring[a]))
        prev_ring = ring
    bm_target.faces.new(prev_ring)

num_tassels = 70
for side in [-1, 1]:
    x_edge = side * (WIDTH * 0.5)
    for k in range(num_tassels + 1):
        y_edge = ((k / num_tassels) - 0.5) * HEIGHT * 0.98
        z_edge = 0.045 * math.sin(x_edge * 2.2 + y_edge * 1.8) * math.cos(y_edge * 2.8 - x_edge * 0.9)
        z_edge *= math.pow(math.cos(y_edge / (HEIGHT * 0.5) * (math.pi * 0.48)), 0.4) * 0.15

        pos = mathutils.Vector((x_edge, y_edge, z_edge))
        dir_vec = mathutils.Vector((side * 1.0, random.uniform(-0.1, 0.1), -0.25))
        add_fringe_strand(bm_fringe, pos, dir_vec, length=random.uniform(0.065, 0.085))

bm_fringe.to_mesh(fringe_mesh)
bm_fringe.free()

for poly in fringe_mesh.polygons:
    poly.use_smooth = True

# ---------------------------------------------------------
# Material Setup: Pastel Animal Print (Cow / Leopard Patches)
# ---------------------------------------------------------
mat = bpy.data.materials.new(name="PastelAnimalPrint")
mat.use_nodes = True
nodes = mat.node_tree.nodes
links = mat.node_tree.links
nodes.clear()

def get_sock(node, is_in, name_or_idx):
    sockets = node.inputs if is_in else node.outputs
    if isinstance(name_or_idx, str) and name_or_idx in sockets:
        return sockets[name_or_idx]
    if isinstance(name_or_idx, int) and name_or_idx < len(sockets):
        return sockets[name_or_idx]
    return sockets[0]

def link_nodes(n1, out_id, n2, in_id):
    links.new(get_sock(n1, False, out_id), get_sock(n2, True, in_id))

# Material Output & BSDF
out_node = nodes.new('ShaderNodeOutputMaterial')
out_node.location = (1200, 0)

bsdf = nodes.new('ShaderNodeBsdfPrincipled')
bsdf.location = (900, 0)
if 'Roughness' in bsdf.inputs:
    bsdf.inputs['Roughness'].default_value = 0.8

# Texture Coordinates & Mapping
tex_coord = nodes.new('ShaderNodeTexCoord')
tex_coord.location = (-1000, 0)

mapping = nodes.new('ShaderNodeMapping')
mapping.location = (-800, 0)
if 'Scale' in mapping.inputs:
    mapping.inputs['Scale'].default_value = (2.2, 2.2, 2.2)

# Noise texture to warp coordinates for organic spot edges
noise_warp = nodes.new('ShaderNodeTexNoise')
noise_warp.location = (-600, 200)
if 'Scale' in noise_warp.inputs:
    noise_warp.inputs['Scale'].default_value = 3.2
if 'Detail' in noise_warp.inputs:
    noise_warp.inputs['Detail'].default_value = 4.0

warp_sub = nodes.new('ShaderNodeVectorMath')
warp_sub.operation = 'SUBTRACT'
warp_sub.location = (-420, 200)
warp_sub.inputs[1].default_value = (0.5, 0.5, 0.5)

warp_scale = nodes.new('ShaderNodeVectorMath')
warp_scale.operation = 'SCALE'
warp_scale.location = (-260, 200)
if 'Scale' in warp_scale.inputs:
    warp_scale.inputs['Scale'].default_value = 0.28

vec_add = nodes.new('ShaderNodeVectorMath')
vec_add.operation = 'ADD'
vec_add.location = (-100, 100)

# Voronoi for spot locations
voronoi = nodes.new('ShaderNodeTexVoronoi')
voronoi.location = (100, 100)
if 'Scale' in voronoi.inputs:
    voronoi.inputs['Scale'].default_value = 3.8
if 'Randomness' in voronoi.inputs:
    voronoi.inputs['Randomness'].default_value = 1.0

# Spot Mask Ramp (Distance -> Mask)
spot_ramp = nodes.new('ShaderNodeValToRGB')
spot_ramp.location = (350, 220)
spot_ramp.color_ramp.interpolation = 'LINEAR'
el_m = spot_ramp.color_ramp.elements
el_m[0].position = 0.38
el_m[0].color = (1.0, 1.0, 1.0, 1.0)  # Inside spot
el_m[1].position = 0.44
el_m[1].color = (0.0, 0.0, 0.0, 1.0)  # Outside spot

# Distinct Pastel Colors Ramp per Voronoi cell (Voronoi Color -> ColorRamp)
color_ramp = nodes.new('ShaderNodeValToRGB')
color_ramp.location = (350, -50)
color_ramp.color_ramp.interpolation = 'CONSTANT'

el_c = color_ramp.color_ramp.elements
el_c[0].position = 0.0
el_c[0].color = (0.95, 0.42, 0.65, 1.0)  # Vivid Pastel Pink

el_c[1].position = 0.25
el_c[1].color = (0.65, 0.48, 0.88, 1.0)  # Vivid Pastel Lavender

e_blue = el_c.new(0.50)
e_blue.color = (0.38, 0.68, 0.92, 1.0)   # Vivid Pastel Blue

e_cream = el_c.new(0.75)
e_cream.color = (0.96, 0.82, 0.45, 1.0)  # Vivid Pastel Cream/Yellow

# Mix spots over clean off-white background
mix_color = nodes.new('ShaderNodeMix')
mix_color.data_type = 'RGBA'
mix_color.blend_type = 'MIX'
mix_color.location = (650, 50)

# Socket A = Off-white fabric background
if 'A' in mix_color.inputs:
    mix_color.inputs['A'].default_value = (0.96, 0.96, 0.96, 1.0)
else:
    mix_color.inputs[4].default_value = (0.96, 0.96, 0.96, 1.0)

# Micro cloth weave bump texture
cloth_noise = nodes.new('ShaderNodeTexNoise')
cloth_noise.location = (350, -320)
if 'Scale' in cloth_noise.inputs:
    cloth_noise.inputs['Scale'].default_value = 160.0

bump = nodes.new('ShaderNodeBump')
bump.location = (650, -320)
if 'Strength' in bump.inputs:
    bump.inputs['Strength'].default_value = 0.08
if 'Distance' in bump.inputs:
    bump.inputs['Distance'].default_value = 0.001

# Link Nodes Graph
link_nodes(tex_coord, 'Generated', mapping, 'Vector')
link_nodes(mapping, 'Vector', noise_warp, 'Vector')
link_nodes(noise_warp, 'Color', warp_sub, 0)
link_nodes(warp_sub, 'Vector', warp_scale, 'Vector')

link_nodes(mapping, 'Vector', vec_add, 0)
link_nodes(warp_scale, 'Vector', vec_add, 1)

link_nodes(vec_add, 'Vector', voronoi, 'Vector')

# Distance drives spot mask
link_nodes(voronoi, 'Distance', spot_ramp, 'Fac')
# Color drives random pastel selection per spot cell
link_nodes(voronoi, 'Color', color_ramp, 'Fac')

# Mix factor = spot mask output
if 'Factor' in mix_color.inputs:
    link_nodes(spot_ramp, 'Color', mix_color, 'Factor')
else:
    link_nodes(spot_ramp, 'Color', mix_color, 0)

# Spot color connected to Mix B
if 'B' in mix_color.inputs:
    link_nodes(color_ramp, 'Color', mix_color, 'B')
else:
    link_nodes(color_ramp, 'Color', mix_color, 5)

# Connect final color & bump to BSDF
link_nodes(mix_color, 'Result', bsdf, 'Base Color')
link_nodes(cloth_noise, 0, bump, 'Height')
link_nodes(bump, 'Normal', bsdf, 'Normal')
link_nodes(bsdf, 'BSDF', out_node, 'Surface')

# Assign material to objects
blanket_obj.data.materials.append(mat)
fringe_obj.data.materials.append(mat)

# Select blanket object
bpy.context.view_layer.objects.active = blanket_obj
blanket_obj.select_set(True)
fringe_obj.select_set(True)