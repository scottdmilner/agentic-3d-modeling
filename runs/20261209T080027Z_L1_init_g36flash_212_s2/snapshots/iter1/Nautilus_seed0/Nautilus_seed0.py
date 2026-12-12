import math
import bmesh
import bpy
from mathutils import Vector

# ---------------------------------------------------------
# Clear default scene
# ---------------------------------------------------------
if bpy.context.object and bpy.context.object.mode != 'OBJECT':
    bpy.ops.object.mode_set(mode='OBJECT')

bpy.ops.object.select_all(action='SELECT')
bpy.ops.object.delete(confirm=False)

# ---------------------------------------------------------
# Build Nautilus Shell Geometry
# ---------------------------------------------------------
turns = 2.5
theta_min = 0.35 * math.pi
theta_max = theta_min + turns * 2.0 * math.pi
a = 0.07
b_growth = 0.168

n_rings = 220
n_pts = 64

bm = bmesh.new()
grid = []

for i in range(n_rings + 1):
    u = i / n_rings
    theta = theta_min + u * (theta_max - theta_min)

    # Taper smoothly at inner apex to avoid sharp central pinching
    if u < 0.06:
        taper = (u / 0.06) ** 1.2
    else:
        taper = 1.0

    # Smooth outward flare near aperture (living chamber opening)
    if u > 0.80:
        u_ap = (u - 0.80) / 0.20
        flare = 1.0 + 0.35 * (u_ap ** 1.6)
    else:
        u_ap = 0.0
        flare = 1.0

    r_center = a * math.exp(b_growth * theta)

    # Centerline position in XZ plane
    cx = r_center * math.cos(theta)
    cz = r_center * math.sin(theta)
    cy = 0.0
    C = Vector((cx, cy, cz))

    # Tangent vector along logarithmic spiral path
    dr_dtheta = b_growth * r_center
    dcx = dr_dtheta * math.cos(theta) - r_center * math.sin(theta)
    dcz = dr_dtheta * math.sin(theta) + r_center * math.cos(theta)
    T = Vector((dcx, 0.0, dcz)).normalized()

    # Normal & Binormal vectors
    N_rad = Vector((math.cos(theta), 0.0, math.sin(theta)))
    B_lat = Vector((0.0, 1.0, 0.0))

    # Local cross-section coordinate axes
    X_loc = (N_rad - (N_rad.dot(T)) * T).normalized()
    Y_loc = B_lat

    # Radii of cross-section
    R_x = 0.44 * r_center * taper * flare
    R_y = 0.36 * r_center * taper * flare

    ring_verts = []
    for j in range(n_pts):
        phi = (j / n_pts) * 2.0 * math.pi
        cos_p = math.cos(phi)
        sin_p = math.sin(phi)

        # Cross-section shape distortion (outer keel vs inner whorl contact)
        if cos_p >= -0.2:
            r_scale = 1.0 - 0.06 * math.cos(2.0 * phi)
        else:
            r_scale = 1.0 + 0.25 * (sin_p ** 2)

        px = R_x * cos_p * r_scale
        py = R_y * sin_p * (1.0 + 0.12 * cos_p)

        # Hyponomic sinus & ocular lobe undulation near aperture lip
        if u > 0.80:
            lip_forward = u_ap * 0.18 * r_center * (-0.4 * cos_p + 0.25 * math.cos(2.0 * phi))
        else:
            lip_forward = 0.0

        # Fine growth line ripples
        th_eff = theta + 0.35 * cos_p - 0.12 * math.cos(2.0 * phi)
        disp = 0.004 * r_center * math.sin(50.0 * th_eff)

        # Final 3D vertex position
        pos = C + (px + disp * cos_p) * X_loc + (py + disp * sin_p) * Y_loc + lip_forward * T

        v = bm.verts.new(pos)
        ring_verts.append(v)

    grid.append(ring_verts)

# Build quad faces along spiraling tube
for i in range(n_rings):
    for j in range(n_pts):
        v1 = grid[i][j]
        v2 = grid[i + 1][j]
        v3 = grid[i + 1][(j + 1) % n_pts]
        v4 = grid[i][(j + 1) % n_pts]
        bm.faces.new((v1, v2, v3, v4))

# Cap inner start ring (apex) cleanly with a smooth triangle fan
apex_center = Vector((0.0, 0.0, 0.0))
for v in grid[0]:
    apex_center += v.co
apex_center /= len(grid[0])
v_apex = bm.verts.new(apex_center)

for j in range(n_pts):
    v1 = grid[0][j]
    v2 = grid[0][(j + 1) % n_pts]
    bm.faces.new((v2, v1, v_apex))

# Create Mesh object
mesh = bpy.data.meshes.new("NautilusShellMesh")
bm.to_mesh(mesh)
bm.free()

obj = bpy.data.objects.new("NautilusShell", mesh)
bpy.context.collection.objects.link(obj)

# ---------------------------------------------------------
# Modifiers & Smooth Shading
# ---------------------------------------------------------
bpy.context.view_layer.objects.active = obj
obj.select_set(True)

# Smooth shading
bpy.ops.object.shade_smooth()

# Solidify modifier gives shell wall thickness for open hollow living chamber
solid_mod = obj.modifiers.new(name="Solidify", type="SOLIDIFY")
solid_mod.thickness = 0.016
solid_mod.offset = -1.0
solid_mod.use_even_offset = True
solid_mod.use_rim = True

# Subdivision modifier for organic smoothness
subsurf_mod = obj.modifiers.new(name="Subsurf", type="SUBSURF")
subsurf_mod.levels = 1
subsurf_mod.render_levels = 2

# ---------------------------------------------------------
# Center Object at Origin
# ---------------------------------------------------------
bpy.context.view_layer.update()
bbox = [obj.matrix_world @ Vector(b) for b in obj.bound_box]
center = sum(bbox, Vector()) / 8.0

for v in mesh.vertices:
    v.co -= center

mesh.update()
obj.location = (0, 0, 0)
obj.rotation_euler = (0.0, 0.0, math.radians(-15.0))
