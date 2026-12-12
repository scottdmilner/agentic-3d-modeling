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
    # 1. Base Coconut Shell Geometry
    # ----------------------------------------------------
    bpy.ops.mesh.primitive_cube_add(size=1.8, location=(0, 0, 0))
    nut_obj = bpy.context.active_object
    nut_obj.name = "Coconut_Base"

    # Subdivide cube to form smooth rounded base cage
    sub_mod = nut_obj.modifiers.new(name="Subsurf", type='SUBSURF')
    sub_mod.levels = 4
    sub_mod.render_levels = 4
    bpy.ops.object.modifier_apply(modifier="Subsurf")

    mesh = nut_obj.data
    bm = bmesh.new()
    bm.from_mesh(mesh)

    # Deform vertices for natural coconut asymmetry and germ pores ("eyes")
    for v in bm.verts:
        v.co.normalize()
        
        # 3-lobed cross section & slightly elongated Z profile
        angle = math.atan2(v.co.y, v.co.x)
        lobe = 1.0 + 0.025 * math.cos(3 * angle)
        v.co.x *= 0.94 * lobe
        v.co.y *= 0.94 * lobe
        v.co.z *= 1.04

        # Indent 3 germ pores near top pole (+Z)
        if v.co.z > 0.80:
            for k in range(3):
                a = k * (2.0 * math.pi / 3.0) + 0.35
                eye_pos = Vector((0.18 * math.cos(a), 0.18 * math.sin(a), 0.95))
                dist = (v.co - eye_pos).length
                if dist < 0.16:
                    indent = (0.16 - dist) * 0.4
                    v.co -= v.co.normalized() * indent

    bm.to_mesh(mesh)
    bm.free()

    # ----------------------------------------------------
    # 2. Fibrous Hair Coat (Coir Geometry via Curves)
    # ----------------------------------------------------
    curve_data = bpy.data.curves.new("CoconutHairData", type='CURVE')
    curve_data.dimensions = '3D'
    curve_data.bevel_depth = 0.0022
    curve_data.bevel_resolution = 1  # 4-sided tubular strands

    curve_obj = bpy.data.objects.new("CoconutHair", curve_data)
    bpy.context.collection.objects.link(curve_obj)

    def fibonacci_sphere_points(num_samples):
        pts = []
        phi = math.pi * (3.0 - math.sqrt(5.0))
        for i in range(num_samples):
            y = 1.0 - (i / float(max(1, num_samples - 1))) * 2.0
            radius_at_y = math.sqrt(max(0.0, 1.0 - y * y))
            theta = phi * i
            pts.append(Vector((math.cos(theta) * radius_at_y, math.sin(theta) * radius_at_y, y)))
        return pts

    # Multi-layer fiber system for messy matted look:
    # (count, base_steps, step_len, lift_factor, turbulence, root_radius)
    fiber_layers = [
        (2200, 10, 0.045, 0.20, 0.50, 0.0024),  # Long tangled outer fibers
        (2200, 7,  0.030, 0.15, 0.60, 0.0026),  # Medium tangled body hair
        (1600, 5,  0.018, 0.10, 0.70, 0.0028),  # Short dense inner fuzz matting
    ]

    for num_fibers, base_steps, step_len, lift_f, noise_f, r_base in fiber_layers:
        seed_points = fibonacci_sphere_points(num_fibers)

        for p_seed in seed_points:
            # Jitter root position on surface
            p_jitter = (p_seed + Vector((
                random.uniform(-0.025, 0.025),
                random.uniform(-0.025, 0.025),
                random.uniform(-0.025, 0.025)
            ))).normalized()

            # Map root to distorted shell surface
            angle = math.atan2(p_jitter.y, p_jitter.x)
            lobe = 1.0 + 0.025 * math.cos(3 * angle)
            root_pos = Vector((
                p_jitter.x * 0.94 * lobe,
                p_jitter.y * 0.94 * lobe,
                p_jitter.z * 1.04
            ))

            norm = Vector((
                root_pos.x / (0.94 * 0.94),
                root_pos.y / (0.94 * 0.94),
                root_pos.z / (1.04 * 1.04)
            )).normalized()

            # Local surface tangents
            tangent1 = Vector((-norm.y, norm.x, 0.0))
            if tangent1.length < 0.001:
                tangent1 = Vector((0.0, -norm.z, norm.y))
            tangent1.normalize()
            tangent2 = norm.cross(tangent1).normalized()

            # Random direction along shell contour
            swirl_angle = random.uniform(0, 2 * math.pi)
            flow_dir = math.cos(swirl_angle) * tangent1 + math.sin(swirl_angle) * tangent2

            spline = curve_data.splines.new('POLY')
            num_steps = max(3, base_steps + random.randint(-2, 2))
            spline.points.add(num_steps - 1)

            curr_pos = root_pos.copy()
            curr_dir = flow_dir.copy()

            for s in range(num_steps):
                t_frac = s / float(max(1, num_steps - 1))
                rad = r_base * (1.0 - 0.85 * (t_frac ** 0.7))

                spline.points[s].co = (curr_pos.x, curr_pos.y, curr_pos.z, 1.0)
                spline.points[s].radius = max(0.0002, rad)

                turb = Vector((
                    random.uniform(-1.0, 1.0),
                    random.uniform(-1.0, 1.0),
                    random.uniform(-1.0, 1.0)
                ))

                c_norm = curr_pos.normalized()
                step_dir = ((1.0 - lift_f) * curr_dir + lift_f * c_norm + noise_f * turb).normalized()

                curr_pos += step_dir * step_len * random.uniform(0.75, 1.25)
                curr_dir = (0.5 * curr_dir + 0.5 * step_dir).normalized()

    # Convert curve fibers into mesh geometry
    bpy.ops.object.select_all(action='DESELECT')
    bpy.context.view_layer.objects.active = curve_obj
    curve_obj.select_set(True)
    bpy.ops.object.convert(target='MESH')

    # Join base shell and curve hair mesh
    nut_obj.select_set(True)
    curve_obj.select_set(True)
    bpy.context.view_layer.objects.active = nut_obj
    bpy.ops.object.join()

    coconut_obj = nut_obj
    coconut_obj.name = "Hairy_Coconut"

    # ----------------------------------------------------
    # 3. Vertex Color Gradient (Cream-Yellow -> Tan -> Reddish-Orange)
    # ----------------------------------------------------
    mesh = coconut_obj.data
    color_attr = mesh.color_attributes.new(name="Color", type='FLOAT_COLOR', domain='POINT')

    c_bottom = np.array([0.88, 0.76, 0.48, 1.0])
    c_mid    = np.array([0.74, 0.44, 0.16, 1.0])
    c_top    = np.array([0.76, 0.26, 0.06, 1.0])

    z_coords = [v.co.z for v in mesh.vertices]
    z_min, z_max = min(z_coords), max(z_coords)
    z_range = max(0.001, z_max - z_min)

    for i, v in enumerate(mesh.vertices):
        z_norm = (v.co.z - z_min) / z_range

        if z_norm < 0.42:
            f = z_norm / 0.42
            base_col = (1.0 - f) * c_bottom + f * c_mid
        else:
            f = (z_norm - 0.42) / 0.58
            base_col = (1.0 - f) * c_mid + f * c_top

        # Fiber shade variation noise
        noise = random.uniform(-0.06, 0.06)
        col = np.clip(base_col[:3] + noise, 0.0, 1.0)

        color_attr.data[i].color = (float(col[0]), float(col[1]), float(col[2]), 1.0)

    # Smooth shading across faces
    mesh.polygons.foreach_set('use_smooth', [True] * len(mesh.polygons))

    # ----------------------------------------------------
    # 4. Material Setup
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
    bsdf_node.inputs["Roughness"].default_value = 0.90

    links.new(attr_node.outputs["Color"], bsdf_node.inputs["Base Color"])
    links.new(bsdf_node.outputs["BSDF"], output_node.inputs["Surface"])

    coconut_obj.data.materials.append(mat)

    # Center origin to median geometry
    bpy.ops.object.select_all(action='DESELECT')
    coconut_obj.select_set(True)
    bpy.context.view_layer.objects.active = coconut_obj
    bpy.ops.object.origin_set(type='ORIGIN_GEOMETRY', center='MEDIAN')
    coconut_obj.location = (0, 0, 0)

    return coconut_obj

create_hairy_coconut()
