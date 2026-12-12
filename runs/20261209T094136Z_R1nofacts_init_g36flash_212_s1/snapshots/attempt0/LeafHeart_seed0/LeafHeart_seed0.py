import math
import bmesh
import bpy
from mathutils import Vector

# Clear existing scene
bpy.ops.wm.read_factory_settings(use_empty=True)

def get_leaf_point(u_side, v, L=3.2, W_max=1.55, W_lobe=1.1, H_lobe=0.68):
    """
    Calculates 3D position (X, Y, Z) for a heart-shaped (cordate) leaf surface.
    u_side: normalized width position in [-1, 1] (0 is central midrib)
    v: normalized length position in [0, 1] (0 is basal notch, 1 is leaf tip)
    """
    u = abs(u_side)
    side = 1.0 if u_side >= 0 else -1.0

    # 2D Cordate (Heart) Boundary Contour
    if v < 0.2:
        k = v / 0.2
        X_b = W_lobe * math.sin(math.pi * 0.5 * k)
        Y_b = H_lobe * (math.sin(math.pi * 0.5 * k) ** 1.5)
        Y_mid = 0.0
    else:
        k = (v - 0.2) / 0.8
        w_factor = math.sin(0.5 * math.pi * ((1.0 - k) ** 0.65))
        X_b = (W_lobe * (1.0 - k) + W_max * k) * w_factor
        Y_b = H_lobe * ((1.0 - k) ** 1.8) - k * L
        Y_mid = -k * L

    # Interpolate interior X and Y positions
    x = side * u * X_b
    y = (1.0 - u) * Y_mid + u * Y_b

    # 3D Leaf Surface Sculpting (Z-displacement)
    # 1. Transverse V-shape fold (leaf edges lift upward from midrib)
    z_v_shape = 0.35 * (u ** 0.75) * (1.0 - 0.15 * (v if v >= 0.2 else 0.0))

    # 2. Longitudinal arch (camber along leaf length)
    if v >= 0.2:
        k_arch = (v - 0.2) / 0.8
        z_arch = 0.22 * math.sin(math.pi * (k_arch ** 0.7)) - 0.1 * k_arch
    else:
        z_arch = 0.12 * (v / 0.2)

    # 3. Lobe downward curl at upper edges
    z_lobe = -0.14 * (1.0 - v / 0.3) * (u ** 2) if v < 0.3 else 0.0

    # 4. Central midrib trough/crease on upper surface
    z_crease = -0.04 * math.exp(-((u / 0.05) ** 2))

    # 5. Secondary veins relief (procedural raised ridges branching off midrib)
    z_veins = 0.0
    if v >= 0.12 and u > 0.04:
        vein_origins = [0.18, 0.32, 0.46, 0.60, 0.74, 0.87]
        for v_org in vein_origins:
            v_vein = v_org + 0.20 * (u ** 1.15)
            dist_v = abs(v - v_vein)
            width_v = 0.024 + 0.016 * u
            if dist_v < width_v * 2.5:
                ridge = math.exp(-((dist_v / width_v) ** 2))
                attenuation = math.sin(math.pi * u) * (1.0 - 0.35 * v) * (v_org + 0.15)
                z_veins += 0.03 * ridge * attenuation

    z = z_v_shape + z_arch + z_lobe + z_crease + z_veins

    return Vector((x, y, z))

# --- Generate Leaf Blade Mesh ---
mesh_blade = bpy.data.meshes.new("HeartLeafBladeMesh")
obj_blade = bpy.data.objects.new("HeartLeafBlade", mesh_blade)
bpy.context.collection.objects.link(obj_blade)

bm_blade = bmesh.new()

NU = 52  # Grid divisions across leaf width
NV = 72  # Grid divisions along leaf length

grid_verts = []
for j in range(NV + 1):
    v = j / NV
    row = []
    for i in range(NU + 1):
        u_side = (i / NU) * 2.0 - 1.0
        pos = get_leaf_point(u_side, v)
        vert = bm_blade.verts.new(pos)
        row.append(vert)
    grid_verts.append(row)

for j in range(NV):
    for i in range(NU):
        v0 = grid_verts[j][i]
        v1 = grid_verts[j][i + 1]
        v2 = grid_verts[j + 1][i + 1]
        v3 = grid_verts[j + 1][i]
        bm_blade.faces.new((v0, v1, v2, v3))

# Clean up coincident vertices at notch & tip
bmesh.ops.remove_doubles(bm_blade, verts=bm_blade.verts, dist=0.002)
bmesh.ops.recalc_face_normals(bm_blade, faces=bm_blade.faces)

bm_blade.to_mesh(mesh_blade)
bm_blade.free()

# --- Generate Petiole & Midrib Stem Mesh ---
mesh_stem = bpy.data.meshes.new("PetioleMesh")
obj_stem = bpy.data.objects.new("Petiole", mesh_stem)
bpy.context.collection.objects.link(obj_stem)

bm_stem = bmesh.new()

N_stem_steps = 45
N_circle = 12

stem_rings = []
for k in range(N_stem_steps + 1):
    t = k / N_stem_steps

    if t < 0.28:
        # Petiole section extending behind basal notch
        s = t / 0.28
        x = 0.0
        y = 1.35 * (1.0 - s)
        z = -0.36 * ((1.0 - s) ** 1.3) - 0.02
        radius = 0.046 * (1.0 - 0.22 * s)
    else:
        # Midrib running along underside of leaf blade
        s = (t - 0.28) / 0.72
        leaf_p = get_leaf_point(0.0, s)
        x = 0.0
        y = leaf_p.y
        z = leaf_p.z - 0.022 * (1.0 - s ** 0.8)
        radius = 0.036 * ((1.0 - s) ** 0.75) + 0.006

    ring = []
    for c in range(N_circle):
        angle = (c / N_circle) * 2.0 * math.pi
        rx = x + radius * math.cos(angle)
        ry = y
        rz = z + radius * math.sin(angle)
        ring.append(bm_stem.verts.new((rx, ry, rz)))
    stem_rings.append(ring)

for k in range(N_stem_steps):
    r1 = stem_rings[k]
    r2 = stem_rings[k + 1]
    for c in range(N_circle):
        c_next = (c + 1) % N_circle
        bm_stem.faces.new((r1[c], r1[c_next], r2[c_next], r2[c]))

bmesh.ops.recalc_face_normals(bm_stem, faces=bm_stem.faces)
bm_stem.to_mesh(mesh_stem)
bm_stem.free()

# --- Join Blade and Stem into One Object ---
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

# --- Add Modifiers ---
# Solidify for realistic leaf thickness
mod_solid = leaf_obj.modifiers.new(name="Solidify", type='SOLIDIFY')
mod_solid.thickness = 0.010
mod_solid.offset = -0.2

# Subdivision Surface for organic smoothness
mod_subsurf = leaf_obj.modifiers.new(name="Subdivision", type='SUBSURF')
mod_subsurf.levels = 2
mod_subsurf.render_levels = 2

# --- Position Leaf for Elevated Viewing ---
# Slightly tilt leaf so top surface, midrib crease, lobes, and tip are beautifully displayed
leaf_obj.rotation_euler = (math.radians(24), math.radians(-8), math.radians(12))
leaf_obj.location = (0.0, 0.4, 0.1)

# --- Create Material (Pale Soft Green with Procedural Vein Lines) ---
mat = bpy.data.materials.new(name="PaleSoftGreenLeafMat")
mat.use_nodes = True
nodes = mat.node_tree.nodes
links = mat.node_tree.links

nodes.clear()

# Material Output
node_output = nodes.new(type="ShaderNodeOutputMaterial")
node_output.location = (400, 0)

# Principled BSDF
node_bsdf = nodes.new(type="ShaderNodeBsdfPrincipled")
node_bsdf.location = (100, 0)
links.new(node_bsdf.outputs["BSDF"], node_output.inputs["Surface"])

# Texture Coordinates & Mapping
node_coord = nodes.new(type="ShaderNodeTexCoord")
node_coord.location = (-800, 0)

node_map = nodes.new(type="ShaderNodeMapping")
node_map.location = (-600, 0)
node_map.inputs["Scale"].default_value = (1.2, 1.0, 1.0)
links.new(node_coord.outputs["Object"], node_map.inputs["Vector"])

# Procedural Wave Texture for Faint Vein Lines
node_wave = nodes.new(type="ShaderNodeTexWave")
node_wave.location = (-380, 140)
node_wave.wave_type = "RINGS"
node_wave.rings_direction = "Y"
node_wave.inputs["Scale"].default_value = 5.2
node_wave.inputs["Distortion"].default_value = 3.5
node_wave.inputs["Detail"].default_value = 3.5
node_wave.inputs["Detail Scale"].default_value = 2.0
links.new(node_map.outputs["Vector"], node_wave.inputs["Vector"])

# ColorRamp for Pale Soft Green Palette
node_ramp = nodes.new(type="ShaderNodeValToRGB")
node_ramp.location = (-140, 140)
# Base soft pale green
node_ramp.color_ramp.elements[0].position = 0.25
node_ramp.color_ramp.elements[0].color = (0.47, 0.68, 0.37, 1.0)
# Faint paler green-yellow for vein highlights
node_ramp.color_ramp.elements[1].position = 0.75
node_ramp.color_ramp.elements[1].color = (0.58, 0.77, 0.48, 1.0)
links.new(node_wave.outputs["Color"], node_ramp.inputs["Fac"])

# Fine Noise Texture for Subtle Leaf Surface Micro-Texture
node_noise = nodes.new(type="ShaderNodeTexNoise")
node_noise.location = (-380, -160)
node_noise.inputs["Scale"].default_value = 35.0
node_noise.inputs["Detail"].default_value = 4.0
node_noise.inputs["Roughness"].default_value = 0.55
links.new(node_map.outputs["Vector"], node_noise.inputs["Vector"])

# Bump Node
node_bump = nodes.new(type="ShaderNodeBump")
node_bump.location = (-140, -160)
node_bump.inputs["Strength"].default_value = 0.04
links.new(node_noise.outputs["Fac"], node_bump.inputs["Height"])

# Set BSDF Inputs Safely (Compatible with Blender 5.0 / 4.x API)
if "Base Color" in node_bsdf.inputs:
    links.new(node_ramp.outputs["Color"], node_bsdf.inputs["Base Color"])

if "Roughness" in node_bsdf.inputs:
    node_bsdf.inputs["Roughness"].default_value = 0.34

if "Subsurface Weight" in node_bsdf.inputs:
    node_bsdf.inputs["Subsurface Weight"].default_value = 0.22
elif "Subsurface" in node_bsdf.inputs:
    node_bsdf.inputs["Subsurface"].default_value = 0.22

if "Subsurface Radius" in node_bsdf.inputs:
    node_bsdf.inputs["Subsurface Radius"].default_value = (0.45, 0.70, 0.25)

if "Normal" in node_bsdf.inputs:
    links.new(node_bump.outputs["Normal"], node_bsdf.inputs["Normal"])

# Assign material to object
leaf_obj.data.materials.append(mat)