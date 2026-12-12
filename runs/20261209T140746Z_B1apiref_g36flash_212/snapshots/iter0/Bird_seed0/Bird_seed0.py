import math
import random
import bmesh
import bpy
from mathutils import Euler, Matrix, Vector

# --------------------------------------------------------------------
# Scene Reset
# --------------------------------------------------------------------
bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
scene.cursor.location = (0, 0, 0)


# --------------------------------------------------------------------
# Material Helper
# --------------------------------------------------------------------
def create_material(name, color, roughness=0.5, metallic=0.0):
    mat = bpy.data.materials.new(name=name)
    if mat.node_tree is None:
        mat.use_nodes = True
    nodes = mat.node_tree.nodes
    bsdf = nodes.get("Principled BSDF")
    if not bsdf:
        bsdf = nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.inputs["Base Color"].default_value = color
    bsdf.inputs["Roughness"].default_value = roughness
    bsdf.inputs["Metallic"].default_value = metallic
    return mat


mat_dark_feather = create_material(
    "DarkFeather", (0.12, 0.13, 0.15, 1.0), roughness=0.65
)
mat_black_feather = create_material(
    "BlackFeather", (0.04, 0.04, 0.05, 1.0), roughness=0.55
)
mat_light_feather = create_material(
    "LightFeather", (0.78, 0.80, 0.82, 1.0), roughness=0.65
)
mat_white_feather = create_material(
    "WhiteFeather", (0.96, 0.96, 0.98, 1.0), roughness=0.45
)
mat_salmon_beak = create_material(
    "SalmonBeak", (0.95, 0.45, 0.38, 1.0), roughness=0.30
)
mat_orange_feet = create_material(
    "OrangeFeet", (0.92, 0.28, 0.06, 1.0), roughness=0.40
)
mat_eye_black = create_material(
    "EyeBlack", (0.01, 0.01, 0.01, 1.0), roughness=0.10
)
mat_claw_dark = create_material(
    "ClawDark", (0.10, 0.09, 0.08, 1.0), roughness=0.35
)


# --------------------------------------------------------------------
# Feather Geometry Primitive
# --------------------------------------------------------------------
def create_feather_mesh(length=0.25, width=0.06, curve=0.02):
    bm = bmesh.new()
    steps = 8
    prev_center = prev_left = prev_right = None

    for i in range(steps + 1):
        t = i / steps
        y = t * length
        w = math.sin(t * math.pi) * width * 0.5
        z = math.sin(t * math.pi) * curve

        v_center = bm.verts.new((0, y, z))
        v_l = bm.verts.new((-w, y, z * 0.8))
        v_r = bm.verts.new((w, y, z * 0.8))

        if i > 0:
            bm.faces.new([prev_center, prev_left, v_l, v_center])
            bm.faces.new([prev_center, v_center, v_r, prev_right])

        prev_center, prev_left, prev_right = v_center, v_l, v_r

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    mesh = bpy.data.meshes.new("TempFeather")
    bm.to_mesh(mesh)
    bm.free()
    return mesh


# --------------------------------------------------------------------
# 1. Main Body Mesh (Plump torso, neck, head)
# --------------------------------------------------------------------
def build_bird_body():
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=48, v_segments=36, radius=1.0)

    for v in bm.verts:
        x, y, z = v.co.x, v.co.y, v.co.z
        new_z = 0.85 + z * 0.45

        if z < 0.5:
            r_scale = math.sqrt(max(0.05, 1.0 - z * z * 0.8))
            nx = x * 0.42 * r_scale
            ny = y * 0.52 * r_scale

            if y > 0:
                ny += 0.14 * math.cos(z * math.pi * 0.5)
            else:
                ny *= 0.90
                new_z += y * 0.10
        else:
            t = (z - 0.5) / 0.5
            if t < 0.4:
                r_factor = 0.32 - t * 0.20
            else:
                r_factor = 0.23

            nx = x * r_factor
            ny = y * r_factor + 0.08 * t
            new_z = 1.05 + t * 0.32

        v.co = Vector((nx, ny, new_z))

    # Dense feather micro-displacements on body surface
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    random.seed(42)
    for v in bm.verts:
        disp = 0.005 * math.sin(v.co.x * 35.0) * math.sin(v.co.z * 35.0)
        v.co += v.normal * disp

    mesh = bpy.data.meshes.new("BirdBodyMesh")
    bm.to_mesh(mesh)
    bm.free()

    obj = bpy.data.objects.new("BirdBody", mesh)
    bpy.context.collection.objects.link(obj)

    # Dual material assignment: pale gray head/chest, dark charcoal back
    obj.data.materials.append(mat_dark_feather)
    obj.data.materials.append(mat_light_feather)

    for poly in obj.data.polygons:
        poly.use_smooth = True
        center = Vector((0, 0, 0))
        for v_idx in poly.vertices:
            center += obj.data.vertices[v_idx].co
        center /= len(poly.vertices)

        if center.z > 1.15 or (center.y > -0.02 and center.z > 0.52):
            poly.material_index = 1
        else:
            poly.material_index = 0

    return obj


# --------------------------------------------------------------------
# 2. Beak (Salmon-pink, slightly curved)
# --------------------------------------------------------------------
def build_beak(mat_beak):
    bm = bmesh.new()
    rings = 10
    length = 0.17
    base_w = 0.075
    base_h = 0.075
    head_attach = Vector((0, 0.22, 1.25))

    # Upper mandible
    prev_ring = []
    for r in range(rings + 1):
        t = r / rings
        curve_z = -0.04 * (t**2.2)
        forward_y = t * length

        w = base_w * ((1.0 - t) ** 0.65) + 0.002
        h = base_h * ((1.0 - t) ** 0.75) + 0.002

        ring_verts = []
        num_pts = 8
        for i in range(num_pts):
            angle = i * (2.0 * math.pi / num_pts)
            px = math.cos(angle) * w * 0.5
            pz = math.sin(angle) * h * 0.5
            if pz > 0:
                pz *= 1.15

            v_pos = head_attach + Vector((px, forward_y, pz + curve_z))
            ring_verts.append(bm.verts.new(v_pos))

        if prev_ring:
            for i in range(num_pts):
                i_next = (i + 1) % num_pts
                bm.faces.new(
                    [
                        prev_ring[i],
                        prev_ring[i_next],
                        ring_verts[i_next],
                        ring_verts[i],
                    ]
                )

        prev_ring = ring_verts

    if prev_ring:
        bm.faces.new(prev_ring)

    # Lower mandible
    prev_ring_l = []
    head_attach_l = Vector((0, 0.21, 1.225))
    length_l = 0.135
    for r in range(rings + 1):
        t = r / rings
        curve_z = -0.02 * (t**1.8)
        forward_y = t * length_l

        w = base_w * 0.85 * ((1.0 - t) ** 0.65) + 0.002
        h = base_h * 0.55 * ((1.0 - t) ** 0.75) + 0.002

        ring_verts = []
        num_pts = 8
        for i in range(num_pts):
            angle = i * (2.0 * math.pi / num_pts)
            px = math.cos(angle) * w * 0.5
            pz = math.sin(angle) * h * 0.5

            v_pos = head_attach_l + Vector((px, forward_y, pz + curve_z - 0.015))
            ring_verts.append(bm.verts.new(v_pos))

        if prev_ring_l:
            for i in range(num_pts):
                i_next = (i + 1) % num_pts
                bm.faces.new(
                    [
                        prev_ring_l[i],
                        prev_ring_l[i_next],
                        ring_verts[i_next],
                        ring_verts[i],
                    ]
                )

        prev_ring_l = ring_verts

    if prev_ring_l:
        bm.faces.new(prev_ring_l)

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    mesh = bpy.data.meshes.new("BeakMesh")
    bm.to_mesh(mesh)
    bm.free()

    obj = bpy.data.objects.new("Beak", mesh)
    bpy.context.collection.objects.link(obj)
    obj.data.materials.append(mat_beak)

    for p in obj.data.polygons:
        p.use_smooth = True

    return obj


# --------------------------------------------------------------------
# 3. Eyes & Eye Rings
# --------------------------------------------------------------------
def build_eyes(mat_eye, mat_ring):
    eyes_group = []
    for side in [-1, 1]:
        # Eyeball
        bm_eye = bmesh.new()
        bmesh.ops.create_uvsphere(bm_eye, u_segments=16, v_segments=16, radius=0.030)
        eye_mesh = bpy.data.meshes.new(f"EyeMesh_{'L' if side==-1 else 'R'}")
        bm_eye.to_mesh(eye_mesh)
        bm_eye.free()

        eye_obj = bpy.data.objects.new(f"Eye_{'L' if side==-1 else 'R'}", eye_mesh)
        eye_obj.location = (side * 0.138, 0.225, 1.27)
        bpy.context.collection.objects.link(eye_obj)
        eye_obj.data.materials.append(mat_eye)
        for p in eye_obj.data.polygons:
            p.use_smooth = True

        # Eye ring surrounding eyeball
        bm_ring = bmesh.new()
        bmesh.ops.create_uvsphere(bm_ring, u_segments=16, v_segments=12, radius=0.034)
        for v in bm_ring.verts:
            v.co.y *= 0.4
        ring_mesh = bpy.data.meshes.new(f"EyeRingMesh_{'L' if side==-1 else 'R'}")
        bm_ring.to_mesh(ring_mesh)
        bm_ring.free()

        ring_obj = bpy.data.objects.new(f"EyeRing_{'L' if side==-1 else 'R'}", ring_mesh)
        ring_obj.location = (side * 0.139, 0.225, 1.27)
        bpy.context.collection.objects.link(ring_obj)
        ring_obj.data.materials.append(mat_ring)
        for p in ring_obj.data.polygons:
            p.use_smooth = True

        eyes_group.extend([eye_obj, ring_obj])

    return eyes_group


# --------------------------------------------------------------------
# 4. Wings with Layered Feathers & White Highlights
# --------------------------------------------------------------------
def build_wings(mat_dark, mat_black, mat_white):
    wings_objs = []

    for side in [-1, 1]:
        # --- Main Primary & Secondary Feather Layer ---
        wing_bm = bmesh.new()

        num_primaries = 9
        for i in range(num_primaries):
            t = i / (num_primaries - 1)
            f_len = 0.48 - t * 0.10
            f_w = 0.055

            base_x = side * (0.23 - t * 0.015)
            base_y = 0.06 - t * 0.06
            base_z = 0.83 - t * 0.04

            rot_z = math.radians(-165 if side == -1 else 165) + side * t * 0.04
            rot_x = math.radians(-14 + t * 4)
            rot_y = math.radians(side * (12 - t * 3))

            rot_mat = Euler((rot_x, rot_y, rot_z)).to_matrix().to_4x4()
            trans_mat = Matrix.Translation((base_x, base_y, base_z))
            mat = trans_mat @ rot_mat

            mesh_f = create_feather_mesh(length=f_len, width=f_w, curve=0.015)
            v_map = {}
            for v in mesh_f.vertices:
                v_map[v.index] = wing_bm.verts.new(mat @ v.co)
            for f in mesh_f.polygons:
                wing_bm.faces.new([v_map[vi] for vi in f.vertices])
            bpy.data.meshes.remove(mesh_f)

        num_secondaries = 8
        for i in range(num_secondaries):
            t = i / (num_secondaries - 1)
            f_len = 0.33 - t * 0.04
            f_w = 0.05

            base_x = side * (0.25 - t * 0.02)
            base_y = 0.18 - t * 0.08
            base_z = 0.89 - t * 0.06

            rot_z = math.radians(-150 if side == -1 else 150)
            rot_x = math.radians(-18)
            rot_y = math.radians(side * 16)

            rot_mat = Euler((rot_x, rot_y, rot_z)).to_matrix().to_4x4()
            trans_mat = Matrix.Translation((base_x, base_y, base_z))
            mat = trans_mat @ rot_mat

            mesh_f = create_feather_mesh(length=f_len, width=f_w, curve=0.01)
            v_map = {}
            for v in mesh_f.vertices:
                v_map[v.index] = wing_bm.verts.new(mat @ v.co)
            for f in mesh_f.polygons:
                wing_bm.faces.new([v_map[vi] for vi in f.vertices])
            bpy.data.meshes.remove(mesh_f)

        bmesh.ops.recalc_face_normals(wing_bm, faces=wing_bm.faces[:])
        wing_mesh = bpy.data.meshes.new(f"WingMesh_{'L' if side==-1 else 'R'}")
        wing_bm.to_mesh(wing_mesh)
        wing_bm.free()

        wing_obj = bpy.data.objects.new(
            f"WingMain_{'L' if side==-1 else 'R'}", wing_mesh
        )
        bpy.context.collection.objects.link(wing_obj)
        wing_obj.data.materials.append(mat_dark)

        for p in wing_obj.data.polygons:
            p.use_smooth = True
        wings_objs.append(wing_obj)

        # --- White Highlight Covert Feathers ---
        hl_bm = bmesh.new()
        num_highlights = 14
        random.seed(101 + side)
        for i in range(num_highlights):
            u = i / (num_highlights - 1)
            hx = side * (0.235 + random.uniform(-0.02, 0.02))
            hy = 0.22 - u * 0.26 + random.uniform(-0.015, 0.015)
            hz = 0.93 - u * 0.13 + random.uniform(-0.015, 0.015)

            f_len = random.uniform(0.09, 0.14)
            f_w = random.uniform(0.03, 0.045)

            rot_z = math.radians(-155 if side == -1 else 155)
            rot_x = math.radians(-15 + random.uniform(-8, 8))
            rot_y = math.radians(side * 18)

            rot_mat = Euler((rot_x, rot_y, rot_z)).to_matrix().to_4x4()
            trans_mat = Matrix.Translation((hx, hy, hz))
            mat = trans_mat @ rot_mat

            mesh_f = create_feather_mesh(length=f_len, width=f_w, curve=0.008)
            v_map = {}
            for v in mesh_f.vertices:
                v_map[v.index] = hl_bm.verts.new(mat @ v.co)
            for f in mesh_f.polygons:
                hl_bm.faces.new([v_map[vi] for vi in f.vertices])
            bpy.data.meshes.remove(mesh_f)

        bmesh.ops.recalc_face_normals(hl_bm, faces=hl_bm.faces[:])
        hl_mesh = bpy.data.meshes.new(
            f"WingHighlightsMesh_{'L' if side==-1 else 'R'}"
        )
        hl_bm.to_mesh(hl_mesh)
        hl_bm.free()

        hl_obj = bpy.data.objects.new(
            f"WingHighlights_{'L' if side==-1 else 'R'}", hl_mesh
        )
        bpy.context.collection.objects.link(hl_obj)
        hl_obj.data.materials.append(mat_white)

        for p in hl_obj.data.polygons:
            p.use_smooth = True
        wings_objs.append(hl_obj)

    return wings_objs


# --------------------------------------------------------------------
# 5. Tail Feathers (Rectrices)
# --------------------------------------------------------------------
def build_tail(mat_dark):
    tail_bm = bmesh.new()
    num_feathers = 10

    for i in range(num_feathers):
        t = (i - (num_feathers - 1) / 2.0) / ((num_feathers - 1) / 2.0)
        f_len = 0.44 - abs(t) * 0.05
        f_w = 0.055

        angle_fan = t * math.radians(14)
        base_x = t * 0.055
        base_y = -0.32
        base_z = 0.68 - abs(t) * 0.015

        rot_x = math.radians(-32)
        rot_y = t * math.radians(5)
        rot_z = math.radians(180) + angle_fan

        rot_mat = Euler((rot_x, rot_y, rot_z)).to_matrix().to_4x4()
        trans_mat = Matrix.Translation((base_x, base_y, base_z))
        mat = trans_mat @ rot_mat

        mesh_f = create_feather_mesh(length=f_len, width=f_w, curve=0.01)
        v_map = {}
        for v in mesh_f.vertices:
            v_map[v.index] = tail_bm.verts.new(mat @ v.co)
        for f in mesh_f.polygons:
            tail_bm.faces.new([v_map[vi] for vi in f.vertices])
        bpy.data.meshes.remove(mesh_f)

    bmesh.ops.recalc_face_normals(tail_bm, faces=tail_bm.faces[:])
    mesh = bpy.data.meshes.new("TailMesh")
    tail_bm.to_mesh(mesh)
    tail_bm.free()

    obj = bpy.data.objects.new("Tail", mesh)
    bpy.context.collection.objects.link(obj)
    obj.data.materials.append(mat_dark)

    for p in obj.data.polygons:
        p.use_smooth = True

    return obj


# --------------------------------------------------------------------
# 6. Legs & Feet (Orange-red perching feet with claws)
# --------------------------------------------------------------------
def create_toe_bm(bm, start_pos, direction, length, num_knuckles=3):
    dir_vec = direction.normalized()
    up_vec = Vector((0, 0, 1))
    side_vec = dir_vec.cross(up_vec).normalized()
    if side_vec.length < 0.01:
        side_vec = Vector((1, 0, 0))
    actual_up = side_vec.cross(dir_vec).normalized()

    steps = 10
    prev_ring = []
    num_pts = 6

    for i in range(steps + 1):
        t = i / steps
        pos = start_pos + dir_vec * (t * length)
        pos.z -= 0.018 * (t**2)

        r = 0.014 * (1.0 - t * 0.35)
        bump = 0.004 * math.sin(t * num_knuckles * math.pi)
        if t < 0.88:
            r += max(0.0, bump)

        ring_verts = []
        for k in range(num_pts):
            a = k * (2.0 * math.pi / num_pts)
            offset = (side_vec * math.cos(a) + actual_up * math.sin(a)) * r
            ring_verts.append(bm.verts.new(pos + offset))

        if prev_ring:
            for k in range(num_pts):
                k_next = (k + 1) % num_pts
                bm.faces.new(
                    [
                        prev_ring[k],
                        prev_ring[k_next],
                        ring_verts[k_next],
                        ring_verts[k],
                    ]
                )

        prev_ring = ring_verts

    # Curved Talon / Claw at Tip
    claw_start = start_pos + dir_vec * length + Vector((0, 0, -0.015))
    claw_dir = (dir_vec + Vector((0, 0, -0.65))).normalized()
    claw_len = 0.042

    claw_prev = prev_ring
    claw_steps = 5
    for c in range(1, claw_steps + 1):
        ct = c / claw_steps
        c_pos = claw_start + claw_dir * (ct * claw_len) - Vector(
            (0, 0, 0.012 * (ct**2))
        )
        cr = 0.010 * (1.0 - ct)

        ring_verts = []
        for k in range(num_pts):
            a = k * (2.0 * math.pi / num_pts)
            offset = (side_vec * math.cos(a) + actual_up * math.sin(a)) * cr
            ring_verts.append(bm.verts.new(c_pos + offset))

        for k in range(num_pts):
            k_next = (k + 1) % num_pts
            bm.faces.new(
                [
                    claw_prev[k],
                    claw_prev[k_next],
                    ring_verts[k_next],
                    ring_verts[k],
                ]
            )

        claw_prev = ring_verts

    if claw_prev:
        bm.faces.new(claw_prev)


def build_legs_and_feet(mat_feet, mat_thigh, mat_claw):
    legs_objs = []

    for side in [-1, 1]:
        # Feathered Pantaloon Thigh
        thigh_bm = bmesh.new()
        bmesh.ops.create_cone(
            thigh_bm,
            cap_ends=True,
            segments=16,
            radius1=0.07,
            radius2=0.035,
            depth=0.18,
        )
        thigh_mesh = bpy.data.meshes.new(f"ThighMesh_{'L' if side==-1 else 'R'}")
        thigh_bm.to_mesh(thigh_mesh)
        thigh_bm.free()

        thigh_obj = bpy.data.objects.new(
            f"Thigh_{'L' if side==-1 else 'R'}", thigh_mesh
        )
        thigh_obj.location = (side * 0.12, 0.02, 0.42)
        thigh_obj.rotation_euler = (
            math.radians(15),
            math.radians(side * 8),
            0,
        )
        bpy.context.collection.objects.link(thigh_obj)
        thigh_obj.data.materials.append(mat_thigh)
        for p in thigh_obj.data.polygons:
            p.use_smooth = True
        legs_objs.append(thigh_obj)

        # Tarsus Leg and Perching Foot
        foot_bm = bmesh.new()
        knee_p = Vector((side * 0.12, 0.0, 0.35))
        ankle_p = Vector((side * 0.13, 0.02, 0.09))

        tarsus_dir = (ankle_p - knee_p).normalized()
        tarsus_len = (ankle_p - knee_p).length

        num_t_steps = 8
        prev_t_ring = []
        num_pts = 8
        for i in range(num_t_steps + 1):
            t = i / num_t_steps
            p = knee_p + tarsus_dir * (t * tarsus_len)
            r = 0.015 * (1.0 - t * 0.15)

            ring_verts = []
            for k in range(num_pts):
                a = k * (2.0 * math.pi / num_pts)
                px = math.cos(a) * r
                py = math.sin(a) * r
                ring_verts.append(foot_bm.verts.new(p + Vector((px, py, 0))))

            if prev_t_ring:
                for k in range(num_pts):
                    k_next = (k + 1) % num_pts
                    foot_bm.faces.new(
                        [
                            prev_t_ring[k],
                            prev_t_ring[k_next],
                            ring_verts[k_next],
                            ring_verts[k],
                        ]
                    )

            prev_t_ring = ring_verts

        # 4 Clawed Toes per Foot
        create_toe_bm(
            foot_bm,
            ankle_p,
            Vector((side * 0.05, 0.95, -0.2)),
            length=0.15,
            num_knuckles=3,
        )
        create_toe_bm(
            foot_bm,
            ankle_p,
            Vector((-side * 0.35, 0.85, -0.2)),
            length=0.12,
            num_knuckles=2,
        )
        create_toe_bm(
            foot_bm,
            ankle_p,
            Vector((side * 0.50, 0.80, -0.2)),
            length=0.13,
            num_knuckles=3,
        )
        create_toe_bm(
            foot_bm,
            ankle_p,
            Vector((-side * 0.05, -0.95, -0.2)),
            length=0.10,
            num_knuckles=2,
        )

        bmesh.ops.recalc_face_normals(foot_bm, faces=foot_bm.faces[:])
        foot_mesh = bpy.data.meshes.new(f"FootMesh_{'L' if side==-1 else 'R'}")
        foot_bm.to_mesh(foot_mesh)
        foot_bm.free()

        foot_obj = bpy.data.objects.new(
            f"Foot_{'L' if side==-1 else 'R'}", foot_mesh
        )
        bpy.context.collection.objects.link(foot_obj)
        foot_obj.data.materials.append(mat_feet)

        for p in foot_obj.data.polygons:
            p.use_smooth = True

        legs_objs.append(foot_obj)

    return legs_objs


# --------------------------------------------------------------------
# Main Assembly Execution
# --------------------------------------------------------------------
body_obj = build_bird_body()
beak_obj = build_beak(mat_salmon_beak)
eyes_objs = build_eyes(mat_eye_black, mat_light_feather)
wings_objs = build_wings(
    mat_dark_feather, mat_black_feather, mat_white_feather
)
tail_obj = build_tail(mat_black_feather)
legs_objs = build_legs_and_feet(
    mat_orange_feet, mat_light_feather, mat_claw_dark
)

# Join into single unified Bird Model
bpy.ops.object.select_all(action="DESELECT")
for obj in list(bpy.context.collection.objects):
    obj.select_set(True)

bpy.context.view_layer.objects.active = body_obj
bpy.ops.object.join()
body_obj.name = "PerchingBird"

# Adjust ground position so feet rest cleanly at origin (Z = 0)
min_z = min((body_obj.matrix_world @ v.co).z for v in body_obj.data.vertices)
for v in body_obj.data.vertices:
    v.co.z -= min_z
body_obj.data.update()
