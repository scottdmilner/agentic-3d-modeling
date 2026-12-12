import math
import bmesh
import bpy


def smoothstep(edge0, edge1, x):
    t = max(0.0, min(1.0, (x - edge0) / (edge1 - edge0)))
    return t * t * (3.0 - 2.0 * t)


def create_nature_trinket():
    # Clear default scene
    bpy.ops.object.select_all(action="SELECT")
    bpy.ops.object.delete()

    # Create Materials (solid procedural shading without image textures)
    mat_upper = bpy.data.materials.new(name="Cream_Beige_Disc")
    mat_upper.use_nodes = True
    nodes_u = mat_upper.node_tree.nodes
    bsdf_u = nodes_u.get("Principled BSDF")
    if bsdf_u:
        bsdf_u.inputs["Base Color"].default_value = (0.91, 0.86, 0.76, 1.0)
        bsdf_u.inputs["Roughness"].default_value = 0.38

    mat_base = bpy.data.materials.new(name="Charcoal_Base_Disc")
    mat_base.use_nodes = True
    nodes_b = mat_base.node_tree.nodes
    bsdf_b = nodes_b.get("Principled BSDF")
    if bsdf_b:
        bsdf_b.inputs["Base Color"].default_value = (0.06, 0.06, 0.07, 1.0)
        bsdf_b.inputs["Roughness"].default_value = 0.45

    # Create Object and Mesh
    mesh = bpy.data.meshes.new("NatureTrinketMesh")
    obj = bpy.data.objects.new("Nature_Trinket", mesh)
    bpy.context.collection.objects.link(obj)

    obj.data.materials.append(mat_upper)  # Material index 0
    obj.data.materials.append(mat_base)  # Material index 1

    bm = bmesh.new()

    # ==========================================
    # 1. UPPER DISC (Cream/Beige with Zen/Tree Rings)
    # ==========================================
    rx_u, ry_u = 1.60, 1.12
    thickness_u = 0.20
    nr_u = 72
    nt_u = 128
    n_waves = 9.5

    top_verts = []

    # Ring center offset for organic natural growth/zen rake look
    ux_c, uy_c = 0.04, -0.03
    d_c = math.sqrt(ux_c**2 + uy_c**2)
    z_c = thickness_u + thickness_u * 0.35
    v_center = bm.verts.new((0.0, 0.0, z_c))
    top_verts.append([v_center])

    # Concentric polar mesh for upper surface
    for i in range(1, nr_u + 1):
        u = i / nr_u
        ring = []
        for j in range(nt_u):
            angle = 2.0 * math.pi * j / nt_u
            x = u * math.cos(angle) * rx_u
            y = u * math.sin(angle) * ry_u

            ux = x / rx_u
            uy = y / ry_u

            # Organic wave distortion along radial rings
            d_ring = math.sqrt((ux - ux_c) ** 2 + (uy - uy_c) ** 2)
            wobble = 0.012 * math.sin(3 * angle + d_ring * 6.0) + 0.008 * math.cos(
                5 * angle - d_ring * 3.0
            )
            d_mod = d_ring + wobble * d_ring

            z_dome = thickness_u * 0.35 * max(0.0, 1.0 - u * u)

            # Concentric zen sand / tree trunk ring profile
            wave = math.sin(2.0 * math.pi * n_waves * d_mod)
            wave_shaped = math.copysign(abs(wave) ** 0.8, wave)

            edge_fade = 1.0 - smoothstep(0.82, 0.98, u)
            center_fade = smoothstep(0.0, 0.06, u)
            ridge_h = 0.024 * wave_shaped * edge_fade * center_fade

            # Soft rim curvature drop-off
            rim_drop = 0.0
            if u > 0.88:
                t = (u - 0.88) / 0.12
                rim_drop = 0.06 * (t**2)

            z = thickness_u + z_dome + ridge_h - rim_drop

            v = bm.verts.new((x, y, z))
            ring.append(v)
        top_verts.append(ring)

    # Top surface faces
    for j in range(nt_u):
        j_next = (j + 1) % nt_u
        f = bm.faces.new((v_center, top_verts[1][j], top_verts[1][j_next]))
        f.material_index = 0

    for i in range(1, nr_u):
        r_in = top_verts[i]
        r_out = top_verts[i + 1]
        for j in range(nt_u):
            j_next = (j + 1) % nt_u
            f = bm.faces.new(
                (r_in[j], r_in[j_next], r_out[j_next], r_out[j])
            )
            f.material_index = 0

    # Side wall of Upper Disc
    outer_top_ring = top_verts[nr_u]
    wall_steps = 4
    prev_ring = outer_top_ring

    for s in range(1, wall_steps + 1):
        factor = s / wall_steps
        z_wall = outer_top_ring[0].co.z * (1.0 - factor) + 0.015 * factor
        r_scale = 1.0 - 0.035 * (factor**1.5)

        curr_ring = []
        for j in range(nt_u):
            angle = 2.0 * math.pi * j / nt_u
            x = r_scale * math.cos(angle) * rx_u
            y = r_scale * math.sin(angle) * ry_u
            v = bm.verts.new((x, y, z_wall))
            curr_ring.append(v)

        for j in range(nt_u):
            j_next = (j + 1) % nt_u
            f = bm.faces.new(
                (prev_ring[j], curr_ring[j], curr_ring[j_next], prev_ring[j_next])
            )
            f.material_index = 0

        prev_ring = curr_ring

    # Bottom cap of Upper Disc
    v_bot_u = bm.verts.new((0.0, 0.0, 0.015))
    for j in range(nt_u):
        j_next = (j + 1) % nt_u
        f = bm.faces.new((v_bot_u, prev_ring[j_next], prev_ring[j]))
        f.material_index = 0

    # ==========================================
    # 2. BASE DISC (Dark Charcoal)
    # ==========================================
    rx_b, ry_b = 1.44, 1.00
    z_bot_b = -0.12
    z_top_b = 0.02
    layers_b = 10
    nt_b = 96

    vert_layers_b = []
    for k in range(layers_b + 1):
        v_t = k / layers_b
        z = z_bot_b + (z_top_b - z_bot_b) * v_t

        # Beveled edge profile
        if v_t < 0.25:
            rf = 0.90 + 0.10 * math.sin((v_t / 0.25) * (math.pi / 2.0))
        elif v_t > 0.75:
            rf = 0.93 + 0.07 * math.sin(((1.0 - v_t) / 0.25) * (math.pi / 2.0))
        else:
            rf = 1.0

        ring = []
        for j in range(nt_b):
            angle = 2.0 * math.pi * j / nt_b
            subtle = 0.004 * math.cos(3 * angle)
            x = (rf + subtle) * math.cos(angle) * rx_b
            y = (rf + subtle) * math.sin(angle) * ry_b
            v = bm.verts.new((x, y, z))
            ring.append(v)
        vert_layers_b.append(ring)

    # Wall faces for Base Disc
    for k in range(layers_b):
        r1 = vert_layers_b[k]
        r2 = vert_layers_b[k + 1]
        for j in range(nt_b):
            j_next = (j + 1) % nt_b
            f = bm.faces.new((r1[j], r1[j_next], r2[j_next], r2[j]))
            f.material_index = 1

    # Base Disc top cap
    v_top_b = bm.verts.new((0.0, 0.0, z_top_b))
    top_ring_b = vert_layers_b[-1]
    for j in range(nt_b):
        j_next = (j + 1) % nt_b
        f = bm.faces.new((v_top_b, top_ring_b[j], top_ring_b[j_next]))
        f.material_index = 1

    # Base Disc bottom cap
    v_bot_b = bm.verts.new((0.0, 0.0, z_bot_b))
    bot_ring_b = vert_layers_b[0]
    for j in range(nt_b):
        j_next = (j + 1) % nt_b
        f = bm.faces.new((v_bot_b, bot_ring_b[j_next], bot_ring_b[j]))
        f.material_index = 1

    # Apply smooth shading across all faces
    for f in bm.faces:
        f.smooth = True

    bm.to_mesh(mesh)
    bm.free()

    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)


create_nature_trinket()
