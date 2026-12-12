import math
import bmesh
import bpy
from mathutils import Vector

# Clear existing scene objects
if bpy.context.object and bpy.context.object.mode != "OBJECT":
    bpy.ops.object.mode_set(mode="OBJECT")
bpy.ops.object.select_all(action="SELECT")
bpy.ops.object.delete(use_global=False)

# Parameters for Auger Shell geometry
TURNS = 14.0
HEIGHT = 9.5
BASE_RADIUS = 1.25
S_STEPS = 360  # Vertical / spiral resolution
A_STEPS = 24  # Profile cross-section resolution
INNER_STEPS = 40  # Aperture / inner columella resolution

verts = []
faces = []

# Top apex tip vertex
verts.append(Vector((0.0, 0.0, HEIGHT + 0.18)))

# 1. Generate outer spiral whorls
for i in range(S_STEPS + 1):
    s_frac = i / S_STEPS
    s = 0.006 + 0.994 * s_frac  # Taper parameter from tip (0) to base (1)

    # Power taper for elongated cone profile
    t = math.pow(s, 0.88)

    # Central spiral trajectory
    phi = 2.0 * math.pi * TURNS * s
    zc = HEIGHT * (1.0 - s)
    rc = BASE_RADIUS * t

    # Outer whorl radius
    rw = 0.45 * BASE_RADIUS * math.pow(s, 0.86)

    for j in range(A_STEPS):
        alpha = 2.0 * math.pi * j / A_STEPS

        # Axial wavy growth lines / ribs
        rib_slant = 1.6 * math.sin(alpha)
        n_ribs = 18.0
        rib_phase = n_ribs * phi + rib_slant
        rib_strength = min(1.0, s / 0.06)
        rib_disp = (
            0.048
            * rw
            * math.sin(rib_phase)
            * rib_strength
            * (0.6 + 0.4 * math.cos(alpha))
        )

        # Fine horizontal striae
        striae_disp = 0.014 * rw * math.cos(5.0 * alpha)

        # Presutural groove near upper edge of each whorl
        presutural = -0.038 * rw * math.exp(-pow((alpha - 1.2) / 0.4, 2))

        total_disp = rib_disp + striae_disp + presutural

        # Asymmetric profile shaping for realistic whorl overlap
        r_factor = 1.0 + 0.14 * math.cos(alpha) - 0.06 * math.cos(2 * alpha)
        z_factor = 1.06 + 0.08 * math.sin(alpha)

        local_r = (rw + total_disp) * math.cos(alpha) * r_factor
        local_z = (rw + total_disp) * math.sin(alpha) * z_factor

        # Flare lower lip near aperture
        if s > 0.91:
            ap_t = (s - 0.91) / 0.09
            if math.cos(alpha) > -0.3:
                local_r += 0.28 * BASE_RADIUS * ap_t * math.sin(alpha)
                local_z -= 0.16 * BASE_RADIUS * ap_t

        r_total = rc + local_r
        if r_total < 0.001:
            r_total = 0.001

        x = r_total * math.cos(phi)
        y = r_total * math.sin(phi)
        z = zc + local_z

        verts.append(Vector((x, y, z)))

# 2. Generate inner aperture cavity and columella pillar
for k in range(1, INNER_STEPS + 1):
    t_in = k / INNER_STEPS
    rc_in = BASE_RADIUS * (1.0 - 0.78 * t_in)
    rw_in = 0.45 * BASE_RADIUS * (1.0 - 0.70 * t_in)
    phi_in = 2.0 * math.pi * TURNS + 0.45 * math.pi * t_in
    zc_in = -0.15 * BASE_RADIUS * (1.0 - t_in) + 0.75 * BASE_RADIUS * t_in

    for j in range(A_STEPS):
        alpha = 2.0 * math.pi * j / A_STEPS

        local_r = 0.65 * rw_in * math.cos(alpha)
        local_z = 0.65 * rw_in * math.sin(alpha)

        r_tot = rc_in + local_r
        if r_tot < 0.005:
            r_tot = 0.005

        x = r_tot * math.cos(phi_in)
        y = r_tot * math.sin(phi_in)
        z = zc_in + local_z

        verts.append(Vector((x, y, z)))

# 3. Construct mesh topology
# Apex fan
for j in range(A_STEPS):
    j_next = (j + 1) % A_STEPS
    faces.append((0, 1 + j, 1 + j_next))

# Main body grid faces (outer shell + inner aperture)
TOTAL_RINGS = S_STEPS + INNER_STEPS
for i in range(TOTAL_RINGS):
    ring_curr = 1 + i * A_STEPS
    ring_next = 1 + (i + 1) * A_STEPS

    for j in range(A_STEPS):
        j_next = (j + 1) % A_STEPS
        v0 = ring_curr + j
        v1 = ring_next + j
        v2 = ring_next + j_next
        v3 = ring_curr + j_next
        faces.append((v0, v1, v2, v3))

# Bottom inner cap
bottom_cap_idx = len(verts)
verts.append(Vector((0.0, 0.0, 0.55 * BASE_RADIUS)))
last_ring = 1 + TOTAL_RINGS * A_STEPS
for j in range(A_STEPS):
    j_next = (j + 1) % A_STEPS
    faces.append((bottom_cap_idx, last_ring + j_next, last_ring + j))

# Build mesh and object
mesh = bpy.data.meshes.new("AugerShellMesh")
mesh.from_pydata(verts, [], faces)
mesh.update()

obj = bpy.data.objects.new("AugerShell", mesh)
bpy.context.collection.objects.link(obj)

bpy.context.view_layer.objects.active = obj
obj.select_set(True)

# Smooth shading
for poly in mesh.polygons:
    poly.use_smooth = True

# Add Subdivision Surface modifier for smooth spiral curves
subsurf = obj.modifiers.new(name="Subdivision", type="SUBSURF")
subsurf.levels = 2
subsurf.render_levels = 2

# Procedural material with brown-and-cream wavy spiral growth patterns
mat = bpy.data.materials.new(name="AugerShell_Pattern")
mat.use_nodes = True
nodes = mat.node_tree.nodes
links = mat.node_tree.links

nodes.clear()

node_out = nodes.new(type="ShaderNodeOutputMaterial")
node_bsdf = nodes.new(type="ShaderNodeBsdfPrincipled")
if "Roughness" in node_bsdf.inputs:
    node_bsdf.inputs["Roughness"].default_value = 0.32

node_texcoord = nodes.new(type="ShaderNodeTexCoord")
node_mapping = nodes.new(type="ShaderNodeMapping")
node_mapping.inputs["Scale"].default_value = (1.0, 1.0, 3.8)

node_wave = nodes.new(type="ShaderNodeTexWave")
node_wave.wave_type = "RINGS"
node_wave.rings_direction = "Z"
node_wave.inputs["Scale"].default_value = 4.2
node_wave.inputs["Distortion"].default_value = 3.5
node_wave.inputs["Detail"].default_value = 4.0
node_wave.inputs["Detail Scale"].default_value = 1.8

node_ramp = nodes.new(type="ShaderNodeValToRGB")
ramp = node_ramp.color_ramp
ramp.interpolation = "LINEAR"

# Brown and cream band colors
ramp.elements[0].position = 0.0
ramp.elements[0].color = (0.22, 0.12, 0.06, 1.0)  # Dark brown

elem1 = ramp.elements.new(0.32)
elem1.color = (0.45, 0.27, 0.14, 1.0)  # Warm chestnut brown

elem2 = ramp.elements.new(0.58)
elem2.color = (0.78, 0.62, 0.44, 1.0)  # Soft tan

ramp.elements[-1].position = 0.83
ramp.elements[-1].color = (0.95, 0.90, 0.82, 1.0)  # Ivory / cream

# Connect shader nodes
links.new(node_texcoord.outputs["Generated"], node_mapping.inputs["Vector"])
links.new(node_mapping.outputs["Vector"], node_wave.inputs["Vector"])
links.new(node_wave.outputs["Color"], node_ramp.inputs["Factor"])

if "Base Color" in node_bsdf.inputs:
    links.new(node_ramp.outputs["Color"], node_bsdf.inputs["Base Color"])

links.new(node_bsdf.outputs["BSDF"], node_out.inputs["Surface"])

obj.data.materials.append(mat)

# Position and orient to display from a three-quarter perspective
obj.rotation_euler = (math.radians(18), math.radians(-10), math.radians(35))
bpy.ops.object.origin_set(type="ORIGIN_GEOMETRY", center="BOUNDS")
obj.location = Vector((0.0, 0.0, 0.0))
