import bpy
import bmesh
import math
import random
from mathutils import Vector, Quaternion

# Clear all existing scene data
for obj in list(bpy.data.objects):
    bpy.data.objects.remove(obj, do_unlink=True)
for m in list(bpy.data.meshes):
    bpy.data.meshes.remove(m, do_unlink=True)
for mat in list(bpy.data.materials):
    bpy.data.materials.remove(mat, do_unlink=True)

def build_sea_urchin():
    random.seed(101)

    mesh = bpy.data.meshes.new("SeaUrchinMesh")
    obj = bpy.data.objects.new("SeaUrchin", mesh)
    bpy.context.scene.collection.objects.link(obj)

    bm = bmesh.new()
    color_layer = bm.loops.layers.color.new("SpineColor")

    # Dimensions
    rx, ry, rz = 1.0, 1.0, 0.62  # Oblate central test

    # Palette
    dark_core = (0.015, 0.004, 0.012, 1.0)
    mid_purple = (0.20, 0.015, 0.08, 1.0)
    tip_red_purple = (0.65, 0.035, 0.20, 1.0)
    bright_tip = (0.80, 0.06, 0.26, 1.0)

    # 1. CENTRAL TEST (SHELL)
    subdivisions = 4
    bmesh.ops.create_icosphere(bm, subdivisions=subdivisions, radius=1.0)

    for v in bm.verts:
        p = v.co.copy()
        angle = math.atan2(p.y, p.x)
        
        # 5-fold pentameral structure modulation
        pentameral = 1.0 + 0.045 * math.cos(5.0 * angle)
        
        # Oblate shape transformation
        v.co.x = p.x * rx * pentameral
        v.co.y = p.y * ry * pentameral
        v.co.z = p.z * rz

        # Flatten poles slightly (oral/aboral sides)
        z_norm = abs(v.co.z / rz)
        if z_norm > 0.65:
            v.co.z *= (1.0 - 0.12 * (z_norm - 0.65))

    # Color the central test mesh surface to dark core color
    for f in bm.faces:
        for loop in f.loops:
            loop[color_layer] = dark_core

    # Helper function to construct realistic tapered urchin spine
    def add_spine(origin, normal, length, base_radius, is_primary=True):
        sides = 7 if is_primary else 5
        
        # Alignment rotation towards outward normal
        up = Vector((0, 0, 1))
        rot_quat = up.rotation_difference(normal)
        
        # Organic random dispersion angle
        random_axis = Vector((random.uniform(-1, 1), random.uniform(-1, 1), random.uniform(-1, 1))).normalized()
        dispersion = random.uniform(0.02, 0.16) if is_primary else random.uniform(0.04, 0.22)
        tilt_quat = Quaternion(random_axis, dispersion)
        
        transform_mat = (rot_quat @ tilt_quat).to_matrix().to_4x4()
        
        # Taper profile: (z_fraction, radius_scale)
        profile = [
            (0.00, 1.00),  # Tubercle base
            (0.04, 1.35),  # Ring collar
            (0.08, 0.88),  # Neck constraint
            (0.45, 0.45),  # Mid shaft taper
            (0.85, 0.18),  # Near tip
            (1.00, 0.01)   # Sharp tip point
        ]

        spine_rings = []
        for z_fact, r_fact in profile:
            ring = []
            z_pos = z_fact * length
            r_curr = r_fact * base_radius

            # Interpolate color from dark core -> mid purple -> deep reddish purple tip
            if z_fact < 0.12:
                col = dark_core
            elif z_fact < 0.55:
                t = (z_fact - 0.12) / 0.43
                col = [dark_core[i] * (1 - t) + mid_purple[i] * t for i in range(4)]
            elif z_fact < 0.88:
                t = (z_fact - 0.55) / 0.33
                col = [mid_purple[i] * (1 - t) + tip_red_purple[i] * t for i in range(4)]
            else:
                t = (z_fact - 0.88) / 0.12
                col = [tip_red_purple[i] * (1 - t) + bright_tip[i] * t for i in range(4)]

            for i in range(sides):
                theta = (2.0 * math.pi * i) / sides
                # Fine subtle fluting/longitudinal ribs on primary spines
                rib = 1.0 + (0.04 * math.cos(sides * theta) if is_primary else 0.0)
                lx = r_curr * rib * math.cos(theta)
                ly = r_curr * rib * math.sin(theta)
                lz = z_pos

                world_pt = origin + (transform_mat @ Vector((lx, ly, lz)))
                v = bm.verts.new(world_pt)
                ring.append((v, col))
            spine_rings.append(ring)

        # Build quad rings along spine shaft
        for r in range(len(spine_rings) - 1):
            ring_a = spine_rings[r]
            ring_b = spine_rings[r + 1]
            for i in range(sides):
                i_next = (i + 1) % sides
                v1, c1 = ring_a[i]
                v2, c2 = ring_a[i_next]
                v3, c3 = ring_b[i_next]
                v4, c4 = ring_b[i]

                face = bm.faces.new([v1, v2, v3, v4])
                for loop in face.loops:
                    loop[color_layer] = c1 if loop.vert in (v1, v2) else c3

        # Tip cap
        tip_verts = [item[0] for item in spine_rings[-1]]
        tip_face = bm.faces.new(tip_verts)
        for loop in tip_face.loops:
            loop[color_layer] = bright_tip

    # 2. FIBONACCI SPHERE SPINE DISTRIBUTION
    num_primary = 750
    num_secondary = 1100
    golden_ratio = (1.0 + math.sqrt(5.0)) / 2.0

    # Primary Spines (Long, prominent radiating spines)
    for i in range(num_primary):
        theta = 2.0 * math.pi * i / golden_ratio
        phi = math.acos(1.0 - 2.0 * (i + 0.5) / num_primary)

        dx = math.sin(phi) * math.cos(theta)
        dy = math.sin(phi) * math.sin(theta)
        dz = math.cos(phi)

        # Leave central mouth/base area sparse
        if dz < -0.88:
            continue

        angle = math.atan2(dy, dx)
        pentameral = 1.0 + 0.045 * math.cos(5.0 * angle)

        sx = dx * rx * pentameral
        sy = dy * ry * pentameral
        sz = dz * rz
        origin = Vector((sx, sy, sz))

        normal = Vector((sx / (rx**2), sy / (ry**2), sz / (rz**2))).normalized()

        # Length variation depending on elevation (longest around equator and upper hemisphere)
        lat_factor = 1.0 - 0.22 * (dz ** 2)
        if dz < 0:
            lat_factor *= (1.0 + 0.35 * dz)

        spine_len = random.uniform(1.9, 2.7) * lat_factor
        spine_rad = random.uniform(0.026, 0.036) * lat_factor

        add_spine(origin, normal, spine_len, spine_rad, is_primary=True)

    # Secondary Spines (Shorter, denser under-layer)
    for i in range(num_secondary):
        theta = 2.0 * math.pi * (i + 0.41) / golden_ratio
        phi = math.acos(1.0 - 2.0 * (i + 0.5) / num_secondary)

        dx = math.sin(phi) * math.cos(theta)
        dy = math.sin(phi) * math.sin(theta)
        dz = math.cos(phi)

        if dz < -0.90:
            continue

        angle = math.atan2(dy, dx)
        pentameral = 1.0 + 0.045 * math.cos(5.0 * angle)

        sx = dx * rx * pentameral
        sy = dy * ry * pentameral
        sz = dz * rz
        origin = Vector((sx, sy, sz))

        normal = Vector((sx / (rx**2), sy / (ry**2), sz / (rz**2))).normalized()

        spine_len = random.uniform(0.45, 0.95)
        spine_rad = random.uniform(0.013, 0.021)

        add_spine(origin, normal, spine_len, spine_rad, is_primary=False)

    # Convert BMesh to Mesh
    bm.to_mesh(mesh)
    bm.free()

    # Smooth shading
    for poly in mesh.polygons:
        poly.use_smooth = True

    # 3. MATERIAL SETUP (Robust compatibility for Blender 5.0 / 4.x)
    mat = bpy.data.materials.new(name="SeaUrchinMaterial")
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    links = mat.node_tree.links

    nodes.clear()

    output_node = nodes.new(type='ShaderNodeOutputMaterial')
    output_node.location = (400, 0)

    bsdf_node = nodes.new(type='ShaderNodeBsdfPrincipled')
    bsdf_node.location = (100, 0)
    
    # Safe property assignments across Blender versions
    if 'Roughness' in bsdf_node.inputs:
        bsdf_node.inputs['Roughness'].default_value = 0.3
    if 'Specular' in bsdf_node.inputs:
        bsdf_node.inputs['Specular'].default_value = 0.45

    # Use standard Attribute node to pull SpineColor vertex colors
    attr_node = nodes.new(type='ShaderNodeAttribute')
    attr_node.location = (-200, 0)
    attr_node.attribute_name = "SpineColor"

    # Connect SpineColor to Principled BSDF Base Color
    links.new(attr_node.outputs['Color'], bsdf_node.inputs['Base Color'])
    links.new(bsdf_node.outputs['BSDF'], output_node.inputs['Surface'])

    obj.data.materials.append(mat)

build_sea_urchin()