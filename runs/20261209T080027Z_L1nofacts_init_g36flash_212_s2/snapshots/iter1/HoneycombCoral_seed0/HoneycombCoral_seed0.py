import math
import random
import bmesh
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


def clear_scene():
    bpy.ops.object.select_all(action="SELECT")
    bpy.ops.object.delete(use_global=False)


def create_honeycomb_coral():
    clear_scene()

    random.seed(42)

    # 1. Base mesh: High-density dome
    bm = bmesh.new()
    bmesh.ops.create_icosphere(bm, subdivisions=6, radius=1.8)

    # Scale Z and apply organic bulging to form a dome shape
    for v in bm.verts:
        x, y, z = v.co.x, v.co.y, v.co.z
        v.co.z *= 0.65  # Flatten Z to create convex dome proportions

        angle = math.atan2(y, x)
        warp = (
            1.0
            + 0.05 * math.sin(3 * angle) * math.cos(1.2 * z)
            + 0.03 * math.cos(5 * angle)
        )
        v.co.x *= warp
        v.co.y *= warp

    # Bisect at Z=0 to create a flat bottom base (keeping the top dome Z >= 0)
    bmesh.ops.bisect_plane(
        bm,
        geom=bm.verts[:] + bm.edges[:] + bm.faces[:],
        plane_co=(0, 0, 0),
        plane_no=(0, 0, -1),  # Clears geometry in -Z direction (below Z=0)
        clear_outer=True,
        clear_inner=False,
    )

    # Seal the flat bottom boundary loop
    boundary_edges = [
        e for e in bm.edges if e.is_boundary and abs(e.verts[0].co.z) < 1e-3
    ]
    if boundary_edges:
        bmesh.ops.edgeloop_fill(bm, edges=boundary_edges)

    # Ensure clean normals before cell displacement
    bmesh.ops.recalc_face_normals(bm)

    # 2. Distribute seed points across upper dome for corallite (honeycomb) cells
    seeds = []
    seed_frames = []
    num_seeds = 340

    for i in range(num_seeds):
        frac = 0.02 + 0.94 * (i / float(num_seeds))
        phi = math.acos(1.0 - frac * 0.96)
        theta = math.pi * (1.0 + math.sqrt(5.0)) * i

        dx = math.sin(phi) * math.cos(theta)
        dy = math.sin(phi) * math.sin(theta)
        dz = math.cos(phi)

        angle = math.atan2(dy, dx)
        warp = (
            1.0
            + 0.05 * math.sin(3 * angle) * math.cos(1.2 * dz * 1.8 * 0.65)
            + 0.03 * math.cos(5 * angle)
        )

        # Jitter seeds for natural irregular cell shapes
        jx = (random.random() - 0.5) * 0.08
        jy = (random.random() - 0.5) * 0.08
        jz = (random.random() - 0.5) * 0.04

        sx = (dx * 1.8 * warp) + jx
        sy = (dy * 1.8 * warp) + jy
        sz = (dz * 1.8 * 0.65 * warp) + jz

        pos = Vector((sx, sy, max(0.04, sz)))
        seeds.append(pos)

        # Local coordinate frame for radiating septa ribs
        norm = Vector((pos.x, pos.y, pos.z * 1.5)).normalized()
        ref = (
            Vector((0, 0, 1)) if abs(norm.z) < 0.85 else Vector((1, 0, 0))
        )
        u_axis = norm.cross(ref).normalized()
        v_axis = norm.cross(u_axis).normalized()
        seed_frames.append((u_axis, v_axis, norm))

    # Build spatial index KDTree
    kd = KDTree(len(seeds))
    for i, s in enumerate(seeds):
        kd.insert(s, i)
    kd.balance()

    # 3. High-detail geometry displacement for honeycomb cells, ridges, and polyps
    pit_depth = 0.16
    wall_height = 0.045
    septa_count = 12

    bm.verts.ensure_lookup_table()

    for v in bm.verts:
        p = v.co
        # Fade out displacement near flat ground base
        z_taper = smoothstep(0.01, 0.22, p.z)

        if z_taper > 0 and p.z > 0.002:
            near = kd.find_n(p, 2)
            p1, idx1, d1 = near[0]
            p2, idx2, d2 = near[1]

            # Voronoi cell parameter w: 0 at wall ridge, 1 at cell center
            w = (d2 - d1) / (d1 + d2 + 1e-5)

            # Cell pit cavity and raised wall ridge geometry
            disp_pit = -pit_depth * (1.0 - math.exp(-6.5 * w))
            disp_wall = wall_height * math.exp(-16.0 * w)

            # Radiating internal septa ribs inside corallite pit
            u_axis, v_axis, _ = seed_frames[idx1]
            dp = p - p1
            lx = dp.dot(u_axis)
            ly = dp.dot(v_axis)
            angle_septa = math.atan2(ly, lx)

            septa_wave = math.cos(septa_count * angle_septa)
            septa_mask = math.sin(math.pi * min(1.0, w / 0.55))
            disp_septa = 0.02 * septa_wave * septa_mask

            # Central polyp columella bump
            columella_mask = math.exp(-math.pow(d1 / 0.045, 2))
            disp_columella = 0.035 * columella_mask * (
                1.0 + 0.3 * math.cos(28.0 * d1)
            )

            # Bumpy polyp texture on cell ridges and walls
            micro_bumpy = 0.008 * (
                math.sin(36.0 * p.x) * math.sin(36.0 * p.y) * math.cos(36.0 * p.z)
                + 0.5 * math.cos(72.0 * p.x) * math.sin(72.0 * p.z)
            )

            total_disp = (
                disp_pit + disp_wall + disp_septa + disp_columella + micro_bumpy
            ) * z_taper

            # Displace along vertex normal
            v.co += v.normal.normalized() * total_disp

    # Recalculate face normals after geometric displacement
    bmesh.ops.recalc_face_normals(bm)

    # 4. Create mesh object from BMesh
    mesh = bpy.data.meshes.new("HoneycombCoralMesh")
    bm.to_mesh(mesh)
    bm.free()

    coral_obj = bpy.data.objects.new("HoneycombCoral", mesh)
    bpy.context.collection.objects.link(coral_obj)

    # Set smooth shading
    for poly in mesh.polygons:
        poly.use_smooth = True

    # 5. Add Subdivision Surface modifier for smooth organic output
    subsurf = coral_obj.modifiers.new(name="Subsurf", type="SUBSURF")
    subsurf.levels = 1
    subsurf.render_levels = 1

    # Select object and set active
    bpy.context.view_layer.objects.active = coral_obj
    coral_obj.select_set(True)


create_honeycomb_coral()