import math
import random
import bpy
import mathutils
import numpy as np

def clear_scene():
    for obj in list(bpy.data.objects):
        bpy.data.objects.remove(obj, do_unlink=True)
    for mesh in list(bpy.data.meshes):
        bpy.data.meshes.remove(mesh, do_unlink=True)
    for mat in list(bpy.data.materials):
        bpy.data.materials.remove(mat, do_unlink=True)

def create_honeycomb_coral():
    np.random.seed(42)
    random.seed(42)

    # 1. Base sphere target for coral dome shape
    bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=5, radius=1.0, location=(0, 0, 0))
    coral_obj = bpy.context.active_object
    coral_obj.name = "HoneycombCoral"
    mesh = coral_obj.data
    mesh.name = "HoneycombCoralMesh"

    num_verts = len(mesh.vertices)
    co = np.empty((num_verts, 3), dtype=np.float32)
    mesh.vertices.foreach_get('co', co.ravel())

    # 2. Deform base sphere into rounded dome sitting on flat ground
    co[:, 0] *= 1.95
    co[:, 1] *= 1.85
    co[:, 2] = (co[:, 2] + 0.12) * 1.25

    # Organic asymmetry contour
    co[:, 0] += 0.07 * np.sin(1.6 * co[:, 1])
    co[:, 1] += 0.07 * np.cos(1.7 * co[:, 0])

    # 3. Generate cell seeds using Fibonacci sphere sampling on upper dome
    num_seeds = 280
    golden_ratio = (1.0 + 5.0**0.5) / 2.0
    seed_pts = []

    for i in range(num_seeds):
        t = i / float(num_seeds)
        phi = math.acos(1.0 - 0.88 * t)
        theta = 2.0 * math.pi * i / golden_ratio

        phi += random.uniform(-0.025, 0.025)
        theta += random.uniform(-0.04, 0.04)
        phi = max(0.04, min(1.42, phi))

        sx = 1.95 * math.sin(phi) * math.cos(theta)
        sy = 1.85 * math.sin(phi) * math.sin(theta)
        sz = 1.25 * (math.cos(phi) + 0.12)

        seed_pts.append(mathutils.Vector((sx, sy, sz)))

    # Spatial tree for fast nearest-seed cell queries
    kd = mathutils.kdtree.KDTree(num_seeds)
    for i, pt in enumerate(seed_pts):
        kd.insert(pt, i)
    kd.balance()

    dists1 = np.zeros(num_verts, dtype=np.float32)
    dists2 = np.zeros(num_verts, dtype=np.float32)
    idx1 = np.zeros(num_verts, dtype=np.int32)

    for i in range(num_verts):
        pt = mathutils.Vector(co[i])
        nearest = kd.find_n(pt, 2)
        dists1[i] = nearest[0][2]
        idx1[i] = nearest[0][1]
        if len(nearest) > 1:
            dists2[i] = nearest[1][2]
        else:
            dists2[i] = dists1[i] + 0.1

    delta = dists2 - dists1

    # Outward surface direction vectors for displacement
    norms = np.copy(co)
    norms[:, 0] /= (1.95**2)
    norms[:, 1] /= (1.85**2)
    norms[:, 2] /= (1.25**2)
    norm_len = np.linalg.norm(norms, axis=1, keepdims=True)
    norm_len[norm_len == 0] = 1.0
    norms /= norm_len

    # 4. Procedural Cellular Displacement Components
    # Elevated wall ridges separating pits
    wall_width = 0.15
    wall_factor = np.clip(1.0 - (delta / wall_width), 0.0, 1.0) ** 1.8
    disp_wall = 0.065 * wall_factor

    # Depressed calyx basins (pitted cells)
    pit_profile = np.sin(np.clip(dists1 / 0.20, 0.0, 1.0) * np.pi)
    disp_pit = -0.13 * (1.0 - 0.8 * wall_factor) * pit_profile

    # Central polyp columella bump
    polyp_factor = np.clip(1.0 - (dists1 / 0.05), 0.0, 1.0) ** 2
    disp_polyp = 0.04 * polyp_factor

    # Radial septa ridges inside each corallite pit
    seed_arr = np.array([[p.x, p.y, p.z] for p in seed_pts], dtype=np.float32)
    rel_co = co - seed_arr[idx1]
    angles = np.arctan2(rel_co[:, 1], rel_co[:, 0])
    septa_pattern = np.cos(12.0 * angles + idx1 * 0.5)
    septa_mask = (dists1 > 0.02) & (dists1 < 0.18)
    disp_septa = np.zeros(num_verts, dtype=np.float32)
    disp_septa[septa_mask] = 0.014 * septa_pattern[septa_mask] * (1.0 - wall_factor[septa_mask])

    # Fine micro-sponge surface porosity noise
    x, y, z = co[:, 0], co[:, 1], co[:, 2]
    micro_noise = (
        0.007 * np.sin(24.0 * x) * np.cos(24.0 * y) * np.sin(24.0 * z) +
        0.004 * np.cos(42.0 * x + 14.0 * z) * np.sin(42.0 * y)
    )

    total_disp = disp_wall + disp_pit + disp_polyp + disp_septa + micro_noise

    # Mask base so bottom remains grounded and flat
    dome_mask = co[:, 2] > 0.04
    total_disp[~dome_mask] = 0.0

    co += norms * total_disp[:, np.newaxis]

    # Strictly flatten bottom rim at z=0
    co[co[:, 2] < 0.02, 2] = 0.0

    mesh.vertices.foreach_set('co', co.ravel())
    mesh.update()

    # 5. Vertex Color Gradient (Warm Sandy Beige with Muted Greenish Deep Pits)
    pit_depth_val = np.clip(-disp_pit / 0.13 + 0.3 * (1.0 - wall_factor), 0.0, 1.0)
    pit_depth_val[~dome_mask] = 0.0

    color_attr = mesh.color_attributes.new(name="CoralColor", type='FLOAT_COLOR', domain='POINT')
    colors = np.zeros((num_verts, 4), dtype=np.float32)

    for i in range(num_verts):
        t = pit_depth_val[i]
        if t < 0.35:
            # Pale Sandy Ivory to Warm Beige on ridges and upper walls
            factor = t / 0.35
            r = 0.91 * (1 - factor) + 0.84 * factor
            g = 0.85 * (1 - factor) + 0.74 * factor
            b = 0.74 * (1 - factor) + 0.60 * factor
        elif t < 0.70:
            # Warm Beige to Weathered Tan in mid pit basins
            factor = (t - 0.35) / 0.35
            r = 0.84 * (1 - factor) + 0.50 * factor
            g = 0.74 * (1 - factor) + 0.48 * factor
            b = 0.60 * (1 - factor) + 0.36 * factor
        else:
            # Weathered Tan to Muted Mossy Green in deep pit recesses
            factor = (t - 0.70) / 0.30
            r = 0.50 * (1 - factor) + 0.24 * factor
            g = 0.48 * (1 - factor) + 0.34 * factor
            b = 0.36 * (1 - factor) + 0.22 * factor

        colors[i] = [r, g, b, 1.0]

    color_attr.data.foreach_set('color', colors.ravel())

    # 6. Smooth shading & Subdivision Surface
    for poly in mesh.polygons:
        poly.use_smooth = True

    subsurf = coral_obj.modifiers.new(name="Subsurf", type='SUBSURF')
    subsurf.levels = 1
    subsurf.render_levels = 2

    # 7. Shader Material Assignment
    mat = bpy.data.materials.new(name="HoneycombCoralMaterial")
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    links = mat.node_tree.links
    nodes.clear()

    node_out = nodes.new(type='ShaderNodeOutputMaterial')
    node_out.location = (400, 0)

    node_bsdf = nodes.new(type='ShaderNodeBsdfPrincipled')
    node_bsdf.location = (100, 0)
    node_bsdf.inputs['Roughness'].default_value = 0.86

    node_attr = nodes.new(type='ShaderNodeAttribute')
    node_attr.location = (-200, 0)
    node_attr.attribute_name = "CoralColor"

    links.new(node_attr.outputs['Color'], node_bsdf.inputs['Base Color'])
    links.new(node_bsdf.outputs['BSDF'], node_out.inputs['Surface'])

    coral_obj.data.materials.append(mat)

    return coral_obj

clear_scene()
create_honeycomb_coral()