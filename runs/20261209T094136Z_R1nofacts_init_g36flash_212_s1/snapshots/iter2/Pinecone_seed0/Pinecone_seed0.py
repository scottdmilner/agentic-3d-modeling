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
    and a blunted umbo tip.
    """
    # Slices along scale length (Y-axis): (y, width, z_top, z_bot, ridge_h, belly_d)
    slices = [
        (0.00, 0.035, 0.010, -0.010, 0.002, 0.002),  # Base attachment
        (0.10, 0.100, 0.012, -0.012, 0.004, 0.004),  # Stalk widening
        (0.22, 0.190, 0.018, -0.015, 0.008, 0.006),  # Body expanding (wider middle)
        (0.34, 0.240, 0.026, -0.020, 0.015, 0.008),  # Apophysis base (wide fan)
        (0.42, 0.170, 0.038, -0.025, 0.020, 0.010),  # Umbo crest peak
        (0.46, 0.050, 0.016, -0.010, 0.005, 0.003),  # Blunted apex tip
    ]

    x_factors = [-1.0, -0.5, 0.0, 0.5, 1.0]
    top_factors = [0.0, 0.6, 1.0, 0.6, 0.0]
    bot_factors = [0.0, 0.7, 1.0, 0.7, 0.0]

    verts = []
    grid = []

    for y, w, z_top, z_bot, ridge_h, belly_d in slices:
        # Upward spoon-like curvature along length
        z_cup = 0.04 * ((y / 0.46) ** 2.0)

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


def build_central_core(bm, height_start, height_end, num_rings=24, num_segments=14):
    """Generate the central internal stalk following the ovoid profile, closed with a top dome tip."""
    total_h = height_end - height_start
    rings = []

    for r in range(num_rings + 1):
        t = r / num_rings
        z = height_start + t * total_h

        # Ovoid profile radius
        profile_r = math.sin(math.pi * (t ** 0.65)) * (1.0 - 0.25 * t)

        if r == num_rings:
            # Seal top apex with a vertex dome cap
            v_top = bm.verts.new((0.0, 0.0, z))
            if rings:
                prev_ring = rings[-1]
                for s in range(num_segments):
                    s_next = (s + 1) % num_segments
                    bm.faces.new([prev_ring[s], prev_ring[s_next], v_top])
            break

        radius = 0.035 + 0.125 * profile_r

        ring_verts = []
        for s in range(num_segments):
            angle = (s / num_segments) * 2.0 * math.pi
            x = radius * math.cos(angle)
            y = radius * math.sin(angle)
            v = bm.verts.new((x, y, z))
            ring_verts.append(v)
        rings.append(ring_verts)

    # Quads between core rings
    for r in range(len(rings) - 1):
        r1 = rings[r]
        r2 = rings[r + 1]
        for s in range(num_segments):
            s_next = (s + 1) % num_segments
            bm.faces.new([r1[s], r1[s_next], r2[s_next], r2[s]])

    # Bottom cap
    if rings:
        bm.faces.new(list(reversed(rings[0])))


def build_stem(bm, z_bottom=-0.25, z_top=0.12, num_rings=8, num_segments=12):
    """Generate the woody stem at the base of the pinecone."""
    rings = []

    for r in range(num_rings + 1):
        t = r / num_rings
        z = z_bottom + t * (z_top - z_bottom)
        radius = 0.070 + 0.045 * (t ** 1.5)

        # Subtle curve in stem path
        curve_x = 0.025 * ((1.0 - t) ** 2)
        curve_y = 0.012 * ((1.0 - t) ** 2)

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
    """
    Assemble the pinecone geometry using a Fibonacci spiral distribution over a distinct
    ovoid (teardrop/egg) shape, tapering smoothly to a closed apical tip at the top.
    """
    bm_main = bmesh.new()
    random.seed(42)

    scale_verts_local, scale_faces_indices = get_scale_template_data()

    N = 180  # Dense scale placement
    golden_angle = 137.50776405003785 * (math.pi / 180.0)

    height_start = 0.10
    height_end = 1.70
    total_height = height_end - height_start

    for i in range(N):
        t = i / (N - 1)

        # Height along Z axis
        z = height_start + t * total_height

        # Ovoid profile curve: starts narrow at base, expands in lower-middle, tapers gracefully to apex tip
        profile_r = math.sin(math.pi * (t ** 0.65)) * (1.0 - 0.25 * t)
        r_core = 0.035 + 0.125 * profile_r

        # Phyllotaxis angle with subtle natural variation
        angle = i * golden_angle + random.uniform(-0.02, 0.02)

        # Scale attachment coordinate on central core surface
        px = r_core * math.cos(angle)
        py = r_core * math.sin(angle)
        pz = z

        # Scale sizing based on profile position: main body scales are large, top scales shrink to tiny buds
        size_factor = 0.12 + 0.90 * profile_r
        size_factor *= random.uniform(0.95, 1.05)

        sx = size_factor * random.uniform(0.96, 1.04)
        sy = size_factor * random.uniform(0.96, 1.04)
        sz = size_factor * random.uniform(0.93, 1.07)

        # Scale tilt angle: starts compact at base, flares outward in middle, and folds steeply inward at apex
        base_tilt = 28.0
        mid_tilt = 58.0
        top_tilt = 83.0
        tilt_deg = (1.0 - t) * (base_tilt + (mid_tilt - base_tilt) * math.sin(math.pi * (t ** 0.65))) + t * top_tilt
        tilt_rad = math.radians(tilt_deg) + random.uniform(-0.025, 0.025)
        twist_rad = random.uniform(-0.03, 0.03)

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

    # Add central axis core and bottom stem
    build_central_core(bm_main, height_start, height_end)
    build_stem(bm_main, z_bottom=-0.25, z_top=0.12)

    # Center pinecone at origin
    center_z_offset = -(height_start + height_end) / 2.0
    bmesh.ops.translate(bm_main, vec=(0.0, 0.0, center_z_offset), verts=bm_main.verts)

    bmesh.ops.recalc_face_normals(bm_main, faces=bm_main.faces)
    return bm_main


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

    # Add Subdivision Surface Modifier for smooth organic curvature
    subsurf = pinecone_obj.modifiers.new(name="Subsurf", type='SUBSURF')
    subsurf.levels = 2
    subsurf.render_levels = 2

    # Select and make active
    pinecone_obj.select_set(True)
    bpy.context.view_layer.objects.active = pinecone_obj


generate_pinecone()
