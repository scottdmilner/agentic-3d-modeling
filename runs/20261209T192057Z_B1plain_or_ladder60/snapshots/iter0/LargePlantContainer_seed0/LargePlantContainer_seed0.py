import math
import random
import bmesh
import bpy
from mathutils import Matrix, Vector

# Set random seed for reproducible organic variation
random.seed(42)


def clear_scene():
    """Removes default objects from the scene."""
    bpy.ops.wm.read_factory_settings(use_empty=True)


def create_materials():
    """Creates materials for the pot, soil, and foliage."""
    # 1. Pastel Lavender Ceramic Pot
    mat_pot = bpy.data.materials.new(name="PastelLavenderCeramic")
    mat_pot.use_nodes = True
    bsdf_pot = mat_pot.node_tree.nodes.get("Principled BSDF")
    if bsdf_pot:
        # Beautiful soft pastel lavender (R:0.74, G:0.67, B:0.86)
        bsdf_pot.inputs["Base Color"].default_value = (0.74, 0.67, 0.86, 1.0)
        bsdf_pot.inputs["Roughness"].default_value = 0.28
        if "Specular IOR Level" in bsdf_pot.inputs:
            bsdf_pot.inputs["Specular IOR Level"].default_value = 0.55

    # 2. Potting Soil
    mat_soil = bpy.data.materials.new(name="PottingSoil")
    mat_soil.use_nodes = True
    bsdf_soil = mat_soil.node_tree.nodes.get("Principled BSDF")
    if bsdf_soil:
        bsdf_soil.inputs["Base Color"].default_value = (0.09, 0.06, 0.04, 1.0)
        bsdf_soil.inputs["Roughness"].default_value = 0.95

    # 3. Mature Foliage Leaf
    mat_leaf = bpy.data.materials.new(name="PlantLeaf")
    mat_leaf.use_nodes = True
    bsdf_leaf = mat_leaf.node_tree.nodes.get("Principled BSDF")
    if bsdf_leaf:
        # Rich tropical green
        bsdf_leaf.inputs["Base Color"].default_value = (0.04, 0.23, 0.07, 1.0)
        bsdf_leaf.inputs["Roughness"].default_value = 0.25
        if "Subsurface Weight" in bsdf_leaf.inputs:
            bsdf_leaf.inputs["Subsurface Weight"].default_value = 0.12
            bsdf_leaf.inputs["Subsurface Radius"].default_value = (
                0.05,
                0.25,
                0.04,
            )

    # 4. Young Leaf / Center Shoot
    mat_young_leaf = bpy.data.materials.new(name="YoungLeaf")
    mat_young_leaf.use_nodes = True
    bsdf_young = mat_young_leaf.node_tree.nodes.get("Principled BSDF")
    if bsdf_young:
        # Lighter fresh green
        bsdf_young.inputs["Base Color"].default_value = (
            0.12,
            0.38,
            0.09,
            1.0,
        )
        bsdf_young.inputs["Roughness"].default_value = 0.22

    return mat_pot, mat_soil, mat_leaf, mat_young_leaf


def create_pot(mat_pot):
    """Generates a wide, shallow, low-profile bowl container with a foot ring."""
    bm = bmesh.new()

    # Profile points defining (Radius, Height Z) from bottom center to rim inner edge
    profile_pts = [
        (0.00, 0.000),  # Bottom center inner base
        (0.18, 0.000),  # Foot ring outer bottom
        (0.20, 0.012),  # Foot ring transition
        (0.22, 0.020),  # Base junction
        (0.34, 0.040),  # Lower bowl outward expansion
        (0.43, 0.085),  # Mid bowl max width
        (0.44, 0.130),  # Upper bowl subtle taper
        (0.43, 0.155),  # Outer rim radius
        (0.42, 0.162),  # Rim top peak
        (0.40, 0.160),  # Inner rim lip
        (0.38, 0.120),  # Inner wall slope
        (0.36, 0.060),  # Inner cavity floor outer
        (0.00, 0.060),  # Inner cavity center
    ]

    segments = 48
    rings = []

    for r, z in profile_pts:
        ring = []
        if r == 0.0:
            v = bm.verts.new((0.0, 0.0, z))
            ring.append(v)
        else:
            for i in range(segments):
                angle = 2.0 * math.pi * i / segments
                x = r * math.cos(angle)
                y = r * math.sin(angle)
                v = bm.verts.new((x, y, z))
                ring.append(v)
        rings.append(ring)

    bm.verts.ensure_lookup_table()

    # Build faces between profile rings
    for k in range(len(rings) - 1):
        r1 = rings[k]
        r2 = rings[k + 1]

        if len(r1) == 1:
            # Bottom pole fan
            v_center = r1[0]
            for i in range(segments):
                v_next = r2[(i + 1) % segments]
                v_curr = r2[i]
                bm.faces.new((v_center, v_curr, v_next))
        elif len(r2) == 1:
            # Top/Inner pole fan
            v_center = r2[0]
            for i in range(segments):
                v_curr = r1[i]
                v_next = r1[(i + 1) % segments]
                bm.faces.new((v_center, v_curr, v_next))
        else:
            # Quad strip
            for i in range(segments):
                i_next = (i + 1) % segments
                bm.faces.new((r1[i], r1[i_next], r2[i_next], r2[i]))

    bm.normal_update()

    mesh = bpy.data.meshes.new("PastelLavenderBowl")
    bm.to_mesh(mesh)
    bm.free()

    pot_obj = bpy.data.objects.new("PastelLavenderBowl", mesh)
    bpy.context.collection.objects.link(pot_obj)
    pot_obj.data.materials.append(mat_pot)

    # Modifiers: Subdivision Surface for smooth porcelain ceramic look
    subsurf = pot_obj.modifiers.new(name="Subsurf", type="SUBSURF")
    subsurf.levels = 2
    subsurf.render_levels = 2

    # Smooth shading
    for poly in pot_obj.data.polygons:
        poly.use_smooth = True

    return pot_obj


def create_soil(mat_soil):
    """Creates textured soil surface slightly inside the container."""
    bm = bmesh.new()

    z_soil = 0.140
    r_max = 0.395
    radial_steps = 18
    angular_steps = 36

    rings = []

    # Center vertex
    v_center = bm.verts.new(
        (0.0, 0.0, z_soil + 0.022)
    )  # Mounded slightly in center
    rings.append([v_center])

    for r_idx in range(1, radial_steps + 1):
        norm_r = r_idx / radial_steps
        r = r_max * norm_r
        # Mound height curve + noise
        mound = 0.022 * math.cos(norm_r * math.pi * 0.5)
        ring = []

        for a_idx in range(angular_steps):
            angle = 2.0 * math.pi * a_idx / angular_steps
            # Procedural noise displacement for natural rough soil surface
            noise_z = (
                math.sin(angle * 5.0 + norm_r * 12.0) * 0.004
                + (random.random() - 0.5) * 0.007
            )
            noise_r = (random.random() - 0.5) * 0.005

            x = (r + noise_r) * math.cos(angle)
            y = (r + noise_r) * math.sin(angle)
            z = z_soil + mound + noise_z
            ring.append(bm.verts.new((x, y, z)))
        rings.append(ring)

    bm.verts.ensure_lookup_table()

    # Center fan
    for i in range(angular_steps):
        v_next = rings[1][(i + 1) % angular_steps]
        v_curr = rings[1][i]
        bm.faces.new((v_center, v_curr, v_next))

    # Grid rings
    for k in range(1, radial_steps):
        r1 = rings[k]
        r2 = rings[k + 1]
        for i in range(angular_steps):
            i_next = (i + 1) % angular_steps
            bm.faces.new((r1[i], r1[i_next], r2[i_next], r2[i]))

    bm.normal_update()

    mesh = bpy.data.meshes.new("SoilSurface")
    bm.to_mesh(mesh)
    bm.free()

    soil_obj = bpy.data.objects.new("SoilSurface", mesh)
    bpy.context.collection.objects.link(soil_obj)
    soil_obj.data.materials.append(mat_soil)

    # Scatter small organic soil clumps / pebbles for detail
    scatter_soil_clumps(mat_soil, soil_obj)

    return soil_obj


def scatter_soil_clumps(mat_soil, parent_obj):
    """Scatters small irregular soil particles over the soil surface."""
    for i in range(35):
        rad = random.uniform(0.004, 0.012)
        dist = random.uniform(0.04, 0.35)
        ang = random.uniform(0, 2.0 * math.pi)

        x = dist * math.cos(ang)
        y = dist * math.sin(ang)
        z = 0.140 + 0.02 * math.cos((dist / 0.395) * math.pi * 0.5)

        # Create low-poly sphere lump
        bm = bmesh.new()
        bmesh.ops.create_icosphere(bm, subdivisions=1, radius=rad)
        for v in bm.verts:
            v.co.x += (random.random() - 0.5) * rad * 0.5
            v.co.y += (random.random() - 0.5) * rad * 0.5
            v.co.z += (random.random() - 0.5) * rad * 0.5

        mesh = bpy.data.meshes.new(f"SoilClump_{i}")
        bm.to_mesh(mesh)
        bm.free()

        clump = bpy.data.objects.new(f"SoilClump_{i}", mesh)
        clump.location = (x, y, z)
        clump.rotation_euler = (
            random.uniform(0, 3.14),
            random.uniform(0, 3.14),
            random.uniform(0, 3.14),
        )
        bpy.context.collection.objects.link(clump)
        clump.data.materials.append(mat_soil)
        clump.parent = parent_obj


def build_leaf_bmesh(
    length, width, arch, fold, wave, nu=16, nv=11, mat_leaf=None
):
    """Generates a parametric broad leaf blade bmesh."""
    bm = bmesh.new()
    grid = []

    for i in range(nu):
        u = i / (nu - 1)

        # Organic leaf blade contour envelope
        if u < 0.08:
            env = (u / 0.08) ** 0.55
        else:
            env = (
                math.sin(math.pi * ((u - 0.08) / 0.92) ** 0.72) ** 0.65
                * (1.0 - 0.18 * u)
            )

        y = u * length
        z_arch = -arch * (u**1.75)

        row = []
        for j in range(nv):
            v_factor = (j / (nv - 1)) * 2.0 - 1.0  # Range -1 to +1
            x = v_factor * (width / 2.0) * env

            # V-fold cross section (midrib raised, sides dip down)
            z_fold = -abs(v_factor) * fold * env
            # Gentle natural edge undulation
            z_wave = (
                math.sin(u * math.pi * 3.5 + abs(v_factor) * 1.5)
                * wave
                * (abs(v_factor) ** 1.3)
                * env
            )

            z = z_arch + z_fold + z_wave
            vert = bm.verts.new((x, y, z))
            row.append(vert)
        grid.append(row)

    bm.verts.ensure_lookup_table()

    # Build quad faces for leaf blade
    for i in range(nu - 1):
        for j in range(nv - 1):
            v1 = grid[i][j]
            v2 = grid[i + 1][j]
            v3 = grid[i + 1][j + 1]
            v4 = grid[i][j + 1]
            bm.faces.new((v1, v2, v3, v4))

    bm.normal_update()
    return bm


def build_stem_bmesh(
    p0, p1, p2, r_base=0.007, r_top=0.0035, segments=12, radial_steps=8
):
    """Generates a smooth 3D curved cylinder petiole stem from p0 to p2 via control point p1."""
    bm = bmesh.new()
    rings = []

    for i in range(segments + 1):
        t = i / segments
        # Quadratic Bezier formulation
        pos = (1.0 - t) ** 2 * p0 + 2.0 * (1.0 - t) * t * p1 + (t**2) * p2

        # Tangent vector
        tangent = (
            2.0 * (1.0 - t) * (p1 - p0) + 2.0 * t * (p2 - p1)
        ).normalized()

        # Local coordinate frame perpendicular to tangent
        up_ref = Vector((0.0, 0.0, 1.0))
        if abs(tangent.dot(up_ref)) > 0.92:
            up_ref = Vector((1.0, 0.0, 0.0))
        right = tangent.cross(up_ref).normalized()
        up_norm = right.cross(tangent).normalized()

        r = r_base * (1.0 - t) + r_top * t

        ring_verts = []
        for j in range(radial_steps):
            angle = 2.0 * math.pi * j / radial_steps
            offset = right * (r * math.cos(angle)) + up_norm * (
                r * math.sin(angle)
            )
            v = bm.verts.new(pos + offset)
            ring_verts.append(v)
        rings.append(ring_verts)

    bm.verts.ensure_lookup_table()

    # Create tube quads
    for i in range(segments):
        for j in range(radial_steps):
            next_j = (j + 1) % radial_steps
            v1 = rings[i][j]
            v2 = rings[i + 1][j]
            v3 = rings[i + 1][next_j]
            v4 = rings[i][next_j]
            bm.faces.new((v1, v2, v3, v4))

    bm.normal_update()
    return bm


def get_transform_matrix(target_pos, tangent_dir, roll_angle=0.0):
    """Computes a 4x4 transformation matrix aligning local +Y along tangent_dir at target_pos."""
    forward = tangent_dir.normalized()
    up_ref = Vector((0.0, 0.0, 1.0))
    if abs(forward.dot(up_ref)) > 0.94:
        up_ref = Vector((1.0, 0.0, 0.0))

    right = forward.cross(up_ref).normalized()
    up = right.cross(forward).normalized()

    # Apply roll around local forward axis
    rot_roll = Matrix.Rotation(roll_angle, 3, forward)
    right = rot_roll @ right
    up = rot_roll @ up

    mat4 = Matrix.Identity(4)
    mat4.col[0] = right.to_4d()
    mat4.col[0].w = 0.0
    mat4.col[1] = forward.to_4d()
    mat4.col[1].w = 0.0
    mat4.col[2] = up.to_4d()
    mat4.col[2].w = 0.0
    mat4.col[3] = target_pos.to_4d()
    mat4.col[3].w = 1.0

    return mat4


def build_plant_foliage(mat_leaf, mat_young_leaf):
    """Assembles all leaves and stems into a full, lush foliage mesh."""
    master_bm_leaf = bmesh.new()
    master_bm_young = bmesh.new()

    # Leaf placement tiers (Outer broad draping, Middle arching, Inner upright)
    tiers = [
        # Outer tier: large broad leaves arching low over the lavender rim
        {
            "count": 11,
            "r_stem_range": (0.04, 0.11),
            "reach_range": (0.38, 0.48),
            "height_range": (0.18, 0.25),
            "length_range": (0.34, 0.42),
            "width_range": (0.14, 0.18),
            "arch_range": (0.12, 0.18),
            "fold_range": (0.015, 0.025),
            "mat": mat_leaf,
            "master": master_bm_leaf,
        },
        # Middle tier: medium leaves filling the mid canopy
        {
            "count": 10,
            "r_stem_range": (0.03, 0.08),
            "reach_range": (0.24, 0.35),
            "height_range": (0.26, 0.36),
            "length_range": (0.26, 0.34),
            "width_range": (0.11, 0.15),
            "arch_range": (0.07, 0.12),
            "fold_range": (0.012, 0.020),
            "mat": mat_leaf,
            "master": master_bm_leaf,
        },
        # Inner tier: younger leaves standing more upright in center
        {
            "count": 7,
            "r_stem_range": (0.01, 0.05),
            "reach_range": (0.12, 0.22),
            "height_range": (0.32, 0.44),
            "length_range": (0.18, 0.25),
            "width_range": (0.08, 0.12),
            "arch_range": (0.03, 0.07),
            "fold_range": (0.008, 0.015),
            "mat": mat_young_leaf,
            "master": master_bm_young,
        },
    ]

    for tier in tiers:
        count = tier["count"]
        angle_step = (2.0 * math.pi) / count
        angle_offset = random.uniform(0, math.pi)

        for i in range(count):
            angle = i * angle_step + angle_offset + random.uniform(-0.18, 0.18)

            r_stem = random.uniform(*tier["r_stem_range"])
            reach = random.uniform(*tier["reach_range"])
            h_leaf = random.uniform(*tier["height_range"])

            p0 = Vector(
                (
                    r_stem * math.cos(angle),
                    r_stem * math.sin(angle),
                    0.150,  # Soil top level junction
                )
            )

            p2 = Vector(
                (
                    reach * math.cos(angle + random.uniform(-0.1, 0.1)),
                    reach * math.sin(angle + random.uniform(-0.1, 0.1)),
                    h_leaf,
                )
            )

            # Control point for smooth curved stem
            mid_height_lift = (h_leaf - 0.150) * random.uniform(0.55, 0.75)
            p1 = (p0 + p2) * 0.5 + Vector((0.0, 0.0, mid_height_lift))

            # Stem geometry
            stem_bm = build_stem_bmesh(
                p0,
                p1,
                p2,
                r_base=random.uniform(0.006, 0.008),
                r_top=random.uniform(0.003, 0.0045),
            )

            # Leaf blade geometry
            length = random.uniform(*tier["length_range"])
            width = random.uniform(*tier["width_range"])
            arch = random.uniform(*tier["arch_range"])
            fold = random.uniform(*tier["fold_range"])
            wave = random.uniform(0.004, 0.008)

            leaf_bm = build_leaf_bmesh(length, width, arch, fold, wave)

            # Align leaf base to stem end P2 along stem tangent
            tangent = (2.0 * (p2 - p1)).normalized()
            roll = random.uniform(-0.25, 0.25)
            transform_mat = get_transform_matrix(
                p2, tangent, roll_angle=roll
            )

            # Transform leaf vertices
            for v in leaf_bm.verts:
                v.co = transform_mat @ v.co

            # Append stem to master bmesh
            v_map = {}
            for v in stem_bm.verts:
                v_map[v] = tier["master"].verts.new(v.co)
            for f in stem_bm.faces:
                tier["master"].faces.new([v_map[v] for v in f.verts])

            # Append leaf blade to master bmesh
            v_map = {}
            for v in leaf_bm.verts:
                v_map[v] = tier["master"].verts.new(v.co)
            for f in leaf_bm.faces:
                tier["master"].faces.new([v_map[v] for v in f.verts])

            stem_bm.free()
            leaf_bm.free()

    # Add 2 unfurling central leaf shoots
    for j in range(2):
        angle_shoot = random.uniform(0, 2 * math.pi)
        r_shoot = random.uniform(0.005, 0.02)
        p0 = Vector(
            (
                r_shoot * math.cos(angle_shoot),
                r_shoot * math.sin(angle_shoot),
                0.150,
            )
        )
        p1 = p0 + Vector(
            (random.uniform(-0.01, 0.01), random.uniform(-0.01, 0.01), 0.20)
        )
        p2 = p0 + Vector(
            (random.uniform(-0.02, 0.02), random.uniform(-0.02, 0.02), 0.42)
        )
        shoot_stem = build_stem_bmesh(
            p0, p1, p2, r_base=0.006, r_top=0.0025, segments=10
        )
        v_map = {}
        for v in shoot_stem.verts:
            v_map[v] = master_bm_young.verts.new(v.co)
        for f in shoot_stem.faces:
            master_bm_young.faces.new([v_map[v] for v in f.verts])
        shoot_stem.free()

    # Convert bmeshes into Blender Objects
    foliage_objects = []

    for name, bm_data, mat in [
        ("MainFoliage", master_bm_leaf, mat_leaf),
        ("YoungFoliage", master_bm_young, mat_young_leaf),
    ]:
        bm_data.normal_update()
        mesh = bpy.data.meshes.new(name)
        bm_data.to_mesh(mesh)
        bm_data.free()

        obj = bpy.data.objects.new(name, mesh)
        bpy.context.collection.objects.link(obj)
        obj.data.materials.append(mat)

        # Solidify for realistic leaf blade thickness
        mod_sol = obj.modifiers.new(name="Solidify", type="SOLIDIFY")
        mod_sol.thickness = 0.0016
        mod_sol.offset = 0.0

        # Subsurf for ultra-smooth organic flexure
        mod_sub = obj.modifiers.new(name="Subsurf", type="SUBSURF")
        mod_sub.levels = 1
        mod_sub.render_levels = 2

        for poly in obj.data.polygons:
            poly.use_smooth = True

        foliage_objects.append(obj)

    return foliage_objects


def setup_view_and_lighting():
    """Sets up camera for elevated three-quarter perspective and balanced soft lighting."""
    # 1. Camera positioning (elevated 3/4 perspective)
    cam_data = bpy.data.cameras.new("ViewCamera")
    cam_data.lens = 55  # 55mm product photography lens
    cam_obj = bpy.data.objects.new("ViewCamera", cam_data)
    bpy.context.collection.objects.link(cam_obj)

    cam_obj.location = Vector((1.15, -1.15, 0.85))

    # Point camera towards center of plant foliage (~ Z = 0.22m)
    target = Vector((0.0, 0.0, 0.22))
    direction = target - cam_obj.location
    rot_quat = direction.to_track_quat("-Z", "Y")
    cam_obj.rotation_euler = rot_quat.to_euler()

    bpy.context.scene.camera = cam_obj

    # 2. Lighting Setup
    # Key Light (Soft, warm elevated front-right area light)
    key_light_data = bpy.data.lights.new(name="KeyLight", type="AREA")
    key_light_data.energy = 180.0
    key_light_data.size = 1.6
    key_light_data.color = (1.0, 0.96, 0.92)
    key_light = bpy.data.objects.new("KeyLight", key_light_data)
    key_light.location = (1.4, -1.1, 1.8)
    key_light.rotation_euler = (
        (target - key_light.location).to_track_quat("-Z", "Y").to_euler()
    )
    bpy.context.collection.objects.link(key_light)

    # Fill Light (Cooler, soft left side light)
    fill_light_data = bpy.data.lights.new(name="FillLight", type="AREA")
    fill_light_data.energy = 65.0
    fill_light_data.size = 2.0
    fill_light_data.color = (0.90, 0.94, 1.0)
    fill_light = bpy.data.objects.new("FillLight", fill_light_data)
    fill_light.location = (-1.5, -1.0, 1.2)
    fill_light.rotation_euler = (
        (target - fill_light.location).to_track_quat("-Z", "Y").to_euler()
    )
    bpy.context.collection.objects.link(fill_light)

    # Rim / Back Light (To highlight leaf edges and lavender bowl profile)
    rim_light_data = bpy.data.lights.new(name="RimLight", type="AREA")
    rim_light_data.energy = 110.0
    rim_light_data.size = 1.0
    rim_light_data.color = (1.0, 1.0, 1.0)
    rim_light = bpy.data.objects.new("RimLight", rim_light_data)
    rim_light.location = (-0.4, 1.6, 1.4)
    rim_light.rotation_euler = (
        (target - rim_light.location).to_track_quat("-Z", "Y").to_euler()
    )
    bpy.context.collection.objects.link(rim_light)


def main():
    clear_scene()

    # Materials
    mat_pot, mat_soil, mat_leaf, mat_young_leaf = create_materials()

    # Geometry creation
    pot = create_pot(mat_pot)
    soil = create_soil(mat_soil)
    foliage = build_plant_foliage(mat_leaf, mat_young_leaf)

    # Presentation Setup
    setup_view_and_lighting()


if __name__ == "__main__":
    main()
