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

    # 1. High-density base dome mesh
    bm = bmesh.new()
    bmesh.ops.create_icosphere(bm, subdivisions=6, radius=1.8)

    # Shape icosphere into an organic rounded dome
    for v in bm.verts:
        v.co.z *= 0.68  # Flatten Z height

        # Asymmetric organic bulge
        angle = math.atan2(v.co.y, v.co.x)
        warp = (
            1.0
            + 0.05 * math.sin(3 * angle) * math.cos(1.2 * v.co.z)
            + 0.03 * math.cos(5 * angle)
        )
        v.co.x *= warp
        v.co.y *= warp

    # Bisect at Z=0 to keep upper dome (Z >= 0) and remove bottom half
    bmesh.ops.bisect_plane(
        bm,
        geom=bm.verts[:] + bm.edges[:] + bm.faces[:],
        plane_co=(0, 0, 0),
        plane_no=(0, 0, -1),  # Points down: clear_outer removes Z < 0
        clear_outer=True,
        clear_inner=False,
    )

    # Seal bottom boundary
    boundary_edges = [e for e in bm.edges if e.is_boundary]
    if boundary_edges:
        bmesh.ops.edgeloop_fill(bm, edges=boundary_edges)

    bmesh.ops.recalc_face_normals(bm)

    # 2. Distribute seeds over upper dome for cellular honeycomb pattern
    seeds = []
    seed_frames = []
    num_seeds = 380

    for i in range(num_seeds):
        frac = 0.02 + 0.96 * (i / float(num_seeds))
        phi = math.acos(1.0 - frac)
        theta = math.pi * (1.0 + math.sqrt(5.0)) * i

        sx = math.sin(phi) * math.cos(theta)
        sy = math.sin(phi) * math.sin(theta)
        sz = math.cos(phi)

        angle = math.atan2(sy, sx)
        warp = (
            1.0
            + 0.05 * math.sin(3 * angle) * math.cos(1.2 * sz * 1.8 * 0.68)
            + 0.03 * math.cos(5 * angle)
        )

        # Jitter seed placement for natural irregular cell sizes
        jx = (random.random() - 0.5) * 0.08
        jy = (random.random() - 0.5) * 0.08
        jz = (random.random() - 0.5) * 0.04

        pos = Vector(
            (
                (sx * 1.8 * warp) + jx,
                (sy * 1.8 * warp) + jy,
                (sz * 1.8 * 0.68) + jz,
            )
        )
        seeds.append(pos)

        norm = Vector((pos.x, pos.y, pos.z * 1.4)).normalized()
        ref = (
            Vector((0, 0, 1)) if abs(norm.z) < 0.85 else Vector((1, 0, 0))
        )
        u_axis = norm.cross(ref).normalized()
        v_axis = norm.cross(u_axis).normalized()
        seed_frames.append((u_axis, v_axis, norm))

    kd = KDTree(len(seeds))
    for i, s in enumerate(seeds):
        kd.insert(s, i)
    kd.balance()

    # 3. Cellular honeycomb displacement & vertex color calculation
    pit_depth = 0.13
    wall_height = 0.025
    septa_count = 12

    color_sandy_beige = Vector((0.84, 0.75, 0.60, 1.0))
    color_pit_green = Vector((0.38, 0.45, 0.30, 1.0))
    color_deep_crev = Vector((0.20, 0.27, 0.18, 1.0))

    bm.verts.ensure_lookup_table()
    vertex_colors = [None] * len(bm.verts)

    for v in bm.verts:
        p = v.co
        z_fac = smoothstep(0.01, 0.20, p.z)

        if z_fac > 0 and p.z > 0.002:
            near = kd.find_n(p, 2)
            p1, idx1, d1 = near[0]
            p2, idx2, d2 = near[1]

            # w = ratio relative to cell wall boundary (0 at wall, >0 inside pit)
            w = (d2 - d1) / (d1 + d2 + 1e-5)

            disp_pit = -pit_depth * (1.0 - math.exp(-6.5 * w))
            disp_wall = wall_height * math.exp(-18.0 * w)

            # Septa radial ribs
            u_axis, v_axis, _ = seed_frames[idx1]
            dp = p - p1
            lx = dp.dot(u_axis)
            ly = dp.dot(v_axis)
            angle = math.atan2(ly, lx)

            septa_wave = math.cos(septa_count * angle)
            septa_mask = math.sin(math.pi * min(1.0, w / 0.45))
            disp_septa = 0.015 * septa_wave * septa_mask

            # Columella central polyp bump
            columella_mask = math.exp(-math.pow(d1 / 0.055, 2))
            disp_columella = 0.02 * columella_mask * (
                1.0 + 0.35 * math.cos(28.0 * d1)
            )

            # Sponge porous micro noise
            micro = 0.005 * (
                math.sin(40.0 * p.x) * math.sin(40.0 * p.y) * math.cos(40.0 * p.z)
                + 0.5 * math.sin(80.0 * p.x) * math.cos(80.0 * p.z)
            )

            total_disp = (
                disp_pit + disp_wall + disp_septa + disp_columella + micro
            ) * z_fac
            v.co += v.normal * total_disp

            # Color: Beige on cell ridges -> Muted green in deep pits
            t_depth = min(1.0, max(0.0, -disp_pit / pit_depth))
            base_col = color_sandy_beige.lerp(color_pit_green, t_depth * z_fac)

            if t_depth > 0.65:
                deep_t = (t_depth - 0.65) / 0.35
                base_col = base_col.lerp(color_deep_crev, deep_t * 0.7)

            vertex_colors[v.index] = base_col
        else:
            vertex_colors[v.index] = color_sandy_beige.copy()

    # Build Mesh object
    mesh = bpy.data.meshes.new("HoneycombCoralMesh")
    bm.to_mesh(mesh)
    bm.free()

    coral_obj = bpy.data.objects.new("HoneycombCoral", mesh)
    bpy.context.collection.objects.link(coral_obj)

    # Assign Vertex Colors
    color_attr = mesh.color_attributes.new(
        name="CoralColor", type="FLOAT_COLOR", domain="POINT"
    )
    for i, col in enumerate(vertex_colors):
        color_attr.data[i].color = (col.x, col.y, col.z, col.w)

    for poly in mesh.polygons:
        poly.use_smooth = True

    # 4. Material definition with fine procedural bump & texture
    mat = bpy.data.materials.new(name="HoneycombCoralMaterial")
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    links = mat.node_tree.links
    nodes.clear()

    node_out = nodes.new("ShaderNodeOutputMaterial")
    node_out.location = (500, 0)

    node_bsdf = nodes.new("ShaderNodeBsdfPrincipled")
    node_bsdf.location = (200, 0)
    node_bsdf.inputs["Roughness"].default_value = 0.82

    node_attr = nodes.new("ShaderNodeAttribute")
    node_attr.location = (-150, 150)
    node_attr.attribute_name = "CoralColor"

    # Procedural Noise for micro porous sponge texture
    node_texcoord = nodes.new("ShaderNodeTexCoord")
    node_texcoord.location = (-750, -200)

    node_noise = nodes.new("ShaderNodeTexNoise")
    node_noise.location = (-550, -200)
    node_noise.inputs["Scale"].default_value = 45.0
    node_noise.inputs["Detail"].default_value = 4.0
    node_noise.inputs["Roughness"].default_value = 0.75

    node_bump = nodes.new("ShaderNodeBump")
    node_bump.location = (-150, -200)
    node_bump.inputs["Strength"].default_value = 0.35
    node_bump.inputs["Distance"].default_value = 0.03

    links.new(node_texcoord.outputs["Object"], node_noise.inputs["Vector"])
    links.new(node_noise.outputs["Factor"], node_bump.inputs["Height"])

    links.new(node_attr.outputs["Color"], node_bsdf.inputs["Base Color"])
    links.new(node_bump.outputs["Normal"], node_bsdf.inputs["Normal"])
    links.new(node_bsdf.outputs["BSDF"], node_out.inputs["Surface"])

    coral_obj.data.materials.append(mat)

    # 5. Subdivision modifier
    subsurf = coral_obj.modifiers.new(name="Subsurf", type="SUBSURF")
    subsurf.levels = 1
    subsurf.render_levels = 1

    bpy.context.view_layer.objects.active = coral_obj
    coral_obj.select_set(True)


create_honeycomb_coral()