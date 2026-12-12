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
    v: normalized length position in [0, 1] (0 is basal notch indent, 1 is leaf tip)
    """
    u = abs(u_side)
    side = 1.0 if u_side >= 0 else -1.0

    # Overall Leaf Dimensions
    L_blade = 0.34   # Length from notch to tip (meters)
    W_max = 0.21     # Max half-width -> total leaf width ~0.42m

    # 1. Central Midrib Y position along leaf axis
    if v < 0.10:
        # Notch indent at top base
        y_mid = 0.04 * (1.0 - v / 0.10)
    else:
        # Midrib extending from notch base down to tip
        k_mid = (v - 0.10) / 0.90
        y_mid = -L_blade * k_mid

    # 2. Outer Edge Contour (X_edge and Y_edge)
    if v <= 0.10:
        # Basal lobes region (rounded lobes rising higher than notch)
        k = v / 0.10
        x_edge = 0.16 * (math.sin(0.5 * math.pi * k) ** 0.7)
        y_edge = y_mid + 0.08 * math.sin(math.pi * k)
    elif v <= 0.32:
        # Broad upper body of cordate leaf
        k = (v - 0.10) / 0.22
        x_edge = 0.16 + (W_max - 0.16) * math.sin(0.5 * math.pi * k)
        y_edge = y_mid
    else:
        # Tapering lower body down to a sharp pointed apex
        k = (v - 0.32) / 0.68
        # Acuminate/pointed taper formula
        taper = ((1.0 - k) ** 1.05) * (1.0 + 0.18 * math.sin(math.pi * k))
        x_edge = W_max * taper
        y_edge = y_mid

    # Interpolate interior X and Y positions across leaf width
    x = side * u * x_edge
    y = (1.0 - u) * y_mid + u * y_edge

    # 3. Z Surface Curvature (3D Sculpting)
    # Gentle parabolic transverse cupping (smooth curve across leaf halves, no sharp V-fold)
    z_cup = 0.028 * (u ** 1.8) * (math.sin(math.pi * v) ** 0.6)

    # Soft longitudinal arching along length
    z_arch = 0.022 * math.sin(math.pi * (v ** 0.75)) - 0.01 * v

    # Subtle downward curl at upper lobe edges
    z_lobe = -0.018 * (1.0 - v / 0.3) * (u ** 2) if v < 0.3 else 0.0

    # Shallow, realistic central midrib crease
    z_crease = -0.004 * math.exp(-((u / 0.06) ** 2))

    # Secondary veins (faint procedural ridges branching off midrib)
    z_veins = 0.0
    if 0.12 < v < 0.88 and u > 0.05:
        vein_origins = [0.20, 0.34, 0.48, 0.62, 0.75]
        for v_org in vein_origins:
            v_vein = v_org + 0.16 * (u ** 1.2)
            dist_v = abs(v - v_vein)
            width_v = 0.025 + 0.015 * u
            if dist_v < width_v * 2.0:
                ridge = math.exp(-((dist_v / width_v) ** 2))
                attenuation = math.sin(math.pi * u) * (1.0 - 0.4 * v)
                z_veins += 0.0025 * ridge * attenuation

    z = z_cup + z_arch + z_lobe + z_crease + z_veins

    return Vector((x, y, z))

# --- Generate Leaf Blade Mesh ---
mesh_blade = bpy.data.meshes.new("HeartLeafBladeMesh")
obj_blade = bpy.data.objects.new("HeartLeafBlade", mesh_blade)
bpy.context.collection.objects.link(obj_blade)

bm_blade = bmesh.new()

NU = 60  # Grid divisions across width
NV = 80  # Grid divisions along length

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
bmesh.ops.remove_doubles(bm_blade, verts=bm_blade.verts, dist=0.001)
bmesh.ops.recalc_face_normals(bm_blade, faces=bm_blade.faces)

bm_blade.to_mesh(mesh_blade)
bm_blade.free()

# --- Generate Petiole & Midrib Stem Mesh ---
mesh_stem = bpy.data.meshes.new("PetioleMesh")
obj_stem = bpy.data.objects.new("Petiole", mesh_stem)
bpy.context.collection.objects.link(obj_stem)

bm_stem = bmesh.new()

N_stem_steps = 40
N_circle = 12

stem_rings = []
for k in range(N_stem_steps + 1):
    t = k / N_stem_steps

    if t < 0.35:
        # Free petiole extending backwards behind basal notch
        s = t / 0.35
        x = 0.0
        y = 0.04 + 0.14 * (1.0 - s)
        z = -0.04 * ((1.0 - s) ** 1.2) - 0.005
        radius = 0.009 * (1.0 - 0.2 * s)
    else:
        # Midrib structure running along underside of leaf blade
        s = (t - 0.35) / 0.65
        v_leaf = 0.10 + s * 0.80
        leaf_p = get_leaf_point(0.0, v_leaf)
        x = 0.0
        y = leaf_p.y
        z = leaf_p.z - 0.004 * (1.0 - (s ** 0.8))
        radius = 0.007 * (1.0 - 0.7 * s) + 0.0015

    ring = []
    for c in range(N_circle):
        angle = (c / N_circle) * 2.0 * math.pi
        rx = x + radius * math.cos(angle)
        ry = y
        rz = z + radius * math.sin(angle)
        ring.append(bm_stem.verts.new((rx, ry, rz)))
    stem_rings.append(ring)

for k in range(N_stem_steps):
    r1 = stem_rings[k]
    r2 = stem_rings[k + 1]
    for c in range(N_circle):
        c_next = (c + 1) % N_circle
        bm_stem.faces.new((r1[c], r1[c_next], r2[c_next], r2[c]))

bmesh.ops.recalc_face_normals(bm_stem, faces=bm_stem.faces)
bm_stem.to_mesh(mesh_stem)
bm_stem.free()

# --- Join Blade and Petiole into Single Object ---
bpy.ops.object.select_all(action="DESELECT")
obj_blade.select_set(True)
obj_stem.select_set(True)
bpy.context.view_layer.objects.active = obj_blade
bpy.ops.object.join()

leaf_obj = bpy.context.active_object
leaf_obj.name = "Heart_Leaf"

# Smooth Shading
for poly in leaf_obj.data.polygons:
    poly.use_smooth = True

# --- Add Modifiers ---
# Solidify for natural leaf thickness
mod_solid = leaf_obj.modifiers.new(name="Solidify", type='SOLIDIFY')
mod_solid.thickness = 0.0015
mod_solid.offset = -0.2

# Subdivision Surface for smooth organic mesh
mod_subsurf = leaf_obj.modifiers.new(name="Subdivision", type='SUBSURF')
mod_subsurf.levels = 2
mod_subsurf.render_levels = 2

# --- Position Leaf for Elevated Perspective ---
leaf_obj.rotation_euler = (math.radians(35), math.radians(-10), math.radians(15))
leaf_obj.location = (0.0, 0.0, 0.0)