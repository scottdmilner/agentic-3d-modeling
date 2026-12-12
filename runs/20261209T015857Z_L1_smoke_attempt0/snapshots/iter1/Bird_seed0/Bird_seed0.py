import math
import random
import bmesh
import bpy
from mathutils import Color, Matrix, Quaternion, Vector

# ---------------------------------------------------------
# Scene Initialization
# ---------------------------------------------------------
if bpy.context.object and bpy.context.object.mode != "OBJECT":
    bpy.ops.object.mode_set(mode="OBJECT")

bpy.ops.object.select_all(action="SELECT")
bpy.ops.object.delete(confirm=False)

# ---------------------------------------------------------
# Material Construction
# ---------------------------------------------------------
def create_materials():
    materials = {}

    # 1. Body Plumage (With Vertex Color Gradient)
    mat_body = bpy.data.materials.new(name="Mat_Bird_Body")
    mat_body.use_nodes = True
    nodes = mat_body.node_tree.nodes
    links = mat_body.node_tree.links
    nodes.clear()

    node_out = nodes.new(type="ShaderNodeOutputMaterial")
    node_bsdf = nodes.new(type="ShaderNodeBsdfPrincipled")
    node_attr = nodes.new(type="ShaderNodeAttribute")
    node_attr.attribute_name = "Color"

    node_noise = nodes.new(type="ShaderNodeTexNoise")
    node_noise.inputs["Scale"].default_value = 110.0
    node_bump = nodes.new(type="ShaderNodeBump")
    node_bump.inputs["Strength"].default_value = 0.05

    links.new(node_attr.outputs["Color"], node_bsdf.inputs["Base Color"])
    links.new(node_noise.outputs["Factor"], node_bump.inputs["Height"])
    links.new(node_bump.outputs["Normal"], node_bsdf.inputs["Normal"])

    node_bsdf.inputs["Roughness"].default_value = 0.85
    links.new(node_bsdf.outputs["BSDF"], node_out.inputs["Surface"])
    materials["body"] = mat_body

    # 2. Dark Feathers (Wings / Back / Tail)
    mat_dark = bpy.data.materials.new(name="Mat_Dark_Feather")
    mat_dark.use_nodes = True
    nodes_d = mat_dark.node_tree.nodes
    links_d = mat_dark.node_tree.links
    nodes_d.clear()

    out_d = nodes_d.new(type="ShaderNodeOutputMaterial")
    bsdf_d = nodes_d.new(type="ShaderNodeBsdfPrincipled")
    bsdf_d.inputs["Base Color"].default_value = (0.08, 0.09, 0.11, 1.0)
    bsdf_d.inputs["Roughness"].default_value = 0.65

    noise_d = nodes_d.new(type="ShaderNodeTexNoise")
    noise_d.inputs["Scale"].default_value = 140.0
    bump_d = nodes_d.new(type="ShaderNodeBump")
    bump_d.inputs["Strength"].default_value = 0.04
    links_d.new(noise_d.outputs["Factor"], bump_d.inputs["Height"])
    links_d.new(bump_d.outputs["Normal"], bsdf_d.inputs["Normal"])
    links_d.new(bsdf_d.outputs["BSDF"], out_d.inputs["Surface"])
    materials["dark_feather"] = mat_dark

    # 3. White Feather Highlights
    mat_white = bpy.data.materials.new(name="Mat_White_Feather")
    mat_white.use_nodes = True
    bsdf_w = mat_white.node_tree.nodes.get("Principled BSDF")
    bsdf_w.inputs["Base Color"].default_value = (0.92, 0.94, 0.96, 1.0)
    bsdf_w.inputs["Roughness"].default_value = 0.70
    materials["white_feather"] = mat_white

    # 4. Salmon Pink Beak
    mat_beak = bpy.data.materials.new(name="Mat_Salmon_Beak")
    mat_beak.use_nodes = True
    bsdf_b = mat_beak.node_tree.nodes.get("Principled BSDF")
    bsdf_b.inputs["Base Color"].default_value = (0.95, 0.42, 0.35, 1.0)
    bsdf_b.inputs["Roughness"].default_value = 0.30
    materials["beak"] = mat_beak

    # 5. Orange-Red Feet / Legs
    mat_feet = bpy.data.materials.new(name="Mat_OrangeRed_Feet")
    mat_feet.use_nodes = True
    bsdf_f = mat_feet.node_tree.nodes.get("Principled BSDF")
    bsdf_f.inputs["Base Color"].default_value = (0.95, 0.22, 0.05, 1.0)
    bsdf_f.inputs["Roughness"].default_value = 0.40
    materials["feet"] = mat_feet

    # 6. Claws
    mat_claw = bpy.data.materials.new(name="Mat_Dark_Claw")
    mat_claw.use_nodes = True
    bsdf_c = mat_claw.node_tree.nodes.get("Principled BSDF")
    bsdf_c.inputs["Base Color"].default_value = (0.04, 0.04, 0.05, 1.0)
    bsdf_c.inputs["Roughness"].default_value = 0.35
    materials["claw"] = mat_claw

    # 7. Eye
    mat_eye = bpy.data.materials.new(name="Mat_Black_Eye")
    mat_eye.use_nodes = True
    bsdf_e = mat_eye.node_tree.nodes.get("Principled BSDF")
    bsdf_e.inputs["Base Color"].default_value = (0.01, 0.01, 0.01, 1.0)
    bsdf_e.inputs["Roughness"].default_value = 0.05
    materials["eye"] = mat_eye

    return materials

MATERIALS = create_materials()

# ---------------------------------------------------------
# Feather Mesh Generator
# ---------------------------------------------------------
def create_feather_mesh(name, length=0.18, width=0.038, curve=0.012):
    bm = bmesh.new()
    steps = 8
    verts_left, verts_right, verts_center = [], [], []

    for i in range(steps + 1):
        t = i / steps
        y = t * length

        if t < 0.15:
            w = (t / 0.15) * width * 0.6
        elif t < 0.75:
            w = width * (0.6 + 0.4 * math.sin((t - 0.15) / 0.6 * math.pi / 2))
        else:
            w = width * math.cos((t - 0.75) / 0.25 * math.pi / 2)

        z = -curve * (t ** 1.6)

        v_c = bm.verts.new((0, y, z))
        v_l = bm.verts.new((-w * 0.5, y, z - 0.001))
        v_r = bm.verts.new((w * 0.5, y, z - 0.001))

        verts_center.append(v_c)
        verts_left.append(v_l)
        verts_right.append(v_r)

    bm.verts.ensure_lookup_table()

    for i in range(steps):
        bm.faces.new((verts_center[i], verts_left[i], verts_left[i + 1], verts_center[i + 1]))
        bm.faces.new((verts_center[i + 1], verts_right[i + 1], verts_right[i], verts_center[i]))

    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()

    obj = bpy.data.objects.new(name, mesh)
    for p in mesh.polygons:
        p.use_smooth = True
    return obj

# ---------------------------------------------------------
# Anatomic Bird Body Generation
# ---------------------------------------------------------
def build_bird_body(materials):
    # Base sphere centered at bird body center of mass
    bpy.ops.mesh.primitive_uv_sphere_add(
        segments=36, ring_count=28, radius=0.28, location=(0, 0, 0.60)
    )
    body = bpy.context.active_object
    body.name = "Bird_Body"
    mesh = body.data

    # Shape bird anatomical contours: head, neck, plump chest, sloped back, rump
    for v in mesh.vertices:
        x, y, z = v.co
        rel_z = z - 0.60

        # Head section (upper)
        if rel_z > 0.15:
            h_factor = (rel_z - 0.15) / 0.13
            y += h_factor * 0.08  # head sits slightly forward
            x *= 0.78  # sleeker head width
            z_val = 0.60 + rel_z * 1.1

        # Neck transition
        elif 0.04 < rel_z <= 0.15:
            n_factor = (rel_z - 0.04) / 0.11
            y += n_factor * 0.04
            x *= 0.88 + 0.12 * (1.0 - n_factor)
            z_val = 0.60 + rel_z * 1.05

        # Main torso, plump chest & belly
        else:
            z_val = 0.60 + rel_z * 1.18

            # Plump forward chest expansion
            if y > -0.05 and rel_z > -0.15:
                chest_push = math.cos((rel_z + 0.02) * 4.5) * 0.075
                y += max(0.0, chest_push)

            # Rump / back tapering backwards into tail base
            if y < 0.0:
                rump_taper = max(0.0, -y) * 0.35
                if rel_z < 0.0:
                    y -= (0.15 - rel_z) * 0.22  # extend tail base backwards
                    z_val -= rump_taper * 0.2

            # Flank widening for wing seating
            if abs(rel_z) < 0.12:
                x *= 1.06

        v.co = Vector((x, y, z_val))

    # Apply Vertex Color Gradient (Pale Gray Head/Chest -> Dark Charcoal Back/Rump)
    color_layer = mesh.color_attributes.new(name="Color", type="FLOAT_COLOR", domain="POINT")
    pale_color = Vector((0.86, 0.88, 0.90))
    dark_color = Vector((0.10, 0.11, 0.13))

    for i, v in enumerate(mesh.vertices):
        co = v.co
        rel_z = co.z - 0.60

        chest_factor = max(0.0, co.y + 0.02) * max(0.0, 1.0 - abs(rel_z - 0.05) * 2.0)
        head_factor = max(0.0, rel_z - 0.08) * 2.5
        back_factor = max(0.0, -co.y) * 2.2 + max(0.0, -rel_z) * 0.9

        t = back_factor / (back_factor + chest_factor + head_factor + 0.0001)
        t = max(0.0, min(1.0, math.pow(t, 1.4)))

        col = pale_color.lerp(dark_color, t)
        color_layer.data[i].color = (col.x, col.y, col.z, 1.0)

    for poly in mesh.polygons:
        poly.use_smooth = True

    body.data.materials.append(materials["body"])

    bpy.context.view_layer.objects.active = body
    subsurf = body.modifiers.new(name="Subsurf", type="SUBSURF")
    subsurf.levels = 1
    subsurf.render_levels = 1
    bpy.ops.object.modifier_apply(modifier="Subsurf")

    return body

# ---------------------------------------------------------
# Beak & Eyes
# ---------------------------------------------------------
def build_beak(materials):
    bm = bmesh.new()
    u_steps = 10
    length = 0.095
    base_w = 0.038
    base_h = 0.035

    v_top, v_left, v_right, v_bot = [], [], [], []

    # Beak base embedded deep inside head (y = 0.15)
    for i in range(u_steps + 1):
        t = i / u_steps
        y = 0.15 + t * length

        w = base_w * math.pow(1.0 - t, 0.65)
        h = base_h * math.pow(1.0 - t, 0.75)

        # Slight downward curved tip (gull / shorebird culmen shape)
        z_drop = -0.018 * (t ** 1.8)
        z_c = 0.79 + z_drop

        v_top.append(bm.verts.new((0, y, z_c + h * 0.5)))
        v_left.append(bm.verts.new((-w * 0.5, y, z_c)))
        v_right.append(bm.verts.new((w * 0.5, y, z_c)))
        v_bot.append(bm.verts.new((0, y, z_c - h * 0.4)))

    bm.verts.ensure_lookup_table()

    for i in range(u_steps):
        bm.faces.new((v_top[i], v_left[i], v_left[i + 1], v_top[i + 1]))
        bm.faces.new((v_top[i], v_top[i + 1], v_right[i + 1], v_right[i]))
        bm.faces.new((v_bot[i], v_bot[i + 1], v_left[i + 1], v_left[i]))
        bm.faces.new((v_bot[i], v_right[i], v_right[i + 1], v_bot[i + 1]))

    mesh = bpy.data.meshes.new("Beak_Mesh")
    bm.to_mesh(mesh)
    bm.free()

    beak_obj = bpy.data.objects.new("Bird_Beak", mesh)
    beak_obj.data.materials.append(materials["beak"])
    for p in mesh.polygons:
        p.use_smooth = True
    return beak_obj

def build_eyes(materials):
    eyes = []
    for side in [-1, 1]:
        bpy.ops.mesh.primitive_uv_sphere_add(
            segments=16, ring_count=12, radius=0.016, location=(side * 0.068, 0.135, 0.795)
        )
        eye = bpy.context.active_object
        eye.name = f"Eye_{'R' if side > 0 else 'L'}"
        eye.data.materials.append(materials["eye"])
        for p in eye.data.polygons:
            p.use_smooth = True
        eyes.append(eye)
    return eyes

# ---------------------------------------------------------
# Integrated Folded Wings & Tail
# ---------------------------------------------------------
def build_wings(materials):
    wing_objects = []

    for side in [-1, 1]:
        # Solid Wing Mantle / Base Core (Prevents floating gaps, anchors feathers)
        bm_core = bmesh.new()
        core_steps = 8
        v_ring_top, v_ring_bot = [], []

        for i in range(core_steps + 1):
            t = i / core_steps
            # Mantle curves tightly around body flank
            y = 0.12 - t * 0.32
            x = side * (0.16 + 0.04 * math.sin(t * math.pi) - t * 0.05)
            z = 0.68 - t * 0.14

            thick = 0.025 * (1.0 - t * 0.5)
            v_ring_top.append(bm_core.verts.new((x, y, z + thick)))
            v_ring_bot.append(bm_core.verts.new((x - side * 0.01, y, z - thick)))

        bm_core.verts.ensure_lookup_table()
        for i in range(core_steps):
            bm_core.faces.new((v_ring_top[i], v_ring_top[i + 1], v_ring_bot[i + 1], v_ring_bot[i]))

        m_core = bpy.data.meshes.new(f"Wing_Mantle_{side}")
        bm_core.to_mesh(m_core)
        bm_core.free()

        core_obj = bpy.data.objects.new(f"Wing_Mantle_{'R' if side > 0 else 'L'}", m_core)
        core_obj.data.materials.append(materials["dark_feather"])
        for p in m_core.polygons:
            p.use_smooth = True
        wing_objects.append(core_obj)

        # 1. Primary Feathers (Long low outer flight feathers)
        for i in range(8):
            t = i / 7.0
            # Root coordinates placed DEEP inside body/mantle mass (x ~ 0.10, y ~ 0.01 to -0.12)
            x_root = side * (0.12 - t * 0.03)
            y_root = 0.02 - t * 0.14
            z_root = 0.64 - t * 0.06

            f_obj = create_feather_mesh(
                f"Primary_{i}_{side}", length=0.24 - t * 0.02, width=0.034, curve=0.012
            )
            f_obj.location = (x_root, y_root, z_root)
            f_obj.rotation_euler = (
                math.radians(-110 - t * 2),
                math.radians(side * (10 + t * 3)),
                math.radians(side * (-12 + t * 5)),
            )
            f_obj.data.materials.append(materials["dark_feather"])
            wing_objects.append(f_obj)

        # 2. Secondary Feathers (Middle fold layer)
        for i in range(8):
            t = i / 7.0
            x_root = side * (0.13 - t * 0.025)
            y_root = 0.07 - t * 0.14
            z_root = 0.67 - t * 0.05

            f_obj = create_feather_mesh(
                f"Secondary_{i}_{side}", length=0.16 - t * 0.015, width=0.035, curve=0.009
            )
            f_obj.location = (x_root, y_root, z_root)
            f_obj.rotation_euler = (
                math.radians(-104),
                math.radians(side * 12),
                math.radians(side * -8),
            )

            # Scattered white feather highlights across dark wings
            if i in (2, 5):
                f_obj.data.materials.append(materials["white_feather"])
            else:
                f_obj.data.materials.append(materials["dark_feather"])
            wing_objects.append(f_obj)

        # 3. Wing Coverts (Upper shoulder feather rows)
        for row in range(2):
            count = 7
            for i in range(count):
                t = i / (count - 1)
                x_root = side * (0.11 + row * 0.02 - t * 0.03)
                y_root = 0.11 - row * 0.05 - t * 0.10
                z_root = 0.70 - row * 0.03 - t * 0.05

                f_obj = create_feather_mesh(
                    f"Covert_{row}_{i}_{side}", length=0.10 - row * 0.015, width=0.032, curve=0.006
                )
                f_obj.location = (x_root, y_root, z_root)
                f_obj.rotation_euler = (
                    math.radians(-96),
                    math.radians(side * (14 - row * 3)),
                    math.radians(side * -6),
                )

                if (row == 0 and i in (1, 4)) or (row == 1 and i in (2, 5)):
                    f_obj.data.materials.append(materials["white_feather"])
                else:
                    f_obj.data.materials.append(materials["dark_feather"])
                wing_objects.append(f_obj)

    return wing_objects

def build_tail(materials):
    tail_feathers = []
    num_feathers = 10

    for i in range(num_feathers):
        t = (i - (num_feathers - 1) / 2.0) / ((num_feathers - 1) / 2.0)
        # Root points placed DEEP inside lower body rump (y_root = -0.12, z_root = 0.54)
        x_root = t * 0.035
        y_root = -0.12 - abs(t) * 0.01
        z_root = 0.54 - abs(t) * 0.008

        f_obj = create_feather_mesh(
            f"Tail_{i}", length=0.28 - abs(t) * 0.02, width=0.038, curve=0.006
        )
        f_obj.location = (x_root, y_root, z_root)
        f_obj.rotation_euler = (
            math.radians(-114),
            math.radians(t * 7),
            math.radians(t * 8),
        )
        f_obj.data.materials.append(materials["dark_feather"])
        tail_feathers.append(f_obj)

    return tail_feathers

# ---------------------------------------------------------
# Legs & Feet (Continuous Attached Geometry)
# ---------------------------------------------------------
def build_legs_and_feet(materials):
    objects = []

    for side in [-1, 1]:
        leg_x = side * 0.075
        thigh_center = Vector((leg_x, -0.01, 0.42))
        knee_pos = Vector((leg_x, -0.01, 0.35))
        ankle_pos = Vector((leg_x, 0.02, 0.12))

        # 1. Thigh Plume (Feathered base connecting directly into body belly)
        bpy.ops.mesh.primitive_cylinder_add(
            radius=0.032,
            depth=0.14,
            location=thigh_center,
            rotation=(math.radians(12), 0, 0),
        )
        thigh = bpy.context.active_object
        thigh.name = f"Thigh_{'R' if side > 0 else 'L'}"
        thigh.data.materials.append(materials["body"])
        for p in thigh.data.polygons:
            p.use_smooth = True
        objects.append(thigh)

        # 2. Tarsus (Bare Leg - Orange Red)
        bm = bmesh.new()
        tarsus_steps = 10
        v_rings = []
        vec_leg = ankle_pos - knee_pos

        for i in range(tarsus_steps + 1):
            t = i / tarsus_steps
            pos = knee_pos + vec_leg * t
            r = 0.011 * (1.0 + 0.12 * math.sin(t * math.pi * 8))

            ring = []
            for j in range(8):
                angle = j * 2 * math.pi / 8
                ring.append(bm.verts.new((pos.x + r * math.cos(angle), pos.y + r * math.sin(angle), pos.z)))
            v_rings.append(ring)

        bm.verts.ensure_lookup_table()
        for i in range(tarsus_steps):
            for j in range(8):
                bm.faces.new((v_rings[i][j], v_rings[i][(j + 1) % 8], v_rings[i + 1][(j + 1) % 8], v_rings[i + 1][j]))

        t_mesh = bpy.data.meshes.new(f"Tarsus_Mesh_{side}")
        bm.to_mesh(t_mesh)
        bm.free()

        tarsus_obj = bpy.data.objects.new(f"Tarsus_{'R' if side > 0 else 'L'}", t_mesh)
        tarsus_obj.data.materials.append(materials["feet"])
        for p in t_mesh.polygons:
            p.use_smooth = True
        objects.append(tarsus_obj)

        # 3. Toes & Claws (Directly branching from ankle position)
        toe_defs = [
            (0.0, 0.10, "Middle"),
            (-32.0 * side, 0.085, "Inner"),
            (32.0 * side, 0.085, "Outer"),
            (180.0, 0.065, "Back"),
        ]

        for angle_deg, toe_len, t_name in toe_defs:
            angle_rad = math.radians(angle_deg)
            dir_x, dir_y = math.sin(angle_rad), math.cos(angle_rad)

            bm_toe = bmesh.new()
            toe_steps = 6
            v_prev = None

            # Toe body starting inside ankle pos
            for i in range(toe_steps + 1):
                t = i / toe_steps
                dist = t * toe_len

                cz = ankle_pos.z * (1.0 - math.pow(t, 0.5)) + 0.008
                cx = ankle_pos.x + dir_x * dist
                cy = ankle_pos.y + dir_y * dist

                j_swell = 1.0 + 0.20 * math.sin(t * math.pi * 2.5) if 0 < t < 1 else 1.0
                r_toe = 0.0085 * (1.0 - 0.28 * t) * j_swell

                ring = []
                for j in range(6):
                    a = j * 2 * math.pi / 6
                    px = -dir_y * math.cos(a) * r_toe
                    py = dir_x * math.cos(a) * r_toe
                    pz = math.sin(a) * r_toe
                    ring.append(bm_toe.verts.new((cx + px, cy + py, cz + pz)))

                if v_prev:
                    for j in range(6):
                        f = bm_toe.faces.new((v_prev[j], v_prev[(j + 1) % 6], ring[(j + 1) % 6], ring[j]))
                        f.material_index = 0
                v_prev = ring

            # Curved Claw tip attached continuously to toe tip
            claw_steps = 4
            tip_x = ankle_pos.x + dir_x * toe_len
            tip_y = ankle_pos.y + dir_y * toe_len
            tip_z = 0.008
            claw_len = 0.026

            v_claw_prev = v_prev
            for i in range(1, claw_steps + 1):
                t = i / claw_steps
                dist = t * claw_len

                cz = tip_z - 0.008 * (t ** 1.5)
                cx = tip_x + dir_x * dist * 0.85
                cy = tip_y + dir_y * dist * 0.85
                r_claw = 0.0055 * ((1.0 - t) ** 1.2) if t < 1.0 else 0.0005

                ring = []
                for j in range(6):
                    a = j * 2 * math.pi / 6
                    px = -dir_y * math.cos(a) * r_claw
                    py = dir_x * math.cos(a) * r_claw
                    pz = math.sin(a) * r_claw
                    ring.append(bm_toe.verts.new((cx + px, cy + py, cz + pz)))

                for j in range(6):
                    f = bm_toe.faces.new((v_claw_prev[j], v_claw_prev[(j + 1) % 6], ring[(j + 1) % 6], ring[j]))
                    f.material_index = 1
                v_claw_prev = ring

            m_toe = bpy.data.meshes.new(f"Toe_{t_name}_{side}")
            bm_toe.to_mesh(m_toe)
            bm_toe.free()

            toe_obj = bpy.data.objects.new(f"Toe_{t_name}_{'R' if side > 0 else 'L'}", m_toe)
            toe_obj.data.materials.append(materials["feet"])
            toe_obj.data.materials.append(materials["claw"])

            for p in m_toe.polygons:
                p.use_smooth = True
            objects.append(toe_obj)

    return objects

# ---------------------------------------------------------
# Main Construction Pipeline
# ---------------------------------------------------------
def construct_perching_bird():
    created_objects = []

    # 1. Primary body shape
    body = build_bird_body(MATERIALS)
    created_objects.append(body)

    # 2. Beak & Eyes
    beak = build_beak(MATERIALS)
    created_objects.append(beak)

    eyes = build_eyes(MATERIALS)
    created_objects.extend(eyes)

    # 3. Wings & Tail
    wings = build_wings(MATERIALS)
    created_objects.extend(wings)

    tail = build_tail(MATERIALS)
    created_objects.extend(tail)

    # 4. Legs, Feet & Claws
    legs_feet = build_legs_and_feet(MATERIALS)
    created_objects.extend(legs_feet)

    # Link all objects to current scene collection
    collection = bpy.context.collection
    for obj in created_objects:
        if obj.name not in collection.objects:
            collection.objects.link(obj)

    # Join into unified 3D model
    bpy.ops.object.select_all(action="DESELECT")
    for obj in created_objects:
        obj.select_set(True)

    bpy.context.view_layer.objects.active = body
    bpy.ops.object.join()

    final_bird = bpy.context.active_object
    final_bird.name = "Perching_Bird"

    # Position origin cleanly at the median center of the model
    bpy.ops.object.origin_set(type="ORIGIN_GEOMETRY", center="MEDIAN")

construct_perching_bird()
