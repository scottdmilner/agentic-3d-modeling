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

    # 1. Base mesh: High-density rounded dome
    bm = bmesh.new()
    radius = 1.9
    bmesh.ops.create_icosphere(bm, subdivisions=6, radius=radius)

    # Deform icosphere into a substantial rounded organic dome
    z_scale = 0.82
    for v in bm.verts:
        x, y, z = v.co.x, v.co.y, v.co.z
        v.co.z *= z_scale

        # Organic swelling / irregular contours on the dome surface
        angle = math.atan2(y, x)
        warp = (
            1.0
            + 0.07 * math.sin(3 * angle) * math.cos(1.1 * z)
            + 0.04 * math.cos(5 * angle + 0.5)
        )
        v.co.x *= warp
        v.co.y *= warp

    # Bisect at Z=0 to create a flat bottom base
    bmesh.ops.bisect_plane(
        bm,
        geom=bm.verts[:] + bm.edges[:] + bm.faces[:],
        plane_co=(0, 0, 0),
        plane_no=(0, 0, 1),
        clear_outer=True,
        clear_inner=False,
    )

    # Seal the flat bottom boundary loop
    boundary_edges = [
        e for e in bm.edges if e.is_boundary and abs(e.verts[0].co.z) < 1e-3
    ]
    if boundary_edges:
        bmesh.ops.edgeloop_fill(bm, edges=boundary_edges)

    # Ensure vertex normals are computed on the bmesh
    bm.normal_update()

    # 2. Distribute seed points for honeycomb corallite cells
    seeds = []
    seed_frames = []
    num_seeds = 550

    for i in range(num_seeds):
        # Fibonacci hemisphere distribution over dome
        frac = 0.01 + 0.97 * (i / float(num_seeds))
        phi = math.acos(1.0 - frac)
        theta = math.pi * (1.0 + math.sqrt(5.0)) * i

        sx = math.sin(phi) * math.cos(theta)
        sy = math.sin(phi) * math.sin(theta)
        sz = math.cos(phi)

        angle = math.atan2(sy, sx)
        warp = (
            1.0
            + 0.07 * math.sin(3 * angle) * math.cos(1.1 * sz * radius * z_scale)
            + 0.04 * math.cos(5 * angle + 0.5)
        )

        # Jitter for irregular organic cell sizes
        jx = (random.random() - 0.5) * 0.09
        jy = (random.random() - 0.5) * 0.09
        jz = (random.random() - 0.5) * 0.04

        pos = Vector(
            (
                (sx * radius * warp) + jx,
                (sy * radius * warp) + jy,
                (sz * radius * z_scale) + jz,
            )
        )
        seeds.append(pos)

        # Local coordinate frame at seed for radial septa calculation
        norm = Vector((pos.x, pos.y, pos.z * 1.3)).normalized()
        ref = Vector((0, 0, 1)) if abs(norm.z) < 0.85 else Vector((1, 0, 0))
        u_axis = norm.cross(ref).normalized()
        v_axis = norm.cross(u_axis).normalized()
        seed_frames.append((u_axis, v_axis, norm))

    # KDTree for fast cell center querying
    kd = KDTree(len(seeds))
    for i, s in enumerate(seeds):
        kd.insert(s, i)
    kd.balance()

    # 3. Calculate 3D pitted cell structures and polyp bumps
    pit_depth = 0.22
    wall_height = 0.12

    bm.verts.ensure_lookup_table()

    for v in bm.verts:
        p = v.co
        z_fac = smoothstep(0.01, 0.25, p.z)

        if z_fac > 0 and p.z > 0.002:
            near = kd.find_n(p, 3)
            p1, idx1, d1 = near[0]
            p2, idx2, d2 = near[1]

            # Voronoi wall metric (0 near cell ridge boundary, 1 toward center)
            e = (d2 - d1) / (d1 + d2 + 1e-6)

            # Raised honeycomb cell rim ridge
            wall_factor = math.exp(-((e / 0.07) ** 2))
            disp_wall = wall_height * wall_factor

            # Sunken corallite pit cavity
            pit_factor = 1.0 - math.exp(-((e / 0.14) ** 2))
            disp_pit = -pit_depth * pit_factor

            # Radiating septa ribs inside corallite pit
            u_axis, v_axis, _ = seed_frames[idx1]
            dp = p - p1
            lx = dp.dot(u_axis)
            ly = dp.dot(v_axis)
            septa_angle = math.atan2(ly, lx)

            septa_wave = math.cos(10 * septa_angle)
            septa_mask = (1.0 - math.exp(-((d1 / 0.04) ** 2))) * (
                1.0 - math.exp(-((e / 0.12) ** 2))
            )
            disp_septa = 0.035 * septa_wave * septa_mask

            # Columella (bumpy central polyp core)
            col_mask = math.exp(-((d1 / 0.05) ** 2))
            disp_columella = 0.08 * col_mask * (1.0 + 0.35 * math.cos(24.0 * d1))

            # Porous sponge micro-noise
            pore_noise = 0.014 * (
                math.sin(55.0 * p.x) * math.sin(55.0 * p.y) * math.cos(55.0 * p.z)
                + 0.5 * math.sin(110.0 * p.x) * math.cos(110.0 * p.z)
            )

            total_disp = (
                disp_wall + disp_pit + disp_septa + disp_columella + pore_noise
            ) * z_fac

            norm = v.normal.copy()
            if norm.length < 1e-4:
                norm = Vector((p.x, p.y, p.z * 1.2)).normalized()
            else:
                norm.normalize()

            v.co += norm * total_disp

    # Recalculate face normals for sharp physical detail
    bmesh.ops.recalc_face_normals(bm)

    # 4. Create Blender Mesh & Object
    mesh = bpy.data.meshes.new("HoneycombCoralMesh")
    bm.to_mesh(mesh)
    bm.free()

    coral_obj = bpy.data.objects.new("HoneycombCoral", mesh)
    bpy.context.collection.objects.link(coral_obj)

    # Set smooth shading across faces
    for poly in mesh.polygons:
        poly.use_smooth = True

    # Make active object centered at origin
    bpy.context.view_layer.objects.active = coral_obj
    coral_obj.select_set(True)


create_honeycomb_coral()