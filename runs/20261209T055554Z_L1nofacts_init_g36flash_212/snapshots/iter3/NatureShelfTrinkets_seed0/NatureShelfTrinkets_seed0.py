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

def create_material(name, color, roughness=0.4, metallic=0.0):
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
    """
    Creates a distinct, slightly smaller solid oval base disc beneath the upper disc,
    forming a visible two-tiered stacked structure.
    """
    mesh = bpy.data.meshes.new("BaseDiscMesh")
    obj = bpy.data.objects.new("BaseDisc", mesh)
    bpy.context.collection.objects.link(obj)

    bm = bmesh.new()

    rx = 1.35
    ry = 0.90
    n_sectors = 128
    
    # Vertical profile definition for a smooth, thick bevelled pedestal disc
    # (z_height, radius_factor)
    profile = [
        (0.000, 0.82), # Bottom cap inner edge
        (0.000, 0.94), # Bottom edge start
        (0.015, 0.99), # Bottom bevel transition
        (0.040, 1.00), # Lower sidewall
        (0.120, 1.00), # Upper sidewall
        (0.145, 0.98), # Top bevel transition
        (0.160, 0.93), # Top edge chamfer
        (0.160, 0.80), # Top cap inner edge
    ]

    v_bot_center = bm.verts.new((0.0, 0.0, 0.0))
    v_top_center = bm.verts.new((0.0, 0.0, 0.160))

    ring_layers = []

    for z_val, r_fac in profile:
        current_ring = []
        for s_idx in range(n_sectors):
            angle = 2.0 * math.pi * s_idx / n_sectors
            x = rx * r_fac * math.cos(angle)
            y = ry * r_fac * math.sin(angle)
            v = bm.verts.new((x, y, z_val))
            current_ring.append(v)
        ring_layers.append(current_ring)

    # Bottom cap fan
    for s_idx in range(n_sectors):
        v1 = ring_layers[0][s_idx]
        v2 = ring_layers[0][(s_idx + 1) % n_sectors]
        bm.faces.new((v_bot_center, v2, v1))

    # Profile quads connecting rings
    for layer_idx in range(len(profile) - 1):
        r1 = ring_layers[layer_idx]
        r2 = ring_layers[layer_idx + 1]
        for s_idx in range(n_sectors):
            v1 = r1[s_idx]
            v2 = r1[(s_idx + 1) % n_sectors]
            v3 = r2[(s_idx + 1) % n_sectors]
            v4 = r2[s_idx]
            bm.faces.new((v1, v2, v3, v4))

    # Top cap fan
    top_ring = ring_layers[-1]
    for s_idx in range(n_sectors):
        v1 = top_ring[s_idx]
        v2 = top_ring[(s_idx + 1) % n_sectors]
        bm.faces.new((v_top_center, v1, v2))

    for f in bm.faces:
        f.smooth = True

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(mesh)
    bm.free()

    return obj

def build_upper_disc():
    """
    Creates the main upper oval disc resting on top of the base disc,
    featuring concentric tree-trunk / zen garden rake ridges on top.
    """
    mesh = bpy.data.meshes.new("UpperDiscMesh")
    obj = bpy.data.objects.new("UpperDisc", mesh)
    bpy.context.collection.objects.link(obj)

    bm = bmesh.new()

    rx = 1.60
    ry = 1.10
    base_z = 0.14  # Sits neatly overlapping the top of the base disc (z=0.16)
    body_height = 0.14
    
    n_rings = 96
    n_sectors = 128
    
    # Organic center offset for tree-ring / zen garden feel
    cx, cy = 0.10, -0.06
    n_ridge_cycles = 13
    ridge_amp = 0.024

    # Generate Top Surface Vertices (Polar topology)
    u0_z = base_z + body_height + 0.045 + ridge_amp * 0.5
    v_center = bm.verts.new((0.0, 0.0, u0_z))

    ring_verts = []

    for r_idx in range(1, n_rings + 1):
        u = r_idx / n_rings
        current_ring = []
        
        for s_idx in range(n_sectors):
            angle = 2.0 * math.pi * s_idx / n_sectors
            cos_a = math.cos(angle)
            sin_a = math.sin(angle)

            x = rx * u * cos_a
            y = ry * u * sin_a

            # Compute radius relative to shifted organic center
            dx = (x - cx) / rx
            dy = (y - cy) / ry
            r_org = math.sqrt(dx * dx + dy * dy)
            theta_org = math.atan2(dy, dx)

            # Organic perturbation (slight wave in ring paths)
            r_distort = r_org + 0.025 * math.sin(3.0 * theta_org + 0.5) * min(1.0, r_org) + 0.01 * math.cos(5.0 * theta_org) * r_org
            r_distort = max(0.0, r_distort)

            # Smooth dome profile
            dome = 0.045 * (1.0 - u * u)

            # Concentric ridge waveform (tree trunk cross-section / zen sand pattern)
            freq = n_ridge_cycles * (r_distort ** 0.88)
            wave = math.cos(2.0 * math.pi * freq)
            wave_shaped = math.copysign(abs(wave) ** 0.85, wave)

            # Fade ridges out near outer rim and center core
            env = (1.0 - u ** 4) * min(1.0, u * 6.0)
            z_ridge = ridge_amp * wave_shaped * env

            # Secondary micro texture for fine raked sand effect
            z_micro = 0.003 * math.cos(2.0 * math.pi * freq * 3.0) * env

            z = base_z + body_height + dome + z_ridge + z_micro

            v = bm.verts.new((x, y, z))
            current_ring.append(v)

        ring_verts.append(current_ring)

    # Build Top Surface Faces
    # Center fan
    for s_idx in range(n_sectors):
        v1 = ring_verts[0][s_idx]
        v2 = ring_verts[0][(s_idx + 1) % n_sectors]
        bm.faces.new((v_center, v1, v2))

    # Ring quads
    for r_idx in range(n_rings - 1):
        r1 = ring_verts[r_idx]
        r2 = ring_verts[r_idx + 1]
        for s_idx in range(n_sectors):
            v1 = r1[s_idx]
            v2 = r1[(s_idx + 1) % n_sectors]
            v3 = r2[(s_idx + 1) % n_sectors]
            v4 = r2[s_idx]
            bm.faces.new((v1, v2, v3, v4))

    # Fillet Rim (rounded outer edge curving downward)
    outer_ring = ring_verts[-1]
    fillet_steps = 6
    fillet_radius_xy = 0.06
    fillet_radius_z = 0.06

    prev_ring = outer_ring
    for step in range(1, fillet_steps + 1):
        t = step / fillet_steps
        phi = (math.pi / 2.0) * t
        d_xy = fillet_radius_xy * (1.0 - math.cos(phi))
        d_z = fillet_radius_z * math.sin(phi)

        step_ring = []
        for s_idx in range(n_sectors):
            orig_v = outer_ring[s_idx]
            angle = 2.0 * math.pi * s_idx / n_sectors
            
            x = orig_v.co.x + d_xy * math.cos(angle)
            y = orig_v.co.y + d_xy * math.sin(angle)
            z = orig_v.co.z - d_z

            v = bm.verts.new((x, y, z))
            step_ring.append(v)

        for s_idx in range(n_sectors):
            v1 = prev_ring[s_idx]
            v2 = prev_ring[(s_idx + 1) % n_sectors]
            v3 = step_ring[(s_idx + 1) % n_sectors]
            v4 = step_ring[s_idx]
            bm.faces.new((v1, v2, v3, v4))

        prev_ring = step_ring

    # Side wall down to upper disc base level
    side_ring = []
    for s_idx in range(n_sectors):
        orig_v = prev_ring[s_idx]
        v = bm.verts.new((orig_v.co.x * 0.97, orig_v.co.y * 0.97, base_z))
        side_ring.append(v)

    for s_idx in range(n_sectors):
        v1 = prev_ring[s_idx]
        v2 = prev_ring[(s_idx + 1) % n_sectors]
        v3 = side_ring[(s_idx + 1) % n_sectors]
        v4 = side_ring[s_idx]
        bm.faces.new((v1, v2, v3, v4))

    # Recessed Bottom Surface of upper disc
    v_bot_center = bm.verts.new((0.0, 0.0, base_z + 0.02))
    bot_inner_ring = []
    for s_idx in range(n_sectors):
        orig_v = side_ring[s_idx]
        v = bm.verts.new((orig_v.co.x * 0.88, orig_v.co.y * 0.88, base_z + 0.02))
        bot_inner_ring.append(v)

    for s_idx in range(n_sectors):
        v1 = side_ring[s_idx]
        v2 = side_ring[(s_idx + 1) % n_sectors]
        v3 = bot_inner_ring[(s_idx + 1) % n_sectors]
        v4 = bot_inner_ring[s_idx]
        bm.faces.new((v1, v2, v3, v4))

    for s_idx in range(n_sectors):
        v1 = bot_inner_ring[s_idx]
        v2 = bot_inner_ring[(s_idx + 1) % n_sectors]
        bm.faces.new((v_bot_center, v2, v1))

    # Set Smooth Shading
    for f in bm.faces:
        f.smooth = True

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(mesh)
    bm.free()

    return obj

def main():
    clear_scene()

    # Create geometry for two-tiered structure
    base_disc = build_base_disc()
    upper_disc = build_upper_disc()

    # Materials setup
    cream_mat = create_material("CreamBeigeCeramic", (0.91, 0.86, 0.77, 1.0), roughness=0.32)
    charcoal_mat = create_material("DarkCharcoalBase", (0.11, 0.11, 0.12, 1.0), roughness=0.45)

    upper_disc.data.materials.append(cream_mat)
    base_disc.data.materials.append(charcoal_mat)

    # Parent upper disc to base disc
    upper_disc.parent = base_disc

    # Set active object
    bpy.context.view_layer.objects.active = base_disc
    base_disc.select_set(True)
    upper_disc.select_set(True)

if __name__ == "__main__":
    main()
