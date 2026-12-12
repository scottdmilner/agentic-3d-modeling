import math
import bpy

# Clear default scene
bpy.ops.wm.read_factory_settings(use_empty=True)

# Parameters for procedural globular cactus base mesh
num_ribs = 14
K = 14  # Grid dimension for quad-cap poles (14x14 grid -> 56 perimeter vertices)
n_segments = 4 * K  # 56 radial divisions around the body
n_rings = 48  # vertical ring divisions
height_scale = 1.3
radius_scale = 1.0
twist_angle = 0.42  # helical rotation from top to bottom (melon twist)

verts = []
faces = []


def get_boundary_index(ix, iy, grid_k):
    """Map perimeter vertices of a KxK quad grid to a continuous 0..4K-1 index."""
    if iy == 0:
        return ix
    elif ix == grid_k:
        return grid_k + iy
    elif iy == grid_k:
        return 3 * grid_k - ix
    elif ix == 0:
        return 4 * grid_k - iy


# 1. Generate main body ring vertices
body_verts = {}

for i in range(n_rings):
    # Parameter v goes from top rim (0.035*pi) to bottom rim (0.965*pi)
    v = math.pi * (0.035 + 0.93 * (i / (n_rings - 1)))

    # Base profile radius (globular / ovoid shape)
    r_base = radius_scale * (math.sin(v) ** 0.55)
    z = height_scale * math.cos(v)

    # Rib depth tapering toward poles
    rib_taper = math.sin(v) ** 0.75
    rib_amplitude = 0.22 * rib_taper

    # Vertical lobing undulation along ribs
    notch_freq = 28
    notch_wave = math.sin(notch_freq * v)
    notch_amp = 0.025 * rib_taper

    for j in range(n_segments):
        # Phase offset of -3pi/4 matches the square grid boundary angle mapping
        u_angle = 2.0 * math.pi * (j / n_segments) - 0.75 * math.pi

        # Twisted angle around longitudinal axis
        angle = u_angle + twist_angle * (0.5 - 0.5 * math.cos(v))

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

        px = r * math.cos(angle)
        py = r * math.sin(angle)
        # Smooth apical depression pit near top
        pz = z - 0.12 * math.exp(-((v) / 0.35) ** 2)

        idx = len(verts)
        verts.append((px, py, pz))
        body_verts[(i, j)] = idx

# 2. Body quad faces
for i in range(n_rings - 1):
    for j in range(n_segments):
        j_next = (j + 1) % n_segments
        v1 = body_verts[(i, j)]
        v2 = body_verts[(i, j_next)]
        v3 = body_verts[(i + 1, j_next)]
        v4 = body_verts[(i + 1, j)]
        faces.append([v1, v2, v3, v4])

# 3. Top Cap (100% Quad grid cap covering apical pit)
top_grid_idx = {}
for iy in range(K + 1):
    for ix in range(K + 1):
        is_boundary = ix == 0 or ix == K or iy == 0 or iy == K
        if is_boundary:
            b_idx = get_boundary_index(ix, iy, K)
            top_grid_idx[(ix, iy)] = body_verts[(0, b_idx)]
        else:
            # Map grid square [-1, 1]^2 to smooth unit disk coordinates
            gx = -1.0 + 2.0 * (ix / K)
            gy = -1.0 + 2.0 * (iy / K)
            px_c = gx * math.sqrt(1.0 - 0.5 * gy * gy)
            py_c = gy * math.sqrt(1.0 - 0.5 * gx * gx)
            r_c = math.sqrt(px_c * px_c + py_c * py_c)
            angle_c = math.atan2(py_c, px_c)

            v_c = 0.035 * math.pi * r_c
            r_base_c = radius_scale * (math.sin(v_c) ** 0.55)
            rib_taper_c = math.sin(v_c) ** 0.75
            rib_amplitude_c = 0.22 * rib_taper_c
            angle_top = angle_c + twist_angle * (0.5 - 0.5 * math.cos(v_c))
            x_rib_c = num_ribs * angle_top
            f_rib_c = (
                math.cos(x_rib_c) + 0.28 * math.cos(2.0 * x_rib_c)
            ) / 1.28

            r_top = r_base_c * (1.0 + rib_amplitude_c * f_rib_c)
            px = r_top * math.cos(angle_top)
            py = r_top * math.sin(angle_top)

            # Center apical pit depression
            pit = 0.14 * (1.0 - (r_c**1.8))
            pz = height_scale * math.cos(v_c) - pit

            idx = len(verts)
            verts.append((px, py, pz))
            top_grid_idx[(ix, iy)] = idx

for iy in range(K):
    for ix in range(K):
        v1 = top_grid_idx[(ix, iy)]
        v2 = top_grid_idx[(ix + 1, iy)]
        v3 = top_grid_idx[(ix + 1, iy + 1)]
        v4 = top_grid_idx[(ix, iy + 1)]
        faces.append([v1, v2, v3, v4])

# 4. Bottom Cap (100% Quad grid cap covering base pole)
bot_grid_idx = {}
for iy in range(K + 1):
    for ix in range(K + 1):
        is_boundary = ix == 0 or ix == K or iy == 0 or iy == K
        if is_boundary:
            b_idx = get_boundary_index(ix, iy, K)
            bot_grid_idx[(ix, iy)] = body_verts[(n_rings - 1, b_idx)]
        else:
            gx = -1.0 + 2.0 * (ix / K)
            gy = -1.0 + 2.0 * (iy / K)
            px_c = gx * math.sqrt(1.0 - 0.5 * gy * gy)
            py_c = gy * math.sqrt(1.0 - 0.5 * gx * gx)
            r_c = math.sqrt(px_c * px_c + py_c * py_c)
            angle_c = math.atan2(py_c, px_c)

            v_b = math.pi - 0.035 * math.pi * r_c
            r_base_b = radius_scale * (math.sin(v_b) ** 0.55)
            rib_taper_b = math.sin(v_b) ** 0.75
            rib_amplitude_b = 0.22 * rib_taper_b
            angle_bot = angle_c + twist_angle * (0.5 - 0.5 * math.cos(v_b))
            x_rib_b = num_ribs * angle_bot
            f_rib_b = (
                math.cos(x_rib_b) + 0.28 * math.cos(2.0 * x_rib_b)
            ) / 1.28

            r_bot = r_base_b * (1.0 + rib_amplitude_b * f_rib_b)
            px = r_bot * math.cos(angle_bot)
            py = r_bot * math.sin(angle_bot)
            pz = height_scale * math.cos(v_b)

            idx = len(verts)
            verts.append((px, py, pz))
            bot_grid_idx[(ix, iy)] = idx

for iy in range(K):
    for ix in range(K):
        v1 = bot_grid_idx[(ix, iy)]
        v2 = bot_grid_idx[(ix, iy + 1)]
        v3 = bot_grid_idx[(ix + 1, iy + 1)]
        v4 = bot_grid_idx[(ix + 1, iy)]
        faces.append([v1, v2, v3, v4])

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
