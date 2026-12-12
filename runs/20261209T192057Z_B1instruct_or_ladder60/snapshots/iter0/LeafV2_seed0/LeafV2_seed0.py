import math
import bmesh
import bpy
from mathutils import Vector

# Clear existing scene objects
for obj in list(bpy.data.objects):
    bpy.data.objects.remove(obj, do_unlink=True)

# Grid resolution and leaf parameters
N_u = 120  # Longitudinal grid steps
N_v = 16   # Transverse grid steps (even number for exact midrib centerline)
L_total = 2.5  # Total length of leaf + petiole
u_petiole_end = 0.14  # Fraction of length reserved for petiole stem
N_teeth = 14  # Number of serrated teeth along blade margin
tau_p = 0.68  # Forward-slanting tooth tip phase position

# Create mesh object
mesh = bpy.data.meshes.new("SerratedLeafMesh")
obj = bpy.data.objects.new("SerratedLeaf", mesh)
bpy.context.collection.objects.link(obj)

bm = bmesh.new()
grid_verts = []

# Generate procedural quad surface grid
for i in range(N_u + 1):
    u = i / N_u
    y_pos = (u - 0.1) * L_total

    if u < u_petiole_end:
        # Petiole stem region profile
        factor = u / u_petiole_end
        w_stem = 0.025 + 0.008 * (1.0 - factor) ** 2
        if factor > 0.6:
            flare = ((factor - 0.6) / 0.4) ** 2
            w_stem = w_stem * (1.0 - flare) + 0.055 * flare
        half_width = w_stem
    else:
        # Blade region profile
        t = (u - u_petiole_end) / (1.0 - u_petiole_end)

        # Ovate blade boundary base curve
        w_ovate = 0.44 * math.sin(math.pi * math.pow(t, 0.58)) * (1.0 - 0.2 * t)
        w_ovate = max(0.002, w_ovate)

        # Serration (sawtooth) profile along margin
        p = t * N_teeth
        k = math.floor(p)
        tau = p - k

        if tau <= tau_p:
            s = tau / tau_p
            saw = math.pow(s, 0.75)
        else:
            s = (tau - tau_p) / (1.0 - tau_p)
            saw = 1.0 - math.pow(s, 0.4)

        # Tooth amplitude curve along leaf length
        amp = 0.22 * math.sin(math.pi * math.pow(t, 0.7))
        serr_factor = 1.0 + amp * (saw - 0.4)
        half_width = w_ovate * serr_factor

    # Longitudinal arching curvature
    z_bend = -0.15 * math.sin(math.pi * math.pow(u, 0.82)) + 0.035 * math.sin(2.2 * math.pi * u)

    row = []
    for j in range(N_v + 1):
        v = -1.0 + 2.0 * (j / N_v)
        abs_v = abs(v)

        x_pos = v * half_width

        z_vshape = 0.0
        z_vein = 0.0
        z_midrib = 0.0

        if u < u_petiole_end:
            # Semi-circular profile for petiole stem
            z_midrib = 0.015 * math.cos(0.5 * math.pi * v)
        else:
            t = (u - u_petiole_end) / (1.0 - u_petiole_end)

            # Transverse dihedral V-fold angle across leaf blade
            z_vshape = 0.25 * math.pow(abs_v, 1.25) * half_width

            # Upper surface central midrib ridge
            z_midrib = 0.008 * math.exp(-((v / 0.22) ** 2)) * (1.0 - 0.6 * t)

            # Secondary lateral veins angled toward serration tips
            for tooth_idx in range(N_teeth):
                t_peak = (tooth_idx + tau_p) / N_teeth
                t_start = t_peak - 0.075
                t_vein = t_start + abs_v * (t_peak - t_start)
                dt = t - t_vein
                v_dist_sq = (dt / 0.02) ** 2
                if v_dist_sq < 8.0:
                    vein_h = 0.006 * math.exp(-v_dist_sq) * abs_v * (1.0 - 0.4 * t)
                    z_vein += vein_h

        z_pos = z_bend + z_vshape + z_midrib + z_vein

        vert = bm.verts.new((x_pos, y_pos, z_pos))
        row.append(vert)

    grid_verts.append(row)

# Connect grid into clean quad faces
for i in range(N_u):
    for j in range(N_v):
        v0 = grid_verts[i][j]
        v1 = grid_verts[i + 1][j]
        v2 = grid_verts[i + 1][j + 1]
        v3 = grid_verts[i][j + 1]
        bm.faces.new((v0, v1, v2, v3))

# Finalize bmesh topology
bm.to_mesh(mesh)
bm.free()

# Set up vertex group for variable thickness (thick stem/midrib, thin leaf blade margin)
vg = obj.vertex_groups.new(name="Thickness")
for i in range(N_u + 1):
    u = i / N_u
    for j in range(N_v + 1):
        vert_idx = i * (N_v + 1) + j
        v = -1.0 + 2.0 * (j / N_v)
        abs_v = abs(v)

        if u < u_petiole_end:
            weight = 1.0
        else:
            # Midrib center is thick, blade edges taper smoothly
            weight = 0.25 + 0.75 * math.exp(-((abs_v / 0.28) ** 2))

        vg.add([vert_idx], weight, 'REPLACE')

# Enable smooth shading across all quad faces
for poly in mesh.polygons:
    poly.use_smooth = True

# Solidify modifier to generate physical 3D volumetric depth
solidify = obj.modifiers.new(name="Solidify", type='SOLIDIFY')
solidify.thickness = 0.022
solidify.vertex_group = "Thickness"
solidify.offset = -0.3
solidify.use_rim = True
solidify.use_even_offset = True

# Subdivision Surface modifier for curvature refinement
subsurf = obj.modifiers.new(name="Subdivision", type='SUBSURF')
subsurf.levels = 2
subsurf.render_levels = 2

# Set active object context
bpy.context.view_layer.objects.active = obj
obj.select_set(True)

# Orient leaf for a dynamic three-quarter perspective display
obj.rotation_euler = (math.radians(24), math.radians(-14), math.radians(38))

# Move origin to geometric center of bounds
bpy.ops.object.origin_set(type='ORIGIN_GEOMETRY', center='BOUNDS')
obj.location = (0, 0, 0)