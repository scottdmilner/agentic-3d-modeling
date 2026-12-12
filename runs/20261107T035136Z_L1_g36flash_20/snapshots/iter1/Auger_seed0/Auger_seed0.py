import math
import bmesh
import bpy
from mathutils import Vector

# 1. Clear existing scene objects
bpy.ops.object.select_all(action="SELECT")
bpy.ops.object.delete(confirm=False)

# 2. Parameters for Auger Shell (Terebra geometry)
num_turns = 15.0
u_max = num_turns * 2.0 * math.pi
Nu = 450  # Resolution along spiral length
Nv = 32   # Resolution around whorl section

verts = []
faces = []

taper_pow = 0.92
total_height = 12.0
base_radius = 1.25
dz_per_turn = total_height / num_turns

# 3. Generate parametric vertices
for i in range(Nu + 1):
    t = i / Nu  # Parameter from 0 (base) to 1 (apex)
    u = t * u_max
    s = (1.0 - t) ** taper_pow

    # Base aperture flaring near t = 0
    flare = 0.20 * base_radius * math.exp(-t * 22.0)

    # Center of whorl cross-section (strictly collapses to 0 at t = 1)
    r_center = base_radius * s + flare
    zc = total_height * t

    # Cross section radii calibrated for continuous whorl overlap
    rr = 0.38 * (base_radius * s + 0.001) + flare * 0.3
    rz = 0.52 * dz_per_turn * s + 0.001 + flare * 0.2

    # Smoothly fade out surface details near apex tip to ensure sharp conical tip
    tip_fade = min(1.0, (1.0 - t) / 0.05)

    # Axial rib parameters
    num_ribs = 18.0

    for j in range(Nv):
        v = (j / Nv) * 2.0 * math.pi
        cos_v = math.cos(v)
        sin_v = math.sin(v)

        # Profile flattening for smooth conical outer silhouette
        outer_flatten = 1.0 - 0.12 * max(0.0, cos_v)

        # Axial ridges running along spiral growth lines
        rib_phase = num_ribs * t * num_turns + 0.4 * sin_v
        rib_mask = max(0.0, cos_v + 0.2) ** 1.5
        rib_disp = 0.045 * s * rib_mask * (math.cos(rib_phase) ** 3) * tip_fade

        # Subsutural groove (Terebral band)
        suture_groove = -0.035 * s * math.exp(-(((v - 0.6) / 0.25) ** 2)) * tip_fade

        # Fine spiral cords
        cord_disp = 0.01 * s * math.sin(12.0 * v) * max(0.0, cos_v) * tip_fade

        # Net cross-section displacement factor
        factor = outer_flatten + rib_disp + suture_groove + cord_disp

        r_local = rr * factor * cos_v
        z_local = rz * factor * sin_v

        r_total = r_center + r_local
        if r_total < 0.001:
            r_total = 0.001

        x = r_total * math.cos(u)
        y = r_total * math.sin(u)
        z = zc + z_local

        verts.append((x, y, z))

# Single pointed apex tip at the apex of the spiral axis
apex_z = total_height + 0.04
verts.append((0.0, 0.0, apex_z))
apex_idx = len(verts) - 1

# Quad faces for continuous spiraling body
for i in range(Nu):
    for j in range(Nv):
        next_j = (j + 1) % Nv
        v1 = i * Nv + j
        v2 = i * Nv + next_j
        v3 = (i + 1) * Nv + next_j
        v4 = (i + 1) * Nv + j
        faces.append([v1, v2, v3, v4])

# Triangle fan capping the pointed apex
last_row = Nu * Nv
for j in range(Nv):
    next_j = (j + 1) % Nv
    faces.append([last_row + j, last_row + next_j, apex_idx])

# 4. Create Mesh and Object
mesh = bpy.data.meshes.new("AugerShellMesh")
mesh.from_pydata(verts, [], faces)
mesh.update()

# Set smooth shading
for poly in mesh.polygons:
    poly.use_smooth = True

shell_obj = bpy.data.objects.new("AugerShell", mesh)
bpy.context.collection.objects.link(shell_obj)
bpy.context.view_layer.objects.active = shell_obj
shell_obj.select_set(True)

# Add Modifiers for smooth surface and realistic shell wall thickness
subsurf_mod = shell_obj.modifiers.new(name="Subsurf", type="SUBSURF")
subsurf_mod.levels = 2
subsurf_mod.render_levels = 2

solid_mod = shell_obj.modifiers.new(name="Solidify", type="SOLIDIFY")
solid_mod.thickness = 0.03
solid_mod.offset = -1.0

# 5. Orient and center object at origin for presentation
shell_obj.rotation_euler = (math.radians(15), math.radians(-25), math.radians(35))
bpy.context.view_layer.update()

bbox = [shell_obj.matrix_world @ Vector(corner) for corner in shell_obj.bound_box]
centroid = sum(bbox, Vector()) / len(bbox)
shell_obj.location = shell_obj.location - centroid