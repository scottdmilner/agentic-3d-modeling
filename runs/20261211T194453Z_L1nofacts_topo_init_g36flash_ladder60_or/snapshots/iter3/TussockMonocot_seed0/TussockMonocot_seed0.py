import math
import random
import bmesh
import bpy
from mathutils import Vector

# Clear existing objects from the scene
if bpy.context.object and bpy.context.object.mode != "OBJECT":
    bpy.ops.object.mode_set(mode="OBJECT")

for obj in list(bpy.data.objects):
    bpy.data.objects.remove(obj, do_unlink=True)

for mesh in list(bpy.data.meshes):
    bpy.data.meshes.remove(mesh, do_unlink=True)

for mat in list(bpy.data.materials):
    bpy.data.materials.remove(mat, do_unlink=True)

# Set seed for reproducible organic variation
random.seed(42)

# Create mesh and object for the tussock grass clump
mesh = bpy.data.meshes.new("TussockGrassMesh")
obj = bpy.data.objects.new("TussockGrassClump", mesh)
bpy.context.collection.objects.link(obj)

bm = bmesh.new()

# Create a central root mound at the base to fill the inner core using quad-sphere topology
bmesh.ops.create_cube(bm, size=0.28)
for _ in range(2):
    edges = [e for e in bm.edges]
    bmesh.ops.subdivide_edges(bm, edges=edges, cuts=1, use_grid_fill=True)

for v in bm.verts:
    if v.co.length > 0:
        v.co = v.co.normalized() * 0.14
    # Squish vertically and place at origin
    v.co.x *= 1.1
    v.co.y *= 1.1
    v.co.z = max(0.0, v.co.z * 0.4 + 0.04)

# Parameters for grass blades generation
TOTAL_BLADES = 1500

for i in range(TOTAL_BLADES):
    # Radial placement from central base core
    r_ratio = random.random() ** 0.65  # Slight bias towards outer edge density
    r_spawn = r_ratio * 0.13  # Base radius (0 to ~13cm)
    phi = random.uniform(0, 2 * math.pi)

    x_base = r_spawn * math.cos(phi)
    y_base = r_spawn * math.sin(phi)
    z_base = random.uniform(0.005, 0.04)

    # Tilt angle based on radial distance: inner blades are vertical, outer blades tilt outwards
    tilt_min = math.radians(8 + r_ratio * 45)
    tilt_max = math.radians(25 + r_ratio * 55)
    tilt = random.uniform(tilt_min, tilt_max)

    # Length variation: inner blades taller, outer blades slightly shorter
    blade_len = random.uniform(0.45, 0.70) * (1.0 - 0.22 * r_ratio)
    w_base = random.uniform(0.006, 0.013)

    # Droop (gravity effect bending blades downward/outward)
    droop_factor = random.uniform(0.25, 0.65) * (0.3 + 0.7 * math.sin(tilt))

    # Natural curl / twist along blade
    curl_freq = random.uniform(1.2, 2.8)
    curl_amp = random.uniform(-0.025, 0.025)
    curl_phase = random.uniform(0, 2 * math.pi)

    # Curve point calculations along the length
    num_segments = 6
    curve_pts = []

    dir_vec = Vector((
        math.sin(tilt) * math.cos(phi),
        math.sin(tilt) * math.sin(phi),
        math.cos(tilt),
    ))
    rad_vec = Vector((math.cos(phi), math.sin(phi), 0))
    side_vec = Vector((-math.sin(phi), math.cos(phi), 0))

    p0 = Vector((x_base, y_base, z_base))

    for seg in range(num_segments + 1):
        t = seg / num_segments
        # Linear progression along outward tilt direction
        pos = p0 + dir_vec * (blade_len * t)
        # Gravitational droop
        pos.z -= droop_factor * blade_len * (t**2) * 0.55
        pos += rad_vec * (droop_factor * blade_len * (t**2) * 0.25)
        # Lateral curl
        pos += (
            side_vec * math.sin(t * math.pi * curl_freq + curl_phase) * curl_amp * t
        )
        curve_pts.append(pos)

    # Construct 3D V-shaped ribbon geometry using pure Quad topology
    prev_verts = []

    for seg in range(num_segments + 1):
        t = seg / num_segments
        p = curve_pts[seg]

        if seg < num_segments:
            p_next = curve_pts[seg + 1]
        else:
            p_next = p + (p - curve_pts[seg - 1])

        tangent = (p_next - p).normalized()
        if tangent.length < 1e-5:
            tangent = Vector((0, 0, 1))

        b_vec = tangent.cross(Vector((0, 0, 1)))
        if b_vec.length < 1e-4:
            b_vec = side_vec
        else:
            b_vec.normalize()

        n_vec = b_vec.cross(tangent).normalized()

        # Taper width and depth fold toward tip while retaining quad structure
        w = max(0.0001, w_base * (1.0 - (t**1.15)))
        fold = w * 0.35 * (1.0 - t)

        v_left = bm.verts.new(p - b_vec * (w * 0.5) + n_vec * fold)
        v_center = bm.verts.new(p - n_vec * fold)
        v_right = bm.verts.new(p + b_vec * (w * 0.5) + n_vec * fold)

        curr_verts = [v_left, v_center, v_right]

        if prev_verts:
            bm.faces.new(
                (prev_verts[0], prev_verts[1], curr_verts[1], curr_verts[0])
            )
            bm.faces.new(
                (prev_verts[1], prev_verts[2], curr_verts[2], curr_verts[1])
            )

        prev_verts = curr_verts

# Set smooth shading for all faces
for f in bm.faces:
    f.smooth = True

bm.to_mesh(mesh)
bm.free()

# Create vibrant green material with height-based gradient shading
mat = bpy.data.materials.new(name="VibrantTussockGrassMat")
mat.use_nodes = True
nodes = mat.node_tree.nodes
links = mat.node_tree.links

nodes.clear()

output_node = nodes.new(type="ShaderNodeOutputMaterial")
output_node.location = (500, 0)

bsdf_node = nodes.new(type="ShaderNodeBsdfPrincipled")
bsdf_node.location = (200, 0)

# Set shader parameters
if "Subsurface Weight" in bsdf_node.inputs:
    bsdf_node.inputs["Subsurface Weight"].default_value = 0.25
elif "Subsurface" in bsdf_node.inputs:
    bsdf_node.inputs["Subsurface"].default_value = 0.25

if "Roughness" in bsdf_node.inputs:
    bsdf_node.inputs["Roughness"].default_value = 0.35

# Color ramp for organic gradient (dark soil root -> deep green -> vibrant green -> bright tip)
ramp_node = nodes.new(type="ShaderNodeValToRGB")
ramp_node.location = (-150, 0)
ramp = ramp_node.color_ramp
ramp.interpolation = "LINEAR"

ramp.elements[0].position = 0.0
ramp.elements[0].color = (0.07, 0.11, 0.03, 1.0)  # Organic root base

elem1 = ramp.elements.new(0.15)
elem1.color = (0.05, 0.34, 0.04, 1.0)  # Rich deep green

elem2 = ramp.elements.new(0.60)
elem2.color = (0.14, 0.62, 0.06, 1.0)  # Vibrant leaf green

ramp.elements[-1].position = 1.0
ramp.elements[-1].color = (0.38, 0.74, 0.10, 1.0)  # Bright sunny tip

map_range_node = nodes.new(type="ShaderNodeMapRange")
map_range_node.location = (-380, 0)
map_range_node.inputs["From Min"].default_value = 0.01
map_range_node.inputs["From Max"].default_value = 0.52
map_range_node.inputs["To Min"].default_value = 0.0
map_range_node.inputs["To Max"].default_value = 1.0

sep_xyz_node = nodes.new(type="ShaderNodeSeparateXYZ")
sep_xyz_node.location = (-560, 0)

tex_coord_node = nodes.new(type="ShaderNodeTexCoord")
tex_coord_node.location = (-750, 0)

# Connect node tree
links.new(tex_coord_node.outputs["Object"], sep_xyz_node.inputs["Vector"])
links.new(sep_xyz_node.outputs["Z"], map_range_node.inputs["Value"])
links.new(map_range_node.outputs["Result"], ramp_node.inputs["Factor"])
links.new(ramp_node.outputs["Color"], bsdf_node.inputs["Base Color"])
links.new(bsdf_node.outputs["BSDF"], output_node.inputs["Surface"])

# Assign material to object
obj.data.materials.append(mat)
