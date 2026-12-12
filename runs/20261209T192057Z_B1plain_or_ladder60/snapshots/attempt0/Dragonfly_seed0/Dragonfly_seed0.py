import bpy
import bmesh
import math
import random
from mathutils import Vector, Matrix, Euler

def clear_scene():
    """Removes all objects, meshes, curves, and materials from the current scene."""
    bpy.ops.object.select_all(action='SELECT')
    bpy.ops.object.delete(confirm=False)
    
    for mesh in list(bpy.data.meshes):
        bpy.data.meshes.remove(mesh)
    for mat in list(bpy.data.materials):
        bpy.data.materials.remove(mat)
    for curve in list(bpy.data.curves):
        bpy.data.curves.remove(curve)

def create_materials():
    """Sets up procedural materials for the dragonfly components."""
    mats = {}

    # Compound Eyes (Dark, semi-metallic glossy)
    mat_eyes = bpy.data.materials.new("Mat_CompoundEyes")
    mat_eyes.use_nodes = True
    bsdf = mat_eyes.node_tree.nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs["Base Color"].default_value = (0.04, 0.12, 0.18, 1.0)
        bsdf.inputs["Roughness"].default_value = 0.12
        bsdf.inputs["Metallic"].default_value = 0.4
    mats["eyes"] = mat_eyes

    # Thorax (Bulbous Blue-Green)
    mat_thorax = bpy.data.materials.new("Mat_Thorax")
    mat_thorax.use_nodes = True
    bsdf = mat_thorax.node_tree.nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs["Base Color"].default_value = (0.05, 0.42, 0.35, 1.0)
        bsdf.inputs["Roughness"].default_value = 0.35
        bsdf.inputs["Metallic"].default_value = 0.15
    mats["thorax"] = mat_thorax

    # Abdomen (Slender Segmented Green)
    mat_abd = bpy.data.materials.new("Mat_Abdomen")
    mat_abd.use_nodes = True
    bsdf = mat_abd.node_tree.nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs["Base Color"].default_value = (0.08, 0.48, 0.12, 1.0)
        bsdf.inputs["Roughness"].default_value = 0.3
    mats["abdomen"] = mat_abd

    # Wing Membrane (Translucent with subtle golden tint)
    mat_wing = bpy.data.materials.new("Mat_WingMembrane")
    mat_wing.use_nodes = True
    bsdf = mat_wing.node_tree.nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs["Base Color"].default_value = (0.92, 0.88, 0.78, 1.0)
        bsdf.inputs["Roughness"].default_value = 0.08
        if "Alpha" in bsdf.inputs:
            bsdf.inputs["Alpha"].default_value = 0.35
        if "Transmission Weight" in bsdf.inputs:
            bsdf.inputs["Transmission Weight"].default_value = 0.85
        elif "Transmission" in bsdf.inputs:
            bsdf.inputs["Transmission"].default_value = 0.85
    mat_wing.blend_method = 'BLEND'
    mats["wing_membrane"] = mat_wing

    # Wing Veins (Golden-brown structural network)
    mat_veins = bpy.data.materials.new("Mat_WingVeins")
    mat_veins.use_nodes = True
    bsdf = mat_veins.node_tree.nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs["Base Color"].default_value = (0.28, 0.18, 0.08, 1.0)
        bsdf.inputs["Roughness"].default_value = 0.4
    mats["wing_veins"] = mat_veins

    # Pterostigma (Dark wing tip patches)
    mat_pt = bpy.data.materials.new("Mat_Pterostigma")
    mat_pt.use_nodes = True
    bsdf = mat_pt.node_tree.nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs["Base Color"].default_value = (0.05, 0.04, 0.03, 1.0)
        bsdf.inputs["Roughness"].default_value = 0.3
    mats["pterostigma"] = mat_pt

    # Legs & Cuticle Details
    mat_dark = bpy.data.materials.new("Mat_DarkCuticle")
    mat_dark.use_nodes = True
    bsdf = mat_dark.node_tree.nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs["Base Color"].default_value = (0.06, 0.06, 0.05, 1.0)
        bsdf.inputs["Roughness"].default_value = 0.5
    mats["dark"] = mat_dark

    return mats

def build_head(mats):
    """Generates the head, massive compound eyes, ocelli, and antennae."""
    # Head Capsule
    bpy.ops.mesh.primitive_uv_sphere_add(segments=20, ring_count=20, radius=0.28, location=(0, 0.65, 0.18))
    head = bpy.context.active_object
    head.name = "Head_Capsule"
    head.scale = (1.1, 0.85, 0.9)
    bpy.ops.object.transform_apply(scale=True)
    head.data.materials.append(mats["dark"])

    # Compound Eyes (Holoptic, meeting in the middle)
    for side in [-1, 1]:
        bpy.ops.mesh.primitive_uv_sphere_add(segments=32, ring_count=32, radius=0.32, location=(side * 0.17, 0.68, 0.23))
        eye = bpy.context.active_object
        eye.name = f"CompoundEye_{'L' if side==1 else 'R'}"
        eye.scale = (0.85, 1.1, 0.95)
        bpy.ops.object.transform_apply(scale=True)
        eye.data.materials.append(mats["eyes"])

    # Ocelli (3 simple eyes on vertex)
    ocelli_pos = [(0, 0.72, 0.42), (-0.05, 0.70, 0.40), (0.05, 0.70, 0.40)]
    for i, pos in enumerate(ocelli_pos):
        bpy.ops.mesh.primitive_uv_sphere_add(segments=12, ring_count=12, radius=0.025, location=pos)
        oc = bpy.context.active_object
        oc.name = f"Ocellus_{i}"
        oc.data.materials.append(mats["eyes"])

    # Tiny Antennae
    for side in [-1, 1]:
        curve_data = bpy.data.curves.new(name=f"Antenna_{side}", type='CURVE')
        curve_data.dimensions = '3D'
        curve_data.bevel_depth = 0.004
        
        spline = curve_data.splines.new('POLY')
        spline.points.add(2)
        spline.points[0].co = (side * 0.08, 0.82, 0.32, 1.0)
        spline.points[1].co = (side * 0.12, 0.88, 0.38, 1.0)
        spline.points[2].co = (side * 0.15, 0.92, 0.42, 1.0)
        
        ant_obj = bpy.data.objects.new(f"Antenna_{'L' if side==1 else 'R'}", curve_data)
        bpy.context.collection.objects.link(ant_obj)
        ant_obj.data.materials.append(mats["dark"])

def build_thorax(mats):
    """Generates the bulbous blue-green thorax and procedural surface hair strands."""
    # Prothorax
    bpy.ops.mesh.primitive_uv_sphere_add(segments=20, ring_count=20, radius=0.22, location=(0, 0.46, 0.12))
    pro = bpy.context.active_object
    pro.name = "Prothorax"
    pro.scale = (1.0, 0.7, 0.9)
    bpy.ops.object.transform_apply(scale=True)
    pro.data.materials.append(mats["thorax"])

    # Synthorax (Large chest block)
    bpy.ops.mesh.primitive_uv_sphere_add(segments=32, ring_count=32, radius=0.48, location=(0, 0.12, 0.12))
    syn = bpy.context.active_object
    syn.name = "Synthorax"
    syn.scale = (0.85, 1.35, 1.1)
    bpy.ops.object.transform_apply(scale=True)
    syn.data.materials.append(mats["thorax"])

    # Fine Hair Strands on Thorax
    hair_curve = bpy.data.curves.new(name="ThoraxHairs", type='CURVE')
    hair_curve.dimensions = '3D'
    hair_curve.bevel_depth = 0.0025

    random.seed(101)
    rx, ry, rz = 0.48 * 0.85, 0.48 * 1.35, 0.48 * 1.1
    for _ in range(400):
        theta = random.uniform(0, math.pi * 2)
        phi = random.uniform(0.3, math.pi - 0.4)

        px = rx * math.sin(phi) * math.cos(theta)
        py = 0.12 + ry * math.cos(phi)
        pz = 0.12 + rz * math.sin(phi) * math.sin(theta)

        if pz < -0.1: # Skip bottom belly area
            continue

        norm = Vector((px / (rx*rx), (py - 0.12) / (ry*ry), (pz - 0.12) / (rz*rz))).normalized()
        hair_len = random.uniform(0.08, 0.15)

        p_start = Vector((px, py, pz))
        p_end = p_start + norm * hair_len + Vector((random.uniform(-0.02, 0.02), random.uniform(-0.02, 0.02), random.uniform(-0.02, 0.02)))

        spline = hair_curve.splines.new('POLY')
        spline.points.add(1)
        spline.points[0].co = (*p_start, 1.0)
        spline.points[1].co = (*p_end, 1.0)

    hair_obj = bpy.data.objects.new("ThoraxHairs", hair_curve)
    bpy.context.collection.objects.link(hair_obj)
    hair_obj.data.materials.append(mats["dark"])

def build_abdomen(mats):
    """Generates the 10 tapering abdominal segments with terminal claspers/cerci."""
    num_segs = 10
    seg_lengths = [0.28, 0.40, 0.50, 0.52, 0.52, 0.50, 0.45, 0.40, 0.32, 0.28]
    seg_radii =   [0.34, 0.28, 0.22, 0.19, 0.17, 0.15, 0.14, 0.13, 0.11, 0.09]

    curr_y = -0.42
    curr_z = 0.08

    for i in range(num_segs):
        r1 = seg_radii[i]
        r2 = seg_radii[i+1] if i < num_segs - 1 else seg_radii[i] * 0.65
        length = seg_lengths[i]

        z_offset = math.sin(i * 0.35) * 0.015  # Subtle dynamic curve

        bm = bmesh.new()
        bmesh.ops.create_cone(
            bm,
            cap_ends=True,
            cap_tris=False,
            segments=20,
            radius1=r1,
            radius2=r2,
            depth=length
        )

        # Rotate cone so alignment axis runs along -Y
        bmesh.ops.rotate(bm, cent=(0,0,0), matrix=Matrix.Rotation(-math.pi/2, 4, 'X'), verts=bm.verts)

        # Flare front of segment for ridge overlap
        for v in bm.verts:
            if v.co.y > length * 0.4:
                v.co.x *= 1.12
                v.co.z *= 1.12

        bmesh.ops.translate(bm, vec=(0, curr_y - length/2, curr_z))

        mesh = bpy.data.meshes.new(f"Abdomen_Seg_{i+1}")
        bm.to_mesh(mesh)
        bm.free()

        seg_obj = bpy.data.objects.new(f"Abdomen_Seg_{i+1}", mesh)
        bpy.context.collection.objects.link(seg_obj)
        seg_obj.data.materials.append(mats["abdomen"])

        curr_y -= length * 0.92
        curr_z += z_offset

    # Caudal Claspers / Cerci at rear point
    tail_end = Vector((0, curr_y, curr_z))
    for side in [-1, 1]:
        curve_data = bpy.data.curves.new(name=f"Cercus_{side}", type='CURVE')
        curve_data.dimensions = '3D'
        curve_data.bevel_depth = 0.012

        spline = curve_data.splines.new('POLY')
        spline.points.add(2)

        p0 = tail_end + Vector((side * 0.03, 0, 0))
        p1 = tail_end + Vector((side * 0.06, -0.16, 0.02))
        p2 = tail_end + Vector((side * 0.02, -0.30, 0.06))

        spline.points[0].co = (*p0, 1.0)
        spline.points[1].co = (*p1, 1.0)
        spline.points[2].co = (*p2, 1.0)

        cercus_obj = bpy.data.objects.new(f"Cercus_{'L' if side==1 else 'R'}", curve_data)
        bpy.context.collection.objects.link(cercus_obj)
        cercus_obj.data.materials.append(mats["dark"])

def build_legs(mats):
    """Generates 6 jointed legs positioned in a hovering flight posture, complete with tibial spines."""
    leg_configs = [
        {
            "name": "Foreleg",
            "base": (0.15, 0.32, -0.18),
            "j1": (0.28, 0.42, -0.38),
            "j2": (0.18, 0.50, -0.62),
            "j3": (0.12, 0.58, -0.72)
        },
        {
            "name": "Midleg",
            "base": (0.22, 0.12, -0.22),
            "j1": (0.42, 0.10, -0.48),
            "j2": (0.32, 0.18, -0.75),
            "j3": (0.24, 0.22, -0.88)
        },
        {
            "name": "Hindleg",
            "base": (0.20, -0.08, -0.22),
            "j1": (0.45, -0.22, -0.52),
            "j2": (0.35, -0.20, -0.82),
            "j3": (0.26, -0.15, -0.98)
        }
    ]

    for config in leg_configs:
        for side in [-1, 1]:
            b = Vector((config["base"][0] * side, config["base"][1], config["base"][2]))
            j1 = Vector((config["j1"][0] * side, config["j1"][1], config["j1"][2]))
            j2 = Vector((config["j2"][0] * side, config["j2"][1], config["j2"][2]))
            j3 = Vector((config["j3"][0] * side, config["j3"][1], config["j3"][2]))

            # Segmented Leg Curve
            leg_curve = bpy.data.curves.new(name=f"{config['name']}_{'L' if side==1 else 'R'}", type='CURVE')
            leg_curve.dimensions = '3D'
            leg_curve.bevel_depth = 0.02

            spline = leg_curve.splines.new('POLY')
            spline.points.add(3)
            spline.points[0].co = (*b, 1.0)
            spline.points[1].co = (*j1, 1.0)
            spline.points[2].co = (*j2, 1.0)
            spline.points[3].co = (*j3, 1.0)

            leg_obj = bpy.data.objects.new(f"{config['name']}_{'L' if side==1 else 'R'}", leg_curve)
            bpy.context.collection.objects.link(leg_obj)
            leg_obj.data.materials.append(mats["dark"])

            # Tibial Spines
            tibia_vec = j2 - j1
            tibia_len = tibia_vec.length
            tibia_dir = tibia_vec.normalized()

            spine_bm = bmesh.new()
            num_spines = 7
            for k in range(1, num_spines):
                t = k / float(num_spines)
                p_spine = j1 + tibia_dir * (t * tibia_len)

                bmesh.ops.create_cone(
                    spine_bm,
                    cap_ends=True,
                    segments=6,
                    radius1=0.007,
                    radius2=0.001,
                    depth=0.05
                )
                bmesh.ops.translate(spine_bm, vec=p_spine, verts=spine_bm.verts[-8:])

            spine_mesh = bpy.data.meshes.new(f"Spines_{config['name']}_{'L' if side==1 else 'R'}")
            spine_bm.to_mesh(spine_mesh)
            spine_bm.free()

            spine_obj = bpy.data.objects.new(f"Spines_{config['name']}_{'L' if side==1 else 'R'}", spine_mesh)
            bpy.context.collection.objects.link(spine_obj)
            spine_obj.data.materials.append(mats["dark"])

def build_wing(is_forewing, side, mats):
    """Procedurally generates a large dragonfly wing with detailed venation reticulation and pterostigma."""
    prefix = f"{'Forewing' if is_forewing else 'Hindwing'}_{'L' if side==1 else 'R'}"

    length = 4.2 if is_forewing else 3.8
    max_width = 0.82 if is_forewing else 1.25

    attach_y = 0.22 if is_forewing else -0.05
    attach_z = 0.25 if is_forewing else 0.20
    attach_x = side * 0.28

    num_samples = 45

    costa_pts, radius_pts, media_pts, cubitus_pts, anal_pts = [], [], [], [], []

    for idx in range(num_samples):
        t = idx / (num_samples - 1)
        x_loc = t * length

        if is_forewing:
            y_costa = max_width * math.sin(math.pi * (t ** 0.65)) * (1.0 - 0.22 * t)
            y_radius = y_costa * 0.80
            y_media = max_width * 0.15 * math.sin(math.pi * t) - 0.1 * t
            y_cubitus = -max_width * 0.35 * math.sin(math.pi * (t ** 0.85)) * (1.0 - t)
            y_anal = -max_width * 0.55 * math.sin(math.pi * t) * ((1.0 - t)**0.5)
        else:
            y_costa = max_width * 0.70 * math.sin(math.pi * (t ** 0.65)) * (1.0 - 0.2 * t)
            y_radius = y_costa * 0.82
            y_media = max_width * 0.05 * math.sin(math.pi * t)
            y_cubitus = -max_width * 0.45 * math.sin(math.pi * (t ** 0.9)) * (1.0 - t)
            y_anal = -max_width * 0.85 * math.sin(math.pi * (t ** 0.6)) * ((1.0 - t)**0.6)

        if t > 0.92:
            decay = (1.0 - t) / 0.08
            y_costa *= decay
            y_radius *= decay
            y_media *= decay
            y_cubitus *= decay
            y_anal *= decay

        costa_pts.append((x_loc, y_costa, 0.0))
        radius_pts.append((x_loc, y_radius, 0.0))
        media_pts.append((x_loc, y_media, 0.0))
        cubitus_pts.append((x_loc, y_cubitus, 0.0))
        anal_pts.append((x_loc, y_anal, 0.0))

    # Translucent Membrane Surface Mesh
    membrane_bm = bmesh.new()
    top_verts = [membrane_bm.verts.new((pt[0], pt[1], 0)) for pt in costa_pts]
    bot_verts = [membrane_bm.verts.new((pt[0], pt[4], 0)) for pt in anal_pts]

    for i in range(num_samples - 1):
        v1 = top_verts[i]
        v2 = top_verts[i+1]
        v3 = bot_verts[i+1]
        v4 = bot_verts[i]
        membrane_bm.faces.new((v1, v2, v3, v4))

    membrane_mesh = bpy.data.meshes.new(f"{prefix}_Membrane")
    membrane_bm.to_mesh(membrane_mesh)
    membrane_bm.free()

    membrane_obj = bpy.data.objects.new(f"{prefix}_Membrane", membrane_mesh)
    bpy.context.collection.objects.link(membrane_obj)
    membrane_obj.data.materials.append(mats["wing_membrane"])

    # Fine Vein Network Architecture
    veins_curve = bpy.data.curves.new(name=f"{prefix}_Veins", type='CURVE')
    veins_curve.dimensions = '3D'
    veins_curve.bevel_depth = 0.005

    paths = [costa_pts, radius_pts, media_pts, cubitus_pts, anal_pts]

    # Major longitudinal veins
    for path in paths:
        spline = veins_curve.splines.new('POLY')
        spline.points.add(len(path) - 1)
        for idx, pt in enumerate(path):
            spline.points[idx].co = (*pt, 1.0)

    # Cross-vein Reticulation
    random.seed(42 + (10 if is_forewing else 20) + (1 if side==1 else 2))
    for p_idx in range(len(paths) - 1):
        p_upper = paths[p_idx]
        p_lower = paths[p_idx + 1]

        step = 1 if p_idx == 0 else 2
        for idx in range(1, num_samples - 2, step):
            offset = random.randint(-1, 1) if idx + 1 < num_samples else 0
            pt_u = p_upper[idx]
            pt_l = p_lower[min(max(idx + offset, 0), num_samples - 1)]

            spline = veins_curve.splines.new('POLY')
            spline.points.add(1)
            spline.points[0].co = (*pt_u, 1.0)
            spline.points[1].co = (*pt_l, 1.0)

    veins_obj = bpy.data.objects.new(f"{prefix}_Veins", veins_curve)
    bpy.context.collection.objects.link(veins_obj)
    veins_obj.data.materials.append(mats["wing_veins"])

    # Pterostigma Patch (Dark tip cell)
    ptero_bm = bmesh.new()
    stigma_start = int(num_samples * 0.72)
    stigma_end = int(num_samples * 0.82)

    p1 = costa_pts[stigma_start]
    p2 = costa_pts[stigma_end]
    p3 = radius_pts[stigma_end]
    p4 = radius_pts[stigma_start]

    v1 = ptero_bm.verts.new((p1[0], p1[1], 0.001))
    v2 = ptero_bm.verts.new((p2[0], p2[1], 0.001))
    v3 = ptero_bm.verts.new((p3[0], p3[1], 0.001))
    v4 = ptero_bm.verts.new((p4[0], p4[1], 0.001))
    ptero_bm.faces.new((v1, v2, v3, v4))

    ptero_mesh = bpy.data.meshes.new(f"{prefix}_Pterostigma")
    ptero_bm.to_mesh(ptero_mesh)
    ptero_bm.free()

    ptero_obj = bpy.data.objects.new(f"{prefix}_Pterostigma", ptero_mesh)
    bpy.context.collection.objects.link(ptero_obj)
    ptero_obj.data.materials.append(mats["pterostigma"])

    # Apply Hovering Flight Pose Orientations
    dihedral = math.radians(6.0 if is_forewing else 2.0)
    sweep = math.radians(8.0 if is_forewing else -14.0)
    pitch = math.radians(-3.0)

    rot_euler = Euler((pitch, dihedral * side, sweep * side), 'XYZ')
    rot_matrix = rot_euler.to_matrix().to_4x4()

    for obj in [membrane_obj, veins_obj, ptero_obj]:
        obj.scale = (side, 1.0, 1.0)
        bpy.context.view_layer.objects.active = obj
        bpy.ops.object.transform_apply(scale=True)
        obj.matrix_world = Matrix.Translation((attach_x, attach_y, attach_z)) @ rot_matrix

def main():
    clear_scene()
    mats = create_materials()

    # Construct complete dragonfly model
    build_head(mats)
    build_thorax(mats)
    build_abdomen(mats)
    build_legs(mats)

    # Build 4 wide-spread wings (Left/Right Forewings and Hindwings)
    for side in [-1, 1]:
        build_wing(is_forewing=True, side=side, mats=mats)
        build_wing(is_forewing=False, side=side, mats=mats)

if __name__ == "__main__":
    main()