import math
import bmesh
import bpy
from mathutils import Vector

# Clear existing scene
bpy.ops.wm.read_factory_settings(use_empty=True)

def get_leaf_point(u_side, v, L=2.3, W=1.35, H_max=0.50):
    """
    Calculates 3D position (X, Y, Z) for a broad heart-shaped (cordate) leaf surface.
    u_side: normalized width position in [-1, 1] (0 is central midrib)
    v: normalized length position in [0, 1] (0 is basal notch, 1 is leaf apex tip)
    """
    u = abs(u_side)
    side = 1.0 if u_side >= 0 else -1.0

    # Midrib position along Y (from 0 at basal notch to -L at apex tip)
    Y_mid = -v * L

    # Lobe height profile at top base (v < 0.45) extending into positive Y
    if v < 0.45:
        lobe_fac = math.sin(math.pi * (v / 0.45)) * ((1.0 - v / 0.45) ** 0.4)
        Y_lobe = H_max * lobe_fac
    else:
        Y_lobe = 0.0

    Y_b = Y_mid + Y_lobe

    # Boundary width profile X_b(v):
    # Rises quickly from notch, peaks near v=0.32, tapers to a sharp pointed apex at v=1.0
    p_rise = 0.52
    p_fall = 1.10
    v_peak = p_rise / (p_rise + p_fall)
    max_fac = (v_peak ** p_rise) * ((1.0 - v_peak) ** p_fall)
    
    if v <= 0.0 or v >= 1.0:
        x_fac = 0.0
    else:
        x_fac = ((v ** p_rise) * ((1.0 - v) ** p_fall)) / max_fac

    X_b = W * x_fac

    # Interpolate interior X and Y positions
    x = side * u * X_b
    y = (1.0 - u) * Y_mid + u * Y_b

    # 3D Leaf Surface Sculpting (Z-displacement)
    # Fade lateral variations to zero at boundaries so tip and notch collapse cleanly
    fade_ends = math.sin(math.pi * v) ** 0.5 if 0.0 < v < 1.0 else 0.0

    # 1. Transverse V-shape fold (leaf edges lift upward from midrib)
    z_v_shape = 0.26 * (u ** 0.85) * fade_ends

    # 2. Longitudinal arch (camber along leaf length)
    z_arch = 0.14 * math.sin(math.pi * v) - 0.04 * v

    # 3. Lobe smooth rounded contour roll at top base
    z_lobe = 0.06 * math.sin(math.pi * min(v / 0.4, 1.0)) * (u ** 2) if v < 0.4 else 0.0

    # 4. Central midrib crease
    z_crease = -0.035 * math.exp(-((u / 0.05) ** 2)) * fade_ends

    # 5. Secondary veins relief (procedural raised ridges branching off midrib)
    z_veins = 0.0
    if 0.08 <= v <= 0.90 and u > 0.05:
        vein_origins = [0.12, 0.25, 0.38, 0.52, 0.66, 0.78, 0.86]
        for v_org in vein_origins:
            v_vein = v_org + 0.16 * (u ** 1.1)
            dist_v = abs(v - v_vein)
            width_v = 0.018 + 0.012 * u
            if dist_v < width_v * 2.5:
                ridge = math.exp(-((dist_v / width_v) ** 2))
                attenuation = math.sin(math.pi * u) * (1.0 - 0.4 * v) * (v_org + 0.1)
                z_veins += 0.022 * ridge * attenuation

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

# Merge coincident vertices at basal notch & apex tip for clean sharp manifold geometry
bmesh.ops.remove_doubles(bm_blade, verts=bm_blade.verts, dist=0.002)
bmesh.ops.recalc_face_normals(bm_blade, faces=bm_blade.faces)

bm_blade.to_mesh(mesh_blade)
bm_blade.free()

# Solidify the leaf blade FIRST so it becomes a solid sheet without affecting the petiole
mod_solid = obj_blade.modifiers.new(name="Solidify", type='SOLIDIFY')
mod_solid.thickness = 0.010
mod_solid.offset = -0.2

bpy.ops.object.select_all(action="DESELECT")
obj_blade.select_set(True)
bpy.context.view_layer.objects.active = obj_blade
bpy.ops.object.modifier_apply(modifier="Solidify")


# --- Generate Continuous Petiole (Stem) Mesh ---
def get_petiole_point_and_tangent(t):
    """
    Cubic Bezier path for the single continuous petiole stem:
    Extends from behind the leaf base, enters smoothly through the cleft between
    the two lobes, and tapers along the underside midrib.
    """
    py0, pz0 = 0.55, -0.30
    py1, pz1 = 0.25, -0.10
    py2, pz2 = 0.00, -0.035
    py3, pz3 = -0.45, 0.10

    u = 1.0 - t
    y = (u ** 3) * py0 + 3 * (u ** 2) * t * py1 + 3 * u * (t ** 2) * py2 + (t ** 3) * py3
    z = (u ** 3) * pz0 + 3 * (u ** 2) * t * pz1 + 3 * u * (t ** 2) * pz2 + (t ** 3) * pz3

    dy = 3 * (u ** 2) * (py1 - py0) + 6 * u * t * (py2 - py1) + 3 * (t ** 2) * (py3 - py2)
    dz = 3 * (u ** 2) * (pz1 - pz0) + 6 * u * t * (pz2 - pz1) + 3 * (t ** 2) * (pz3 - pz2)

    length = math.hypot(dy, dz)
    if length < 1e-6:
        ty, tz = -1.0, 0.0
    else:
        ty, tz = dy / length, dz / length

    return Vector((0.0, y, z)), ty, tz


mesh_stem = bpy.data.meshes.new("PetioleMesh")
obj_stem = bpy.data.objects.new("Petiole", mesh_stem)
bpy.context.collection.objects.link(obj_stem)

bm_stem = bmesh.new()

N_stem_steps = 50
N_circle = 14

stem_rings = []
for k in range(N_stem_steps + 1):
    t_stem = k / N_stem_steps
    center, ty, tz = get_petiole_point_and_tangent(t_stem)

    # Smoothly taper radius from stem base to midrib end
    radius = 0.040 * (1.0 - 0.60 * (t_stem ** 0.75))

    ring = []
    for c in range(N_circle):
        angle = (c / N_circle) * 2.0 * math.pi
        rx = radius * math.cos(angle)
        ry = center.y + radius * math.sin(angle) * tz
        rz = center.z - radius * math.sin(angle) * ty
        ring.append(bm_stem.verts.new((rx, ry, rz)))
    stem_rings.append(ring)

# Connect rings into quad tube
for k in range(N_stem_steps):
    r1 = stem_rings[k]
    r2 = stem_rings[k + 1]
    for c in range(N_circle):
        c_next = (c + 1) % N_circle
        bm_stem.faces.new((r1[c], r1[c_next], r2[c_next], r2[c]))

# Cap both ends of petiole
bm_stem.faces.new(list(reversed(stem_rings[0])))
bm_stem.faces.new(stem_rings[-1])

bmesh.ops.recalc_face_normals(bm_stem, faces=bm_stem.faces)
bm_stem.to_mesh(mesh_stem)
bm_stem.free()


# --- Join Blade and Petiole into One Object ---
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

# Subdivision Surface for organic smoothness
mod_subsurf = leaf_obj.modifiers.new(name="Subdivision", type='SUBSURF')
mod_subsurf.levels = 2
mod_subsurf.render_levels = 2

# --- Position Leaf for Elevated Viewing ---
leaf_obj.rotation_euler = (math.radians(28), math.radians(-6), math.radians(10))
leaf_obj.location = (0.0, 0.3, 0.0)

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

# Fine Noise Texture for Subtle Surface Micro-Texture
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
