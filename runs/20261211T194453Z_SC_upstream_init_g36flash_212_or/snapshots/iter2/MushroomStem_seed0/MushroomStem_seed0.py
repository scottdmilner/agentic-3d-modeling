import bpy
import bmesh
import math
import random

def reset_scene():
    """Clear default scene objects, meshes, textures, and materials."""
    for obj in list(bpy.data.objects):
        bpy.data.objects.remove(obj, do_unlink=True)
    for mesh in list(bpy.data.meshes):
        bpy.data.meshes.remove(mesh, do_unlink=True)
    for tex in list(bpy.data.textures):
        bpy.data.textures.remove(tex, do_unlink=True)
    for mat in list(bpy.data.materials):
        bpy.data.materials.remove(mat, do_unlink=True)

reset_scene()
random.seed(42)

# Parameters
num_rings = 180
radial_verts = 64
stem_height = 5.0

def curve_center(t):
    """Natural organic S-curve sweep along height."""
    # t ranges from 0 (base) to 1 (top)
    x = math.sin(t * math.pi * 0.9) * 0.4 + math.sin(t * math.pi * 2.2) * 0.08
    y = (1.0 - math.cos(t * math.pi * 0.8)) * 0.25
    z = t * stem_height
    return x, y, z

def curve_tangent(t, dt=1e-3):
    """Numerical tangent vector along path."""
    t0 = max(0.0, t - dt)
    t1 = min(1.0, t + dt)
    x0, y0, z0 = curve_center(t0)
    x1, y1, z1 = curve_center(t1)
    dx, dy, dz = x1 - x0, y1 - y0, z1 - z0
    length = math.sqrt(dx*dx + dy*dy + dz*dz)
    return (dx/length, dy/length, dz/length)

def stem_profile_radius(t):
    """Wide flared base tapering smoothly towards upper shaft, with subtle top flare."""
    # Base flare (bulbous foot)
    base_flare = 0.65 * math.exp(-t * 5.0)
    # Main stem taper
    shaft = 0.35 * (1.0 - 0.45 * t)
    # Slight top flare where cap attaches
    top_flare = 0.05 * math.pow(max(0.0, (t - 0.82) / 0.18), 2.5)
    return base_flare + shaft + top_flare

def organic_noise(x, y, z):
    """Deterministic multi-scale organic bump noise."""
    n1 = math.sin(x * 6.0 + z * 4.0) * math.cos(y * 5.5 - z * 3.0)
    n2 = math.sin(y * 14.0 + x * 11.0) * math.cos(z * 16.0) * 0.4
    n3 = math.sin(z * 32.0 + x * 25.0) * math.cos(y * 27.0) * 0.2
    return n1 + n2 + n3

bm = bmesh.new()
grid = []

for i in range(num_rings):
    t = i / (num_rings - 1)
    cx, cy, cz = curve_center(t)
    tx, ty, tz = curve_tangent(t)
    
    # Orthonormal frame relative to Z curve tangent
    # Primary perpendicular axis
    px, py, pz = -ty, tx, 0.0
    p_len = math.sqrt(px*px + py*py + pz*pz)
    if p_len < 1e-5:
        px, py, pz = 1.0, 0.0, 0.0
    else:
        px, py, pz = px/p_len, py/p_len, pz/p_len
        
    # Secondary perpendicular axis (cross product T x P)
    qx = ty * pz - tz * py
    qy = tz * px - tx * pz
    qz = tx * py - ty * px
    
    r_base = stem_profile_radius(t)
    
    ring = []
    for j in range(radial_verts):
        angle = 2.0 * math.pi * j / radial_verts
        
        # Subtle non-circular cross-section variation
        oval_factor = 1.0 + 0.06 * math.sin(angle * 3.0 + t * 4.0) + 0.04 * math.cos(angle * 2.0)
        
        # Micro-fibrous vertical ridges along the stem length
        fibers = math.sin(angle * 18.0 + math.sin(t * 8.0) * 1.5) * 0.015
        
        # Organic surface bumps
        ref_x = cx + math.cos(angle) * r_base
        ref_y = cy + math.sin(angle) * r_base
        n_val = organic_noise(ref_x, ref_y, cz) * 0.03
        
        # Extra rough surface near the base
        base_roughness = 0.0
        if t < 0.25:
            base_roughness = organic_noise(ref_x * 2.5, ref_y * 2.5, cz * 2.5) * 0.045 * (1.0 - t / 0.25)
            
        r_total = max(0.04, r_base * oval_factor + fibers + n_val + base_roughness)
        
        # Circle displacement in cross-section plane
        cos_a = math.cos(angle)
        sin_a = math.sin(angle)
        
        vx = cx + r_total * (cos_a * px + sin_a * qx)
        vy = cy + r_total * (cos_a * py + sin_a * qy)
        vz = cz + r_total * (cos_a * pz + sin_a * qz)
        
        v = bm.verts.new((vx, vy, vz))
        ring.append(v)
    grid.append(ring)

# Connect quad faces along stem height
for i in range(num_rings - 1):
    for j in range(radial_verts):
        j_next = (j + 1) % radial_verts
        bm.faces.new([grid[i][j], grid[i + 1][j], grid[i + 1][j_next], grid[i][j_next]])

# Close top cap (slight concave attachment scar)
cx_top, cy_top, cz_top = curve_center(1.0)
tx_top, ty_top, tz_top = curve_tangent(1.0)
v_top_center = bm.verts.new((cx_top - tx_top * 0.06, cy_top - ty_top * 0.06, cz_top - tz_top * 0.06))

for j in range(radial_verts):
    j_next = (j + 1) % radial_verts
    bm.faces.new([grid[-1][j], v_top_center, grid[-1][j_next]])

# Close bottom cap (rounded basal bulb bottom)
cx_bot, cy_bot, cz_bot = curve_center(0.0)
tx_bot, ty_bot, tz_bot = curve_tangent(0.0)
v_bot_center = bm.verts.new((cx_bot - tx_bot * 0.12, cy_bot - ty_bot * 0.12, cz_bot - tz_bot * 0.12))

for j in range(radial_verts):
    j_next = (j + 1) % radial_verts
    bm.faces.new([grid[0][j_next], v_bot_center, grid[0][j]])

# Finalize mesh
bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
mesh = bpy.data.meshes.new("MushroomStemMesh")
bm.to_mesh(mesh)
bm.free()

stem_obj = bpy.data.objects.new("MushroomStem", mesh)
bpy.context.collection.objects.link(stem_obj)

# Align base perfectly to Z = 0
min_z = min((stem_obj.matrix_world @ v.co).z for v in stem_obj.data.vertices)
for v in stem_obj.data.vertices:
    v.co.z -= min_z

# Smooth shading
bpy.context.view_layer.objects.active = stem_obj
stem_obj.select_set(True)
bpy.ops.object.shade_smooth()

# Subdivision surface modifier for smooth realistic geometry
subsurf = stem_obj.modifiers.new(name="Subdivision", type='SUBSURF')
subsurf.levels = 2
subsurf.render_levels = 2

# Surface noise displacement modifier for realistic organic bumps
disp_mod = stem_obj.modifiers.new(name="OrganicBumps", type='DISPLACE')
bump_tex = bpy.data.textures.new("MushroomSkinVoronoi", type='VORONOI')
bump_tex.noise_scale = 0.06
bump_tex.distance_metric = 'DISTANCE'
disp_mod.texture = bump_tex
disp_mod.strength = 0.022
disp_mod.mid_level = 0.5

# Pale natural organic stem material
mat = bpy.data.materials.new(name="PaleOrganicStemMaterial")
mat.use_nodes = True
nodes = mat.node_tree.nodes

bsdf = nodes.get("Principled BSDF")
if bsdf:
    # Off-white ivory / pale cream natural stem color
    bsdf.inputs["Base Color"].default_value = (0.92, 0.89, 0.83, 1.0)
    bsdf.inputs["Roughness"].default_value = 0.60
    if "Subsurface Weight" in bsdf.inputs:
        bsdf.inputs["Subsurface Weight"].default_value = 0.25
        if "Subsurface Color" in bsdf.inputs:
            bsdf.inputs["Subsurface Color"].default_value = (0.94, 0.90, 0.82, 1.0)

stem_obj.data.materials.append(mat)
stem_obj.location = (0, 0, 0)