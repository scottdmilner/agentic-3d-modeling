import math
import bpy
import bmesh


def clear_scene():
    """Removes default objects from the scene."""
    for obj in list(bpy.data.objects):
        bpy.data.objects.remove(obj, do_unlink=True)


def calculate_cactus_point(u, v, num_ribs=12, twist_strength=0.4):
    """
    Calculates 3D surface coordinates for a globular twisted cactus base mesh.

    u: normalized longitude [0, 1]
    v: normalized latitude [0, 1] from bottom pole (0) to top pole (1)
    """
    # Map v to latitude angle phi in [-pi/2, pi/2]
    phi = -math.pi / 2.0 + v * math.pi

    # Base profile: rounded oblate spheroid / egg-like shape
    rad_base = math.cos(phi * 0.92)
    rad_base = max(0.0, rad_base)

    # Height scale (slightly tall globular / melon form)
    z = math.sin(phi) * 1.15

    # Top apical depression (growing point at top center)
    top_dip_region = math.exp(-((v - 1.0) ** 2) / 0.018)
    z -= top_dip_region * 0.22

    # Bottom slight indentation where stem attaches to soil
    bot_dip_region = math.exp(-(v**2) / 0.012)
    z += bot_dip_region * 0.08

    # Spiral twist angle along Z axis
    twist = twist_strength * (v - 0.5)

    # Angle around Z axis
    theta = u * 2.0 * math.pi + twist

    # Rib modulation profile
    rib_phase = num_ribs * theta

    # Wave function shaped to make broad rounded lobes and tight deep grooves
    cos_val = math.cos(rib_phase)
    norm_cos = (cos_val + 1.0) / 2.0
    lobed_profile = math.pow(norm_cos, 0.6) * 2.0 - 1.0

    # Rib amplitude modulation (fades out at top apical center and bottom root)
    rib_fade = math.sin(v * math.pi) ** 0.75
    rib_amplitude = 0.2 * rib_fade

    # Slight organic vertical undulation along rib ridges for natural variation
    ridge_nodules = 0.018 * math.sin(v * math.pi * 24.0) * lobed_profile * rib_fade

    # Combine radius
    r = rad_base * (1.0 + rib_amplitude * lobed_profile) + ridge_nodules

    # Compute final Cartesian coordinates
    x = r * math.cos(theta)
    y = r * math.sin(theta)

    return x, y, z


def generate_cactus_mesh():
    clear_scene()

    # Resolution settings
    num_ribs = 12
    segments_per_rib = 12
    u_res = num_ribs * segments_per_rib  # 144 longitudinal rings
    v_res = 72                           # 72 latitudinal rings

    bm = bmesh.new()

    # Create grid of vertices excluding poles
    grid_verts = []
    for j in range(1, v_res):
        v = j / float(v_res)
        row = []
        for i in range(u_res):
            u = i / float(u_res)
            x, y, z = calculate_cactus_point(u, v, num_ribs=num_ribs, twist_strength=0.45)
            vert = bm.verts.new((x, y, z))
            row.append(vert)
        grid_verts.append(row)

    # Create pole vertices
    x_bot, y_bot, z_bot = calculate_cactus_point(0.0, 0.0, num_ribs=num_ribs)
    south_pole = bm.verts.new((x_bot, y_bot, z_bot))

    x_top, y_top, z_top = calculate_cactus_point(0.0, 1.0, num_ribs=num_ribs)
    north_pole = bm.verts.new((x_top, y_top, z_top))

    # Connect middle quad rings
    for j in range(len(grid_verts) - 1):
        row_curr = grid_verts[j]
        row_next = grid_verts[j + 1]
        for i in range(u_res):
            i_next = (i + 1) % u_res
            v1 = row_curr[i]
            v2 = row_curr[i_next]
            v3 = row_next[i_next]
            v4 = row_next[i]
            bm.faces.new((v1, v2, v3, v4))

    # Connect bottom pole triangles
    row_first = grid_verts[0]
    for i in range(u_res):
        i_next = (i + 1) % u_res
        bm.faces.new((south_pole, row_first[i_next], row_first[i]))

    # Connect top pole triangles
    row_last = grid_verts[-1]
    for i in range(u_res):
        i_next = (i + 1) % u_res
        bm.faces.new((north_pole, row_last[i], row_last[i_next]))

    # Clean up and recalculate normals
    bm.verts.ensure_lookup_table()
    bm.faces.ensure_lookup_table()
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)

    # Set smooth shading
    for face in bm.faces:
        face.smooth = True

    # Build mesh and object
    mesh = bpy.data.meshes.new("GlobularCactus_Mesh")
    bm.to_mesh(mesh)
    bm.free()

    obj = bpy.data.objects.new("GlobularCactus", mesh)
    bpy.context.collection.objects.link(obj)

    # Add Subdivision Surface Modifier for pristine smooth organic geometry
    subsurf = obj.modifiers.new(name="Subdivision", type='SUBSURF')
    subsurf.render_levels = 2
    subsurf.levels = 2

    # Create plain white material
    mat = bpy.data.materials.new(name="PlainWhiteMaterial")
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    
    # Configure Principled BSDF
    bsdf = nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs['Base Color'].default_value = (0.92, 0.92, 0.92, 1.0)
        bsdf.inputs['Roughness'].default_value = 0.35

    obj.data.materials.append(mat)

    # Center object at origin
    obj.location = (0, 0, 0)


generate_cactus_mesh()
