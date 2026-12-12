import math
import bpy

# Clear default scene
bpy.ops.wm.read_factory_settings(use_empty=True)

# Parameters for procedural globular cactus base mesh
num_ribs = 14
n_segments = num_ribs * 16  # 224 horizontal radial divisions
n_rings = 140  # vertical ring divisions
height_scale = 1.3
radius_scale = 1.0
twist_angle = 0.42  # helical rotation from top to bottom (melon twist)

verts = []
faces = []

# Top apex vertex (center of apical pit)
verts.append((0.0, 0.0, height_scale - 0.14))

# Generate body ring vertices
for i in range(1, n_rings):
    v = math.pi * (i / n_rings)

    # Base profile radius (globular / ovoid shape)
    r_base = radius_scale * (math.sin(v) ** 0.58)

    # Apical depression at apex center
    pit = 0.14 * math.exp(-((v) / 0.28) ** 2)
    z = height_scale * math.cos(v) - pit

    # Rib depth tapering toward poles
    rib_taper = math.sin(v) ** 0.75
    rib_amplitude = 0.22 * rib_taper

    # Vertical lobing undulation along ribs
    notch_freq = 32
    notch_wave = math.sin(notch_freq * v)
    notch_amp = 0.03 * rib_taper

    for j in range(n_segments):
        u = 2.0 * math.pi * (j / n_segments)

        # Twisted angle around longitudinal axis
        angle = u + twist_angle * (0.5 - 0.5 * math.cos(v))

        # Rib profile: broad lobed crests and deep narrow channels
        x_rib = num_ribs * angle
        cos_1 = math.cos(x_rib)
        cos_2 = math.cos(2.0 * x_rib)
        f_rib = (cos_1 + 0.28 * cos_2) / 1.28

        # Radial modulation combining rib profile and vertical lobing
        r = r_base * (
            1.0
            + rib_amplitude * f_rib
            + notch_amp * notch_wave * (f_rib + 0.4)
        )

        px = r * math.cos(u)
        py = r * math.sin(u)
        pz = z
        verts.append((px, py, pz))

# Bottom center vertex
verts.append((0.0, 0.0, -height_scale))

# Top cap faces (triangles connecting apex vertex to first ring)
for j in range(n_segments):
    j_next = (j + 1) % n_segments
    faces.append([0, 1 + j_next, 1 + j])

# Body quad faces
for i in range(1, n_rings - 1):
    ring_start_curr = 1 + (i - 1) * n_segments
    ring_start_next = 1 + i * n_segments
    for j in range(n_segments):
        j_next = (j + 1) % n_segments
        v1 = ring_start_curr + j
        v2 = ring_start_curr + j_next
        v3 = ring_start_next + j_next
        v4 = ring_start_next + j
        faces.append([v1, v2, v3, v4])

# Bottom cap faces (triangles connecting last ring to bottom vertex)
bottom_idx = len(verts) - 1
ring_start_last = 1 + (n_rings - 2) * n_segments
for j in range(n_segments):
    j_next = (j + 1) % n_segments
    faces.append([bottom_idx, ring_start_last + j, ring_start_last + j_next])

# Create mesh and object
mesh = bpy.data.meshes.new("GlobularCactus_BaseMesh")
mesh.from_pydata(verts, [], faces)
mesh.update()

obj = bpy.data.objects.new("GlobularCactus_BaseMesh", mesh)
bpy.context.collection.objects.link(obj)

# Set active object
bpy.context.view_layer.objects.active = obj
obj.select_set(True)

# Apply smooth shading
bpy.ops.object.shade_smooth()

# Add Subdivision Surface Modifier for smooth organic curves
subsurf = obj.modifiers.new(name="Subdivision", type="SUBSURF")
subsurf.levels = 1
subsurf.render_levels = 2

# Apply Plain White Material (untextured clean geometry display)
mat = bpy.data.materials.new(name="PlainWhiteMaterial")
mat.use_nodes = True
nodes = mat.node_tree.nodes
principled = nodes.get("Principled BSDF")
if principled:
    principled.inputs["Base Color"].default_value = (0.95, 0.95, 0.95, 1.0)
    principled.inputs["Roughness"].default_value = 0.35

obj.data.materials.append(mat)