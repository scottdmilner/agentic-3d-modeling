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

    # 1. Base mesh: Subdivided cube mapped to an organic dome (100% quad topology)
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=2.0)

    # Subdivide cube faces into a uniform quad grid
    bmesh.ops.subdivide_edges(
        bm, edges=bm.edges[:], cuts=30, use_grid_fill=True
    )

    radius = 1.8
    height_factor = 0.65

    # Transform vertices from unit cube into an organic dome form
    for v in bm.verts:
        x, y, z = v.co.x, v.co.y, v.co.z

        # Smooth cube-to-sphere mapping formula
        sx = x * math.sqrt(
            max(0.0, 1.0 - y * y / 2.0 - z * z / 2.0 + y * y * z * z / 3.0)
        )
        sy = y * math.sqrt(
            max(0.0, 1.0 - x * x / 2.0 - z * z / 2.0 + x * x * z * z / 3.0)
        )
        sz = z * math.sqrt(
            max(0.0, 1.0 - x * x / 2.0 - y * y / 2.0 + x * x * y * y / 3.0)
        )

        sx *= radius
        sy *= radius
        sz *= radius

        # Low-frequency organic bulging
        angle = math.atan2(sy, sx)
        warp = (
            1.0
            + 0.06 * math.sin(3 * angle) * math.cos(1.2 * sz * height_factor)
            + 0.035 * math.cos(5 * angle)
        )
        sx *= warp
        sy *= warp

        # Flatten bottom hemisphere to Z=0 to form a flat quad base
        sz_dome = sz * height_factor
        if sz_dome < 0.0:
            sz_dome = 0.0

        v.co = Vector((sx, sy, sz_dome))

    # Compute clean vertex and face normals
    bm.normal_update()

    # 2. Distribute seed points for corallite (honeycomb) cell centers
    seeds = []
    seed_frames = []
    num_seeds = 340

    for i in range(num_seeds):
        frac = 0.02 + 0.94 * (i / float(num_seeds))
        phi = math.acos(1.0 - frac)
        theta = math.pi * (1.0 + math.sqrt(5.0)) * i

        sx = math.sin(phi) * math.cos(theta)
        sy = math.sin(phi) * math.sin(theta)
        sz = math.cos(phi)

        angle = math.atan2(sy, sx)
        warp = (
            1.0
            + 0.06
            * math.sin(3 * angle)
            * math.cos(1.2 * sz * radius * height_factor)
            + 0.035 * math.cos(5 * angle)
        )

        jx = (random.random() - 0.5) * 0.09
        jy = (random.random() - 0.5) * 0.09
        jz = (random.random() - 0.5) * 0.04

        pos = Vector(
            (
                (sx * radius * warp) + jx,
                (sy * radius * warp) + jy,
                (sz * radius * height_factor) + jz,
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
    pit_depth = 0.14
    wall_height = 0.025
    septa_count = 12

    # Color palette
    color_sandy_beige = Vector((0.85, 0.76, 0.62, 1.0))
    color_pit_green = Vector((0.34, 0.42, 0.29, 1.0))
    color_deep_crev = Vector((0.22, 0.29, 0.20, 1.0))

    bm.verts.ensure_lookup_table()
    vertex_colors = [None] * len(bm.verts)

    for v in bm.verts:
        p = v.co
        # Fade out cell structures near flat bottom base
        z_fac = smoothstep(0.01, 0.22, p.z)

        if z_fac > 0 and p.z > 0.002:
            near = kd.find_n(p, 2)
            p1, idx1, d1 = near[0]
            p2, idx2, d2 = near[1]

            # Wall ratio w (0 at wall boundary, higher towards cell center)
            w = (d2 - d1) / (d1 + d2 + 1e-5)

            # Cell pit depression and wall ridge
            disp_pit = -pit_depth * (1.0 - math.exp(-6.5 * w))
            disp_wall = wall_height * math.exp(-18.0 * w)

            # Radiating septa ribs inside corallite pit
            u_axis, v_axis, _ = seed_frames[idx1]
            dp = p - p1
            lx = dp.dot(u_axis)
            ly = dp.dot(v_axis)
            angle = math.atan2(ly, lx)

            septa_wave = math.cos(septa_count * angle)
            septa_mask = math.sin(math.pi * min(1.0, w / 0.45))
            disp_septa = 0.016 * septa_wave * septa_mask

            # Columella (bumpy polyp center)
            columella_mask = math.exp(-math.pow(d1 / 0.055, 2))
            disp_columella = 0.022 * columella_mask * (
                1.0 + 0.35 * math.cos(28.0 * d1)
            )

            # Micro-porous sponge noise
            micro = 0.005 * (
                math.sin(38.0 * p.x)
                * math.sin(38.0 * p.y)
                * math.cos(38.0 * p.z)
                + 0.5 * math.sin(75.0 * p.x) * math.cos(75.0 * p.z)
            )

            total_disp = (
                disp_pit + disp_wall + disp_septa + disp_columella + micro
            ) * z_fac

            out_norm = v.normal if v.normal.length > 0.1 else Vector((0, 0, 1))
            v.co += out_norm * total_disp

            # Color interpolation: Beige on ridges -> Greenish tint in pits
            t_depth = min(1.0, max(0.0, -disp_pit / pit_depth))
            base_col = color_sandy_beige.lerp(
                color_pit_green, t_depth * z_fac
            )

            if t_depth > 0.7:
                deep_t = (t_depth - 0.7) / 0.3
                base_col = base_col.lerp(color_deep_crev, deep_t * 0.6)

            # Subtle septa highlight in color
            base_col.x += 0.03 * disp_septa
            base_col.y += 0.03 * disp_septa
            base_col.z += 0.02 * disp_septa

            vertex_colors[v.index] = base_col
        else:
            # Flat base rim color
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
    node_bsdf.inputs["Roughness"].default_value = 0.75

    node_attr = nodes.new(type="ShaderNodeAttribute")
    node_attr.location = (-200, 0)
    node_attr.attribute_name = "CoralColor"

    links.new(node_attr.outputs["Color"], node_bsdf.inputs["Base Color"])
    links.new(node_bsdf.outputs["BSDF"], node_output.inputs["Surface"])

    coral_obj.data.materials.append(mat)

    # 6. Add Subdivision Surface modifier for ultra-clean rendering
    subsurf = coral_obj.modifiers.new(name="Subsurf", type="SUBSURF")
    subsurf.levels = 1
    subsurf.render_levels = 1

    # Ensure object is selected and sits cleanly at origin
    bpy.context.view_layer.objects.active = coral_obj
    coral_obj.select_set(True)


create_honeycomb_coral()