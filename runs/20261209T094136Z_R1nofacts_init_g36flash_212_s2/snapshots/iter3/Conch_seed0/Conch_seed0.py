import math
import bmesh
import bpy
from mathutils import Vector

# Clear default scene
bpy.ops.wm.read_factory_settings(use_empty=True)

# ------------------------------------------------------------------------------
# Conch Shell Geometry Math & Parameterization
# ------------------------------------------------------------------------------

def conch_point(t, v):
    """
    Parametric function generating a realistic Conch Shell.
    t in [0, 1]: along the length of the spiral (0 = apex, 1 = aperture lip)
    v in [0, 2pi]: around the cross-section
    """
    # Total spiral turns
    turns = 4.2
    theta = t * turns * 2.0 * math.pi
    
    # 1. Central Axis & Spiral Trajectory
    # Steady conical spire tapering to a sharp straight apex at top (t=0)
    if t < 0.65:
        # Monotonic linear/power growth for a perfectly conical spire apex
        r_center = 0.005 + 0.18 * (t ** 1.3)
        z_center = 0.70 - 1.45 * r_center
    else:
        # Rapid expansion for the main body whorl
        t_body = (t - 0.65) / 0.35
        r_spire_end = 0.005 + 0.18 * (0.65 ** 1.3)
        r_center = r_spire_end + 0.28 * (t_body ** 1.2)
        z_spire_end = 0.70 - 1.45 * r_spire_end
        z_center = z_spire_end - 0.38 * t_body - 0.15 * (t_body ** 2.5)

    cos_t = math.cos(theta)
    sin_t = math.sin(theta)
    
    center_pos = Vector((r_center * cos_t, r_center * sin_t, z_center))
    
    # Local radial and vertical frame vectors
    N = Vector((cos_t, sin_t, 0.0))  # Outward radial vector
    B = Vector((0.0, 0.0, 1.0))       # Upward axis vector
    
    # Base tube radius - proportioned so adjacent whorls merge tightly along sutures
    r_tube = 0.008 + 0.58 * r_center

    # Asymmetric cross-section profile (flattened towards inner columella, rounded outward)
    aspect = 1.0 + 0.18 * math.cos(v - 0.2) - 0.08 * math.sin(v)
    r = r_tube * aspect

    # 2. Prominent Sharp Shoulder Spikes / Knobs
    # Spikes occur at discrete intervals along the upper outer shoulder (v ~ pi/3)
    v_shoulder = math.pi * 0.30
    v_dist = abs(math.atan2(math.sin(v - v_shoulder), math.cos(v - v_shoulder)))
    shoulder_profile = math.exp(-((v_dist / 0.32) ** 2))
    
    knob_count = 8.0  # 8 sharp spikes per whorl turn
    knob_signal = max(0.0, math.cos(knob_count * theta)) ** 3.0
    knob_height = 0.45 * r_tube * knob_signal * shoulder_profile
    r += knob_height

    # 3. Fine Surface Cords & Axial Ribs
    # Transverse wavy spiral cords
    cords = 1.0 + 0.035 * math.cos(18.0 * v) + 0.015 * math.cos(36.0 * v)
    # Fine axial striations / ribs
    ribs = 1.0 + 0.025 * math.sin(28.0 * theta)
    r *= cords * ribs

    # 4. Wide Flared Wing-like Outer Lip (Aperture)
    if t > 0.60:
        flare_t = ((t - 0.60) / 0.40) ** 1.8
        # Lip flares outward dramatically on the outer side
        v_lip_dist = abs(math.atan2(math.sin(v - 0.1), math.cos(v - 0.1)))
        lip_profile = max(0.0, math.cos(v_lip_dist * 0.85)) ** 1.5
        flare_amount = 1.35 * r_tube * flare_t * lip_profile
        r += flare_amount

    # Compute 3D offset ring point
    offset = r * (math.cos(v) * N + math.sin(v) * B)

    # 5. Extended Siphonal Canal / Notch at Lower Extremity
    if t > 0.78:
        canal_t = ((t - 0.78) / 0.22) ** 1.6
        # Canal extends at the bottom of the aperture (v ~ -pi/2)
        v_canal_dist = abs(math.atan2(math.sin(v - (-math.pi * 0.5)), math.cos(v - (-math.pi * 0.5))))
        canal_profile = math.exp(-((v_canal_dist / 0.45) ** 2))
        
        canal_down = -0.22 * canal_t * canal_profile
        canal_out = 0.08 * canal_t * canal_profile
        offset += Vector((canal_out * cos_t, canal_out * sin_t, canal_down))

    return center_pos + offset

# ------------------------------------------------------------------------------
# Procedural Mesh Construction
# ------------------------------------------------------------------------------

mesh = bpy.data.meshes.new("ConchShellMesh")
obj = bpy.data.objects.new("ConchShell", mesh)
bpy.context.collection.objects.link(obj)

bm = bmesh.new()

Nt = 180  # Resolution along length of spiral
Nv = 48   # Resolution around tube cross-section

# Sharp apex vertex at t=0
p_apex = conch_point(0.0, 0.0)
apex_vert = bm.verts.new(p_apex)

grid = []
for i in range(1, Nt):
    t = i / (Nt - 1)
    row = []
    for j in range(Nv):
        v = (j / Nv) * 2.0 * math.pi
        pos = conch_point(t, v)
        vert = bm.verts.new(pos)
        row.append(vert)
    grid.append(row)

# Connect top apex fan
for j in range(Nv):
    j_next = (j + 1) % Nv
    bm.faces.new((apex_vert, grid[0][j_next], grid[0][j]))

# Connect quad tube grid along spiral body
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

# Center geometry origin
local_verts = [v.co for v in mesh.vertices]
center = sum(local_verts, Vector((0, 0, 0))) / len(local_verts)
for v in mesh.vertices:
    v.co -= center

# Add Modifiers for physical shell thickness and smooth organic surface
mod_solid = obj.modifiers.new(name="Solidify", type='SOLIDIFY')
mod_solid.thickness = 0.016
mod_solid.offset = -0.5
mod_solid.use_rim = True

mod_subsurf = obj.modifiers.new(name="Subdivision", type='SUBSURF')
mod_subsurf.levels = 2
mod_subsurf.render_levels = 2

# Position in 3/4 perspective view orientation
obj.rotation_euler = (math.radians(20), math.radians(-15), math.radians(35))