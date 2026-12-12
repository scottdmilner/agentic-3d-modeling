import math
import bmesh
import bpy
from mathutils import Vector

# Clear existing scene
bpy.ops.wm.read_factory_settings(use_empty=True)

def get_leaf_point(u_side, v, L=2.4, W_max=1.35, W_lobe=0.85, H_lobe=0.45, Y_wide_drop=0.35):
    """
    Calculates 3D position (X, Y, Z) for a broad cordate (heart-shaped) leaf surface.
    u_side: normalized width position in [-1, 1] (0 is central midrib)
    v: normalized length position in [0, 1] (0 is basal notch, 1 is leaf tip)
    """
    u = abs(u_side)
    side = 1.0 if u_side >= 0 else -1.0

    # 2D Cordate Boundary Contour
    if v <= 0.25:
        t = v / 0.25
        # Upper base with two broad rounded lobes rising above the central notch cleft
        X_b = W_lobe * math.sin(math.pi * 0.5 * t) + (W_max - W_lobe) * (t ** 2)
        Y_b = H_lobe * math.sin(math.pi * t) - Y_wide_drop * (t ** 2)
    else:
        k = (v - 0.25) / 0.75
        # Lower leaf body tapering smoothly from wide shoulder to a sharp pointed tip
        X_b = W_max * ((1.0 - k) ** 0.70) * (1.0 - 0.10 * k)
        Y_b = -Y_wide_drop - (L - Y_wide_drop) * (k ** 1.05)

    Y_mid = -L * (v ** 1.05)

    # Interpolate interior X and Y positions
    x = side * u * X_b
    y = (1.0 - u ** 2) * Y_mid + (u ** 2) * Y_b

    # 3D Leaf Surface Sculpting (Z-displacement)
    # 1. Gentle transverse upward curve (V-saucer shape)
    z_v_shape = 0.14 * (u ** 1.7) * (1.0 - 0.25 * v)

    # 2. Longitudinal arch (camber along leaf length)
    z_arch = 0.15 * math.sin(math.pi * (v ** 0.85)) - 0.05 * v

    # 3. Subtle downward roll at upper lobe margins
    z_lobe = -0.07 * math.sin(math.pi * min(v / 0.3, 1.0)) * (u ** 2)

    # 4. Central midrib crease on upper surface
    z_crease = -0.025 * math.exp(-((u / 0.06) ** 2))

    # 5. Secondary veins relief (raised ridges branching off midrib towards margins)
    z_veins = 0.0
    if v >= 0.08 and u > 0.04:
        vein_origins = [0.12, 0.25, 0.40, 0.55, 0.70, 0.83]
        for v_org in vein_origins:
            v_vein = v_org + 0.16 * (u ** 1.1)
            dist_v = abs(v - v_vein)
            width_v = 0.022 + 0.012 * u
            if dist_v < width_v * 2.5:
                ridge = math.exp(-((dist_v / width_v) ** 2))
                attenuation = math.sin(math.pi * u) * (1.0 - 0.2 * v) * (v_org + 0.1)
                z_veins += 0.015 * ridge * attenuation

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

# Clean up coincident vertices at notch & tip
bmesh.ops.remove_doubles(bm_blade, verts=bm_blade.verts, dist=0.001)
bmesh.ops.recalc_face_normals(bm_blade, faces=bm_blade.faces)

bm_blade.to_mesh(mesh_blade)
bm_blade.free()

# Apply Solidify to the leaf blade grid to give it realistic thickness
mod_solid = obj_blade.modifiers.new(name="Solidify", type='SOLIDIFY')
mod_solid.thickness = 0.010
mod_solid.offset = 0.0

bpy.context.view_layer.objects.active = obj_blade
bpy.ops.object.modifier_apply(modifier="Solidify")

# --- Generate Single Continuous Petiole (Stem) Mesh ---
mesh_petiole = bpy.data.meshes.new("PetioleMesh")
obj_petiole = bpy.data.objects.new("Petiole", mesh_petiole)
bpy.context.collection.objects.link(obj_petiole)

bm_petiole = bmesh.new()

N_petiole_steps = 32
N_petiole_circle = 14
petiole_length = 0.95
z_notch = get_leaf_point(0.0, 0.0).z

petiole_rings = []
for k in range(N_petiole_steps + 1):
    t = k / N_petiole_steps

    # Position along single curving petiole extending away from notch cleft
    y_c = t * petiole_length
    z_c = z_notch - 0.24 * (t ** 1.3) - 0.02 * t
    pos_c = Vector((0.0, y_c, z_c))

    # Curve tangent vector
    dy = petiole_length
    dz = -0.24 * 1.3 * (t ** 0.3) - 0.02
    dir_t = Vector((0.0, dy, dz)).normalized()

    # Local coordinate frame perpendicular to tangent
    norm_x = Vector((1.0, 0.0, 0.0))
    norm_binorm = dir_t.cross(norm_x).normalized()

    # Tapered radius from leaf base to stem end
    radius = 0.042 * (1.0 - 0.32 * t)

    ring = []
    for c in range(N_petiole_circle):
        angle = (c / N_petiole_circle) * 2.0 * math.pi
        offset = radius * (math.cos(angle) * norm_x + math.sin(angle) * norm_binorm)
        ring.append(bm_petiole.verts.new(pos_c + offset))
    petiole_rings.append(ring)

# Create tube quad faces
for k in range(N_petiole_steps):
    r1 = petiole_rings[k]
    r2 = petiole_rings[k + 1]
    for c in range(N_petiole_circle):
        c_next = (c + 1) % N_petiole_circle
        bm_petiole.faces.new((r1[c], r1[c_next], r2[c_next], r2[c]))

# Cap both ends of the petiole tube
bm_petiole.faces.new(petiole_rings[0])
bm_petiole.faces.new(reversed(petiole_rings[-1]))

bmesh.ops.recalc_face_normals(bm_petiole, faces=bm_petiole.faces)
bm_petiole.to_mesh(mesh_petiole)
bm_petiole.free()

# --- Join Blade and Petiole into One Clean Object ---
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

# --- Add Subdivision Modifier for Smooth Organic Curves ---
mod_subsurf = leaf_obj.modifiers.new(name="Subdivision", type='SUBSURF')
mod_subsurf.levels = 2
mod_subsurf.render_levels = 2

# --- Position Leaf for Elevated Viewing Perspective ---
leaf_obj.rotation_euler = (math.radians(24), math.radians(-5), math.radians(12))
leaf_obj.location = (0.0, 0.2, 0.0)