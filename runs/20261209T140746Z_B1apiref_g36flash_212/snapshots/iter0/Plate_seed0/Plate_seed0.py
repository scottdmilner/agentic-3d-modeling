import math
import bmesh
import bpy

# Clear default scene
bpy.ops.object.select_all(action="SELECT")
bpy.ops.object.delete(use_global=False)

for mesh in bpy.data.meshes:
    bpy.data.meshes.remove(mesh)

for mat in bpy.data.materials:
    bpy.data.materials.remove(mat)

bpy.context.scene.cursor.location = (0, 0, 0)

# 2D cross-section profile of the dinner plate (Radius r, Height z)
# Designed for ceramic dinner plate dimensions (~27.8cm diameter, ~2.15cm total height)
profile_pts = [
    # Top surface: Center point to inner well
    (0.0000, 0.0075),
    (0.0250, 0.0070),
    (0.0500, 0.0072),
    (0.0750, 0.0080),
    (0.0850, 0.0095),
    # Raised rim transition and wide border
    (0.0950, 0.0135),
    (0.1080, 0.0170),
    (0.1220, 0.0200),
    (0.1340, 0.0215),
    # Rounded outer lip
    (0.1375, 0.0210),
    (0.1390, 0.0190),
    (0.1380, 0.0165),
    # Underside of outer rim border
    (0.1320, 0.0145),
    (0.1180, 0.0130),
    (0.1000, 0.0100),
    (0.0880, 0.0070),
    # Underside foot ring (small ring base)
    (0.0760, 0.0055),
    (0.0750, 0.0040),
    (0.0740, 0.0002),
    (0.0715, 0.0000),  # Foot resting point on Z=0
    (0.0685, 0.0002),
    (0.0675, 0.0040),
    (0.0665, 0.0052),
    # Underside central well floor
    (0.0500, 0.0045),
    (0.0250, 0.0043),
    (0.0000, 0.0045),
]

# Construct 3D mesh using rotational spin of profile
bm = bmesh.new()

# Create profile vertices in XZ plane
verts = [bm.verts.new((r, 0.0, z)) for r, z in profile_pts]

# Create profile edges
edges = [
    bm.edges.new((verts[i], verts[i + 1])) for i in range(len(verts) - 1)
]

# Rotational spin around Z-axis
bmesh.ops.spin(
    bm, geom=edges, angle=2 * math.pi, steps=64, axis=(0, 0, 1), cent=(0, 0, 0)
)

# Merge seam vertices and pole center points
bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=0.0001)

# Ensure proper face normal directions
bmesh.ops.recalc_face_normals(bm, faces=bm.faces)

# Transfer to mesh object
mesh = bpy.data.meshes.new("DinnerPlate")
bm.to_mesh(mesh)
bm.free()

plate_obj = bpy.data.objects.new("DinnerPlate", mesh)
bpy.context.collection.objects.link(plate_obj)
bpy.context.view_layer.objects.active = plate_obj
plate_obj.select_set(True)

# Add subdivision surface for smooth ceramic curvature
subsurf = plate_obj.modifiers.new(name="Subsurf", type="SUBSURF")
subsurf.levels = 2
subsurf.render_levels = 3

# Apply smooth shading
bpy.ops.object.shade_smooth()

# Create dark navy-blue ceramic material with subtle surface variation
mat = bpy.data.materials.new(name="DarkNavyCeramic")
nodes = mat.node_tree.nodes
links = mat.node_tree.links
nodes.clear()

node_output = nodes.new(type="ShaderNodeOutputMaterial")
node_output.location = (400, 0)

node_principled = nodes.new(type="ShaderNodeBsdfPrincipled")
node_principled.location = (100, 0)

# Procedural noise for subtle glaze surface variation
node_noise = nodes.new(type="ShaderNodeTexNoise")
node_noise.location = (-500, 0)
node_noise.inputs["Scale"].default_value = 50.0
node_noise.inputs["Detail"].default_value = 3.0
node_noise.inputs["Roughness"].default_value = 0.4

# Navy blue color ramp variation
node_color_ramp = nodes.new(type="ShaderNodeValToRGB")
node_color_ramp.location = (-250, 50)
node_color_ramp.color_ramp.elements[0].position = 0.2
node_color_ramp.color_ramp.elements[0].color = (
    0.008,
    0.020,
    0.060,
    1.0,
)  # Dark midnight navy
node_color_ramp.color_ramp.elements[1].position = 0.8
node_color_ramp.color_ramp.elements[1].color = (
    0.018,
    0.042,
    0.110,
    1.0,
)  # Deep indigo navy

links.new(node_noise.outputs["Factor"], node_color_ramp.inputs["Fac"])
links.new(
    node_color_ramp.outputs["Color"], node_principled.inputs["Base Color"]
)

# Roughness variation ramp for realistic glazed ceramic reflections
node_rough_ramp = nodes.new(type="ShaderNodeValToRGB")
node_rough_ramp.location = (-250, -180)
node_rough_ramp.color_ramp.elements[0].position = 0.0
node_rough_ramp.color_ramp.elements[0].color = (0.12, 0.12, 0.12, 1.0)
node_rough_ramp.color_ramp.elements[1].position = 1.0
node_rough_ramp.color_ramp.elements[1].color = (0.22, 0.22, 0.22, 1.0)

links.new(node_noise.outputs["Factor"], node_rough_ramp.inputs["Fac"])
links.new(
    node_rough_ramp.outputs["Color"], node_principled.inputs["Roughness"]
)

# Ceramic clearcoat glaze layer
if "Coat Weight" in node_principled.inputs:
    node_principled.inputs["Coat Weight"].default_value = 0.45
    node_principled.inputs["Coat Roughness"].default_value = 0.06

links.new(node_principled.outputs["BSDF"], node_output.inputs["Surface"])
plate_obj.data.materials.append(mat)
