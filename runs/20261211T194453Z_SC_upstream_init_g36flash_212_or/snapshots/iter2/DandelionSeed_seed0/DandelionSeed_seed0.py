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
    # 1. Achene Material (Dark brown/tan, organic matte)
    mat_achene = bpy.data.materials.new(name="Mat_Achene")
    mat_achene.use_nodes = True
    nodes = mat_achene.node_tree.nodes
    bsdf = nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs["Base Color"].default_value = (0.12, 0.08, 0.05, 1.0)
        bsdf.inputs["Roughness"].default_value = 0.85

    # 2. Stalk Material (Pale straw / tan-greenish)
    mat_stalk = bpy.data.materials.new(name="Mat_Stalk")
    mat_stalk.use_nodes = True
    nodes = mat_stalk.node_tree.nodes
    bsdf = nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs["Base Color"].default_value = (0.55, 0.50, 0.38, 1.0)
        bsdf.inputs["Roughness"].default_value = 0.6

    # 3. Pappus Material (Bright clean translucent white)
    mat_pappus = bpy.data.materials.new(name="Mat_Pappus")
    mat_pappus.use_nodes = True
    nodes = mat_pappus.node_tree.nodes
    bsdf = nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs["Base Color"].default_value = (0.98, 0.98, 0.96, 1.0)
        bsdf.inputs["Roughness"].default_value = 0.25
        if "Subsurface Weight" in bsdf.inputs:
            bsdf.inputs["Subsurface Weight"].default_value = 0.4
        if "Emission Color" in bsdf.inputs:
            bsdf.inputs["Emission Color"].default_value = (0.2, 0.2, 0.2, 1.0)

    return mat_achene, mat_stalk, mat_pappus


def build_dandelion_seed():
    clear_scene()

    bm = bmesh.new()

    # Material Slot Indices: 0: Achene, 1: Stalk, 2: Pappus

    # -------------------------------------------------------------
    # 1. ACHENE (Slender, elongated, longitudinally ribbed seed body)
    # -------------------------------------------------------------
    z_achene_bottom = -1.8
    z_achene_top = 0.0
    achene_length = z_achene_top - z_achene_bottom

    rings = 24
    segments = 16
    num_ribs = 8

    achene_grid = []
    for r_idx in range(rings + 1):
        t = r_idx / rings  # 0.0 at bottom to 1.0 at top
        z = z_achene_bottom + t * achene_length

        # Slender spindle shape: narrow base, slight swell, tapering to beak base
        if t < 0.1:
            base_r = 0.02 + (t / 0.1) * 0.05
        elif t < 0.7:
            factor = (t - 0.1) / 0.6
            base_r = 0.07 + 0.045 * math.sin(factor * math.pi)
        else:
            factor = (t - 0.7) / 0.3
            base_r = 0.075 * (1.0 - factor * 0.65)

        ring_verts = []
        for s_idx in range(segments):
            angle = (2.0 * math.pi * s_idx) / segments

            # Sharp longitudinal ribs
            rib = 0.15 * math.cos(num_ribs * angle)
            radius = base_r * (1.0 + rib)

            # Tiny upward barbs/spines near top of achene
            barb_offset_r = 0.0
            barb_offset_z = 0.0
            if t > 0.65 and (s_idx % 2 == 0):
                barb_phase = math.sin((t - 0.65) / 0.35 * math.pi * 4.0)
                if barb_phase > 0:
                    barb_offset_r = 0.012 * barb_phase
                    barb_offset_z = 0.008 * barb_phase

            x = (radius + barb_offset_r) * math.cos(angle)
            y = (radius + barb_offset_r) * math.sin(angle)
            actual_z = z + barb_offset_z

            v = bm.verts.new((x, y, actual_z))
            ring_verts.append(v)
        achene_grid.append(ring_verts)

    # Faces for achene body
    for r in range(rings):
        for s in range(segments):
            s_next = (s + 1) % segments
            f = bm.faces.new(
                (
                    achene_grid[r][s],
                    achene_grid[r][s_next],
                    achene_grid[r + 1][s_next],
                    achene_grid[r + 1][s],
                )
            )
            f.material_index = 0

    # Cap bottom of achene
    bottom_center = bm.verts.new((0.0, 0.0, z_achene_bottom))
    for s in range(segments):
        s_next = (s + 1) % segments
        f = bm.faces.new(
            (bottom_center, achene_grid[0][s_next], achene_grid[0][s])
        )
        f.material_index = 0

    # -------------------------------------------------------------
    # 2. STALK (Long thin beak)
    # -------------------------------------------------------------
    z_stalk_top = 4.2
    stalk_rings = 30
    stalk_segments = 8

    stalk_grid = []
    for r_idx in range(stalk_rings + 1):
        t = r_idx / stalk_rings
        z = z_achene_top + t * (z_stalk_top - z_achene_top)

        # Subtle organic curve
        curve_x = 0.018 * math.sin(t * math.pi * 1.2)
        curve_y = 0.012 * (1.0 - math.cos(t * math.pi))

        # Radius: starts tapering from achene top, uniform thin stem, flared top crown
        if t < 0.08:
            r_stalk = 0.026 - (t / 0.08) * 0.013
        elif t > 0.92:
            r_stalk = 0.013 + ((t - 0.92) / 0.08) * 0.04
        else:
            r_stalk = 0.013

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

    # Transition from achene top to stalk base
    top_achene_ring = achene_grid[-1]
    bottom_stalk_ring = stalk_grid[0]
    for s in range(segments):
        s_next = (s + 1) % segments
        st_s = (s * stalk_segments) // segments
        st_s_next = ((s + 1) * stalk_segments) // segments
        if st_s_next == st_s:
            st_s_next = (st_s + 1) % stalk_segments
        f = bm.faces.new(
            (
                top_achene_ring[s],
                top_achene_ring[s_next],
                bottom_stalk_ring[st_s_next % stalk_segments],
                bottom_stalk_ring[st_s],
            )
        )
        f.material_index = 1

    top_center_x = 0.018 * math.sin(1.0 * math.pi * 1.2)
    top_center_y = 0.012 * (1.0 - math.cos(1.0 * math.pi))
    stalk_top_center = Vector((top_center_x, top_center_y, z_stalk_top))

    # -------------------------------------------------------------
    # 3. PAPPUS (Radiating parasol of white fine filaments)
    # -------------------------------------------------------------
    num_rays = 110
    random.seed(42)

    for i in range(num_rays):
        azimuth = (2.0 * math.pi * i) / num_rays + random.uniform(
            -0.02, 0.02
        )

        # Spread angle (parasol cone ~ 62 to 78 degrees from vertical)
        polar_angle = math.radians(random.uniform(62.0, 78.0))
        ray_len = random.uniform(2.2, 2.6)

        dir_vec = Vector(
            (
                math.sin(polar_angle) * math.cos(azimuth),
                math.sin(polar_angle) * math.sin(azimuth),
                math.cos(polar_angle),
            )
        ).normalized()

        perp_vec = dir_vec.cross(Vector((0, 0, 1)))
        if perp_vec.length < 1e-4:
            perp_vec = dir_vec.cross(Vector((1, 0, 0)))
        perp_vec.normalize()

        filament_steps = 12
        prev_v_left = None
        prev_v_right = None

        for step in range(filament_steps + 1):
            frac = step / filament_steps

            # Slight upward arch near center, soft downward droop near tip
            droop = -0.12 * (frac**1.8) + 0.03 * math.sin(frac * math.pi)
            pos = (
                stalk_top_center
                + dir_vec * (ray_len * frac)
                + Vector((0, 0, droop))
            )

            width = (1.0 - frac * 0.8) * 0.007

            v_left = bm.verts.new(pos - perp_vec * width)
            v_right = bm.verts.new(pos + perp_vec * width)

            if prev_v_left and prev_v_right:
                f = bm.faces.new(
                    (prev_v_left, prev_v_right, v_right, v_left)
                )
                f.material_index = 2

            # Fine lateral barbules (cilia along filaments)
            if 2 <= step <= filament_steps - 1:
                barb_len = (1.0 - frac * 0.5) * random.uniform(0.08, 0.14)
                for side in [-1, 1]:
                    barb_dir = (
                        dir_vec
                        + perp_vec * (side * 0.7)
                        + Vector((0, 0, 0.18))
                    ).normalized()

                    barb_end = pos + barb_dir * barb_len
                    bv1 = bm.verts.new(pos - perp_vec * 0.002)
                    bv2 = bm.verts.new(pos + perp_vec * 0.002)
                    bv3 = bm.verts.new(barb_end)

                    fb = bm.faces.new((bv1, bv2, bv3))
                    fb.material_index = 2

            prev_v_left = v_left
            prev_v_right = v_right

    # Final Mesh Assembly
    mesh = bpy.data.meshes.new("DandelionSeedMesh")
    bm.to_mesh(mesh)
    bm.free()

    obj = bpy.data.objects.new("Dandelion_Seed", mesh)
    bpy.context.collection.objects.link(obj)

    mat_achene, mat_stalk, mat_pappus = create_materials()
    obj.data.materials.append(mat_achene)
    obj.data.materials.append(mat_stalk)
    obj.data.materials.append(mat_pappus)

    for poly in obj.data.polygons:
        poly.use_smooth = True

    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)

    return obj


build_dandelion_seed()