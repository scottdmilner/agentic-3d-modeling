import math
import bmesh
import bpy


def clear_scene():
    """Clear all existing objects, meshes, and materials from the scene."""
    for obj in list(bpy.data.objects):
        bpy.data.objects.remove(obj, do_unlink=True)
    for mesh in list(bpy.data.meshes):
        bpy.data.meshes.remove(mesh, do_unlink=True)
    for mat in list(bpy.data.materials):
        bpy.data.materials.remove(mat, do_unlink=True)


def create_globular_cactus_mesh():
    # Structural parameters
    n_ribs = 13  # Odd number of ribs for a natural organic feel
    twist_angle = 0.42  # Spiral twist along height (in radians)
    height = 1.75
    radius = 1.15

    # Grid resolution
    res_u = 156  # 13 ribs * 12 divisions per rib for smooth quad topology
    res_v = 90  # Vertical divisions from base to top pole

    verts = []
    faces = []

    # 1. Bottom pole vertex
    z_bottom_raw = -height * 0.5 * 0.95
    verts.append((0.0, 0.0, z_bottom_raw))
    bot_pole_idx = 0

    # 2. Intermediate rings (from near bottom pole to near top pole)
    for iv in range(1, res_v):
        v_frac = iv / res_v
        v = -math.pi * 0.5 + math.pi * v_frac

        sin_v = math.sin(v)
        cos_v = math.cos(v)

        # Base globular ovoid envelope
        r_env = (cos_v**0.65) * (1.0 + 0.08 * sin_v - 0.12 * (sin_v**2))
        z = sin_v * (height * 0.5)

        # Top crown depression (characteristic sunken apex of globular cacti)
        if v > 0.35 * math.pi:
            crown_t = (v - 0.35 * math.pi) / (0.15 * math.pi)
            crown_t = min(1.0, max(0.0, crown_t))
            z -= 0.22 * (crown_t**2) * height * 0.5
            r_env *= 1.0 - 0.15 * (crown_t**2)

        # Gentle bottom flattening
        if v < -0.35 * math.pi:
            base_t = (-0.35 * math.pi - v) / (0.15 * math.pi)
            base_t = min(1.0, max(0.0, base_t))
            z += 0.08 * (base_t**2) * height * 0.5

        # Fade rib depth near the poles
        fade = (cos_v**0.45) if cos_v > 0 else 0.0

        for iu in range(res_u):
            u_frac = iu / res_u
            u = 2.0 * math.pi * u_frac

            # Angle with spiral twist wrapping around the vertical axis
            theta = u + twist_angle * sin_v

            # Rib cross-sectional profile: rounded crests and narrow valleys
            cos_rib = math.cos(n_ribs * theta)
            cos_2rib = math.cos(2.0 * n_ribs * theta)
            p_rib = (cos_rib - 0.22 * cos_2rib) / 1.22

            # Scalloped vertical lobing along the crest of each rib
            lobe_freq = 16.0
            lobe_phase = lobe_freq * (v + 0.04 * math.sin(n_ribs * theta))
            lobe_val = math.cos(lobe_phase)

            # Apply lobing modulation primarily to the outer crests
            crest_factor = max(0.0, p_rib) ** 1.2
            lobe_mod = 1.0 + 0.25 * crest_factor * lobe_val

            # Total radial offset
            rib_depth = 0.20
            r_rib_offset = rib_depth * p_rib * lobe_mod
            r_total = radius * r_env * (1.0 + fade * r_rib_offset)

            x = r_total * math.cos(u)
            y = r_total * math.sin(u)

            verts.append((x, y, z))

    # 3. Top pole vertex (sunken center crown)
    z_top_raw = (height * 0.5) - 0.22 * (height * 0.5)
    verts.append((0.0, 0.0, z_top_raw))
    top_pole_idx = len(verts) - 1

    # Shift geometry so the base rests cleanly on Z = 0
    z_min = min(v[2] for v in verts)
    verts = [(v[0], v[1], v[2] - z_min) for v in verts]

    # Topology connections
    # Bottom pole triangle fan
    first_ring_start = 1
    for iu in range(res_u):
        next_iu = (iu + 1) % res_u
        v1 = bot_pole_idx
        v2 = first_ring_start + iu
        v3 = first_ring_start + next_iu
        faces.append((v1, v3, v2))

    # Quad rings for the ribbed body
    for iv in range(1, res_v - 1):
        ring1_start = 1 + (iv - 1) * res_u
        ring2_start = 1 + iv * res_u
        for iu in range(res_u):
            next_iu = (iu + 1) % res_u
            v1 = ring1_start + iu
            v2 = ring1_start + next_iu
            v3 = ring2_start + next_iu
            v4 = ring2_start + iu
            faces.append((v1, v2, v3, v4))

    # Top pole triangle fan
    last_ring_start = 1 + (res_v - 2) * res_u
    for iu in range(res_u):
        next_iu = (iu + 1) % res_u
        v1 = last_ring_start + iu
        v2 = last_ring_start + next_iu
        v3 = top_pole_idx
        faces.append((v1, v2, v3))

    # Create Blender Mesh and Object
    mesh = bpy.data.meshes.new("GlobularCactus_Mesh")
    mesh.from_pydata(verts, [], faces)
    mesh.update()

    obj = bpy.data.objects.new("GlobularCactus", mesh)
    bpy.context.collection.objects.link(obj)

    # Use BMesh to clean normals and enable smooth shading
    bm = bmesh.new()
    bm.from_mesh(mesh)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    for f in bm.faces:
        f.smooth = True
    bm.to_mesh(mesh)
    bm.free()

    # Add Subdivision Surface modifier for smooth organic curvature
    subsurf = obj.modifiers.new(name="Subdivision", type="SUBSURF")
    subsurf.levels = 2
    subsurf.render_levels = 2

    return obj


def setup_plain_white_material(obj):
    """Create and assign a clean plain white shader material."""
    mat = bpy.data.materials.new(name="PlainWhite_BaseMesh")
    mat.use_nodes = True
    nodes = mat.node_tree.nodes

    # Find or create Principled BSDF node
    bsdf = None
    for n in nodes:
        if n.type == "BSDF_PRINCIPLED":
            bsdf = n
            break

    if bsdf:
        bsdf.inputs["Base Color"].default_value = (0.92, 0.92, 0.92, 1.0)
        bsdf.inputs["Roughness"].default_value = 0.35
        if "Metallic" in bsdf.inputs:
            bsdf.inputs["Metallic"].default_value = 0.0

    if obj.data.materials:
        obj.data.materials[0] = mat
    else:
        obj.data.materials.append(mat)


def main():
    clear_scene()
    cactus_obj = create_globular_cactus_mesh()
    setup_plain_white_material(cactus_obj)


main()
