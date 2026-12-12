import math
import bmesh
import bpy
from mathutils import Vector

# 1. Clear existing scene objects
bpy.ops.object.select_all(action="SELECT")
bpy.ops.object.delete(confirm=False)

# 2. Parameters for Auger Shell (Terebra geometry)
num_turns = 14.0
u_max = num_turns * 2.0 * math.pi
Nu = 420  # Step resolution along spiral length
Nv = 32  # Step resolution around whorl section

verts = []
faces = []
uvs = []

taper_pow = 0.90
total_height = 11.5
base_radius = 1.20

# 3. Generate parametric vertices & UVs
for i in range(Nu + 1):
    t = i / Nu  # Parameter from 0 (base) to 1 (apex)
    u = t * u_max

    # Taper scale factor (1 at base, 0 at apex)
    s = (1.0 - t) ** taper_pow

    # Base aperture flaring near t = 0
    flare = 0.25 * math.exp(-t * 25.0)

    # Spiral center position
    r_center = (base_radius * s) + 0.02 + flare
    zc = total_height * (1.0 - s)

    # Radii of whorl cross section
    rr = (0.54 * s + 0.008) * (1.0 + flare * 0.8)
    rz = (0.68 * s + 0.008) * (1.0 + flare * 0.5)

    # Axial rib parameters (Terebra growth ridges)
    num_ribs = 22.0

    for j in range(Nv):
        v = (j / Nv) * 2.0 * math.pi
        cos_v = math.cos(v)
        sin_v = math.sin(v)

        # Outer surface mask (ribs strongest on outer whorl face)
        outer_mask = max(0.0, cos_v + 0.15)

        # Growth line S-curve phase
        growth_curve = 1.3 * sin_v
        rib_phase = (u * num_ribs / (2.0 * math.pi)) + growth_curve
        rib_disp = 0.048 * s * outer_mask * (math.cos(rib_phase) ** 3)

        # Sub-sutural groove (Terebral band)
        suture_indent = -0.04 * s * math.exp(-(((v - 0.72) / 0.28) ** 2))

        # Fine spiral cords
        cord_disp = 0.014 * s * math.sin(9.0 * v)

        # Total displacement
        total_disp = rib_disp + suture_indent + cord_disp

        # Local cross section position
        r_local = rr * (1.0 + total_disp) * cos_v
        z_local = rz * (1.0 + total_disp) * sin_v

        # World radial position
        r_total = r_center + r_local

        # Enforce central columella core
        min_columella_r = 0.07 * s
        if r_total < min_columella_r:
            r_total = min_columella_r

        # Siphonal canal notch adjustment at base
        siphonal_twist = 0.0
        if t < 0.03:
            siphonal_twist = -0.15 * (1.0 - t / 0.03) * max(0.0, -sin_v)

        x = r_total * math.cos(u)
        y = r_total * math.sin(u)
        z = zc + z_local + siphonal_twist

        verts.append((x, y, z))
        uvs.append((u / (2.0 * math.pi), j / Nv))

# Apex point (tip of the shell)
apex_z = total_height + 0.06
verts.append((0.0, 0.0, apex_z))
apex_idx = len(verts) - 1

# Generate Quad Faces for whorls
for i in range(Nu):
    for j in range(Nv):
        next_j = (j + 1) % Nv
        v1 = i * Nv + j
        v2 = i * Nv + next_j
        v3 = (i + 1) * Nv + next_j
        v4 = (i + 1) * Nv + j
        faces.append([v1, v2, v3, v4])

# Cap apex with triangle fan
last_row = Nu * Nv
for j in range(Nv):
    next_j = (j + 1) % Nv
    faces.append([last_row + j, last_row + next_j, apex_idx])

# 4. Create Mesh and Object
mesh = bpy.data.meshes.new("AugerShellMesh")
mesh.from_pydata(verts, [], faces)
mesh.update()

# Set smooth shading
for poly in mesh.polygons:
    poly.use_smooth = True

# Assign UV coordinates mapped along spiral growth lines
uv_layer = mesh.uv_layers.new(name="UVMap")
for poly in mesh.polygons:
    for loop_idx in poly.loop_indices:
        v_idx = mesh.loops[loop_idx].vertex_index
        if v_idx < len(uvs):
            uv_layer.data[loop_idx].uv = uvs[v_idx]
        else:
            uv_layer.data[loop_idx].uv = (num_turns, 0.5)

# Create and link object
shell_obj = bpy.data.objects.new("AugerShell", mesh)
bpy.context.collection.objects.link(shell_obj)
bpy.context.view_layer.objects.active = shell_obj
shell_obj.select_set(True)

# Add Modifiers for realism and smooth curved surfaces
solid_mod = shell_obj.modifiers.new(name="Solidify", type="SOLIDIFY")
solid_mod.thickness = 0.035
solid_mod.offset = -1.0  # Inward shell wall thickness

subsurf_mod = shell_obj.modifiers.new(name="Subsurf", type="SUBSURF")
subsurf_mod.levels = 2
subsurf_mod.render_levels = 2

# 5. Procedural Material Setup for Wavy Brown-and-Cream Pattern
def set_bsdf_input(node, name_options, val):
    for name in name_options:
        if name in node.inputs:
            node.inputs[name].default_value = val
            return

mat = bpy.data.materials.new(name="AugerShellPattern")
mat.use_nodes = True
nodes = mat.node_tree.nodes
links = mat.node_tree.links
nodes.clear()

# Material Nodes
node_coord = nodes.new("ShaderNodeTexCoord")
node_map = nodes.new("ShaderNodeMapping")
node_noise = nodes.new("ShaderNodeTexNoise")
node_vmath = nodes.new("ShaderNodeVectorMath")
node_wave = nodes.new("ShaderNodeTexWave")
node_ramp = nodes.new("ShaderNodeValToRGB")
node_bsdf = nodes.new("ShaderNodeBsdfPrincipled")
node_out = nodes.new("ShaderNodeOutputMaterial")

# Mapping Node setup
if "Scale" in node_map.inputs:
    node_map.inputs["Scale"].default_value = (1.0, 1.0, 1.0)

# Noise Node (distorts stripes to create organic wavy flammules)
node_noise.inputs["Scale"].default_value = 6.0
node_noise.inputs["Detail"].default_value = 3.0
node_noise.inputs["Distortion"].default_value = 1.2

# Add noise distortion to mapping vector
node_vmath.operation = "ADD"

# Wave Texture Node (bands running along growth lines)
node_wave.wave_type = "BANDS"
node_wave.bands_direction = "X"
node_wave.inputs["Scale"].default_value = 18.0  # Stripe frequency along spiral
node_wave.inputs["Distortion"].default_value = 2.2
node_wave.inputs["Detail"].default_value = 2.0
node_wave.inputs["Detail Scale"].default_value = 1.0

# ColorRamp safely configured without full element removal
ramp = node_ramp.color_ramp
ramp.interpolation = "EASE"

stops = [
    (0.00, (0.95, 0.90, 0.82, 1.0)),  # Ivory/Cream
    (0.28, (0.88, 0.78, 0.64, 1.0)),  # Light Warm Tan
    (0.42, (0.52, 0.30, 0.15, 1.0)),  # Chestnut Brown
    (0.56, (0.22, 0.09, 0.04, 1.0)),  # Deep Dark Brown
    (0.70, (0.45, 0.24, 0.11, 1.0)),  # Amber Brown
    (0.85, (0.92, 0.86, 0.76, 1.0)),  # Cream
]

while len(ramp.elements) < len(stops):
    ramp.elements.new(0.0)
while len(ramp.elements) > len(stops):
    ramp.elements.remove(ramp.elements[-1])

for elem, (pos, col) in zip(ramp.elements, stops):
    elem.position = pos
    elem.color = col

# Surface Shader Settings
set_bsdf_input(node_bsdf, ["Roughness"], 0.22)  # Semi-polished organic porcelain sheen
set_bsdf_input(node_bsdf, ["Subsurface Weight", "Subsurface"], 0.05)
set_bsdf_input(node_bsdf, ["Specular IOR Level", "Specular"], 0.6)

# Node Connections
links.new(node_coord.outputs["UV"], node_map.inputs["Vector"])
links.new(node_map.outputs["Vector"], node_vmath.inputs[0])
links.new(node_noise.outputs["Color"], node_vmath.inputs[1])
links.new(node_vmath.outputs["Vector"], node_wave.inputs["Vector"])
links.new(node_wave.outputs["Color"], node_ramp.inputs["Fac"])
links.new(node_ramp.outputs["Color"], node_bsdf.inputs["Base Color"])
links.new(node_bsdf.outputs["BSDF"], node_out.inputs["Surface"])

# Attach Material to Object
shell_obj.data.materials.append(mat)

# 6. Orient and center at origin for presentation
shell_obj.rotation_euler = (math.radians(15), math.radians(-25), math.radians(35))
bpy.context.view_layer.update()

# Programmatically center geometry at origin
bbox = [shell_obj.matrix_world @ Vector(corner) for corner in shell_obj.bound_box]
centroid = sum(bbox, Vector()) / len(bbox)
shell_obj.location = shell_obj.location - centroid