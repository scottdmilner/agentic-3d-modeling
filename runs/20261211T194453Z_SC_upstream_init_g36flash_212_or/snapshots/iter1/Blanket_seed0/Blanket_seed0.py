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
THICKNESS = 0.006  # Blanket thickness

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

        # Edge damping so edges lie closer to the surface plane
        nx = x / (WIDTH * 0.5)
        ny = y / (HEIGHT * 0.5)
        edge_damp = math.pow(math.cos(nx * (math.pi * 0.48)), 0.4) * math.pow(math.cos(ny * (math.pi * 0.48)), 0.4)

        # Soft rumpling undulations
        z = 0.045 * math.sin(x * 2.2 + y * 1.8) * math.cos(y * 2.8 - x * 0.9)
        z += 0.022 * math.sin(x * 5.2 - y * 3.7) * math.cos(x * 3.1 + y * 4.4)
        z += 0.010 * math.sin(x * 11.0 + y * 9.5)
        z *= edge_damp

        # Slight lifted corner accent
        c_dist = math.hypot(x - WIDTH * 0.4, y - HEIGHT * 0.38)
        if c_dist < 0.6:
            z += ((0.6 - c_dist) / 0.6) ** 2 * 0.05

        # Organic lateral wrinkle displacements
        dx = 0.015 * math.sin(y * 4.5) * math.cos(x * 3.0) * edge_damp
        dy = 0.015 * math.cos(x * 5.0) * math.sin(y * 3.5) * edge_damp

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

# Set smooth shading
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

def add_fringe_strand(bm_target, start_pos, direction, length=0.075, segments=4, radius=0.0022):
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

num_tassels = 65
for side in [-1, 1]:
    x_edge = side * (WIDTH * 0.5)
    for k in range(num_tassels + 1):
        y_edge = ((k / num_tassels) - 0.5) * HEIGHT * 0.98
        z_edge = 0.045 * math.sin(x_edge * 2.2 + y_edge * 1.8) * math.cos(y_edge * 2.8 - x_edge * 0.9)
        z_edge *= math.pow(math.cos(y_edge / (HEIGHT * 0.5) * (math.pi * 0.48)), 0.4) * 0.15

        pos = mathutils.Vector((x_edge, y_edge, z_edge))
        dir_vec = mathutils.Vector((side * 1.0, random.uniform(-0.12, 0.12), -0.2))
        add_fringe_strand(bm_fringe, pos, dir_vec, length=random.uniform(0.065, 0.085))

bm_fringe.to_mesh(fringe_mesh)
bm_fringe.free()

for poly in fringe_mesh.polygons:
    poly.use_smooth = True

# ---------------------------------------------------------
# Material Setup: Pastel Animal Print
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

# Output & Principled BSDF
out_node = nodes.new('ShaderNodeOutputMaterial')
out_node.location = (1100, 0)

bsdf = nodes.new('ShaderNodeBsdfPrincipled')
bsdf.location = (800, 0)
if 'Roughness' in bsdf.inputs:
    bsdf.inputs['Roughness'].default_value = 0.85

# Texture Coordinates & Mapping
tex_coord = nodes.new('ShaderNodeTexCoord')
tex_coord.location = (-900, 0)

mapping = nodes.new('ShaderNodeMapping')
mapping.location = (-700, 0)
if 'Scale' in mapping.inputs:
    mapping.inputs['Scale'].default_value = (3.5, 3.5, 3.5)

# Noise texture for organic spot deformation (animal print edges)
noise_warp = nodes.new('ShaderNodeTexNoise')
noise_warp.location = (-500, 200)
if 'Scale' in noise_warp.inputs:
    noise_warp.inputs['Scale'].default_value = 4.0
if 'Detail' in noise_warp.inputs:
    noise_warp.inputs['Detail'].default_value = 2.0

warp_scale = nodes.new('ShaderNodeVectorMath')
warp_scale.operation = 'SCALE'
warp_scale.location = (-320, 200)
if 'Scale' in warp_scale.inputs:
    warp_scale.inputs['Scale'].default_value = 0.18

vec_add = nodes.new('ShaderNodeVectorMath')
vec_add.operation = 'ADD'
vec_add.location = (-150, 100)

# Voronoi for animal print blotches
voronoi = nodes.new('ShaderNodeTexVoronoi')
voronoi.location = (50, 100)
if 'Scale' in voronoi.inputs:
    voronoi.inputs['Scale'].default_value = 4.0
if 'Randomness' in voronoi.inputs:
    voronoi.inputs['Randomness'].default_value = 0.95

# Spot Mask threshold (Distance < threshold creates blotch)
spot_mask = nodes.new('ShaderNodeMath')
spot_mask.operation = 'LESS_THAN'
spot_mask.location = (300, 250)
spot_mask.inputs[1].default_value = 0.38  # Spot radius threshold

# Color Palette Ramp for Voronoi cell colors (Pink, Lavender, Blue, Cream)
color_ramp = nodes.new('ShaderNodeValToRGB')
color_ramp.location = (300, -50)

el = color_ramp.color_ramp.elements
el[0].position = 0.0
el[0].color = (0.95, 0.68, 0.78, 1.0)  # Pastel Pink

el[1].position = 0.33
el[1].color = (0.78, 0.70, 0.92, 1.0)  # Pastel Lavender

e_blue = el.new(0.66)
e_blue.color = (0.62, 0.80, 0.94, 1.0)  # Pastel Blue

e_cream = el.new(0.90)
e_cream.color = (0.96, 0.88, 0.68, 1.0) # Pastel Cream

# Mix spot colors onto pure off-white fabric background
mix_color = nodes.new('ShaderNodeMix')
mix_color.data_type = 'RGBA'
mix_color.blend_type = 'MIX'
mix_color.location = (550, 50)

# Set base off-white color into socket A (input 4 or 'A')
if 'A' in mix_color.inputs:
    mix_color.inputs['A'].default_value = (0.96, 0.95, 0.94, 1.0)
else:
    mix_color.inputs[4].default_value = (0.96, 0.95, 0.94, 1.0)

# Subtle cloth bump micro-texture
cloth_noise = nodes.new('ShaderNodeTexNoise')
cloth_noise.location = (300, -300)
if 'Scale' in cloth_noise.inputs:
    cloth_noise.inputs['Scale'].default_value = 180.0

bump = nodes.new('ShaderNodeBump')
bump.location = (550, -300)
if 'Strength' in bump.inputs:
    bump.inputs['Strength'].default_value = 0.12
if 'Distance' in bump.inputs:
    bump.inputs['Distance'].default_value = 0.0015

# Connect node graph
link_nodes(tex_coord, 'Generated', mapping, 'Vector')
link_nodes(mapping, 'Vector', noise_warp, 'Vector')
link_nodes(noise_warp, 'Color', warp_scale, 'Vector')

link_nodes(mapping, 'Vector', vec_add, 0)
link_nodes(warp_scale, 'Vector', vec_add, 1)

link_nodes(vec_add, 'Vector', voronoi, 'Vector')

# Distance controls spot mask
link_nodes(voronoi, 'Distance', spot_mask, 0)
# Color output picks cell pastel color
link_nodes(voronoi, 'Color', color_ramp, 'Fac')

# Mix factor = spot mask
link_nodes(spot_mask, 0, mix_color, 'Factor')
link_nodes(color_ramp, 'Color', mix_color, 'B')

link_nodes(mix_color, 'Result', bsdf, 'Base Color')

link_nodes(cloth_noise, 0, bump, 'Height')
link_nodes(bump, 'Normal', bsdf, 'Normal')

link_nodes(bsdf, 'BSDF', out_node, 'Surface')

# Assign materials
blanket_obj.data.materials.append(mat)
fringe_obj.data.materials.append(mat)

# Select blanket object
bpy.context.view_layer.objects.active = blanket_obj
blanket_obj.select_set(True)
fringe_obj.select_set(True)