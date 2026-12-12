import math
import bmesh
import bpy
from mathutils import Vector

# Clear existing objects and data
bpy.ops.object.select_all(action="SELECT")
bpy.ops.object.delete(confirm=False)

for block in (
    bpy.data.meshes,
    bpy.data.materials,
    bpy.data.textures,
    bpy.data.curves,
):
    for item in list(block):
        block.remove(item)

# Setup World Ambient Lighting
world = bpy.context.scene.world
if world:
    world.use_nodes = True
    bg = world.node_tree.nodes.get("Background")
    if bg:
        bg.inputs["Color"].default_value = (0.5, 0.5, 0.52, 1.0)
        bg.inputs["Strength"].default_value = 0.6

# Create Procedural Wood Material with Grain Pattern
def create_wood_material():
    mat = bpy.data.materials.new(name="Wood_Grain_Finish")
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    links = mat.node_tree.links
    nodes.clear()

    out_node = nodes.new(type="ShaderNodeOutputMaterial")
    bsdf = nodes.new(type="ShaderNodeBsdfPrincipled")

    tex_coord = nodes.new(type="ShaderNodeTexCoord")
    mapping = nodes.new(type="ShaderNodeMapping")
    mapping.inputs["Scale"].default_value = (1.0, 5.0, 1.0)

    wave = nodes.new(type="ShaderNodeTexWave")
    wave.wave_type = "RINGS"
    wave.rings_direction = "SPHERICAL"
    wave.inputs["Scale"].default_value = 3.5
    wave.inputs["Distortion"].default_value = 4.5
    wave.inputs["Detail"].default_value = 3.0

    ramp = nodes.new(type="ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].position = 0.0
    ramp.color_ramp.elements[0].color = (0.22, 0.12, 0.05, 1.0)  # Dark wood
    ramp.color_ramp.elements[1].position = 1.0
    ramp.color_ramp.elements[1].color = (0.48, 0.28, 0.14, 1.0)  # Warm wood

    bump = nodes.new(type="ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.12

    links.new(tex_coord.outputs["Object"], mapping.inputs["Vector"])
    links.new(mapping.outputs["Vector"], wave.inputs["Vector"])
    links.new(wave.outputs["Color"], ramp.inputs["Fac"])
    links.new(ramp.outputs["Color"], bsdf.inputs["Base Color"])
    links.new(wave.outputs["Factor"], bump.inputs["Height"])
    links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])

    bsdf.inputs["Roughness"].default_value = 0.35

    links.new(bsdf.outputs["BSDF"], out_node.inputs["Surface"])
    return mat

# Create Metal Frame Material
def create_metal_material():
    mat = bpy.data.materials.new(name="Sled_Metal_Frame")
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs["Base Color"].default_value = (0.08, 0.08, 0.09, 1.0)
        bsdf.inputs["Metallic"].default_value = 0.85
        bsdf.inputs["Roughness"].default_value = 0.3
    return mat

# Create Glide Material
def create_glide_material():
    mat = bpy.data.materials.new(name="Plastic_Glides")
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs["Base Color"].default_value = (0.03, 0.03, 0.03, 1.0)
        bsdf.inputs["Roughness"].default_value = 0.5
    return mat

wood_mat = create_wood_material()
metal_mat = create_metal_material()
glide_mat = create_glide_material()

def apply_bevel(obj, width=0.002, segments=2):
    bev = obj.modifiers.new(name="Bevel", type="BEVEL")
    bev.width = width
    bev.segments = segments
    bev.limit_method = "ANGLE"
    bev.angle_limit = math.radians(35)

def add_box(bm, x1, x2, y1, y2, z1, z2):
    v = [
        bm.verts.new((x1, y1, z1)),
        bm.verts.new((x2, y1, z1)),
        bm.verts.new((x2, y2, z1)),
        bm.verts.new((x1, y2, z1)),
        bm.verts.new((x1, y1, z2)),
        bm.verts.new((x2, y1, z2)),
        bm.verts.new((x2, y2, z2)),
        bm.verts.new((x1, y2, z2)),
    ]
    bm.faces.new((v[0], v[3], v[2], v[1]))
    bm.faces.new((v[4], v[5], v[6], v[7]))
    bm.faces.new((v[0], v[1], v[5], v[4]))
    bm.faces.new((v[2], v[3], v[7], v[6]))
    bm.faces.new((v[0], v[4], v[7], v[3]))
    bm.faces.new((v[1], v[2], v[6], v[5]))

# 1. Build Tabletop Mesh
def build_tabletop():
    bm = bmesh.new()
    num_planks = 6
    top_size = 1.15
    height = 0.038
    gap = 0.002
    plank_w = (top_size - (num_planks - 1) * gap) / num_planks
    z_top = 0.72

    for i in range(num_planks):
        x_c = -top_size / 2.0 + i * (plank_w + gap) + plank_w / 2.0
        add_box(
            bm,
            x_c - plank_w / 2.0,
            x_c + plank_w / 2.0,
            -top_size / 2.0,
            top_size / 2.0,
            z_top - height,
            z_top,
        )

    # Apron Frame Under Tabletop
    apron_w = 0.96
    apron_l = 0.96
    apron_h = 0.035
    apron_t = 0.025
    z_apron = z_top - height - apron_h

    add_box(bm, -apron_w/2, apron_w/2, apron_l/2 - apron_t, apron_l/2, z_apron, z_top - height)
    add_box(bm, -apron_w/2, apron_w/2, -apron_l/2, -apron_l/2 + apron_t, z_apron, z_top - height)
    add_box(bm, apron_w/2 - apron_t, apron_w/2, -apron_l/2 + apron_t, apron_l/2 - apron_t, z_apron, z_top - height)
    add_box(bm, -apron_w/2, -apron_w/2 + apron_t, -apron_l/2 + apron_t, apron_l/2 - apron_t, z_apron, z_top - height)

    for f in bm.faces:
        f.smooth = True

    mesh = bpy.data.meshes.new("TabletopMesh")
    bm.to_mesh(mesh)
    bm.free()

    obj = bpy.data.objects.new("Tabletop", mesh)
    obj.data.materials.append(wood_mat)
    apply_bevel(obj, width=0.002, segments=2)
    return obj

# 2. Build Sled Base Frame
def build_sled_base():
    bm = bmesh.new()

    tube = 0.032
    length = 0.88
    z_bottom = 0.02
    z_top = 0.677

    for x_c in [-0.43, 0.43]:
        x1, x2 = x_c - tube / 2.0, x_c + tube / 2.0
        y1, y2 = -length / 2.0, length / 2.0

        # Top Bar
        add_box(bm, x1, x2, y1, y2, z_top - tube, z_top)
        # Bottom Runner
        add_box(bm, x1, x2, y1, y2, z_bottom, z_bottom + tube)
        # Front & Rear Legs
        add_box(bm, x1, x2, y2 - tube, y2, z_bottom + tube, z_top - tube)
        add_box(bm, x1, x2, y1, y1 + tube, z_bottom + tube, z_top - tube)

    # Lower Crossbars
    cb_size = 0.028
    cb_z = 0.22
    for y_cb in [-0.28, 0.28]:
        add_box(
            bm,
            -0.43 + tube / 2.0,
            0.43 - tube / 2.0,
            y_cb - cb_size / 2.0,
            y_cb + cb_size / 2.0,
            cb_z - cb_size / 2.0,
            cb_z + cb_size / 2.0,
        )

    for f in bm.faces:
        f.smooth = True

    mesh = bpy.data.meshes.new("SledBaseMesh")
    bm.to_mesh(mesh)
    bm.free()

    obj = bpy.data.objects.new("SledBaseFrame", mesh)
    obj.data.materials.append(metal_mat)
    apply_bevel(obj, width=0.002, segments=2)
    return obj

# 3. Build Under-Table Slatted Shelf Structure
def build_shelf_structure():
    bm = bmesh.new()

    num_slats = 10
    shelf_w = 0.78
    slat_l = 0.62
    slat_h = 0.016
    slat_w = 0.048
    z_base = 0.234

    gap = (shelf_w - num_slats * slat_w) / (num_slats - 1)

    for i in range(num_slats):
        x_c = -shelf_w / 2.0 + i * (slat_w + gap) + slat_w / 2.0
        add_box(
            bm,
            x_c - slat_w / 2.0,
            x_c + slat_w / 2.0,
            -slat_l / 2.0,
            slat_l / 2.0,
            z_base,
            z_base + slat_h,
        )

    # Shelf Support Rails
    rail_w = 0.022
    rail_h = 0.018
    for x_r in [-shelf_w / 2.0 + 0.04, shelf_w / 2.0 - 0.04]:
        add_box(
            bm,
            x_r - rail_w / 2.0,
            x_r + rail_w / 2.0,
            -slat_l / 2.0 + 0.02,
            slat_l / 2.0 - 0.02,
            z_base - rail_h,
            z_base,
        )

    for f in bm.faces:
        f.smooth = True

    mesh = bpy.data.meshes.new("ShelfMesh")
    bm.to_mesh(mesh)
    bm.free()

    obj = bpy.data.objects.new("UnderTableShelf", mesh)
    obj.data.materials.append(wood_mat)
    apply_bevel(obj, width=0.0015, segments=2)
    return obj

# 4. Build Floor Glides
def build_glides():
    bm = bmesh.new()

    for x_g in [-0.43, 0.43]:
        for y_g in [-0.38, 0.38]:
            segments = 16
            r = 0.015
            h = 0.018

            bot_v = bm.verts.new((x_g, y_g, 0.0))
            top_v = bm.verts.new((x_g, y_g, h))
            bot_ring, top_ring = [], []

            for i in range(segments):
                a = 2.0 * math.pi * i / segments
                bot_ring.append(bm.verts.new((x_g + r * math.cos(a), y_g + r * math.sin(a), 0.0)))
                top_ring.append(bm.verts.new((x_g + r * math.cos(a), y_g + r * math.sin(a), h)))

            for i in range(segments):
                nxt = (i + 1) % segments
                bm.faces.new((bot_ring[i], bot_ring[nxt], top_ring[nxt], top_ring[i]))
                bm.faces.new((bot_v, bot_ring[nxt], bot_ring[i]))
                bm.faces.new((top_v, top_ring[i], top_ring[nxt]))

    for f in bm.faces:
        f.smooth = True

    mesh = bpy.data.meshes.new("GlidesMesh")
    bm.to_mesh(mesh)
    bm.free()

    obj = bpy.data.objects.new("FloorGlides", mesh)
    obj.data.materials.append(glide_mat)
    return obj

# Assemble Scene Objects
scene_collection = bpy.context.scene.collection

top_obj = build_tabletop()
base_obj = build_sled_base()
shelf_obj = build_shelf_structure()
glides_obj = build_glides()

scene_collection.objects.link(top_obj)
scene_collection.objects.link(base_obj)
scene_collection.objects.link(shelf_obj)
scene_collection.objects.link(glides_obj)

root_obj = bpy.data.objects.new("DiningTable", None)
scene_collection.objects.link(root_obj)

for child in [top_obj, base_obj, shelf_obj, glides_obj]:
    child.parent = root_obj

# Camera Setup - Elevated 3/4 Perspective View
cam_data = bpy.data.cameras.new("ElevatedCamera")
cam_data.lens = 45
cam_obj = bpy.data.objects.new("ElevatedCamera", cam_data)
scene_collection.objects.link(cam_obj)
bpy.context.scene.camera = cam_obj

cam_obj.location = (2.1, -2.3, 1.85)
target = Vector((0.0, 0.0, 0.40))
direction = target - cam_obj.location
cam_obj.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()

# Balanced Lighting Setup
key_light_data = bpy.data.lights.new("KeyLight", type="SUN")
key_light_data.energy = 1.6
key_light_obj = bpy.data.objects.new("KeyLight", key_light_data)
scene_collection.objects.link(key_light_obj)
key_light_obj.location = (3.0, -2.5, 4.0)
key_light_obj.rotation_euler = (math.radians(48), math.radians(22), math.radians(35))

fill_light_data = bpy.data.lights.new("FillLight", type="SUN")
fill_light_data.energy = 0.7
fill_light_obj = bpy.data.objects.new("FillLight", fill_light_data)
scene_collection.objects.link(fill_light_obj)
fill_light_obj.location = (-3.0, -1.5, 3.0)
fill_light_obj.rotation_euler = (math.radians(55), math.radians(-30), math.radians(-40))

rim_light_data = bpy.data.lights.new("RimLight", type="SUN")
rim_light_data.energy = 0.9
rim_light_obj = bpy.data.objects.new("RimLight", rim_light_data)
scene_collection.objects.link(rim_light_obj)
rim_light_obj.location = (0.0, 3.5, 2.5)
rim_light_obj.rotation_euler = (math.radians(-60), math.radians(0), math.radians(180))