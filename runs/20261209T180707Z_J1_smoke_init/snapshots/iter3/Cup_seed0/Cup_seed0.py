import math
import bmesh
import bpy


def create_ceramic_material(name, color_rgba, roughness=0.3):
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    bsdf = nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs["Base Color"].default_value = color_rgba
        bsdf.inputs["Roughness"].default_value = roughness
        if "Specular IOR Level" in bsdf.inputs:
            bsdf.inputs["Specular IOR Level"].default_value = 0.5
        elif "Specular" in bsdf.inputs:
            bsdf.inputs["Specular"].default_value = 0.5
    return mat


# Clear existing objects
bpy.ops.wm.read_factory_settings(use_empty=True)

# Create materials
# Dark gray-blue exterior
mat_exterior = create_ceramic_material(
    "Mat_Exterior_DarkGrayBlue",
    (0.04, 0.06, 0.09, 1.0),
    roughness=0.35,
)

# Light gray interior and rim
mat_interior = create_ceramic_material(
    "Mat_Interior_LightGray",
    (0.45, 0.46, 0.48, 1.0),
    roughness=0.25,
)

# Create mesh and object
mesh = bpy.data.meshes.new("DrinkingCupMesh")
obj = bpy.data.objects.new("DrinkingCup", mesh)
bpy.context.scene.collection.objects.link(obj)

# Assign materials to object
obj.data.materials.append(mat_exterior)  # Material Index 0
obj.data.materials.append(mat_interior)  # Material Index 1

bm = bmesh.new()

segments = 64

# Profile curve points: (radius, height, material_index)
# Straight-walled cup tapering very slightly inward toward base
profile = [
    (0.0300, 0.0000, 0),  # 0: Flat bottom outer edge start
    (0.0335, 0.0015, 0),  # 1: Bottom subtle chamfer/bevel
    (0.0345, 0.0050, 0),  # 2: Outer wall base
    (0.0372, 0.0500, 0),  # 3: Outer wall mid taper
    (0.0400, 0.0960, 0),  # 4: Outer wall top
    (0.0398, 0.0990, 1),  # 5: Rim outer transition (starts light gray)
    (0.0385, 0.1000, 1),  # 6: Rim top apex
    (0.0370, 0.0990, 1),  # 7: Rim inner curve
    (0.0342, 0.0500, 1),  # 8: Inner wall mid taper
    (0.0315, 0.0070, 1),  # 9: Inner wall base corner
    (0.0270, 0.0050, 1),  # 10: Inner floor edge
]

# Generate circular vertex rings along the profile
ring_verts = []
for r, z, mat_idx in profile:
    ring = []
    for i in range(segments):
        angle = 2.0 * math.pi * i / segments
        x = r * math.cos(angle)
        y = r * math.sin(angle)
        v = bm.verts.new((x, y, z))
        ring.append(v)
    ring_verts.append(ring)

# Connect rings with quad faces
for p in range(len(profile) - 1):
    mat_idx = profile[p + 1][2]
    r1 = ring_verts[p]
    r2 = ring_verts[p + 1]
    for i in range(segments):
        i_next = (i + 1) % segments
        f = bm.faces.new((r1[i], r1[i_next], r2[i_next], r2[i]))
        f.material_index = mat_idx

# Cap bottom exterior face with triangle fan
v_bot_center = bm.verts.new((0.0, 0.0, 0.001))
r_bot = ring_verts[0]
for i in range(segments):
    i_next = (i + 1) % segments
    f = bm.faces.new((r_bot[i_next], r_bot[i], v_bot_center))
    f.material_index = 0

# Cap inner floor face with triangle fan
v_in_center = bm.verts.new((0.0, 0.0, 0.004))
r_in = ring_verts[-1]
for i in range(segments):
    i_next = (i + 1) % segments
    f = bm.faces.new((r_in[i], r_in[i_next], v_in_center))
    f.material_index = 1

bm.to_mesh(mesh)
bm.free()

# Set smooth shading for all faces
for poly in mesh.polygons:
    poly.use_smooth = True

# Add subdivision surface modifier for smooth realistic ceramic form
subsurf = obj.modifiers.new(name="Subdivision", type="SUBSURF")
subsurf.render_levels = 2
subsurf.levels = 2

# Select and activate the finished object
obj.select_set(True)
bpy.context.view_layer.objects.active = obj