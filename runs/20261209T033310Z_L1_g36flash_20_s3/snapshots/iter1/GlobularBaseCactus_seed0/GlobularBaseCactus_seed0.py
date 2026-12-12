import math
import bmesh
import bpy


def purge_scene():
    """Clear existing objects, meshes, and materials from the scene."""
    for obj in list(bpy.data.objects):
        bpy.data.objects.remove(obj, do_unlink=True)
    for mesh in list(bpy.data.meshes):
        bpy.data.meshes.remove(mesh, do_unlink=True)
    for mat in list(bpy.data.materials):
        bpy.data.materials.remove(mat, do_unlink=True)


def generate_cactus_mesh_data(n_rings=140, n_segments=256, n_ribs=16):
    """Generate vertex positions and quad face topology for a globular ribbed cactus."""
    verts = []
    faces = []

    # Shift Z so the bottom of the cactus sits at Z = 0.0
    z_offset = 1.1

    for i in range(n_rings + 1):
        u = i / n_rings

        # Latitude angle theta from -pi/2 (bottom pole) to +pi/2 (top pole)
        theta = -math.pi / 2.0 + u * math.pi

        s = math.sin(theta)
        c = math.cos(theta)

        # Base radius envelope: smooth ovoid, slightly wider at mid-upper height
        r_envelope = c * (1.0 + 0.12 * s - 0.08 * s * s) if c > 0 else 0.0

        # Base Z coordinate
        z_base = 1.1 * s

        # Sunken apex crater at top of cactus (s > 0.2)
        if s > 0.2:
            t_apex = (s - 0.2) / 0.8
            z_dip = 0.35 * (t_apex**2.2)
            z_base -= z_dip
            r_envelope *= 1.0 - 0.3 * (t_apex**2.5)

        # Base stem taper near bottom pole
        if s < -0.8:
            t_base = (-0.8 - s) / 0.2
            r_envelope *= 1.0 - 0.2 * t_base

        # Spiral twist along height + swirled apex
        twist = 0.35 * (s + 1.0) / 2.0
        if s > 0.0:
            twist += 0.5 * (s**2)

        # Vertical scalloped lobing (notches along height of ribs)
        scallop = 1.0 + 0.035 * math.cos(28.0 * theta) * (max(0.0, c) ** 0.5)

        # Rib depth modulation: maximum around middle, vanishes at poles
        rib_amp = 0.19 * (max(0.0, c) ** 0.4) * scallop

        for j in range(n_segments):
            v_frac = j / n_segments
            phi = v_frac * 2.0 * math.pi
            phi_twisted = phi + twist

            # Cross-sectional rib profile: broad rounded lobes with deep valleys
            cos_rib = math.cos(n_ribs * phi_twisted)
            w = 0.5 * (cos_rib + 1.0)
            rib_shape = math.pow(w, 0.5) - 0.45

            r_final = max(0.0, r_envelope + rib_amp * rib_shape)
            z_final = z_base + 0.12 * rib_amp * rib_shape * c + z_offset

            x = r_final * math.cos(phi)
            y = r_final * math.sin(phi)

            verts.append((x, y, z_final))

    # Construct quad grid faces
    for i in range(n_rings):
        for j in range(n_segments):
            j_next = (j + 1) % n_segments
            v1 = i * n_segments + j
            v2 = i * n_segments + j_next
            v3 = (i + 1) * n_segments + j_next
            v4 = (i + 1) * n_segments + j
            faces.append((v1, v2, v3, v4))

    return verts, faces


def build_globular_cactus():
    purge_scene()

    # Generate raw mesh data
    verts, faces = generate_cactus_mesh_data(
        n_rings=140, n_segments=256, n_ribs=16
    )

    # Create mesh container
    mesh_data = bpy.data.meshes.new("GlobularCactusMesh")

    # Use BMesh to process topology and weld poles
    bm = bmesh.new()

    bm_verts = [bm.verts.new(v) for v in verts]
    bm.verts.ensure_lookup_table()

    for f in faces:
        try:
            bm.faces.new([bm_verts[idx] for idx in f])
        except ValueError:
            pass

    # Weld pole vertices at top and bottom to create clean triangle fans
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-4)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)

    # Set smooth shading flag on all faces
    for face in bm.faces:
        face.smooth = True

    bm.to_mesh(mesh_data)
    bm.free()

    # Create scene object
    cactus_obj = bpy.data.objects.new("GlobularCactus", mesh_data)
    bpy.context.collection.objects.link(cactus_obj)

    # Add Subdivision Surface Modifier for smooth organic base geometry
    subsurf = cactus_obj.modifiers.new(name="Subdivision", type="SUBSURF")
    subsurf.levels = 2
    subsurf.render_levels = 2

    # Create and assign plain white base material
    mat = bpy.data.materials.new(name="PlainWhiteMaterial")
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs["Base Color"].default_value = (0.92, 0.92, 0.92, 1.0)
        bsdf.inputs["Roughness"].default_value = 0.45
        bsdf.inputs["Metallic"].default_value = 0.0

    cactus_obj.data.materials.append(mat)


build_globular_cactus()
