import math
import bmesh
import bpy
from mathutils import Vector

# Clear existing scene completely
bpy.ops.wm.read_factory_settings(use_empty=True)


def get_leaf_point(u_side, t, L=3.0, W_max=1.55, W_lobe=1.05, H_lobe=0.48):
    """
    Parametric function for a smooth heart-shaped (cordate) leaf surface.
    u_side: normalized width position in [-1, 1] (0 is midrib)
    t: normalized length parameter in [0, 1] (0 is basal notch, 1 is leaf tip)
    """
    u = abs(u_side)
    side = 1.0 if u_side >= 0 else -1.0

    # 1. Outer boundary contour X_b(t) and Y_b(t)
    # t_lobe is the parameter position of the top of the rounded basal lobes
    t_lobe = 0.22

    if t <= t_lobe:
        s = t / t_lobe
        # Smooth quarter-sine curve rising to the rounded lobe apex
        X_b = W_lobe * math.sin(0.5 * math.pi * s)
        Y_b = H_lobe * math.sin(0.5 * math.pi * s)
    else:
        s = (t - t_lobe) / (1.0 - t_lobe)
        # Smooth width transition from lobe width to max width, then tapering to tip
        w_factor = math.sin(0.5 * math.pi * ((1.0 - s) ** 0.75))
        X_b = (W_lobe * (1.0 - s) + W_max * 1.55 * s * (1.0 - s)) * w_factor + W_lobe * (1.0 - s) * w_factor
        # Smooth Y decay from lobe height (+H_lobe) down to tip (-L)
        Y_b = H_lobe * math.cos(0.5 * math.pi * (s ** 0.85)) - L * (s ** 1.05)

    # Midrib Y coordinate along length
    Y_mid = -L * (t ** 1.1)

    # 2D interpolation across leaf width
    x = side * u * X_b
    y = (1.0 - u) * Y_mid + u * Y_b

    # 2. 3D Surface sculpting (Z-displacement)
    # Smooth transverse upward tilt across width (C1 continuous at midrib u=0, avoiding sharp V-kink)
    z_transverse = 0.22 * (math.sin(0.5 * math.pi * u) ** 1.5) * (1.0 - 0.25 * t)

    # Gentle longitudinal camber along leaf length
    z_camber = 0.16 * math.sin(math.pi * (t ** 0.75)) - 0.10 * t

    # Soft rounded lobe cupping at the base
    z_lobe = 0.0
    if t < 0.35:
        k_lobe = (1.0 - t / 0.35) ** 2
        z_lobe = -0.06 * (1.0 - math.cos(math.pi * u)) * k_lobe

    # Subtle central midrib depression
    z_midrib = -0.016 * math.exp(-((u / 0.08) ** 2))

    # Secondary branching veins (raised surface ridges)
    z_veins = 0.0
    if t > 0.1 and u > 0.04:
        vein_origins = [0.18, 0.32, 0.46, 0.60, 0.74, 0.86]
        for v_org in vein_origins:
            v_vein = v_org + 0.18 * (u ** 1.2)
            dist_v = abs(t - v_vein)
            width_v = 0.026 + 0.018 * u
            if dist_v < width_v * 2.2:
                ridge = math.exp(-((dist_v / width_v) ** 2))
                attenuation = math.sin(math.pi * u) * (1.0 - 0.3 * t) * (v_org + 0.1)
                z_veins += 0.018 * ridge * attenuation

    z = z_transverse + z_camber + z_lobe + z_midrib + z_veins

    return Vector((x, y, z))


# --- Generate Leaf Blade Mesh ---
mesh_blade = bpy.data.meshes.new("HeartLeafBladeMesh")
obj_blade = bpy.data.objects.new("HeartLeafBlade", mesh_blade)
bpy.context.collection.objects.link(obj_blade)

bm_blade = bmesh.new()

NU = 56  # Grid divisions across leaf width
NV = 76  # Grid divisions along leaf length

grid_verts = []
for j in range(NV + 1):
    t = j / NV
    row = []
    for i in range(NU + 1):
        u_side = (i / NU) * 2.0 - 1.0
        pos = get_leaf_point(u_side, t)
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

N_stem_steps = 50
N_circle = 12

stem_rings = []
for k in range(N_stem_steps + 1):
    frac = k / N_stem_steps

    if frac < 0.28:
        # Free petiole extending behind basal notch
        s = frac / 0.28
        x = 0.0
        y = 1.25 * (1.0 - s)
        z = -0.32 * ((1.0 - s) ** 1.3) - 0.015
        radius = 0.045 * (1.0 - 0.2 * s)
    else:
        # Midrib running along underside of leaf blade
        t = (frac - 0.28) / 0.72
        leaf_p = get_leaf_point(0.0, t)
        x = 0.0
        y = leaf_p.y
        z = leaf_p.z - 0.02 * (1.0 - t ** 0.7)
        radius = 0.036 * ((1.0 - t) ** 0.8) + 0.005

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


# --- Join Blade and Stem into One Single Object ---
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

# --- Modifiers for Real Volume & Smooth Organic Surface ---
# Solidify for leaf thickness
mod_solid = leaf_obj.modifiers.new(name="Solidify", type='SOLIDIFY')
mod_solid.thickness = 0.008
mod_solid.offset = -0.2

# Subdivision Surface
mod_subsurf = leaf_obj.modifiers.new(name="Subdivision", type='SUBSURF')
mod_subsurf.levels = 2
mod_subsurf.render_levels = 2

# --- Position Leaf for Elevated Viewing Perspective ---
leaf_obj.rotation_euler = (math.radians(26), math.radians(-7), math.radians(10))
leaf_obj.location = (0.0, 0.35, 0.0)