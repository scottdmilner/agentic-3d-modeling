import math
import bmesh
import bpy
from mathutils import Vector

# Clear default scene
bpy.ops.wm.read_factory_settings(use_empty=True)

# ------------------------------------------------------------------------------
# Parametric Helicospiral Math for Conch Shell
# ------------------------------------------------------------------------------

def shell_path(t):
    """Calculates the central spiral axis position at parameter t in [0, 1]."""
    turns = 3.2
    theta = t * turns * 2.0 * math.pi
    
    # Height profile: tapering spire at top (t=0) down to base siphonal tip (t=1)
    z = 1.3 * (1.0 - (t**0.85)) - 0.35 * (t**3)
    
    # Radius from central Z-axis
    r_center = 0.01 + 0.52 * (t**1.45) + 0.15 * (t**3.2)
    
    x = r_center * math.cos(theta)
    y = r_center * math.sin(theta)
    return Vector((x, y, z)), theta

def get_frame(t, dt=1e-4):
    """Computes local coordinate frame (Tangent, Normal, Binormal) along the spiral."""
    p0, theta0 = shell_path(t)
    t_next = min(1.0, t + dt)
    t_prev = max(0.0, t - dt)
    p1, _ = shell_path(t_next)
    p_prev, _ = shell_path(t_prev)

    T = p1 - p_prev
    if T.length_squared < 1e-9:
        T = Vector((0, 0, -1))
    else:
        T = T.normalized()

    radial = Vector((math.cos(theta0), math.sin(theta0), 0.15))
    if radial.length_squared > 1e-9:
        radial = radial.normalized()
    else:
        radial = Vector((1, 0, 0))

    N = radial - radial.dot(T) * T
    if N.length_squared < 1e-9:
        N = Vector((1, 0, 0))
    else:
        N = N.normalized()

    B = T.cross(N).normalized()
    return p0, T, N, B, theta0

def cross_section(t, v, theta):
    """Computes cross-sectional radius with ridges, shoulder knobs, and flared lip."""
    r_tube = 0.008 + 0.36 * (t**1.3)

    # Base asymmetric cross-section shape
    aspect_n = 1.0 + 0.22 * math.cos(v - 0.3)
    aspect_b = 0.82 + 0.18 * math.sin(v)
    r = r_tube * math.sqrt((aspect_n * math.cos(v))**2 + (aspect_b * math.sin(v))**2)

    # 1. Wavy spiral ridges (transverse surface cords)
    ridge_wavy = 1.0 + 0.045 * math.sin(20 * v) + 0.02 * math.cos(40 * v)
    r *= ridge_wavy

    # 2. Longitudinal wavy ribs
    rib_freq = 13.0
    rib_wave = 0.04 * math.sin(rib_freq * theta) * (t**0.7)
    r *= (1.0 + rib_wave)

    # 3. Prominent shoulder knobs/spines along the spire and body whorl
    v_shoulder = math.pi * 0.32
    v_dist = abs(math.atan2(math.sin(v - v_shoulder), math.cos(v - v_shoulder)))
    shoulder_profile = math.exp(-((v_dist / 0.4)**2))
    knob_signal = max(0.0, math.sin(rib_freq * theta))**2.2
    knob_height = 0.38 * (t**1.1) * r_tube * knob_signal * shoulder_profile
    r += knob_height

    # 4. Wide flared aperture lip near the base
    if t > 0.72:
        flare_factor = ((t - 0.72) / 0.28)**2
        lip_angle_weight = max(0.0, math.cos(v - 0.2))**1.4
        r += flare_factor * r_tube * 0.95 * lip_angle_weight

    # 5. Extension for siphonal canal
    if t > 0.85:
        canal_factor = (t - 0.85) / 0.15
        v_bottom = -math.pi * 0.45
        v_b_dist = abs(math.atan2(math.sin(v - v_bottom), math.cos(v - v_bottom)))
        canal_weight = math.exp(-((v_b_dist / 0.55)**2))
        r += canal_factor * r_tube * 0.4 * canal_weight

    return r

# ------------------------------------------------------------------------------
# Mesh Generation
# ------------------------------------------------------------------------------

mesh = bpy.data.meshes.new("ConchShellMesh")
obj = bpy.data.objects.new("ConchShell", mesh)
bpy.context.collection.objects.link(obj)

bm = bmesh.new()

Nt = 150  # Steps along spiral length
Nv = 40   # Steps around cross-section

p0_apex, _, _, _, _ = get_frame(0.0)
apex_vert = bm.verts.new(p0_apex)

grid = []
for i in range(1, Nt):
    t = i / (Nt - 1)
    row = []
    p0, T, N, B, theta = get_frame(t)

    for j in range(Nv):
        v = (j / Nv) * 2.0 * math.pi
        r = cross_section(t, v, theta)
        offset = r * (math.cos(v) * N + math.sin(v) * B)
        
        # Bend siphonal canal downward at the end
        if t > 0.8:
            bend_factor = ((t - 0.8) / 0.2)**2.0
            offset += Vector((0.14 * bend_factor, -0.04 * bend_factor, -0.22 * bend_factor))
            
        pos = p0 + offset
        vert = bm.verts.new(pos)
        row.append(vert)
    grid.append(row)

# Connect apex triangle fan
for j in range(Nv):
    j_next = (j + 1) % Nv
    bm.faces.new((apex_vert, grid[0][j_next], grid[0][j]))

# Connect tube quads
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

# Recalculate normals and smooth shading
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

# Add Modifiers for physical thickness and smooth organic curve
mod_solid = obj.modifiers.new(name="Solidify", type='SOLIDIFY')
mod_solid.thickness = 0.025
mod_solid.offset = -0.5
mod_solid.use_rim = True

mod_subsurf = obj.modifiers.new(name="Subdivision", type='SUBSURF')
mod_subsurf.levels = 2
mod_subsurf.render_levels = 2

# Position in a clear 3/4 perspective view orientation
obj.rotation_euler = (math.radians(15), math.radians(-25), math.radians(40))

# ------------------------------------------------------------------------------
# Procedural Material: Brown-and-Cream Undulating Pattern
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

# Noise distortion for irregular undulating pattern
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

# Material roughness & subtle bump map for surface ridges
node_bsdf.inputs["Roughness"].default_value = 0.32

node_bump = nodes.new("ShaderNodeBump")
node_bump.inputs["Strength"].default_value = 0.12
links.new(node_wave.outputs["Color"], node_bump.inputs["Height"])
links.new(node_bump.outputs["Normal"], node_bsdf.inputs["Normal"])

# Assign material to object
obj.data.materials.append(mat)