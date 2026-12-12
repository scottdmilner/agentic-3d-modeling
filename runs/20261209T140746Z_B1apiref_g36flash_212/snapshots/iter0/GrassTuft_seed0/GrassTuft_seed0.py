import math
import random
import bmesh
import bpy
from mathutils import Matrix, Vector


def clear_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.scene.cursor.location = (0, 0, 0)


def build_grass_blade(
    bm,
    length=0.7,
    width=0.02,
    tilt=0.4,
    azimuth=0.0,
    radial_offset=0.04,
    droop=0.5,
    twist=0.1,
    side_bend=0.05,
    crease=0.25,
    segments=12,
):
    rad_dir = Vector((math.cos(azimuth), math.sin(azimuth), 0.0))
    perp_dir = Vector((-math.sin(azimuth), math.cos(azimuth), 0.0))

    start_pos = rad_dir * radial_offset + Vector(
        (0, 0, random.uniform(0.0, 0.005))
    )

    points = []
    curr_pos = start_pos.copy()
    ds = length / segments

    curr_dir = (
        Vector((0, 0, 1)) * math.cos(tilt)
        + rad_dir * math.sin(tilt)
        + perp_dir * side_bend
    ).normalized()

    points.append(curr_pos.copy())

    for i in range(1, segments + 1):
        t = i / segments
        gravity_effect = Vector((0, 0, -1.0)) * (
            math.pow(t, 1.3) * droop * 0.75
        )
        splay_effect = rad_dir * (math.pow(t, 1.1) * droop * 0.55)
        side_effect = perp_dir * (math.sin(t * math.pi) * side_bend)

        step_dir = (
            curr_dir + gravity_effect + splay_effect + side_effect
        ).normalized()
        curr_pos += step_dir * ds
        points.append(curr_pos.copy())

    ring_verts = []

    for i in range(segments + 1):
        t = i / segments
        pos = points[i]

        if i < segments:
            tangent = (points[i + 1] - points[i]).normalized()
        else:
            tangent = (points[i] - points[i - 1]).normalized()

        raw_binormal = tangent.cross(Vector((0, 0, 1)))
        if raw_binormal.length < 1e-4:
            raw_binormal = perp_dir.copy()
        else:
            raw_binormal.normalize()

        twist_angle = twist * math.pow(t, 0.8)
        rot_mat = Matrix.Rotation(twist_angle, 3, tangent)
        binormal = rot_mat @ raw_binormal
        normal = tangent.cross(binormal).normalized()

        if t < 0.1:
            w = width * (0.6 + 4.0 * t)
        else:
            w = width * (1.0 - math.pow((t - 0.1) / 0.9, 1.2))

        w = max(w, 0.0001)

        if i == segments:
            v_tip = bm.verts.new(pos)
            ring_verts.append([v_tip])
        else:
            u_coords = [-1.0, -0.5, 0.0, 0.5, 1.0]
            current_ring = []
            for u in u_coords:
                c_off = (1.0 - abs(u)) * (crease * w)
                v_pos = pos + binormal * (u * w * 0.5) + normal * c_off
                v = bm.verts.new(v_pos)
                current_ring.append(v)
            ring_verts.append(current_ring)

    for i in range(segments - 1):
        r1 = ring_verts[i]
        r2 = ring_verts[i + 1]
        for j in range(4):
            bm.faces.new((r1[j], r1[j + 1], r2[j + 1], r2[j]))

    r_last = ring_verts[segments - 1]
    v_tip = ring_verts[segments][0]
    for j in range(4):
        bm.faces.new((r_last[j], r_last[j + 1], v_tip))


def create_root_base(bm):
    subd = bmesh.ops.create_icosphere(bm, subdivisions=2, radius=0.065)
    for v in subd["verts"]:
        if v.co.z < 0:
            v.co.z *= 0.15
        else:
            v.co.z *= 0.35
        v.co.x += (random.random() - 0.5) * 0.012
        v.co.y += (random.random() - 0.5) * 0.012


def generate_grass_tuft():
    clear_scene()
    random.seed(42)

    bm = bmesh.new()

    create_root_base(bm)

    blade_layers = [
        {
            "count": 35,
            "r_min": 0.00,
            "r_max": 0.025,
            "l_min": 0.60,
            "l_max": 0.90,
            "w_min": 0.018,
            "w_max": 0.026,
            "t_min": 0.07,
            "t_max": 0.28,
            "d_min": 0.15,
            "d_max": 0.35,
        },
        {
            "count": 55,
            "r_min": 0.02,
            "r_max": 0.055,
            "l_min": 0.65,
            "l_max": 1.05,
            "w_min": 0.020,
            "w_max": 0.030,
            "t_min": 0.25,
            "t_max": 0.60,
            "d_min": 0.35,
            "d_max": 0.70,
        },
        {
            "count": 50,
            "r_min": 0.05,
            "r_max": 0.090,
            "l_min": 0.45,
            "l_max": 0.85,
            "w_min": 0.016,
            "w_max": 0.026,
            "t_min": 0.55,
            "t_max": 1.05,
            "d_min": 0.65,
            "d_max": 1.15,
        },
        {
            "count": 30,
            "r_min": 0.07,
            "r_max": 0.115,
            "l_min": 0.20,
            "l_max": 0.50,
            "w_min": 0.012,
            "w_max": 0.022,
            "t_min": 0.95,
            "t_max": 1.35,
            "d_min": 0.90,
            "d_max": 1.50,
        },
    ]

    for layer in blade_layers:
        count = layer["count"]
        for idx in range(count):
            azimuth = (idx / count) * 2.0 * math.pi + random.uniform(
                -0.15, 0.15
            )
            radial_offset = random.uniform(layer["r_min"], layer["r_max"])
            length = random.uniform(layer["l_min"], layer["l_max"])
            width = random.uniform(layer["w_min"], layer["w_max"])
            tilt = random.uniform(layer["t_min"], layer["t_max"])
            droop = random.uniform(layer["d_min"], layer["d_max"])
            twist = random.uniform(-0.35, 0.35)
            side_bend = random.uniform(-0.12, 0.12)
            crease = random.uniform(0.18, 0.32)

            build_grass_blade(
                bm,
                length=length,
                width=width,
                tilt=tilt,
                azimuth=azimuth,
                radial_offset=radial_offset,
                droop=droop,
                twist=twist,
                side_bend=side_bend,
                crease=crease,
                segments=12,
            )

    for f in bm.faces:
        f.smooth = True

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])

    mesh = bpy.data.meshes.new("GrassTuftMesh")
    bm.to_mesh(mesh)
    bm.free()

    obj = bpy.data.objects.new("GrassTuft", mesh)
    bpy.context.collection.objects.link(obj)

    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)

    bpy.ops.object.shade_smooth()

    mod_solid = obj.modifiers.new(name="Solidify", type="SOLIDIFY")
    mod_solid.thickness = 0.0008
    mod_solid.offset = 0.0
    bpy.ops.object.modifier_apply(modifier=mod_solid.name)


generate_grass_tuft()