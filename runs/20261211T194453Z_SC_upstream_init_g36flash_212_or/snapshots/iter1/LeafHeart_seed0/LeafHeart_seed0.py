import math
import bmesh
import bpy
from mathutils import Vector

# Clear existing scene
bpy.ops.wm.read_factory_settings(use_empty=True)

def get_heart_boundary(theta):
    """
    Classic parametric heart curve for leaf boundary outline.
    theta in [0, pi]: 0 is top basal notch, pi is bottom sharp tip.
    """
    # X and Y coordinates of classic cordate curve
    x = 1.65 * (math.sin(theta) ** 3)
    y = 1.35 * math.cos(theta) - 0.52 * math.cos(2 * theta) - 0.22 * math.cos(3 * theta) - 0.10 * math.cos(4 * theta)
    return x, y

def get_leaf_surface_point(u, theta):
    """
    u in [-1, 1]: -1 is left edge, 0 is central midrib, +1 is right edge.
    theta in [0, pi]: 0 at top notch, pi at bottom tip.
    """
    abs_u = abs(u)
    side = 1.0 if u >= 0 else -1.0

    # Get boundary point for right side
    x_b, y_b = get_heart_boundary(theta)

    # Midrib position along central axis (u=0)
    y_notch = 1.35 - 0.52 - 0.22 - 0.10  # y at theta = 0 (~0.51)
    y_tip = -1.35 - 0.52 + 0.22 - 0.10   # y at theta = pi (~-1.75)
    t = theta / math.pi
    y_mid = y_notch * (1.0 - t) + y_tip * t

    # Interior position interpolated across leaf surface
    x = side * abs_u * x_b
    y = (1.0 - abs_u) * y_mid + abs_u * y_b

    # 3D Sculpting & Crease
    # 1. Transverse upward V-shape fold (cupping towards edges)
    z_cup = 0.22 * (abs_u ** 0.85) * (1.0 - 0.2 * t)

    # 2. Longitudinal gentle arching along length
    z_arch = 0.12 * math.sin(math.pi * t)

    # 3. Midrib crease trough along center line (u = 0)
    z_crease = -0.05 * math.exp(-((abs_u / 0.08) ** 2))

    # 4. Lobe downward curl near top base
    z_lobe = -0.08 * (1.0 - t / 0.3) * (abs_u ** 2) if t < 0.3 else 0.0

    z = z_cup + z_arch + z_crease + z_lobe

    return Vector((x, y, z))

# --- Create Leaf Blade Mesh ---
mesh_blade = bpy.data.meshes.new("HeartLeafBladeMesh")
obj_blade = bpy.data.objects.new("HeartLeafBlade", mesh_blade)
bpy.context.collection.objects.link(obj_blade)

bm_blade = bmesh.new()

NU = 40      # Grid divisions across width (-1 to +1)
N_THETA = 50 # Grid divisions along length (notch to tip)

grid_verts = []
for j in range(N_THETA + 1):
    theta = (j / N_THETA) * math.pi
    row = []
    for i in range(NU + 1):
        u = (i / NU) * 2.0 - 1.0
        pos = get_leaf_surface_point(u, theta)
        vert = bm_blade.verts.new(pos)
        row.append(vert)
    grid_verts.append(row)

for j in range(N_THETA):
    for i in range(NU):
        v0 = grid_verts[j][i]
        v1 = grid_verts[j][i + 1]
        v2 = grid_verts[j + 1][i + 1]
        v3 = grid_verts[j + 1][i]
        bm_blade.faces.new((v0, v1, v2, v3))

# Merge coincident vertices at notch and tip
bmesh.ops.remove_doubles(bm_blade, verts=bm_blade.verts, dist=0.005)
bmesh.ops.recalc_face_normals(bm_blade, faces=bm_blade.faces)

bm_blade.to_mesh(mesh_blade)
bm_blade.free()

# --- Create Stem / Petiole ---
mesh_stem = bpy.data.meshes.new("PetioleMesh")
obj_stem = bpy.data.objects.new("Petiole", mesh_stem)
bpy.context.collection.objects.link(obj_stem)

bm_stem = bmesh.new()

N_STEM_STEPS = 35
N_CIRC = 10

stem_rings = []
# Attach point at basal notch
p_notch = get_leaf_surface_point(0.0, 0.0)

for k in range(N_STEM_STEPS + 1):
    t = k / N_STEM_STEPS
    # Curve backwards and slightly down from basal notch
    x = 0.0
    y = p_notch.y + 0.9 * (t ** 0.9)
    z = p_notch.z - 0.35 * (t ** 1.2) - 0.02
    radius = 0.045 * (1.0 - 0.25 * t)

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

# --- Join Blade and Stem ---
bpy.ops.object.select_all(action="DESELECT")
obj_blade.select_set(True)
obj_stem.select_set(True)
bpy.context.view_layer.objects.active = obj_blade
bpy.ops.object.join()

leaf_obj = bpy.context.active_object
leaf_obj.name = "Heart_Leaf"

# Smooth Shading
for poly in leaf_obj.data.polygons:
    poly.use_smooth = True

# --- Modifiers ---
# Solidify for leaf thickness
mod_solid = leaf_obj.modifiers.new(name="Solidify", type='SOLIDIFY')
mod_solid.thickness = 0.008
mod_solid.offset = -0.1

# Subdivision Surface for smooth curves
mod_sub = leaf_obj.modifiers.new(name="Subdivision", type='SUBSURF')
mod_sub.levels = 2
mod_sub.render_levels = 2

# Center leaf geometry near origin and tilt for elevated viewing
leaf_obj.location = (0.0, 0.5, -0.1)
leaf_obj.rotation_euler = (math.radians(-18), math.radians(6), math.radians(-12))

# --- Material: Soft Pale Green with Veins ---
mat = bpy.data.materials.new(name="PaleSoftGreenLeafMat")
mat.use_nodes = True
nodes = mat.node_tree.nodes
links = mat.node_tree.links
nodes.clear()

node_out = nodes.new(type="ShaderNodeOutputMaterial")
node_out.location = (400, 0)

node_bsdf = nodes.new(type="ShaderNodeBsdfPrincipled")
node_bsdf.location = (100, 0)
links.new(node_bsdf.outputs["BSDF"], node_out.inputs["Surface"])

node_coord = nodes.new(type="ShaderNodeTexCoord")
node_coord.location = (-800, 0)

node_map = nodes.new(type="ShaderNodeMapping")
node_map.location = (-600, 0)
node_map.inputs["Scale"].default_value = (1.5, 1.2, 1.0)
links.new(node_coord.outputs["Object"], node_map.inputs["Vector"])

# Wave texture for lateral secondary veins
node_wave = nodes.new(type="ShaderNodeTexWave")
node_wave.location = (-380, 140)
node_wave.wave_type = "RINGS"
node_wave.rings_direction = "Y"
node_wave.inputs["Scale"].default_value = 4.8
node_wave.inputs["Distortion"].default_value = 2.8
node_wave.inputs["Detail"].default_value = 3.0
links.new(node_map.outputs["Vector"], node_wave.inputs["Vector"])

# ColorRamp for pale soft green color palette
node_ramp = nodes.new(type="ShaderNodeValToRGB")
node_ramp.location = (-140, 140)

# Soft pale green main body
node_ramp.color_ramp.elements[0].position = 0.3
node_ramp.color_ramp.elements[0].color = (0.52, 0.73, 0.42, 1.0)

# Slightly lighter pale yellow-green for veins
node_ramp.color_ramp.elements[1].position = 0.75
node_ramp.color_ramp.elements[1].color = (0.64, 0.81, 0.52, 1.0)

links.new(node_wave.outputs["Color"], node_ramp.inputs["Fac"])

# Fine surface bump texture
node_noise = nodes.new(type="ShaderNodeTexNoise")
node_noise.location = (-380, -160)
node_noise.inputs["Scale"].default_value = 40.0
node_noise.inputs["Detail"].default_value = 3.0

node_bump = nodes.new(type="ShaderNodeBump")
node_bump.location = (-140, -160)
node_bump.inputs["Strength"].default_value = 0.035
links.new(node_map.outputs["Vector"], node_noise.inputs["Vector"])
links.new(node_noise.outputs["Fac"], node_bump.inputs["Height"])

# Set BSDF properties safely for Blender 5.0 / 4.x API
if "Base Color" in node_bsdf.inputs:
    links.new(node_ramp.outputs["Color"], node_bsdf.inputs["Base Color"])

if "Roughness" in node_bsdf.inputs:
    node_bsdf.inputs["Roughness"].default_value = 0.32

if "Subsurface Weight" in node_bsdf.inputs:
    node_bsdf.inputs["Subsurface Weight"].default_value = 0.25
elif "Subsurface" in node_bsdf.inputs:
    node_bsdf.inputs["Subsurface"].default_value = 0.25

if "Subsurface Radius" in node_bsdf.inputs:
    node_bsdf.inputs["Subsurface Radius"].default_value = (0.5, 0.75, 0.3)

if "Normal" in node_bsdf.inputs:
    links.new(node_bump.outputs["Normal"], node_bsdf.inputs["Normal"])

leaf_obj.data.materials.append(mat)