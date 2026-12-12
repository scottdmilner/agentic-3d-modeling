import bpy
import bmesh
import math
from mathutils import Vector

def clear_scene():
    if bpy.context.object and bpy.context.object.mode != 'OBJECT':
        bpy.ops.object.mode_set(mode='OBJECT')
    
    for obj in list(bpy.data.objects):
        bpy.data.objects.remove(obj, do_unlink=True)
    for mesh in list(bpy.data.meshes):
        bpy.data.meshes.remove(mesh, do_unlink=True)
    for mat in list(bpy.data.materials):
        bpy.data.materials.remove(mat, do_unlink=True)

def create_material(name, color, roughness=0.35, metallic=0.0):
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    bsdf = nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs['Base Color'].default_value = color
        bsdf.inputs['Roughness'].default_value = roughness
        if 'Metallic' in bsdf.inputs:
            bsdf.inputs['Metallic'].default_value = metallic
    return mat

def build_base_disc():
    """Dark charcoal base disc with beveled edges, sitting on z=0."""
    mesh = bpy.data.meshes.new("BaseDiscMesh")
    obj = bpy.data.objects.new("BaseDisc", mesh)
    bpy.context.collection.objects.link(obj)

    bm = bmesh.new()

    rx = 1.48
    ry = 1.00
    z_bottom = 0.0
    z_top = 0.12
    n_sectors = 128
    bevel_val = 0.035

    v_top_center = bm.verts.new((0.0, 0.0, z_top))
    v_bot_center = bm.verts.new((0.0, 0.0, z_bottom))

    r_top_inner = []
    r_top_outer = []
    r_bot_outer = []
    r_bot_inner = []

    for s_idx in range(n_sectors):
        angle = 2.0 * math.pi * s_idx / n_sectors
        cos_a = math.cos(angle)
        sin_a = math.sin(angle)

        r_top_inner.append(bm.verts.new(((rx - bevel_val) * cos_a, (ry - bevel_val) * sin_a, z_top)))
        r_top_outer.append(bm.verts.new((rx * cos_a, ry * sin_a, z_top - bevel_val)))
        r_bot_outer.append(bm.verts.new((rx * cos_a, ry * sin_a, z_bottom + bevel_val)))
        r_bot_inner.append(bm.verts.new(((rx - bevel_val) * cos_a, (ry - bevel_val) * sin_a, z_bottom)))

    # Top Cap
    for s_idx in range(n_sectors):
        v1 = r_top_inner[s_idx]
        v2 = r_top_inner[(s_idx + 1) % n_sectors]
        bm.faces.new((v_top_center, v1, v2))

    # Top Bevel Chamfer
    for s_idx in range(n_sectors):
        v1 = r_top_inner[s_idx]
        v2 = r_top_inner[(s_idx + 1) % n_sectors]
        v3 = r_top_outer[(s_idx + 1) % n_sectors]
        v4 = r_top_outer[s_idx]
        bm.faces.new((v1, v2, v3, v4))

    # Side Wall
    for s_idx in range(n_sectors):
        v1 = r_top_outer[s_idx]
        v2 = r_top_outer[(s_idx + 1) % n_sectors]
        v3 = r_bot_outer[(s_idx + 1) % n_sectors]
        v4 = r_bot_outer[s_idx]
        bm.faces.new((v1, v2, v3, v4))

    # Bottom Bevel Chamfer
    for s_idx in range(n_sectors):
        v1 = r_bot_outer[s_idx]
        v2 = r_bot_outer[(s_idx + 1) % n_sectors]
        v3 = r_bot_inner[(s_idx + 1) % n_sectors]
        v4 = r_bot_inner[s_idx]
        bm.faces.new((v1, v2, v3, v4))

    # Bottom Cap
    for s_idx in range(n_sectors):
        v1 = r_bot_inner[s_idx]
        v2 = r_bot_inner[(s_idx + 1) % n_sectors]
        bm.faces.new((v_bot_center, v2, v1))

    for f in bm.faces:
        f.smooth = True

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(mesh)
    bm.free()

    return obj

def build_upper_disc():
    """Upper cream disc with concentric tree-ring / zen garden ridges.
    Features an undercut profile tapering down to rest on the base disc,
    exposing the dark charcoal base rim underneath.
    """
    mesh = bpy.data.meshes.new("UpperDiscMesh")
    obj = bpy.data.objects.new("UpperDisc", mesh)
    bpy.context.collection.objects.link(obj)

    bm = bmesh.new()

    rx_max = 1.62
    ry_max = 1.12
    z_base = 0.12          # Rests on top of base disc
    z_top_edge = 0.28      # Height of top surface outer rim
    
    n_rings = 96
    n_sectors = 128
    
    cx, cy = 0.08, -0.05
    n_ridge_cycles = 14
    ridge_amp = 0.024

    # Center vertex of top surface
    u0_z = z_top_edge + 0.04 + ridge_amp * 0.5
    v_center = bm.verts.new((0.0, 0.0, u0_z))

    ring_verts = []

    # 1. Top Surface Geometry (Concentric circular/organic tree rings)
    for r_idx in range(1, n_rings + 1):
        u = r_idx / n_rings
        current_ring = []
        
        for s_idx in range(n_sectors):
            angle = 2.0 * math.pi * s_idx / n_sectors
            cos_a = math.cos(angle)
            sin_a = math.sin(angle)

            x = rx_max * u * cos_a
            y = ry_max * u * sin_a

            dx = (x - cx) / rx_max
            dy = (y - cy) / ry_max
            r_org = math.sqrt(dx * dx + dy * dy)
            theta_org = math.atan2(dy, dx)

            # Organic perturbation along rings
            r_distort = r_org + 0.02 * math.sin(3.0 * theta_org + 0.5) * min(1.0, r_org) + 0.008 * math.cos(5.0 * theta_org) * r_org
            r_distort = max(0.0, r_distort)

            # Domed height profile
            dome = 0.04 * (1.0 - u * u)

            # Concentric ridge waveform (cross-section trunk / raked sand pattern)
            freq = n_ridge_cycles * (r_distort ** 0.88)
            wave = math.cos(2.0 * math.pi * freq)
            wave_shaped = math.copysign(abs(wave) ** 0.85, wave)

            # Smooth attenuation near rim and center
            env = (1.0 - u ** 4) * min(1.0, u * 5.0)
            z_ridge = ridge_amp * wave_shaped * env

            # Fine micro-texture for raked sand grain feeling
            z_micro = 0.002 * math.cos(2.0 * math.pi * freq * 3.0) * env

            z = z_top_edge + dome + z_ridge + z_micro

            v = bm.verts.new((x, y, z))
            current_ring.append(v)

        ring_verts.append(current_ring)

    # Top Surface Faces
    for s_idx in range(n_sectors):
        v1 = ring_verts[0][s_idx]
        v2 = ring_verts[0][(s_idx + 1) % n_sectors]
        bm.faces.new((v_center, v1, v2))

    for r_idx in range(n_rings - 1):
        r1 = ring_verts[r_idx]
        r2 = ring_verts[r_idx + 1]
        for s_idx in range(n_sectors):
            v1 = r1[s_idx]
            v2 = r1[(s_idx + 1) % n_sectors]
            v3 = r2[(s_idx + 1) % n_sectors]
            v4 = r2[s_idx]
            bm.faces.new((v1, v2, v3, v4))

    # 2. Undercut Side Wall & Curved Rim Transition down to base disc contact
    # Tapers inward so that the dark charcoal base disc protrudes visibly beneath it.
    n_side_steps = 14
    prev_ring = ring_verts[-1]

    for step in range(1, n_side_steps + 1):
        t = step / n_side_steps
        
        # Height transitions from z_top_edge down to z_base
        z = z_top_edge * (1.0 - t) + z_base * t

        # Radial profile curves inward (undercut taper) from 1.0 to ~0.78
        r_factor = 1.0 + 0.03 * math.sin(math.pi * t) - 0.23 * (t ** 1.3)

        step_ring = []
        for s_idx in range(n_sectors):
            angle = 2.0 * math.pi * s_idx / n_sectors
            x = rx_max * r_factor * math.cos(angle)
            y = ry_max * r_factor * math.sin(angle)
            v = bm.verts.new((x, y, z))
            step_ring.append(v)

        for s_idx in range(n_sectors):
            v1 = prev_ring[s_idx]
            v2 = prev_ring[(s_idx + 1) % n_sectors]
            v3 = step_ring[(s_idx + 1) % n_sectors]
            v4 = step_ring[s_idx]
            bm.faces.new((v1, v2, v3, v4))

        prev_ring = step_ring

    # 3. Recessed Bottom Face of upper disc resting at z_base
    v_bot_center = bm.verts.new((0.0, 0.0, z_base))
    for s_idx in range(n_sectors):
        v1 = prev_ring[s_idx]
        v2 = prev_ring[(s_idx + 1) % n_sectors]
        bm.faces.new((v_bot_center, v2, v1))

    for f in bm.faces:
        f.smooth = True

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(mesh)
    bm.free()

    return obj

def main():
    clear_scene()

    base_disc = build_base_disc()
    upper_disc = build_upper_disc()

    cream_mat = create_material("CreamBeigeCeramic", (0.91, 0.86, 0.77, 1.0), roughness=0.32)
    charcoal_mat = create_material("DarkCharcoalBase", (0.11, 0.11, 0.12, 1.0), roughness=0.45)

    upper_disc.data.materials.append(cream_mat)
    base_disc.data.materials.append(charcoal_mat)

    upper_disc.parent = base_disc

    bpy.context.view_layer.objects.active = base_disc
    base_disc.select_set(True)
    upper_disc.select_set(True)

if __name__ == "__main__":
    main()
