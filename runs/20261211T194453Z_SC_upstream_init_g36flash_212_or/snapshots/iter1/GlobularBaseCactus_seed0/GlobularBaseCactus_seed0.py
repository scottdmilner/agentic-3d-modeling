import math
import bpy

# Clear existing scene
bpy.ops.wm.read_factory_settings(use_empty=True)

# Parameters for globular cactus base mesh
num_ribs = 13
segments_per_rib = 12
n_segments = num_ribs * segments_per_rib  # 156 radial divisions
n_rings = 100  # vertical rings

radius_scale = 1.15
height_scale = 1.25
twist_total = 0.38  # subtle melon twist angle along length
num_lobes_vert = 18  # lobed undulations along each rib

verts = []
faces = []

# Generate body vertices
for i in range(n_rings + 1):
    v = math.pi * (i / n_rings)  # 0 at top, pi at bottom

    # Smooth spherical/ovoid base profile
    sin_v = math.sin(v)
    cos_v = math.cos(v)
    r_base = radius_scale * (sin_v ** 0.82)
    z = height_scale * cos_v

    # Smooth taper factor for ribs so they zero out gracefully at poles
    rib_taper = sin_v ** 1.3

    # Longitudinal twist along Z
    twist = twist_total * (0.5 - 0.5 * cos_v)

    # Vertical lobing undulation along rib crests
    lobe_wave = math.sin(num_lobes_vert * v)

    for j in range(n_segments):
        u = 2.0 * math.pi * (j / n_segments)
        angle = u + twist

        # Rib profile: rounded crests and defined furrows
        x_rib = num_ribs * angle
        f_rib = (math.cos(x_rib) - 0.22 * math.cos(2.0 * x_rib)) / 1.22

        # Combine base radius, rib profile, and lobed crests
        r_disp = (0.20 * f_rib + 0.035 * lobe_wave * (f_rib + 0.3)) * rib_taper
        r = max(0.0, r_base + r_disp)

        px = r * math.cos(u)
        py = r * math.sin(u)
        pz = z
        verts.append((px, py, pz))

# Pole vertices
top_pole_idx = len(verts)
verts.append((0.0, 0.0, height_scale))

bottom_pole_idx = len(verts)
verts.append((0.0, 0.0, -height_scale))

# Top cap faces (connecting top ring i=0 to top pole)
for j in range(n_segments):
    j_next = (j + 1) % n_segments
    faces.append([top_pole_idx, j, j_next])

# Body quads
for i in range(n_rings):
    r1 = i * n_segments
    r2 = (i + 1) * n_segments
    for j in range(n_segments):
        j_next = (j + 1) % n_segments
        faces.append([r1 + j, r1 + j_next, r2 + j_next, r2 + j])

# Bottom cap faces (connecting last ring i=n_rings to bottom pole)
last_ring_start = n_rings * n_segments
for j in range(n_segments):
    j_next = (j + 1) % n_segments
    faces.append([bottom_pole_idx, last_ring_start + j_next, last_ring_start + j])

# Build mesh object
mesh = bpy.data.meshes.new("GlobularCactusMesh")
mesh.from_pydata(verts, [], faces)
mesh.update()

obj = bpy.data.objects.new("GlobularCactus", mesh)
bpy.context.collection.objects.link(obj)

bpy.context.view_layer.objects.active = obj
obj.select_set(True)

# Smooth shading
bpy.ops.object.shade_smooth()

# Subdivision Surface Modifier for organic curvature
subsurf = obj.modifiers.new(name="Subdivision", type="SUBSURF")
subsurf.levels = 1
subsurf.render_levels = 2

# Plain White Untextured Material
mat = bpy.data.materials.new(name="PlainWhite")
mat.use_nodes = True
nodes = mat.node_tree.nodes
principled = nodes.get("Principled BSDF")
if principled:
    principled.inputs["Base Color"].default_value = (0.92, 0.92, 0.92, 1.0)
    principled.inputs["Roughness"].default_value = 0.3

obj.data.materials.append(mat)