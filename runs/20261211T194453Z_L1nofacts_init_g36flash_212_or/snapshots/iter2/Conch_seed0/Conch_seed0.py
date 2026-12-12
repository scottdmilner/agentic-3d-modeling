import math
import bmesh
import bpy
from mathutils import Vector

# Clear default scene
bpy.ops.wm.read_factory_settings(use_empty=True)

# ------------------------------------------------------------------------------
# Parametric Conch Shell Geometry Generator
# ------------------------------------------------------------------------------

def get_shell_vertex(theta, phi, theta_max):
    """
    Calculates 3D surface point for shell spiral parameter theta and cross-section phi.
    - theta: spiraling angle from 0 (apex tip) to theta_max (aperture lip)
    - phi: cross-section angle around the tube [0, 2*pi]
    """
    t_norm = theta / theta_max
    
    # Exponential growth rate along logarithmic spiral
    # Very small initial scale at theta=0 ensures a sharp, pointed spire apex
    scale = 0.005 + 0.038 * (math.exp(0.118 * theta) - 1.0)
    
    # Spire trajectory along central axis (Z)
    z_apex = 3.0
    z_center = z_apex - 3.4 * scale
    r_center = 1.2 * scale
    
    center = Vector((r_center * math.cos(theta), r_center * math.sin(theta), z_center))
    
    # Local coordinate frame
    rad_dir = Vector((math.cos(theta), math.sin(theta), 0.0))
    tan_dir = Vector((-math.sin(theta), math.cos(theta), 0.0))
    up_dir = Vector((0.0, 0.0, 1.0))
    
    # Tube radii for cross-section
    rx = 0.95 * scale
    rz = 1.35 * scale
    
    # Inward flattening near central columella (phi near pi)
    d_phi_col = math.atan2(math.sin(phi - math.pi), math.cos(phi - math.pi))
    inward_factor = 1.0 - 0.38 * math.exp(-((d_phi_col / 0.72)**2))
    
    # Base elliptical cross section radius
    r_base = math.sqrt((rx * math.cos(phi))**2 + (rz * math.sin(phi))**2) * inward_factor
    
    # 1. Prominent Spiral Ridges / Cords (18 primary ridges around cross section)
    spiral_ridges = 1.0 + 0.07 * math.sin(18.0 * phi) + 0.025 * math.sin(36.0 * phi)
    
    # 2. Prominent Axial Wavy Ribs (transverse ridges along body whorls)
    axial_ribs = 0.05 * scale * math.sin(11.0 * theta - 2.5 * phi)
    
    # 3. Defined Spire Whorl Suture Step (creates distinct conical whorl tiers on spire)
    d_phi_suture = math.atan2(math.sin(phi - 0.45 * math.pi), math.cos(phi - 0.45 * math.pi))
    suture_step = 1.0 + 0.14 * math.exp(-((d_phi_suture / 0.38)**2))
    
    # 4. Shoulder Spines / Knobs (periodic conical nodes on the whorl shoulder)
    phi_shoulder = 0.32 * math.pi
    d_phi_sh = math.atan2(math.sin(phi - phi_shoulder), math.cos(phi - phi_shoulder))
    sh_w = math.exp(-((d_phi_sh / 0.32)**2))
    
    spine_signal = max(0.0, math.sin(5.0 * theta - 0.2)) ** 3.5
    spine_height = 0.95 * scale * spine_signal * sh_w
    
    # Combine radial components
    local_r = r_base * spiral_ridges * suture_step + axial_ribs + spine_height
    
    # 5. Broad Flared Outer Aperture Lip (final whorl extension for theta > 0.65*theta_max)
    flare_vector = Vector((0.0, 0.0, 0.0))
    if t_norm > 0.65:
        f_t = (t_norm - 0.65) / 0.35
        f_growth = f_t ** 2.0
        
        d_phi_lip = math.atan2(math.sin(phi - 0.15 * math.pi), math.cos(phi - 0.15 * math.pi))
        lip_w = math.exp(-((d_phi_lip / 0.88)**2))
        
        flare_dist = 2.4 * scale * f_growth * lip_w
        flare_vector += flare_dist * rad_dir - 1.0 * flare_dist * tan_dir + 0.45 * flare_dist * up_dir
        
        # Rolled rim swell along outer aperture edge
        rolled_edge = 0.30 * scale * (f_t ** 2.5) * lip_w
        local_r += rolled_edge

    # 6. Extended Siphonal Canal at base of shell
    if t_norm > 0.60:
        f_can = (t_norm - 0.60) / 0.40
        d_phi_can = math.atan2(math.sin(phi - (-0.42 * math.pi)), math.cos(phi - (-0.42 * math.pi)))
        can_w = math.exp(-((d_phi_can / 0.48)**2))
        
        canal_ext = 1.15 * scale * (f_can ** 1.8) * can_w
        local_r += canal_ext
        flare_vector += (-0.65 * scale * (f_can ** 2.0) * can_w) * up_dir

    # Compute 3D coordinate
    dx = local_r * math.cos(phi)
    dz = local_r * math.sin(phi)
    
    return center + dx * rad_dir + dz * up_dir + flare_vector

# ------------------------------------------------------------------------------
# Build Shell Mesh with BMesh
# ------------------------------------------------------------------------------

mesh = bpy.data.meshes.new("ConchShellMesh")
obj = bpy.data.objects.new("ConchShell", mesh)
bpy.context.collection.objects.link(obj)

bm = bmesh.new()

Nt = 220  # Sampling density along spiral length
Nv = 64   # Sampling density around cross section
theta_max = 4.5 * 2.0 * math.pi  # 4.5 full turns for a complete spire

# Sharp apex tip vertex at theta = 0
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

# Connect apex vertex fan to top ring of spire
for j in range(Nv):
    j_next = (j + 1) % Nv
    bm.faces.new((apex_vert, grid[0][j_next], grid[0][j]))

# Connect quad surface grid along spiral whorls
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
# Normals & Centering
# ------------------------------------------------------------------------------

bpy.ops.object.select_all(action='DESELECT')
obj.select_set(True)
bpy.context.view_layer.objects.active = obj

# Consistent normals and smooth shading
bpy.ops.object.mode_set(mode='EDIT')
bpy.ops.mesh.select_all(action='SELECT')
bpy.ops.mesh.normals_make_consistent(inside=False)
bpy.ops.mesh.faces_shade_smooth()
bpy.ops.object.mode_set(mode='OBJECT')

# Center geometry origin
local_verts = [v.co for v in mesh.vertices]
center_pt = sum(local_verts, Vector((0, 0, 0))) / len(local_verts)
for v in mesh.vertices:
    v.co -= center_pt

# ------------------------------------------------------------------------------
# Modifiers for Solid Shell Wall Thickness and Smooth Organic Form
# ------------------------------------------------------------------------------

# Solidify modifier for realistic shell wall and aperture rim thickness
mod_solid = obj.modifiers.new(name="Solidify", type='SOLIDIFY')
mod_solid.thickness = 0.045
mod_solid.offset = -0.2
mod_solid.use_rim = True
mod_solid.use_quality_normals = True

# Bevel modifier to maintain clean rim edge thickness before subsurf
mod_bevel = obj.modifiers.new(name="Bevel", type='BEVEL')
mod_bevel.width = 0.012
mod_bevel.segments = 2
mod_bevel.limit_method = 'ANGLE'
mod_bevel.angle_limit = math.radians(60)

# Subdivision modifier for smooth surface curves and refined ridges
mod_subsurf = obj.modifiers.new(name="Subdivision", type='SUBSURF')
mod_subsurf.levels = 2
mod_subsurf.render_levels = 2

# Position shell in standard three-quarter perspective view
obj.rotation_euler = (math.radians(25), math.radians(-20), math.radians(45))