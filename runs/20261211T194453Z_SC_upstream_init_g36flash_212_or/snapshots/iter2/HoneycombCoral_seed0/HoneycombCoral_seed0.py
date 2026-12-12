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
    random.seed(101)

    # 1. Base dome mesh construction
    bm = bmesh.new()
    bmesh.ops.create_icosphere(bm, subdivisions=6, radius=1.8)

    # Shape dome: flatten Z and apply organic asymmetry
    for v in bm.verts:
        v.co.z *= 0.65  # Flat bottomed dome height

        angle = math.atan2(v.co.y, v.co.x)
        r_xy = math.sqrt(v.co.x ** 2 + v.co.y ** 2)
        warp = 1.0 + 0.04 * math.sin(3 * angle) + 0.03 * math.cos(5 * angle)
        v.co.x *= warp
        v.co.y *= warp

    # Bisect to create flat base at Z = 0
    bmesh.ops.bisect_plane(
        bm,
        geom=bm.verts[:] + bm.edges[:] + bm.faces[:],
        plane_co=(0, 0, 0),
        plane_no=(0, 0, -1),
        clear_outer=True,
        clear_inner=False,
    )

    # Fill base
    boundary_edges = [e for e in bm.edges if e.is_boundary]
    if boundary_edges:
        bmesh.ops.edgeloop_fill(bm, edges=boundary_edges)

    bmesh.ops.recalc_face_normals(bm)

    # 2. Seed points for Voronoi honeycomb cell generation
    num_seeds = 450
    seeds = []
    seed_frames = []

    for i in range(num_seeds):
        # Fibonacci spiral distribution over upper hemisphere
        frac = 0.01 + 0.98 * (i / float(num_seeds))
        phi = math.acos(1.0 - frac)
        theta = math.pi * (1.0 + math.sqrt(5.0)) * i

        sx = math.sin(phi) * math.cos(theta)
        sy = math.sin(phi) * math.sin(theta)
        sz = math.cos(phi)

        angle = math.atan2(sy, sx)
        warp = 1.0 + 0.04 * math.sin(3 * angle) + 0.03 * math.cos(5 * angle)

        # Jitter seed placement for organic irregular cell sizes
        jx = (random.random() - 0.5) * 0.09
        jy = (random.random() - 0.5) * 0.09
        jz = (random.random() - 0.5) * 0.05

        pos = Vector((
            (sx * 1.8 * warp) + jx,
            (sy * 1.8 * warp) + jy,
            (sz * 1.8 * 0.65) + jz,
        ))
        seeds.append(pos)

        # Local coordinate frame for radial septa inside each cell
        norm = Vector((pos.x, pos.y, pos.z * 1.5)).normalized()
        ref = Vector((0, 0, 1)) if abs(norm.z) < 0.85 else Vector((1, 0, 0))
        u_axis = norm.cross(ref).normalized()
        v_axis = norm.cross(u_axis).normalized()
        seed_frames.append((u_axis, v_axis, norm))

    kd = KDTree(len(seeds))
    for i, s in enumerate(seeds):
        kd.insert(s, i)
    kd.balance()

    # 3. Cellular honeycomb deformation and vibrant vertex coloring
    pit_depth = 0.16
    ridge_height = 0.04
    septa_count = 10

    # Colors: Warm sandy beige ridges vs dark muted organic green pit depths
    color_ridge_beige = Vector((0.86, 0.74, 0.56, 1.0))
    color_mid_tan = Vector((0.68, 0.62, 0.45, 1.0))
    color_pit_green = Vector((0.24, 0.33, 0.20, 1.0))
    color_deep_green = Vector((0.12, 0.19, 0.10, 1.0))

    bm.verts.ensure_lookup_table()
    vertex_colors = [None] * len(bm.verts)

    for v in bm.verts:
        p = v.co
        # Fade out cell displacement near the flat bottom base
        z_fac = smoothstep(0.02, 0.22, p.z)

        if z_fac > 0 and p.z > 0.001:
            near = kd.find_n(p, 2)
            p1, idx1, d1 = near[0]
            p2, idx2, d2 = near[1]

            # Voronoi edge metric: edge_dist is 0 at cell walls, increases inside pit
            edge_dist = d2 - d1

            # Cell wall ridge (sharp high boundary)
            ridge_profile = ridge_height * math.exp(-35.0 * edge_dist)

            # Deep pit depression inside cell
            pit_profile = -pit_depth * (1.0 - math.exp(-14.0 * edge_dist))

            # Septa (radiating internal ribs from cell center to wall)
            u_axis, v_axis, _ = seed_frames[idx1]
            dp = p - p1
            lx = dp.dot(u_axis)
            ly = dp.dot(v_axis)
            cell_angle = math.atan2(ly, lx)

            septa_wave = math.cos(septa_count * cell_angle)
            septa_mask = math.sin(math.pi * min(1.0, edge_dist / 0.12))
            septa_disp = 0.012 * septa_wave * septa_mask

            # Central polyp bump (columella)
            polyp_mask = math.exp(-math.pow(d1 / 0.045, 2))
            polyp_disp = 0.025 * polyp_mask * (1.0 + 0.3 * math.cos(20.0 * d1))

            # Porous micro surface chatter
            micro_noise = 0.004 * (
                math.sin(55.0 * p.x) * math.sin(55.0 * p.y) * math.cos(55.0 * p.z)
            )

            total_disp = (ridge_profile + pit_profile + septa_disp + polyp_disp + micro_noise) * z_fac
            v.co += v.normal * total_disp

            # Color gradient assignment based on cell depth & ridge proximity
            depth_factor = min(1.0, max(0.0, -pit_profile / pit_depth))
            
            # Blend beige ridges -> mid tan -> dark greenish pits
            if depth_factor < 0.35:
                col = color_ridge_beige.lerp(color_mid_tan, depth_factor / 0.35)
            elif depth_factor < 0.75:
                col = color_mid_tan.lerp(color_pit_green, (depth_factor - 0.35) / 0.40)
            else:
                col = color_pit_green.lerp(color_deep_green, (depth_factor - 0.75) / 0.25)

            # Slightly lighten central polyp cluster
            if polyp_mask > 0.4:
                col = col.lerp(color_ridge_beige, polyp_mask * 0.35)

            vertex_colors[v.index] = col
        else:
            vertex_colors[v.index] = color_ridge_beige.copy()

    # Construct Mesh Object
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

    # 4. Material definition (principled shader + procedural porous noise bump)
    mat = bpy.data.materials.new(name="HoneycombCoralMaterial")
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    links = mat.node_tree.links
    nodes.clear()

    node_out = nodes.new("ShaderNodeOutputMaterial")
    node_out.location = (600, 0)

    node_bsdf = nodes.new("ShaderNodeBsdfPrincipled")
    node_bsdf.location = (300, 0)
    node_bsdf.inputs["Roughness"].default_value = 0.88

    # Attribute Node to read vertex color
    node_attr = nodes.new("ShaderNodeAttribute")
    node_attr.location = (-150, 200)
    node_attr.attribute_name = "CoralColor"

    # Procedural Noise for micro porous sponge texture
    node_texcoord = nodes.new("ShaderNodeTexCoord")
    node_texcoord.location = (-750, -150)

    node_noise = nodes.new("ShaderNodeTexNoise")
    node_noise.location = (-520, -150)
    node_noise.inputs["Scale"].default_value = 60.0
    node_noise.inputs["Detail"].default_value = 6.0
    node_noise.inputs["Roughness"].default_value = 0.80

    node_bump = nodes.new("ShaderNodeBump")
    node_bump.location = (-150, -150)
    node_bump.inputs["Strength"].default_value = 0.45
    node_bump.inputs["Distance"].default_value = 0.025

    links.new(node_texcoord.outputs["Object"], node_noise.inputs["Vector"])
    links.new(node_noise.outputs["Factor"], node_bump.inputs["Height"])

    links.new(node_attr.outputs["Color"], node_bsdf.inputs["Base Color"])
    links.new(node_bump.outputs["Normal"], node_bsdf.inputs["Normal"])
    links.new(node_bsdf.outputs["BSDF"], node_out.inputs["Surface"])

    coral_obj.data.materials.append(mat)

    # 5. Subdivision modifier for smooth geometry rendering
    subsurf = coral_obj.modifiers.new(name="Subsurf", type="SUBSURF")
    subsurf.levels = 1
    subsurf.render_levels = 1

    bpy.context.view_layer.objects.active = coral_obj
    coral_obj.select_set(True)


create_honeycomb_coral()