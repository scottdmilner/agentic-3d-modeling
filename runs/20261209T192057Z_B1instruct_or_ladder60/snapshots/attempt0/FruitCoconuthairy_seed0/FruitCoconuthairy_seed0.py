import math
import random
import bmesh
import bpy
import numpy as np
from mathutils import Vector

# Clear existing objects in scene
if bpy.context.object and bpy.context.object.mode != 'OBJECT':
    bpy.ops.object.mode_set(mode='OBJECT')

bpy.ops.object.select_all(action='SELECT')
bpy.ops.object.delete()

def create_hairy_coconut():
    random.seed(42)
    np.random.seed(42)

    # ----------------------------------------------------
    # 1. Base Coconut Shell (Inner Fruit Base)
    # ----------------------------------------------------
    bpy.ops.mesh.primitive_cube_add(subdiv=4, size=1.8, location=(0, 0, 0))
    nut_obj = bpy.context.active_object
    nut_obj.name = "Coconut_Base"

    mesh = nut_obj.data
    bm = bmesh.new()
    bm.from_mesh(mesh)

    # Shape base nut into organic coconut form with germ pores ("eyes")
    for v in bm.verts:
        v.co.normalize()
        
        # Subtle 3-lobed asymmetry and slightly oval vertical shape
        angle = math.atan2(v.co.y, v.co.x)
        lobe = 1.0 + 0.025 * math.cos(3 * angle)
        v.co.x *= 0.94 * lobe
        v.co.y *= 0.94 * lobe
        v.co.z *= 1.04

        # Indent 3 germ pores at the top pole (+Z)
        if v.co.z > 0.82:
            for k in range(3):
                a = k * (2 * math.pi / 3) + 0.4
                eye_pos = Vector((0.18 * math.cos(a), 0.18 * math.sin(a), 0.96))
                dist = (v.co - eye_pos).length
                if dist < 0.16:
                    indent = (0.16 - dist) * 0.45
                    v.co -= v.co.normalized() * indent

    bm.to_mesh(mesh)
    bm.free()

    # ----------------------------------------------------
    # 2. Fibrous Hair Coat (Coir Geometry)
    # ----------------------------------------------------
    curve_data = bpy.data.curves.new("CoconutHairData", type='CURVE')
    curve_data.dimensions = '3D'
    curve_data.bevel_depth = 0.0022
    curve_data.bevel_resolution = 1  # 4-sided tubular strands

    curve_obj = bpy.data.objects.new("CoconutHair", curve_data)
    bpy.context.collection.objects.link(curve_obj)

    def fibonacci_sphere_points(num_samples):
        pts = []
        phi = math.pi * (3.0 - math.sqrt(5.0))  # Golden angle
        for i in range(num_samples):
            y = 1.0 - (i / float(num_samples - 1)) * 2.0
            radius_at_y = math.sqrt(max(0.0, 1.0 - y * y))
            theta = phi * i
            x = math.cos(theta) * radius_at_y
            z = y
            pts.append(Vector((x, math.sin(theta) * radius_at_y, z)))
        return pts

    # Two layers of fibers: dense inner fuzzy matting + long tangled outer strands
    fiber_layers = [
        # (count, base_steps, step_length, lift_bias, turbulence, root_radius)
        (2600, 10, 0.042, 0.22, 0.48, 0.0025),  # Long tangled outer fibers
        (1600, 6, 0.024, 0.12, 0.65, 0.0028),   # Short dense inner fuzz
    ]

    for num_fibers, base_steps, step_len, lift_f, noise_f, r_base in fiber_layers:
        seed_points = fibonacci_sphere_points(num_fibers)

        for p_seed in seed_points:
            # Randomize root location slightly
            p_jitter = (p_seed + Vector((
                random.uniform(-0.02, 0.02),
                random.uniform(-0.02, 0.02),
                random.uniform(-0.02, 0.02)
            ))).normalized()

            # Surface position matching base nut contour
            angle = math.atan2(p_jitter.y, p_jitter.x)
            lobe = 1.0 + 0.025 * math.cos(3 * angle)
            root_pos = Vector((
                p_jitter.x * 0.94 * lobe,
                p_jitter.y * 0.94 * lobe,
                p_jitter.z * 1.04
            ))

            # Approximate normal vector
            norm = Vector((
                root_pos.x / (0.94 * 0.94),
                root_pos.y / (0.94 * 0.94),
                root_pos.z / (1.04 * 1.04)
            )).normalized()

            # Tangents along surface contour
            tangent1 = Vector((-norm.y, norm.x, 0))
            if tangent1.length < 0.001:
                tangent1 = Vector((0, -norm.z, norm.y))
            tangent1.normalize()
            tangent2 = norm.cross(tangent1).normalized()

            # Swirling growth direction around shell
            swirl_angle = random.uniform(0, 2 * math.pi)
            flow_dir = math.cos(swirl_angle) * tangent1 + math.sin(swirl_angle) * tangent2

            # Add spline for hair strand
            spline = curve_data.splines.new('POLY')
            num_steps = max(4, base_steps + random.randint(-2, 2))
            spline.points.add(num_steps - 1)

            curr_pos = root_pos.copy()
            curr_dir = flow_dir.copy()

            for s in range(num_steps):
                t_frac = s / float(num_steps - 1)
                # Taper radius from thick root to thin wispy tip
                rad = r_base * (1.0 - 0.88 * (t_frac ** 0.65))

                spline.points[s].co = (curr_pos.x, curr_pos.y, curr_pos.z, 1.0)
                spline.points[s].radius = max(0.0002, rad)

                # Random curl turbulence
                turb = Vector((
                    random.uniform(-1, 1),
                    random.uniform(-1, 1),
                    random.uniform(-1, 1)
                ))

                c_norm = curr_pos.normalized()
                step_dir = ((1.0 - lift_f) * curr_dir + lift_f * c_norm + noise_f * turb).normalized()

                curr_pos += step_dir * step_len * random.uniform(0.75, 1.25)
                curr_dir = (0.55 * curr_dir + 0.45 * step_dir).normalized()

    # Convert curve fibers into mesh geometry
    bpy.context.view_layer.objects.active = curve_obj
    curve_obj.select_set(True)
    bpy.ops.object.convert(target='MESH')

    # Join shell and hair meshes into one single unified object
    nut_obj.select_set(True)
    curve_obj.select_set(True)
    bpy.context.view_layer.objects.active = nut_obj
    bpy.ops.object.join()

    coconut_obj = nut_obj
    coconut_obj.name = "Hairy_Coconut"

    # ----------------------------------------------------
    # 3. Fiber Color Gradient & Variation Setup
    # ----------------------------------------------------
    mesh = coconut_obj.data
    color_attr = mesh.color_attributes.new(name="Color", type='FLOAT_COLOR', domain='POINT')

    # Color targets:
    # Lower hemisphere: cream-yellow
    # Mid region: warm golden tan
    # Upper hemisphere: reddish-orange tint
    c_bottom = np.array([0.88, 0.74, 0.46, 1.0])
    c_mid    = np.array([0.76, 0.46, 0.18, 1.0])
    c_top    = np.array([0.78, 0.28, 0.08, 1.0])

    z_coords = [v.co.z for v in mesh.vertices]
    z_min, z_max = min(z_coords), max(z_coords)
    z_range = max(0.001, z_max - z_min)

    for i, v in enumerate(mesh.vertices):
        # Normalized vertical height from 0.0 (bottom) to 1.0 (top)
        z_norm = (v.co.z - z_min) / z_range

        if z_norm < 0.42:
            f = z_norm / 0.42
            base_col = (1.0 - f) * c_bottom + f * c_mid
        else:
            f = (z_norm - 0.42) / 0.58
            base_col = (1.0 - f) * c_mid + f * c_top

        # Natural fiber-to-fiber shade variation
        noise = random.uniform(-0.055, 0.055)
        col = np.clip(base_col[:3] + noise, 0.0, 1.0)

        color_attr.data[i].color = (col[0], col[1], col[2], 1.0)

    # Apply smooth shading to all faces
    mesh.polygons.foreach_set('use_smooth', [True] * len(mesh.polygons))

    # ----------------------------------------------------
    # 4. Material Construction
    # ----------------------------------------------------
    mat = bpy.data.materials.new(name="Coconut_Coir_Material")
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    links = mat.node_tree.links

    nodes.clear()

    output_node = nodes.new(type='ShaderNodeOutputMaterial')
    bsdf_node = nodes.new(type='ShaderNodeBsdfPrincipled')
    attr_node = nodes.new(type='ShaderNodeAttribute')

    attr_node.attribute_name = "Color"
    bsdf_node.inputs["Roughness"].default_value = 0.88

    links.new(attr_node.outputs["Color"], bsdf_node.inputs["Base Color"])
    links.new(bsdf_node.outputs["BSDF"], output_node.inputs["Surface"])

    coconut_obj.data.materials.append(mat)

    # Set object origin to mass center
    bpy.ops.object.origin_set(type='ORIGIN_GEOMETRY', center='MEDIAN')
    coconut_obj.location = (0, 0, 0)

    return coconut_obj

create_hairy_coconut()