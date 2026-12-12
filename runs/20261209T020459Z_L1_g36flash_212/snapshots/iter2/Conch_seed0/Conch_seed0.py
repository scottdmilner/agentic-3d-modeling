import math
import bmesh
import bpy
from mathutils import Vector

# Clear default scene
bpy.ops.wm.read_factory_settings(use_empty=True)

# ------------------------------------------------------------------------------
# Parametric Helicospiral Math for Conch Shell
# ------------------------------------------------------------------------------

def shell_path(tau):
    """Calculates central spiral axis position and angle for tau in [0, 1]."""
    turns = 3.6
    theta = tau * turns * 2.0 * math.pi
    
    # Vertical drop along Z-axis from top apex to siphonal base
    z = 1.25 * (1.0 - (tau**0.88)) - 0.45 * (tau**2.2)
    
    # Radial expansion of the spiral axis
    r_center = 0.015 + 0.48 * (tau**1.35) + 0.12 * (tau**3.0)
    
    x = r_center * math.cos(theta)
    y = r_center * math.sin(theta)
    return Vector((x, y, z)), theta

def get_frame(tau, dtau=1e-4):
    """Computes local coordinate frame (Tangent, Normal, Binormal) along the spiral."""
    p0, theta0 = shell_path(tau)
    p_next, _ = shell_path(min(1.0, tau + dtau))
    p_prev, _ = shell_path(max(0.0, tau - dtau))
    
    T = (p_next - p_prev)
    if T.length_squared < 1e-9:
        T = Vector((0, 0, -1))
    else:
        T = T.normalized()
        
    radial = Vector((math.cos(theta0), math.sin(theta0), 0.1))
    N = radial - radial.dot(T) * T
    if N.length_squared < 1e-9:
        N = Vector((1, 0, 0))
    else:
        N = N.normalized()
        
    B = T.cross(N).normalized()
    return p0, T, N, B, theta0

def calculate_radius(tau, v, theta):
    """Calculates profile radius with overlapping whorl expansion, shoulder knobs, wavy ridges, and flared lip."""
    # Base tube size scaling fast to guarantee seamless overlap between consecutive whorls
    r_base = 0.012 + 0.52 * (tau**1.4)
    
    # Asymmetric cross section shape (flattened on inner axis side, rounded on outer side)
    shape_factor = 1.0 + 0.28 * math.cos(v - 0.25) - 0.12 * math.cos(2.0 * v)
    r = r_base * shape_factor
    
    # 1. Surface texture: Wavy spiral cords (transverse ridges)
    cords = 1.0 + 0.04 * math.sin(22.0 * v) + 0.02 * math.cos(44.0 * v)
    r *= cords
    
    # 2. Surface texture: Axial growth ribs
    ribs = 1.0 + 0.03 * math.sin(16.0 * theta) * (tau**0.5)
    r *= ribs
    
    # 3. Nodal Shoulder Bumps / Knobs along spire and body whorl
    v_shoulder = 0.8  # Angular position on upper shoulder
    v_dist = abs(math.atan2(math.sin(v - v_shoulder), math.cos(v - v_shoulder)))
    shoulder_profile = math.exp(-((v_dist / 0.38)**2))
    
    # 7 distinct knobs per spiral turn
    knob_signal = max(0.0, math.cos(7.0 * theta))**2.5
    knob_height = 0.42 * r_base * (tau**0.7) * knob_signal * shoulder_profile
    r += knob_height
    
    # 4. Flared Aperture Lip near the end of main body whorl
    if tau > 0.62:
        flare_t = ((tau - 0.62) / 0.38)**1.6
        lip_weight = max(0.0, math.cos(v - 0.1))**1.1
        flare_ext = 1.1 * r_base * flare_t * lip_weight
        r += flare_ext
        
    return r

# ------------------------------------------------------------------------------
# Mesh Generation
# ------------------------------------------------------------------------------

mesh = bpy.data.meshes.new("ConchShellMesh")
obj = bpy.data.objects.new("ConchShell", mesh)
bpy.context.collection.objects.link(obj)

bm = bmesh.new()

Nt = 180  # Resolution along spiral length
Nv = 48   # Resolution around tube cross section

p0_apex, _, _, _, _ = get_frame(0.0)
apex_vert = bm.verts.new(p0_apex)

grid = []
for i in range(1, Nt):
    tau = i / (Nt - 1)
    row = []
    p0, T, N, B, theta = get_frame(tau)
    
    for j in range(Nv):
        v = (j / Nv) * 2.0 * math.pi
        r = calculate_radius(tau, v, theta)
        
        offset = r * (math.cos(v) * N + math.sin(v) * B)
        pos = p0 + offset
        
        # Siphonal canal deflection at the base
        if tau > 0.78:
            canal_t = ((tau - 0.78) / 0.22)**2.0
            canal_offset = Vector((0.15 * math.cos(theta) * canal_t, 
                                  0.15 * math.sin(theta) * canal_t, 
                                  -0.28 * canal_t))
            pos += canal_offset
            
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

# ------------------------------------------------------------------------------
# Post-Processing and Modifiers
# ------------------------------------------------------------------------------

bpy.ops.object.select_all(action='DESELECT')
obj.select_set(True)
bpy.context.view_layer.objects.active = obj

# Recalculate normals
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

# Solidify modifier for realistic shell wall thickness
mod_solid = obj.modifiers.new(name="Solidify", type='SOLIDIFY')
mod_solid.thickness = 0.03
mod_solid.offset = -0.5
mod_solid.use_rim = True

# Subdivision surface modifier for smooth organic shell body
mod_subsurf = obj.modifiers.new(name="Subdivision", type='SUBSURF')
mod_subsurf.levels = 2
mod_subsurf.render_levels = 2

# Orientation for three-quarter perspective display
obj.rotation_euler = (math.radians(20), math.radians(-15), math.radians(40))
