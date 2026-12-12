import math
import bmesh
import bpy
from mathutils import Vector

# Clear existing scene
bpy.ops.wm.read_factory_settings(use_empty=True)

def get_leaf_point(u_side, v):
    """
    Calculates 3D position (X, Y, Z) for a broad heart-shaped (cordate) leaf surface.
    u_side: normalized width position in [-1, 1] (0 is central midrib)
    v: normalized length position in [0, 1] (0 is basal notch, 1 is leaf tip)
    """
    u = abs(u_side)
    side = 1.0 if u_side >= 0 else -1.0

    L = 2.1        # Length of leaf blade from notch to tip
    W_max = 1.42   # Maximum half-width (total width ~ 2.84, broad silhouette)
    H_lobe = 0.42  # Height of basal lobes extending above the notch

    # Midrib Y position (runs from notch y=0 at v=0 down to tip y=-L at v=1)
    Y_mid = -v * L

    # Outer silhouette boundary coordinates (X_edge, Y_edge) as a function of v
    # X_edge starts at 0 (notch at v=0), reaches max width around v=0.25, tapers to 0 (tip at v=1)
    X_edge = W_max * (math.sin(math.pi * (v ** 0.45)) ** 0.85) * ((1.0 - v) ** 0.25)

    # Y_edge curves upward for v < 0.35 to form the rounded top lobes above the notch
    if v < 0.35:
        lobe_lift = H_lobe * (math.sin(math.pi * (v / 0.35)) ** 1.1)
    else:
        lobe_lift = 0.0
    Y_edge = -v * L + lobe_lift

    # Interpolate interior surface (X, Y) between midrib (u=0) and edge (u=1)
    x = side * u * X_edge
    y = (1.0 - u) * Y_mid + u * Y_edge

    # 3D Z Sculpting (gentle, in-plane surface cupping and midrib detailing)
    # 1. Gentle transverse dish curve across width
    z_v_shape = 0.065 * (u ** 1.35) * (1.0 - 0.2 * v)

    # 2. Gentle longitudinal camber curve along length
    z_arch = 0.07 * math.sin(math.pi * v) - 0.03 * v

    # 3. Soft in-plane lobe contouring (gentle downward roll at lobe edges)
    z_lobe = -0.02 * (1.0 - v / 0.3) * (u ** 2) if v < 0.3 else 0.0

    # 4. Central midrib crease along upper surface
    z_crease = -0.025 * math.exp(-((u / 0.05) ** 2))

    # 5. Subtle raised secondary vein ridges
    z_veins = 0.0
    if 0.12 < v < 0.88 and u > 0.04:
        vein_origins = [0.20, 0.34, 0.48, 0.62, 0.76]
        for v_org in vein_origins:
            v_vein = v_org + 0.14 * (u ** 1.2)
            dist_v = abs(v - v_vein)
            width_v = 0.025
            if dist_v < width_v * 2.2:
                ridge = math.exp(-((dist_v / width_v) ** 2))
                attenuation = math.sin(math.pi * u) * (1.0 - 0.7 * v)
                z_veins += 0.014 * ridge * attenuation

    z = z_v_shape + z_arch + z_lobe + z_crease + z_veins

    return Vector((x, y, z))

# --- Generate Leaf Blade Mesh ---
mesh_blade = bpy.data.meshes.new("HeartLeafBladeMesh")
obj_blade = bpy.data.objects.new("HeartLeafBlade", mesh_blade)
bpy.context.collection.objects.link(obj_blade)

bm_blade = bmesh.new()

NU = 56  # Grid divisions across leaf width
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

N_stem_steps = 50
N_circle = 12

stem_rings = []
for k in range(N_stem_steps + 1):
    t = k / N_stem_steps

    if t < 0.28:
        # Petiole section extending behind basal notch
        s = t / 0.28
        x = 0.0
        y = 0.75 * (1.0 - s)
        z = -0.25 * ((1.0 - s) ** 1.3) - 0.015
        radius = 0.042 * (1.0 - 0.18 * s)
    else:
        # Midrib running along underside of leaf blade
        v_stem = (t - 0.28) / 0.72
        leaf_p = get_leaf_point(0.0, v_stem)
        x = 0.0
        y = leaf_p.y
        z = leaf_p.z - 0.018 * ((1.0 - v_stem) ** 0.6)
        radius = 0.034 * ((1.0 - v_stem) ** 0.75) + 0.005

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
mod_solid.thickness = 0.008
mod_solid.offset = -0.2

# Subdivision Surface for organic smoothness
mod_subsurf = leaf_obj.modifiers.new(name="Subdivision", type='SUBSURF')
mod_subsurf.levels = 2
mod_subsurf.render_levels = 2

# --- Position Leaf for Elevated Viewing ---
leaf_obj.rotation_euler = (math.radians(28), math.radians(-6), math.radians(10))
leaf_obj.location = (0.0, 0.3, 0.0)

# --- Material Setup (Pale Soft Green with Procedural Vein Lines) ---
mat = bpy.data.materials.new(name="PaleSoftGreenLeafMat")
mat.use_nodes = True
nodes = mat.node_tree.nodes
links = mat.node_tree.links

nodes.clear()

node_output = nodes.new(type="ShaderNodeOutputMaterial")
node_output.location = (400, 0)

node_bsdf = nodes.new(type="ShaderNodeBsdfPrincipled")
node_bsdf.location = (100, 0)
links.new(node_bsdf.outputs["BSDF"], node_output.inputs["Surface"])

node_coord = nodes.new(type="ShaderNodeTexCoord")
node_coord.location = (-800, 0)

node_map = nodes.new(type="ShaderNodeMapping")
node_map.location = (-600, 0)
node_map.inputs["Scale"].default_value = (1.2, 1.0, 1.0)
links.new(node_coord.outputs["Object"], node_map.inputs["Vector"])

node_wave = nodes.new(type="ShaderNodeTexWave")
node_wave.location = (-380, 140)
node_wave.wave_type = "RINGS"
node_wave.rings_direction = "Y"
node_wave.inputs["Scale"].default_value = 5.2
node_wave.inputs["Distortion"].default_value = 3.5
node_wave.inputs["Detail"].default_value = 3.5
node_wave.inputs["Detail Scale"].default_value = 2.0
links.new(node_map.outputs["Vector"], node_wave.inputs["Vector"])

node_ramp = nodes.new(type="ShaderNodeValToRGB")
node_ramp.location = (-140, 140)
node_ramp.color_ramp.elements[0].position = 0.25
node_ramp.color_ramp.elements[0].color = (0.47, 0.68, 0.37, 1.0)
node_ramp.color_ramp.elements[1].position = 0.75
node_ramp.color_ramp.elements[1].color = (0.58, 0.77, 0.48, 1.0)
links.new(node_wave.outputs["Color"], node_ramp.inputs["Fac"])

node_noise = nodes.new(type="ShaderNodeTexNoise")
node_noise.location = (-380, -160)
node_noise.inputs["Scale"].default_value = 35.0
node_noise.inputs["Detail"].default_value = 4.0
node_noise.inputs["Roughness"].default_value = 0.55
links.new(node_map.outputs["Vector"], node_noise.inputs["Vector"])

node_bump = nodes.new(type="ShaderNodeBump")
node_bump.location = (-140, -160)
node_bump.inputs["Strength"].default_value = 0.04
links.new(node_noise.outputs["Fac"], node_bump.inputs["Height"])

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

leaf_obj.data.materials.append(mat)
