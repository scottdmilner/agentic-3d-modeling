import math
import bmesh
import bpy
from mathutils import Vector

# Clear default scene
bpy.ops.wm.read_factory_settings(use_empty=True)

# ------------------------------------------------------------------------------
# Parametric Helicospiral Shell Surface Calculation
# ------------------------------------------------------------------------------

def get_conch_point(u, v):
    """Calculates 3D vertex position for parameter u in [0, 1] along spiral

    and v in [0, 2*pi] around cross-section. Recreates iconic Queen Conch form:
    compact tapering spire with sharp shoulder spikes, bulbous body whorl,
    broad flared outer lip wing, stromboid notch, and curved siphonal canal.
    """
    turns = 3.8
    theta = u * turns * 2.0 * math.pi

    # Helical central axis trajectory (compact conical spire into body whorl)
    z_center = 1.35 * math.pow(1.0 - u, 0.88) - 0.25 * u
    r_center = 0.012 + 0.48 * math.pow(u, 1.38)

    cx = r_center * math.cos(theta)
    cy = r_center * math.sin(theta)
    cz = z_center

    # Approximate local tangent vector along central curve
    dr_du = 0.48 * 1.38 * math.pow(max(u, 1e-4), 0.38)
    dtheta_du = turns * 2.0 * math.pi
    dz_du = -1.35 * 0.88 * math.pow(max(1.0 - u, 1e-4), -0.12) - 0.25

    tx = dr_du * math.cos(theta) - r_center * math.sin(theta) * dtheta_du
    ty = dr_du * math.sin(theta) + r_center * math.cos(theta) * dtheta_du
    tz = dz_du

    tangent = Vector((tx, ty, tz)).normalized()
    radial = Vector((math.cos(theta), math.sin(theta), 0.1)).normalized()

    # Local normal N orthogonal to tangent
    normal = (radial - radial.dot(tangent) * tangent).normalized()
    binormal = tangent.cross(normal).normalized()

    # Tube cross-section base radius
    r_tube = 0.008 + 0.34 * math.pow(u, 1.25)

    cos_v = math.cos(v)
    sin_v = math.sin(v)

    # Base section asymmetry: flattened on columella side, rounded on outer side
    r_section = r_tube * (1.0 + 0.18 * cos_v - 0.12 * sin_v)

    # --- 1. Crisp & Distinct Shoulder Spines / Knobs ---
    v_shoulder = math.pi * 0.30
    v_diff_s = math.atan2(math.sin(v - v_shoulder), math.cos(v - v_shoulder))
    shoulder_mask = math.exp(-((v_diff_s / 0.28) ** 2))

    # Discrete conical spikes at regular spiral intervals
    spike_freq = 6.0
    spike_signal = math.pow(max(0.0, math.sin(spike_freq * theta - 0.15)), 3.5)
    spike_height = 0.52 * r_tube * math.pow(u, 0.85) * spike_signal * shoulder_mask

    # --- 2. Surface Wavy Ridges (Spiral Cords & Axial Growth Ribs) ---
    spiral_cords = 0.038 * math.sin(24.0 * v) + 0.018 * math.sin(48.0 * v)
    axial_ribs = 0.028 * math.sin(12.0 * theta)

    r_total = r_section * (1.0 + spiral_cords + axial_ribs) + spike_height

    # Radial displacement in local profile plane
    disp = r_total * (cos_v * normal + sin_v * binormal)

    # --- 3. Broad Flared Wing & Aperture Outer Lip ---
    if u > 0.68:
        u_flare = (u - 0.68) / 0.32

        # Lip flare affects outward-facing side of final body whorl
        v_lip_center = 0.15 * math.pi
        v_diff_l = math.atan2(math.sin(v - v_lip_center), math.cos(v - v_lip_center))
        lip_mask = math.exp(-((v_diff_l / 1.15) ** 2))

        flare_mag = math.pow(u_flare, 1.6) * r_tube * 3.2 * lip_mask
        wing_dir = (normal * 0.80 - tangent * 0.55 + binormal * 0.25).normalized()

        # Stromboid notch near lower edge of flared outer lip
        v_notch_diff = math.atan2(math.sin(v - (-0.32 * math.pi)), math.cos(v - (-0.32 * math.pi)))
        notch_mask = math.exp(-((v_notch_diff / 0.32) ** 2)) * math.exp(-(((u_flare - 0.68) / 0.22) ** 2))
        notch_depth = 0.45 * flare_mag * notch_mask

        disp += wing_dir * (flare_mag - notch_depth)

    # --- 4. Siphonal Canal Base Curve ---
    if u > 0.82:
        u_canal = (u - 0.82) / 0.18
        v_canal_diff = math.atan2(math.sin(v - (1.45 * math.pi)), math.cos(v - (1.45 * math.pi)))
        canal_mask = math.exp(-((v_canal_diff / 0.65) ** 2))
        canal_bend = Vector((0.15 * (u_canal ** 1.8), -0.06 * (u_canal ** 1.8), -0.38 * (u_canal ** 1.8)))
        disp += canal_bend * canal_mask

    return Vector((cx, cy, cz)) + disp

# ------------------------------------------------------------------------------
# Mesh Generation
# ------------------------------------------------------------------------------

mesh = bpy.data.meshes.new("ConchShellMesh")
obj = bpy.data.objects.new("ConchShell", mesh)
bpy.context.collection.objects.link(obj)

bm = bmesh.new()

Nt = 180  # Resolution along spiral
Nv = 48   # Resolution around cross-section

# Apex tip vertex
p0 = get_conch_point(0.0, 0.0)
apex_vert = bm.verts.new(p0)

grid = []
for i in range(1, Nt):
    u = i / (Nt - 1)
    row = []
    for j in range(Nv):
        v = (j / Nv) * 2.0 * math.pi
        pos = get_conch_point(u, v)
        vert = bm.verts.new(pos)
        row.append(vert)
    grid.append(row)

# Connect apex triangle fan
for j in range(Nv):
    j_next = (j + 1) % Nv
    bm.faces.new((apex_vert, grid[0][j_next], grid[0][j]))

# Connect main quad mesh
for i in range(len(grid) - 1):
    for j in range(Nv):
        j_next = (j + 1) % Nv
        v1 = grid[i][j]
        v2 = grid[i][j_next]
        v3 = grid[i + 1][j_next]
        v4 = grid[i + 1][j]
        bm.faces.new((v1, v2, v3, v4))

bm.to_mesh(mesh)
bm.free()

# Make normals consistent and set smooth shading
bpy.ops.object.select_all(action='DESELECT')
obj.select_set(True)
bpy.context.view_layer.objects.active = obj

bpy.ops.object.mode_set(mode='EDIT')
bpy.ops.mesh.select_all(action='SELECT')
bpy.ops.mesh.normals_make_consistent(inside=False)
bpy.ops.object.mode_set(mode='OBJECT')

for poly in mesh.polygons:
    poly.use_smooth = True

# Center object geometry
local_verts = [v.co for v in mesh.vertices]
center = sum(local_verts, Vector((0, 0, 0))) / len(local_verts)
for v in mesh.vertices:
    v.co -= center

# Add Modifiers for physical shell wall thickness and smooth organic curvature
mod_solid = obj.modifiers.new(name="Solidify", type='SOLIDIFY')
mod_solid.thickness = 0.022
mod_solid.offset = -0.5
mod_solid.use_rim = True

mod_subsurf = obj.modifiers.new(name="Subdivision", type='SUBSURF')
mod_subsurf.levels = 2
mod_subsurf.render_levels = 2

# Position in a clear three-quarter perspective view
obj.rotation_euler = (math.radians(20), math.radians(-30), math.radians(35))

# ------------------------------------------------------------------------------
# Procedural Material: Brown-and-Cream Undulating Surface Pattern
# ------------------------------------------------------------------------------

mat = bpy.data.materials.new(name="ConchMaterial")
mat.use_nodes = True
nodes = mat.node_tree.nodes
links = mat.node_tree.links
nodes.clear()

node_out = nodes.new("ShaderNodeOutputMaterial")
node_bsdf = nodes.new("ShaderNodeBsdfPrincipled")
links.new(node_bsdf.outputs["BSDF"], node_out.inputs["Surface"])

node_coord = nodes.new("ShaderNodeTexCoord")
node_mapping = nodes.new("ShaderNodeMapping")
node_mapping.inputs["Scale"].default_value = (2.2, 2.2, 3.5)
links.new(node_coord.outputs["Object"], node_mapping.inputs["Vector"])

# Noise distortion for irregular organic pattern
node_noise = nodes.new("ShaderNodeTexNoise")
node_noise.inputs["Scale"].default_value = 5.0
node_noise.inputs["Detail"].default_value = 4.0
node_noise.inputs["Distortion"].default_value = 1.2
links.new(node_mapping.outputs["Vector"], node_noise.inputs["Vector"])

# Wave Texture for organic banding
node_wave = nodes.new("ShaderNodeTexWave")
node_wave.wave_type = 'RINGS'
node_wave.rings_direction = 'Z'
node_wave.inputs["Scale"].default_value = 7.5
node_wave.inputs["Distortion"].default_value = 5.5
node_wave.inputs["Detail"].default_value = 3.0
links.new(node_noise.outputs["Color"], node_wave.inputs["Vector"])

# Color Ramp: Irregular brown-and-cream palette
node_ramp = nodes.new("ShaderNodeValToRGB")
ramp = node_ramp.color_ramp
ramp.elements[0].position = 0.0
ramp.elements[0].color = (0.16, 0.07, 0.03, 1.0)   # Deep chestnut brown

ramp.elements.new(0.28)
ramp.elements[1].color = (0.44, 0.20, 0.08, 1.0)   # Reddish-orange brown

ramp.elements.new(0.52)
ramp.elements[2].color = (0.76, 0.54, 0.33, 1.0)   # Warm tan / ochre

ramp.elements.new(0.78)
ramp.elements[3].color = (0.95, 0.89, 0.80, 1.0)   # Soft cream / ivory

links.new(node_wave.outputs["Color"], node_ramp.inputs["Fac"])
links.new(node_ramp.outputs["Color"], node_bsdf.inputs["Base Color"])

# Roughness and surface bump for subtle ridges
node_bsdf.inputs["Roughness"].default_value = 0.32

node_bump = nodes.new("ShaderNodeBump")
node_bump.inputs["Strength"].default_value = 0.12
links.new(node_wave.outputs["Color"], node_bump.inputs["Height"])
links.new(node_bump.outputs["Normal"], node_bsdf.inputs["Normal"])

# Assign material to object
obj.data.materials.append(mat)
