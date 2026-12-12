import math
import bmesh
import bpy
from mathutils import Vector

# Clear existing scene
bpy.ops.wm.read_factory_settings(use_empty=True)

def get_leaf_point(u_side, t, s=0.11):
    """
    Calculates 3D position (X, Y, Z) for a heart-shaped (cordate) leaf surface.
    u_side: normalized width position in [-1, 1] (0 is central midrib)
    t: parametric length angle in [0, pi] (0 is basal notch, pi is leaf tip)
    """
    t_clamped = max(0.0001, min(math.pi - 0.0001, t))

    u = abs(u_side)
    side = 1.0 if u_side >= 0 else -1.0

    # Smooth Cordate (Heart) Boundary Contour using parametric formulation
    sin_t = math.sin(t_clamped)
    cos_t = math.cos(t_clamped)

    X_b = s * 16.0 * (sin_t ** 3)
    Y_b = s * (13.0 * cos_t - 5.0 * math.cos(2 * t_clamped) - 2.0 * math.cos(3 * t_clamped) - math.cos(4 * t_clamped))

    Y_notch = s * 5.0
    Y_tip = s * (-17.0)

    k_t = t_clamped / math.pi
    Y_midrib = Y_notch + (Y_tip - Y_notch) * k_t

    # Interpolate interior X and Y positions
    x = side * u * X_b
    y = (1.0 - u) * Y_midrib + u * Y_b

    # 3D Leaf Surface Sculpting
    # 1. Flattened transverse upward sweep (gentle parabolic curve)
    z_sweep = 0.10 * (u ** 2.0) * (1.0 - 0.15 * k_t)

    # 2. Longitudinal arch (camber along leaf length)
    z_arch = 0.14 * math.sin(math.pi * (k_t ** 0.75)) - 0.07 * k_t

    # 3. Central midrib crease (subtle trough)
    z_crease = -0.02 * math.exp(-((u / 0.08) ** 2))

    # 4. Secondary veins relief (soft raised ridges branching off midrib)
    z_veins = 0.0
    if 0.1 < k_t < 0.88 and u > 0.05:
        vein_origins = [0.15, 0.28, 0.42, 0.56, 0.70, 0.82]
        for v_org in vein_origins:
            v_vein = v_org + 0.18 * (u ** 1.2)
            dist_v = abs(k_t - v_vein)
            width_v = 0.022 + 0.015 * u
            if dist_v < width_v * 2.2:
                ridge = math.exp(-((dist_v / width_v) ** 2))
                attenuation = math.sin(math.pi * u) * (1.0 - 0.35 * k_t) * (v_org + 0.2)
                z_veins += 0.018 * ridge * attenuation

    z = z_sweep + z_arch + z_crease + z_veins

    return Vector((x, y, z))

def get_stem_point_and_radius(progress):
    """
    Calculates 3D center position and radius for the petiole and underside midrib.
    Ensures seamless embedding into the underside of the leaf blade from notch to tip.
    progress: [0.0, 1.0] where 0.0 is base of petiole and 1.0 is leaf tip.
    """
    if progress < 0.3:
        # Petiole extending behind basal notch
        s_p = progress / 0.3
        x = 0.0
        y = 0.55 + 1.1 * (1.0 - s_p)
        z_notch = get_leaf_point(0.0, 0.0001).z
        z = z_notch - 0.32 * ((1.0 - s_p) ** 1.3)
        radius = 0.048 - 0.005 * s_p
    else:
        # Midrib running seamlessly along the underside of the leaf blade
        s_m = (progress - 0.3) / 0.7
        t_leaf = s_m * math.pi
        leaf_p = get_leaf_point(0.0, t_leaf)
        x = 0.0
        y = leaf_p.y
        # Position center slightly above the bottom surface to ensure deep embedding into blade mesh
        z = leaf_p.z + 0.006 * math.sin(math.pi * s_m)
        radius = 0.037 * ((1.0 - s_m) ** 0.75) + 0.006

    return Vector((x, y, z)), radius

# --- Generate Leaf Blade Mesh ---
mesh_blade = bpy.data.meshes.new("HeartLeafBladeMesh")
obj_blade = bpy.data.objects.new("HeartLeafBlade", mesh_blade)
bpy.context.collection.objects.link(obj_blade)

bm_blade = bmesh.new()

NU = 56  # Grid divisions across leaf width
NV = 72  # Grid divisions along leaf length

grid_verts = []
for j in range(NV + 1):
    t = (j / NV) * math.pi
    row = []
    for i in range(NU + 1):
        u_side = (i / NU) * 2.0 - 1.0
        pos = get_leaf_point(u_side, t)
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

# Clean up coincident vertices at basal notch & tip
bmesh.ops.remove_doubles(bm_blade, verts=bm_blade.verts, dist=0.002)
bmesh.ops.recalc_face_normals(bm_blade, faces=bm_blade.faces)

bm_blade.to_mesh(mesh_blade)
bm_blade.free()

# --- Generate Petiole & Midrib Stem Mesh ---
mesh_stem = bpy.data.meshes.new("PetioleMesh")
obj_stem = bpy.data.objects.new("Petiole", mesh_stem)
bpy.context.collection.objects.link(obj_stem)

bm_stem = bmesh.new()

N_stem_steps = 60
N_circle = 14

stem_rings = []
for k in range(N_stem_steps + 1):
    progress = k / N_stem_steps
    pos, radius = get_stem_point_and_radius(progress)

    # Calculate tangent vector along the curve for perpendicular ring orientation
    p_next, _ = get_stem_point_and_radius(min(1.0, progress + 0.002))
    p_prev, _ = get_stem_point_and_radius(max(0.0, progress - 0.002))
    tangent = (p_next - p_prev).normalized()

    normal = Vector((1.0, 0.0, 0.0))
    binormal = tangent.cross(normal).normalized()

    ring = []
    for c in range(N_circle):
        angle = (c / N_circle) * 2.0 * math.pi
        v_pos = pos + radius * (math.cos(angle) * normal + math.sin(angle) * binormal)
        ring.append(bm_stem.verts.new(v_pos))
    stem_rings.append(ring)

# Create quad faces along the stem tube
for k in range(N_stem_steps):
    r1 = stem_rings[k]
    r2 = stem_rings[k + 1]
    for c in range(N_circle):
        c_next = (c + 1) % N_circle
        bm_stem.faces.new((r1[c], r1[c_next], r2[c_next], r2[c]))

# Cap petiole base end
v_start_center = bm_stem.verts.new(get_stem_point_and_radius(0.0)[0])
for c in range(N_circle):
    c_next = (c + 1) % N_circle
    bm_stem.faces.new((v_start_center, stem_rings[0][c_next], stem_rings[0][c]))

# Cap tip end
v_end_center = bm_stem.verts.new(get_stem_point_and_radius(1.0)[0])
for c in range(N_circle):
    c_next = (c + 1) % N_circle
    bm_stem.faces.new((v_end_center, stem_rings[-1][c], stem_rings[-1][c_next]))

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
node_ramp.color_ramp.elements[0].position = 0.25
node_ramp.color_ramp.elements[0].color = (0.47, 0.68, 0.37, 1.0)
node_ramp.color_ramp.elements[1].position = 0.75
node_ramp.color_ramp.elements[1].color = (0.58, 0.77, 0.48, 1.0)
links.new(node_wave.outputs["Color"], node_ramp.inputs["Fac"])

# Fine Noise Texture for Surface Micro-Texture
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

leaf_obj.data.materials.append(mat)
