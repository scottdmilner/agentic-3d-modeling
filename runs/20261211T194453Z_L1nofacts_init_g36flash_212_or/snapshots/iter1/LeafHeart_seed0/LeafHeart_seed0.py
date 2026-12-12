import math
import bmesh
import bpy
from mathutils import Vector

# Clear existing scene
bpy.ops.wm.read_factory_settings(use_empty=True)

def get_leaf_point(u_side, v, L=2.2, W_max=1.45, W_lobe=1.05, H_lobe=0.65):
    """
    Calculates 3D position (X, Y, Z) for a broad heart-shaped (cordate) leaf surface.
    u_side: normalized width position in [-1, 1] (0 is central midrib)
    v: normalized length position in [0, 1] (0 is basal notch, 1 is leaf tip)
    """
    u = abs(u_side)
    side = 1.0 if u_side >= 0 else -1.0

    v_lobe = 0.22  # Fraction of grid parameter dedicated to the rounded basal lobes

    if v < v_lobe:
        # Basal Lobes Region: Smoothly curved rounded lobes arching upward & outward from notch
        t = v / v_lobe
        X_b = W_lobe * math.sin(0.5 * math.pi * t)
        Y_b = H_lobe * math.sin(math.pi * t)
        Y_mid = 0.0
    else:
        # Main Leaf Body Region: Broad silhouette tapering smoothly down to point tip
        k = (v - v_lobe) / (1.0 - v_lobe)
        # Broad width expansion in middle section for wide cordate silhouette
        w_spread = math.sin(math.pi * (k ** 0.45))
        X_b = ((1.0 - k) ** 0.65) * (W_lobe + (W_max - W_lobe + 0.35) * w_spread)
        Y_mid = -k * L
        Y_b = Y_mid - 0.15 * math.sin(math.pi * k)

    # Interpolate interior X and Y positions
    x = side * u * X_b
    y = (1.0 - u) * Y_mid + u * Y_b

    # 3D Leaf Surface Sculpting (Z-displacement)
    # 1. Transverse V-shape fold (leaf edges lift upward from midrib)
    z_v_shape = 0.30 * (u ** 0.8) * (1.0 - 0.2 * v)

    # 2. Longitudinal camber / arch along leaf length
    if v >= v_lobe:
        k_arch = (v - v_lobe) / (1.0 - v_lobe)
        z_arch = 0.22 * math.sin(math.pi * (k_arch ** 0.75)) - 0.06 * k_arch
    else:
        t_arch = v / v_lobe
        z_arch = 0.18 * math.sin(0.5 * math.pi * t_arch)

    # 3. Lobe 3D cupping
    z_lobe = 0.12 * math.sin(math.pi * (v / v_lobe)) * (u ** 1.2) if v < v_lobe else 0.0

    # 4. Central midrib trough / crease
    z_crease = -0.035 * math.exp(-((u / 0.045) ** 2))

    # 5. Faint secondary vein ridges
    z_veins = 0.0
    if v >= 0.10 and u > 0.05:
        vein_origins = [0.15, 0.28, 0.42, 0.56, 0.70, 0.84]
        for v_org in vein_origins:
            v_vein = v_org + 0.18 * (u ** 1.2)
            dist_v = abs(v - v_vein)
            width_v = 0.022 + 0.015 * u
            if dist_v < width_v * 2.5:
                ridge = math.exp(-((dist_v / width_v) ** 2))
                attenuation = math.sin(math.pi * u) * (1.0 - 0.3 * v)
                z_veins += 0.025 * ridge * attenuation

    z = z_v_shape + z_arch + z_lobe + z_crease + z_veins

    return Vector((x, y, z))

# --- Generate Leaf Blade Mesh ---
mesh_blade = bpy.data.meshes.new("HeartLeafBladeMesh")
obj_blade = bpy.data.objects.new("HeartLeafBlade", mesh_blade)
bpy.context.collection.objects.link(obj_blade)

bm_blade = bmesh.new()

NU = 60  # Grid divisions across leaf width
NV = 80  # Grid divisions along leaf length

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

# Clean up coincident vertices at basal notch & tip
bmesh.ops.remove_doubles(bm_blade, verts=bm_blade.verts, dist=0.005)
bmesh.ops.recalc_face_normals(bm_blade, faces=bm_blade.faces)

bm_blade.to_mesh(mesh_blade)
bm_blade.free()

# --- Generate Petiole & Midrib Stem Mesh ---
mesh_stem = bpy.data.meshes.new("PetioleMesh")
obj_stem = bpy.data.objects.new("Petiole", mesh_stem)
bpy.context.collection.objects.link(obj_stem)

bm_stem = bmesh.new()

N_stem_steps = 48
N_circle = 12

stem_rings = []
for k in range(N_stem_steps + 1):
    t = k / N_stem_steps

    if t < 0.28:
        # Petiole section extending behind basal notch
        s = t / 0.28
        x = 0.0
        y = 0.95 * (1.0 - s)
        z = -0.28 * ((1.0 - s) ** 1.3) - 0.02
        radius = 0.048 * (1.0 - 0.20 * s)
    else:
        # Midrib running along underside of leaf blade
        s = (t - 0.28) / 0.72
        leaf_p = get_leaf_point(0.0, s)
        x = 0.0
        y = leaf_p.y
        z = leaf_p.z - 0.022 * (1.0 - s ** 0.8)
        radius = 0.038 * ((1.0 - s) ** 0.75) + 0.006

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

# --- Join Blade and Stem into One Object ---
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
# Solidify for realistic leaf thickness
mod_solid = leaf_obj.modifiers.new(name="Solidify", type='SOLIDIFY')
mod_solid.thickness = 0.012
mod_solid.offset = -0.2

# Subdivision Surface for smooth organic curvature
mod_subsurf = leaf_obj.modifiers.new(name="Subdivision", type='SUBSURF')
mod_subsurf.levels = 2
mod_subsurf.render_levels = 2

# --- Position Leaf for Elevated Viewing ---
leaf_obj.rotation_euler = (math.radians(28), math.radians(-6), math.radians(10))
leaf_obj.location = (0.0, 0.3, 0.0)
