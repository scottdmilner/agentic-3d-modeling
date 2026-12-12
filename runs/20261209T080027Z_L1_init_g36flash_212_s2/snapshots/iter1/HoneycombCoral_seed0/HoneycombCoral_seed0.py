import math
import random
import bpy
from mathutils import Vector
from mathutils.kdtree import KDTree


def smoothstep(e0, e1, x):
    if x <= e0:
        return 0.0
    if x >= e1:
        return 1.0
    t = (x - e0) / (e1 - e0)
    return t * t * (3.0 - 2.0 * t)


def clamp(val, min_val, max_val):
    return max(min_val, min(max_val, val))


def clear_scene():
    bpy.ops.object.select_all(action="SELECT")
    bpy.ops.object.delete(use_global=False)
    for block in bpy.data.meshes:
        if block.users == 0:
            bpy.data.meshes.remove(block)
    for block in bpy.data.materials:
        if block.users == 0:
            bpy.data.materials.remove(block)


def organic_dome_radius(x, y, z, base_radius=1.5):
    """Calculates asymmetric organic modulation for dome shape."""
    length = math.sqrt(x * x + y * y + z * z)
    if length < 1e-6:
        return base_radius

    nx, ny, nz = x / length, y / length, z / length
    theta = math.atan2(ny, nx)
    phi = math.acos(clamp(nz, -1.0, 1.0))

    lobe1 = 0.18 * math.sin(2.0 * theta + 0.4) * math.pow(math.sin(phi), 1.2)
    lobe2 = 0.12 * math.cos(3.0 * theta - 0.7) * math.pow(math.sin(phi), 1.8)
    lobe3 = 0.07 * math.sin(5.0 * theta) * math.cos(2.0 * phi)
    top_mound = 0.06 * math.cos(2.5 * phi)
    asym = 0.05 * (nx * 0.8 + ny * 0.5)

    r_mod = 1.0 + lobe1 + lobe2 + lobe3 + top_mound + asym
    return base_radius * r_mod


def build_honeycomb_coral():
    clear_scene()
    random.seed(42)

    # 1. Create high-resolution icosphere mesh
    bpy.ops.mesh.primitive_ico_sphere_add(
        subdivisions=6, radius=1.5, location=(0, 0, 0)
    )
    coral_obj = bpy.context.active_object
    coral_obj.name = "HoneycombCoral"
    mesh = coral_obj.data
    mesh.name = "HoneycombCoralMesh"

    vertices = mesh.vertices
    num_verts = len(vertices)

    positions = [v.co.copy() for v in vertices]
    base_radius = 1.5

    # Deform sphere into organic multi-lobed dome with flattened base
    for i, p in enumerate(positions):
        r_target = organic_dome_radius(p.x, p.y, p.z, base_radius)
        length = p.length
        dir_v = p / length if length > 1e-6 else Vector((0, 0, 1))

        p_deformed = dir_v * r_target
        p_deformed.z = p_deformed.z * 0.68 + 0.20  # Proportion dome height

        # Smooth transition to flat bottom base at Z=0
        z_height = p_deformed.z
        if z_height < 0.15:
            t = clamp(z_height / 0.15, 0.0, 1.0)
            s = t * t * (3.0 - 2.0 * t)
            p_deformed.z = max(0.0, p_deformed.z * s)

        positions[i] = p_deformed

    # 2. Corallite Seed Generation (Honeycomb cell centers distributed across dome)
    num_seeds = 460
    seeds = []
    seed_frames = []

    for i in range(num_seeds):
        z_frac = 0.03 + 0.94 * (i / float(num_seeds))
        phi = math.acos(1.0 - z_frac)
        theta = math.pi * (1.0 + math.sqrt(5.0)) * i

        # Natural jitter for organic irregular cell sizes
        theta_j = theta + (random.random() - 0.5) * 0.12
        phi_j = clamp(
            phi + (random.random() - 0.5) * 0.06, 0.04, math.pi * 0.46
        )

        sx = math.sin(phi_j) * math.cos(theta_j)
        sy = math.sin(phi_j) * math.sin(theta_j)
        sz = math.cos(phi_j)

        r_seed = organic_dome_radius(sx, sy, sz, base_radius)
        pos = Vector((sx * r_seed, sy * r_seed, sz * r_seed * 0.68 + 0.20))
        if pos.z < 0.15:
            t = clamp(pos.z / 0.15, 0.0, 1.0)
            pos.z *= t * t * (3.0 - 2.0 * t)

        seeds.append(pos)

        # Tangent frame for radial septa alignment inside corallites
        norm = pos.normalized() if pos.length > 1e-6 else Vector((0, 0, 1))
        ref = Vector((0, 0, 1)) if abs(norm.z) < 0.85 else Vector((1, 0, 0))
        u_axis = norm.cross(ref).normalized()
        v_axis = norm.cross(u_axis).normalized()
        seed_frames.append((u_axis, v_axis, norm))

    # KDTree for Voronoi cellular query
    kd = KDTree(len(seeds))
    for i, s in enumerate(seeds):
        kd.insert(s, i)
    kd.balance()

    # 3. Micro surface displacement & organic vertex color mapping
    pit_max_depth = 0.14
    wall_max_height = 0.04
    septa_count = 12

    color_sandy_beige = Vector((0.86, 0.77, 0.63, 1.0))
    color_pit_green = Vector((0.28, 0.38, 0.24, 1.0))
    color_deep_crevice = Vector((0.15, 0.22, 0.13, 1.0))
    color_ridge_cream = Vector((0.93, 0.86, 0.74, 1.0))

    vertex_colors = [None] * num_verts

    for i in range(num_verts):
        p = positions[i].copy()
        out_norm = (
            Vector((p.x, p.y, p.z * 1.2)).normalized()
            if p.length > 1e-6
            else Vector((0, 0, 1))
        )
        depth_mask = smoothstep(0.01, 0.16, p.z)

        if depth_mask > 0 and p.z > 0.002:
            near = kd.find_n(p, 2)
            p1, idx1, d1 = near[0]
            p2, idx2, d2 = near[1]

            margin = d2 - d1
            avg_dist = (d1 + d2) * 0.5
            rel_margin = margin / (avg_dist + 1e-5)

            # Raised sharp cell wall ridges
            wall_profile = math.exp(-math.pow(rel_margin / 0.20, 2))
            disp_wall = wall_max_height * wall_profile

            # Deep concave cell pit floors
            pit_profile = 1.0 - wall_profile
            floor_factor = smoothstep(0.008, 0.30, d1)
            disp_pit = -pit_max_depth * pit_profile * floor_factor

            # Radial septa ribs leading inside cell pits
            u_axis, v_axis, _ = seed_frames[idx1]
            dp = p - p1
            lx = dp.dot(u_axis)
            ly = dp.dot(v_axis)
            angle = math.atan2(ly, lx)

            septa_rib = math.pow(0.5 + 0.5 * math.cos(septa_count * angle), 2)
            septa_mask = pit_profile * smoothstep(0.015, 0.10, d1)
            disp_septa = 0.020 * septa_rib * septa_mask

            # Central polyp columella bump core
            columella_mask = math.exp(-math.pow(d1 / 0.035, 2))
            disp_columella = (
                0.032 * columella_mask * (1.0 + 0.3 * math.sin(30.0 * d1))
            )

            # Porous sponge-like surface texture and wall bumps
            wall_bumpy = (
                0.010
                * wall_profile
                * (
                    math.sin(28.0 * p.x) * math.cos(28.0 * p.y)
                    + math.sin(28.0 * p.z)
                )
            )
            sponge_micro = 0.005 * (
                math.sin(65.0 * p.x)
                * math.cos(65.0 * p.y)
                * math.sin(65.0 * p.z)
            )

            total_disp = (
                disp_wall
                + disp_pit
                + disp_septa
                + disp_columella
                + wall_bumpy
                + sponge_micro
            ) * depth_mask

            positions[i] = p + out_norm * total_disp

            # Surface coloring: sandy beige with muted greenish pit depths
            pit_depth_t = clamp(-disp_pit / pit_max_depth, 0.0, 1.0)
            base_col = color_sandy_beige.lerp(
                color_pit_green, pit_depth_t * 0.85
            )

            if pit_depth_t > 0.6:
                deep_t = (pit_depth_t - 0.6) / 0.4
                base_col = base_col.lerp(color_deep_crevice, deep_t * 0.75)

            if wall_profile > 0.4:
                ridge_t = (wall_profile - 0.4) / 0.6
                base_col = base_col.lerp(color_ridge_cream, ridge_t * 0.4)

            if columella_mask > 0.2:
                base_col = base_col.lerp(color_ridge_cream, columella_mask * 0.5)

            septa_bright = disp_septa * 2.2
            base_col.x = clamp(base_col.x + septa_bright, 0.0, 1.0)
            base_col.y = clamp(base_col.y + septa_bright * 0.8, 0.0, 1.0)
            base_col.z = clamp(base_col.z + septa_bright * 0.6, 0.0, 1.0)

            vertex_colors[i] = base_col
        else:
            positions[i] = p
            vertex_colors[i] = color_sandy_beige.copy()

    # Apply displaced coordinates to mesh
    for i, v in enumerate(vertices):
        v.co = positions[i]

    # Assign Vertex Color attribute
    color_attr = mesh.color_attributes.new(
        name="CoralColor", type="FLOAT_COLOR", domain="POINT"
    )
    for i, col in enumerate(vertex_colors):
        color_attr.data[i].color = (col.x, col.y, col.z, col.w)

    # Smooth shading and mesh update
    mesh.update()
    for poly in mesh.polygons:
        poly.use_smooth = True

    # 4. Material definition
    mat = bpy.data.materials.new(name="HoneycombCoralMaterial")
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    links = mat.node_tree.links
    nodes.clear()

    node_output = nodes.new(type="ShaderNodeOutputMaterial")
    node_output.location = (500, 0)

    node_bsdf = nodes.new(type="ShaderNodeBsdfPrincipled")
    node_bsdf.location = (200, 0)
    node_bsdf.inputs["Roughness"].default_value = 0.85

    # Connect Vertex Color attribute to Base Color
    node_attr = nodes.new(type="ShaderNodeAttribute")
    node_attr.location = (-200, 100)
    node_attr.attribute_name = "CoralColor"

    # Micro bump texture for fine porous grit
    node_tex_coord = nodes.new(type="ShaderNodeTexCoord")
    node_tex_coord.location = (-600, -200)

    node_noise = nodes.new(type="ShaderNodeTexNoise")
    node_noise.location = (-400, -200)
    node_noise.inputs["Scale"].default_value = 55.0
    node_noise.inputs["Detail"].default_value = 8.0
    node_noise.inputs["Roughness"].default_value = 0.7

    node_bump = nodes.new(type="ShaderNodeBump")
    node_bump.location = (-100, -200)
    node_bump.inputs["Strength"].default_value = 0.12
    node_bump.inputs["Distance"].default_value = 0.03

    links.new(node_tex_coord.outputs["Object"], node_noise.inputs["Vector"])
    links.new(node_noise.outputs["Fac"], node_bump.inputs["Height"])
    links.new(node_bump.outputs["Normal"], node_bsdf.inputs["Normal"])
    links.new(node_attr.outputs["Color"], node_bsdf.inputs["Base Color"])
    links.new(node_bsdf.outputs["BSDF"], node_output.inputs["Surface"])

    coral_obj.data.materials.append(mat)

    # Make active object
    bpy.context.view_layer.objects.active = coral_obj
    coral_obj.select_set(True)


build_honeycomb_coral()
