import math
import bmesh
import bpy
from mathutils import Matrix, Vector


def clear_scene():
    bpy.ops.object.select_all(action="SELECT")
    bpy.ops.object.delete(confirm=False)
    for block in bpy.data.meshes:
        bpy.data.meshes.remove(block)
    for block in bpy.data.materials:
        bpy.data.materials.remove(block)
    bpy.context.scene.cursor.location = (0, 0, 0)


def create_kitchen_countertop():
    clear_scene()

    mesh = bpy.data.meshes.new("KitchenCountertop_Mesh")
    obj = bpy.data.objects.new("KitchenCountertop", mesh)
    bpy.context.collection.objects.link(obj)
    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)

    bm = bmesh.new()

    def add_block(
        x_min,
        x_max,
        y_min,
        y_max,
        z_min,
        z_max,
        bevel=0.0,
        top_bevel_only=False,
    ):
        dx = abs(x_max - x_min)
        dy = abs(y_max - y_min)
        dz = abs(z_max - z_min)
        cx = (x_min + x_max) / 2.0
        cy = (y_min + y_max) / 2.0
        cz = (z_min + z_max) / 2.0

        res = bmesh.ops.create_cube(
            bm, size=1.0, matrix=Matrix.Translation((cx, cy, cz))
        )
        verts = res["verts"]

        for v in verts:
            v.co.x = cx + (v.co.x - cx) * dx
            v.co.y = cy + (v.co.y - cy) * dy
            v.co.z = cz + (v.co.z - cz) * dz

        if bevel > 0.0:
            eff_bevel = min(bevel, dx * 0.4, dy * 0.4, dz * 0.4)
            edges_to_bevel = []
            for e in bm.edges:
                if all(v in verts for v in e.verts):
                    if top_bevel_only:
                        if all(abs(v.co.z - z_max) < 1e-4 for v in e.verts):
                            edges_to_bevel.append(e)
                    else:
                        edges_to_bevel.append(e)
            if edges_to_bevel:
                bmesh.ops.bevel(
                    bm,
                    geom=edges_to_bevel,
                    offset=eff_bevel,
                    segments=2,
                    profile=0.5,
                )
        return verts

    def add_cylinder(
        center, radius, height, axis="Z", segments=24, bevel=0.0
    ):
        matrix = Matrix.Translation(center)
        if axis == "X":
            matrix @= Matrix.Rotation(math.pi / 2, 4, "Y")
        elif axis == "Y":
            matrix @= Matrix.Rotation(-math.pi / 2, 4, "X")

        res = bmesh.ops.create_cone(
            bm,
            cap_ends=True,
            cap_tris=False,
            segments=segments,
            radius1=radius,
            radius2=radius,
            depth=height,
            matrix=matrix,
        )
        verts = res["verts"]
        if bevel > 0.0:
            edges = [
                e
                for e in bm.edges
                if all(v in verts for v in e.verts) and len(e.link_faces) == 2
            ]
            if edges:
                bmesh.ops.bevel(
                    bm, geom=edges, offset=bevel, segments=2, profile=0.5
                )
        return verts

    def add_arch_pipe(
        center, radius, pipe_radius, segments=16, ring_sides=12
    ):
        cx, cy, cz = center
        prev_ring = None
        for i in range(segments + 1):
            angle = math.pi * (i / segments)
            py = cy - radius * math.sin(angle)
            pz = cz - radius * math.cos(angle)
            ty = -math.cos(angle)
            tz = math.sin(angle)
            ny = tz
            nz = -ty

            ring_verts = []
            for j in range(ring_sides):
                r_angle = 2.0 * math.pi * (j / ring_sides)
                vx = cx + pipe_radius * math.cos(r_angle)
                vy = py + pipe_radius * math.sin(r_angle) * ny
                vz = pz + pipe_radius * math.sin(r_angle) * nz
                v = bm.verts.new((vx, vy, vz))
                ring_verts.append(v)

            if prev_ring is not None:
                for j in range(ring_sides):
                    j_next = (j + 1) % ring_sides
                    bm.faces.new((
                        prev_ring[j],
                        prev_ring[j_next],
                        ring_verts[j_next],
                        ring_verts[j],
                    ))
            prev_ring = ring_verts

    # 1. INTERSECTING COUNTERTOP SLABS
    gap = 0.0015
    bevel_val = 0.005

    # West Slab (around undermount sink cutout)
    add_block(
        -1.80,
        -1.45,
        -0.35,
        0.35,
        0.86,
        0.90,
        bevel=bevel_val,
        top_bevel_only=True,
    )
    add_block(
        -0.85,
        -0.60 - gap,
        -0.35,
        0.35,
        0.86,
        0.90,
        bevel=bevel_val,
        top_bevel_only=True,
    )
    add_block(
        -1.45,
        -0.85,
        -0.35,
        -0.20,
        0.86,
        0.90,
        bevel=bevel_val,
        top_bevel_only=True,
    )
    add_block(
        -1.45,
        -0.85,
        0.20,
        0.35,
        0.86,
        0.90,
        bevel=bevel_val,
        top_bevel_only=True,
    )

    # Center Intersection Slab
    add_block(
        -0.60 + gap,
        0.60 - gap,
        -0.35,
        0.35,
        0.86,
        0.90,
        bevel=bevel_val,
        top_bevel_only=True,
    )

    # East Peninsula Slab
    add_block(
        0.60 + gap,
        1.80,
        -0.35,
        0.35,
        0.86,
        0.90,
        bevel=bevel_val,
        top_bevel_only=True,
    )

    # North Extension Slab
    add_block(
        -0.35,
        0.35,
        0.35 + gap,
        1.55,
        0.86,
        0.90,
        bevel=bevel_val,
        top_bevel_only=True,
    )

    # South Extension Slab
    add_block(
        -0.35,
        0.35,
        -1.55,
        -0.35 - gap,
        0.86,
        0.90,
        bevel=bevel_val,
        top_bevel_only=True,
    )

    # 2. WATERFALL END PANELS (dropping to floor Z=0)
    add_block(1.80, 1.84, -0.35, 0.35, 0.0, 0.90, bevel=bevel_val)
    add_block(-0.35, 0.35, 1.55, 1.59, 0.0, 0.90, bevel=bevel_val)
    add_block(-0.35, 0.35, -1.59, -1.55, 0.0, 0.90, bevel=bevel_val)

    # 3. BACKSPLASH
    add_block(-1.84, -1.80, -0.37, 0.37, 0.90, 1.12, bevel=0.003)

    # 4. UNDERMOUNT DOUBLE SINK & FAUCET ASSEMBLY
    # Sink Basins
    add_block(-1.43, -1.16, -0.18, 0.18, 0.68, 0.86, bevel=0.002)
    add_block(-1.14, -0.87, -0.18, 0.18, 0.68, 0.86, bevel=0.002)
    # Drain Strainers
    add_cylinder((-1.295, 0.0, 0.685), radius=0.035, height=0.008, segments=16)
    add_cylinder((-1.005, 0.0, 0.685), radius=0.035, height=0.008, segments=16)
    add_cylinder((-1.295, 0.0, 0.688), radius=0.015, height=0.008, segments=12)
    add_cylinder((-1.005, 0.0, 0.688), radius=0.015, height=0.008, segments=12)

    # Swan-neck Faucet
    add_cylinder((-1.15, 0.27, 0.915), radius=0.026, height=0.03, segments=20)
    add_cylinder((-1.15, 0.27, 0.95), radius=0.015, height=0.04, segments=16)
    add_cylinder(
        (-1.11, 0.27, 0.96), radius=0.008, height=0.03, axis="X", segments=12
    )
    add_block(-1.09, -1.08, 0.25, 0.29, 0.96, 1.04, bevel=0.002)
    add_arch_pipe(
        (-1.15, 0.27, 1.08), radius=0.08, pipe_radius=0.011, segments=16
    )
    add_cylinder((-1.15, 0.11, 1.06), radius=0.012, height=0.03, segments=16)

    # 5. INDUCTION COOKTOP PANEL (North Slab)
    add_block(-0.25, 0.25, 0.65, 1.30, 0.90, 0.906, bevel=0.003)
    burners = [
        ((-0.12, 0.82), 0.08),
        ((-0.12, 1.12), 0.065),
        ((0.12, 1.12), 0.095),
        ((0.12, 0.82), 0.055),
    ]
    for (bx, by), brad in burners:
        add_cylinder(
            (bx, by, 0.907),
            radius=brad,
            height=0.002,
            segments=32,
            bevel=0.001,
        )
        add_cylinder((bx, by, 0.908), radius=brad * 0.75, height=0.002, segments=24)
    add_block(-0.20, 0.20, 0.67, 0.70, 0.906, 0.908, bevel=0.001)

    # 6. BUTCHER BLOCK INLAY (South Slab)
    add_block(-0.25, 0.25, -1.35, -0.75, 0.90, 0.915, bevel=0.004)
    for gx in range(5):
        x_pos = -0.20 + gx * 0.10
        add_block(
            x_pos - 0.001,
            x_pos + 0.001,
            -1.34,
            -0.76,
            0.914,
            0.916,
            bevel=0.0,
        )
    for gy in range(6):
        y_pos = -1.30 + gy * 0.10
        add_block(
            -0.24,
            0.24,
            y_pos - 0.001,
            y_pos + 0.001,
            0.914,
            0.916,
            bevel=0.0,
        )

    # 7. FLUSH POP-UP UTILITY HUB (East Slab)
    add_block(1.15, 1.45, -0.10, 0.10, 0.90, 0.905, bevel=0.002)
    add_block(1.17, 1.43, -0.08, 0.08, 0.905, 0.907, bevel=0.001)

    # 8. SUPPORTING CABINET BASE & RECESSED TOE KICK
    # Toe Kick Base
    add_block(-1.70, -0.30, -0.25, 0.25, 0.0, 0.10)
    add_block(0.30, 1.70, -0.25, 0.25, 0.0, 0.10)
    add_block(-0.25, 0.25, 0.30, 1.45, 0.0, 0.10)
    add_block(-0.25, 0.25, -1.45, -0.30, 0.0, 0.10)
    add_block(-0.25, 0.25, -0.25, 0.25, 0.0, 0.10)

    # Main Cabinet Body Boxes
    add_block(-1.76, -0.35, -0.31, 0.31, 0.10, 0.86)
    add_block(0.35, 1.76, -0.31, 0.31, 0.10, 0.86)
    add_block(-0.31, 0.31, 0.35, 1.51, 0.10, 0.86)
    add_block(-0.31, 0.31, -1.51, -0.35, 0.10, 0.86)
    add_block(-0.35, 0.35, -0.35, 0.35, 0.10, 0.86)

    # Front Cabinet Panels & Pull Handles
    # West Run Drawers (Facing South)
    for px in [-1.50, -1.05, -0.60]:
        add_block(
            px - 0.20,
            px + 0.20,
            -0.328,
            -0.312,
            0.12,
            0.84,
            bevel=0.003,
        )
        add_cylinder((px, -0.34, 0.75), radius=0.006, height=0.16, axis="X")
        add_cylinder(
            (px - 0.06, -0.334, 0.75), radius=0.005, height=0.015, axis="Y"
        )
        add_cylinder(
            (px + 0.06, -0.334, 0.75), radius=0.005, height=0.015, axis="Y"
        )

    # East Run Drawers (Facing South)
    for px in [0.60, 1.05, 1.50]:
        add_block(
            px - 0.20,
            px + 0.20,
            -0.328,
            -0.312,
            0.12,
            0.84,
            bevel=0.003,
        )
        add_cylinder((px, -0.34, 0.75), radius=0.006, height=0.16, axis="X")
        add_cylinder(
            (px - 0.06, -0.334, 0.75), radius=0.005, height=0.015, axis="Y"
        )
        add_cylinder(
            (px + 0.06, -0.334, 0.75), radius=0.005, height=0.015, axis="Y"
        )

    # North Run Doors (Facing East)
    for py in [0.60, 1.05, 1.40]:
        add_block(
            0.312,
            0.328,
            py - 0.18,
            py + 0.18,
            0.12,
            0.84,
            bevel=0.003,
        )
        add_cylinder((0.34, py, 0.50), radius=0.006, height=0.16, axis="Z")
        add_cylinder(
            (0.334, py, 0.44), radius=0.005, height=0.015, axis="X"
        )
        add_cylinder(
            (0.334, py, 0.56), radius=0.005, height=0.015, axis="X"
        )

    # South Run Doors (Facing West)
    for py in [-0.60, -1.05, -1.40]:
        add_block(
            -0.328,
            -0.312,
            py - 0.18,
            py + 0.18,
            0.12,
            0.84,
            bevel=0.003,
        )
        add_cylinder((-0.34, py, 0.50), radius=0.006, height=0.16, axis="Z")
        add_cylinder(
            (-0.334, py, 0.44), radius=0.005, height=0.015, axis="X"
        )
        add_cylinder(
            (-0.334, py, 0.56), radius=0.005, height=0.015, axis="X"
        )

    # Finalize Mesh
    bm.to_mesh(mesh)
    bm.free()
    mesh.update()


create_kitchen_countertop()
