import math
import random
import bmesh
import bpy
from mathutils import Vector


def clear_scene():
    bpy.ops.object.select_all(action="SELECT")
    bpy.ops.object.delete(confirm=False)
    for collection in (
        bpy.data.meshes,
        bpy.data.materials,
        bpy.data.curves,
        bpy.data.images,
    ):
        for item in list(collection):
            collection.remove(item)


def create_materials():
    # 1. Achene Material (Dark Brown, rough, organic)
    mat_achene = bpy.data.materials.new(name="Mat_Achene")
    mat_achene.use_nodes = True
    nodes = mat_achene.node_tree.nodes
    bsdf = nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs["Base Color"].default_value = (0.08, 0.045, 0.025, 1.0)
        bsdf.inputs["Roughness"].default_value = 0.85

    # 2. Stalk Material (Pale tan / light greenish brown)
    mat_stalk = bpy.data.materials.new(name="Mat_Stalk")
    mat_stalk.use_nodes = True
    nodes = mat_stalk.node_tree.nodes
    bsdf = nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs["Base Color"].default_value = (0.42, 0.38, 0.28, 1.0)
        bsdf.inputs["Roughness"].default_value = 0.55

    # 3. Pappus Material (Soft delicate white)
    mat_pappus = bpy.data.materials.new(name="Mat_Pappus")
    mat_pappus.use_nodes = True
    nodes = mat_pappus.node_tree.nodes
    bsdf = nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs["Base Color"].default_value = (0.95, 0.94, 0.92, 1.0)
        bsdf.inputs["Roughness"].default_value = 0.3
        if "Subsurface Weight" in bsdf.inputs:
            bsdf.inputs["Subsurface Weight"].default_value = 0.3

    return mat_achene, mat_stalk, mat_pappus


def build_dandelion_seed():
    clear_scene()

    bm = bmesh.new()

    # Material slots:
    # Index 0: Achene, Index 1: Stalk, Index 2: Pappus

    # -------------------------------------------------------------
    # 1. ACHENE (Elongated ribbed seed body with tiny barbs)
    # -------------------------------------------------------------
    z_achene_bottom = 0.0
    z_achene_top = 1.35
    achene_length = z_achene_top - z_achene_bottom

    rings = 32
    segments = 16

    achene_grid = []
    for r_idx in range(rings + 1):
        t = r_idx / rings  # 0.0 to 1.0
        z = z_achene_bottom + t * achene_length

        # Spindle shape profile (tapered base, swelling in middle, narrowing at top)
        base_radius = 0.115 * math.sin(t * math.pi) ** 0.6
        if t < 0.08:
            base_radius = 0.015 + t * 0.95

        ring_verts = []
        for s_idx in range(segments):
            angle = (2.0 * math.pi * s_idx) / segments

            # 16 longitudinal ribs along the body
            rib = 0.16 * math.cos(segments * angle)
            radius = base_radius * (1.0 + rib)

            # Tiny upward barbs/spines near top section (upper 35%)
            barb_offset_z = 0.0
            barb_offset_r = 0.0
            if t > 0.62 and (s_idx % 2 == 0):
                barb_phase = math.sin((t - 0.62) / 0.38 * math.pi * 5.0)
                if barb_phase > 0:
                    barb_offset_r = 0.022 * barb_phase
                    barb_offset_z = 0.012 * barb_phase

            x = (radius + barb_offset_r) * math.cos(angle)
            y = (radius + barb_offset_r) * math.sin(angle)
            actual_z = z + barb_offset_z

            v = bm.verts.new((x, y, actual_z))
            ring_verts.append(v)
        achene_grid.append(ring_verts)

    # Create achene faces
    for r in range(rings):
        for s in range(segments):
            s_next = (s + 1) % segments
            v1 = achene_grid[r][s]
            v2 = achene_grid[r][s_next]
            v3 = achene_grid[r + 1][s_next]
            v4 = achene_grid[r + 1][s]

            face = bm.faces.new((v1, v2, v3, v4))
            face.material_index = 0

    # Cap bottom of achene
    bottom_center = bm.verts.new((0, 0, z_achene_bottom))
    for s in range(segments):
        s_next = (s + 1) % segments
        f = bm.faces.new(
            (bottom_center, achene_grid[0][s_next], achene_grid[0][s])
        )
        f.material_index = 0

    # -------------------------------------------------------------
    # 2. STALK (Thin beak connecting achene to pappus)
    # -------------------------------------------------------------
    z_stalk_top = 4.5
    stalk_rings = 28
    stalk_segments = 8

    stalk_grid = []
    for r_idx in range(stalk_rings + 1):
        t = r_idx / stalk_rings
        z = z_achene_top + t * (z_stalk_top - z_achene_top)

        # Gentle natural curvature
        curve_x = 0.025 * math.sin(t * math.pi * 1.4)
        curve_y = 0.015 * (1.0 - math.cos(t * math.pi))

        # Radius: thin main shaft, slight expansion at top crown
        r_stalk = 0.016 - 0.004 * math.sin(t * math.pi)
        if t > 0.90:
            r_stalk += (t - 0.90) * 0.22

        ring_verts = []
        for s_idx in range(stalk_segments):
            angle = (2.0 * math.pi * s_idx) / stalk_segments
            x = curve_x + r_stalk * math.cos(angle)
            y = curve_y + r_stalk * math.sin(angle)
            v = bm.verts.new((x, y, z))
            ring_verts.append(v)
        stalk_grid.append(ring_verts)

    for r in range(stalk_rings):
        for s in range(stalk_segments):
            s_next = (s + 1) % stalk_segments
            f = bm.faces.new(
                (
                    stalk_grid[r][s],
                    stalk_grid[r][s_next],
                    stalk_grid[r + 1][s_next],
                    stalk_grid[r + 1][s],
                )
            )
            f.material_index = 1

    # Transition bridge from achene top to stalk base
    top_achene_ring = achene_grid[-1]
    bottom_stalk_ring = stalk_grid[0]
    for s in range(segments):
        s_next = (s + 1) % segments
        st_s = s % stalk_segments
        st_s_next = (s + 1) % stalk_segments
        f = bm.faces.new(
            (
                top_achene_ring[s],
                top_achene_ring[s_next],
                bottom_stalk_ring[st_s_next],
                bottom_stalk_ring[st_s],
            )
        )
        f.material_index = 1

    # Top center coordinate of stalk
    top_center_x = 0.025 * math.sin(1.0 * math.pi * 1.4)
    top_center_y = 0.015 * (1.0 - math.cos(1.0 * math.pi))
    top_center_z = z_stalk_top
    stalk_top_center = Vector((top_center_x, top_center_y, top_center_z))

    # -------------------------------------------------------------
    # 3. PAPPUS (Radiating parasol of white fine filaments with side cilia)
    # -------------------------------------------------------------
    num_rays = 92
    random.seed(101)

    for i in range(num_rays):
        # Radial angle around Z axis with subtle variation
        azimuth = (2.0 * math.pi * i) / num_rays + random.uniform(
            -0.025, 0.025
        )

        # Parasol spread angle (polar angle from Z axis: ~60 to 76 degrees)
        polar_angle = math.radians(random.uniform(58.0, 77.0))

        # Main ray length
        ray_len = random.uniform(1.8, 2.2)

        # Main directional vector radiating outwards/upwards
        dir_vec = Vector(
            (
                math.sin(polar_angle) * math.cos(azimuth),
                math.sin(polar_angle) * math.sin(azimuth),
                math.cos(polar_angle),
            )
        ).normalized()

        # Perpendicular vector for constructing ribbon width
        perp_vec = dir_vec.cross(Vector((0, 0, 1)))
        if perp_vec.length < 1e-4:
            perp_vec = dir_vec.cross(Vector((1, 0, 0)))
        perp_vec.normalize()

        filament_steps = 10
        prev_v_left = None
        prev_v_right = None

        for step in range(filament_steps + 1):
            frac = step / filament_steps

            # Soft natural downward droop towards tips
            droop_offset = Vector((0, 0, -0.14 * (frac**1.7)))

            pos = (
                stalk_top_center + dir_vec * (ray_len * frac) + droop_offset
            )
            width = (1.0 - frac * 0.85) * 0.0065

            v_left = bm.verts.new(pos - perp_vec * width)
            v_right = bm.verts.new(pos + perp_vec * width)

            if prev_v_left and prev_v_right:
                f = bm.faces.new(
                    (prev_v_left, prev_v_right, v_right, v_left)
                )
                f.material_index = 2

            # Add fine side hair barbules along the filament length
            if 2 <= step <= filament_steps - 1:
                barb_len = (1.0 - frac * 0.45) * random.uniform(0.07, 0.13)

                for side in [-1, 1]:
                    barb_dir = (
                        dir_vec
                        + perp_vec * (side * 0.65)
                        + Vector((0, 0, 0.22))
                    ).normalized()

                    barb_start = pos
                    barb_end = barb_start + barb_dir * barb_len

                    bv1 = bm.verts.new(barb_start - perp_vec * 0.0018)
                    bv2 = bm.verts.new(barb_start + perp_vec * 0.0018)
                    bv3 = bm.verts.new(barb_end)

                    fb = bm.faces.new((bv1, bv2, bv3))
                    fb.material_index = 2

            prev_v_left = v_left
            prev_v_right = v_right

    # -------------------------------------------------------------
    # BUILD FINAL OBJECT
    # -------------------------------------------------------------
    mesh = bpy.data.meshes.new("DandelionSeedMesh")
    bm.to_mesh(mesh)
    bm.free()

    obj = bpy.data.objects.new("Dandelion_Seed", mesh)
    bpy.context.collection.objects.link(obj)

    # Attach materials
    mat_achene, mat_stalk, mat_pappus = create_materials()
    obj.data.materials.append(mat_achene)
    obj.data.materials.append(mat_stalk)
    obj.data.materials.append(mat_pappus)

    # Smooth shading across geometry
    for poly in obj.data.polygons:
        poly.use_smooth = True

    # Make active and selected
    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)

    return obj


# Execute construction
build_dandelion_seed()
