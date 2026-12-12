import math
import bmesh
import bpy
from mathutils import Vector

# Clear existing scene
bpy.ops.wm.read_factory_settings(use_empty=True)

def get_leaf_point(u_side, v, L=2.2, W_max=1.15, W_lobe=0.85, H_lobe=0.38):
    """
    Calculates 3D position (X, Y, Z) for a broad, gently curved heart-shaped (cordate) leaf surface.
    u_side: normalized width position in [-1, 1] (0 is central midrib)
    v: normalized length position in [0, 1] (0 is basal notch, 1 is leaf tip)
    """
    s = abs(u_side)
    side = 1.0 if u_side >= 0 else -1.0

    # Lobe curve dip at the base (y < 0 for mid-lobe region, 0 at notch and edge)
    y_base = -H_lobe * math.sin(math.pi * (s ** 0.85))

    # Margin width at length v
    w_edge = ((1.0 - v) ** 0.45) * (W_lobe + (W_max - W_lobe) * math.sin(math.pi * (v ** 0.55)))

    # 2D Position (X, Y)
    x = side * s * w_edge
    y = (1.0 - v) * y_base + v * L

    # 3D Leaf Surface Sculpting (Z-displacement) - gentle, natural curvature
    # 1. Broad, gentle transverse cupping (slightly raised edges, no harsh folds)
    z_v_shape = 0.065 * (s ** 1.3) * (1.0 - 0.3 * v)

    # 2. Smooth longitudinal arching along the length
    z_arch = 0.05 * math.sin(math.pi * (v ** 0.75))

    # 3. Soft central midrib crease depression
    z_crease = -0.02 * math.exp(-((s / 0.06) ** 2))

    # 4. Faint secondary vein ridges
    z_veins = 0.0
    if v > 0.08 and s > 0.05:
        vein_origins = [0.15, 0.30, 0.45, 0.60, 0.75]
        for v_org in vein_origins:
            # Curved vein path angled forward from midrib
            v_vein = v_org + 0.16 * (s ** 1.1)
            dist_v = abs(v - v_vein)
            width_v = 0.025 + 0.015 * s
            if dist_v < width_v * 2.0:
                ridge = math.exp(-((dist_v / width_v) ** 2))
                attenuation = math.sin(math.pi * s) * (1.0 - 0.4 * v)
                z_veins += 0.008 * ridge * attenuation

    z = z_v_shape + z_arch + z_crease + z_veins

    return Vector((x, y, z))

# --- Generate Leaf Blade Mesh ---
mesh_blade = bpy.data.meshes.new("HeartLeafBladeMesh")
obj_blade = bpy.data.objects.new("HeartLeafBlade", mesh_blade)
bpy.context.collection.objects.link(obj_blade)

bm_blade = bmesh.new()

NU = 64  # Grid divisions across leaf width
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

# Clean up coincident vertices at notch & tip
bmesh.ops.remove_doubles(bm_blade, verts=bm_blade.verts, dist=0.002)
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
    t = k / N_stem_steps

    if t < 0.30:
        # Petiole section extending behind the basal notch
        s = t / 0.30
        x = 0.0
        y = -0.65 * (1.0 - s)
        notch_p = get_leaf_point(0.0, 0.0)
        z = notch_p.z - 0.18 * ((1.0 - s) ** 1.2) - 0.015
        radius = 0.042 * (1.0 - 0.18 * s)
    else:
        # Midrib running along underside of leaf blade
        s = (t - 0.30) / 0.70
        leaf_p = get_leaf_point(0.0, s * 0.85)
        x = 0.0
        y = leaf_p.y
        z = leaf_p.z - 0.018 * ((1.0 - s) ** 0.6)
        radius = 0.034 * ((1.0 - s) ** 0.8) + 0.005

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
# Solidify for realistic thin leaf blade
mod_solid = leaf_obj.modifiers.new(name="Solidify", type='SOLIDIFY')
mod_solid.thickness = 0.008
mod_solid.offset = -0.1

# Subdivision Surface for smooth organic curvature
mod_subsurf = leaf_obj.modifiers.new(name="Subdivision", type='SUBSURF')
mod_subsurf.levels = 2
mod_subsurf.render_levels = 2

# --- Position Leaf for Elevated Viewing ---
leaf_obj.rotation_euler = (math.radians(22), math.radians(-5), math.radians(12))
leaf_obj.location = (0.0, -0.3, 0.0)