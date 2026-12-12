import bpy
import bmesh
import math

# Clear default scene
if bpy.context.object and bpy.context.object.mode != 'OBJECT':
    bpy.ops.object.mode_set(mode='OBJECT')

bpy.ops.object.select_all(action='SELECT')
bpy.ops.object.delete(use_global=False)

for collection in [bpy.data.meshes, bpy.data.materials, bpy.data.textures, bpy.data.images]:
    for item in list(collection):
        collection.remove(item)

# Create materials for clear visual definition in renders
def create_materials():
    # 1. Outer Metallic Trim (Dark Brushed Metal)
    mat_metal = bpy.data.materials.new(name="Metal_Trim")
    mat_metal.use_nodes = True
    nodes = mat_metal.node_tree.nodes
    bsdf = nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs['Base Color'].default_value = (0.12, 0.12, 0.14, 1.0)
        bsdf.inputs['Metallic'].default_value = 0.85
        bsdf.inputs['Roughness'].default_value = 0.35

    # 2. Main Frosted White Diffuser Lens
    mat_diffuser = bpy.data.materials.new(name="White_Diffuser")
    mat_diffuser.use_nodes = True
    nodes = mat_diffuser.node_tree.nodes
    bsdf = nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs['Base Color'].default_value = (0.92, 0.92, 0.90, 1.0)
        bsdf.inputs['Roughness'].default_value = 0.22

    # 3. Soft Underside Light Ring Glow
    mat_glow = bpy.data.materials.new(name="LED_Glow")
    mat_glow.use_nodes = True
    nodes = mat_glow.node_tree.nodes
    bsdf = nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs['Base Color'].default_value = (1.0, 0.97, 0.90, 1.0)
        bsdf.inputs['Emission Color'].default_value = (1.0, 0.94, 0.82, 1.0)
        bsdf.inputs['Emission Strength'].default_value = 1.8
        bsdf.inputs['Roughness'].default_value = 0.1

    return mat_metal, mat_diffuser, mat_glow

# Build Light Mesh
mesh = bpy.data.meshes.new("FlushMountCeilingLightMesh")
obj = bpy.data.objects.new("FlushMountCeilingLight", mesh)

bpy.context.collection.objects.link(obj)
bpy.context.view_layer.objects.active = obj
obj.select_set(True)

mat_metal, mat_diffuser, mat_glow = create_materials()
obj.data.materials.append(mat_metal)     # Material 0
obj.data.materials.append(mat_diffuser)  # Material 1
obj.data.materials.append(mat_glow)      # Material 2

bm = bmesh.new()

segments = 128
r_outer = 0.25
r_mid = 0.238
r_inner = 0.225
r_diff_edge = 0.215

h_top = 0.018
h_mid = 0.005
h_bot = -0.012
h_diff_center = -0.022

def create_ring(r, z):
    verts = []
    for i in range(segments):
        angle = i * (2.0 * math.pi / segments)
        x = r * math.cos(angle)
        y = r * math.sin(angle)
        verts.append(bm.verts.new((x, y, z)))
    return verts

def bridge_rings(ring1, ring2, mat_idx=0):
    n = len(ring1)
    for i in range(n):
        v1 = ring1[i]
        v2 = ring1[(i + 1) % n]
        v3 = ring2[(i + 1) % n]
        v4 = ring2[i]
        face = bm.faces.new((v1, v2, v3, v4))
        face.material_index = mat_idx

def fill_ring_to_center(ring, center_z, mat_idx=0, upward=False):
    center_v = bm.verts.new((0.0, 0.0, center_z))
    n = len(ring)
    for i in range(n):
        v1 = ring[i]
        v2 = ring[(i + 1) % n]
        if upward:
            face = bm.faces.new((v1, center_v, v2))
        else:
            face = bm.faces.new((v1, v2, center_v))
        face.material_index = mat_idx

# 1. Backplate / Flush Ceiling Mount Plate
ring_top_center = create_ring(0.16, h_top + 0.004)
fill_ring_to_center(ring_top_center, h_top + 0.004, mat_idx=0, upward=True)

ring_top_mount = create_ring(0.23, h_top)
bridge_rings(ring_top_center, ring_top_mount, mat_idx=0)

# 2. Beveled Outer Metal Frame (Thin Side Profile)
ring_bezel_top = create_ring(r_outer, h_top - 0.003)
bridge_rings(ring_top_mount, ring_bezel_top, mat_idx=0)

ring_bezel_mid = create_ring(r_outer, h_mid)
bridge_rings(ring_bezel_top, ring_bezel_mid, mat_idx=0)

ring_bezel_bot = create_ring(r_mid, h_bot)
bridge_rings(ring_bezel_mid, ring_bezel_bot, mat_idx=0)

ring_bezel_recess = create_ring(r_inner, h_bot + 0.004)
bridge_rings(ring_bezel_bot, ring_bezel_recess, mat_idx=0)

# 3. Glowing LED Underside Accent Ring
ring_led_inner = create_ring(r_diff_edge, h_bot + 0.001)
bridge_rings(ring_bezel_recess, ring_led_inner, mat_idx=2)

# 4. Smooth Curved White Diffuser Disc Surface
ring_diff_mid = create_ring(r_diff_edge * 0.55, (h_bot + h_diff_center) * 0.5)
bridge_rings(ring_led_inner, ring_diff_mid, mat_idx=1)

fill_ring_to_center(ring_diff_mid, h_diff_center, mat_idx=1, upward=False)

# Finalize Mesh and Normals
bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
bm.to_mesh(mesh)
bm.free()

# Set Smooth Shading across geometry
mesh.polygons.foreach_set("use_smooth", [True] * len(mesh.polygons))