import bpy
import bmesh
import math
import random
from mathutils import Vector, Matrix


def clear_scene():
    """Remove all objects, meshes, and materials from the current scene."""
    for obj in list(bpy.data.objects):
        bpy.data.objects.remove(obj, do_unlink=True)
    for mesh in list(bpy.data.meshes):
        bpy.data.meshes.remove(mesh, do_unlink=True)
    for mat in list(bpy.data.materials):
        bpy.data.materials.remove(mat, do_unlink=True)


def get_scale_template_data():
    """
    Generate local vertex positions and quad face indices for a realistic pinecone scale.
    Creates a 3D volumetric structure featuring:
      - Narrow attachment stalk
      - Concave cupped scale body
      - Thick, diamond-shaped apophysis shield at outer edge
      - Raised pyramidal umbo (central prickle/boss)
    """
    # Slices along scale length (Y-axis):
    # (y_pos, x_half_width, z_top_mid, z_top_side, z_bot_mid, z_bot_side)
    slices_data = [
        (0.000, 0.018,  0.008,  0.006, -0.008, -0.006),  # Base attachment
        (0.070, 0.045,  0.010,  0.012, -0.010, -0.008),  # Stalk expansion
        (0.160, 0.090,  0.014,  0.028, -0.012,  0.006),  # Body widening (cupped upper surface)
        (0.260, 0.115,  0.032,  0.022, -0.025,  0.002),  # Apophysis base (thickening)
        (0.340, 0.130,  0.052,  0.012, -0.038,  0.012),  # Apophysis crest (diamond profile shield)
        (0.400, 0.065,  0.058,  0.022, -0.018,  0.022),  # Umbo peak (prominent central prickle)
        (0.440, 0.012,  0.024,  0.020,  0.014,  0.020),  # Scale apex tip
    ]

    verts = []
    grid = []  # List of 6-vertex loop indices for each slice

    for y, x_w, z_tm, z_ts, z_bm, z_bs in slices_data:
        # 6-vertex loop forming volumetric hexagonal cross-section:
        # 0: Top Center, 1: Top Right, 2: Bot Right, 3: Bot Center, 4: Bot Left, 5: Top Left
        slice_verts = [
            ( 0.0,  y, z_tm),
            ( x_w,  y, z_ts),
            ( x_w,  y, z_bs),
            ( 0.0,  y, z_bm),
            (-x_w,  y, z_bs),
            (-x_w,  y, z_ts),
        ]
        loop_indices = []
        for v_co in slice_verts:
            verts.append(v_co)
            loop_indices.append(len(verts) - 1)
        grid.append(loop_indices)

    faces = []
    num_slices = len(slices_data)

    # Quad faces connecting adjacent slices
    for s in range(num_slices - 1):
        l1 = grid[s]
        l2 = grid[s + 1]
        for v in range(6):
            v_next = (v + 1) % 6
            faces.append([l1[v], l1[v_next], l2[v_next], l2[v]])

    # Base cap (y = 0)
    l0 = grid[0]
    faces.append([l0[5], l0[4], l0[3], l0[2], l0[1], l0[0]])

    # Tip cap (y = max)
    l_last = grid[-1]
    faces.append([l_last[0], l_last[1], l_last[2], l_last[3], l_last[4], l_last[5]])

    return verts, faces


def build_central_core(bm, height_start, height_end, num_rings=16, num_segments=12):
    """Generate internal core axis to seal the cone interior."""
    total_h = height_end - height_start
    rings = []

    for r in range(num_rings + 1):
        t = r / num_rings
        z = height_start + t * total_h
        profile_r = math.sin(math.pi * (t ** 0.52))
        radius = 0.12 * profile_r * (1.0 - 0.7 * t)

        ring_verts = []
        for s in range(num_segments):
            angle = (s / num_segments) * 2.0 * math.pi
            x = radius * math.cos(angle)
            y = radius * math.sin(angle)
            v = bm.verts.new((x, y, z))
            ring_verts.append(v)
        rings.append(ring_verts)

    for r in range(num_rings):
        r1 = rings[r]
        r2 = rings[r + 1]
        for s in range(num_segments):
            s_next = (s + 1) % num_segments
            bm.faces.new([r1[s], r1[s_next], r2[s_next], r2[s]])

    # Seal top and bottom of core
    bm.faces.new(rings[0])
    bm.faces.new(list(reversed(rings[-1])))


def build_stem(bm, z_bottom=-0.30, z_top=0.15, num_rings=8, num_segments=12):
    """Generate woody stem at the pinecone base."""
    rings = []

    for r in range(num_rings + 1):
        t = r / num_rings
        z = z_bottom + t * (z_top - z_bottom)
        radius = 0.080 + 0.045 * (t ** 1.3)

        # Subtle organic curve in stem
        curve_x = 0.025 * ((1.0 - t) ** 2)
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

    bm.faces.new(list(reversed(rings[0])))


def build_pinecone_bmesh():
    """Assemble pinecone geometry using phyllotaxis spiral distribution."""
    bm_main = bmesh.new()
    random.seed(42)

    scale_verts_local, scale_faces_indices = get_scale_template_data()

    N = 190  # Dense distribution extending all the way to apex
    golden_angle = 137.50776405 * (math.pi / 180.0)

    height_start = 0.08
    height_end = 1.75

    for i in range(N):
        t = i / (N - 1)

        # Non-linear height distribution along Z
        z = height_start + (height_end - height_start) * (t ** 0.88)

        # Ovoid profile curve (peaking in lower-middle section)
        profile_r = math.sin(math.pi * (t ** 0.52))
        r_core = 0.15 * profile_r * (1.0 - 0.75 * (t ** 2))

        # Spiral placement angle with subtle natural variation
        angle = i * golden_angle + random.uniform(-0.015, 0.015)

        # Attachment coordinates on inner core boundary
        px = r_core * math.cos(angle)
        py = r_core * math.sin(angle)
        pz = z

        # Scale size factor (tapering cleanly toward top apex)
        size_factor = (0.50 + 0.65 * profile_r) * (1.0 - 0.45 * (t ** 1.8))
        size_factor *= random.uniform(0.96, 1.04)

        sx = size_factor * random.uniform(0.97, 1.03)
        sy = size_factor * random.uniform(0.97, 1.03)
        sz = size_factor * random.uniform(0.95, 1.05)

        # Flaring tilt angle (starts slightly downward at base, opens mid, curls inward at apex)
        tilt_deg = -8.0 + 90.0 * (t ** 0.65)
        tilt_rad = math.radians(tilt_deg) + random.uniform(-0.025, 0.025)
        twist_rad = random.uniform(-0.03, 0.03)

        # Matrix transformation pipeline
        m_scale = Matrix.Diagonal((sx, sy, sz, 1.0))
        m_rot_x = Matrix.Rotation(tilt_rad, 4, 'X')
        m_rot_y = Matrix.Rotation(twist_rad, 4, 'Y')
        m_rot_z = Matrix.Rotation(angle - math.pi / 2.0, 4, 'Z')
        m_trans = Matrix.Translation(Vector((px, py, pz)))

        M = m_trans @ m_rot_z @ m_rot_x @ m_rot_y @ m_scale

        # Instantiate scale vertices
        new_verts = []
        for v_co in scale_verts_local:
            world_co = M @ Vector(v_co)
            new_verts.append(bm_main.verts.new(world_co))

        # Instantiate scale faces
        for f_indices in scale_faces_indices:
            try:
                bm_main.faces.new([new_verts[idx] for idx in f_indices])
            except ValueError:
                pass

    # Build interior core (terminating before apex) and base stem
    build_central_core(bm_main, height_start, height_end - 0.20)
    build_stem(bm_main, z_bottom=-0.30, z_top=0.15)

    # Recalculate face normals
    bmesh.ops.recalc_face_normals(bm_main, faces=bm_main.faces)

    # Center pinecone at origin
    center_z_offset = -0.75
    bmesh.ops.translate(bm_main, vec=(0.0, 0.0, center_z_offset), verts=bm_main.verts)

    return bm_main


def generate_pinecone():
    clear_scene()

    # Build procedural BMesh
    bm = build_pinecone_bmesh()

    # Convert to Blender mesh
    mesh = bpy.data.meshes.new("Pinecone_Mesh")
    bm.to_mesh(mesh)
    bm.free()

    # Enable smooth shading for organic curvature
    for poly in mesh.polygons:
        poly.use_smooth = True

    pinecone_obj = bpy.data.objects.new("Pinecone", mesh)
    bpy.context.collection.objects.link(pinecone_obj)

    # Apply Subdivision Surface modifier for clean, organic woody scales
    subsurf = pinecone_obj.modifiers.new(name="Subsurf", type='SUBSURF')
    subsurf.levels = 2
    subsurf.render_levels = 2

    # Select and make active
    pinecone_obj.select_set(True)
    bpy.context.view_layer.objects.active = pinecone_obj


generate_pinecone()
