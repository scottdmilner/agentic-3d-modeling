import bpy
import bmesh
import math

# Clear existing objects and materials from scene
bpy.ops.object.select_all(action='SELECT')
bpy.ops.object.delete(use_global=False)

for mat in bpy.data.materials:
    bpy.data.materials.remove(mat)

for mesh in bpy.data.meshes:
    bpy.data.meshes.remove(mesh)

# -----------------------------------------------------------------------------
# Materials
# -----------------------------------------------------------------------------

# Main Plate Material: Pale blue-gray (mint-tinted) glazed ceramic
mat_glaze = bpy.data.materials.new(name="Mint_Ceramic_Glaze")
mat_glaze.use_nodes = True
nodes_g = mat_glaze.node_tree.nodes
links_g = mat_glaze.node_tree.links
for n in nodes_g:
    nodes_g.remove(n)

out_g = nodes_g.new(type='ShaderNodeOutputMaterial')
bsdf_g = nodes_g.new(type='ShaderNodeBsdfPrincipled')
links_g.new(bsdf_g.outputs['BSDF'], out_g.inputs['Surface'])

# Mint-tinted pale blue-gray color
bsdf_g.inputs['Base Color'].default_value = (0.68, 0.82, 0.79, 1.0)
bsdf_g.inputs['Roughness'].default_value = 0.12
if 'Specular IOR Level' in bsdf_g.inputs:
    bsdf_g.inputs['Specular IOR Level'].default_value = 0.5
elif 'Specular' in bsdf_g.inputs:
    bsdf_g.inputs['Specular'].default_value = 0.5
if 'Coat Weight' in bsdf_g.inputs:
    bsdf_g.inputs['Coat Weight'].default_value = 0.35

# Base Ring Material: Dark unglazed matte ceramic foot ring
mat_dark_base = bpy.data.materials.new(name="Dark_Base_Ring")
mat_dark_base.use_nodes = True
nodes_b = mat_dark_base.node_tree.nodes
links_b = mat_dark_base.node_tree.links
for n in nodes_b:
    nodes_b.remove(n)

out_b = nodes_b.new(type='ShaderNodeOutputMaterial')
bsdf_b = nodes_b.new(type='ShaderNodeBsdfPrincipled')
links_b.new(bsdf_b.outputs['BSDF'], out_b.inputs['Surface'])

# Dark matte base color
bsdf_b.inputs['Base Color'].default_value = (0.16, 0.15, 0.14, 1.0)
bsdf_b.inputs['Roughness'].default_value = 0.70

# -----------------------------------------------------------------------------
# Geometry Generation (Dinner Plate Profile Lathe)
# -----------------------------------------------------------------------------

bm = bmesh.new()

# Cross-section profile points: (Radius X, Height Z)
# Defined from bottom center -> foot ring -> outer rim -> top well center
profile_pts = [
    (0.000, 0.0030),   # Bottom center inner recess
    (0.040, 0.0030),   # Recess base
    (0.065, 0.0030),   # Inner foot ring corner
    (0.071, 0.0018),   # Foot ring inner slope
    (0.073, 0.0000),   # Foot ring bottom contact start ( resting on Z=0 )
    (0.078, 0.0000),   # Foot ring bottom contact end
    (0.080, 0.0022),   # Foot ring outer slope
    (0.086, 0.0048),   # Underside inner transition
    (0.105, 0.0092),   # Underside mid curve
    (0.125, 0.0145),   # Underside outer rise
    (0.134, 0.0175),   # Outer lip bottom curve
    (0.137, 0.0195),   # Outer lip apex (outermost edge)
    (0.135, 0.0215),   # Upper rim outer edge
    (0.125, 0.0182),   # Flared rim inner surface slope
    (0.105, 0.0128),   # Flared rim inner drop
    (0.086, 0.0078),   # Transition curve into center well
    (0.075, 0.0058),   # Well floor outer edge
    (0.040, 0.0053),   # Well floor
    (0.000, 0.0050),   # Top center
]

# Create profile vertices and edges
vert_list = [bm.verts.new((pt[0], 0.0, pt[1])) for pt in profile_pts]
edge_list = [bm.edges.new((vert_list[i], vert_list[i + 1])) for i in range(len(vert_list) - 1)]

# Lathe/Spin profile 360 degrees around Z-axis
spin_res = bmesh.ops.spin(
    bm,
    geom=edge_list + vert_list,
    angle=2 * math.pi,
    steps=64,
    axis=(0.0, 0.0, 1.0),
    cent=(0.0, 0.0, 0.0)
)

# Merge central pole vertices (at X=0) and remove duplicates
bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=0.0002)

# Ensure face normals are correctly oriented outwards
bmesh.ops.recalc_face_normals(bm, faces=bm.faces)

# Assign materials to faces based on location
# Base ring (foot ring) faces get the dark material; everything else gets mint glaze
for f in bm.faces:
    c = f.calc_center
    r = math.sqrt(c.x ** 2 + c.y ** 2)
    z = c.z
    if 0.071 <= r <= 0.081 and z <= 0.0022 and f.normal.z < 0.2:
        f.material_index = 1
    else:
        f.material_index = 0

# Convert bmesh to mesh object
mesh = bpy.data.meshes.new("DinnerPlateMesh")
bm.to_mesh(mesh)
bm.free()

# Set smooth shading
for poly in mesh.polygons:
    poly.use_smooth = True

plate_obj = bpy.data.objects.new("DinnerPlate", mesh)
bpy.context.collection.objects.link(plate_obj)

# Add materials to object
plate_obj.data.materials.append(mat_glaze)
plate_obj.data.materials.append(mat_dark_base)

# Add Subdivision Surface modifier for ultra-smooth ceramic curvature
subsurf = plate_obj.modifiers.new(name="Subdivision", type='SUBSURF')
subsurf.levels = 2
subsurf.render_levels = 2

# Make plate object active and selected
plate_obj.select_set(True)
bpy.context.view_layer.objects.active = plate_obj

# -----------------------------------------------------------------------------
# Camera and Lighting (Three-Quarter Perspective Setup)
# -----------------------------------------------------------------------------

# Camera
cam_data = bpy.data.cameras.new(name="Camera")
cam_obj = bpy.data.objects.new("Camera", cam_data)
bpy.context.collection.objects.link(cam_obj)
bpy.context.scene.camera = cam_obj

# Position camera for realistic three-quarter perspective view
cam_obj.location = (0.28, -0.28, 0.22)
track = cam_obj.constraints.new(type='TRACK_TO')
track.target = plate_obj
track.track_axis = 'TRACK_NEGATIVE_Z'
track.up_axis = 'UP_Y'

# Key Sun Light
light_key_data = bpy.data.lights.new(name="KeyLight", type='SUN')
light_key_data.energy = 3.5
light_key_obj = bpy.data.objects.new("KeyLight", light_key_data)
light_key_obj.rotation_euler = (math.radians(45), math.radians(15), math.radians(35))
bpy.context.collection.objects.link(light_key_obj)

# Soft Fill Light
light_fill_data = bpy.data.lights.new(name="FillLight", type='SUN')
light_fill_data.energy = 1.2
light_fill_obj = bpy.data.objects.new("FillLight", light_fill_data)
light_fill_obj.rotation_euler = (math.radians(60), math.radians(-30), math.radians(-50))
bpy.context.collection.objects.link(light_fill_obj)
