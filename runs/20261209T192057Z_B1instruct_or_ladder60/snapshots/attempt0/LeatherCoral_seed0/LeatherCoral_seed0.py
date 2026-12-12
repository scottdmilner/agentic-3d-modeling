import bpy
import bmesh
import math
import random
from mathutils import Vector, Matrix, Noise

# ==========================================================
# 1. CLEAR SCENE
# ==========================================================
bpy.ops.object.select_all(action='SELECT')
bpy.ops.object.delete(use_global=False)

for mesh in bpy.data.meshes:
    bpy.data.meshes.remove(mesh)
for mat in bpy.data.materials:
    bpy.data.materials.remove(mat)

random.seed(42)

# ==========================================================
# 2. PARAMETRIC LEATHER CORAL BASE GEOMETRY
# ==========================================================
bm = bmesh.new()

N_RINGS = 28
N_SEG = 96
SPIRE_HEIGHT = 0.42
SPIRE_RADIUS = 0.14
CROWN_RADIUS = 0.95

top_grid = []

# Generate Top Surface Vertices
for i in range(N_RINGS + 1):
    u = i / N_RINGS  # 0 to 1 from center to margin
    ring = []
    for j in range(N_SEG):
        theta = (j / N_SEG) * 2 * math.pi

        # Multi-frequency radial lobe shaping (8 primary lobes + secondary undulations)
        lobe_1 = 0.18 * math.sin(8 * theta)
        lobe_2 = 0.09 * math.sin(5 * theta + 0.7)
        lobe_3 = 0.04 * math.cos(13 * theta - 0.5)
        r_max = CROWN_RADIUS * (1.0 + lobe_1 + lobe_2 + lobe_3)

        r = u * r_max

        # Height profile: Central spire + central dish depression + undulating margin folds
        # Central upright spire (exponential decay with radius)
        z_spire = SPIRE_HEIGHT * math.exp(-((r / SPIRE_RADIUS) ** 2))

        # Dish depression
        z_dish = -0.10 * math.sin(math.pi * min(u * 1.1, 1.0))

        # Fleshy edge folds (amplitude grows towards outer rim)
        fold_weight = math.pow(u, 2.2)
        z_folds = fold_weight * (
            0.16 * math.sin(8 * theta)
            + 0.09 * math.cos(16 * theta + 0.4)
            + 0.04 * math.sin(24 * theta - 0.8)
        )

        # Micro organic height variation
        z_noise = 0.012 * math.sin(12 * r + 8 * theta)

        z = 0.28 + z_spire + z_dish + z_folds + z_noise

        x = r * math.cos(theta)
        y = r * math.sin(theta)

        v = bm.verts.new((x, y, z))
        ring.append(v)
    top_grid.append(ring)

# Create Quads for Top Dish Surface
for i in range(N_RINGS):
    for j in range(N_SEG):
        j_next = (j + 1) % N_SEG
        v1 = top_grid[i][j]
        v2 = top_grid[i][j_next]
        v3 = top_grid[i + 1][j_next]
        v4 = top_grid[i + 1][j]
        bm.faces.new((v1, v2, v3, v4))

# Merge central ring verts at the spire tip for clean apex topology
bmesh.ops.remove_doubles(bm, verts=top_grid[0], dist=0.02)

# Generate Bottom Stalk & Underside
STALK_RINGS = 16
bottom_grid = []

for k in range(1, STALK_RINGS + 1):
    v_factor = k / STALK_RINGS  # 0 at rim, 1 at ground base
    ring = []
    for j in range(N_SEG):
        theta = (j / N_SEG) * 2 * math.pi

        # Top rim vertex reference
        v_rim = top_grid[N_RINGS][j]
        r_rim = math.hypot(v_rim.co.x, v_rim.co.y)

        # Stalk radius profile (tapering down to thick base resting at origin)
        r_base_target = 0.28 + 0.04 * math.sin(5 * theta)
        r_curr = r_rim * ((1.0 - v_factor) ** 0.5) + r_base_target * (v_factor ** 0.5)

        # Z height tapering down to z = 0.0
        z_rim = v_rim.co.z
        z_curr = z_rim * ((1.0 - v_factor) ** 1.6)

        x = r_curr * math.cos(theta)
        y = r_curr * math.sin(theta)

        v = bm.verts.new((x, y, z_curr))
        ring.append(v)
    bottom_grid.append(ring)

# Connect Outer Rim to Bottom Stalk Rings
prev_ring = top_grid[N_RINGS]
for k in range(STALK_RINGS):
    curr_ring = bottom_grid[k]
    for j in range(N_SEG):
        j_next = (j + 1) % N_SEG
        bm.faces.new((prev_ring[j], prev_ring[j_next], curr_ring[j_next], curr_ring[j]))
    prev_ring = curr_ring

# Close Bottom Base Cap
base_center = bm.verts.new((0.0, 0.0, 0.01))
last_ring = bottom_grid[-1]
for j in range(N_SEG):
    j_next = (j + 1) % N_SEG
    bm.faces.new((last_ring[j_next], last_ring[j], base_center))

# Clean up & Recalculate Normals
bm.normal_update()
mesh_data = bpy.data.meshes.new("LeatherCoralMesh")
bm.to_mesh(mesh_data)
bm.free()

coral_obj = bpy.data.objects.new("LeatherCoral", mesh_data)
bpy.context.collection.objects.link(coral_obj)
bpy.context.view_layer.objects.active = coral_obj
coral_obj.select_set(True)

# ==========================================================
# 3. SUBDIVISION & SURFACE REFINEMENT
# ==========================================================
subsurf = coral_obj.modifiers.new(name="Subdivision", type='SUBSURF')
subsurf.levels = 2
subsurf.render_levels = 2
bpy.ops.object.modifier_apply(modifier="Subdivision")

# Smooth shading
for poly in coral_obj.data.polygons:
    poly.use_smooth = True

# Convert subdivided mesh back to bmesh to populate micro polyps
bm = bmesh.new()
bm.from_mesh(coral_obj.data)
bm.faces.ensure_lookup_table()
bm.verts.ensure_lookup_table()

# ==========================================================
# 4. DENSE MICRO-POLYP & GRANULAR BUMP GENERATION
# ==========================================================
def add_polyp_bump(bm_target, pos, normal, scale=1.0, is_extended=False):
    """Generates individual soft coral autozooid polyps directly onto surface."""
    z_axis = normal.normalized()
    if abs(z_axis.z) < 0.99:
        x_axis = z_axis.cross(Vector((0, 0, 1))).normalized()
    else:
        x_axis = z_axis.cross(Vector((1, 0, 0))).normalized()
    y_axis = z_axis.cross(x_axis).normalized()

    # Random rotation around local normal
    rand_a = random.uniform(0, 2 * math.pi)
    ca, sa = math.cos(rand_a), math.sin(rand_a)
    x_rot = x_axis * ca + y_axis * sa
    y_rot = -x_axis * sa + y_axis * ca

    rot_mat = Matrix([
        [x_rot.x, y_rot.x, z_axis.x],
        [x_rot.y, y_rot.y, z_axis.y],
        [x_rot.z, y_rot.z, z_axis.z]
    ])

    r_base = 0.0055 * scale
    r_top = 0.0035 * scale
    height = (0.009 if is_extended else 0.005) * scale

    n_sides = 6
    b_verts = []
    t_verts = []

    for idx in range(n_sides):
        ang = (idx / n_sides) * 2 * math.pi
        p_b = pos + rot_mat @ Vector((r_base * math.cos(ang), r_base * math.sin(ang), 0.0))
        p_t = pos + rot_mat @ Vector((r_top * math.cos(ang), r_top * math.sin(ang), height))
        b_verts.append(bm_target.verts.new(p_b))
        t_verts.append(bm_target.verts.new(p_t))

    # Side faces
    for idx in range(n_sides):
        idx_n = (idx + 1) % n_sides
        bm_target.faces.new((b_verts[idx], b_verts[idx_n], t_verts[idx_n], t_verts[idx]))

    # Top crown / tentacles
    if is_extended:
        # 8-lobed crown tip
        crown_center = pos + rot_mat @ Vector((0, 0, height + 0.003 * scale))
        c_vert = bm_target.verts.new(crown_center)
        for idx in range(n_sides):
            idx_n = (idx + 1) % n_sides
            bm_target.faces.new((t_verts[idx], t_verts[idx_n], c_vert))
    else:
        # Granular rounded pore tip
        crown_center = pos + rot_mat @ Vector((0, 0, height * 1.15))
        c_vert = bm_target.verts.new(crown_center)
        for idx in range(n_sides):
            idx_n = (idx + 1) % n_sides
            bm_target.faces.new((t_verts[idx], t_verts[idx_n], c_vert))

# Identify upper surface faces for dense polyp coverage
upper_faces = [f for f in bm.faces if f.normal.z > 0.15 and f.calc_center_median().z > 0.18]

for f in upper_faces:
    center = f.calc_center_median()
    norm = f.normal
    
    # Polyp density varies naturally across crown
    num_polyps = random.choice([1, 2, 2, 3])
    
    for p_i in range(num_polyps):
        # Barycentric jitter inside face
        r1, r2 = math.sqrt(random.random()), random.random()
        wA = 1 - r1
        wB = r1 * (1 - r2)
        wC = r1 * r2
        
        if len(f.verts) >= 3:
            p_pos = wA * f.verts[0].co + wB * f.verts[1].co + wC * f.verts[2].co
        else:
            p_pos = center

        p_scale = random.uniform(0.65, 1.25)
        is_ext = random.random() < 0.35  # Some polyps extended, others granular bumps
        
        add_polyp_bump(bm, p_pos, norm, scale=p_scale, is_extended=is_ext)

# Write populated mesh back
bm.to_mesh(coral_obj.data)
bm.free()

# Final Smooth & Normal recalculation
bpy.ops.object.mode_set(mode='EDIT')
bpy.ops.mesh.select_all(action='SELECT')
bpy.ops.mesh.normals_make_consistent(inside=False)
bpy.ops.object.mode_set(mode='OBJECT')

# ==========================================================
# 5. PROCEDURAL SHADER MATERIAL (WARM SANDY BROWN / OLIVE)
# ==========================================================
mat = bpy.data.materials.new(name="LeatherCoralShader")
mat.use_nodes = True
coral_obj.data.materials.append(mat)

nodes = mat.node_tree.nodes
links = mat.node_tree.links

nodes.clear()

# Material Nodes Output & Principled BSDF
node_output = nodes.new(type='ShaderNodeOutputMaterial')
node_bsdf = nodes.new(type='ShaderNodeBsdfPrincipled')
node_output.location = (400, 0)
node_bsdf.location = (0, 0)
links.new(node_bsdf.outputs['BSDF'], node_output.inputs['Surface'])

# Procedural Noise for Sandy Brown & Olive-Green Coloration
node_noise = nodes.new(type='ShaderNodeTexNoise')
node_noise.inputs['Scale'].default_value = 12.0
node_noise.inputs['Detail'].default_value = 6.0
node_noise.inputs['Roughness'].default_value = 0.75
node_noise.location = (-600, 100)

node_color_ramp = nodes.new(type='ShaderNodeValToRGB')
node_color_ramp.location = (-300, 100)

# Color Ramp Stops: Warm Sandy Brown -> Olive Green -> Muted Ochre
ramp = node_color_ramp.color_ramp
ramp.elements[0].position = 0.25
ramp.elements[0].color = (0.72, 0.54, 0.34, 1.0)  # Warm Sandy Brown

ramp.elements[1].position = 0.65
ramp.elements[1].color = (0.32, 0.38, 0.18, 1.0)  # Olive Green Tone

stop3 = ramp.elements.new(0.88)
stop3.color = (0.80, 0.64, 0.42, 1.0)              # Light Sandy Tan

links.new(node_noise.outputs['Factor'], node_color_ramp.inputs['Fac'])
links.new(node_color_ramp.outputs['Color'], node_bsdf.inputs['Base Color'])

# Rough & Matte Translucent Soft Coral Appearance
if 'Roughness' in node_bsdf.inputs:
    node_bsdf.inputs['Roughness'].default_value = 0.88

if 'Subsurface Weight' in node_bsdf.inputs:
    node_bsdf.inputs['Subsurface Weight'].default_value = 0.25
elif 'Subsurface' in node_bsdf.inputs:
    node_bsdf.inputs['Subsurface'].default_value = 0.25

if 'Subsurface Color' in node_bsdf.inputs:
    node_bsdf.inputs['Subsurface Color'].default_value = (0.75, 0.50, 0.30, 1.0)

# Micro bump for skin pore granularity
node_bump = nodes.new(type='ShaderNodeTexNoise')
node_bump.inputs['Scale'].default_value = 65.0
node_bump.location = (-600, -200)

node_bump_map = nodes.new(type='ShaderNodeBump')
node_bump_map.inputs['Strength'].default_value = 0.15
node_bump_map.location = (-300, -200)

links.new(node_bump.outputs['Factor'], node_bump_map.inputs['Height'])
links.new(node_bump_map.outputs['Normal'], node_bsdf.inputs['Normal'])

# Ensure Object Centered at Origin
coral_obj.location = (0, 0, 0)