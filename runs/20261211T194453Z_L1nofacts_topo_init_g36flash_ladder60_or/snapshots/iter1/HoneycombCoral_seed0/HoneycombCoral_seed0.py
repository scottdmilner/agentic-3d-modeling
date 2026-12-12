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

    # 1. Base Mesh: Subdivided Cube to achieve clean quad topology without high-valence poles
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=2.0)
    bmesh.ops.subdivide_edges(bm, edges=bm.edges[:], cuts=55, use_grid_fill=True)

    R = 1.8
    height_scale = 0.75

    # Shape the cube into a smooth convex dome on top of a flat bottom base at Z=0
    for v in bm.verts:
        x, y, z = v.co.x, v.co.y, v.co.z
        if z <= 0.0:
            # Flatten lower hemisphere into a flat circular bottom disk at Z=0
            len_xy = math.sqrt(x * x + y * y + z * z)
            angle = math.atan2(y, x)
            warp = (
                1.0
                + 0.07 * math.sin(3 * angle) * math.sin(2 * 1.5707)
                + 0.035 * math.cos(5 * angle)
            )
            if len_xy > 1e-5:
                v.co.x = (x / len_xy) * R * warp
                v.co.y = (y / len_xy) * R * warp
            else:
                v.co.x = 0.0
                v.co.y = 0.0
            v.co.z = 0.0
        else:
            # Upper hemisphere transformed into a full rounded convex dome
            norm_len = math.sqrt(x * x + y * y + z * z)
            nx, ny, nz = x / norm_len, y / norm_len, z / norm_len

            angle = math.atan2(ny, nx)
            elev = math.acos(nz)

            warp = (
                1.0
                + 0.07 * math.sin(3 * angle) * math.sin(2 * elev)
                + 0.035 * math.cos(5 * angle)
            )

            v.co.x = nx * R * warp
            v.co.y = ny * R * warp
            v.co.z = nz * R * height_scale * warp

    bmesh.ops.recalc_face_normals(bm)

    # 2. Distribute seed points for irregular honeycomb corallite cells across upper dome
    seeds = []
    seed_frames = []
    num_seeds = 350

    for i in range(num_seeds):
        frac = 0.02 + 0.95 * (i / float(num_seeds))
        phi = math.acos(1.0 - frac)
        theta = math.pi * (1.0 + math.sqrt(5.0)) * i

        sx = math.sin(phi) * math.cos(theta)
        sy = math.sin(phi) * math.sin(theta)
        sz = math.cos(phi)

        angle = math.atan2(sy, sx)
        warp = (
            1.0
            + 0.07 * math.sin(3 * angle) * math.sin(2 * phi)
            + 0.035 * math.cos(5 * angle)
        )

        jx = (random.random() - 0.5) * 0.10
        jy = (random.random() - 0.5) * 0.10
        jz = (random.random() - 0.5) * 0.05

        pos = Vector(
            (
                (sx * R * warp) + jx,
                (sy * R * warp) + jy,
                (sz * R * height_scale * warp) + jz,
            )
        )
        seeds.append(pos)

        norm = Vector((pos.x, pos.y, pos.z / height_scale)).normalized()
        ref = Vector((0, 0, 1)) if abs(norm.z) < 0.85 else Vector((1, 0, 0))
        u_axis = norm.cross(ref).normalized()
        v_axis = norm.cross(u_axis).normalized()
        seed_frames.append((u_axis, v_axis, norm))

    kd = KDTree(len(seeds))
    for i, s in enumerate(seeds):
        kd.insert(s, i)
    kd.balance()

    # 3. Surface cell displacement & color mapping for deep honeycomb pits
    pit_depth = 0.18
    wall_height = 0.05
    septa_count = 12

    color_sandy_beige = Vector((0.85, 0.76, 0.62, 1.0))
    color_pit_green = Vector((0.34, 0.42, 0.29, 1.0))
    color_deep_crev = Vector((0.20, 0.28, 0.18, 1.0))

    bm.verts.ensure_lookup_table()
    vertex_colors = [None] * len(bm.verts)

    for v in bm.verts:
        p = v.co
        z_fac = smoothstep(0.01, 0.25, p.z)

        if z_fac > 0 and p.z > 0.001:
            near = kd.find_n(p, 2)
            p1, idx1, d1 = near[0]
            p2, idx2, d2 = near[1]

            delta_d = d2 - d1

            # Honeycomb cell wall ridges
            wall_mask = math.exp(-25.0 * delta_d)
            disp_wall = wall_height * wall_mask

            # Deep pitted cell centers
            pit_mask = 1.0 - math.exp(-8.0 * delta_d)
            disp_pit = -pit_depth * pit_mask

            # Radiating septa ribs inside each pit
            u_axis, v_axis, _ = seed_frames[idx1]
            dp = p - p1
            lx = dp.dot(u_axis)
            ly = dp.dot(v_axis)
            cell_angle = math.atan2(ly, lx)

            septa_wave = math.cos(septa_count * cell_angle)
            septa_mask = math.sin(math.pi * min(1.0, delta_d / 0.20))
            disp_septa = 0.022 * septa_wave * septa_mask

            # Central bumpy polyp cluster (columella)
            columella_mask = math.exp(-math.pow(d1 / 0.05, 2))
            disp_columella = 0.035 * columella_mask * (
                1.0 + 0.35 * math.cos(30.0 * d1)
            )

            # Sponge-like micro-porous texture
            micro = 0.008 * (
                math.sin(42.0 * p.x) * math.sin(42.0 * p.y) * math.cos(42.0 * p.z)
                + 0.5 * math.sin(80.0 * p.x) * math.cos(80.0 * p.z)
            )

            total_disp = (
                disp_pit + disp_wall + disp_septa + disp_columella + micro
            ) * z_fac

            norm_dir = Vector((p.x, p.y, p.z / height_scale)).normalized()
            v.co += norm_dir * total_disp

            # Color interpolation: Sandy beige on cell walls -> Greenish tint in pits
            t_depth = min(1.0, max(0.0, -disp_pit / pit_depth))
            col = color_sandy_beige.lerp(color_pit_green, t_depth * z_fac)

            if t_depth > 0.65:
                deep_t = (t_depth - 0.65) / 0.35
                col = col.lerp(color_deep_crev, deep_t * 0.7)

            col.x += 0.02 * disp_septa
            col.y += 0.02 * disp_septa
            col.z += 0.015 * disp_septa

            vertex_colors[v.index] = col
        else:
            vertex_colors[v.index] = color_sandy_beige.copy()

    # Create Object and Mesh
    mesh = bpy.data.meshes.new("HoneycombCoralMesh")
    bm.to_mesh(mesh)
    bm.free()

    coral_obj = bpy.data.objects.new("HoneycombCoral", mesh)
    bpy.context.collection.objects.link(coral_obj)

    # 4. Attach vertex colors
    color_attr = mesh.color_attributes.new(
        name="CoralColor", type="FLOAT_COLOR", domain="POINT"
    )
    for i, col in enumerate(vertex_colors):
        color_attr.data[i].color = (col.x, col.y, col.z, col.w)

    for poly in mesh.polygons:
        poly.use_smooth = True

    # 5. Create procedural shader material
    mat = bpy.data.materials.new(name="CoralMaterial")
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    links = mat.node_tree.links
    nodes.clear()

    node_output = nodes.new(type="ShaderNodeOutputMaterial")
    node_output.location = (400, 0)

    node_bsdf = nodes.new(type="ShaderNodeBsdfPrincipled")
    node_bsdf.location = (100, 0)
    node_bsdf.inputs["Roughness"].default_value = 0.80

    node_attr = nodes.new(type="ShaderNodeAttribute")
    node_attr.location = (-200, 0)
    node_attr.attribute_name = "CoralColor"

    links.new(node_attr.outputs["Color"], node_bsdf.inputs["Base Color"])
    links.new(node_bsdf.outputs["BSDF"], node_output.inputs["Surface"])

    coral_obj.data.materials.append(mat)

    # 6. Apply Subdivision Surface Modifier for organic output
    subsurf = coral_obj.modifiers.new(name="Subsurf", type="SUBSURF")
    subsurf.levels = 1
    subsurf.render_levels = 1

    bpy.context.view_layer.objects.active = coral_obj
    coral_obj.select_set(True)


create_honeycomb_coral()