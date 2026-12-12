import bpy
import math
import mathutils

# Clear existing mesh, camera, and light objects
bpy.ops.object.select_all(action='SELECT')
bpy.ops.object.delete()

# ----------------------------------------------------
# Parameters for Auger Shell (Terebra shell)
# ----------------------------------------------------
num_turns = 16
theta_max = num_turns * 2.0 * math.pi
u_steps = 420
v_steps = 32

H = 10.0        # Total height of the shell
R_base = 1.3    # Base radius of main coil

verts = []
faces = []

# Helper function to compute outer shell 3D coordinates
def compute_outer_point(u, v):
    # u: 0.002 (top apex) to 1.0 (bottom aperture)
    # v: 0 to 2*pi (around whorl cross-section)
    
    # Smooth growth profile tapering to a sharp pointed apex
    g = u ** 1.06
    theta = u * theta_max
    
    # Helical axis Z position (Apex at Z=H, Base at Z=0)
    zc = H * (1.0 - g)
    
    # Radii ensuring adjacent whorls overlap solidly without central hollows
    rc = R_base * g * 0.55
    rw = R_base * g * 0.60
    hw = R_base * g * 0.65
    
    # Smooth whorl profile with suture indentation and rounded flank
    whorl_r = 1.0 - 0.08 * math.cos(v) - 0.05 * math.cos(2.0 * v)
    suture = 1.0 - 0.14 * (math.sin(v) ** 4)
    
    # Surface details: primary spiral cords (horizontal ridges)
    cords = 0.038 * (math.cos(5.0 * v) ** 4) + 0.015 * math.cos(10.0 * v)
    
    # Wavy axial growth ribs following spiral growth lines
    growth_phase = 36.0 * u + 1.2 * math.sin(v)
    axial_ribs = 0.028 * (math.cos(growth_phase) ** 4 - 0.2)
    
    # Fine striations
    striae = 0.008 * math.sin(15.0 * v + 80.0 * u)
    
    r_scale = whorl_r * suture * (1.0 + cords + axial_ribs + striae)
    
    dr = rw * r_scale * math.cos(v)
    dz = hw * r_scale * math.sin(v)
    
    # Aperture growth contour & Siphonal notch deformation near base (u > 0.82)
    if u > 0.82:
        f_t = (u - 0.82) / 0.18
        # Outer lip flare
        flare = 0.22 * (math.sin(f_t * math.pi * 0.5) ** 2) * max(0.0, math.cos(v - 0.4))
        dr += rw * flare
        
        # Organic curved sweep of the outer lip following growth lines
        lip_contour = 0.08 * math.sin(v - 0.6) * (f_t ** 1.5)
        dz += hw * lip_contour
        
        # Siphonal canal notch at base of columella (near v = 1.5*pi)
        v_notch = math.exp(-7.0 * (v - 1.5 * math.pi) ** 2)
        dz -= 0.18 * H * (f_t ** 2) * v_notch
        dr += 0.10 * R_base * (f_t ** 2) * v_notch

    r_total = max(rc + dr, 0.0001)
    
    cos_th = math.cos(theta)
    sin_th = math.sin(theta)
    
    px = r_total * cos_th
    py = r_total * sin_th
    pz = zc + dz
    
    return px, py, pz

# Helper function to compute inner cavity 3D coordinates
def compute_inner_point(u, v):
    g = u ** 1.06
    theta = u * theta_max
    
    zc = H * (1.0 - g)
    rc = R_base * g * 0.52
    rw = R_base * g * 0.48
    hw = R_base * g * 0.52
    
    dr = rw * 0.82 * math.cos(v)
    dz = hw * 0.82 * math.sin(v)
    
    r_total = max(rc + dr, 0.0001)
    
    cos_th = math.cos(theta)
    sin_th = math.sin(theta)
    
    px = r_total * cos_th
    py = r_total * sin_th
    pz = zc + dz
    
    return px, py, pz

# ----------------------------------------------------
# 1. Generate Outer Surface Mesh
# ----------------------------------------------------
for i in range(u_steps):
    u = 0.002 + (i / (u_steps - 1)) * (1.0 - 0.002)
    for j in range(v_steps):
        v = (j / v_steps) * 2.0 * math.pi
        px, py, pz = compute_outer_point(u, v)
        verts.append((px, py, pz))

# Construct quad faces for outer surface
for i in range(u_steps - 1):
    for j in range(v_steps):
        j_next = (j + 1) % v_steps
        v1 = i * v_steps + j
        v2 = i * v_steps + j_next
        v3 = (i + 1) * v_steps + j_next
        v4 = (i + 1) * v_steps + j
        faces.append([v1, v4, v3, v2])

# Pointed apex tip closure (merges top whorls into a solid sharp cone)
apex_idx = len(verts)
verts.append((0.0, 0.0, H))
for j in range(v_steps):
    j_next = (j + 1) % v_steps
    faces.append([apex_idx, j, j_next])

# ----------------------------------------------------
# 2. Generate Inner Cavity Surface
# ----------------------------------------------------
inner_start_idx = len(verts)
inner_u_steps = 130

for i in range(inner_u_steps):
    t_in = i / (inner_u_steps - 1)
    u = 1.0 - t_in * 0.75
    for j in range(v_steps):
        v = (j / v_steps) * 2.0 * math.pi
        px, py, pz = compute_inner_point(u, v)
        verts.append((px, py, pz))

# Construct quad faces for inner cavity (reversed winding order)
for i in range(inner_u_steps - 1):
    for j in range(v_steps):
        j_next = (j + 1) % v_steps
        v1 = inner_start_idx + i * v_steps + j
        v2 = inner_start_idx + i * v_steps + j_next
        v3 = inner_start_idx + (i + 1) * v_steps + j_next
        v4 = inner_start_idx + (i + 1) * v_steps + j
        faces.append([v1, v2, v3, v4])

# ----------------------------------------------------
# 3. Smooth Curved Aperture Rim (Lip Contour)
# ----------------------------------------------------
outer_rim_start = (u_steps - 1) * v_steps
inner_rim_start = inner_start_idx
rim_start_idx = len(verts)

# Create a rounded intermediate rim ring that follows shell growth curvature
for j in range(v_steps):
    o_pt = mathutils.Vector(verts[outer_rim_start + j])
    i_pt = mathutils.Vector(verts[inner_rim_start + j])
    mid_pt = 0.5 * (o_pt + i_pt)
    
    v_val = (j / v_steps) * 2.0 * math.pi
    normal_dir = mathutils.Vector((
        math.cos(theta_max) * math.cos(v_val) - math.sin(theta_max) * math.sin(v_val),
        math.sin(theta_max) * math.cos(v_val) + math.cos(theta_max) * math.sin(v_val),
        0.15 * math.sin(v_val - 0.5)
    ))
    if normal_dir.length > 1e-5:
        normal_dir.normalize()
    
    p_rim = mid_pt + 0.04 * R_base * normal_dir
    verts.append((p_rim.x, p_rim.y, p_rim.z))

# Bridge outer rim -> mid rim -> inner rim with quad rings
for j in range(v_steps):
    j_next = (j + 1) % v_steps
    o1 = outer_rim_start + j
    o2 = outer_rim_start + j_next
    r1 = rim_start_idx + j
    r2 = rim_start_idx + j_next
    i1 = inner_rim_start + j
    i2 = inner_rim_start + j_next
    
    faces.append([o1, o2, r2, r1])
    faces.append([r1, r2, i2, i1])

# End cap deep inside internal columella cavity
inner_end_idx = len(verts)
last_inner_ring = inner_start_idx + (inner_u_steps - 1) * v_steps
cx = sum(verts[last_inner_ring + j][0] for j in range(v_steps)) / v_steps
cy = sum(verts[last_inner_ring + j][1] for j in range(v_steps)) / v_steps
cz = sum(verts[last_inner_ring + j][2] for j in range(v_steps)) / v_steps
verts.append((cx, cy, cz))

for j in range(v_steps):
    j_next = (j + 1) % v_steps
    faces.append([inner_end_idx, last_inner_ring + j_next, last_inner_ring + j])

# ----------------------------------------------------
# 4. Create Object & Apply Modifiers
# ----------------------------------------------------
mesh = bpy.data.meshes.new("AugerShellMesh")
mesh.from_pydata(verts, [], faces)
mesh.update()

shell_obj = bpy.data.objects.new("AugerShell", mesh)
bpy.context.collection.objects.link(shell_obj)
bpy.context.view_layer.objects.active = shell_obj
shell_obj.select_set(True)

# Enable smooth shading across all polygons
for poly in mesh.polygons:
    poly.use_smooth = True

# Add Subdivision Surface Modifier for organic curves
subsurf = shell_obj.modifiers.new(name="Subdivision", type='SUBSURF')
subsurf.levels = 1
subsurf.render_levels = 2

# Center object at origin and orient for three-quarter perspective display
shell_obj.location = (0.0, 0.0, -H * 0.45)
shell_obj.rotation_euler = (math.radians(22), math.radians(-15), math.radians(35))
