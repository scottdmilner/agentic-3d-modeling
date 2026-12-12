import math
import bmesh
import bpy
import mathutils

# ---------------------------------------------------------
# Scene Initialization
# ---------------------------------------------------------
# Clear all existing mesh, light, camera, and material data
for obj in list(bpy.data.objects):
    bpy.data.objects.remove(obj, do_unlink=True)
for mesh in list(bpy.data.meshes):
    bpy.data.meshes.remove(mesh)
for mat in list(bpy.data.materials):
    bpy.data.materials.remove(mat)

# Reset 3D cursor position
bpy.context.scene.cursor.location = (0, 0, 0)

# ---------------------------------------------------------
# 1. Create Apple Geometry
# ---------------------------------------------------------
bm_apple = bmesh.new()

# Create initial UV sphere as base mesh
bmesh.ops.create_uvsphere(
    bm_apple, u_segments=64, v_segments=64, radius=1.0
)

# Deform vertices parametrically to create realistic apple silhouette
for v in bm_apple.verts:
    x, y, z = v.co.x, v.co.y, v.co.z
    r_cyl = math.sqrt(x * x + y * y)
    theta = math.atan2(y, x)
    z_norm = z  # Range [-1, 1]

    # Overall silhouette profile: wider upper shoulders around Z = 0.2~0.3
    profile = 1.0 + 0.18 * z_norm - 0.14 * (z_norm**2)

    # Top stem cavity: deep smooth indentation pulling Z downwards near center top
    top_mask = max(0.0, z_norm)
    top_indent = 0.52 * (top_mask**1.2) * math.exp(-((r_cyl / 0.42) ** 2))

    # Bottom cavity: indentation pulling Z upwards near center bottom
    bot_mask = max(0.0, -z_norm)
    bot_indent = 0.28 * (bot_mask**1.2) * math.exp(-((r_cyl / 0.38) ** 2))

    # 5-lobe crown ripples on the bottom base characteristic of apples
    lobe_5 = (
        0.038
        * math.cos(5.0 * theta)
        * math.exp(-((r_cyl - 0.32) ** 2) / 0.06)
        * (bot_mask**1.5)
    )

    # Subtle natural asymmetry
    asym = 0.012 * math.sin(3.0 * theta + 0.4) * (1.0 - abs(z_norm))

    # Compute deformed height
    new_z = z * 0.88 - top_indent + bot_indent

    # Compute deformed radius
    radial_scale = profile + lobe_5 + asym
    if z_norm > 0:
        radial_scale -= 0.18 * top_mask * math.exp(-((r_cyl / 0.35) ** 2))
    else:
        radial_scale -= 0.10 * bot_mask * math.exp(-((r_cyl / 0.35) ** 2))

    new_x = x * radial_scale
    new_y = y * radial_scale

    v.co = mathutils.Vector((new_x, new_y, new_z))

# Recalculate face normals
bmesh.ops.recalc_face_normals(bm_apple, faces=bm_apple.faces)

# Transfer to mesh object
apple_mesh = bpy.data.meshes.new("AppleMesh")
bm_apple.to_mesh(apple_mesh)
bm_apple.free()

apple_obj = bpy.data.objects.new("Apple", apple_mesh)
bpy.context.collection.objects.link(apple_obj)

# Align apple bottom slightly above the base disc
z_min = min(v.co.z for v in apple_mesh.vertices)
apple_obj.location = (0, 0, -z_min + 0.02)

# Apply Subdivision Surface modifier for smooth surface
subsurf_apple = apple_obj.modifiers.new(name="Subsurf", type="SUBSURF")
subsurf_apple.levels = 2
subsurf_apple.render_levels = 3

# Shade smooth
bpy.context.view_layer.objects.active = apple_obj
apple_obj.select_set(True)
bpy.ops.object.shade_smooth()

# ---------------------------------------------------------
# 2. Create Stem Geometry
# ---------------------------------------------------------
bm_stem = bmesh.new()

num_rings = 16
segments = 12

stem_points = []
for i in range(num_rings):
    t = i / (num_rings - 1)
    # Stem trajectory starting inside cavity and extending upwards with slight curve
    sz = 0.35 + t * 0.60
    sx = 0.035 * (t**1.4)
    sy = 0.015 * (t**1.2)
    # Slightly tapered profile with flared node at top
    s_rad = 0.026 - 0.008 * math.sin(t * math.pi) + 0.004 * (t**3)
    stem_points.append((sx, sy, sz, s_rad))

ring_verts = []
for idx, (sx, sy, sz, rad) in enumerate(stem_points):
    if idx < num_rings - 1:
        tangent = (
            mathutils.Vector(stem_points[idx + 1][:3])
            - mathutils.Vector((sx, sy, sz))
        ).normalized()
    else:
        tangent = (
            mathutils.Vector((sx, sy, sz))
            - mathutils.Vector(stem_points[idx - 1][:3])
        ).normalized()

    up = mathutils.Vector((0, 0, 1))
    if abs(tangent.dot(up)) > 0.9:
        up = mathutils.Vector((1, 0, 0))
    normal = tangent.cross(up).normalized()
    binormal = tangent.cross(normal).normalized()

    current_ring = []
    for s in range(segments):
        angle = 2.0 * math.pi * s / segments
        vx = sx + rad * (
            math.cos(angle) * normal.x + math.sin(angle) * binormal.x
        )
        vy = sy + rad * (
            math.cos(angle) * normal.y + math.sin(angle) * binormal.y
        )
        vz = sz + rad * (
            math.cos(angle) * normal.z + math.sin(angle) * binormal.z
        )
        v = bm_stem.verts.new((vx, vy, vz))
        current_ring.append(v)
    ring_verts.append(current_ring)

for i in range(num_rings - 1):
    r1 = ring_verts[i]
    r2 = ring_verts[i + 1]
    for s in range(segments):
        s_next = (s + 1) % segments
        bm_stem.faces.new([r1[s], r1[s_next], r2[s_next], r2[s]])

bm_stem.faces.new(ring_verts[-1][::-1])  # Top cap
bm_stem.faces.new(ring_verts[0])  # Bottom cap

bmesh.ops.recalc_face_normals(bm_stem, faces=bm_stem.faces)

stem_mesh = bpy.data.meshes.new("StemMesh")
bm_stem.to_mesh(stem_mesh)
bm_stem.free()

stem_obj = bpy.data.objects.new("Stem", stem_mesh)
bpy.context.collection.objects.link(stem_obj)
stem_obj.location.z = apple_obj.location.z

subsurf_stem = stem_obj.modifiers.new(name="Subsurf", type="SUBSURF")
subsurf_stem.levels = 1

bpy.context.view_layer.objects.active = stem_obj
stem_obj.select_set(True)
bpy.ops.object.shade_smooth()

# ---------------------------------------------------------
# 3. Create Base Disc Geometry
# ---------------------------------------------------------
bm_disc = bmesh.new()
bmesh.ops.create_cylinder(
    bm_disc, cap_ends=True, radius=0.82, depth=0.02, segments=64
)

disc_mesh = bpy.data.meshes.new("BaseDiscMesh")
bm_disc.to_mesh(disc_mesh)
bm_disc.free()

disc_obj = bpy.data.objects.new("BaseDisc", disc_mesh)
bpy.context.collection.objects.link(disc_obj)
disc_obj.location = (0, 0, 0.01)

bevel_disc = disc_obj.modifiers.new(name="Bevel", type="BEVEL")
bevel_disc.width = 0.005
bevel_disc.segments = 3

bpy.context.view_layer.objects.active = disc_obj
disc_obj.select_set(True)
bpy.ops.object.shade_smooth()

# Parent stem and base disc to apple object
stem_obj.parent = apple_obj
disc_obj.parent = apple_obj

# ---------------------------------------------------------
# 4. Materials Setup (Blender 5.0 Shader Nodes)
# ---------------------------------------------------------

# --- Apple Skin Material ---
mat_apple = bpy.data.materials.new(name="AppleSkin")
nodes_a = mat_apple.node_tree.nodes
links_a = mat_apple.node_tree.links
nodes_a.clear()

out_a = nodes_a.new(type="ShaderNodeOutputMaterial")
bsdf_a = nodes_a.new(type="ShaderNodeBsdfPrincipled")
bsdf_a.inputs["Roughness"].default_value = 0.25
if "Specular IOR Level" in bsdf_a.inputs:
    bsdf_a.inputs["Specular IOR Level"].default_value = 0.50

# Procedural Blush and Radiating Cream Streaks
texcoord_a = nodes_a.new(type="ShaderNodeTexCoord")
mapping_a = nodes_a.new(type="ShaderNodeMapping")
# Stretch Z scale to create vertical streaking effect
mapping_a.inputs["Scale"].default_value = (6.0, 6.0, 0.5)

noise_a = nodes_a.new(type="ShaderNodeTexNoise")
noise_a.inputs["Scale"].default_value = 14.0
noise_a.inputs["Detail"].default_value = 3.0
noise_a.inputs["Roughness"].default_value = 0.45

ramp_a = nodes_a.new(type="ShaderNodeValToRGB")
cramp = ramp_a.color_ramp

# Configure 4-stop blush palette (Warm peachy pink with subtle cream streaks)
cramp.elements[0].position = 0.0
cramp.elements[0].color = (0.88, 0.42, 0.38, 1.0)  # Deep stem dimple blush

cramp.elements[1].position = 0.35
cramp.elements[1].color = (0.93, 0.56, 0.48, 1.0)  # Warm soft peachy pink

cramp.elements.new(0.68)
cramp.elements[2].position = 0.68
cramp.elements[2].color = (0.95, 0.65, 0.55, 1.0)  # Subtle peach highlight

cramp.elements.new(1.0)
cramp.elements[3].position = 1.0
cramp.elements[3].color = (0.96, 0.86, 0.74, 1.0)  # Soft cream streak

# Link nodes
links_a.new(texcoord_a.outputs["Object"], mapping_a.inputs["Vector"])
links_a.new(mapping_a.outputs["Vector"], noise_a.inputs["Vector"])
links_a.new(noise_a.outputs[0], ramp_a.inputs["Fac"])
links_a.new(ramp_a.outputs["Color"], bsdf_a.inputs["Base Color"])
links_a.new(bsdf_a.outputs["BSDF"], out_a.inputs["Surface"])

apple_obj.data.materials.append(mat_apple)

# --- Stem Material ---
mat_stem = bpy.data.materials.new(name="StemMaterial")
nodes_s = mat_stem.node_tree.nodes
links_s = mat_stem.node_tree.links
nodes_s.clear()

out_s = nodes_s.new(type="ShaderNodeOutputMaterial")
bsdf_s = nodes_s.new(type="ShaderNodeBsdfPrincipled")
bsdf_s.inputs["Base Color"].default_value = (0.22, 0.13, 0.07, 1.0)  # Brown stem
bsdf_s.inputs["Roughness"].default_value = 0.75

links_s.new(bsdf_s.outputs["BSDF"], out_s.inputs["Surface"])
stem_obj.data.materials.append(mat_stem)

# --- Base Disc Material ---
mat_disc = bpy.data.materials.new(name="BaseDiscMaterial")
nodes_d = mat_disc.node_tree.nodes
links_d = mat_disc.node_tree.links
nodes_d.clear()

out_d = nodes_d.new(type="ShaderNodeOutputMaterial")
bsdf_d = nodes_d.new(type="ShaderNodeBsdfPrincipled")
bsdf_d.inputs["Base Color"].default_value = (0.02, 0.02, 0.02, 1.0)  # Matte black
bsdf_d.inputs["Roughness"].default_value = 0.60

links_d.new(bsdf_d.outputs["BSDF"], out_d.inputs["Surface"])
disc_obj.data.materials.append(mat_disc)

# Set main apple object as active
bpy.context.view_layer.objects.active = apple_obj
apple_obj.select_set(True)
