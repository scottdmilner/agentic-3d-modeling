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
SUBD_X = 90        # Grid divisions along X
SUBD_Y = 68        # Grid divisions along Y
THICKNESS = 0.005  # Blanket thickness

# ---------------------------------------------------------
# Blanket Main Body Creation
# ---------------------------------------------------------
mesh = bpy.data.meshes.new("BlanketMesh")
blanket_obj = bpy.data.objects.new("Blanket", mesh)
bpy.context.scene.collection.objects.link(blanket_obj)

bm = bmesh.new()

random.seed(42)

# Generate grid vertices with natural cloth undulation and rumpling
grid_verts = []
for j in range(SUBD_Y + 1):
    v_row = []
    v_fac = j / SUBD_Y
    y = (v_fac - 0.5) * HEIGHT
    for i in range(SUBD_X + 1):
        u_fac = i / SUBD_X
        x = (u_fac - 0.5) * WIDTH

        # Edge damping so edges sit close to the surface
        nx = x / (WIDTH * 0.5)
        ny = y / (HEIGHT * 0.5)
        edge_damp = math.pow(math.cos(nx * (math.pi * 0.47)), 0.35) * math.pow(math.cos(ny * (math.pi * 0.47)), 0.35)

        # Primary soft rolling folds
        z = 0.038 * math.sin(x * 2.0 + y * 1.5) * math.cos(y * 2.5 - x * 0.7)
        # Secondary rumples & wrinkles
        z += 0.016 * math.sin(x * 5.8 - y * 4.1) * math.sin(x * 2.2 + y * 5.0)
        z += 0.008 * math.cos(x * 12.0 + y * 10.0)

        # Apply edge damping
        z *= edge_damp

        # Slight fold-up lift at one of the corners
        corner_dist = math.sqrt((x - WIDTH * 0.38)**2 + (y - HEIGHT * 0.38)**2)
        if corner_dist < 0.55:
            z += (1.0 - corner_dist / 0.55) ** 2 * 0.045

        # Lateral writhing for organic wrinkles
        dx = 0.012 * math.sin(y * 4.0) * math.cos(x * 2.5) * edge_damp
        dy = 0.012 * math.cos(x * 4.5) * math.sin(y * 3.0) * edge_damp

        v = bm.verts.new((x + dx, y + dy, z))
        v_row.append(v)
    grid_verts.append(v_row)

# Create grid faces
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

# Add Solidify modifier for realistic thickness
solid_mod = blanket_obj.modifiers.new(name="Solidify", type='SOLIDIFY')
solid_mod.thickness = THICKNESS
solid_mod.offset = -1.0

# Add Subdivision Surface for soft, fluid cloth folds
subsurf_mod = blanket_obj.modifiers.new(name="Subsurf", type='SUBSURF')
subsurf_mod.levels = 2
subsurf_mod.render_levels = 2

# ---------------------------------------------------------
# Fringes / Tassels on Blanket Ends (Left and Right Edges)
# ---------------------------------------------------------
fringe_mesh = bpy.data.meshes.new("FringeMesh")
fringe_obj = bpy.data.objects.new("Fringes", fringe_mesh)
bpy.context.scene.collection.objects.link(fringe_obj)

bm_fringe = bmesh.new()

def add_tassel(bm_target, start_pos, direction, length=0.07, segments=5, radius=0.0025):
    """Generates a soft drooping tassel strand."""
    prev_ring = []
    norm_dir = direction.normalized()
    
    # Perpendicular vector for cross section
    perp = norm_dir.cross(mathutils.Vector((0, 0, 1)))
    if perp.length < 0.01:
        perp = norm_dir.cross(mathutils.Vector((0, 1, 0)))
    perp.normalize()
    binorm = norm_dir.cross(perp).normalized()

    curr_pos = start_pos.copy()
    
    for s in range(segments + 1):
        t = s / segments
        r = radius * (1.0 - 0.4 * t)
        
        # Add downward droop and curl to tassel
        offset = norm_dir * (length / segments)
        offset.z -= 0.004 * (s ** 1.3)
        offset.x += random.uniform(-0.001, 0.001)
        offset.y += random.uniform(-0.001, 0.001)
        curr_pos += offset

        # Create circle ring of 4 vertices
        ring = []
        for a in range(4):
            angle = a * (math.pi / 2.0)
            v_offset = (perp * math.cos(angle) + binorm * math.sin(angle)) * r
            v = bm_target.verts.new(curr_pos + v_offset)
            ring.append(v)

        if prev_ring:
            for a in range(4):
                next_a = (a + 1) % 4
                bm_target.faces.new((prev_ring[a], prev_ring[next_a], ring[next_a], ring[a]))
        prev_ring = ring

    # Cap end
    bm_target.faces.new(prev_ring)

# Sample edge positions for tassels along short sides (X = -WIDTH/2 and X = +WIDTH/2)
num_tassels = 60
for side in [-1, 1]:
    x_edge = side * (WIDTH * 0.5)
    for k in range(num_tassels + 1):
        y_edge = ((k / num_tassels) - 0.5) * HEIGHT * 0.98
        # Calculate surface height approx
        z_edge = 0.038 * math.sin(x_edge * 2.0 + y_edge * 1.5) * math.cos(y_edge * 2.5 - x_edge * 0.7)
        z_edge *= math.pow(math.cos(y_edge / (HEIGHT * 0.5) * (math.pi * 0.47)), 0.35) * 0.1

        pos = mathutils.Vector((x_edge, y_edge, z_edge))
        dir_vec = mathutils.Vector((side * 1.0, random.uniform(-0.15, 0.15), -0.2))
        add_tassel(bm_fringe, pos, dir_vec, length=random.uniform(0.06, 0.08))

bm_fringe.to_mesh(fringe_mesh)
bm_fringe.free()

for poly in fringe_mesh.polygons:
    poly.use_smooth = True

# ---------------------------------------------------------
# Procedural Pastel Animal Print Material Setup
# ---------------------------------------------------------
mat = bpy.data.materials.new(name="PastelAnimalPrintMaterial")
mat.use_nodes = True
nodes = mat.node_tree.nodes
links = mat.node_tree.links

nodes.clear()

def get_socket(node, is_input, identifier):
    sockets = node.inputs if is_input else node.outputs
    if isinstance(identifier, str) and identifier in sockets:
        return sockets[identifier]
    if isinstance(identifier, int) and identifier < len(sockets):
        return sockets[identifier]
    return sockets[0]

def connect(from_node, from_id, to_node, to_id):
    links.new(get_socket(from_node, False, from_id), get_socket(to_node, True, to_id))

# Material Output Node
output_node = nodes.new(type='ShaderNodeOutputMaterial')
output_node.location = (900, 0)

# Principled BSDF Node
bsdf = nodes.new(type='ShaderNodeBsdfPrincipled')
bsdf.location = (600, 0)
if 'Roughness' in bsdf.inputs:
    bsdf.inputs['Roughness'].default_value = 0.88

# Texture Coordinates & Mapping
tex_coord = nodes.new(type='ShaderNodeTexCoord')
tex_coord.location = (-800, 0)

mapping = nodes.new(type='ShaderNodeMapping')
mapping.location = (-600, 0)
if 'Scale' in mapping.inputs:
    mapping.inputs['Scale'].default_value = (2.2, 2.2, 2.2)

# Noise texture for organic distortion of Voronoi spots (gives leopard/cow blotch edges)
noise_distort = nodes.new(type='ShaderNodeTexNoise')
noise_distort.location = (-400, 200)
if 'Scale' in noise_distort.inputs:
    noise_distort.inputs['Scale'].default_value = 3.5
if 'Detail' in noise_distort.inputs:
    noise_distort.inputs['Detail'].default_value = 3.0

# Add noise distortion to Mapping output
vec_add = nodes.new(type='ShaderNodeVectorMath')
vec_add.operation = 'ADD'
vec_add.location = (-200, 100)

# Voronoi texture for animal print spot distribution
voronoi = nodes.new(type='ShaderNodeTexVoronoi')
voronoi.location = (0, 100)
if 'Scale' in voronoi.inputs:
    voronoi.inputs['Scale'].default_value = 4.5
if 'Randomness' in voronoi.inputs:
    voronoi.inputs['Randomness'].default_value = 0.92

# Multi-stop ColorRamp for pastel pink, lavender, blue, cream patches on white background
ramp = nodes.new(type='ShaderNodeValToRGB')
ramp.location = (260, 100)
ramp.color_ramp.interpolation = 'CONSTANT'

elements = ramp.color_ramp.elements
elements.remove(elements[1]) # Clear default second element

# Define pastel color stops (R, G, B, Alpha)
# Stop 0: Soft White background
elements[0].position = 0.0
elements[0].color = (0.97, 0.96, 0.94, 1.0)

# Pastel Pink patch
e1 = elements.new(0.36)
e1.color = (0.96, 0.73, 0.80, 1.0)

# White separator
e2 = elements.new(0.46)
e2.color = (0.97, 0.96, 0.94, 1.0)

# Pastel Lavender patch
e3 = elements.new(0.53)
e3.color = (0.83, 0.74, 0.94, 1.0)

# White separator
e4 = elements.new(0.63)
e4.color = (0.97, 0.96, 0.94, 1.0)

# Pastel Blue patch
e5 = elements.new(0.70)
e5.color = (0.65, 0.81, 0.93, 1.0)

# White separator
e6 = elements.new(0.79)
e6.color = (0.97, 0.96, 0.94, 1.0)

# Pastel Cream patch
e7 = elements.new(0.85)
e7.color = (0.96, 0.90, 0.74, 1.0)

# White separator
e8 = elements.new(0.93)
e8.color = (0.97, 0.96, 0.94, 1.0)

# Micro-texture noise for soft woven fabric surface bump
weave_noise = nodes.new(type='ShaderNodeTexNoise')
weave_noise.location = (0, -200)
if 'Scale' in weave_noise.inputs:
    weave_noise.inputs['Scale'].default_value = 160.0

bump = nodes.new(type='ShaderNodeBump')
bump.location = (260, -200)
if 'Strength' in bump.inputs:
    bump.inputs['Strength'].default_value = 0.15
if 'Distance' in bump.inputs:
    bump.inputs['Distance'].default_value = 0.002

# Connect Shader Node Tree safely
connect(tex_coord, 'Object', mapping, 'Vector')
connect(mapping, 'Vector', vec_add, 0)
connect(mapping, 'Vector', noise_distort, 'Vector')
connect(noise_distort, 'Color', vec_add, 1)

connect(vec_add, 'Vector', voronoi, 'Vector')
connect(voronoi, 'Distance', ramp, 'Fac')
connect(ramp, 'Color', bsdf, 'Base Color')

connect(weave_noise, 0, bump, 'Height')
connect(bump, 'Normal', bsdf, 'Normal')

connect(bsdf, 'BSDF', output_node, 'Surface')

# Assign Material to Blanket and Fringes
blanket_obj.data.materials.append(mat)
fringe_obj.data.materials.append(mat)

# Select main blanket object as active
bpy.context.view_layer.objects.active = blanket_obj
blanket_obj.select_set(True)
fringe_obj.select_set(True)
