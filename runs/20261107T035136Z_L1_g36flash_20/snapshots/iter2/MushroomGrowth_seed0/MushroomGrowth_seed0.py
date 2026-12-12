import bpy
import bmesh
import math
from mathutils import Vector, Matrix, Quaternion, noise

# ---------------------------------------------------------
# 1. SCENE CLEANUP
# ---------------------------------------------------------
bpy.ops.wm.read_factory_settings(use_empty=True)

for obj in list(bpy.data.objects):
    bpy.data.objects.remove(obj, do_unlink=True)
for mesh in list(bpy.data.meshes):
    bpy.data.meshes.remove(mesh, do_unlink=True)
for mat in list(bpy.data.materials):
    bpy.data.materials.remove(mat, do_unlink=True)

# ---------------------------------------------------------
# 2. HELPER FUNCTIONS
# ---------------------------------------------------------
def cubic_bezier(p0, p1, p2, p3, t):
    """Evaluates a 3D cubic Bezier curve at parameter t in [0, 1]."""
    return (1 - t)**3 * p0 + 3 * (1 - t)**2 * t * p1 + 3 * (1 - t) * t**2 * p2 + t**3 * p3

def cubic_bezier_tangent(p0, p1, p2, p3, t):
    """Calculates the normalized tangent of a 3D cubic Bezier curve at t."""
    d = 3 * (1 - t)**2 * (p1 - p0) + 6 * (1 - t) * t * (p2 - p1) + 3 * t**2 * (p3 - p2)
    return d.normalized()

def get_procedural_bump(pos, scale=4.0):
    """Combines multi-scale 3D noise for organic roughness."""
    p = pos * scale
    n1 = noise.noise(p)
    n2 = noise.noise(p * 2.3) * 0.5
    n3 = noise.noise(p * 5.1) * 0.25
    return n1 + n2 + n3

# ---------------------------------------------------------
# 3. MESH CONSTRUCTION (BMESH)
# ---------------------------------------------------------
mesh = bpy.data.meshes.new("MushroomMesh")
mushroom_obj = bpy.data.objects.new("Mushroom", mesh)
bpy.context.collection.objects.link(mushroom_obj)

bm = bmesh.new()

# Stem path control points (starts tilted at base, curves upward vertically)
p0 = Vector((0.0, 0.0, 0.0))       # Tilted base at origin
p1 = Vector((0.40, 0.15, 0.70))    # Initial outward tilt
p2 = Vector((0.28, 0.10, 1.70))    # Curving back upward
p3 = Vector((0.10, 0.05, 2.45))    # Upright connection to cap

top_center = p3.copy()

# --- STEM GENERATION ---
num_stem_steps = 45
num_stem_segments = 32
stem_rings = []

for i in range(num_stem_steps + 1):
    t = i / num_stem_steps
    center = cubic_bezier(p0, p1, p2, p3, t)
    tangent = cubic_bezier_tangent(p0, p1, p2, p3, t)

    # Local reference frame for ring orientation
    up = Vector((0, 0, 1))
    if abs(tangent.dot(up)) > 0.95:
        up = Vector((1, 0, 0))
    normal = tangent.cross(up).normalized()
    binormal = tangent.cross(normal).normalized()

    # Radial profile: flared base, slight taper mid-stem, expanding top
    if t < 0.20:
        r = 0.38 - (t / 0.20) * 0.17
    elif t > 0.82:
        r = 0.21 + ((t - 0.82) / 0.18) * 0.09
    else:
        r = 0.21 - 0.025 * math.sin((t - 0.20) / 0.62 * math.pi)

    ring_verts = []
    for j in range(num_stem_segments):
        angle = (j / num_stem_segments) * 2 * math.pi
        cos_a = math.cos(angle)
        sin_a = math.sin(angle)

        dir_vec = normal * cos_a + binormal * sin_a
        pos_base = center + dir_vec * r

        # Rough bumpy surface displacement
        n_bump = get_procedural_bump(pos_base, scale=4.5) * 0.038
        v_groove = math.sin(angle * 10) * 0.012  # Fine vertical striations

        # Extra root lumpiness near tilted base
        base_lump = 0.0
        if t < 0.15:
            base_lump = noise.noise(pos_base * 7.0) * 0.06 * (1.0 - t / 0.15)

        r_final = r + n_bump + v_groove + base_lump
        vert_pos = center + dir_vec * r_final
        v = bm.verts.new(vert_pos)
        ring_verts.append(v)

    stem_rings.append(ring_verts)

# Stem quad faces
for i in range(num_stem_steps):
    r1 = stem_rings[i]
    r2 = stem_rings[i+1]
    for j in range(num_stem_segments):
        j_next = (j + 1) % num_stem_segments
        bm.faces.new((r1[j], r1[j_next], r2[j_next], r2[j]))

# Fill bottom base cap
bm.faces.new(reversed(stem_rings[0]))

# --- STEM ANNULUS / SKIRT ---
t_annulus = 0.78
c_ann = cubic_bezier(p0, p1, p2, p3, t_annulus)
tangent_ann = cubic_bezier_tangent(p0, p1, p2, p3, t_annulus)

up_ann = Vector((0, 0, 1))
if abs(tangent_ann.dot(up_ann)) > 0.95:
    up_ann = Vector((1, 0, 0))
norm_ann = tangent_ann.cross(up_ann).normalized()
binorm_ann = tangent_ann.cross(norm_ann).normalized()

ann_rings = 5
ann_segments = 32
ann_grid = []

for i in range(ann_rings):
    af = i / (ann_rings - 1)  # 0 at stem, 1 at flared bottom edge
    r_ann = 0.22 + af * 0.20
    z_drop = -af * 0.16 - (af ** 2) * 0.06

    ring_v = []
    for j in range(ann_segments):
        angle = (j / ann_segments) * 2 * math.pi
        cos_a = math.cos(angle)
        sin_a = math.sin(angle)
        dir_v = norm_ann * cos_a + binorm_ann * sin_a

        skirt_wave = 0.025 * math.sin(7 * angle) * af
        pos = c_ann + dir_v * (r_ann + skirt_wave) + tangent_ann * z_drop
        ring_v.append(bm.verts.new(pos))
    ann_grid.append(ring_v)

for i in range(ann_rings - 1):
    r1 = ann_grid[i]
    r2 = ann_grid[i+1]
    for j in range(ann_segments):
        j_next = (j + 1) % ann_segments
        bm.faces.new((r1[j], r1[j_next], r2[j_next], r2[j]))

# --- BROAD CAP GENERATION ---
cap_radius = 1.38
cap_height = 0.52
stem_top_radius = 0.28

num_cap_rings = 22
num_cap_sectors = 64
cap_rings_verts = []

apex_vert = bm.verts.new(top_center + Vector((0, 0, cap_height)))

for i in range(num_cap_rings):
    u = 0.04 + (i / (num_cap_rings - 1)) * 0.96
    r = u * cap_radius
    z_off = cap_height * (math.pow(max(0.0, 1.0 - math.pow(u, 2.1)), 0.65))

    ring_verts = []
    for j in range(num_cap_sectors):
        angle = (j / num_cap_sectors) * 2 * math.pi
        cos_a = math.cos(angle)
        sin_a = math.sin(angle)

        # Organic non-circular waviness around rim
        wave = (0.045 * math.sin(5 * angle) + 0.02 * math.cos(3 * angle + 1.2)) * (u ** 2)
        r_eff = r + wave

        pos_sample = Vector((r_eff * cos_a, r_eff * sin_a, z_off))
        n_cap = (noise.noise(pos_sample * 3.0) + 0.5 * noise.noise(pos_sample * 6.5)) * 0.045 * math.sqrt(u)

        x = r_eff * cos_a
        y = r_eff * sin_a
        z = z_off + n_cap

        v = bm.verts.new(top_center + Vector((x, y, z)))
        ring_verts.append(v)
    cap_rings_verts.append(ring_verts)

# Cap apex triangle fan
for j in range(num_cap_sectors):
    j_next = (j + 1) % num_cap_sectors
    bm.faces.new((apex_vert, cap_rings_verts[0][j], cap_rings_verts[0][j_next]))

# Cap top quad rings
for i in range(num_cap_rings - 1):
    r1 = cap_rings_verts[i]
    r2 = cap_rings_verts[i+1]
    for j in range(num_cap_sectors):
        j_next = (j + 1) % num_cap_sectors
        bm.faces.new((r1[j], r2[j], r2[j_next], r1[j_next]))

# --- CAP UNDERSIDE CEILING ---
num_under_rings = 7
under_rings_verts = [cap_rings_verts[-1]]

for i in range(1, num_under_rings + 1):
    vf = i / num_under_rings
    r = cap_radius - vf * (cap_radius - stem_top_radius)
    z_off = -0.05 * math.sin(vf * math.pi) + 0.06 * (1.0 - vf)

    ring_verts = []
    for j in range(num_cap_sectors):
        angle = (j / num_cap_sectors) * 2 * math.pi
        wave = (0.045 * math.sin(5 * angle) + 0.02 * math.cos(3 * angle + 1.2)) * (1.0 - vf)
        r_eff = r + wave

        x = r_eff * math.cos(angle)
        y = r_eff * math.sin(angle)

        v = bm.verts.new(top_center + Vector((x, y, z_off)))
        ring_verts.append(v)
    under_rings_verts.append(ring_verts)

for i in range(num_under_rings):
    r1 = under_rings_verts[i]
    r2 = under_rings_verts[i+1]
    for j in range(num_cap_sectors):
        j_next = (j + 1) % num_cap_sectors
        bm.faces.new((r1[j], r1[j_next], r2[j_next], r2[j]))

# --- RADIAL GILLS ---
def create_gill_blades(count, r_start, r_end_base, depth_mult, thickness):
    for g in range(count):
        angle = (g / count) * 2 * math.pi
        dir_vec = Vector((math.cos(angle), math.sin(angle), 0))
        perp_vec = Vector((-math.sin(angle), math.cos(angle), 0))

        segments = 5
        r_end = r_end_base + 0.03 * math.sin(5 * angle)

        top_pos = []
        bot_pos = []

        for s in range(segments + 1):
            sf = s / segments
            r_curr = r_start + sf * (r_end - r_start)

            vf = max(0.0, min(1.0, (cap_radius - r_curr) / (cap_radius - stem_top_radius)))
            z_top = -0.05 * math.sin(vf * math.pi) + 0.06 * (1.0 - vf)

            gill_depth = depth_mult * math.sin(sf * math.pi) * (0.85 + 0.15 * math.sin(angle * 4))
            z_bot = z_top - gill_depth

            wave_side = 0.010 * math.sin(sf * math.pi * 2.5 + g)
            p_top = top_center + dir_vec * r_curr + perp_vec * wave_side + Vector((0, 0, z_top))
            p_bot = top_center + dir_vec * r_curr + perp_vec * wave_side + Vector((0, 0, z_bot))

            top_pos.append(p_top)
            bot_pos.append(p_bot)

        g_left = []
        g_right = []
        for s in range(segments + 1):
            v_tl = bm.verts.new(top_pos[s] + perp_vec * (thickness * 0.5))
            v_tr = bm.verts.new(top_pos[s] - perp_vec * (thickness * 0.5))
            v_bl = bm.verts.new(bot_pos[s] + perp_vec * (thickness * 0.5))
            v_br = bm.verts.new(bot_pos[s] - perp_vec * (thickness * 0.5))
            g_left.append((v_tl, v_bl))
            g_right.append((v_tr, v_br))

        for s in range(segments):
            tl1, bl1 = g_left[s]
            tl2, bl2 = g_left[s+1]
            tr1, br1 = g_right[s]
            tr2, br2 = g_right[s+1]

            bm.faces.new((tl1, bl1, bl2, tl2))
            bm.faces.new((tr2, br2, br1, tr1))
            bm.faces.new((bl1, br1, br2, bl2))

# Primary long gills
create_gill_blades(count=64, r_start=0.29, r_end_base=1.30, depth_mult=0.13, thickness=0.007)

# Secondary shorter gills
create_gill_blades(count=64, r_start=0.68, r_end_base=1.29, depth_mult=0.08, thickness=0.005)

# ---------------------------------------------------------
# 4. FINALIZE MESH & MODIFIERS
# ---------------------------------------------------------
bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
bm.to_mesh(mesh)
bm.free()

for poly in mesh.polygons:
    poly.use_smooth = True

# Add Subdivision Surface modifier for clean organic curvature
subd = mushroom_obj.modifiers.new(name="Subdivision", type='SUBSURF')
subd.levels = 2
subd.render_levels = 2

# ---------------------------------------------------------
# 5. PROCEDURAL COLOR SHADERS / MATERIALS
# ---------------------------------------------------------
mat_cap = bpy.data.materials.new(name="CapTan")
mat_cap.use_nodes = True
bsdf_cap = mat_cap.node_tree.nodes.get("Principled BSDF")
if bsdf_cap:
    bsdf_cap.inputs['Base Color'].default_value = (0.42, 0.26, 0.14, 1.0)
    bsdf_cap.inputs['Roughness'].default_value = 0.45

mat_stem = bpy.data.materials.new(name="StemPale")
mat_stem.use_nodes = True
bsdf_stem = mat_stem.node_tree.nodes.get("Principled BSDF")
if bsdf_stem:
    bsdf_stem.inputs['Base Color'].default_value = (0.86, 0.83, 0.76, 1.0)
    bsdf_stem.inputs['Roughness'].default_value = 0.80

mat_gills = bpy.data.materials.new(name="GillsSoft")
mat_gills.use_nodes = True
bsdf_gills = mat_gills.node_tree.nodes.get("Principled BSDF")
if bsdf_gills:
    bsdf_gills.inputs['Base Color'].default_value = (0.58, 0.45, 0.37, 1.0)
    bsdf_gills.inputs['Roughness'].default_value = 0.65

mushroom_obj.data.materials.append(mat_cap)
mushroom_obj.data.materials.append(mat_stem)
mushroom_obj.data.materials.append(mat_gills)

# Assign material indices based on spatial position
for poly in mesh.polygons:
    rel = poly.center - top_center
    if rel.z > -0.06 and rel.length > 0.22:
        if poly.normal.z < -0.15 and rel.z < 0.15:
            poly.material_index = 2  # Gills
        else:
            poly.material_index = 0  # Cap top
    elif rel.length <= 0.25 and rel.z >= -0.06:
        poly.material_index = 0      # Cap center
    else:
        poly.material_index = 1      # Pale Stem & Annulus
