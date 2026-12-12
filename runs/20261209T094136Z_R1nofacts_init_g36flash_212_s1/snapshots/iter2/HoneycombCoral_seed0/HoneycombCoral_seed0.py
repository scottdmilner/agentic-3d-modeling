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

    # 1. Base mesh: High-density convex dome
    bm = bmesh.new()
    bmesh.ops.create_icosphere(bm, subdivisions=6, radius=1.8)

    # Flatten Z to form a dome profile and add subtle organic asymmetry
    for v in bm.verts:
        x, y, z = v.co.x, v.co.y, v.co.z
        v.co.z *= 0.65

        angle = math.atan2(y, x)
        warp = (
            1.0
            + 0.06 * math.sin(3 * angle) * math.cos(1.2 * z)
            + 0.035 * math.cos(5 * angle)
        )
        v.co.x *= warp
        v.co.y *= warp

    # Bisect at Z=0 keeping the UPPER convex dome (Z >= 0)
    bmesh.ops.bisect_plane(
        bm,
        geom=bm.verts[:] + bm.edges[:] + bm.faces[:],
        plane_co=(0, 0, 0),
        plane_no=(0, 0, 1),
        clear_outer=False,
        clear_inner=True,
    )

    # Seal the flat bottom base loop at Z=0
    boundary_edges = [
        e for e in bm.edges if e.is_boundary and abs(e.verts[0].co.z) < 1e-3
    ]
    if boundary_edges:
        bmesh.ops.edgeloop_fill(bm, edges=boundary_edges)

    bmesh.ops.recalc_face_normals(bm)

    # 2. Distribute seed points for corallite (honeycomb) cells on the dome
    seeds = []
    seed_frames = []
    num_seeds = 320

    for i in range(num_seeds):
        # Fibonacci hemisphere distribution (upper hemisphere sz > 0)
        frac = 0.02 + 0.94 * (i / float(num_seeds))
        phi = math.acos(1.0 - frac * 0.96)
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

        # Coordinate frame for local radial septa calculations
        norm = Vector((pos.x, pos.y, pos.z * 1.5)).normalized()
        ref = (
            Vector((0, 0, 1)) if abs(norm.z) < 0.85 else Vector((1, 0, 0))
        )
        u_axis = norm.cross(ref).normalized()
        v_axis = norm.cross(u_axis).normalized()
        seed_frames.append((u_axis, v_axis, norm))

    # KDTree for Voronoi cell distance lookup
    kd = KDTree(len(seeds))
    for i, s in enumerate(seeds):
        kd.insert(s, i)
    kd.balance()

    # 3. Surface displacement for Honeycomb Pits & Polyp Bumps
    wall_height = 0.065
    pit_depth = 0.16

    color_sandy_beige = Vector((0.85, 0.77, 0.63, 1.0))
    color_pit_green = Vector((0.30, 0.40, 0.27, 1.0))
    color_deep_crev = Vector((0.17, 0.24, 0.15, 1.0))
    color_columella = Vector((0.88, 0.82, 0.68, 1.0))

    bm.verts.ensure_lookup_table()
    vertex_colors = [None] * len(bm.verts)

    for v in bm.verts:
        p = v.co
        z_fac = smoothstep(0.005, 0.18, p.z)

        if z_fac > 0 and p.z > 0.001:
            near = kd.find_n(p, 2)
            p1, idx1, d1 = near[0]
            p2, idx2, d2 = near[1]

            # Voronoi wall metric: w=0 at cell boundary, w=1 at seed center
            w = (d2 - d1) / (d1 + d2 + 1e-5)
            w_clamped = max(0.0, min(1.0, w))

            # 1. Raised cellular honeycomb walls at boundary (w ~ 0)
            disp_wall = wall_height * math.exp(-pow(w_clamped / 0.14, 2))

            # 2. Deep cell pit bowl depression
            disp_pit = -pit_depth * math.sin(math.pi * w_clamped)

            # 3. Radiating septa ribs along pit walls
            u_axis, v_axis, _ = seed_frames[idx1]
            dp = p - p1
            lx = dp.dot(u_axis)
            ly = dp.dot(v_axis)
            angle = math.atan2(ly, lx)

            septa_count = 12 + (idx1 % 4) * 2
            septa_wave = math.cos(septa_count * angle)
            septa_mask = math.sin(math.pi * w_clamped)
            disp_septa = 0.024 * septa_wave * septa_mask

            # 4. Central columella (bumpy polyp cluster) inside cell pit
            columella_mask = math.exp(-pow(d1 / 0.065, 2))
            disp_columella = 0.038 * columella_mask * (
                1.0 + 0.45 * math.cos(32.0 * d1) + 0.25 * math.sin(8.0 * angle)
            )

            # 5. Micro-porous sponge surface texture
            micro = 0.007 * (
                math.sin(42.0 * p.x) * math.sin(42.0 * p.y) * math.cos(42.0 * p.z)
                + 0.5 * math.cos(85.0 * p.x) * math.sin(85.0 * p.z)
            )

            total_disp = (
                disp_wall + disp_pit + disp_septa + disp_columella + micro
            ) * z_fac
            v.co += v.normal * total_disp

            # Color calculation: Sandy beige walls -> Greenish deep pits
            t_pit = math.sin(math.pi * w_clamped)
            base_col = color_sandy_beige.lerp(color_pit_green, t_pit * 0.72 * z_fac)

            if t_pit > 0.45:
                crev_t = (t_pit - 0.45) / 0.55
                base_col = base_col.lerp(color_deep_crev, crev_t * 0.5)

            if columella_mask > 0.25:
                col_t = min(1.0, (columella_mask - 0.25) / 0.75)
                base_col = base_col.lerp(color_columella, col_t * 0.75)

            # Cell-to-cell organic color variation
            cell_rand = ((math.sin(idx1 * 12.9898 + 1.0) * 43758.5453) % 1.0) - 0.5
            base_col.x = max(0.0, min(1.0, base_col.x + cell_rand * 0.03))
            base_col.y = max(0.0, min(1.0, base_col.y + cell_rand * 0.03))

            vertex_colors[v.index] = base_col
        else:
            vertex_colors[v.index] = color_sandy_beige.copy()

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
    node_bsdf.inputs["Roughness"].default_value = 0.82

    node_attr = nodes.new(type="ShaderNodeAttribute")
    node_attr.location = (-200, 0)
    node_attr.attribute_name = "CoralColor"

    links.new(node_attr.outputs["Color"], node_bsdf.inputs["Base Color"])
    links.new(node_bsdf.outputs["BSDF"], node_output.inputs["Surface"])

    coral_obj.data.materials.append(mat)

    # 6. Subdivision Surface modifier for smooth, organic final output
    subsurf = coral_obj.modifiers.new(name="Subsurf", type="SUBSURF")
    subsurf.levels = 1
    subsurf.render_levels = 1

    bpy.context.view_layer.objects.active = coral_obj
    coral_obj.select_set(True)


create_honeycomb_coral()
