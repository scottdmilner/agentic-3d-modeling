import bpy
import bmesh
import math
import random
from mathutils import Vector, Matrix


def clear_scene():
    """Remove default objects from the scene."""
    for obj in list(bpy.data.objects):
        bpy.data.objects.remove(obj, do_unlink=True)
    for mesh in list(bpy.data.meshes):
        bpy.data.meshes.remove(mesh, do_unlink=True)
    for mat in list(bpy.data.materials):
        bpy.data.materials.remove(mat, do_unlink=True)


def get_scale_template_data():
    """
    Generate local vertex positions and quad face indices for a single pinecone scale.
    The scale features a broad fan body, longitudinal cupping, an apophysis (shield),
    and a prominent umbo (central ridge/prickle).
    """
    # Slices along scale length (Y-axis): (y, width, z_top, z_bot, ridge_h, belly_d)
    slices = [
        (0.00, 0.035, 0.010, -0.010, 0.002, 0.002),  # Base attachment
        (0.12, 0.090, 0.012, -0.012, 0.004, 0.004),  # Stalk widening
        (0.26, 0.165, 0.018, -0.015, 0.008, 0.006),  # Body expanding
        (0.40, 0.220, 0.026, -0.020, 0.015, 0.008),  # Apophysis base (wide)
        (0.48, 0.150, 0.045, -0.028, 0.025, 0.012),  # Umbo crest peak
        (0.54, 0.020, 0.015, -0.010, 0.004, 0.002),  # Tip prickle
    ]

    x_factors = [-1.0, -0.5, 0.0, 0.5, 1.0]
    top_factors = [0.0, 0.6, 1.0, 0.6, 0.0]
    bot_factors = [0.0, 0.7, 1.0, 0.7, 0.0]

    verts = []
    grid = []

    for y, w, z_top, z_bot, ridge_h, belly_d in slices:
        # Upward spoon-like curvature along length
        z_cup = 0.05 * ((y / 0.54) ** 2.2)

        top_indices = []
        for c in range(5):
            vx = x_factors[c] * w
            vz = z_top + ridge_h * top_factors[c] + z_cup
            verts.append((vx, y, vz))
            top_indices.append(len(verts) - 1)

        bot_indices = []
        for c in range(5):
            vx = x_factors[c] * w
            vz = z_bot - belly_d * bot_factors[c] + z_cup
            verts.append((vx, y, vz))
            bot_indices.append(len(verts) - 1)

        grid.append({'top': top_indices, 'bot': bot_indices})

    faces = []
    num_slices = len(slices)

    for s in range(num_slices - 1):
        g1 = grid[s]
        g2 = grid[s + 1]

        # Top surface quads
        for c in range(4):
            faces.append([g1['top'][c], g2['top'][c], g2['top'][c+1], g1['top'][c+1]])

        # Bottom surface quads
        for c in range(4):
            faces.append([g1['bot'][c+1], g2['bot'][c+1], g2['bot'][c], g1['bot'][c]])

        # Left side quad
        faces.append([g1['bot'][0], g2['bot'][0], g2['top'][0], g1['top'][0]])

        # Right side quad
        faces.append([g1['top'][4], g2['top'][4], g2['bot'][4], g1['bot'][4]])

    # Base cap (y = 0)
    g0 = grid[0]
    for c in range(4):
        faces.append([g0['top'][c], g0['top'][c+1], g0['bot'][c+1], g0['bot'][c]])

    # Tip cap (y = max)
    g_last = grid[-1]
    for c in range(4):
        faces.append([g_last['top'][c+1], g_last['top'][c], g_last['bot'][c], g_last['bot'][c+1]])

    return verts, faces


def build_central_core(bm, height_start, height_end, num_rings=20, num_segments=14):
    """Generate the central internal stalk of the pinecone."""
    total_h = height_end - height_start
    rings = []

    for r in range(num_rings + 1):
        t = r / num_rings
        z = height_start + t * total_h
        profile_r = math.sin(math.pi * (t ** 0.65)) * (1.0 - 0.22 * t)
        radius = 0.14 * (0.4 + 0.6 * profile_r)

        ring_verts = []
        for s in range(num_segments):
            angle = (s / num_segments) * 2.0 * math.pi
            x = radius * math.cos(angle)
            y = radius * math.sin(angle)
            v = bm.verts.new((x, y, z))
            ring_verts.append(v)
        rings.append(ring_verts)

    # Quads between rings
    for r in range(num_rings):
        r1 = rings[r]
        r2 = rings[r + 1]
        for s in range(num_segments):
            s_next = (s + 1) % num_segments
            bm.faces.new([r1[s], r1[s_next], r2[s_next], r2[s]])


def build_stem(bm, z_bottom=-0.35, z_top=0.20, num_rings=8, num_segments=12):
    """Generate the woody stem at the base of the pinecone."""
    rings = []

    for r in range(num_rings + 1):
        t = r / num_rings
        z = z_bottom + t * (z_top - z_bottom)
        radius = 0.085 + 0.055 * (t ** 1.5)

        # Subtle curve in stem path
        curve_x = 0.03 * ((1.0 - t) ** 2)
        curve_y = 0.015 * ((1.0 - t) ** 2)

        ring_verts = []
        for s in range(num_segments):
            angle = (s / num_segments) * 2.0 * math.pi
            x = curve_x + radius * math.cos(angle)
            y = curve_y + radius * math.sin(angle)
            v = bm.verts.new((x, y, z))
            ring_verts.append(v)
        rings.append(ring_verts)

    for r in range(num_rings):
        r1 = rings[r]
        r2 = rings[r + 1]
        for s in range(num_segments):
            s_next = (s + 1) % num_segments
            bm.faces.new([r1[s], r1[s_next], r2[s_next], r2[s]])

    # Bottom cut cap
    bm.faces.new(list(reversed(rings[0])))


def build_pinecone_bmesh():
    """Assemble the complete pinecone geometry using phyllotaxis spiral distribution."""
    bm_main = bmesh.new()
    random.seed(42)

    scale_verts_local, scale_faces_indices = get_scale_template_data()

    N = 155  # Total number of scales for dense, high-detail coverage
    golden_angle = 137.50776405003785 * (math.pi / 180.0)

    height_start = 0.15
    height_end = 2.65
    total_height = height_end - height_start

    for i in range(N):
        t = i / (N - 1)

        # Height along Z axis
        z = height_start + t * total_height

        # Ovoid profile radius curve
        profile_r = math.sin(math.pi * (t ** 0.65)) * (1.0 - 0.22 * t)
        r_core = 0.14 * (0.4 + 0.6 * profile_r)

        # Angle with slight natural noise
        angle = i * golden_angle + random.uniform(-0.02, 0.02)

        # Scale attachment coordinate on central core surface
        px = r_core * math.cos(angle)
        py = r_core * math.sin(angle)
        pz = z

        # Scale sizing based on profile position
        size_factor = 0.32 + 0.84 * profile_r
        size_factor *= random.uniform(0.95, 1.05)

        sx = size_factor * random.uniform(0.96, 1.04)
        sy = size_factor * random.uniform(0.96, 1.04)
        sz = size_factor * random.uniform(0.93, 1.07)

        # Scale opening angle (flaring outward/upward)
        tilt_deg = 8.0 + 74.0 * (t ** 0.75)
        tilt_rad = math.radians(tilt_deg) + random.uniform(-0.035, 0.035)
        twist_rad = random.uniform(-0.04, 0.04)

        # Transform matrices
        m_scale = Matrix.Diagonal((sx, sy, sz, 1.0))
        m_rot_x = Matrix.Rotation(tilt_rad, 4, 'X')
        m_rot_y = Matrix.Rotation(twist_rad, 4, 'Y')
        m_rot_z = Matrix.Rotation(angle - math.pi / 2.0, 4, 'Z')
        m_trans = Matrix.Translation(Vector((px, py, pz)))

        M = m_trans @ m_rot_z @ m_rot_x @ m_rot_y @ m_scale

        # Create scale vertices
        new_verts = []
        for v_co in scale_verts_local:
            world_co = M @ Vector(v_co)
            new_verts.append(bm_main.verts.new(world_co))

        # Create scale faces
        for f_indices in scale_faces_indices:
            try:
                bm_main.faces.new([new_verts[idx] for idx in f_indices])
            except ValueError:
                pass

    # Add core axis and stem
    build_central_core(bm_main, height_start, height_end)
    build_stem(bm_main, z_bottom=-0.35, z_top=0.20)

    # Center pinecone at origin
    center_z_offset = -1.15
    bmesh.ops.translate(bm_main, vec=(0.0, 0.0, center_z_offset), verts=bm_main.verts)

    bmesh.ops.recalc_face_normals(bm_main, faces=bm_main.faces)
    return bm_main


def create_pinecone_material():
    """Create a dark brown procedural wood material with realistic texture and bump details."""
    mat = bpy.data.materials.new(name="Pinecone_Wood")
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    links = mat.node_tree.links

    nodes.clear()

    # Output node
    node_output = nodes.new(type='ShaderNodeOutputMaterial')
    node_output.location = (500, 0)

    # Principled BSDF
    node_bsdf = nodes.new(type='ShaderNodeBsdfPrincipled')
    node_bsdf.location = (200, 0)
    node_bsdf.inputs['Roughness'].default_value = 0.72

    # Texture Coordinates
    node_tex_coord = nodes.new(type='ShaderNodeTexCoord')
    node_tex_coord.location = (-750, 0)

    # Primary Noise Texture for wood tone variation
    node_noise = nodes.new(type='ShaderNodeTexNoise')
    node_noise.location = (-550, 100)
    node_noise.inputs['Scale'].default_value = 28.0
    node_noise.inputs['Detail'].default_value = 5.0
    node_noise.inputs['Roughness'].default_value = 0.65

    # ColorRamp for rich dark brown wood palette
    node_ramp = nodes.new(type='ShaderNodeValToRGB')
    node_ramp.location = (-300, 150)
    node_ramp.color_ramp.elements[0].position = 0.15
    node_ramp.color_ramp.elements[0].color = (0.065, 0.032, 0.012, 1.0)  # Very dark brown core
    node_ramp.color_ramp.elements[1].position = 0.85
    node_ramp.color_ramp.elements[1].color = (0.190, 0.105, 0.042, 1.0)  # Warm amber-brown highlight

    # Bump node for detailed surface texture
    node_bump = nodes.new(type='ShaderNodeBump')
    node_bump.location = (-300, -120)
    node_bump.inputs['Strength'].default_value = 0.22
    node_bump.inputs['Distance'].default_value = 0.012

    # Link nodes
    links.new(node_tex_coord.outputs['Object'], node_noise.inputs['Vector'])
    links.new(node_noise.outputs['Factor'], node_ramp.inputs['Fac'])
    links.new(node_noise.outputs['Factor'], node_bump.inputs['Height'])
    links.new(node_ramp.outputs['Color'], node_bsdf.inputs['Base Color'])
    links.new(node_bump.outputs['Normal'], node_bsdf.inputs['Normal'])
    links.new(node_bsdf.outputs['BSDF'], node_output.inputs['Surface'])

    return mat


def generate_pinecone():
    clear_scene()

    # Generate BMesh geometry
    bm = build_pinecone_bmesh()

    # Create mesh and object
    mesh = bpy.data.meshes.new("Pinecone_Mesh")
    bm.to_mesh(mesh)
    bm.free()

    # Set smooth shading on all faces
    for poly in mesh.polygons:
        poly.use_smooth = True

    pinecone_obj = bpy.data.objects.new("Pinecone", mesh)
    bpy.context.collection.objects.link(pinecone_obj)

    # Add Subdivision Surface Modifier for organic curvature
    subsurf = pinecone_obj.modifiers.new(name="Subsurf", type='SUBSURF')
    subsurf.levels = 2
    subsurf.render_levels = 2

    # Assign dark brown procedural material
    mat = create_pinecone_material()
    pinecone_obj.data.materials.append(mat)

    # Select and make active
    pinecone_obj.select_set(True)
    bpy.context.view_layer.objects.active = pinecone_obj


generate_pinecone()
