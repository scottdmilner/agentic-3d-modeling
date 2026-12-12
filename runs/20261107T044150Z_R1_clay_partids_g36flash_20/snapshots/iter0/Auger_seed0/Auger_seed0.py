import bpy
import math

# Clear existing mesh, camera, and light objects
bpy.ops.object.select_all(action='SELECT')
bpy.ops.object.delete()

# Parameters for Auger Shell (Terebra shell)
num_turns = 16
theta_max = num_turns * 2.0 * math.pi
u_steps = 500
v_steps = 36

H = 10.0        # Total height of the shell
R_base = 1.25   # Base radius of the main coil

verts = []
faces = []

# ----------------------------------------------------
# 1. Outer Shell Surface Generation
# ----------------------------------------------------
for i in range(u_steps):
    u = 0.005 + (i / (u_steps - 1)) * (1.0 - 0.005)
    theta = u * theta_max
    
    # Non-linear growth profile for realistic tapering
    g = u**1.08
    
    # Helical center axis (Tip at Z=H, base at Z=0)
    zc = H * (1.0 - g)
    rc = R_base * g

    # Flare outward slightly near the aperture opening
    if u > 0.85:
        f_t = (u - 0.85) / 0.15
        rc *= (1.0 + 0.22 * (math.sin(f_t * math.pi * 0.5)**2))

    # Cross-sectional dimensions of individual whorls
    rw = 0.46 * R_base * g
    hw = 0.52 * R_base * g

    cos_th = math.cos(theta)
    sin_th = math.sin(theta)

    er = (cos_th, sin_th, 0.0)
    et = (-sin_th, cos_th, 0.0)
    ez = (0.0, 0.0, 1.0)

    xc = rc * cos_th
    yc = rc * sin_th

    for j in range(v_steps):
        v = (j / v_steps) * 2.0 * math.pi

        # Characteristic profile of auger whorls: slightly flattened top, rounded flank
        whorl_r = 1.0 - 0.10 * math.cos(v) - 0.08 * math.cos(2.0 * v)
        suture = 1.0 - 0.13 * (math.sin(v)**4)
        
        # Primary spiral cords (horizontal ridges running along the shell length)
        cords = 0.045 * (math.cos(5.0 * v)**4) + 0.02 * math.cos(10.0 * v)

        # Wavy axial growth ribs (growth lines following spiral angle)
        growth_angle = 38.0 * (theta / (2.0 * math.pi)) + 1.3 * math.sin(v)
        axial_ribs = 0.032 * (math.cos(growth_angle)**4 - 0.25)
        
        # Fine secondary surface striations
        striae = 0.01 * math.sin(16.0 * v + 90.0 * (theta / (2.0 * math.pi)))

        r_scale = whorl_r * suture * (1.0 + cords + axial_ribs + striae)

        dr = rw * r_scale * math.cos(v)
        dz = hw * r_scale * math.sin(v)
        dt = 0.08 * rw * math.sin(2.0 * v)

        # Siphonal canal notch deformation at aperture base
        if u > 0.86:
            siph_t = (u - 0.86) / 0.14
            v_notch = math.exp(-8.0 * (v - 1.5 * math.pi)**2) + math.exp(-8.0 * (v - (-0.5 * math.pi))**2)
            dz -= 0.28 * H * (siph_t**2) * v_notch
            dt += 0.20 * R_base * (siph_t**2) * v_notch

        px = xc + dr * er[0] + dt * et[0]
        py = yc + dr * er[1] + dt * et[1]
        pz = zc + dz * ez[2]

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

# Pointed apex cap at top tip
apex_idx = len(verts)
verts.append((0.0, 0.0, H))
for j in range(v_steps):
    j_next = (j + 1) % v_steps
    faces.append([apex_idx, j, j_next])

# ----------------------------------------------------
# 2. Inner Cavity & Aperture Generation
# ----------------------------------------------------
inner_start_idx = len(verts)
inner_u_steps = 150

for i in range(inner_u_steps):
    t_in = i / (inner_u_steps - 1)
    u = 1.0 - t_in * 0.78
    theta = u * theta_max
    g = u**1.08

    zc = H * (1.0 - g)
    rc = R_base * g * 0.83
    rw = 0.40 * R_base * g
    hw = 0.46 * R_base * g

    cos_th = math.cos(theta)
    sin_th = math.sin(theta)

    er = (cos_th, sin_th, 0.0)
    ez = (0.0, 0.0, 1.0)

    xc = rc * cos_th
    yc = rc * sin_th

    for j in range(v_steps):
        v = (j / v_steps) * 2.0 * math.pi
        dr = rw * 0.85 * math.cos(v)
        dz = hw * 0.85 * math.sin(v)

        px = xc + dr * er[0]
        py = yc + dr * er[1]
        pz = zc + dz * ez[2]

        verts.append((px, py, pz))

# Construct quad faces for inner cavity (reversed winding order for interior normals)
for i in range(inner_u_steps - 1):
    for j in range(v_steps):
        j_next = (j + 1) % v_steps
        v1 = inner_start_idx + i * v_steps + j
        v2 = inner_start_idx + i * v_steps + j_next
        v3 = inner_start_idx + (i + 1) * v_steps + j_next
        v4 = inner_start_idx + (i + 1) * v_steps + j
        faces.append([v1, v2, v3, v4])

# Bridge outer rim to inner rim at aperture mouth
outer_rim_start = (u_steps - 1) * v_steps
inner_rim_start = inner_start_idx
for j in range(v_steps):
    j_next = (j + 1) % v_steps
    o1 = outer_rim_start + j
    o2 = outer_rim_start + j_next
    i1 = inner_rim_start + j
    i2 = inner_rim_start + j_next
    faces.append([o1, o2, i2, i1])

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
# 3. Create Object & Apply Modifiers
# ----------------------------------------------------
mesh = bpy.data.meshes.new("AugerShellMesh")
mesh.from_pydata(verts, [], faces)
mesh.update()

shell_obj = bpy.data.objects.new("AugerShell", mesh)
bpy.context.collection.objects.link(shell_obj)
bpy.context.view_layer.objects.active = shell_obj
shell_obj.select_set(True)

# Smooth shading across polygons
for poly in mesh.polygons:
    poly.use_smooth = True

# Add Subdivision Surface Modifier for smooth organic curves
subsurf = shell_obj.modifiers.new(name="Subdivision", type='SUBSURF')
subsurf.levels = 1
subsurf.render_levels = 2

# Position object centered at origin and rotated for three-quarter perspective
shell_obj.location = (0.0, 0.0, -H * 0.45)
shell_obj.rotation_euler = (math.radians(20), math.radians(-15), math.radians(40))