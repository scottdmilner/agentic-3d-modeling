import bpy
import bmesh
import math

def clear_scene():
    if bpy.context.object and bpy.context.object.mode != 'OBJECT':
        bpy.ops.object.mode_set(mode='OBJECT')
    
    for obj in list(bpy.data.objects):
        bpy.data.objects.remove(obj, do_unlink=True)
    for mesh in list(bpy.data.meshes):
        bpy.data.meshes.remove(mesh, do_unlink=True)
    for mat in list(bpy.data.materials):
        bpy.data.materials.remove(mat, do_unlink=True)

def create_material(name, color, roughness=0.4):
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs['Base Color'].default_value = color
        bsdf.inputs['Roughness'].default_value = roughness
    return mat

def build_base_disc():
    # Dark charcoal base disc
    mesh = bpy.data.meshes.new("BaseDiscMesh")
    obj = bpy.data.objects.new("BaseDisc", mesh)
    bpy.context.collection.objects.link(obj)

    bm = bmesh.new()

    rx = 1.35
    ry = 0.90
    z_min = 0.0
    z_max = 0.10
    n_sectors = 128
    bevel_r = 0.04

    v_top_center = bm.verts.new((0.0, 0.0, z_max))
    v_bot_center = bm.verts.new((0.0, 0.0, z_min))

    r_top_in = []
    r_top_out = []
    r_bot_out = []
    r_bot_in = []

    for s in range(n_sectors):
        angle = 2.0 * math.pi * s / n_sectors
        ca, sa = math.cos(angle), math.sin(angle)

        r_top_in.append(bm.verts.new(((rx - bevel_r) * ca, (ry - bevel_r) * sa, z_max)))
        r_top_out.append(bm.verts.new((rx * ca, ry * sa, z_max - 0.02)))
        r_bot_out.append(bm.verts.new((rx * ca, ry * sa, z_min + 0.02)))
        r_bot_in.append(bm.verts.new(((rx - bevel_r) * ca, (ry - bevel_r) * sa, z_min)))

    # Faces
    for s in range(n_sectors):
        s_next = (s + 1) % n_sectors
        bm.faces.new((v_top_center, r_top_in[s], r_top_in[s_next]))
        bm.faces.new((r_top_in[s], r_top_in[s_next], r_top_out[s_next], r_top_out[s]))
        bm.faces.new((r_top_out[s], r_top_out[s_next], r_bot_out[s_next], r_bot_out[s]))
        bm.faces.new((r_bot_out[s], r_bot_out[s_next], r_bot_in[s_next], r_bot_in[s]))
        bm.faces.new((v_bot_center, r_bot_in[s_next], r_bot_in[s]))

    for f in bm.faces:
        f.smooth = True

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(mesh)
    bm.free()

    return obj

def build_upper_disc(base_z):
    # Light cream/beige upper disc resting on top of the base disc
    mesh = bpy.data.meshes.new("UpperDiscMesh")
    obj = bpy.data.objects.new("UpperDisc", mesh)
    bpy.context.collection.objects.link(obj)

    bm = bmesh.new()

    rx = 1.55
    ry = 1.05
    height = 0.12
    
    n_rings = 96
    n_sectors = 144

    # Off-center focal point for organic zen / tree-ring feel
    cx, cy = 0.10, -0.06
    n_ridges = 14
    ridge_amp = 0.025

    # Top surface vertices
    v_center = bm.verts.new((0.0, 0.0, base_z + height + ridge_amp * 0.5))
    ring_verts = []

    for r_idx in range(1, n_rings + 1):
        u = r_idx / n_rings
        current_ring = []

        for s_idx in range(n_sectors):
            angle = 2.0 * math.pi * s_idx / n_sectors
            ca, sa = math.cos(angle), math.sin(angle)

            x = rx * u * ca
            y = ry * u * sa

            # Distance relative to shifted organic center
            dx = (x - cx) / rx
            dy = (y - cy) / ry
            r_org = math.sqrt(dx * dx + dy * dy)
            theta_org = math.atan2(dy, dx)

            # Wave distortion on rings
            r_distort = r_org + 0.02 * math.sin(3.0 * theta_org) * min(1.0, r_org)
            r_distort = max(0.0, r_distort)

            # Smooth dome curve
            dome = 0.035 * (1.0 - u * u)

            # Concentric circular ridges
            freq = n_ridges * (r_distort ** 0.85)
            wave = math.cos(2.0 * math.pi * freq)
            wave_shaped = math.copysign(abs(wave) ** 0.8, wave)

            # Fade near outer rim
            env = (1.0 - u ** 5) * min(1.0, u * 5.0)
            z_ridge = ridge_amp * wave_shaped * env

            z = base_z + height + dome + z_ridge
            v = bm.verts.new((x, y, z))
            current_ring.append(v)

        ring_verts.append(current_ring)

    # Top surface faces
    for s_idx in range(n_sectors):
        v1 = ring_verts[0][s_idx]
        v2 = ring_verts[0][(s_idx + 1) % n_sectors]
        bm.faces.new((v_center, v1, v2))

    for r_idx in range(n_rings - 1):
        r1 = ring_verts[r_idx]
        r2 = ring_verts[r_idx + 1]
        for s_idx in range(n_sectors):
            s_next = (s_idx + 1) % n_sectors
            bm.faces.new((r1[s_idx], r1[s_next], r2[s_next], r2[s_idx]))

    # Rounded outer rim (fillet)
    outer_ring = ring_verts[-1]
    fillet_steps = 5
    fillet_xy = 0.06
    fillet_z = 0.06

    prev_ring = outer_ring
    for step in range(1, fillet_steps + 1):
        t = step / fillet_steps
        phi = (math.pi / 2.0) * t
        d_xy = fillet_xy * (1.0 - math.cos(phi))
        d_z = fillet_z * math.sin(phi)

        step_ring = []
        for s_idx in range(n_sectors):
            orig_v = outer_ring[s_idx]
            angle = 2.0 * math.pi * s_idx / n_sectors
            x = orig_v.co.x + d_xy * math.cos(angle)
            y = orig_v.co.y + d_xy * math.sin(angle)
            z = orig_v.co.z - d_z
            step_ring.append(bm.verts.new((x, y, z)))

        for s_idx in range(n_sectors):
            s_next = (s_idx + 1) % n_sectors
            bm.faces.new((prev_ring[s_idx], prev_ring[s_next], step_ring[s_next], step_ring[s_idx]))

        prev_ring = step_ring

    # Bottom surface bevel to rest cleanly on base
    bot_outer_ring = prev_ring
    bot_inner_ring = []
    v_bot_center = bm.verts.new((0.0, 0.0, base_z))

    for s_idx in range(n_sectors):
        orig_v = bot_outer_ring[s_idx]
        angle = 2.0 * math.pi * s_idx / n_sectors
        # Taper inward to bottom plane
        x = orig_v.co.x * 0.92
        y = orig_v.co.y * 0.92
        bot_inner_ring.append(bm.verts.new((x, y, base_z)))

    for s_idx in range(n_sectors):
        s_next = (s_idx + 1) % n_sectors
        bm.faces.new((bot_outer_ring[s_idx], bot_outer_ring[s_next], bot_inner_ring[s_next], bot_inner_ring[s_idx]))
        bm.faces.new((v_bot_center, bot_inner_ring[s_next], bot_inner_ring[s_idx]))

    for f in bm.faces:
        f.smooth = True

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(mesh)
    bm.free()

    return obj

def main():
    clear_scene()

    base_height = 0.09
    base_disc = build_base_disc()
    upper_disc = build_upper_disc(base_z=base_height)

    # Materials
    charcoal_mat = create_material("DarkCharcoalBase", (0.08, 0.08, 0.09, 1.0), roughness=0.55)
    cream_mat = create_material("CreamBeigeUpper", (0.92, 0.87, 0.78, 1.0), roughness=0.35)

    base_disc.data.materials.append(charcoal_mat)
    upper_disc.data.materials.append(cream_mat)

    # Structure
    upper_disc.parent = base_disc

    bpy.context.view_layer.objects.active = base_disc
    base_disc.select_set(True)
    upper_disc.select_set(True)

if __name__ == "__main__":
    main()