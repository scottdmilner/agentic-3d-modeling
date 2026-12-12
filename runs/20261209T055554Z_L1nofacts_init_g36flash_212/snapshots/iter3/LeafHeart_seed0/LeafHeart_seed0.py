import math
import bmesh
import bpy
from mathutils import Vector

# Clear existing scene
bpy.ops.wm.read_factory_settings(use_empty=True)

def get_leaf_point(u_side, v):
    """
    Calculates 3D position (X, Y, Z) for a broad heart-shaped (cordate) leaf surface.
    u_side: normalized width position in [-1, 1] (0 is central midrib)
    v: normalized length position in [0, 1] (0 is basal notch, 1 is leaf tip)
    """
    u = abs(u_side)
    side = 1.0 if u_side >= 0 else -1.0

    L = 2.2         # Total length of blade from notch to tip
    W_max = 1.08    # Half-width (~2.16 total width for broad silhouette)
    H_lobe = 0.48   # Lobe height extending above the notch

    # Midrib Y position (runs from notch y=0 at v=0 down to tip y=-L at v=1)
    Y_mid = -v * L

    # Width profile along leaf length v
    X_edge = W_max * (v ** 0.5) * ((1.0 - v) ** 0.65) * 2.3

    # Rounded top lobes extending above the basal notch for v < 0.35
    if v < 0.35:
        lobe_lift = H_lobe * (math.sin(math.pi * (v / 0.35)) ** 0.9)
    else:
        lobe_lift = 0.0

    Y_edge = -v * L + lobe_lift

    # Interpolate interior surface (X, Y) between midrib (u=0) and edge (u=1)
    x = side * u * X_edge
    y = (1.0 - u) * Y_mid + u * Y_edge

    # 3D Surface Sculpting
    # 1. Transverse dish cupping across width
    z_dish = 0.075 * (u ** 1.4) * (1.0 - 0.25 * v)

    # 2. Longitudinal camber curve along length
    z_arch = 0.08 * math.sin(math.pi * v) - 0.035 * v

    # 3. Upper lobe 3D curvature roll
    z_lobe = 0.045 * math.sin(math.pi * (v / 0.35)) * (u ** 0.8) if v < 0.35 else 0.0

    # 4. Central sunken midrib crease along top surface
    z_crease = -0.03 * math.exp(-((u / 0.06) ** 2))

    # 5. Faint surface secondary vein ridges
    z_veins = 0.0
    if 0.10 < v < 0.88 and u > 0.05:
        vein_origins = [0.15, 0.28, 0.42, 0.56, 0.70, 0.83]
        for v_org in vein_origins:
            v_vein = v_org + 0.13 * (u ** 1.1)
            dist_v = abs(v - v_vein)
            width_v = 0.022
            if dist_v < width_v * 2.0:
                ridge = math.exp(-((dist_v / width_v) ** 2))
                atten = math.sin(math.pi * u) * (1.0 - 0.6 * v)
                z_veins += 0.012 * ridge * atten

    z = z_dish + z_arch + z_lobe + z_crease + z_veins

    return Vector((x, y, z))

# --- Build Leaf Blade Mesh ---
mesh_blade = bpy.data.meshes.new("HeartLeafBladeMesh")
obj_blade = bpy.data.objects.new("HeartLeafBlade", mesh_blade)
bpy.context.collection.objects.link(obj_blade)

bm_blade = bmesh.new()

NU = 60
NV = 80

grid_verts = []
for j in range(NV + 1):
    v = j / NV
    row = []
    for i in range(NU + 1):
        u_side = (i / NU) * 2.0 - 1.0
        pos = get_leaf_point(u_side, v)
        vert = bm_blade.verts.new(pos)
        row.append(vert)
    grid_verts.append(row)

for j in range(NV):
    for i in range(NU):
        v0 = grid_verts[j][i]
        v1 = grid_verts[j][i + 1]
        v2 = grid_verts[j + 1][i + 1]
        v3 = grid_verts[j + 1][i]
        bm_blade.faces.new((v0, v1, v2, v3))

# Clean up coincident vertices at notch & tip
bmesh.ops.remove_doubles(bm_blade, verts=bm_blade.verts, dist=0.002)
bmesh.ops.recalc_face_normals(bm_blade, faces=bm_blade.faces)

bm_blade.to_mesh(mesh_blade)
bm_blade.free()

# Tag blade vertices so Solidify modifier only affects the leaf blade
vg_blade = obj_blade.vertex_groups.new(name="BladeGroup")
blade_vindices = [v.index for v in obj_blade.data.vertices]
vg_blade.add(blade_vindices, 1.0, 'REPLACE')

# --- Build Single Petiole Stem Mesh ---
mesh_petiole = bpy.data.meshes.new("PetioleMesh")
obj_petiole = bpy.data.objects.new("Petiole", mesh_petiole)
bpy.context.collection.objects.link(obj_petiole)

bm_petiole = bmesh.new()

N_petiole_steps = 30
N_circle = 14

petiole_rings = []
for k in range(N_petiole_steps + 1):
    s = k / N_petiole_steps  # 0 at stem base, 1 at leaf notch
    x = 0.0
    y = 0.75 * (1.0 - s)
    z = -0.22 * ((1.0 - s) ** 1.3) - 0.01
    radius = 0.042 * (1.0 - 0.25 * s) + 0.008

    ring = []
    for c in range(N_circle):
        angle = (c / N_circle) * 2.0 * math.pi
        rx = x + radius * math.cos(angle)
        ry = y
        rz = z + radius * math.sin(angle)
        ring.append(bm_petiole.verts.new((rx, ry, rz)))
    petiole_rings.append(ring)

# Create petiole tube faces
for k in range(N_petiole_steps):
    r1 = petiole_rings[k]
    r2 = petiole_rings[k + 1]
    for c in range(N_circle):
        c_next = (c + 1) % N_circle
        bm_petiole.faces.new((r1[c], r1[c_next], r2[c_next], r2[c]))

# Cap petiole base
bm_petiole.faces.new(reversed(petiole_rings[0]))

bmesh.ops.recalc_face_normals(bm_petiole, faces=bm_petiole.faces)
bm_petiole.to_mesh(mesh_petiole)
bm_petiole.free()

# --- Join Blade and Petiole into Single Object ---
bpy.ops.object.select_all(action="DESELECT")
obj_blade.select_set(True)
obj_petiole.select_set(True)
bpy.context.view_layer.objects.active = obj_blade
bpy.ops.object.join()

leaf_obj = bpy.context.active_object
leaf_obj.name = "Heart_Leaf"

# Smooth Shading
for poly in leaf_obj.data.polygons:
    poly.use_smooth = True

# Solidify modifier applied strictly to leaf blade group to prevent stem artifacts
mod_solid = leaf_obj.modifiers.new(name="Solidify", type='SOLIDIFY')
mod_solid.vertex_group = "BladeGroup"
mod_solid.thickness = 0.008
mod_solid.offset = -0.2

# Subdivision Surface for smooth organic curvature
mod_subsurf = leaf_obj.modifiers.new(name="Subdivision", type='SUBSURF')
mod_subsurf.levels = 2
mod_subsurf.render_levels = 2

# Orientation for an elevated viewing angle
leaf_obj.rotation_euler = (math.radians(32), math.radians(-6), math.radians(10))
leaf_obj.location = (0.0, 0.2, 0.0)