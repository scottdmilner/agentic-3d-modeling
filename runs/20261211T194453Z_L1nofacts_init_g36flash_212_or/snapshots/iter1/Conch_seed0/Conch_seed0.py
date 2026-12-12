import math
import bmesh
import bpy
from mathutils import Vector

# Clear default scene
bpy.ops.wm.read_factory_settings(use_empty=True)

# ------------------------------------------------------------------------------
# Conch Shell Parametric Surface Generator
# ------------------------------------------------------------------------------

def get_shell_vertex(theta, phi, theta_max):
    """Calculates 3D surface point for shell spiral parameter theta and cross-section phi."""
    t_norm = theta / theta_max
    
    # Exponential growth factor for logarithmic spiral
    scale = 0.025 + 0.035 * math.exp(0.148 * theta)
    
    # Central spiral axis parameters
    r_axis = 0.58 * scale
    z_center = -0.98 * scale
    
    center = Vector((r_axis * math.cos(theta), r_axis * math.sin(theta), z_center))
    
    # Local coordinate frame
    rad_dir = Vector((math.cos(theta), math.sin(theta), 0.0)).normalized()
    tan_dir = Vector((-math.sin(theta), math.cos(theta), 0.12)).normalized()
    up_dir = Vector((0.0, 0.0, 1.0))
    
    # Cross-section radii (outer envelope)
    rx = scale * 1.15
    rz = scale * 1.45
    
    # Asymmetric profile: inner side flattened toward central columella
    inward_factor = 1.0 - 0.22 * math.exp(-((phi - math.pi)**2) / 1.2)
    local_r = math.sqrt((rx * math.cos(phi))**2 + (rz * math.sin(phi))**2) * inward_factor
    
    # 1. Wavy spiral ridges / cords across surface
    ridge_cords = 1.0 + 0.038 * math.sin(24.0 * phi) + 0.018 * math.sin(48.0 * phi)
    local_r *= ridge_cords
    
    # 2. Shoulder Knobs / Spines along the spire and body whorl
    phi_shoulder = 0.34 * math.pi
    d_phi_shoulder = math.atan2(math.sin(phi - phi_shoulder), math.cos(phi - phi_shoulder))
    shoulder_w = math.exp(-((d_phi_shoulder / 0.36)**2))
    
    spine_freq = 6.0
    spine_signal = (max(0.0, math.sin(spine_freq * theta - 0.4))) ** 3.8
    spine_height = 0.72 * scale * spine_signal * shoulder_w
    local_r += spine_height
    
    # 3. Wide Flared Aperture Lip near the base (theta near theta_max)
    if t_norm > 0.68:
        f_t = (t_norm - 0.68) / 0.32
        flare_growth = f_t ** 2.2
        
        d_phi_lip = math.atan2(math.sin(phi - 0.1 * math.pi), math.cos(phi - 0.1 * math.pi))
        lip_w = math.exp(-((d_phi_lip / 0.82)**2))
        
        flare_out = 1.85 * scale * flare_growth * lip_w
        local_r += flare_out
    
    # 4. Siphonal Canal Extension (bottom of whorl, phi near -0.45*pi)
    if t_norm > 0.62:
        f_can = (t_norm - 0.62) / 0.38
        d_phi_can = math.atan2(math.sin(phi - (-0.45 * math.pi)), math.cos(phi - (-0.45 * math.pi)))
        can_w = math.exp(-((d_phi_can / 0.48)**2))
        
        canal_ext = 0.90 * scale * (f_can ** 1.8) * can_w
        local_r += canal_ext

    # Compute 3D position
    dx = local_r * math.cos(phi)
    dz = local_r * math.sin(phi)
    
    pos = center + dx * rad_dir + dz * up_dir
    
    # Backward sweep of outer lip along growth tangent direction
    if t_norm > 0.68:
        f_t = (t_norm - 0.68) / 0.32
        d_phi_lip = math.atan2(math.sin(phi - 0.1 * math.pi), math.cos(phi - 0.1 * math.pi))
        lip_w = math.exp(-((d_phi_lip / 0.82)**2))
        back_sweep = -0.85 * scale * (f_t ** 1.5) * lip_w
        pos += back_sweep * tan_dir
        
    return pos

# ------------------------------------------------------------------------------
# Build Shell Mesh
# ------------------------------------------------------------------------------

mesh = bpy.data.meshes.new("ConchShellMesh")
obj = bpy.data.objects.new("ConchShell", mesh)
bpy.context.collection.objects.link(obj)

bm = bmesh.new()

Nt = 180  # Steps along spiral length
Nv = 48   # Steps around cross section
theta_max = 4.2 * 2.0 * math.pi

# Apex tip vertex
apex_pos = get_shell_vertex(0.0, 0.0, theta_max)
apex_vert = bm.verts.new(apex_pos)

grid = []
for i in range(1, Nt):
    theta = (i / (Nt - 1)) * theta_max
    row = []
    for j in range(Nv):
        phi = (j / Nv) * 2.0 * math.pi
        pos = get_shell_vertex(theta, phi, theta_max)
        vert = bm.verts.new(pos)
        row.append(vert)
    grid.append(row)

# Connect apex fan
for j in range(Nv):
    j_next = (j + 1) % Nv
    bm.faces.new((apex_vert, grid[0][j_next], grid[0][j]))

# Connect grid quads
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

# ------------------------------------------------------------------------------
# Mesh Processing & Modifiers
# ------------------------------------------------------------------------------

# Recalculate normals & smooth shading
bpy.ops.object.select_all(action='DESELECT')
obj.select_set(True)
bpy.context.view_layer.objects.active = obj

bpy.ops.object.mode_set(mode='EDIT')
bpy.ops.mesh.select_all(action='SELECT')
bpy.ops.mesh.normals_make_consistent(inside=False)
bpy.ops.object.mode_set(mode='OBJECT')

for poly in mesh.polygons:
    poly.use_smooth = True

# Center geometry at origin
local_verts = [v.co for v in mesh.vertices]
center = sum(local_verts, Vector((0, 0, 0))) / len(local_verts)
for v in mesh.vertices:
    v.co -= center

# Add Solidify modifier for realistic shell wall thickness
mod_solid = obj.modifiers.new(name="Solidify", type='SOLIDIFY')
mod_solid.thickness = 0.024
mod_solid.offset = -0.5
mod_solid.use_rim = True

# Add Subdivision modifier for smooth organic curves and spines
mod_subsurf = obj.modifiers.new(name="Subdivision", type='SUBSURF')
mod_subsurf.levels = 2
mod_subsurf.render_levels = 2

# Position in optimal three-quarter perspective view
obj.rotation_euler = (math.radians(22), math.radians(-28), math.radians(55))