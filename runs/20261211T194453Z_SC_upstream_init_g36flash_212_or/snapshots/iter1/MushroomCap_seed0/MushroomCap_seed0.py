import math
import bmesh
import bpy

# ==========================================
# 1. SCENE CLEANUP
# ==========================================
if bpy.context.object and bpy.context.object.mode != 'OBJECT':
    bpy.ops.object.mode_set(mode='OBJECT')

bpy.ops.object.select_all(action='SELECT')
bpy.ops.object.delete()

# ==========================================
# 2. CAP MESH CONSTRUCTION (PINCH-FREE TOPOLOGY)
# ==========================================
mesh = bpy.data.meshes.new("MushroomCapMesh")
obj = bpy.data.objects.new("MushroomCap", mesh)
bpy.context.collection.objects.link(obj)

bm = bmesh.new()

n_rings = 32
n_segs = 96  # Divisible by 4 for grid fill

def organic_max_radius(angle):
    r = 2.0
    r += 0.14 * math.sin(3 * angle + 0.5)
    r += 0.09 * math.cos(5 * angle + 1.2)
    return r

# --- A. Upper Cap Surface ---
top_rings = []
for i in range(n_rings + 1):
    r_norm = 0.04 + 0.96 * (i / n_rings)
    ring = []
    for j in range(n_segs):
        angle = (j / n_segs) * 2 * math.pi
        r_max = organic_max_radius(angle)
        r = r_norm * r_max
        x = r * math.cos(angle)
        y = r * math.sin(angle)

        # Rounded dome profile with central umbo & edge wave undulation
        dome = 0.85 * (1.0 - (r_norm ** 1.7))
        umbo = 0.15 * math.exp(-((r_norm / 0.28) ** 2))
        undulation = 0.16 * math.sin(4 * angle + 0.8) * (r_norm ** 2.2)
        wavy_geo = 0.03 * math.sin(18 * angle + 10 * r_norm) * r_norm

        z = dome + umbo + undulation + wavy_geo
        v = bm.verts.new((x, y, z))
        ring.append(v)
    top_rings.append(ring)

# Quad faces across rings
for i in range(n_rings):
    for j in range(n_segs):
        j_next = (j + 1) % n_segs
        v1 = top_rings[i][j]
        v2 = top_rings[i][j_next]
        v3 = top_rings[i + 1][j_next]
        v4 = top_rings[i + 1][j]
        f = bm.faces.new((v1, v2, v3, v4))
        f.material_index = 0
        f.smooth = True

# Inner cap apex: grid fill to eliminate center vertex pinching
inner_edges = []
for j in range(n_segs):
    j_next = (j + 1) % n_segs
    e = bm.edges.get((top_rings[0][j], top_rings[0][j_next]))
    if e:
        inner_edges.append(e)

try:
    res = bmesh.ops.grid_fill(bm, edges=inner_edges)
    for f in res.get("faces", []):
        f.material_index = 0
        f.smooth = True
except Exception:
    pass

# --- B. Underside Roof ---
n_under_rings = 20
min_under_r = 0.16

under_rings = []
for i in range(n_under_rings + 1):
    u_factor = i / n_under_rings
    r_norm = 1.0 - u_factor * (1.0 - min_under_r)
    ring = []
    for j in range(n_segs):
        angle = (j / n_segs) * 2 * math.pi
        r_max = organic_max_radius(angle)
        r = r_norm * r_max
        x = r * math.cos(angle)
        y = r * math.sin(angle)

        dome = 0.85 * (1.0 - (r_norm ** 1.7))
        umbo = 0.15 * math.exp(-((r_norm / 0.28) ** 2))
        undulation = 0.16 * math.sin(4 * angle + 0.8) * (r_norm ** 2.2)
        top_z = dome + umbo + undulation

        thickness = 0.08 * (1.0 - 0.45 * r_norm)
        z = top_z - thickness
        if r_norm < 0.28:
            z -= 0.12 * ((1.0 - (r_norm / 0.28)) ** 2)

        v = bm.verts.new((x, y, z))
        ring.append(v)
    under_rings.append(ring)

# Rim boundary connecting top and underside
for j in range(n_segs):
    j_next = (j + 1) % n_segs
    v1 = top_rings[-1][j]
    v2 = top_rings[-1][j_next]
    v3 = under_rings[0][j_next]
    v4 = under_rings[0][j]
    f = bm.faces.new((v1, v2, v3, v4))
    f.material_index = 0
    f.smooth = True

# Underside roof quads
for i in range(n_under_rings):
    for j in range(n_segs):
        j_next = (j + 1) % n_segs
        v1 = under_rings[i][j]
        v2 = under_rings[i][j_next]
        v3 = under_rings[i + 1][j_next]
        v4 = under_rings[i + 1][j]
        f = bm.faces.new((v1, v2, v3, v4))
        f.material_index = 1
        f.smooth = True

# Inner stem socket cap
socket_v = bm.verts.new((0.0, 0.0, under_rings[-1][0].co.z - 0.06))
for j in range(n_segs):
    j_next = (j + 1) % n_segs
    f = bm.faces.new((under_rings[-1][j], under_rings[-1][j_next], socket_v))
    f.material_index = 1
    f.smooth = True

# --- C. Dense Radial Gills ---
def add_gill_blade(bm, angle, r_start_norm, r_end_norm):
    n_samples = 12
    half_thick = 0.0035
    r_max = organic_max_radius(angle)
    perp_x = -math.sin(angle)
    perp_y = math.cos(angle)

    left_verts = []
    right_verts = []

    for s in range(n_samples):
        t = s / (n_samples - 1)
        r_norm = r_start_norm + t * (r_end_norm - r_start_norm)
        r = r_norm * r_max
        x0 = r * math.cos(angle)
        y0 = r * math.sin(angle)

        dome = 0.85 * (1.0 - (r_norm ** 1.7))
        umbo = 0.15 * math.exp(-((r_norm / 0.28) ** 2))
        undulation = 0.16 * math.sin(4 * angle + 0.8) * (r_norm ** 2.2)
        thickness = 0.08 * (1.0 - 0.45 * r_norm)
        z_top = dome + umbo + undulation - thickness

        max_depth = 0.35 * (1.0 - 0.3 * r_norm)
        depth_profile = math.sin(math.pi * t) ** 0.55
        z_bot = z_top - max_depth * depth_profile

        ripple = 0.007 * math.sin(16 * t * math.pi + angle * 4) * math.sin(math.pi * t)
        off_x = perp_x * (half_thick + ripple)
        off_y = perp_y * (half_thick + ripple)

        v_tl = bm.verts.new((x0 - off_x, y0 - off_y, z_top))
        v_bl = bm.verts.new((x0 - off_x, y0 - off_y, z_bot))
        v_tr = bm.verts.new((x0 + off_x, y0 + off_y, z_top))
        v_br = bm.verts.new((x0 + off_x, y0 + off_y, z_bot))

        left_verts.append((v_tl, v_bl))
        right_verts.append((v_tr, v_br))

    for s in range(n_samples - 1):
        v_tl1, v_bl1 = left_verts[s]
        v_tl2, v_bl2 = left_verts[s + 1]
        v_tr1, v_br1 = right_verts[s]
        v_tr2, v_br2 = right_verts[s + 1]

        f1 = bm.faces.new((v_tl1, v_bl1, v_bl2, v_tl2))
        f2 = bm.faces.new((v_tr1, v_tr2, v_br2, v_br1))
        f3 = bm.faces.new((v_bl1, v_br1, v_br2, v_bl2))

        for f in (f1, f2, f3):
            f.material_index = 1
            f.smooth = True

n_primary = 64
for k in range(n_primary):
    base_angle = (k / n_primary) * 2 * math.pi
    add_gill_blade(bm, base_angle, 0.18, 0.96)
    add_gill_blade(bm, base_angle + (math.pi / n_primary), 0.42, 0.96)
    add_gill_blade(bm, base_angle + (0.5 * math.pi / n_primary), 0.68, 0.96)
    add_gill_blade(bm, base_angle + (1.5 * math.pi / n_primary), 0.68, 0.96)

bm.to_mesh(mesh)
bm.free()

# ==========================================
# 3. MATERIALS & PROCEDURAL WAVE SHADERS
# ==========================================
# --- Top Cap Surface Material (Beige-Tan with Organic Wavy Pattern) ---
mat_top = bpy.data.materials.new(name="MushroomCap_Top")
mat_top.use_nodes = True
nodes_t = mat_top.node_tree.nodes
links_t = mat_top.node_tree.links
nodes_t.clear()

out_t = nodes_t.new('ShaderNodeOutputMaterial')
bsdf_t = nodes_t.new('ShaderNodeBsdfPrincipled')
tex_coord_t = nodes_t.new('ShaderNodeTexCoord')
mapping_t = nodes_t.new('ShaderNodeMapping')

wave_tex = nodes_t.new('ShaderNodeTexWave')
wave_tex.wave_type = 'RINGS'
wave_tex.inputs['Scale'].default_value = 5.5
wave_tex.inputs['Distortion'].default_value = 14.0
wave_tex.inputs['Detail'].default_value = 4.0
wave_tex.inputs['Detail Scale'].default_value = 2.5

ramp_t = nodes_t.new('ShaderNodeValToRGB')
ramp_t.color_ramp.elements[0].position = 0.20
ramp_t.color_ramp.elements[0].color = (0.58, 0.44, 0.30, 1.0)  # Tan brown groove

ramp_t.color_ramp.elements[1].position = 0.60
ramp_t.color_ramp.elements[1].color = (0.84, 0.74, 0.58, 1.0)  # Warm beige surface

elem_cream = ramp_t.color_ramp.elements.new(0.88)
elem_cream.color = (0.92, 0.86, 0.74, 1.0)  # Pale cream highlight

bump_t = nodes_t.new('ShaderNodeBump')
bump_t.inputs['Strength'].default_value = 0.28
bump_t.inputs['Distance'].default_value = 0.05
bsdf_t.inputs['Roughness'].default_value = 0.52

links_t.new(tex_coord_t.outputs['Object'], mapping_t.inputs['Vector'])
links_t.new(mapping_t.outputs['Vector'], wave_tex.inputs['Vector'])
links_t.new(wave_tex.outputs['Color'], ramp_t.inputs['Factor'])
links_t.new(ramp_t.outputs['Color'], bsdf_t.inputs['Base Color'])
links_t.new(wave_tex.outputs['Factor'], bump_t.inputs['Height'])
links_t.new(bump_t.outputs['Normal'], bsdf_t.inputs['Normal'])
links_t.new(bsdf_t.outputs['BSDF'], out_t.inputs['Surface'])

# --- Underside Gill Material (Dark Chocolate/Brown) ---
mat_gills = bpy.data.materials.new(name="MushroomCap_Gills")
mat_gills.use_nodes = True
nodes_g = mat_gills.node_tree.nodes
links_g = mat_gills.node_tree.links
nodes_g.clear()

out_g = nodes_g.new('ShaderNodeOutputMaterial')
bsdf_g = nodes_g.new('ShaderNodeBsdfPrincipled')
tex_coord_g = nodes_g.new('ShaderNodeTexCoord')
noise_g = nodes_g.new('ShaderNodeTexNoise')
ramp_g = nodes_g.new('ShaderNodeValToRGB')

noise_g.inputs['Scale'].default_value = 18.0

ramp_g.color_ramp.elements[0].position = 0.20
ramp_g.color_ramp.elements[0].color = (0.08, 0.04, 0.03, 1.0)  # Deep dark brown
ramp_g.color_ramp.elements[1].position = 0.80
ramp_g.color_ramp.elements[1].color = (0.18, 0.11, 0.07, 1.0)  # Dark cocoa brown

bsdf_g.inputs['Roughness'].default_value = 0.85

links_g.new(tex_coord_g.outputs['Object'], noise_g.inputs['Vector'])
links_g.new(noise_g.outputs['Fac'], ramp_g.inputs['Factor'])
links_g.new(ramp_g.outputs['Color'], bsdf_g.inputs['Base Color'])
links_g.new(bsdf_g.outputs['BSDF'], out_g.inputs['Surface'])

obj.data.materials.append(mat_top)
obj.data.materials.append(mat_gills)

# ==========================================
# 4. ORIENTATION FOR UNDERSIDE VISIBILITY
# ==========================================
# Tilt cap slightly to clearly present dark gills from elevated camera views
obj.rotation_euler = (math.radians(26), math.radians(14), math.radians(10))
obj.location = (0.0, 0.0, 0.25)