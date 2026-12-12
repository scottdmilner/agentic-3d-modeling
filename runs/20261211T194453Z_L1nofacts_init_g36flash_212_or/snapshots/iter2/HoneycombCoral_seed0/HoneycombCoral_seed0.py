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

    # 1. Base Mesh: High-density dome geometry
    bm = bmesh.new()
    bmesh.ops.create_icosphere(bm, subdivisions=6, radius=1.6)

    # Subdivide edges once to get higher vertex density (~40k verts) for detailed cell displacement
    bmesh.ops.subdivide_edges(bm, edges=bm.edges[:], cuts=1)

    # Deform icosphere into an organic dome shape
    for v in bm.verts:
        x, y, z = v.co.x, v.co.y, v.co.z
        v.co.z *= 0.85  # Tall, prominent dome proportions

        # Organic bulging around perimeter
        angle = math.atan2(y, x)
        warp = (
            1.0
            + 0.05 * math.sin(3 * angle) * math.cos(1.1 * z)
            + 0.03 * math.cos(5 * angle)
        )
        v.co.x *= warp
        v.co.y *= warp

    # Bisect at Z=0 to form a flat bottom base (clear_inner=True removes Z < 0)
    bmesh.ops.bisect_plane(
        bm,
        geom=bm.verts[:] + bm.edges[:] + bm.faces[:],
        plane_co=(0, 0, 0),
        plane_no=(0, 0, 1),
        clear_outer=False,
        clear_inner=True,
    )

    # Seal the flat bottom boundary loop
    boundary_edges = [e for e in bm.edges if e.is_boundary]
    if boundary_edges:
        bmesh.ops.edgeloop_fill(bm, edges=boundary_edges)

    bm.normal_update()

    # 2. Distribute corallite (honeycomb) seed points on upper hemisphere
    seeds = []
    seed_frames = []
    num_seeds = 320

    for i in range(num_seeds):
        frac = 0.03 + 0.92 * (i / float(num_seeds))
        phi = math.acos(1.0 - frac)
        theta = math.pi * (1.0 + math.sqrt(5.0)) * i

        sx = math.sin(phi) * math.cos(theta)
        sy = math.sin(phi) * math.sin(theta)
        sz = math.cos(phi)

        # Random jitter for natural variation in cell sizes
        jx = (random.random() - 0.5) * 0.06
        jy = (random.random() - 0.5) * 0.06
        jz = (random.random() - 0.5) * 0.03

        s_dir = Vector((sx + jx, sy + jy, sz + jz)).normalized()
        seeds.append(s_dir)

        # Local coordinate frame for radial septa calculation
        norm = s_dir
        ref = Vector((0, 0, 1)) if abs(norm.z) < 0.85 else Vector((1, 0, 0))
        u_axis = norm.cross(ref).normalized()
        v_axis = norm.cross(u_axis).normalized()
        seed_frames.append((u_axis, v_axis, norm))

    # Build KDTree for direction queries
    kd = KDTree(len(seeds))
    for i, s in enumerate(seeds):
        kd.insert(s, i)
    kd.balance()

    # 3. Geometric Surface Displacement: Cell walls, pitted pits, septa, polyp bumps
    wall_height = 0.075
    pit_depth = 0.16
    septa_count = 12

    bm.verts.ensure_lookup_table()

    for v in bm.verts:
        p = v.co
        z_fac = smoothstep(0.005, 0.18, p.z)

        if z_fac > 0 and p.z > 0.001:
            u_dir = p.normalized()
            near = kd.find_n(u_dir, 2)
            s1, idx1, d1 = near[0]
            s2, idx2, d2 = near[1]

            # Relative distance ratio to cell boundary (0 at wall boundary, 1 at cell center)
            w = (d2 - d1) / (d1 + d2 + 1e-5)

            # Honeycomb raised wall ridge surrounding cell
            disp_wall = wall_height * math.exp(-14.0 * w)

            # Deep pitted cell center
            disp_pit = -pit_depth * (1.0 - math.exp(-5.0 * w))

            # Radiating septa ribs inside pit
            u_axis, v_axis, _ = seed_frames[idx1]
            dp = u_dir - s1
            lx = dp.dot(u_axis)
            ly = dp.dot(v_axis)
            angle = math.atan2(ly, lx)

            septa_wave = math.cos(septa_count * angle)
            septa_mask = math.sin(math.pi * min(1.0, w / 0.65))
            disp_septa = 0.024 * septa_wave * septa_mask

            # Central polyp bump (columella)
            col_mask = math.exp(-math.pow(d1 / 0.075, 2))
            disp_columella = 0.038 * col_mask * (1.0 + 0.3 * math.cos(32.0 * d1))

            # Micro-porous sponge surface texture
            micro = 0.01 * (
                math.sin(42.0 * p.x) * math.sin(42.0 * p.y) * math.cos(42.0 * p.z)
                + 0.5 * math.sin(85.0 * p.x) * math.cos(85.0 * p.z)
            )

            total_disp = (
                disp_wall + disp_pit + disp_septa + disp_columella + micro
            ) * z_fac
            v.co += v.normal * total_disp

    # Recalculate face normals for realistic lighting & shading
    bmesh.ops.recalc_face_normals(bm)

    # 4. Create object and mesh
    mesh = bpy.data.meshes.new("HoneycombCoralMesh")
    bm.to_mesh(mesh)
    bm.free()

    coral_obj = bpy.data.objects.new("HoneycombCoral", mesh)
    bpy.context.collection.objects.link(coral_obj)

    # Apply smooth shading across all polygons
    mesh.polygons.foreach_set("use_smooth", [True] * len(mesh.polygons))
    mesh.update()

    # 5. Add Subdivision Surface modifier for smooth curved finish
    subsurf = coral_obj.modifiers.new(name="Subsurf", type="SUBSURF")
    subsurf.levels = 1
    subsurf.render_levels = 1

    # Select and make active at origin
    bpy.context.view_layer.objects.active = coral_obj
    coral_obj.select_set(True)


create_honeycomb_coral()
