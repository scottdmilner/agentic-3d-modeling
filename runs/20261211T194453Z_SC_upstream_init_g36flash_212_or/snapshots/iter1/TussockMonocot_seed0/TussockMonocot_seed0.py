import math
import random
import bmesh
import bpy
from mathutils import Vector

# Clear existing scene
if bpy.context.object and bpy.context.object.mode != "OBJECT":
    bpy.ops.object.mode_set(mode="OBJECT")

for obj in list(bpy.data.objects):
    bpy.data.objects.remove(obj, do_unlink=True)

for mesh in list(bpy.data.meshes):
    bpy.data.meshes.remove(mesh, do_unlink=True)

for mat in list(bpy.data.materials):
    bpy.data.materials.remove(mat, do_unlink=True)

random.seed(42)

# Create mesh and object
mesh = bpy.data.meshes.new("TussockGrassMesh")
obj = bpy.data.objects.new("TussockGrassClump", mesh)
bpy.context.collection.objects.link(obj)

bm = bmesh.new()

# Root mound base fill
core_sphere = bmesh.ops.create_uvsphere(bm, u_segments=16, v_segments=12, radius=0.18)
for v in core_sphere["verts"]:
    v.co.x *= 1.2
    v.co.y *= 1.2
    v.co.z = max(0.0, v.co.z * 0.45 + 0.05)

TOTAL_BLADES = 950

for i in range(TOTAL_BLADES):
    r_ratio = random.random() ** 0.5
    r_spawn = r_ratio * 0.16
    phi = random.uniform(0, 2 * math.pi)

    x_base = r_spawn * math.cos(phi)
    y_base = r_spawn * math.sin(phi)
    z_base = random.uniform(0.01, 0.05)

    # Outer blades tilt more horizontally, inner blades stand vertical
    tilt = math.radians(10 + r_ratio * 65 + random.uniform(-5, 5))
    blade_len = random.uniform(0.42, 0.65) * (1.0 - 0.18 * r_ratio)
    w_base = random.uniform(0.018, 0.032) * (1.0 - 0.3 * r_ratio)

    droop_factor = random.uniform(0.2, 0.5) * math.sin(tilt)
    curl_freq = random.uniform(1.0, 2.0)
    curl_amp = random.uniform(-0.02, 0.02)
    curl_phase = random.uniform(0, 2 * math.pi)

    num_segments = 6
    curve_pts = []

    dir_vec = Vector((math.sin(tilt) * math.cos(phi), math.sin(tilt) * math.sin(phi), math.cos(tilt)))
    rad_vec = Vector((math.cos(phi), math.sin(phi), 0))
    side_vec = Vector((-math.sin(phi), math.cos(phi), 0))

    p0 = Vector((x_base, y_base, z_base))

    for seg in range(num_segments + 1):
        t = seg / num_segments
        pos = p0 + dir_vec * (blade_len * t)
        # Droop curve
        pos.z -= droop_factor * blade_len * (t**2) * 0.45
        pos += rad_vec * (droop_factor * blade_len * (t**2) * 0.2)
        pos += side_vec * math.sin(t * math.pi * curl_freq + curl_phase) * curl_amp * t
        
        # Ensure blades don't clip through ground
        if pos.z < 0.005:
            pos.z = 0.005
            
        curve_pts.append(pos)

    # Build tapered V-shaped ribbon blade mesh
    prev_verts = []

    for seg in range(num_segments + 1):
        t = seg / num_segments
        p = curve_pts[seg]

        if seg == num_segments:
            v_tip = bm.verts.new(p)
            if prev_verts:
                bm.faces.new((prev_verts[0], prev_verts[1], v_tip))
                bm.faces.new((prev_verts[1], prev_verts[2], v_tip))
        else:
            p_next = curve_pts[seg + 1]
            tangent = (p_next - p).normalized()
            if tangent.length < 1e-5:
                tangent = Vector((0, 0, 1))

            b_vec = tangent.cross(Vector((0, 0, 1)))
            if b_vec.length < 1e-4:
                b_vec = side_vec
            else:
                b_vec.normalize()

            n_vec = b_vec.cross(tangent).normalized()

            w = w_base * ((1.0 - t) ** 0.85)
            fold = w * 0.4 * (1.0 - t)

            v_left = bm.verts.new(p - b_vec * (w * 0.5) + n_vec * fold)
            v_center = bm.verts.new(p - n_vec * fold)
            v_right = bm.verts.new(p + b_vec * (w * 0.5) + n_vec * fold)

            curr_verts = [v_left, v_center, v_right]

            if prev_verts:
                bm.faces.new((prev_verts[0], prev_verts[1], curr_verts[1], curr_verts[0]))
                bm.faces.new((prev_verts[1], prev_verts[2], curr_verts[2], curr_verts[1]))

            prev_verts = curr_verts

for f in bm.faces:
    f.smooth = True

bm.to_mesh(mesh)
bm.free()

# Create vibrant green material
mat = bpy.data.materials.new(name="VibrantTussockGrassMat")
mat.use_nodes = True
nodes = mat.node_tree.nodes
links = mat.node_tree.links
nodes.clear()

output_node = nodes.new(type="ShaderNodeOutputMaterial")
output_node.location = (400, 0)

bsdf_node = nodes.new(type="ShaderNodeBsdfPrincipled")
bsdf_node.location = (150, 0)

if "Subsurface Weight" in bsdf_node.inputs:
    bsdf_node.inputs["Subsurface Weight"].default_value = 0.1
elif "Subsurface" in bsdf_node.inputs:
    bsdf_node.inputs["Subsurface"].default_value = 0.1

if "Roughness" in bsdf_node.inputs:
    bsdf_node.inputs["Roughness"].default_value = 0.45

# Gradient setup: deep dark base -> rich emerald -> vibrant lime green -> warm sunlit tip
ramp_node = nodes.new(type="ShaderNodeValToRGB")
ramp_node.location = (-150, 0)
ramp = ramp_node.color_ramp
ramp.interpolation = "LINEAR"

ramp.elements[0].position = 0.0
ramp.elements[0].color = (0.02, 0.08, 0.01, 1.0) # Dark base

elem1 = ramp.elements.new(0.20)
elem1.color = (0.04, 0.28, 0.03, 1.0) # Deep foliage green

elem2 = ramp.elements.new(0.65)
elem2.color = (0.12, 0.52, 0.05, 1.0) # Vibrant grass green

ramp.elements[-1].position = 1.0
ramp.elements[-1].color = (0.32, 0.65, 0.08, 1.0) # Warm green tip

map_range_node = nodes.new(type="ShaderNodeMapRange")
map_range_node.location = (-380, 0)
map_range_node.inputs["From Min"].default_value = 0.02
map_range_node.inputs["From Max"].default_value = 0.55
map_range_node.inputs["To Min"].default_value = 0.0
map_range_node.inputs["To Max"].default_value = 1.0

sep_xyz_node = nodes.new(type="ShaderNodeSeparateXYZ")
sep_xyz_node.location = (-560, 0)

tex_coord_node = nodes.new(type="ShaderNodeTexCoord")
tex_coord_node.location = (-750, 0)

links.new(tex_coord_node.outputs["Object"], sep_xyz_node.inputs["Vector"])
links.new(sep_xyz_node.outputs["Z"], map_range_node.inputs["Value"])
links.new(map_range_node.outputs["Result"], ramp_node.inputs["Factor"])
links.new(ramp_node.outputs["Color"], bsdf_node.inputs["Base Color"])
links.new(bsdf_node.outputs["BSDF"], output_node.inputs["Surface"])

obj.data.materials.append(mat)