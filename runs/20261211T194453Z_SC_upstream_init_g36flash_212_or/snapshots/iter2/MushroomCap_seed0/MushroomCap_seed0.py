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
# 2. MESH GEOMETRY CONSTRUCTION
# ==========================================
mesh = bpy.data.meshes.new("MushroomCapMesh")
obj = bpy.data.objects.new("MushroomCap", mesh)
bpy.context.collection.objects.link(obj)

bm = bmesh.new()

n_rings = 28
n_segs = 72

def organic_radius(angle):
    r = 1.95
    r += 0.16 * math.sin(3 * angle + 0.4)
    r += 0.10 * math.cos(5 * angle - 0.7)
    return r

# --- A. Upper Cap Surface ---
# Solid apex vertex at top center (guarantees no hole)
v_apex = bm.verts.new((0.0, 0.0, 0.85))

top_rings = []
for i in range(1, n_rings + 1):
    t = i / n_rings
    ring = []
    for j in range(n_segs):
        angle = (j / n_segs) * 2 * math.pi
        r_max = organic_radius(angle)
        r = t * r_max
        
        # Rounded convex dome profile
        z_dome = 0.85 * math.cos(t * math.pi * 0.48)
        # Undulations along outer skirt
        z_wave = 0.12 * (t ** 2.2) * math.sin(4 * angle + 0.6)
        z = z_dome + z_wave

        x = r * math.cos(angle)
        y = r * math.sin(angle)
        
        v = bm.verts.new((x, y, z))
        ring.append(v)
    top_rings.append(ring)

# Apex triangle fan
for j in range(n_segs):
    j_next = (j + 1) % n_segs
    f = bm.faces.new((v_apex, top_rings[0][j], top_rings[0][j_next]))
    f.material_index = 0
    f.smooth = True

# Cap quad strips
for i in range(n_rings - 1):
    for j in range(n_segs):
        j_next = (j + 1) % n_segs
        v1 = top_rings[i][j]
        v2 = top_rings[i][j_next]
        v3 = top_rings[i + 1][j_next]
        v4 = top_rings[i + 1][j]
        f = bm.faces.new((v1, v2, v3, v4))
        f.material_index = 0
        f.smooth = True

# --- B. Underside Roof Cavity ---
n_under_rings = 14
under_rings = []
for i in range(n_under_rings + 1):
    t_under = i / n_under_rings
    ring = []
    for j in range(n_segs):
        angle = (j / n_segs) * 2 * math.pi
        r_max = organic_radius(angle)
        
        r_factor = 1.0 - t_under * 0.82
        r = r_factor * r_max
        
        edge_z = 0.85 * math.cos(math.pi * 0.48) + 0.12 * math.sin(4 * angle + 0.6)
        roof_arch = 0.32 * math.sin(t_under * math.pi * 0.85)
        z = edge_z + roof_arch - 0.08 * t_under

        x = r * math.cos(angle)
        y = r * math.sin(angle)
        
        v = bm.verts.new((x, y, z))
        ring.append(v)
    under_rings.append(ring)

# Connect outer rim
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

# Stem socket apex on underside
v_socket = bm.verts.new((0.0, 0.0, under_rings[-1][0].co.z - 0.06))
for j in range(n_segs):
    j_next = (j + 1) % n_segs
    f = bm.faces.new((under_rings[-1][j], under_rings[-1][j_next], v_socket))
    f.material_index = 1
    f.smooth = True

# --- C. Dense Radial Gills ---
def add_gill_blade(bm, angle, r_start_ratio, r_end_ratio):
    r_max = organic_radius(angle)
    r_in = r_max * r_start_ratio
    r_out = r_max * r_end_ratio
    
    n_pts = 10
    half_thick = 0.004
    perp_x = -math.sin(angle)
    perp_y = math.cos(angle)
    
    left_verts = []
    right_verts = []
    
    for s in range(n_pts):
        f_s = s / (n_pts - 1)
        r = r_in + f_s * (r_out - r_in)
        x0 = r * math.cos(angle)
        y0 = r * math.sin(angle)
        
        t_under = max(0.0, min(1.0, (1.0 - (r / r_max)) / 0.82))
        edge_z = 0.85 * math.cos(math.pi * 0.48) + 0.12 * math.sin(4 * angle + 0.6)
        roof_arch = 0.32 * math.sin(t_under * math.pi * 0.85)
        z_roof = edge_z + roof_arch - 0.08 * t_under
        
        gill_depth = 0.28 * (math.sin(math.pi * f_s) ** 0.6)
        z_bot = z_roof - gill_depth
        
        off_x = perp_x * half_thick
        off_y = perp_y * half_thick
        
        v_tl = bm.verts.new((x0 - off_x, y0 - off_y, z_roof))
        v_bl = bm.verts.new((x0 - off_x, y0 - off_y, z_bot))
        v_tr = bm.verts.new((x0 + off_x, y0 + off_y, z_roof))
        v_br = bm.verts.new((x0 + off_x, y0 + off_y, z_bot))
        
        left_verts.append((v_tl, v_bl))
        right_verts.append((v_tr, v_br))
        
    for s in range(n_pts - 1):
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

n_primary = 60
for k in range(n_primary):
    a = (k / n_primary) * 2 * math.pi
    add_gill_blade(bm, a, 0.20, 0.96)
    add_gill_blade(bm, a + math.pi / n_primary, 0.45, 0.96)

bm.to_mesh(mesh)
bm.free()

# ==========================================
# 3. MATERIALS & WAVY LINE SHADERS
# ==========================================
# --- Top Surface Material (Beige-Tan Organic Wavy Lines) ---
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
wave_tex.rings_direction = 'SPHERICAL'
wave_tex.inputs['Scale'].default_value = 6.5
wave_tex.inputs['Distortion'].default_value = 16.0
wave_tex.inputs['Detail'].default_value = 3.0
wave_tex.inputs['Detail Scale'].default_value = 2.0

ramp_t = nodes_t.new('ShaderNodeValToRGB')
ramp_t.color_ramp.elements[0].position = 0.25
ramp_t.color_ramp.elements[0].color = (0.52, 0.38, 0.25, 1.0)  # Tan-brown wavy line

ramp_t.color_ramp.elements[1].position = 0.58
ramp_t.color_ramp.elements[1].color = (0.86, 0.77, 0.62, 1.0)  # Warm beige base

elem_cream = ramp_t.color_ramp.elements.new(0.85)
elem_cream.color = (0.93, 0.88, 0.76, 1.0)  # Soft pale cream highlight

bump_t = nodes_t.new('ShaderNodeBump')
bump_t.inputs['Strength'].default_value = 0.22
bump_t.inputs['Distance'].default_value = 0.04
bsdf_t.inputs['Roughness'].default_value = 0.55

links_t.new(tex_coord_t.outputs['Object'], mapping_t.inputs['Vector'])
links_t.new(mapping_t.outputs['Vector'], wave_tex.inputs['Vector'])
links_t.new(wave_tex.outputs['Color'], ramp_t.inputs['Factor'])
links_t.new(ramp_t.outputs['Color'], bsdf_t.inputs['Base Color'])
links_t.new(wave_tex.outputs['Factor'], bump_t.inputs['Height'])
links_t.new(bump_t.outputs['Normal'], bsdf_t.inputs['Normal'])
links_t.new(bsdf_t.outputs['BSDF'], out_t.inputs['Surface'])

# --- Underside Gill Material (Dark Cocoa/Chocolate) ---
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

noise_g.inputs['Scale'].default_value = 16.0

ramp_g.color_ramp.elements[0].position = 0.20
ramp_g.color_ramp.elements[0].color = (0.07, 0.04, 0.03, 1.0)  # Deep dark chocolate
ramp_g.color_ramp.elements[1].position = 0.80
ramp_g.color_ramp.elements[1].color = (0.17, 0.10, 0.07, 1.0)  # Dark cocoa

bsdf_g.inputs['Roughness'].default_value = 0.85

links_g.new(tex_coord_g.outputs['Object'], noise_g.inputs['Vector'])
links_g.new(noise_g.outputs['Fac'], ramp_g.inputs['Factor'])
links_g.new(ramp_g.outputs['Color'], bsdf_g.inputs['Base Color'])
links_g.new(bsdf_g.outputs['BSDF'], out_g.inputs['Surface'])

obj.data.materials.append(mat_top)
obj.data.materials.append(mat_gills)

# ==========================================
# 4. ORIENTATION & DISPLAY
# ==========================================
# Tilt cap slightly to present both the rounded dome top and the dark gills underneath
obj.rotation_euler = (math.radians(22), math.radians(12), math.radians(15))
obj.location = (0.0, 0.0, -0.15)