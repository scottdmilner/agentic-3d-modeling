import math
import random
import bmesh
import bpy
from mathutils import Vector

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
    node_noise.inputs["Scale"].default_value = 90.0
    node_bump = nodes.new(type="ShaderNodeBump")
    node_bump.inputs["Strength"].default_value = 0.04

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
    bsdf_d.inputs["Base Color"].default_value = (0.09, 0.10, 0.12, 1.0)
    bsdf_d.inputs["Roughness"].default_value = 0.65

    noise_d = nodes_d.new(type="ShaderNodeTexNoise")
    noise_d.inputs["Scale"].default_value = 120.0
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
# Anatomical Bird Body Generation (Lofted Curves)
# ---------------------------------------------------------
def build_bird_body(materials):
    bm = bmesh.new()

    # Define anatomical cross sections along Z height (z, center_y, rx, ry_front, ry_back)
    sections = [
        (0.22, -0.04, 0.03, 0.03, 0.03),   # Vent bottom cap
        (0.28, -0.03, 0.08, 0.07, 0.08),   # Lower belly
        (0.36, -0.01, 0.13, 0.13, 0.14),   # Belly / Lower chest
        (0.46,  0.01, 0.15, 0.16, 0.17),   # Mid breast (widest point)
        (0.55,  0.03, 0.13, 0.14, 0.15),   # Upper chest / mantle base
        (0.62,  0.05, 0.095, 0.09, 0.09),  # Neck transition
        (0.68,  0.07, 0.082, 0.085, 0.08), # Head center / throat
        (0.74,  0.06, 0.065, 0.065, 0.06), # Crown
        (0.77,  0.05, 0.02, 0.02, 0.02),   # Head top cap
    ]

    n_radial = 24
    rings = []

    for z, cy, rx, ry_f, ry_b in sections:
        ring = []
        for j in range(n_radial):
            angle = j * 2.0 * math.pi / n_radial
            sin_a = math.sin(angle)
            cos_a = math.cos(angle)

            x = rx * sin_a
            ry = ry_f if cos_a >= 0 else ry_b
            y = cy + ry * cos_a

            v = bm.verts.new((x, y, z))
            ring.append(v)
        rings.append(ring)

    bm.verts.ensure_lookup_table()

    # Create quad faces between rings
    for i in range(len(sections) - 1):
        r1 = rings[i]
        r2 = rings[i + 1]
        for j in range(n_radial):
            j_next = (j + 1) % n_radial
            bm.faces.new((r1[j], r1[j_next], r2[j_next], r2[j]))

    # Cap bottom and top
    bm.faces.new(rings[0])
    bm.faces.new(reversed(rings[-1]))

    mesh = bpy.data.meshes.new("Body_Mesh")
    bm.to_mesh(mesh)
    bm.free()

    body = bpy.data.objects.new("Bird_Body", mesh)

    # Vertex Color Gradient (Pale Gray Head/Chest -> Dark Charcoal Back)
    color_layer = mesh.color_attributes.new(name="Color", type="FLOAT_COLOR", domain="POINT")
    pale_color = Vector((0.86, 0.88, 0.90))
    dark_color = Vector((0.11, 0.12, 0.14))

    for i, v in enumerate(mesh.vertices):
        co = v.co
        back_t = max(0.0, -co.y + 0.02) * 2.5 + max(0.0, 0.60 - co.z) * 1.0
        head_t = max(0.0, co.z - 0.64) * 2.0
        chest_t = max(0.0, co.y - 0.02) * 2.5

        t = back_t / (back_t + chest_t + head_t + 0.0001)
        t = max(0.0, min(1.0, math.pow(t, 1.3)))

        col = pale_color.lerp(dark_color, t)
        color_layer.data[i].color = (col.x, col.y, col.z, 1.0)

    for p in mesh.polygons:
        p.use_smooth = True

    body.data.materials.append(materials["body"])

    bpy.context.collection.objects.link(body)
    bpy.context.view_layer.objects.active = body
    subsurf = body.modifiers.new(name="Subsurf", type="SUBSURF")
    subsurf.levels = 2
    subsurf.render_levels = 2
    bpy.ops.object.modifier_apply(modifier="Subsurf")

    return body

# ---------------------------------------------------------
# Prominent Salmon-Pink Beak & Eyes
# ---------------------------------------------------------
def build_beak(materials):
    bm = bmesh.new()
    u_steps = 10
    v_top, v_left, v_right, v_bot = [], [], [], []

    base_w = 0.048
    base_h = 0.046

    for i in range(u_steps + 1):
        t = i / u_steps
        y = 0.12 + t * 0.105

        w = base_w * (1.0 - math.pow(t, 0.8))
        h = base_h * (1.0 - math.pow(t, 0.9))

        z_c = 0.665 - 0.035 * (t ** 1.5)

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
            segments=20, ring_count=16, radius=0.020, location=(side * 0.064, 0.115, 0.672)
        )
        eye = bpy.context.active_object
        eye.name = f"Eye_{'R' if side > 0 else 'L'}"
        eye.data.materials.append(materials["eye"])
        for p in eye.data.polygons:
            p.use_smooth = True
        eyes.append(eye)
    return eyes

# ---------------------------------------------------------
# Folded Wings Resting Flat Against Torso & Tail
# ---------------------------------------------------------
def build_wing(side, materials):
    bm = bmesh.new()
    steps = 12
    v_rings = []

    # Main folded wing shape sweeping back along the body flank, hugged tightly to torso
    for i in range(steps + 1):
        t = i / steps
        # Center path following body curvature closely
        x = side * (0.135 - 0.09 * t)
        y = 0.06 - 0.38 * t
        z = 0.55 - 0.19 * t

        # Cross-section: thin laterally against body flank, taller vertically along torso
        thickness = 0.020 * (1.0 - 0.55 * t)
        height = 0.085 * (1.0 - 0.60 * t)

        ring = []
        n_pts = 12
        for j in range(n_pts):
            angle = j * 2.0 * math.pi / n_pts
            cos_a = math.cos(angle)
            sin_a = math.sin(angle)

            # Outer surface is convex; inner surface towards body is flatter
            if cos_a > 0:
                dx = side * cos_a * thickness
            else:
                dx = side * cos_a * thickness * 0.4

            dz = sin_a * height * 0.5
            dy = -sin_a * height * 0.15

            v = bm.verts.new((x + dx, y + dy, z + dz))
            ring.append(v)
        v_rings.append(ring)

    bm.verts.ensure_lookup_table()

    for i in range(steps):
        r1 = v_rings[i]
        r2 = v_rings[i + 1]
        for j in range(12):
            j_next = (j + 1) % 12
            bm.faces.new((r1[j], r1[j_next], r2[j_next], r2[j]))

    bm.faces.new(reversed(v_rings[0]))
    bm.faces.new(v_rings[-1])

    # Primary flight feather tips resting folded over lower back/rump
    for f in range(5):
        ft = f / 4.0
        fx = side * (0.042 - 0.008 * ft)
        fy = -0.33 - 0.05 * ft
        fz = 0.35 - 0.025 * ft

        f_verts = [
            bm.verts.new((fx + side * 0.004, fy + 0.06, fz + 0.015)),
            bm.verts.new((fx - side * 0.004, fy + 0.06, fz + 0.015)),
            bm.verts.new((fx - side * 0.004, fy - 0.05, fz - 0.010)),
            bm.verts.new((fx + side * 0.004, fy - 0.05, fz - 0.010)),
        ]
        bm.faces.new(f_verts)

    mesh = bpy.data.meshes.new(f"Wing_Mesh_{side}")
    bm.to_mesh(mesh)
    bm.free()

    wing_obj = bpy.data.objects.new(f"Wing_{'R' if side > 0 else 'L'}", mesh)
    wing_obj.data.materials.append(materials["dark_feather"])

    for p in mesh.polygons:
        p.use_smooth = True

    return wing_obj

def build_wing_highlights(side, materials):
    highlights = []
    # Scatter white covert feather patches across folded wing surface
    covert_configs = [
        (0.10, 0.06, 0.022),
        (0.30, 0.06, 0.022),
        (0.50, 0.07, 0.024),
        (0.70, 0.07, 0.024),
    ]
    for i, (t_val, flen, fw) in enumerate(covert_configs):
        bm = bmesh.new()
        cx = side * (0.135 - 0.09 * t_val + 0.015)
        cy = 0.06 - 0.38 * t_val
        cz = 0.55 - 0.19 * t_val

        v1 = bm.verts.new((cx + side * 0.002, cy, cz + fw * 0.6))
        v2 = bm.verts.new((cx + side * 0.003, cy - flen * 0.5, cz))
        v3 = bm.verts.new((cx + side * 0.002, cy - flen, cz - fw * 0.6))
        v4 = bm.verts.new((cx + side * 0.001, cy - flen * 0.5, cz + fw * 0.4))
        bm.faces.new((v1, v2, v3, v4))

        m = bpy.data.meshes.new(f"White_Covert_{i}_{side}")
        bm.to_mesh(m)
        bm.free()

        obj = bpy.data.objects.new(f"White_Covert_{i}_{'R' if side > 0 else 'L'}", m)
        obj.data.materials.append(materials["white_feather"])
        for p in m.polygons:
            p.use_smooth = True
        highlights.append(obj)
    return highlights

def build_tail(materials):
    bm = bmesh.new()
    num_feathers = 8

    for i in range(num_feathers):
        t = (i - (num_feathers - 1) / 2.0) / ((num_feathers - 1) / 2.0)

        x_base = t * 0.025
        y_base = -0.18
        z_base = 0.42

        x_tip = t * 0.065
        y_tip = -0.44
        z_tip = 0.32

        w = 0.024

        v1 = bm.verts.new((x_base - w * 0.5, y_base, z_base))
        v2 = bm.verts.new((x_base + w * 0.5, y_base, z_base))
        v3 = bm.verts.new((x_tip + w * 0.6, y_tip, z_tip))
        v4 = bm.verts.new((x_tip - w * 0.6, y_tip, z_tip))

        bm.faces.new((v1, v2, v3, v4))

    mesh = bpy.data.meshes.new("Tail_Mesh")
    bm.to_mesh(mesh)
    bm.free()

    tail_obj = bpy.data.objects.new("Bird_Tail", mesh)
    tail_obj.data.materials.append(materials["dark_feather"])
    for p in mesh.polygons:
        p.use_smooth = True
    return tail_obj

# ---------------------------------------------------------
# Orange-Red Feet & Clawed Toes
# ---------------------------------------------------------
def build_legs_and_feet(materials):
    objects = []

    for side in [-1, 1]:
        leg_x = side * 0.065

        # Thigh plume (Feathered base attached directly to belly)
        bpy.ops.mesh.primitive_cylinder_add(
            radius=0.032,
            depth=0.12,
            location=(leg_x, -0.01, 0.28),
            rotation=(math.radians(10), 0, 0),
        )
        thigh = bpy.context.active_object
        thigh.name = f"Thigh_{'R' if side > 0 else 'L'}"
        thigh.data.materials.append(materials["body"])
        for p in thigh.data.polygons:
            p.use_smooth = True
        objects.append(thigh)

        # Tarsus (Bare orange-red leg)
        knee_pos = Vector((leg_x, -0.01, 0.24))
        ankle_pos = Vector((leg_x, 0.02, 0.09))

        bm = bmesh.new()
        steps = 8
        v_rings = []
        vec_leg = ankle_pos - knee_pos

        for i in range(steps + 1):
            t = i / steps
            pos = knee_pos + vec_leg * t
            r = 0.010 * (1.0 + 0.1 * math.sin(t * math.pi * 6))

            ring = []
            for j in range(8):
                angle = j * 2 * math.pi / 8
                ring.append(bm.verts.new((pos.x + r * math.cos(angle), pos.y + r * math.sin(angle), pos.z)))
            v_rings.append(ring)

        bm.verts.ensure_lookup_table()
        for i in range(steps):
            for j in range(8):
                bm.faces.new((v_rings[i][j], v_rings[i][(j + 1) % 8], v_rings[i + 1][(j + 1) % 8], v_rings[i + 1][j]))

        m_tarsus = bpy.data.meshes.new(f"Tarsus_{side}")
        bm.to_mesh(m_tarsus)
        bm.free()

        tarsus_obj = bpy.data.objects.new(f"Tarsus_{'R' if side > 0 else 'L'}", m_tarsus)
        tarsus_obj.data.materials.append(materials["feet"])
        for p in m_tarsus.polygons:
            p.use_smooth = True
        objects.append(tarsus_obj)

        # Toes & Claws (3 Front, 1 Back)
        toe_defs = [
            (0.0, 0.095, "Middle"),
            (-30.0 * side, 0.08, "Inner"),
            (30.0 * side, 0.08, "Outer"),
            (180.0, 0.06, "Back"),
        ]

        for angle_deg, toe_len, t_name in toe_defs:
            angle_rad = math.radians(angle_deg)
            dir_x, dir_y = math.sin(angle_rad), math.cos(angle_rad)

            bm_toe = bmesh.new()
            toe_steps = 5
            v_prev = None

            for i in range(toe_steps + 1):
                t = i / toe_steps
                dist = t * toe_len

                cz = ankle_pos.z * (1.0 - math.pow(t, 0.6)) + 0.006
                cx = ankle_pos.x + dir_x * dist
                cy = ankle_pos.y + dir_y * dist

                r_toe = 0.008 * (1.0 - 0.25 * t)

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

            # Curved Dark Claw Tip
            claw_len = 0.022
            tip_x = ankle_pos.x + dir_x * toe_len
            tip_y = ankle_pos.y + dir_y * toe_len
            tip_z = 0.006

            v_claw_prev = v_prev
            for i in range(1, 4):
                t = i / 3.0
                dist = t * claw_len
                cz = tip_z - 0.006 * (t ** 1.5)
                cx = tip_x + dir_x * dist
                cy = tip_y + dir_y * dist
                r_claw = 0.005 * (1.0 - t)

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

    # 1. Main body
    body = build_bird_body(MATERIALS)
    created_objects.append(body)

    # 2. Beak & Eyes
    beak = build_beak(MATERIALS)
    created_objects.append(beak)

    eyes = build_eyes(MATERIALS)
    created_objects.extend(eyes)

    # 3. Wings & Tail
    for side in [-1, 1]:
        wing = build_wing(side, MATERIALS)
        created_objects.append(wing)
        highlights = build_wing_highlights(side, MATERIALS)
        created_objects.extend(highlights)

    tail = build_tail(MATERIALS)
    created_objects.append(tail)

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

    # Set origin to geometry median center
    bpy.ops.object.origin_set(type="ORIGIN_GEOMETRY", center="MEDIAN")

construct_perching_bird()
