import bpy
import bmesh
import math

# ---------------------------------------------------------
# 1. Clear Default Scene & Reset Cursor
# ---------------------------------------------------------
if bpy.context.object and bpy.context.object.mode != 'OBJECT':
    bpy.ops.object.mode_set(mode='OBJECT')

bpy.ops.object.select_all(action='SELECT')
bpy.ops.object.delete(use_global=False)

bpy.context.scene.cursor.location = (0, 0, 0)

# ---------------------------------------------------------
# 2. Create Object and Mesh
# ---------------------------------------------------------
mesh = bpy.data.meshes.new("BananaLeafMesh")
obj = bpy.data.objects.new("BananaLeaf", mesh)
bpy.context.collection.objects.link(obj)

bpy.context.view_layer.objects.active = obj
obj.select_set(True)

bm = bmesh.new()

# ---------------------------------------------------------
# 3. Parameters for Leaf Blade & Midrib
# ---------------------------------------------------------
N_V = 160  # Resolution along length (Y axis)
N_U = 61   # Resolution across width (X axis, odd so center is u=0)

y_start = 0.6   # Blade starts after petiole stem
y_end = 3.2     # Tip of leaf blade
L = y_end - y_start

# Natural leaf splits: (v_center, u_start_threshold, v_half_width, side: -1=left, 1=right, 0=both)
splits = [
    (0.25, 0.55, 0.020, -1),
    (0.36, 0.40, 0.025, 1),
    (0.48, 0.45, 0.018, -1),
    (0.58, 0.28, 0.030, 1),
    (0.67, 0.35, 0.022, -1),
    (0.76, 0.22, 0.028, 1),
    (0.85, 0.18, 0.020, 0),
    (0.92, 0.12, 0.015, -1),
]

# ---------------------------------------------------------
# 4. Generate Leaf Blade Geometry
# ---------------------------------------------------------
grid_verts = []

for i in range(N_V):
    row = []
    v = i / (N_V - 1)
    y = y_start + v * L

    # Leaf blade width envelope profile w(v)
    if v < 0.08:
        w = 0.06 + (v / 0.08) * 0.45
    else:
        w = 0.72 * math.sin(math.pi * (v ** 0.65)) * math.sqrt(max(0.0, 1.0 - v ** 2.8)) + 0.02

    # Longitudinal arch (Z height along midrib)
    z_mid = 0.42 * math.sin(math.pi * (v ** 0.82)) - 0.15 * v

    for j in range(N_U):
        u = (j / (N_U - 1)) * 2.0 - 1.0  # Normalized width -1.0 to 1.0
        abs_u = abs(u)

        x = u * w

        # Transverse droop away from midrib
        z_droop = -(0.24 + 0.16 * v) * (abs_u ** 1.75)

        # Shallow central V-channel near midrib attachment
        z_keel = 0.025 * math.exp(-8.0 * abs_u)

        # Fine lateral parallel veins running outward at an angle (~65 deg)
        vein_phase = v * 42.0 - 0.32 * abs_u
        z_vein = 0.0038 * math.sin(2.0 * math.pi * vein_phase) * (1.0 - 0.4 * abs_u)

        z = z_mid + z_droop + z_keel + z_vein

        # Slight edge curl/flurry near natural split zones
        u_side = 1 if u > 0 else -1
        for (v_sp, u_sp_start, v_w, side) in splits:
            if side == 0 or side == u_side:
                dv = abs(v - v_sp)
                if dv < v_w * 1.5 and abs_u > u_sp_start:
                    t_split = (abs_u - u_sp_start) / (1.0 - u_sp_start + 1e-4)
                    z -= 0.018 * t_split * math.exp(- (dv / v_w) ** 2)

        v_mesh = bm.verts.new((x, y, z))
        row.append(v_mesh)
    grid_verts.append(row)

# Build blade faces with natural slit gaps
for i in range(N_V - 1):
    v_frac = (i + 0.5) / (N_V - 1)
    for j in range(N_U - 1):
        u_center = ((j + 0.5) / (N_U - 1)) * 2.0 - 1.0
        abs_u = abs(u_center)
        u_side = 1 if u_center > 0 else -1

        skip_face = False
        for (v_sp, u_sp_start, v_w, side) in splits:
            if side == 0 or side == u_side:
                if abs(v_frac - v_sp) < (v_w * 0.45) and abs_u > u_sp_start:
                    skip_face = True
                    break

        if not skip_face:
            v1 = grid_verts[i][j]
            v2 = grid_verts[i + 1][j]
            v3 = grid_verts[i + 1][j + 1]
            v4 = grid_verts[i][j + 1]
            bm.faces.new((v1, v2, v3, v4))

# ---------------------------------------------------------
# 5. Generate Petiole & Midrib Trunk Geometry
# ---------------------------------------------------------
N_STEM = 120
R_SEG = 14
stem_rings = []

for i in range(N_STEM):
    t = i / (N_STEM - 1)
    y_s = t * y_end

    if y_s < y_start:
        # Petiole stem below leaf blade
        t_stalk = y_s / y_start
        z_s = -0.12 * (1.0 - t_stalk ** 1.5)
        r = 0.038 * (1.0 - 0.2 * t_stalk)
    else:
        # Midrib extending along blade
        v_eff = (y_s - y_start) / L
        z_s = 0.42 * math.sin(math.pi * (v_eff ** 0.82)) - 0.15 * v_eff
        r = 0.030 * (1.0 - 0.90 * (v_eff ** 0.75))

    ring = []
    for r_i in range(R_SEG):
        angle = (r_i / R_SEG) * 2.0 * math.pi
        dx = r * math.sin(angle)
        dz = r * math.cos(angle)

        # Flatten/channel the top of the midrib (D-shaped cross-section)
        if dz > 0:
            dz *= 0.45

        v_stem = bm.verts.new((dx, y_s, z_s + dz - 0.006))
        ring.append(v_stem)
    stem_rings.append(ring)

# Build midrib faces
for i in range(N_STEM - 1):
    for j in range(R_SEG):
        j_next = (j + 1) % R_SEG
        v1 = stem_rings[i][j]
        v2 = stem_rings[i + 1][j]
        v3 = stem_rings[i + 1][j_next]
        v4 = stem_rings[i][j_next]
        bm.faces.new((v1, v2, v3, v4))

# Caps for stem base
bm.faces.new(reversed(stem_rings[0]))

# ---------------------------------------------------------
# 6. Clean Up & Finalize BMesh
# ---------------------------------------------------------
# Remove unused floating vertices from split cuts
unused_verts = [v for v in bm.verts if not v.link_faces]
bmesh.ops.delete(bm, geom=unused_verts, context='VERTS')

bmesh.ops.recalc_face_normals(bm, faces=bm.faces)

bm.to_mesh(mesh)
bm.free()
mesh.update()

# ---------------------------------------------------------
# 7. Add Modifiers & Smooth Shading
# ---------------------------------------------------------
# Solidify for physical leaf membrane thickness
sol_mod = obj.modifiers.new(name="Solidify", type='SOLIDIFY')
sol_mod.thickness = 0.0022
sol_mod.offset = 0.0

# Subsurf modifier for smooth curves and realistic edges
sub_mod = obj.modifiers.new(name="Subsurf", type='SUBSURF')
sub_mod.levels = 1
sub_mod.render_levels = 2

# Apply smooth shading
bpy.ops.object.shade_smooth()
