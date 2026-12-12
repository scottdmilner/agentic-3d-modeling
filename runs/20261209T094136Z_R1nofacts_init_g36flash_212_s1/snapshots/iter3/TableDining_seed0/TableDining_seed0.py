import math
import bmesh
import bpy
from mathutils import Matrix, Vector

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

# Materials
wood_mat = bpy.data.materials.new(name="Wood_Finish")
wood_mat.use_nodes = True
bsdf_wood = wood_mat.node_tree.nodes.get("Principled BSDF")
if bsdf_wood:
    bsdf_wood.inputs["Base Color"].default_value = (0.26, 0.15, 0.08, 1.0)
    bsdf_wood.inputs["Roughness"].default_value = 0.38

metal_mat = bpy.data.materials.new(name="Sled_Frame_Metal")
metal_mat.use_nodes = True
bsdf_metal = metal_mat.node_tree.nodes.get("Principled BSDF")
if bsdf_metal:
    bsdf_metal.inputs["Base Color"].default_value = (0.04, 0.04, 0.045, 1.0)
    bsdf_metal.inputs["Roughness"].default_value = 0.35
    bsdf_metal.inputs["Metallic"].default_value = 0.9

glide_mat = bpy.data.materials.new(name="Glide_Plastic")
glide_mat.use_nodes = True
bsdf_glide = glide_mat.node_tree.nodes.get("Principled BSDF")
if bsdf_glide:
    bsdf_glide.inputs["Base Color"].default_value = (0.02, 0.02, 0.02, 1.0)
    bsdf_glide.inputs["Roughness"].default_value = 0.6


def apply_bevel(obj, width=0.002, segments=3):
    bev = obj.modifiers.new(name="Bevel", type="BEVEL")
    bev.width = width
    bev.segments = segments
    bev.limit_method = "ANGLE"
    bev.angle_limit = math.radians(35)


# Create Tabletop Mesh
def build_tabletop():
    bm = bmesh.new()

    num_planks = 7
    total_width = 1.20
    length = 1.20
    height = 0.038
    gap = 0.0015

    plank_width = (total_width - (num_planks - 1) * gap) / num_planks
    z_center = 0.75 - height / 2.0

    for i in range(num_planks):
        x_center = -total_width / 2.0 + i * (plank_width + gap) + plank_width / 2.0

        w2, l2, h2 = plank_width / 2.0, length / 2.0, height / 2.0
        num_grooves = 5
        x_seg = num_grooves * 2 + 2

        top_verts = []
        bot_verts = []

        for xi in range(x_seg):
            xp = -w2 + (plank_width * xi / (x_seg - 1))
            z_dep = (
                -0.0006
                if (0 < xi < x_seg - 1 and xi % 2 == 1)
                else 0.0
            )

            v_t0 = bm.verts.new(
                (x_center + xp, -l2, z_center + h2 + z_dep)
            )
            v_t1 = bm.verts.new(
                (x_center + xp, l2, z_center + h2 + z_dep)
            )
            v_b0 = bm.verts.new((x_center + xp, -l2, z_center - h2))
            v_b1 = bm.verts.new((x_center + xp, l2, z_center - h2))

            top_verts.append((v_t0, v_t1))
            bot_verts.append((v_b0, v_b1))

        for xi in range(x_seg - 1):
            t00, t01 = top_verts[xi]
            t10, t11 = top_verts[xi + 1]
            b00, b01 = bot_verts[xi]
            b10, b11 = bot_verts[xi + 1]

            bm.faces.new((t00, t10, t11, t01))
            bm.faces.new((b00, b01, b11, b10))
            bm.faces.new((b00, b10, t10, t00))
            bm.faces.new((b11, b01, t01, t11))

        t_start0, t_start1 = top_verts[0]
        b_start0, b_start1 = bot_verts[0]
        t_end0, t_end1 = top_verts[-1]
        b_end0, b_end1 = bot_verts[-1]

        bm.faces.new((b_start0, t_start0, t_start1, b_start1))
        bm.faces.new((b_end1, t_end1, t_end0, b_end0))

    # Recessed Apron Frame
    apron_w = 1.04
    apron_l = 1.04
    apron_h = 0.04
    apron_t = 0.025
    apron_z = z_center - height / 2.0 - apron_h / 2.0

    # North (+Y)
    bmesh.ops.create_cube(bm, size=1.0)
    bmesh.ops.scale(
        bm,
        vec=(apron_w, apron_t, apron_h),
        verts=bm.verts[-8:],
    )
    bmesh.ops.translate(
        bm,
        vec=(0, apron_l / 2.0 - apron_t / 2.0, apron_z),
        verts=bm.verts[-8:],
    )

    # South (-Y)
    bmesh.ops.create_cube(bm, size=1.0)
    bmesh.ops.scale(
        bm,
        vec=(apron_w, apron_t, apron_h),
        verts=bm.verts[-8:],
    )
    bmesh.ops.translate(
        bm,
        vec=(0, -apron_l / 2.0 + apron_t / 2.0, apron_z),
        verts=bm.verts[-8:],
    )

    # East (+X)
    bmesh.ops.create_cube(bm, size=1.0)
    bmesh.ops.scale(
        bm,
        vec=(apron_t, apron_l - 2 * apron_t, apron_h),
        verts=bm.verts[-8:],
    )
    bmesh.ops.translate(
        bm,
        vec=(apron_w / 2.0 - apron_t / 2.0, 0, apron_z),
        verts=bm.verts[-8:],
    )

    # West (-X)
    bmesh.ops.create_cube(bm, size=1.0)
    bmesh.ops.scale(
        bm,
        vec=(apron_t, apron_l - 2 * apron_t, apron_h),
        verts=bm.verts[-8:],
    )
    bmesh.ops.translate(
        bm,
        vec=(-apron_w / 2.0 + apron_t / 2.0, 0, apron_z),
        verts=bm.verts[-8:],
    )

    for f in bm.faces:
        f.smooth = True

    mesh = bpy.data.meshes.new("TabletopMesh")
    bm.to_mesh(mesh)
    bm.free()

    obj = bpy.data.objects.new("Tabletop", mesh)
    obj.data.materials.append(wood_mat)
    apply_bevel(obj, width=0.002, segments=2)
    return obj


# Create Sled Leg Frames & Lower Metal Crossbars
def build_sled_base():
    bm = bmesh.new()

    t_x = 0.024
    t_w = 0.045
    length = 0.88
    y_min, y_max = -length / 2.0, length / 2.0
    z_min, z_max = 0.025, 0.692

    x_left = -0.46
    x_right = 0.46
    x_inner_left = x_left + t_x / 2.0
    x_inner_right = x_right - t_x / 2.0

    def add_box(x1, x2, y1, y2, z1, z2):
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

    # Build Left & Right Inverted-U Sled Legs
    for x_center in [x_left, x_right]:
        x1 = x_center - t_x / 2.0
        x2 = x_center + t_x / 2.0

        # Top Horizontal Arm
        add_box(x1, x2, y_min, y_max, z_max - t_w, z_max)
        # Bottom Sled Runner
        add_box(x1, x2, y_min, y_max, z_min, z_min + t_w)
        # Front Vertical Leg
        add_box(x1, x2, y_max - t_w, y_max, z_min + t_w, z_max - t_w)
        # Rear Vertical Leg
        add_box(x1, x2, y_min, y_min + t_w, z_min + t_w, z_max - t_w)

        # Top Mounting Brackets
        for y_bracket in [-0.3, 0.0, 0.3]:
            bx1 = x2 if x_center < 0 else x1 - 0.05
            bx2 = x2 + 0.05 if x_center < 0 else x1
            add_box(
                bx1,
                bx2,
                y_bracket - 0.025,
                y_bracket + 0.025,
                z_max - 0.006,
                z_max,
            )

    # Lower Transverse Metal Crossbars directly connecting left and right frames
    cb_size = 0.03
    cb_z = 0.22
    for y_cb in [-0.28, 0.28]:
        add_box(
            x_inner_left,
            x_inner_right,
            y_cb - cb_size / 2.0,
            y_cb + cb_size / 2.0,
            cb_z - cb_size / 2.0,
            cb_z + cb_size / 2.0,
        )

    # Side stretchers joining legs along Y at crossbar height
    side_w = 0.02
    for x_side in [x_inner_left, x_inner_right - side_w]:
        add_box(
            x_side,
            x_side + side_w,
            -0.28,
            0.28,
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
    apply_bevel(obj, width=0.002, segments=3)
    return obj


# Build Under-Table Slatted Shelf Structure Attached to Sled Frames
def build_shelf_structure():
    bm = bmesh.new()

    x_left = -0.46 + 0.024 / 2.0
    x_right = 0.46 - 0.024 / 2.0

    num_slats = 11
    slat_len = 0.62
    slat_h = 0.018
    slat_w = 0.048
    z_shelf = 0.235

    # Span slats across full inner distance between legs
    shelf_span_x = x_right - x_left - 0.008
    slat_gap = (shelf_span_x - num_slats * slat_w) / (num_slats - 1)

    def add_box(x1, x2, y1, y2, z1, z2):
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

    # Wooden Support Crossbars underneath slats extending fully between side legs
    supp_w = 0.035
    supp_h = 0.020
    for y_supp in [-0.22, 0.0, 0.22]:
        add_box(
            x_left,
            x_right,
            y_supp - supp_w / 2.0,
            y_supp + supp_w / 2.0,
            z_shelf - supp_h,
            z_shelf,
        )

    # Parallel Wooden Slats
    start_x = -shelf_span_x / 2.0
    for i in range(num_slats):
        x_c = start_x + i * (slat_w + slat_gap) + slat_w / 2.0
        add_box(
            x_c - slat_w / 2.0,
            x_c + slat_w / 2.0,
            -slat_len / 2.0,
            slat_len / 2.0,
            z_shelf,
            z_shelf + slat_h,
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


# Build Floor Glides & Hardware Details
def build_hardware_details():
    bm = bmesh.new()

    for x_g in [-0.46, 0.46]:
        for y_g in [-0.38, 0.38]:
            segments = 16
            radius = 0.016
            height = 0.015

            center_v = bm.verts.new((x_g, y_g, 0.0))
            top_v = bm.verts.new((x_g, y_g, height))

            bot_ring = []
            top_ring = []
            for i in range(segments):
                angle = 2.0 * math.pi * i / segments
                cos_a = math.cos(angle)
                sin_a = math.sin(angle)
                bot_ring.append(
                    bm.verts.new(
                        (
                            x_g + radius * cos_a,
                            y_g + radius * sin_a,
                            0.0,
                        )
                    )
                )
                top_ring.append(
                    bm.verts.new(
                        (
                            x_g + radius * cos_a,
                            y_g + radius * sin_a,
                            height,
                        )
                    )
                )

            for i in range(segments):
                nxt = (i + 1) % segments
                bm.faces.new(
                    (
                        bot_ring[i],
                        bot_ring[nxt],
                        top_ring[nxt],
                        top_ring[i],
                    )
                )
                bm.faces.new((center_v, bot_ring[nxt], bot_ring[i]))
                bm.faces.new((top_v, top_ring[i], top_ring[nxt]))

    for f in bm.faces:
        f.smooth = True

    mesh = bpy.data.meshes.new("GlideHardwareMesh")
    bm.to_mesh(mesh)
    bm.free()

    obj = bpy.data.objects.new("FloorGlides", mesh)
    obj.data.materials.append(glide_mat)
    apply_bevel(obj, width=0.001, segments=2)
    return obj


# Assemble the Scene
top_obj = build_tabletop()
base_obj = build_sled_base()
shelf_obj = build_shelf_structure()
glides_obj = build_hardware_details()

scene_collection = bpy.context.scene.collection
scene_collection.objects.link(top_obj)
scene_collection.objects.link(base_obj)
scene_collection.objects.link(shelf_obj)
scene_collection.objects.link(glides_obj)

# Parent all parts to a single main root object
root_obj = bpy.data.objects.new("DiningTable", None)
scene_collection.objects.link(root_obj)

for child in [top_obj, base_obj, shelf_obj, glides_obj]:
    child.parent = root_obj

# Elevated Three-Quarter Perspective Camera Setup
cam_data = bpy.data.cameras.new("ThreeQuarterCamera")
cam_data.lens = 50
cam_obj = bpy.data.objects.new("ThreeQuarterCamera", cam_data)
scene_collection.objects.link(cam_obj)
bpy.context.scene.camera = cam_obj

cam_obj.location = (2.2, -2.4, 1.7)
target = Vector((0.0, 0.0, 0.42))
direction = target - cam_obj.location
cam_obj.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()

# Scene Lighting Setup
key_light_data = bpy.data.lights.new("KeyLight", type="SUN")
key_light_data.energy = 3.5
key_light_obj = bpy.data.objects.new("KeyLight", key_light_data)
scene_collection.objects.link(key_light_obj)
key_light_obj.location = (3.0, -2.5, 4.0)
key_light_obj.rotation_euler = (
    math.radians(45),
    math.radians(20),
    math.radians(30),
)

fill_light_data = bpy.data.lights.new("FillLight", type="SUN")
fill_light_data.energy = 1.2
fill_light_obj = bpy.data.objects.new("FillLight", fill_light_data)
scene_collection.objects.link(fill_light_obj)
fill_light_obj.location = (-3.0, -1.5, 3.0)
fill_light_obj.rotation_euler = (
    math.radians(55),
    math.radians(-30),
    math.radians(-40),
)

rim_light_data = bpy.data.lights.new("RimLight", type="SUN")
rim_light_data.energy = 2.0
rim_light_obj = bpy.data.objects.new("RimLight", rim_light_data)
scene_collection.objects.link(rim_light_obj)
rim_light_obj.location = (0.0, 3.5, 2.5)
rim_light_obj.rotation_euler = (
    math.radians(-60),
    math.radians(0),
    math.radians(180),
)