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
    and v in [0, 2*pi] around cross-section.
    Creates a continuous logarithmic spiral spire tapering to a tip, an inflated
    volumetric body whorl, a broad flared outer lip wing, stromboid notch,
    and curved siphonal canal.
    """
    u = max(0.0, min(1.0, u))
    
    # 5.2 full spiral turns from apex tip to base
    turns = 5.2
    theta = u * turns * 2.0 * math.pi
    
    # Smooth logarithmic growth curve
    k_growth = 2.8
    g = (math.exp(k_growth * u) - 1.0) / (math.exp(k_growth) - 1.0)
    
    # Central spiral axis trajectory (continuous conic spiral)
    r_center = 0.02 + 0.82 * g
    z_center = 2.0 - 2.5 * (0.12 * u + 0.88 * math.pow(g, 0.70))
    
    cx = r_center * math.cos(theta)
    cy = r_center * math.sin(theta)
    cz = z_center
    
    # Tangent vector estimation along spiral trajectory
    d_theta = 0.001
    u_next = min(1.0, u + d_theta / (turns * 2.0 * math.pi))
    g_next = (math.exp(k_growth * u_next) - 1.0) / (math.exp(k_growth) - 1.0)
    r_next = 0.02 + 0.82 * g_next
    z_next = 2.0 - 2.5 * (0.12 * u_next + 0.88 * math.pow(g_next, 0.70))
    theta_next = theta + d_theta
    
    cx_next = r_next * math.cos(theta_next)
    cy_next = r_next * math.sin(theta_next)
    cz_next = z_next
    
    tangent = Vector((cx_next - cx, cy_next - cy, cz_next - cz))
    if tangent.length < 1e-6:
        tangent = Vector((0, 0, -1))
    else:
        tangent.normalize()
        
    rad_dir = Vector((math.cos(theta), math.sin(theta), 0.0))
    normal = rad_dir - rad_dir.dot(tangent) * tangent
    if normal.length < 1e-6:
        normal = Vector((math.cos(theta), math.sin(theta), 0.0))
    else:
        normal.normalize()
    binormal = tangent.cross(normal).normalized()
    
    # Cross-sectional tube radius (tapering to zero at apex u=0)
    r_tube = 0.015 + 0.65 * math.pow(g, 0.82)
    
    # Asymmetric profile: rounded volumetric exterior, slightly flattened inner columella
    cos_v = math.cos(v)
    sin_v = math.sin(v)
    r_section = r_tube * (1.0 + 0.14 * cos_v - 0.08 * sin_v)
    
    # 1. Shoulder Spikes / Knobs on Whorls
    v_shoulder = 0.35 * math.pi
    diff_s = (v - v_shoulder + math.pi) % (2.0 * math.pi) - math.pi
    shoulder_mask = math.exp(-((diff_s / 0.32) ** 2))
    
    spike_signal = math.pow(max(0.0, math.sin(6.0 * theta - 0.2)), 3.5)
    spike_h = 0.52 * r_tube * spike_signal * shoulder_mask * math.pow(g, 0.4)
    
    # 2. Wavy Surface Ridges (Spiral Cords & Axial Growth Lines)
    spiral_cords = 0.028 * math.sin(30.0 * v)
    axial_ribs = 0.018 * math.sin(16.0 * theta)
    ridge_disp = r_section * (spiral_cords + axial_ribs)
    
    disp = (r_section + ridge_disp) * (cos_v * normal + sin_v * binormal) + spike_h * normal
    
    # 3. Large Flared Outer Lip Wing (for u > 0.65)
    if u > 0.65:
        u_flare = (u - 0.65) / 0.35
        v_lip_center = 0.08 * math.pi
        diff_l = (v - v_lip_center + math.pi) % (2.0 * math.pi) - math.pi
        lip_mask = math.exp(-((diff_l / 1.15) ** 2))
        
        flare_mag = math.pow(math.sin(u_flare * math.pi * 0.88), 1.3) * r_tube * 2.4 * lip_mask
        wing_dir = (normal * 0.82 - tangent * 0.40 + binormal * 0.30).normalized()
        
        # Stromboid notch near lower margin of lip
        diff_notch = (v - (-0.28 * math.pi) + math.pi) % (2.0 * math.pi) - math.pi
        notch_mask = math.exp(-((diff_notch / 0.35) ** 2)) * math.exp(-(((u_flare - 0.82) / 0.18) ** 2))
        notch_depth = 0.45 * flare_mag * notch_mask
        
        disp += wing_dir * (flare_mag - notch_depth)
        
    # 4. Siphonal Canal Base Bend (for u > 0.82)
    if u > 0.82:
        u_canal = (u - 0.82) / 0.18
        diff_canal = (v - (1.45 * math.pi) + math.pi) % (2.0 * math.pi) - math.pi
        canal_mask = math.exp(-((diff_canal / 0.75) ** 2))
        canal_bend = Vector((0.15 * (u_canal ** 1.6), -0.06 * (u_canal ** 1.6), -0.42 * (u_canal ** 1.6)))
        disp += canal_bend * canal_mask
        
    # Deepen inner cavity near columella aperture
    if u > 0.78:
        diff_ap = (v - (1.48 * math.pi) + math.pi) % (2.0 * math.pi) - math.pi
        ap_recess_mask = math.exp(-((diff_ap / 0.60) ** 2)) * ((u - 0.78) / 0.22)
        disp -= normal * (0.35 * r_tube * ap_recess_mask)
        
    return Vector((cx, cy, cz)) + disp

# ------------------------------------------------------------------------------
# Mesh Construction
# ------------------------------------------------------------------------------

mesh = bpy.data.meshes.new("ConchShellMesh")
obj = bpy.data.objects.new("ConchShell", mesh)
bpy.context.collection.objects.link(obj)

bm = bmesh.new()

Nt = 180  # Resolution along spiral
Nv = 48   # Resolution around section profile

# Pointed apex tip vertex at u = 0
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

# Connect main quad mesh, carving out aperture opening on inner body whorl
for i in range(len(grid) - 1):
    u_val = (i + 1) / (Nt - 1)
    for j in range(Nv):
        v_val = (j / Nv) * 2.0 * math.pi
        
        # Aperture face removal condition: open hollow aperture mouth
        is_aperture_hole = False
        if u_val > 0.82:
            diff_hole = (v_val - (1.49 * math.pi) + math.pi) % (2.0 * math.pi) - math.pi
            if abs(diff_hole) < 0.22 * math.pi:
                is_aperture_hole = True
                
        if not is_aperture_hole:
            j_next = (j + 1) % Nv
            v1 = grid[i][j]
            v2 = grid[i][j_next]
            v3 = grid[i + 1][j_next]
            v4 = grid[i + 1][j]
            bm.faces.new((v1, v2, v3, v4))

bm.to_mesh(mesh)
bm.free()

# ------------------------------------------------------------------------------
# Shading and Orientations
# ------------------------------------------------------------------------------

bpy.ops.object.select_all(action='DESELECT')
obj.select_set(True)
bpy.context.view_layer.objects.active = obj

bpy.ops.object.mode_set(mode='EDIT')
bpy.ops.mesh.select_all(action='SELECT')
bpy.ops.mesh.normals_make_consistent(inside=False)
bpy.ops.object.mode_set(mode='OBJECT')

for poly in mesh.polygons:
    poly.use_smooth = True

# Center object geometry at world origin
local_verts = [v.co for v in mesh.vertices]
center = sum(local_verts, Vector((0, 0, 0))) / len(local_verts)
for v in mesh.vertices:
    v.co -= center

# Add Solidify modifier for realistic shell wall thickness around aperture rim
mod_solid = obj.modifiers.new(name="Solidify", type='SOLIDIFY')
mod_solid.thickness = 0.035
mod_solid.offset = -0.1
mod_solid.use_rim = True
mod_solid.use_even_offset = True

# Add Subdivision modifier for smooth surface curvature
mod_subsurf = obj.modifiers.new(name="Subdivision", type='SUBSURF')
mod_subsurf.levels = 2
mod_subsurf.render_levels = 2

# Position in clear three-quarter perspective view showing spire, aperture, and flared lip
obj.rotation_euler = (math.radians(25), math.radians(-35), math.radians(40))
