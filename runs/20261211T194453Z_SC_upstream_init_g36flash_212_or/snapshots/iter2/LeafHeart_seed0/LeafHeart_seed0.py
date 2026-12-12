import math
import bmesh
import bpy
from mathutils import Vector

# Clear existing scene
bpy.ops.wm.read_factory_settings(use_empty=True)

def heart_profile(t):
    """
    Returns (x_bound, y_center) for t in [0, 1].
    t = 0 is top basal notch, t = 1 is bottom sharp tip.
    """
    a = t * math.pi
    # Symmetrical broad cordate outline
    x_bound = 1.65 * (math.sin(a) ** 3)
    y_center = 1.30 * math.cos(a) - 0.48 * math.cos(2 * a) - 0.18 * math.cos(3 * a) - 0.08 * math.cos(4 * a)
    return x_bound, y_center

def leaf_surface_point(u, t):
    """
    u in [-1, 1]: across leaf width (-1 left edge, 0 center midrib, +1 right edge).
    t in [0, 1]: along leaf length (0 top notch, 1 bottom tip).
    """
    x_b, y_c = heart_profile(t)
    
    x = u * x_b
    y = y_c

    # Envelope factor that vanishes smoothly at notch (t=0) and tip (t=1)
    env = math.sin(t * math.pi)

    # 1. Transverse upward V-shape / cupping across width
    z_cup = 0.28 * (abs(u) ** 1.4) * env

    # 2. Central midrib trough crease along center line (u = 0)
    z_crease = -0.06 * math.exp(-((u / 0.12) ** 2)) * env

    # 3. Longitudinal upward arching curve along length
    z_arch = 0.14 * math.sin(math.pi * (t ** 0.8))

    # 4. Subtle downward curl at top lobes (near t=0)
    z_lobe = -0.10 * (1.0 - abs(u) ** 2) * ((0.3 - t) / 0.3) if t < 0.3 else 0.0

    z = z_cup + z_crease + z_arch + z_lobe
    return Vector((x, y, z))

# --- 1. Create Leaf Blade Mesh ---
mesh_blade = bpy.data.meshes.new("HeartLeafBladeMesh")
obj_blade = bpy.data.objects.new("HeartLeafBlade", mesh_blade)
bpy.context.collection.objects.link(obj_blade)

bm_blade = bmesh.new()

NU = 36      # Grid resolution across width
NT = 50      # Grid resolution along length

grid_verts = []
for j in range(NT + 1):
    t = j / NT
    row = []
    for i in range(NU + 1):
        u = (i / NU) * 2.0 - 1.0
        pos = leaf_surface_point(u, t)
        vert = bm_blade.verts.new(pos)
        row.append(vert)
    grid_verts.append(row)

for j in range(NT):
    for i in range(NU):
        v0 = grid_verts[j][i]
        v1 = grid_verts[j][i + 1]
        v2 = grid_verts[j + 1][i + 1]
        v3 = grid_verts[j + 1][i]
        bm_blade.faces.new((v0, v1, v2, v3))

# Weld coincident tip and notch vertices cleanly
bmesh.ops.remove_doubles(bm_blade, verts=bm_blade.verts, dist=0.02)
bmesh.ops.recalc_face_normals(bm_blade, faces=bm_blade.faces)

bm_blade.to_mesh(mesh_blade)
bm_blade.free()

# --- 2. Create Midrib Vein (Underside/Center Ridge) ---
mesh_midrib = bpy.data.meshes.new("MidribMesh")
obj_midrib = bpy.data.objects.new("Midrib", mesh_midrib)
bpy.context.collection.objects.link(obj_midrib)

bm_midrib = bmesh.new()
N_MIDRIB_STEPS = 40
N_CIRC = 8

midrib_rings = []
for j in range(N_MIDRIB_STEPS + 1):
    t = j / N_MIDRIB_STEPS
    p_center = leaf_surface_point(0.0, t)
    # Midrib thickens near base, tapers towards tip
    r = 0.035 * (1.0 - 0.75 * t)
    
    ring = []
    for c in range(N_CIRC):
        angle = (c / N_CIRC) * 2.0 * math.pi
        # Offset slightly to underside of leaf
        rx = p_center.x + r * math.cos(angle)
        ry = p_center.y
        rz = p_center.z - 0.015 + r * math.sin(angle)
        ring.append(bm_midrib.verts.new((rx, ry, rz)))
    midrib_rings.append(ring)

for j in range(N_MIDRIB_STEPS):
    r1 = midrib_rings[j]
    r2 = midrib_rings[j + 1]
    for c in range(N_CIRC):
        c_next = (c + 1) % N_CIRC
        bm_midrib.faces.new((r1[c], r1[c_next], r2[c_next], r2[c]))

bmesh.ops.recalc_face_normals(bm_midrib, faces=bm_midrib.faces)
bm_midrib.to_mesh(mesh_midrib)
bm_midrib.free()

# --- 3. Create Stem / Petiole ---
mesh_stem = bpy.data.meshes.new("PetioleMesh")
obj_stem = bpy.data.objects.new("Petiole", mesh_stem)
bpy.context.collection.objects.link(obj_stem)

bm_stem = bmesh.new()
N_STEM_STEPS = 30
p_notch = leaf_surface_point(0.0, 0.0)

stem_rings = []
for k in range(N_STEM_STEPS + 1):
    st = k / N_STEM_STEPS
    # Curve upward-backwards from basal notch
    x = 0.0
    y = p_notch.y + 0.85 * (st ** 0.85)
    z = p_notch.z - 0.35 * (st ** 1.1) - 0.01
    radius = 0.04 * (1.0 - 0.2 * st)

    ring = []
    for c in range(N_CIRC):
        angle = (c / N_CIRC) * 2.0 * math.pi
        rx = x + radius * math.cos(angle)
        ry = y
        rz = z + radius * math.sin(angle)
        ring.append(bm_stem.verts.new((rx, ry, rz)))
    stem_rings.append(ring)

for k in range(N_STEM_STEPS):
    r1 = stem_rings[k]
    r2 = stem_rings[k + 1]
    for c in range(N_CIRC):
        c_next = (c + 1) % N_CIRC
        bm_stem.faces.new((r1[c], r1[c_next], r2[c_next], r2[c]))

bmesh.ops.recalc_face_normals(bm_stem, faces=bm_stem.faces)
bm_stem.to_mesh(mesh_stem)
bm_stem.free()

# --- 4. Join Objects ---
bpy.ops.object.select_all(action="DESELECT")
obj_blade.select_set(True)
obj_midrib.select_set(True)
obj_stem.select_set(True)
bpy.context.view_layer.objects.active = obj_blade
bpy.ops.object.join()

leaf_obj = bpy.context.active_object
leaf_obj.name = "Heart_Leaf"

# Smooth Shading
for poly in leaf_obj.data.polygons:
    poly.use_smooth = True

# --- 5. Modifiers ---
mod_solid = leaf_obj.modifiers.new(name="Solidify", type='SOLIDIFY')
mod_solid.thickness = 0.006
mod_solid.offset = 0.0

mod_sub = leaf_obj.modifiers.new(name="Subdivision", type='SUBSURF')
mod_sub.levels = 2
mod_sub.render_levels = 2

# Positioning & Elevated View Rotation (Facing camera naturally)
leaf_obj.location = (0.0, 0.15, 0.05)
leaf_obj.rotation_euler = (math.radians(-38), math.radians(5), math.radians(-10))

# --- 6. Material Setup: Soft Pale Green with Veins ---
mat = bpy.data.materials.new(name="PaleSoftGreenLeafMat")
mat.use_nodes = True
nodes = mat.node_tree.nodes
links = mat.node_tree.links
nodes.clear()

node_out = nodes.new(type="ShaderNodeOutputMaterial")
node_out.location = (500, 0)

node_bsdf = nodes.new(type="ShaderNodeBsdfPrincipled")
node_bsdf.location = (200, 0)
links.new(node_bsdf.outputs["BSDF"], node_out.inputs["Surface"])

node_coord = nodes.new(type="ShaderNodeTexCoord")
node_coord.location = (-900, 0)

node_map = nodes.new(type="ShaderNodeMapping")
node_map.location = (-700, 0)
node_map.inputs["Scale"].default_value = (2.2, 1.8, 1.0)
links.new(node_coord.outputs["Object"], node_map.inputs["Vector"])

# Procedural Vein Pattern (Voronoi + Noise)
node_voronoi = nodes.new(type="ShaderNodeTexVoronoi")
node_voronoi.location = (-480, 150)
node_voronoi.feature = "DISTANCE_TO_EDGE"
node_voronoi.inputs["Scale"].default_value = 14.0

node_noise = nodes.new(type="ShaderNodeTexNoise")
node_noise.location = (-480, -150)
node_noise.inputs["Scale"].default_value = 25.0
node_noise.inputs["Detail"].default_value = 4.0

links.new(node_map.outputs["Vector"], node_voronoi.inputs["Vector"])
links.new(node_map.outputs["Vector"], node_noise.inputs["Vector"])

# Mix Voronoi and Noise for natural branching leaf veins
node_mix = nodes.new(type="ShaderNodeMix")
node_mix.data_type = 'FLOAT'
node_mix.location = (-260, 100)
node_mix.inputs["Factor"].default_value = 0.35
links.new(node_voronoi.outputs["Distance"], node_mix.inputs[1])
links.new(node_noise.outputs["Fac"], node_mix.inputs[2])

# ColorRamp for Pale Soft Green Palette
node_ramp = nodes.new(type="ShaderNodeValToRGB")
node_ramp.location = (-40, 100)

# Soft pale sage green main lamina body
node_ramp.color_ramp.elements[0].position = 0.15
node_ramp.color_ramp.elements[0].color = (0.46, 0.68, 0.42, 1.0)

# Lighter pale yellow-green for veins
node_ramp.color_ramp.elements[1].position = 0.65
node_ramp.color_ramp.elements[1].color = (0.62, 0.78, 0.52, 1.0)

links.new(node_mix.outputs["Result"], node_ramp.inputs["Fac"])

# Fine surface bump texture
node_bump = nodes.new(type="ShaderNodeBump")
node_bump.location = (-40, -150)
node_bump.inputs["Strength"].default_value = 0.025
links.new(node_noise.outputs["Fac"], node_bump.inputs["Height"])

# Set BSDF properties safely for Blender 5.0
if "Base Color" in node_bsdf.inputs:
    links.new(node_ramp.outputs["Color"], node_bsdf.inputs["Base Color"])

if "Roughness" in node_bsdf.inputs:
    node_bsdf.inputs["Roughness"].default_value = 0.38

if "Subsurface Weight" in node_bsdf.inputs:
    node_bsdf.inputs["Subsurface Weight"].default_value = 0.30
elif "Subsurface" in node_bsdf.inputs:
    node_bsdf.inputs["Subsurface"].default_value = 0.30

if "Subsurface Radius" in node_bsdf.inputs:
    node_bsdf.inputs["Subsurface Radius"].default_value = (0.5, 0.75, 0.35)

if "Normal" in node_bsdf.inputs:
    links.new(node_bump.outputs["Normal"], node_bsdf.inputs["Normal"])

leaf_obj.data.materials.append(mat)