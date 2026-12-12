import math
import bmesh
import bpy
from mathutils import Matrix, Vector

# Reset scene and cursor
bpy.context.scene.cursor.location = (0, 0, 0)
if bpy.context.object and bpy.context.object.mode != "OBJECT":
    bpy.ops.object.mode_set(mode="OBJECT")

bpy.ops.object.select_all(action="SELECT")
bpy.ops.object.delete(confirm=False)

# Conch Shell Parametric Setup
turns = 5.2
u_max = turns * 2.0 * math.pi
nu = 240  # Resolution along spiral
nv = 64  # Resolution around profile

r_start = 0.015
r_end = 0.9
b_growth = math.log(r_end / r_start) / u_max

verts = []
faces = []


def smoothstep(e0, e1, x):
    t = max(0.0, min(1.0, (x - e0) / (e1 - e0)))
    return t * t * (3.0 - 2.0 * t)


grid = []

# Generate procedural shell surface grid
for i in range(nu):
    t_u = i / (nu - 1)
    u = t_u * u_max

    scale = r_start * math.exp(b_growth * u)

    # Center trajectory of spiral whorl
    cx = scale * 2.3 * math.cos(u)
    cy = scale * 2.3 * math.sin(u)
    cz = -scale * 3.5

    # Local orientation vectors
    rad_x = math.cos(u)
    rad_y = math.sin(u)

    tang_x = -math.sin(u)
    tang_y = math.cos(u)

    # Lip flare transition near aperture
    lip_start = u_max - 1.4 * 2.0 * math.pi
    lip_factor = smoothstep(lip_start, u_max, u)

    row = []
    for j in range(nv):
        v = (j / nv) * 2.0 * math.pi

        # Base cross-section radii
        rx = scale * 1.15
        rz = scale * 1.45

        # Inner side flattening (facing central columella)
        if math.cos(v) < 0:
            rx *= 0.7 + 0.3 * (math.sin(v) ** 2)

        # 1. Primary wavy spiral ridges running along the shell whorls
        ridge_wave = 0.06 * math.sin(16.0 * v) + 0.03 * math.sin(32.0 * v)

        # 2. Undulating growth lines across whorls
        growth_wave = 0.035 * math.sin(48.0 * (u / u_max) + 5.0 * v)

        # 3. Prominent conch shoulder spikes / knobs
        v_shoulder = math.pi * 0.38
        diff_v = math.cos(v - v_shoulder)
        knob_v = max(0.0, diff_v) ** 6

        # Spacing of spikes (1 per spiral revolution)
        knob_u = max(0.0, math.cos(u - 0.7)) ** 7

        # Spike prominence increases on larger whorls
        knob_amp = scale * 0.65 * (0.15 + 0.85 * (u / u_max) ** 1.5)
        knob_offset = knob_amp * knob_v * knob_u

        # 4. Flared aperture outer lip expansion
        lip_flare_rad = 0.0
        lip_flare_z = 0.0
        if lip_factor > 0:
            lip_angle_mask = max(0.0, math.cos(v - 0.15 * math.pi)) ** 1.5
            flare_mag = scale * 2.4 * (lip_factor**1.2) * lip_angle_mask
            lip_flare_rad = flare_mag * 0.85
            lip_flare_z = -flare_mag * 0.25

        r_total_x = rx * (1.0 + ridge_wave + growth_wave) + knob_offset
        r_total_z = rz * (1.0 + ridge_wave + growth_wave)

        # Calculate vertex offsets in 3D space
        dx = (
            (r_total_x * math.cos(v) + lip_flare_rad) * rad_x
            + (r_total_x * 0.18 * math.sin(v)) * tang_x
        )
        dy = (
            (r_total_x * math.cos(v) + lip_flare_rad) * rad_y
            + (r_total_x * 0.18 * math.sin(v)) * tang_y
        )
        dz = r_total_z * math.sin(v) + lip_flare_z

        # Siphonal canal extension at the lower base of the aperture
        if lip_factor > 0 and math.sin(v) < 0:
            siphon_mask = (
                max(0.0, -math.sin(v)) ** 3.5 * lip_factor * (u / u_max)
            )
            dz -= scale * 1.6 * siphon_mask
            dx += scale * 0.7 * siphon_mask * rad_x
            dy += scale * 0.7 * siphon_mask * rad_y

        px = cx + dx
        py = cy + dy
        pz = cz + dz

        verts.append((px, py, pz))
        row.append(len(verts) - 1)

    grid.append(row)

# Spire apex vertex
u0_scale = r_start
apex_pos = (u0_scale * 2.3, 0.0, -u0_scale * 3.5 + u0_scale * 2.0)
apex_idx = len(verts)
verts.append(apex_pos)

# Connect apex to first whorl ring
for j in range(nv):
    j_next = (j + 1) % nv
    faces.append([apex_idx, grid[0][j], grid[0][j_next]])

# Construct quad faces along shell body
for i in range(nu - 1):
    for j in range(nv):
        j_next = (j + 1) % nv
        v00 = grid[i][j]
        v01 = grid[i][j_next]
        v10 = grid[i + 1][j]
        v11 = grid[i + 1][j_next]

        faces.append([v00, v10, v11, v01])

# Create Mesh and Object
mesh = bpy.data.meshes.new("ConchShellMesh")
mesh.from_pydata(verts, [], faces)
mesh.update()

obj = bpy.data.objects.new("ConchShell", mesh)
bpy.context.collection.objects.link(obj)
bpy.context.view_layer.objects.active = obj
obj.select_set(True)

# Bmesh normal correction
bm = bmesh.new()
bm.from_mesh(mesh)
bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
bm.to_mesh(mesh)
bm.free()
mesh.update()

# Add Solidify modifier for realistic shell wall thickness
solid_mod = obj.modifiers.new(name="Solidify", type="SOLIDIFY")
solid_mod.thickness = 0.035
solid_mod.offset = -1.0
solid_mod.use_rim = True

# Add Subdivision Surface modifier for high geometric fidelity
subsurf_mod = obj.modifiers.new(name="Subdivision", type="SUBSURF")
subsurf_mod.levels = 2
subsurf_mod.render_levels = 2

# Smooth shading
bpy.ops.object.shade_smooth()

# Re-center geometry origin
bpy.ops.object.origin_set(type="ORIGIN_GEOMETRY", center="BOUNDS")
obj.location = (0, 0, 0)

# Set three-quarter perspective orientation showing spire, ridges, and flared aperture
obj.rotation_euler = (math.radians(20), math.radians(-15), math.radians(45))
