import math
import bmesh
import bpy
import mathutils

# ------------------------------------------------------------------------------
# 1. Clear default scene
# ------------------------------------------------------------------------------
bpy.ops.wm.read_factory_settings(use_empty=True)
for obj in list(bpy.data.objects):
    bpy.data.objects.remove(obj, do_unlink=True)
bpy.context.scene.cursor.location = (0, 0, 0)

# ------------------------------------------------------------------------------
# 2. Parameters for Auger Shell Geometry
# ------------------------------------------------------------------------------
NUM_TURNS = 15
STEPS_PER_TURN = 32
U_STEPS = NUM_TURNS * STEPS_PER_TURN  # Total axial spiral steps
V_STEPS = 28  # Profile cross-section steps

HEIGHT = 6.5
R_BASE = 0.85
R_WHORL_RATIO = 0.40

# Create object and mesh
mesh = bpy.data.meshes.new("AugerShellMesh")
obj = bpy.data.objects.new("AugerShell", mesh)
bpy.context.collection.objects.link(obj)
bpy.context.view_layer.objects.active = obj
obj.select_set(True)

bm = bmesh.new()
grid_verts = []

# ------------------------------------------------------------------------------
# 3. Generate Shell Surface Grid
# ------------------------------------------------------------------------------
for u_idx in range(U_STEPS + 1):
    t = u_idx / U_STEPS  # 0 at apex (top tip), 1 at base aperture
    w = t**1.06  # Power law radius growth

    theta = 2.0 * math.pi * NUM_TURNS * t
    R_c = R_BASE * w
    Z_c = HEIGHT * (1.0 - w) - (HEIGHT * 0.5)  # Vertically centered around origin

    # Axis vectors for current spiral turn
    cos_t = math.cos(theta)
    sin_t = math.sin(theta)
    e_r = mathutils.Vector((cos_t, sin_t, 0.0))
    e_theta = mathutils.Vector((-sin_t, cos_t, 0.0))
    e_z = mathutils.Vector((0.0, 0.0, 1.0))

    # Center position of whorl tube
    C = mathutils.Vector((R_c * cos_t, R_c * sin_t, Z_c))

    # Siphonal canal twist at the lower aperture (t > 0.94)
    if t > 0.94:
        f_siph = (t - 0.94) / 0.06
        C += (
            e_r * (0.12 * f_siph)
            + e_theta * (0.08 * f_siph)
            - e_z * (0.15 * f_siph)
        )

    # Whorl profile scale
    r_w = R_c * R_WHORL_RATIO * (0.35 + 0.65 * math.sqrt(max(0.0, t)))
    if t < 0.04:
        # Sharp apex tip tapering
        r_w *= t / 0.04

    row = []
    for v_idx in range(V_STEPS):
        phi = 2.0 * math.pi * v_idx / V_STEPS

        # Surface sculpture features
        # 1. Subsutural helical band (groove & ridge near top of each whorl)
        subsutural_groove = -0.07 * math.exp(-(((phi - 1.0) / 0.35) ** 2))
        subsutural_ridge = 0.05 * math.exp(-(((phi - 0.65) / 0.25) ** 2))

        # 2. Fine spiral striae (cords)
        striae = 0.018 * r_w * math.sin(9.0 * phi)

        # 3. Slanted axial growth ribs (wavy vertical surface patterns)
        rib_phase = 18.0 * theta - 2.2 * phi
        rib_sin = math.sin(rib_phase)
        rib_shape = math.copysign(abs(rib_sin) ** 1.5, rib_sin)
        rib_amp = (
            0.042
            * r_w
            * rib_shape
            * max(0.0, math.cos(phi - 0.2))
            * (0.2 + 0.8 * t)
        )

        # Base whorl profile shape
        r_base_shape = (
            1.0 + 0.14 * math.cos(phi - 0.1) - 0.05 * math.cos(2.0 * (phi - 0.1))
        )
        r_prof = (
            r_w * (r_base_shape + subsutural_groove + subsutural_ridge)
            + striae
            + rib_amp
        )

        z_prof = r_w * 1.35 * (math.sin(phi) - 0.07 * math.sin(2.0 * phi))

        # Aperture outer lip flare on final turn
        if t > 0.88:
            f_ap = (t - 0.88) / 0.12
            if math.cos(phi) > -0.2:
                r_prof *= 1.0 + 0.28 * f_ap * max(0.0, math.cos(phi))
            if math.sin(phi) < 0:
                z_prof -= 0.18 * f_ap * r_w * abs(math.sin(phi))

        # 3D Position calculation
        offset = (
            e_r * (r_prof * math.cos(phi))
            + e_theta * (r_prof * 0.12 * math.sin(phi))
            + e_z * z_prof
        )

        pos = C + offset
        v = bm.verts.new(pos)
        row.append(v)

    grid_verts.append(row)

# ------------------------------------------------------------------------------
# 4. Construct BMesh Faces
# ------------------------------------------------------------------------------
for u in range(U_STEPS):
    for v in range(V_STEPS):
        v_next = (v + 1) % V_STEPS
        v1 = grid_verts[u][v]
        v2 = grid_verts[u + 1][v]
        v3 = grid_verts[u + 1][v_next]
        v4 = grid_verts[u][v_next]
        bm.faces.new([v1, v2, v3, v4])

# Construct hollow inner aperture cavity at base rim (u = U_STEPS)
rim_verts = grid_verts[U_STEPS]
center_aperture = mathutils.Vector((0, 0, 0))
for v in rim_verts:
    center_aperture += v.co
center_aperture /= len(rim_verts)

inner_loop = []
for v in rim_verts:
    dir_in = (center_aperture - v.co).normalized()
    new_co = v.co + dir_in * 0.12 + mathutils.Vector((0, 0, 0.15))
    iv = bm.verts.new(new_co)
    inner_loop.append(iv)

for i in range(V_STEPS):
    i_next = (i + 1) % V_STEPS
    bm.faces.new(
        [
            rim_verts[i],
            rim_verts[i_next],
            inner_loop[i_next],
            inner_loop[i],
        ]
    )

# Deep inner cavity cap
deep_vert = bm.verts.new(center_aperture + mathutils.Vector((0, 0, 0.6)))
for i in range(V_STEPS):
    i_next = (i + 1) % V_STEPS
    bm.faces.new([inner_loop[i], inner_loop[i_next], deep_vert])

# ------------------------------------------------------------------------------
# 5. Clean Up & Finalize Object
# ------------------------------------------------------------------------------
# Weld tip vertices into a sharp apex cap
bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=0.001)
bmesh.ops.recalc_face_normals(bm, faces=bm.faces)

bm.to_mesh(mesh)
bm.free()

# Set smooth shading
bpy.ops.object.shade_smooth()

# Apply Subdivision Surface Modifier for high quality surface finish
subsurf = obj.modifiers.new(name="Subsurf", type="SUBSURF")
subsurf.levels = 2
subsurf.render_levels = 2
if subsurf.levels > 0:
    bpy.ops.object.modifier_apply(modifier=subsurf.name)