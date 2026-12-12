import bpy
import bmesh
import math
import random
from mathutils import Vector, Matrix


def clear_scene():
    """Remove all existing objects, meshes, and materials."""
    for obj in list(bpy.data.objects):
        bpy.data.objects.remove(obj, do_unlink=True)
    for mesh in list(bpy.data.meshes):
        bpy.data.meshes.remove(mesh, do_unlink=True)
    for mat in list(bpy.data.materials):
        bpy.data.materials.remove(mat, do_unlink=True)


def create_pinecone_scale_bmesh():
    """
    Generate a realistic, thick woody pinecone scale with a narrow stalk,
    expanding fan body, thick diamond apophysis, and raised central umbo peak.
    """
    bm = bmesh.new()

    # Scale cross-sections along length (Y-axis: 0.0 stem base to 0.55 tip)
    # Format: (y, width, top_height, bot_height, ridge_z)
    sections = [
        (0.00, 0.04, 0.015, -0.015, 0.000),   # Narrow stalk
        (0.12, 0.11, 0.022, -0.018, 0.004),   # Stem transition
        (0.28, 0.20, 0.035, -0.025, 0.012),   # Expanding body
        (0.42, 0.24, 0.055, -0.035, 0.025),   # Apophysis base (widest/thickest)
        (0.50, 0.14, 0.045, -0.025, 0.035),   # Umbo ridge peak
        (0.55, 0.02, 0.010, -0.005, 0.010),   # Scale tip / prickle
    ]

    rings = []
    for y, w, top_h, bot_h, ridge in sections:
        hw = w * 0.5
        # 6-vertex cross section defining woody diamond cross-profile
        v_top_mid = (0.0, y, top_h + ridge)
        v_top_r   = (hw, y, top_h * 0.4)
        v_bot_r   = (hw * 0.85, y, bot_h * 0.6)
        v_bot_mid = (0.0, y, bot_h - ridge * 0.4)
        v_bot_l   = (-hw * 0.85, y, bot_h * 0.6)
        v_top_l   = (-hw, y, top_h * 0.4)

        ring_coords = [v_top_mid, v_top_r, v_bot_r, v_bot_mid, v_bot_l, v_top_l]
        ring_verts = [bm.verts.new(pt) for pt in ring_coords]
        rings.append(ring_verts)

    # Loft quads between section rings
    for i in range(len(rings) - 1):
        r1 = rings[i]
        r2 = rings[i + 1]
        for j in range(6):
            jn = (j + 1) % 6
            bm.faces.new([r1[j], r2[j], r2[jn], r1[jn]])

    # Cap base and tip
    bm.faces.new(list(reversed(rings[0])))
    bm.faces.new(rings[-1])

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return bm


def build_central_core(bm_main, z_min, z_max, num_rings=24, num_segments=12):
    """Generate central woody stem core so interior is solid."""
    total_h = z_max - z_min
    rings = []

    for r in range(num_rings + 1):
        t = r / num_rings
        z = z_min + t * total_h
        # Profile follows pinecone ovoid contour
        profile_r = math.sin(math.pi * t)
        radius = 0.08 + 0.18 * profile_r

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

    # Bottom cap / stem base
    stem_bottom_z = z_min - 0.15
    stem_ring = []
    for s in range(num_segments):
        angle = (s / num_segments) * 2.0 * math.pi
        x = 0.06 * math.cos(angle)
        y = 0.06 * math.sin(angle)
        v = bm_main.verts.new((x, y, stem_bottom_z))
        stem_ring.append(v)

    r0 = rings[0]
    for s in range(num_segments):
        sn = (s + 1) % num_segments
        bm_main.faces.new([stem_ring[s], stem_ring[sn], r0[sn], r0[s]])
    bm_main.faces.new(list(reversed(stem_ring)))

    # Top apex cap
    bm_main.faces.new(rings[-1])


def build_pinecone():
    """Assemble complete realistic ovoid pinecone with phyllotaxis spiral scales."""
    bm_main = bmesh.new()
    random.seed(42)

    bm_scale = create_pinecone_scale_bmesh()

    N = 210  # Density of scales for tight realistic coverage
    golden_angle = math.radians(137.507764)

    z_min = 0.0
    z_max = 2.0

    for i in range(N):
        t = i / (N - 1)  # Normalized height 0.0 (bottom) to 1.0 (top apex)

        # Height along axis with slight gathering at ends
        z = z_min + (t ** 0.95) * (z_max - z_min)

        # Classic tapered ovoid envelope (broad lower mid, sharp tapered top apex)
        envelope = math.sin(math.pi * (t ** 0.65)) * (1.0 - 0.35 * t)
        r_core = 0.10 + 0.38 * envelope

        angle = i * golden_angle + random.uniform(-0.01, 0.01)

        px = r_core * math.cos(angle)
        py = r_core * math.sin(angle)
        pz = z

        # Scale size modulation: largest in lower middle, small at bottom/apex
        size_factor = 0.35 + 1.10 * envelope
        # At very top apex, scales shrink quickly to close the pinecone
        if t > 0.88:
            size_factor *= (1.0 - (t - 0.88) / 0.12 * 0.7)

        sx = size_factor * random.uniform(0.97, 1.03)
        sy = size_factor * random.uniform(0.96, 1.04)
        sz = size_factor * random.uniform(0.95, 1.05)

        # Flaring angle: tight pointing down at base, opening wide mid, pointing steeply UP at apex
        if t < 0.12:
            tilt_deg = 20.0 + 35.0 * (t / 0.12)
        elif t < 0.82:
            tilt_deg = 55.0 + 15.0 * ((t - 0.12) / 0.70)
        else:
            # Curve upwards to close the apex tip neatly
            tilt_deg = 70.0 - 55.0 * ((t - 0.82) / 0.18)

        tilt_rad = math.radians(tilt_deg) + random.uniform(-0.02, 0.02)

        # Transformation matrix for scale placement
        m_scale = Matrix.Diagonal((sx, sy, sz, 1.0))
        m_rot_x = Matrix.Rotation(tilt_rad, 4, 'X')
        m_rot_z = Matrix.Rotation(angle - math.pi / 2.0, 4, 'Z')
        m_trans = Matrix.Translation(Vector((px, py, pz)))

        M = m_trans @ m_rot_z @ m_rot_x @ m_scale

        # Copy scale vertices & faces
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

    # Generate internal woody stem core
    build_central_core(bm_main, z_min, z_max)

    # Center pinecone geometry at origin
    bmesh.ops.translate(bm_main, vec=(0.0, 0.0, -(z_max * 0.45)), verts=bm_main.verts)
    bmesh.ops.recalc_face_normals(bm_main, faces=bm_main.faces)

    return bm_main


def create_dark_woody_material():
    """Create realistic dark brown pinecone wood shader with radial depth darkening."""
    mat = bpy.data.materials.new(name="Dark_Woody_Pinecone")
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    links = mat.node_tree.links
    nodes.clear()

    node_out = nodes.new('ShaderNodeOutputMaterial')
    node_bsdf = nodes.new('ShaderNodeBsdfPrincipled')
    node_bsdf.location = (400, 0)
    node_bsdf.inputs['Roughness'].default_value = 0.60

    # Texture Coordinates
    node_tex_coord = nodes.new('ShaderNodeTexCoord')
    
    # Separate XYZ to darken inner core geometry
    node_sep = nodes.new('ShaderNodeSeparateXYZ')
    links.new(node_tex_coord.outputs['Object'], node_sep.inputs['Vector'])

    # Radial distance from Z axis = sqrt(X^2 + Y^2)
    node_math_x2 = nodes.new('ShaderNodeMath')
    node_math_x2.operation = 'POWER'
    node_math_x2.inputs[1].default_value = 2.0
    links.new(node_sep.outputs['X'], node_math_x2.inputs[0])

    node_math_y2 = nodes.new('ShaderNodeMath')
    node_math_y2.operation = 'POWER'
    node_math_y2.inputs[1].default_value = 2.0
    links.new(node_sep.outputs['Y'], node_math_y2.inputs[0])

    node_add = nodes.new('ShaderNodeMath')
    node_add.operation = 'ADD'
    links.new(node_math_x2.outputs['Value'], node_add.inputs[0])
    links.new(node_math_y2.outputs['Value'], node_add.inputs[1])

    node_dist = nodes.new('ShaderNodeMath')
    node_dist.operation = 'SQRT'
    links.new(node_add.outputs['Value'], node_dist.inputs[0])

    # Mapping for procedural noise
    node_mapping = nodes.new('ShaderNodeMapping')
    node_mapping.inputs['Scale'].default_value = (2.0, 2.0, 4.0)
    links.new(node_tex_coord.outputs['Object'], node_mapping.inputs['Vector'])

    # Wood grain noise texture
    node_noise_main = nodes.new('ShaderNodeTexNoise')
    node_noise_main.inputs['Scale'].default_value = 25.0
    node_noise_main.inputs['Detail'].default_value = 6.0
    node_noise_main.inputs['Roughness'].default_value = 0.65
    links.new(node_mapping.outputs['Vector'], node_noise_main.inputs['Vector'])

    # Mix noise factor with radial distance for rich realistic color depth
    node_mix_fac = nodes.new('ShaderNodeMath')
    node_mix_fac.operation = 'MULTIPLY'
    node_mix_fac.inputs[1].default_value = 1.4
    links.new(node_noise_main.outputs['Factor'], node_mix_fac.inputs[0])

    node_depth_mix = nodes.new('ShaderNodeMath')
    node_depth_mix.operation = 'MULTIPLY'
    links.new(node_mix_fac.outputs['Value'], node_depth_mix.inputs[0])
    links.new(node_dist.outputs['Value'], node_depth_mix.inputs[1])

    # Dark brown color palette ramp
    node_ramp = nodes.new('ShaderNodeValToRGB')
    node_ramp.location = (100, 150)
    ramp = node_ramp.color_ramp
    
    # Deep dark chocolate / espresso core to rich warm dark brown apophysis edges
    ramp.elements[0].position = 0.05
    ramp.elements[0].color = (0.012, 0.005, 0.002, 1.0)  # Near black brown inner crevices
    
    ramp.elements.new(0.35)
    ramp.elements[1].position = 0.35
    ramp.elements[1].color = (0.038, 0.018, 0.008, 1.0)  # Deep dark chocolate brown
    
    ramp.elements[2].position = 0.75
    ramp.elements[2].color = (0.090, 0.042, 0.016, 1.0)  # Rich warm dark wood
    
    ramp.elements.new(0.95)
    ramp.elements[3].position = 0.95
    ramp.elements[3].color = (0.150, 0.075, 0.028, 1.0)  # Subtle golden/amber tip highlight

    links.new(node_depth_mix.outputs['Value'], node_ramp.inputs['Fac'])
    links.new(node_ramp.outputs['Color'], node_bsdf.inputs['Base Color'])

    # Fine bump map for organic wood fiber surface
    node_noise_bump = nodes.new('ShaderNodeTexNoise')
    node_noise_bump.inputs['Scale'].default_value = 80.0
    node_noise_bump.inputs['Detail'].default_value = 4.0
    links.new(node_mapping.outputs['Vector'], node_noise_bump.inputs['Vector'])

    node_bump = nodes.new('ShaderNodeBump')
    node_bump.location = (100, -150)
    node_bump.inputs['Strength'].default_value = 0.30
    node_bump.inputs['Distance'].default_value = 0.01
    links.new(node_noise_bump.outputs['Factor'], node_bump.inputs['Height'])
    links.new(node_bump.outputs['Normal'], node_bsdf.inputs['Normal'])

    links.new(node_bsdf.outputs['BSDF'], node_out.inputs['Surface'])
    return mat


def generate_pinecone_model():
    clear_scene()

    # Generate complete pinecone geometry
    bm = build_pinecone()

    mesh = bpy.data.meshes.new("Pinecone_Mesh")
    bm.to_mesh(mesh)
    bm.free()

    # Smooth shading
    for poly in mesh.polygons:
        poly.use_smooth = True

    obj = bpy.data.objects.new("Pinecone", mesh)
    bpy.context.collection.objects.link(obj)

    # Organic curvature subdivision modifier
    subsurf = obj.modifiers.new(name="Subsurf", type='SUBSURF')
    subsurf.levels = 1
    subsurf.render_levels = 2

    # Material setup
    mat = create_dark_woody_material()
    obj.data.materials.append(mat)

    # Set active selection
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj


generate_pinecone_model()