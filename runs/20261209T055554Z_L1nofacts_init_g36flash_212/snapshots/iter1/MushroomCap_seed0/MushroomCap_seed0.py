import math
import bmesh
import bpy
from mathutils import Vector

# ==========================================
# 1. SCENE CLEANUP
# ==========================================
if bpy.context.object and bpy.context.object.mode != 'OBJECT':
    bpy.ops.object.mode_set(mode='OBJECT')

bpy.ops.object.select_all(action='SELECT')
bpy.ops.object.delete()

# ==========================================
# 2. PARAMETRIC FUNCTIONS FOR CAP GEOMETRY
# ==========================================
def get_max_radius(angle):
    """Calculates an organic, irregular outer boundary radius for the cap."""
    r = 2.0
    r += 0.12 * math.sin(3 * angle + 0.5)
    r += 0.08 * math.cos(5 * angle + 1.2)
    r += 0.04 * math.sin(8 * angle - 0.7)
    return r

def cap_top_z(r_norm, angle, max_r):
    """Calculates Z height of the upper cap surface with organic wavy line patterns."""
    # Main rounded dome profile with central umbo and downturned margin
    dome = 0.88 * (1.0 - (r_norm ** 1.75))
    umbo = 0.18 * math.exp(-((r_norm / 0.28) ** 2))
    margin_lip = -0.07 * (r_norm ** 4.5)

    # Smooth fade out of any angular/radial wavy patterns near the center (r_norm < 0.35)
    # to maintain a smooth dome apex without pinched radial creases.
    fade = 0.0 if r_norm < 0.001 else math.pow(min(1.0, r_norm / 0.35), 2.5)

    # Wavy organic line patterns (grooves/ridges) traversing cap
    wave_radial = 0.038 * math.sin(16 * r_norm + 4 * math.sin(6 * angle))
    wave_angular = 0.028 * math.cos(26 * angle + 10 * (r_norm ** 1.3))
    wave_micro = 0.015 * math.sin(42 * angle - 14 * r_norm)

    wavy_pattern = (wave_radial + wave_angular + wave_micro) * fade
    return dome + umbo + margin_lip + wavy_pattern

def cap_thickness(r_norm):
    """Cap thickness from center to outer margin."""
    return 0.08 * (1.0 - 0.55 * r_norm)

def cap_underside_z(r_norm, angle, max_r):
    """Z height of the underside roof (above the gills)."""
    tz = cap_top_z(r_norm, angle, max_r)
    thickness = cap_thickness(r_norm)
    uz = tz - thickness
    # Recess downwards near central stem attachment socket
    if r_norm < 0.28:
        uz -= 0.12 * ((1.0 - (r_norm / 0.28)) ** 2)
    return uz

# ==========================================
# 3. BMESH CONSTRUCTION
# ==========================================
mesh = bpy.data.meshes.new("MushroomCapMesh")
obj = bpy.data.objects.new("MushroomCap", mesh)
bpy.context.collection.objects.link(obj)

bm = bmesh.new()

n_rings = 36
n_segs = 120

# --- A. Top Surface ---
center_top_z = cap_top_z(0.0, 0.0, 2.0)
center_top_vert = bm.verts.new((0.0, 0.0, center_top_z))

top_rings = []
for i in range(1, n_rings + 1):
    r_norm = i / n_rings
    ring = []
    for j in range(n_segs):
        angle = (j / n_segs) * 2 * math.pi
        max_r = get_max_radius(angle)
        r = r_norm * max_r
        x = r * math.cos(angle)
        y = r * math.sin(angle)
        z = cap_top_z(r_norm, angle, max_r)
        v = bm.verts.new((x, y, z))
        ring.append(v)
    top_rings.append(ring)

# Apex fan faces
for j in range(n_segs):
    j_next = (j + 1) % n_segs
    f = bm.faces.new((center_top_vert, top_rings[0][j], top_rings[0][j_next]))
    f.material_index = 0
    f.smooth = True

# Top quad rings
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

# --- B. Underside Roof ---
n_under_rings = 24
min_under_r_norm = 0.18

under_rings = []
for i in range(n_under_rings + 1):
    u_factor = i / n_under_rings
    r_norm = 1.0 - u_factor * (1.0 - min_under_r_norm)
    ring = []
    for j in range(n_segs):
        angle = (j / n_segs) * 2 * math.pi
        max_r = get_max_radius(angle)
        r = r_norm * max_r
        x = r * math.cos(angle)
        y = r * math.sin(angle)
        z = cap_underside_z(r_norm, angle, max_r)
        v = bm.verts.new((x, y, z))
        ring.append(v)
    under_rings.append(ring)

# Connect outer margin rim (Top edge to Underside edge)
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

# Center stem socket cap
socket_z = cap_underside_z(min_under_r_norm, 0.0, 2.0) - 0.06
socket_center = bm.verts.new((0.0, 0.0, socket_z))
for j in range(n_segs):
    j_next = (j + 1) % n_segs
    v1 = under_rings[-1][j]
    v2 = under_rings[-1][j_next]
    f = bm.faces.new((v1, v2, socket_center))
    f.material_index = 1
    f.smooth = True

# --- C. DENSE RADIAL GILLS UNDERSIDE ---
def add_gill_blade(bm, angle, r_start_norm, r_end_norm):
    n_samples = 10
    half_thick = 0.003
    max_r = get_max_radius(angle)
    
    perp_x = -math.sin(angle)
    perp_y = math.cos(angle)

    left_verts = []
    right_verts = []

    for s in range(n_samples):
        t = s / (n_samples - 1)
        r_norm = r_start_norm + t * (r_end_norm - r_start_norm)
        r = r_norm * max_r

        x0 = r * math.cos(angle)
        y0 = r * math.sin(angle)
        z_top = cap_underside_z(r_norm, angle, max_r)

        depth_profile = math.sin(math.pi * t) ** 0.65
        max_depth = 0.34 * (1.0 - 0.35 * r_norm)
        gill_depth = max_depth * depth_profile
        z_bot = z_top - gill_depth

        # Organic paper-thin lateral wave along the blade
        ripple = 0.010 * math.sin(16 * t * math.pi + angle * 5) * math.sin(math.pi * t)

        off_x = perp_x * (half_thick + ripple)
        off_y = perp_y * (half_thick + ripple)

        v_tl = bm.verts.new((x0 - off_x, y0 - off_y, z_top))
        v_bl = bm.verts.new((x0 - off_x, y0 - off_y, z_bot))
        v_tr = bm.verts.new((x0 + off_x, y0 + off_y, z_top))
        v_br = bm.verts.new((x0 + off_x, y0 + off_y, z_bot))

        left_verts.append((v_tl, v_bl))
        right_verts.append((v_tr, v_br))

    # Construct solid gill faces
    for s in range(n_samples - 1):
        v_tl1, v_bl1 = left_verts[s]
        v_tl2, v_bl2 = left_verts[s + 1]
        v_tr1, v_br1 = right_verts[s]
        v_tr2, v_br2 = right_verts[s + 1]

        # Left side
        f1 = bm.faces.new((v_tl1, v_bl1, v_bl2, v_tl2))
        # Right side
        f2 = bm.faces.new((v_tr1, v_tr2, v_br2, v_br1))
        # Bottom edge
        f3 = bm.faces.new((v_bl1, v_br1, v_br2, v_bl2))

        for f in (f1, f2, f3):
            f.material_index = 1
            f.smooth = True

    # End cap faces
    v_tl_start, v_bl_start = left_verts[0]
    v_tr_start, v_br_start = right_verts[0]
    f_start = bm.faces.new((v_tl_start, v_tr_start, v_br_start, v_bl_start))
    f_start.material_index = 1

    v_tl_end, v_bl_end = left_verts[-1]
    v_tr_end, v_br_end = right_verts[-1]
    f_end = bm.faces.new((v_tl_end, v_bl_end, v_br_end, v_tr_end))
    f_end.material_index = 1

# Generate 3 Tiers of Gills for maximum realism
n_primary = 64
for k in range(n_primary):
    base_angle = (k / n_primary) * 2 * math.pi
    # Primary full-length gills
    add_gill_blade(bm, base_angle, 0.20, 0.96)
    # Secondary mid gills
    add_gill_blade(bm, base_angle + (math.pi / n_primary), 0.48, 0.96)
    # Tertiary short edge gills
    add_gill_blade(bm, base_angle + (0.5 * math.pi / n_primary), 0.72, 0.96)
    add_gill_blade(bm, base_angle + (1.5 * math.pi / n_primary), 0.72, 0.96)

bm.to_mesh(mesh)
bm.free()

# Set object shading smooth
for p in mesh.polygons:
    p.use_smooth = True

# ==========================================
# 4. MATERIALS & PROCEDURAL SHADERS
# ==========================================
# --- Top Cap Surface Material (Beige-Tan with Wavy Texture) ---
mat_top = bpy.data.materials.new(name="MushroomCap_Top")
mat_top.use_nodes = True
nodes_top = mat_top.node_tree.nodes
links_top = mat_top.node_tree.links
nodes_top.clear()

out_t = nodes_top.new(type="ShaderNodeOutputMaterial")
bsdf_t = nodes_top.new(type="ShaderNodeBsdfPrincipled")
tex_coord_t = nodes_top.new(type="ShaderNodeTexCoord")
mapping_t = nodes_top.new(type="ShaderNodeMapping")
noise_t = nodes_top.new(type="ShaderNodeTexNoise")
ramp_t = nodes_top.new(type="ShaderNodeValToRGB")
bump_t = nodes_top.new(type="ShaderNodeBump")

# Noise configuration for surface color mottling & wavy lines
noise_t.inputs["Scale"].default_value = 9.0
noise_t.inputs["Detail"].default_value = 4.0
noise_t.inputs["Roughness"].default_value = 0.65
noise_t.inputs["Distortion"].default_value = 1.4

# Beige-tan palette gradient
ramp_t.color_ramp.elements[0].position = 0.20
ramp_t.color_ramp.elements[0].color = (0.58, 0.45, 0.32, 1.0)  # Tan brown groove

ramp_t.color_ramp.elements[1].position = 0.62
ramp_t.color_ramp.elements[1].color = (0.84, 0.74, 0.58, 1.0)  # Warm beige surface

elem_cream = ramp_t.color_ramp.elements.new(0.88)
elem_cream.color = (0.91, 0.84, 0.72, 1.0)  # Pale cream ridge highlight

bump_t.inputs["Strength"].default_value = 0.12
bump_t.inputs["Distance"].default_value = 0.04
bsdf_t.inputs["Roughness"].default_value = 0.58

# Node Links
links_top.new(tex_coord_t.outputs["Object"], mapping_t.inputs["Vector"])
links_top.new(mapping_t.outputs["Vector"], noise_t.inputs["Vector"])
links_top.new(noise_t.outputs["Fac"], ramp_t.inputs["Factor"])
links_top.new(ramp_t.outputs["Color"], bsdf_t.inputs["Base Color"])
links_top.new(noise_t.outputs["Fac"], bump_t.inputs["Height"])
links_top.new(bump_t.outputs["Normal"], bsdf_t.inputs["Normal"])
links_top.new(bsdf_t.outputs["BSDF"], out_t.inputs["Surface"])

# --- Underside Gill Material (Dark Chocolate/Brown) ---
mat_gills = bpy.data.materials.new(name="MushroomCap_Gills")
mat_gills.use_nodes = True
nodes_gills = mat_gills.node_tree.nodes
links_gills = mat_gills.node_tree.links
nodes_gills.clear()

out_g = nodes_gills.new(type="ShaderNodeOutputMaterial")
bsdf_g = nodes_gills.new(type="ShaderNodeBsdfPrincipled")
tex_coord_g = nodes_gills.new(type="ShaderNodeTexCoord")
noise_g = nodes_gills.new(type="ShaderNodeTexNoise")
ramp_g = nodes_gills.new(type="ShaderNodeValToRGB")

noise_g.inputs["Scale"].default_value = 16.0
noise_g.inputs["Detail"].default_value = 3.0

ramp_g.color_ramp.elements[0].position = 0.25
ramp_g.color_ramp.elements[0].color = (0.09, 0.06, 0.04, 1.0)  # Deep dark brown
ramp_g.color_ramp.elements[1].position = 0.80
ramp_g.color_ramp.elements[1].color = (0.19, 0.13, 0.09, 1.0)  # Dark cocoa brown

bsdf_g.inputs["Roughness"].default_value = 0.85

links_gills.new(tex_coord_g.outputs["Object"], noise_g.inputs["Vector"])
links_gills.new(noise_g.outputs["Fac"], ramp_g.inputs["Factor"])
links_gills.new(ramp_g.outputs["Color"], bsdf_g.inputs["Base Color"])
links_gills.new(bsdf_g.outputs["BSDF"], out_g.inputs["Surface"])

# Attach materials to object
obj.data.materials.append(mat_top)
obj.data.materials.append(mat_gills)

# ==========================================
# 5. ELEVATED PERSPECTIVE VIEWPORT & LIGHTS
# ==========================================
# Add Camera framed for elevated perspective view
cam_data = bpy.data.cameras.new(name="CapCamera")
cam_obj = bpy.data.objects.new("CapCamera", cam_data)
bpy.context.collection.objects.link(cam_obj)

cam_obj.location = (3.6, -3.6, 2.4)
direction = Vector((0.0, 0.0, 0.35)) - cam_obj.location
cam_obj.rotation_euler = direction.to_track_quat('-Z', 'Y').to_euler()
bpy.context.scene.camera = cam_obj

# Key Light (Top-right illumination for upper surface details)
light_key = bpy.data.lights.new(name="KeySun", type='SUN')
light_key.energy = 3.5
light_key_obj = bpy.data.objects.new("KeySun", light_key)
bpy.context.collection.objects.link(light_key_obj)
light_key_obj.location = (4.0, -2.0, 5.0)
light_key_obj.rotation_euler = (math.radians(45), math.radians(15), math.radians(35))

# Soft Fill Light (From below to reveal dark gill structure)
light_fill = bpy.data.lights.new(name="GillFill", type='AREA')
light_fill.energy = 35.0
light_fill.size = 6.0
light_fill_obj = bpy.data.objects.new("GillFill", light_fill)
bpy.context.collection.objects.link(light_fill_obj)
light_fill_obj.location = (-3.5, 3.5, -2.5)
light_fill_obj.rotation_euler = (math.radians(-50), math.radians(-25), math.radians(-135))
