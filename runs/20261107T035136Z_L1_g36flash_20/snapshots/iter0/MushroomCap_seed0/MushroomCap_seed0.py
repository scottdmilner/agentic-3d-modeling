import bpy
import bmesh
import math
from mathutils import Vector

# Clear existing objects in scene
for obj in list(bpy.data.objects):
    bpy.data.objects.remove(obj, do_unlink=True)
for mesh in list(bpy.data.meshes):
    bpy.data.meshes.remove(mesh, do_unlink=True)
for mat in list(bpy.data.materials):
    bpy.data.materials.remove(mat, do_unlink=True)

# Create mesh and object
mesh = bpy.data.meshes.new("MushroomCapMesh")
obj = bpy.data.objects.new("MushroomCap", mesh)
bpy.context.collection.objects.link(obj)

bm = bmesh.new()

# Helper for cap radius at angle theta
def get_cap_radius(theta):
    r_base = 1.75
    r_mod = r_base * (1.0 
                      + 0.045 * math.cos(3 * theta) 
                      + 0.030 * math.sin(5 * theta + 0.7) 
                      + 0.020 * math.cos(7 * theta - 1.2))
    return r_mod

# Top surface position function
def get_top_surface_pos(r_frac, theta):
    r_max = get_cap_radius(theta)
    r = r_frac * r_max
    
    # Parabolic dome profile
    z_base = 0.82 * math.pow(max(0.0, 1.0 - math.pow(r_frac, 1.8)), 0.65) + 0.08
    
    # Wavy organic line patterns & radial ridges
    w1 = 0.030 * math.sin(22 * theta + 5.0 * r_frac) * math.sqrt(r_frac)
    w2 = 0.018 * math.sin(44 * theta - 8.0 * r_frac) * r_frac
    w3 = 0.024 * math.cos(10 * r_frac * math.pi) * (1.0 - r_frac * 0.4)
    w4 = 0.014 * math.sin(65 * theta + 4.0 * r_frac) * math.pow(r_frac, 1.2)
    w5 = 0.020 * math.sin(7 * theta + 12 * r_frac) * math.cos(14 * theta - 5 * r_frac)
    
    z = z_base + w1 + w2 + w3 + w4 + w5
    
    dr = 0.016 * math.sin(26 * theta + 6.0 * r_frac) * r_frac
    r_actual = max(0.001, r + dr)
    
    x = r_actual * math.cos(theta)
    y = r_actual * math.sin(theta)
    return Vector((x, y, z))

# Underside ceiling position function
def get_ceiling_pos(r_frac, theta):
    r_max = get_cap_radius(theta)
    r_in = 0.22
    r = r_in + (r_max - r_in) * r_frac
    
    z_margin = 0.08 + 0.02 * math.sin(5 * theta)
    z_ceil = z_margin + 0.34 * math.pow(math.sin(r_frac * math.pi), 0.7) + 0.12 * (1.0 - r_frac)
    
    x = r * math.cos(theta)
    y = r * math.sin(theta)
    return Vector((x, y, z_ceil))

# Resolution settings
N_THETA = 120
N_TOP_RINGS = 24
N_LIP_RINGS = 4
N_CEIL_RINGS = 18

grid_rings = []

# Apex vertex
v_apex = bm.verts.new(Vector((0, 0, 0.90)))

# Top surface rings
for i in range(1, N_TOP_RINGS + 1):
    r_frac = i / N_TOP_RINGS
    ring = []
    for j in range(N_THETA):
        theta = (2 * math.pi * j) / N_THETA
        pos = get_top_surface_pos(r_frac, theta)
        ring.append(bm.verts.new(pos))
    grid_rings.append(ring)

# Lip transition rings around margin
for i in range(1, N_LIP_RINGS + 1):
    t_lip = i / (N_LIP_RINGS + 1)
    ring = []
    for j in range(N_THETA):
        theta = (2 * math.pi * j) / N_THETA
        p_top = get_top_surface_pos(1.0, theta)
        p_ceil = get_ceiling_pos(1.0, theta)
        
        r_max = get_cap_radius(theta)
        bulge = 0.03 * math.sin(t_lip * math.pi)
        r_lip = r_max + bulge
        
        z_lip = p_top.z * (1.0 - t_lip) + p_ceil.z * t_lip
        x = r_lip * math.cos(theta)
        y = r_lip * math.sin(theta)
        ring.append(bm.verts.new(Vector((x, y, z_lip))))
    grid_rings.append(ring)

# Underside ceiling rings
for i in range(N_CEIL_RINGS):
    r_frac = 1.0 - (i / N_CEIL_RINGS)
    ring = []
    for j in range(N_THETA):
        theta = (2 * math.pi * j) / N_THETA
        pos = get_ceiling_pos(r_frac, theta)
        ring.append(bm.verts.new(pos))
    grid_rings.append(ring)

# Connect apex to first ring
first_ring = grid_rings[0]
for j in range(N_THETA):
    j_next = (j + 1) % N_THETA
    bm.faces.new([v_apex, first_ring[j], first_ring[j_next]])

# Connect adjacent concentric rings
for r in range(len(grid_rings) - 1):
    ring_curr = grid_rings[r]
    ring_next = grid_rings[r + 1]
    for j in range(N_THETA):
        j_next = (j + 1) % N_THETA
        v1 = ring_curr[j]
        v2 = ring_curr[j_next]
        v3 = ring_next[j_next]
        v4 = ring_next[j]
        bm.faces.new([v1, v2, v3, v4])

# Inner stem attachment socket
last_ring = grid_rings[-1]
socket_wall_ring = []
for j in range(N_THETA):
    theta = (2 * math.pi * j) / N_THETA
    v_last = last_ring[j]
    pos_wall = Vector((v_last.co.x * 0.9, v_last.co.y * 0.9, v_last.co.z - 0.12))
    socket_wall_ring.append(bm.verts.new(pos_wall))

for j in range(N_THETA):
    j_next = (j + 1) % N_THETA
    bm.faces.new([last_ring[j], last_ring[j_next], socket_wall_ring[j_next], socket_wall_ring[j]])

v_socket_bottom = bm.verts.new(Vector((0, 0, 0.10)))
for j in range(N_THETA):
    j_next = (j + 1) % N_THETA
    bm.faces.new([socket_wall_ring[j], socket_wall_ring[j_next], v_socket_bottom])

# --- GILLS GENERATION (LAMELLAE) ---
def build_gill(theta_base, r_start_val, h_max, w_base):
    K = 14
    theta_max = get_cap_radius(theta_base)
    r_end_val = theta_max - 0.05
    if r_start_val >= r_end_val:
        return
    
    verts_TL = []
    verts_TR = []
    verts_BL = []
    verts_BR = []
    
    for k in range(K + 1):
        sk = k / K
        rk = r_start_val + sk * (r_end_val - r_start_val)
        
        r_in = 0.22
        rf_ceil = max(0.0, min(1.0, (rk - r_in) / (theta_max - r_in)))
        p_ceil = get_ceiling_pos(rf_ceil, theta_base)
        
        hk = h_max * math.pow(math.sin(sk * math.pi), 0.55) * (1.0 + 0.06 * math.sin(16 * sk))
        z_bot = p_ceil.z - hk + 0.006 * math.sin(35 * sk)
        
        wiggle_angle = theta_base + 0.015 * math.sin(20 * sk + theta_base * 4)
        
        nx = -math.sin(wiggle_angle)
        ny = math.cos(wiggle_angle)
        u_dir = Vector((nx, ny, 0))
        
        w_top = w_base * (1.0 - 0.2 * (1.0 - sk))
        w_bot = w_base * 0.4
        
        pt_top_center = Vector((rk * math.cos(wiggle_angle), rk * math.sin(wiggle_angle), p_ceil.z))
        pt_bot_center = Vector((rk * math.cos(wiggle_angle), rk * math.sin(wiggle_angle), z_bot))
        
        v_TL = bm.verts.new(pt_top_center - u_dir * (w_top * 0.5))
        v_TR = bm.verts.new(pt_top_center + u_dir * (w_top * 0.5))
        v_BL = bm.verts.new(pt_bot_center - u_dir * (w_bot * 0.5))
        v_BR = bm.verts.new(pt_bot_center + u_dir * (w_bot * 0.5))
        
        verts_TL.append(v_TL)
        verts_TR.append(v_TR)
        verts_BL.append(v_BL)
        verts_BR.append(v_BR)
        
    for k in range(K):
        bm.faces.new([verts_TL[k], verts_BL[k], verts_BL[k+1], verts_TL[k+1]])
        bm.faces.new([verts_TR[k], verts_TR[k+1], verts_BR[k+1], verts_BR[k]])
        bm.faces.new([verts_BL[k], verts_BR[k], verts_BR[k+1], verts_BL[k+1]])
        
    bm.faces.new([verts_TL[0], verts_TR[0], verts_BR[0], verts_BL[0]])
    bm.faces.new([verts_TL[K], verts_BL[K], verts_BR[K], verts_TR[K]])

N_MAJOR = 64
N_SECOND = 64
N_TERT = 128

for m in range(N_MAJOR):
    th = (2 * math.pi * m) / N_MAJOR
    build_gill(th, r_start_val=0.25, h_max=0.30, w_base=0.012)

for s in range(N_SECOND):
    th = (2 * math.pi * (s + 0.5)) / N_SECOND
    build_gill(th, r_start_val=0.65, h_max=0.24, w_base=0.010)

for t in range(N_TERT):
    th = (2 * math.pi * (t + 0.25)) / N_TERT
    if t % 2 == 1:
        th = (2 * math.pi * (t + 0.75)) / N_TERT
    build_gill(th, r_start_val=1.15, h_max=0.16, w_base=0.008)

# Finalize mesh
bm.to_mesh(mesh)
bm.free()

# Set smooth shading across polygons
for poly in mesh.polygons:
    poly.use_smooth = True

# Tilt object slightly so both upper wavy pattern and underside gills are visible from elevated angle
obj.rotation_euler = (math.radians(24), math.radians(-10), math.radians(18))

# Apply subdivision surface modifier for smooth organic finish
subsurf = obj.modifiers.new(name="Subsurf", type='SUBSURF')
subsurf.levels = 1
subsurf.render_levels = 1

bpy.context.view_layer.update()