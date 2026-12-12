import bpy
import bmesh
import math
import random
from mathutils import Vector, Matrix, Quaternion

# Clear default scene
bpy.ops.wm.read_factory_settings(use_empty=True)

def create_sea_urchin():
    # Set random seed for reproducible organic variation
    random.seed(42)

    # Create mesh and bmesh
    mesh = bpy.data.meshes.new("SeaUrchinMesh")
    obj = bpy.data.objects.new("SeaUrchin", mesh)
    bpy.context.scene.collection.objects.link(obj)

    bm = bmesh.new()
    color_layer = bm.loops.layers.color.new("SpineColor")

    # Dimensions
    body_radius_x = 1.0
    body_radius_y = 1.0
    body_radius_z = 0.65  # Oblate spheroid

    # Colors (RGBA)
    dark_core_color = (0.02, 0.005, 0.015, 1.0)
    mid_spine_color = (0.15, 0.012, 0.07, 1.0)
    tip_purple_red = (0.45, 0.025, 0.18, 1.0)
    bright_tip_color = (0.55, 0.035, 0.22, 1.0)

    # 1. GENERATE CENTRAL BODY (TEST)
    # -------------------------------------------------------------------------
    subdivisions = 4
    # Create base icosphere for the body test
    bmesh.ops.create_icosphere(bm, subdivisions=subdivisions, radius=1.0)

    # Deform icosphere into pentameral (5-fold) oblate test shell
    for v in bm.verts:
        p = v.co.copy()
        angle = math.atan2(p.y, p.x)
        elevation = p.z

        # 5-fold ambulacral ridge modulation
        pentameral = 1.0 + 0.04 * math.cos(5.0 * angle)
        
        # Scale to oblate spheroid shape
        v.co.x = p.x * body_radius_x * pentameral
        v.co.y = p.y * body_radius_y * pentameral
        v.co.z = p.z * body_radius_z

        # Slight flattening at top (aboral) and bottom (oral)
        z_abs = abs(v.co.z / body_radius_z)
        if z_abs > 0.7:
            v.co.z *= (1.0 - 0.1 * (z_abs - 0.7))

    # Color the body test dark core
    for f in bm.faces:
        for loop in f.loops:
            loop[color_layer] = dark_core_color

    # Helper function to generate a single spine
    def add_spine(origin, normal, length, base_radius, is_primary=True):
        sides = 8 if is_primary else 6
        height_steps = 4
        
        # Calculate spine orientation matrix
        up = Vector((0, 0, 1))
        rot_quat = up.rotation_difference(normal)
        
        # Add random angular spread / perturbation
        tilt_axis = Vector((random.uniform(-1, 1), random.uniform(-1, 1), random.uniform(-1, 1))).normalized()
        tilt_angle = random.uniform(0.02, 0.18) if is_primary else random.uniform(0.05, 0.25)
        tilt_quat = Quaternion(tilt_axis, tilt_angle)
        
        final_rot = (rot_quat @ tilt_quat).to_matrix().to_4x4()
        
        # Spine profile definitions (z_factor, radius_factor)
        profile = [
            (0.00, 1.0),   # Base attachment ring
            (0.03, 1.3),   # Milled collar / tubercle ring
            (0.07, 0.9),   # Neck contraction
            (0.50, 0.45),  # Mid-shaft taper
            (1.00, 0.01)   # Sharp tip point
        ]

        # Generate spine ring vertices
        spine_rings = []
        for z_fact, r_fact in profile:
            ring = []
            z_pos = z_fact * length
            r_curr = r_fact * base_radius

            # Color gradient along length
            if z_fact < 0.1:
                col = dark_core_color
            elif z_fact < 0.6:
                t = (z_fact - 0.1) / 0.5
                col = [dark_core_color[i] * (1 - t) + mid_spine_color[i] * t for i in range(4)]
            else:
                t = (z_fact - 0.6) / 0.4
                target_tip = bright_tip_color if is_primary else tip_purple_red
                col = [mid_spine_color[i] * (1 - t) + target_tip[i] * t for i in range(4)]

            for i in range(sides):
                theta = (2.0 * math.pi * i) / sides
                # Add tiny ribbed texture to spine shaft
                rib = 1.0 + 0.05 * math.cos(sides * theta)
                lx = r_curr * rib * math.cos(theta)
                ly = r_curr * rib * math.sin(theta)
                lz = z_pos

                local_pt = Vector((lx, ly, lz))
                world_pt = origin + (final_rot @ local_pt)
                
                v = bm.verts.new(world_pt)
                ring.append((v, col))
            spine_rings.append(ring)

        # Create quads between spine rings
        for r in range(len(spine_rings) - 1):
            ring_curr = spine_rings[r]
            ring_next = spine_rings[r + 1]
            for i in range(sides):
                i_next = (i + 1) % sides
                v1, col1 = ring_curr[i]
                v2, col2 = ring_curr[i_next]
                v3, col3 = ring_next[i_next]
                v4, col4 = ring_next[i]

                face = bm.faces.new([v1, v2, v3, v4])
                # Assign loop colors for gradient
                for loop in face.loops:
                    if loop.vert in (v1, v2):
                        loop[color_layer] = col1
                    else:
                        loop[color_layer] = col3

        # Cap the tip
        tip_verts = [r[0] for r in spine_rings[-1]]
        tip_face = bm.faces.new(tip_verts)
        for loop in tip_face.loops:
            loop[color_layer] = bright_tip_color

    # 2. DISTRIBUTE SPINES USING FIBONACCI SPHERE ALGORITHM
    # -------------------------------------------------------------------------
    num_primary_spines = 900
    num_secondary_spines = 1300

    # Primary Spines Distribution
    golden_ratio = (1.0 + math.sqrt(5.0)) / 2.0
    
    for i in range(num_primary_spines):
        # Uniform point distribution on sphere
        theta = 2.0 * math.pi * i / golden_ratio
        phi = math.acos(1.0 - 2.0 * (i + 0.5) / num_primary_spines)

        dir_x = math.sin(phi) * math.cos(theta)
        dir_y = math.sin(phi) * math.sin(theta)
        dir_z = math.cos(phi)

        # Skip central mouth area on the exact bottom
        if dir_z < -0.85:
            continue

        # Point on test shell surface
        angle = math.atan2(dir_y, dir_x)
        pentameral = 1.0 + 0.04 * math.cos(5.0 * angle)

        surf_x = dir_x * body_radius_x * pentameral
        surf_y = dir_y * body_radius_y * pentameral
        surf_z = dir_z * body_radius_z
        origin = Vector((surf_x, surf_y, surf_z))

        # Surface normal for oblate spheroid gradient: (x/a^2, y/b^2, z/c^2)
        normal = Vector((
            surf_x / (body_radius_x ** 2),
            surf_y / (body_radius_y ** 2),
            surf_z / (body_radius_z ** 2)
        )).normalized()

        # Length variation (longest near equator and upper hemisphere)
        z_norm = dir_z
        latitude_scale = 1.0 - 0.25 * (z_norm ** 2)
        if z_norm < 0:
            latitude_scale *= (1.0 + 0.3 * z_norm)  # Shorter near base

        spine_length = random.uniform(1.8, 2.6) * latitude_scale
        base_radius = random.uniform(0.025, 0.038) * latitude_scale

        add_spine(origin, normal, spine_length, base_radius, is_primary=True)

    # Secondary Spines (Shorter, fill gaps)
    for i in range(num_secondary_spines):
        # Offset angle phase to interleave with primary spines
        theta = 2.0 * math.pi * (i + 0.33) / golden_ratio
        phi = math.acos(1.0 - 2.0 * (i + 0.5) / num_secondary_spines)

        dir_x = math.sin(phi) * math.cos(theta)
        dir_y = math.sin(phi) * math.sin(theta)
        dir_z = math.cos(phi)

        if dir_z < -0.9:
            continue

        angle = math.atan2(dir_y, dir_x)
        pentameral = 1.0 + 0.04 * math.cos(5.0 * angle)

        surf_x = dir_x * body_radius_x * pentameral
        surf_y = dir_y * body_radius_y * pentameral
        surf_z = dir_z * body_radius_z
        origin = Vector((surf_x, surf_y, surf_z))

        normal = Vector((
            surf_x / (body_radius_x ** 2),
            surf_y / (body_radius_y ** 2),
            surf_z / (body_radius_z ** 2)
        )).normalized()

        spine_length = random.uniform(0.4, 0.95)
        base_radius = random.uniform(0.012, 0.02)

        add_spine(origin, normal, spine_length, base_radius, is_primary=False)

    # Finalize BMesh
    bm.to_mesh(mesh)
    bm.free()

    # Enable smooth shading for all faces
    for face in mesh.polygons:
        face.use_smooth = True

    # 3. MATERIAL CREATION WITH VERTEX COLOR SHADER
    # -------------------------------------------------------------------------
    mat = bpy.data.materials.new(name="SeaUrchinMaterial")
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    links = mat.node_tree.links

    # Clear default nodes
    nodes.clear()

    # Output node
    node_output = nodes.new(type='ShaderNodeOutputMaterial')
    node_output.location = (400, 0)

    # Principled BSDF node
    node_bsdf = nodes.new(type='ShaderNodeBsdfPrincipled')
    node_bsdf.location = (100, 0)
    node_bsdf.inputs['Roughness'].default_value = 0.35
    node_bsdf.inputs['Specular IOR Level'].default_value = 0.5

    # Color Attribute node
    node_color = nodes.new(type='ShaderNodeColorAttribute')
    node_color.location = (-200, 0)
    node_color.layer_name = "SpineColor"

    # Connect nodes
    links.new(node_color.outputs['Color'], node_bsdf.inputs['Base Color'])
    links.new(node_bsdf.outputs['BSDF'], node_output.inputs['Surface'])

    # Assign material to object
    obj.data.materials.append(mat)

create_sea_urchin()
