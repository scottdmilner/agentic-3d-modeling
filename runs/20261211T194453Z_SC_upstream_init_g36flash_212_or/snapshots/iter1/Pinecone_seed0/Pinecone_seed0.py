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


def create_scale_bmesh():
    """
    Generate a detailed pinecone scale featuring a narrow stalk, widening fan body,
    thick diamond-shaped apophysis, and raised central umbo peak.
    """
    bm = bmesh.new()

    # Define profile cross-sections along scale length (Y-axis)
    # Format: (y, width, thickness, ridge_height, cup_z)
    sections = [
        (0.00, 0.030, 0.015, 0.000, 0.000),  # Stalk base
        (0.10, 0.090, 0.025, 0.005, 0.008),  # Body expanding
        (0.24, 0.170, 0.035, 0.012, 0.022),  # Mid fan
        (0.36, 0.210, 0.050, 0.028, 0.035),  # Apophysis base (widest & thickest)
        (0.44, 0.130, 0.035, 0.038, 0.040),  # Umbo ridge peak
        (0.50, 0.015, 0.010, 0.005, 0.038),  # Scale tip / prickle
    ]

    rings = []
    for y, w, th, ridge, cup in sections:
        # 6-vertex ring for cross-section (top peak, top right, bot right, bot valley, bot left, top left)
        hw = w * 0.5
        hth = th * 0.5

        top_peak = (0.0, y, hth + ridge + cup)
        top_r = (hw, y, hth * 0.3 + cup)
        bot_r = (hw * 0.8, y, -hth * 0.5 + cup)
        bot_mid = (0.0, y, -hth - ridge * 0.3 + cup)
        bot_l = (-hw * 0.8, y, -hth * 0.5 + cup)
        top_l = (-hw, y, hth * 0.3 + cup)

        ring_coords = [top_peak, top_r, bot_r, bot_mid, bot_l, top_l]
        ring_verts = [bm.verts.new(pt) for pt in ring_coords]
        rings.append(ring_verts)

    # Loft quads between sections
    for i in range(len(rings) - 1):
        r1 = rings[i]
        r2 = rings[i + 1]
        for j in range(6):
            j_next = (j + 1) % 6
            bm.faces.new([r1[j], r2[j], r2[j_next], r1[j_next]])

    # Base cap
    bm.faces.new(list(reversed(rings[0])))
    # Tip cap
    bm.faces.new(rings[-1])

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return bm


def build_central_core(bm_main, z_min, z_max, num_rings=16, num_segments=10):
    """Generate internal stem core."""
    total_h = z_max - z_min
    rings = []

    for r in range(num_rings + 1):
        t = r / num_rings
        z = z_min + t * total_h
        profile_r = math.sin(math.pi * (t ** 0.5))
        radius = 0.10 + 0.12 * profile_r

        ring_verts = []
        for s in range(num_segments):
            angle = (s / num_segments) * 2.0 * math.pi
            x = radius * math.cos(angle)
            y = radius * math.sin(angle)
            v = bm_main.verts.new((x, y, z))
            ring_verts.append(v)
        rings.append(ring_verts)

    for r in range(num_rings):
        r1 = rings[r]
        r2 = rings[r + 1]
        for s in range(num_segments):
            sn = (s + 1) % num_segments
            bm_main.faces.new([r1[s], r1[sn], r2[sn], r2[s]])

    # Stem stub at bottom
    stem_bottom_z = z_min - 0.25
    stem_ring = []
    for s in range(num_segments):
        angle = (s / num_segments) * 2.0 * math.pi
        x = 0.08 * math.cos(angle)
        y = 0.08 * math.sin(angle)
        v = bm_main.verts.new((x, y, stem_bottom_z))
        stem_ring.append(v)

    r0 = rings[0]
    for s in range(num_segments):
        sn = (s + 1) % num_segments
        bm_main.faces.new([stem_ring[s], stem_ring[sn], r0[sn], r0[s]])
    bm_main.faces.new(list(reversed(stem_ring)))


def build_pinecone():
    """Assemble complete pinecone mesh with realistic ovoid proportions."""
    bm_main = bmesh.new()
    random.seed(101)

    # Base scale geometry mesh template
    bm_scale = create_scale_bmesh()

    N = 160  # Scale count
    golden_angle = math.radians(137.507764)

    z_min = 0.0
    z_max = 1.75

    for i in range(N):
        t = i / (N - 1)

        # Height position along central axis
        z = z_min + t * (z_max - z_min)

        # Classic broad ovoid profile (wider lower-middle)
        profile_r = math.sin(math.pi * (t ** 0.55)) * (1.0 - 0.18 * t)

        # Radial placement distance from core
        r_core = 0.12 + 0.24 * profile_r
        angle = i * golden_angle + random.uniform(-0.015, 0.015)

        px = r_core * math.cos(angle)
        py = r_core * math.sin(angle)
        pz = z

        # Scale size modulation
        size_factor = 0.45 + 1.15 * profile_r
        sx = size_factor * random.uniform(0.96, 1.04)
        sy = size_factor * random.uniform(0.95, 1.05)
        sz = size_factor * random.uniform(0.93, 1.07)

        # Flaring angle: tight at base, wide open in middle, upward at top
        if t < 0.15:
            tilt_deg = 15.0 + 40.0 * (t / 0.15)
        elif t < 0.85:
            tilt_deg = 55.0 + 20.0 * ((t - 0.15) / 0.70)
        else:
            tilt_deg = 75.0 - 45.0 * ((t - 0.85) / 0.15)

        tilt_rad = math.radians(tilt_deg) + random.uniform(-0.03, 0.03)

        # Transform scale into spiral position
        m_scale = Matrix.Diagonal((sx, sy, sz, 1.0))
        m_rot_x = Matrix.Rotation(tilt_rad, 4, 'X')
        m_rot_z = Matrix.Rotation(angle - math.pi / 2.0, 4, 'Z')
        m_trans = Matrix.Translation(Vector((px, py, pz)))

        M = m_trans @ m_rot_z @ m_rot_x @ m_scale

        # Duplicate scale vertices and faces into main bmesh
        v_map = {}
        for v in bm_scale.verts:
            world_co = M @ v.co
            v_map[v] = bm_main.verts.new(world_co)

        for f in bm_scale.faces:
            try:
                bm_main.faces.new([v_map[v] for v in f.verts])
            except ValueError:
                pass

    bm_scale.free()

    # Internal core & stem
    build_central_core(bm_main, z_min, z_max)

    # Center pinecone geometry at origin
    bmesh.ops.translate(bm_main, vec=(0.0, 0.0, -(z_max * 0.48)), verts=bm_main.verts)
    bmesh.ops.recalc_face_normals(bm_main, faces=bm_main.faces)

    return bm_main


def create_dark_woody_material():
    """Create rich dark brown wood material with detailed procedural texture and bump."""
    mat = bpy.data.materials.new(name="Pinecone_DarkWood")
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    links = mat.node_tree.links
    nodes.clear()

    node_out = nodes.new('ShaderNodeOutputMaterial')
    node_bsdf = nodes.new('ShaderNodeBsdfPrincipled')
    node_bsdf.location = (300, 0)
    node_bsdf.inputs['Roughness'].default_value = 0.65

    # Texture coordinates & mapping
    node_tex_coord = nodes.new('ShaderNodeTexCoord')
    node_mapping = nodes.new('ShaderNodeMapping')
    node_mapping.inputs['Scale'].default_value = (1.5, 1.5, 3.0)

    # Wood grain noise texture
    node_noise_main = nodes.new('ShaderNodeTexNoise')
    node_noise_main.inputs['Scale'].default_value = 18.0
    node_noise_main.inputs['Detail'].default_value = 8.0
    node_noise_main.inputs['Roughness'].default_value = 0.70

    # Fine surface noise for fibrous detail
    node_noise_fine = nodes.new('ShaderNodeTexNoise')
    node_noise_fine.inputs['Scale'].default_value = 65.0
    node_noise_fine.inputs['Detail'].default_value = 4.0

    # Dark brown color ramp palette
    node_ramp = nodes.new('ShaderNodeValToRGB')
    node_ramp.location = (-100, 150)

    # Color stops: Very dark espresso core to warm mahogany/amber tips
    ramp = node_ramp.color_ramp
    ramp.elements[0].position = 0.10
    ramp.elements[0].color = (0.025, 0.012, 0.005, 1.0)  # Deep dark brown
    ramp.elements.new(0.50)
    ramp.elements[1].position = 0.50
    ramp.elements[1].color = (0.075, 0.038, 0.016, 1.0)  # Medium warm wood
    ramp.elements[2].position = 0.88
    ramp.elements[2].color = (0.150, 0.082, 0.032, 1.0)  # Golden brown highlight

    # Bump map for woody surface ridges
    node_bump = nodes.new('ShaderNodeBump')
    node_bump.location = (-100, -150)
    node_bump.inputs['Strength'].default_value = 0.35
    node_bump.inputs['Distance'].default_value = 0.015

    # Link nodes
    links.new(node_tex_coord.outputs['Object'], node_mapping.inputs['Vector'])
    links.new(node_mapping.outputs['Vector'], node_noise_main.inputs['Vector'])
    links.new(node_mapping.outputs['Vector'], node_noise_fine.inputs['Vector'])

    links.new(node_noise_main.outputs['Factor'], node_ramp.inputs['Fac'])
    links.new(node_ramp.outputs['Color'], node_bsdf.inputs['Base Color'])

    links.new(node_noise_fine.outputs['Factor'], node_bump.inputs['Height'])
    links.new(node_bump.outputs['Normal'], node_bsdf.inputs['Normal'])

    links.new(node_bsdf.outputs['BSDF'], node_out.inputs['Surface'])
    return mat


def generate_pinecone_model():
    clear_scene()

    # Generate complete geometry
    bm = build_pinecone()

    mesh = bpy.data.meshes.new("Pinecone_Mesh")
    bm.to_mesh(mesh)
    bm.free()

    # Set smooth shading
    for poly in mesh.polygons:
        poly.use_smooth = True

    obj = bpy.data.objects.new("Pinecone", mesh)
    bpy.context.collection.objects.link(obj)

    # Subdivision modifier for natural organic curves
    subsurf = obj.modifiers.new(name="Subsurf", type='SUBSURF')
    subsurf.levels = 1
    subsurf.render_levels = 2

    # Material
    mat = create_dark_woody_material()
    obj.data.materials.append(mat)

    # Set active object
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj


generate_pinecone_model()