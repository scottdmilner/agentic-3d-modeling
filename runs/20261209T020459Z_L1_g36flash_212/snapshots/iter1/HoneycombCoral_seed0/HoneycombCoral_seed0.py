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

    # Deform icosphere into an organic dome shape
    for v in bm.verts:
        x, y, z = v.co.x, v.co.y, v.co.z
        v.co.z *= 0.65  # Flatten Z to make dome height

        # Low-frequency organic bulging
        angle = math.atan2(y, x)
        warp = (
            1.0
            + 0.06 * math.sin(3 * angle) * math.cos(1.2 * z)
            + 0.035 * math.cos(5 * angle)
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

    # Seal the flat bottom loop
    boundary_edges = [
        e for e in bm.edges if e.is_boundary and abs(e.verts[0].co.z) < 1e-3
    ]
    if boundary_edges:
        bmesh.ops.edgeloop_fill(bm, edges=boundary_edges)

    # 2. Distribute seed points for corallite (honeycomb) cell centers
    seeds = []
    seed_frames = []
    num_seeds = 480

    for i in range(num_seeds):
        # Fibonacci hemisphere distribution
        frac = 0.01 + 0.96 * (i / float(num_seeds))
        phi = math.acos(1.0 - frac)
        theta = math.pi * (1.0 + math.sqrt(5.0)) * i

        sx = math.sin(phi) * math.cos(theta)
        sy = math.sin(phi) * math.sin(theta)
        sz = math.cos(phi)

        angle = math.atan2(sy, sx)
        warp = (
            1.0
            + 0.06 * math.sin(3 * angle) * math.cos(1.2 * sz * 1.8 * 0.65)
            + 0.035 * math.cos(5 * angle)
        )

        # Random jitter for natural irregular cell sizes
        jx = (random.random() - 0.5) * 0.08
        jy = (random.random() - 0.5) * 0.08
        jz = (random.random() - 0.5) * 0.04

        pos = Vector(
            (
                (sx * 1.8 * warp) + jx,
                (sy * 1.8 * warp) + jy,
                (sz * 1.8 * 0.65) + jz,
            )
        )
        seeds.append(pos)

        # Coordinate frame at seed for radial septa calculation
        norm = Vector((pos.x, pos.y, pos.z * 1.5)).normalized()
        ref = (
            Vector((0, 0, 1)) if abs(norm.z) < 0.85 else Vector((1, 0, 0))
        )
        u_axis = norm.cross(ref).normalized()
        v_axis = norm.cross(u_axis).normalized()
        seed_frames.append((u_axis, v_axis, norm))

    # Build KDTree for fast distance queries
    kd = KDTree(len(seeds))
    for i, s in enumerate(seeds):
        kd.insert(s, i)
    kd.balance()

    # 3. Surface displacement & color calculation
    pit_depth = 0.32
    wall_height = 0.075

    # Color palette
    color_sandy_beige = Vector((0.85, 0.76, 0.62, 1.0))
    color_pit_green = Vector((0.34, 0.42, 0.29, 1.0))
    color_deep_crev = Vector((0.20, 0.27, 0.18, 1.0))

    bm.verts.ensure_lookup_table()
    vertex_colors = [None] * len(bm.verts)

    for v in bm.verts:
        p = v.co
        # Fade out cell structures near flat bottom base
        z_fac = smoothstep(0.01, 0.22, p.z)

        if z_fac > 0 and p.z > 0.002:
            near = kd.find_n(p, 3)
            p1, idx1, d1 = near[0]
            p2, idx2, d2 = near[1]

            # Normalized distance difference to Voronoi wall edge
            e = (d2 - d1) / (d1 + d2 + 1e-5)

            # Sharp wall ridge at Voronoi cell boundary
            wall_factor = math.exp(-((e / 0.065) ** 2))
            disp_wall = wall_height * wall_factor

            # Deep concave pit cavity inside cell
            pit_factor = 1.0 - math.exp(-((e / 0.11) ** 2))
            disp_pit = -pit_depth * pit_factor

            # Radiating septa ribs inside corallite pit
            u_axis, v_axis, _ = seed_frames[idx1]
            dp = p - p1
            lx = dp.dot(u_axis)
            ly = dp.dot(v_axis)
            septa_angle = math.atan2(ly, lx)

            septa_wave = math.cos(12 * septa_angle)
            septa_mask = math.sin(math.pi * min(1.0, e / 0.35))
            disp_septa = 0.035 * septa_wave * septa_mask

            # Columella (bumpy polyp center boss)
            col_mask = math.exp(-((d1 / 0.055) ** 2))
            disp_columella = 0.06 * col_mask * (1.0 + 0.4 * math.cos(32.0 * d1))

            # Micro-porous sponge noise
            pore_noise = 0.012 * (
                math.sin(45.0 * p.x) * math.sin(45.0 * p.y) * math.cos(45.0 * p.z)
                + 0.5 * math.sin(95.0 * p.x) * math.cos(95.0 * p.z)
            )

            total_disp = (
                disp_wall + disp_pit + disp_septa + disp_columella + pore_noise
            ) * z_fac
            v.co += v.normal * total_disp

            # Color interpolation: Beige on ridges -> Greenish tint in pits
            t_depth = min(1.0, max(0.0, -disp_pit / pit_depth))
            base_col = color_sandy_beige.lerp(color_pit_green, t_depth * z_fac)

            if t_depth > 0.65:
                deep_t = (t_depth - 0.65) / 0.35
                base_col = base_col.lerp(color_deep_crev, deep_t * 0.7)

            # Highlight elevated wall ridges
            ridge_t = max(0.0, disp_wall / wall_height)
            base_col = base_col.lerp(Vector((0.92, 0.84, 0.70, 1.0)), ridge_t * 0.4)

            # Subtle septa highlight in color
            base_col.x += 0.02 * disp_septa
            base_col.y += 0.02 * disp_septa
            base_col.z += 0.01 * disp_septa

            vertex_colors[v.index] = base_col
        else:
            # Flat base rim color
            vertex_colors[v.index] = color_sandy_beige.copy()

    # Recalculate face normals after vertex displacement for sharp shading details
    bmesh.ops.recalc_face_normals(bm)

    # Create mesh object from BMesh
    mesh = bpy.data.meshes.new("HoneycombCoralMesh")
    bm.to_mesh(mesh)
    bm.free()

    coral_obj = bpy.data.objects.new("HoneycombCoral", mesh)
    bpy.context.collection.objects.link(coral_obj)

    # 4. Store procedural vertex colors
    color_attr = mesh.color_attributes.new(
        name="CoralColor", type="FLOAT_COLOR", domain="POINT"
    )
    for i, col in enumerate(vertex_colors):
        color_attr.data[i].color = (col.x, col.y, col.z, col.w)

    # Smooth shading
    for poly in mesh.polygons:
        poly.use_smooth = True

    # 5. Create procedural material
    mat = bpy.data.materials.new(name="CoralMaterial")
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    links = mat.node_tree.links
    nodes.clear()

    node_output = nodes.new(type="ShaderNodeOutputMaterial")
    node_output.location = (400, 0)

    node_bsdf = nodes.new(type="ShaderNodeBsdfPrincipled")
    node_bsdf.location = (100, 0)
    node_bsdf.inputs["Roughness"].default_value = 0.85

    node_attr = nodes.new(type="ShaderNodeAttribute")
    node_attr.location = (-200, 0)
    node_attr.attribute_name = "CoralColor"

    links.new(node_attr.outputs["Color"], node_bsdf.inputs["Base Color"])
    links.new(node_bsdf.outputs["BSDF"], node_output.inputs["Surface"])

    coral_obj.data.materials.append(mat)

    # Ensure object is selected and sits cleanly at origin
    bpy.context.view_layer.objects.active = coral_obj
    coral_obj.select_set(True)


create_honeycomb_coral()
