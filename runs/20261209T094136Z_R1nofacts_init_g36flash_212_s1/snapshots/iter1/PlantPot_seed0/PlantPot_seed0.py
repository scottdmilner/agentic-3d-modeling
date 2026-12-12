import bpy
import bmesh
import math
import random
from mathutils import Vector

# Clear existing objects in the scene
if bpy.context.object:
    bpy.ops.object.mode_set(mode='OBJECT')
bpy.ops.wm.read_factory_settings(use_empty=True)

# -----------------------------------------------------------------------------
# 1. PARAMETRIC PROFILE GENERATION FOR HEMISPHERICAL POT
# -----------------------------------------------------------------------------

profile_pts = []

# Base center recess (slightly elevated interior bottom of the base)
profile_pts.append((0.0, 0.006))
profile_pts.append((0.05, 0.006))
profile_pts.append((0.068, 0.002))

# Flat base foot ring contact
profile_pts.append((0.076, 0.0))
profile_pts.append((0.088, 0.0))
profile_pts.append((0.096, 0.004))

# Outer hemispherical curve profile
R_out = 0.21
Z_center = 0.21
num_outer_pts = 20
phi_start = math.radians(26)
phi_end = math.radians(90)

for i in range(num_outer_pts):
    t = i / (num_outer_pts - 1)
    phi = phi_start + t * (phi_end - phi_start)
    r = R_out * math.sin(phi)
    z = Z_center - R_out * math.cos(phi)
    profile_pts.append((r, z))

# Wide smooth top rim profile (rounded lip)
R_in = 0.192
r_rim_mid = (R_out + R_in) / 2.0
rim_radius = (R_out - R_in) / 2.0
num_rim_pts = 8

for i in range(1, num_rim_pts):
    angle = (i / num_rim_pts) * math.pi
    r = r_rim_mid + rim_radius * math.cos(angle)
    z = Z_center + rim_radius * math.sin(angle)
    profile_pts.append((r, z))

# Inner hemispherical wall profile
num_inner_pts = 18
phi_in_start = math.radians(90)
phi_in_end = math.radians(30)

for i in range(num_inner_pts):
    t = i / (num_inner_pts - 1)
    phi = phi_in_start + t * (phi_in_end - phi_in_start)
    r = R_in * math.sin(phi)
    z = Z_center - R_in * math.cos(phi)
    profile_pts.append((r, z))

# Inner floor transition & center point
profile_pts.append((0.05, 0.026))
profile_pts.append((0.0, 0.026))

# -----------------------------------------------------------------------------
# 2. CONSTRUCT POT MESH VIA BMESH REVOLUTION
# -----------------------------------------------------------------------------

pot_mesh = bpy.data.meshes.new("PlantPotMesh")
pot_obj = bpy.data.objects.new("PlantPot", pot_mesh)
bpy.context.scene.collection.objects.link(pot_obj)

bm = bmesh.new()

# Create vertices from 2D profile
verts = [bm.verts.new((r, 0.0, z)) for r, z in profile_pts]

# Create profile edge chain
for i in range(len(verts) - 1):
    bm.edges.new((verts[i], verts[i + 1]))

# Spin profile around Z-axis (64 segments for smooth roundness)
bmesh.ops.spin(
    bm,
    geom=bm.verts[:] + bm.edges[:],
    angle=2.0 * math.pi,
    steps=64,
    axis=(0, 0, 1),
    cent=(0, 0, 0)
)

# Merge coincident center pole vertices and spin seam
bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=0.0015)

# Re-orient normals outward
bmesh.ops.recalc_face_normals(bm, faces=bm.faces)

# Enable smooth shading for all faces
for face in bm.faces:
    face.smooth = True

bm.to_mesh(pot_mesh)
bm.free()

# Add Subdivision Surface Modifier for pristine surface curvature
subsurf = pot_obj.modifiers.new(name="Subdivision", type='SUBSURF')
subsurf.levels = 2
subsurf.render_levels = 2

# -----------------------------------------------------------------------------
# 3. CONSTRUCT RICH SOIL FILL IN INTERIOR
# -----------------------------------------------------------------------------

soil_mesh = bpy.data.meshes.new("SoilMesh")
soil_obj = bpy.data.objects.new("Soil", soil_mesh)
bpy.context.scene.collection.objects.link(soil_obj)
soil_obj.parent = pot_obj

bm_soil = bmesh.new()
random.seed(101)

segments = 36
rings = 14
max_soil_r = 0.197

center_v = bm_soil.verts.new((0.0, 0.0, 0.175))
ring_verts = [[center_v]]

for r_idx in range(1, rings + 1):
    r_ratio = r_idx / rings
    r = max_soil_r * r_ratio
    # Slight upward mound in center sloping down toward inner pot rim
    base_z = 0.175 - 0.018 * (r_ratio ** 1.6)
    
    current_ring = []
    for s in range(segments):
        angle = (2.0 * math.pi * s) / segments
        
        # Micro soil texture surface displacement
        disp = (
            math.sin(s * 4.0) * math.cos(r_idx * 2.5) * 0.0018 +
            math.sin(s * 9.0 + r_idx * 1.5) * 0.0010 +
            (random.random() - 0.5) * 0.0012
        )
        if r_idx == rings:
            disp = 0.0  # Clean contact edge with inner pot wall
            
        x = r * math.cos(angle)
        y = r * math.sin(angle)
        z = base_z + disp
        current_ring.append(bm_soil.verts.new((x, y, z)))
        
    ring_verts.append(current_ring)

# Create radial fan for center ring
for s in range(segments):
    s_next = (s + 1) % segments
    bm_soil.faces.new([center_v, ring_verts[1][s], ring_verts[1][s_next]])

# Create quad rings for remaining surface
for r_idx in range(1, rings):
    r1 = ring_verts[r_idx]
    r2 = ring_verts[r_idx + 1]
    for s in range(segments):
        s_next = (s + 1) % segments
        bm_soil.faces.new([r1[s], r1[s_next], r2[s_next], r2[s]])

for face in bm_soil.faces:
    face.smooth = True

bm_soil.to_mesh(soil_mesh)
bm_soil.free()

# -----------------------------------------------------------------------------
# 4. MATERIAL SETUP (Glossy Deep Purple-Blue Ceramic & Dark Organic Soil)
# -----------------------------------------------------------------------------

def create_bsdf_material(name):
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    nodes.clear()
    bsdf = nodes.new(type='ShaderNodeBsdfPrincipled')
    output = nodes.new(type='ShaderNodeOutputMaterial')
    mat.node_tree.links.new(bsdf.outputs['BSDF'], output.inputs['Surface'])
    return mat, bsdf

# Pot Material: Deep Purple-Blue High-Gloss Ceramic
mat_pot, bsdf_pot = create_bsdf_material("DeepPurpleBlueGlossy")

# Deep purple-blue color tuned in linear RGB
if 'Base Color' in bsdf_pot.inputs:
    bsdf_pot.inputs['Base Color'].default_value = (0.045, 0.018, 0.16, 1.0)
if 'Roughness' in bsdf_pot.inputs:
    bsdf_pot.inputs['Roughness'].default_value = 0.08
if 'Coat Weight' in bsdf_pot.inputs:
    bsdf_pot.inputs['Coat Weight'].default_value = 1.0
elif 'Coat' in bsdf_pot.inputs:
    bsdf_pot.inputs['Coat'].default_value = 1.0
if 'Coat Roughness' in bsdf_pot.inputs:
    bsdf_pot.inputs['Coat Roughness'].default_value = 0.03

pot_obj.data.materials.append(mat_pot)

# Soil Material: Dark Matte Soil
mat_soil, bsdf_soil = create_bsdf_material("OrganicSoil")

if 'Base Color' in bsdf_soil.inputs:
    bsdf_soil.inputs['Base Color'].default_value = (0.025, 0.018, 0.012, 1.0)
if 'Roughness' in bsdf_soil.inputs:
    bsdf_soil.inputs['Roughness'].default_value = 0.95

soil_obj.data.materials.append(mat_soil)

# Select pot as active object
bpy.context.view_layer.objects.active = pot_obj
pot_obj.select_set(True)
soil_obj.select_set(True)
