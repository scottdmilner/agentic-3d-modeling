import bpy
import bmesh
import math
import random
from mathutils import Vector, Matrix

# Clean existing scene safely
if bpy.context.object and bpy.context.object.mode != 'OBJECT':
    bpy.ops.object.mode_set(mode='OBJECT')

for obj in list(bpy.data.objects):
    bpy.data.objects.remove(obj, do_unlink=True)


def create_succulent_material():
    """Creates a soft pale pink shader with subtle translucency/subsurface properties."""
    mat = bpy.data.materials.new(name="SoftPalePinkSucculent")
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    nodes.clear()

    node_output = nodes.new(type='ShaderNodeOutputMaterial')
    node_output.location = (300, 0)

    node_bsdf = nodes.new(type='ShaderNodeBsdfPrincipled')
    node_bsdf.location = (0, 0)

    def set_input(name, val):
        if name in node_bsdf.inputs:
            node_bsdf.inputs[name].default_value = val

    set_input('Base Color', (0.94, 0.76, 0.82, 1.0))
    set_input('Roughness', 0.28)
    if 'Specular IOR Level' in node_bsdf.inputs:
        set_input('Specular IOR Level', 0.5)
    elif 'Specular' in node_bsdf.inputs:
        set_input('Specular', 0.5)
    set_input('Subsurface Weight', 0.38)
    set_input('Subsurface Radius', (1.0, 0.55, 0.55))
    set_input('Subsurface Color', (0.96, 0.70, 0.78, 1.0))

    mat.node_tree.links.new(node_bsdf.outputs['BSDF'], node_output.inputs['Surface'])
    return mat


def cap_ring_8(bm, ring_verts, center_pos, is_tip):
    """
    Caps an 8-vertex ring with 4 pure quad faces and 1 interior vertex.
    Avoids high-valence poles and triangle fans for clean quad topology.
    """
    v_center = bm.verts.new(center_pos)
    r = ring_verts

    if is_tip:
        bm.faces.new([v_center, r[2], r[1], r[0]])
        bm.faces.new([v_center, r[4], r[3], r[2]])
        bm.faces.new([v_center, r[6], r[5], r[4]])
        bm.faces.new([v_center, r[0], r[7], r[6]])
    else:
        bm.faces.new([r[0], r[1], r[2], v_center])
        bm.faces.new([r[2], r[3], r[4], v_center])
        bm.faces.new([r[4], r[5], r[6], v_center])
        bm.faces.new([r[6], r[7], r[0], v_center])


def add_leaf_to_bmesh(bm, transform_matrix):
    """
    Constructs a smooth, fleshy succulent leaf directly into the given bmesh
    transformed by transform_matrix. Fully capped with clean quad topology.
    """
    N = 8    # Circumferential ring resolution (8 verts for clean quad caps)
    NY = 12  # Longitudinal segments

    ring_verts = []

    for j in range(NY + 1):
        v = j / NY  # Normalized length position [0, 1]

        # Fleshy leaf width profile (narrow base, wide mid-section, tapered tip)
        w = (math.sin(math.pi * (v ** 0.65)) * 0.44 + 0.04) * (1.0 - 0.22 * v) + 0.012
        thick = 0.18 * (1.0 - 0.82 * (v ** 1.3)) + 0.02

        if j == NY:
            w *= 0.15
            thick *= 0.15

        # Upward scoop curve along length
        z_curve = 0.09 * math.sin(math.pi * (v ** 0.85)) - 0.03 * (v ** 2)

        row = []
        for i in range(N):
            angle = i * (2.0 * math.pi / N)
            cos_a = math.cos(angle)
            sin_a = math.sin(angle)

            x = cos_a * w

            # Upper surface with slight spoon concave; lower keel
            if sin_a >= 0:
                z = z_curve + thick * sin_a * (0.75 + 0.25 * (cos_a ** 2))
            else:
                z = z_curve + thick * sin_a * 1.1

            local_pos = Vector((x, v * 1.0, z))
            world_pos = transform_matrix @ local_pos
            row.append(bm.verts.new(world_pos))

        ring_verts.append(row)

    # Quad faces between rings
    for j in range(NY):
        r1 = ring_verts[j]
        r2 = ring_verts[j + 1]
        for i in range(N):
            i_next = (i + 1) % N
            bm.faces.new([r1[i], r1[i_next], r2[i_next], r2[i]])

    # Base quad cap
    v_base_pos = transform_matrix @ Vector((0.0, 0.0, -0.005))
    cap_ring_8(bm, ring_verts[0], v_base_pos, is_tip=False)

    # Tip quad cap
    v_tip_z = 0.09 * math.sin(math.pi * (1.0 ** 0.85)) - 0.03
    v_tip_pos = transform_matrix @ Vector((0.0, 1.0, v_tip_z))
    cap_ring_8(bm, ring_verts[NY], v_tip_pos, is_tip=True)


def add_filament_to_bmesh(bm, transform_matrix):
    """
    Constructs a slender central filament tendril with a bulbed tip directly into bmesh.
    Uses all-quad caps for clean topology.
    """
    N = 8
    NY = 8

    ring_verts = []

    for j in range(NY + 1):
        v = j / NY

        if v < 0.75:
            r = 0.008 * (1.0 - 0.2 * v) + 0.003
        else:
            r = 0.014 * math.sin((v - 0.75) / 0.25 * math.pi) + 0.004

        y = v * 0.16
        z_curve = 0.012 * math.sin(v * math.pi)

        row = []
        for i in range(N):
            angle = i * (2.0 * math.pi / N)
            x = r * math.cos(angle)
            z = z_curve + r * math.sin(angle)

            local_pos = Vector((x, y, z))
            world_pos = transform_matrix @ local_pos
            row.append(bm.verts.new(world_pos))

        ring_verts.append(row)

    for j in range(NY):
        r1 = ring_verts[j]
        r2 = ring_verts[j + 1]
        for i in range(N):
            i_next = (i + 1) % N
            bm.faces.new([r1[i], r1[i_next], r2[i_next], r2[i]])

    v_base_pos = transform_matrix @ Vector((0.0, 0.0, 0.0))
    cap_ring_8(bm, ring_verts[0], v_base_pos, is_tip=False)

    v_tip_pos = transform_matrix @ Vector((0.0, 0.16, 0.012))
    cap_ring_8(bm, ring_verts[NY], v_tip_pos, is_tip=True)


def generate_succulent():
    bm = bmesh.new()
    random.seed(101)

    GOLDEN_ANGLE = 2.39996323  # ~137.507 degrees
    TOTAL_LEAVES = 92

    # Concentric rosette layers of petals
    for k in range(TOTAL_LEAVES):
        t = k / (TOTAL_LEAVES - 1)  # 0.0 (innermost) to 1.0 (outermost)

        phi = k * GOLDEN_ANGLE + random.uniform(-0.02, 0.02)
        r = 0.005 + 0.58 * (t ** 0.75)
        z = 0.038 * (1.0 - t ** 0.85) - 0.09 * (t ** 1.4)

        tilt_deg = 78.0 - 64.0 * (t ** 0.65) + random.uniform(-1.2, 1.2)
        tilt_rad = math.radians(tilt_deg)

        scale_y = 0.14 + 0.86 * (t ** 0.54)
        scale_x = scale_y * (1.0 + 0.14 * t)
        scale_z = scale_y * (1.0 - 0.18 * t)

        pos_x = r * math.cos(phi)
        pos_y = r * math.sin(phi)

        mat_s = Matrix.Diagonal((scale_x, scale_y, scale_z, 1.0))
        rot_z = Matrix.Rotation(phi - math.pi / 2.0, 4, 'Z')
        rot_x = Matrix.Rotation(tilt_rad, 4, 'X')
        rot_twist = Matrix.Rotation(random.uniform(-0.03, 0.03), 4, 'Y')
        mat_t = Matrix.Translation((pos_x, pos_y, z))

        transform = mat_t @ rot_z @ rot_x @ rot_twist @ mat_s
        add_leaf_to_bmesh(bm, transform)

    # Central Filaments (Cluster of fine tendrils at the core)
    NUM_FILAMENTS = 24
    for i in range(NUM_FILAMENTS):
        f_t = i / (NUM_FILAMENTS - 1) if NUM_FILAMENTS > 1 else 0
        f_phi = i * GOLDEN_ANGLE * 1.5 + random.uniform(-0.06, 0.06)
        f_r = 0.001 + 0.020 * f_t
        f_z = 0.028 + 0.018 * (1.0 - f_t)

        f_tilt = math.radians(72.0 + 12.0 * f_t + random.uniform(-2.0, 2.0))

        pos_x = f_r * math.cos(f_phi)
        pos_y = f_r * math.sin(f_phi)

        f_scale = 0.65 + 0.35 * (1.0 - f_t)
        mat_s = Matrix.Diagonal((f_scale, f_scale * 1.1, f_scale, 1.0))
        rot_z = Matrix.Rotation(f_phi - math.pi / 2.0, 4, 'Z')
        rot_x = Matrix.Rotation(f_tilt, 4, 'X')
        mat_t = Matrix.Translation((pos_x, pos_y, f_z))

        transform = mat_t @ rot_z @ rot_x @ mat_s
        add_filament_to_bmesh(bm, transform)

    # Update normals
    bm.normal_update()

    # Create mesh object
    mesh = bpy.data.meshes.new("SucculentMesh")
    bm.to_mesh(mesh)
    bm.free()

    succulent_obj = bpy.data.objects.new("Succulent_Plant", mesh)
    bpy.context.collection.objects.link(succulent_obj)

    # Enable smooth shading for organic appearance
    for poly in succulent_obj.data.polygons:
        poly.use_smooth = True

    # Assign soft pale pink material
    mat = create_succulent_material()
    succulent_obj.data.materials.append(mat)

    # Apply Subdivision Surface modifier for smooth curvature
    subsurf = succulent_obj.modifiers.new(name="Subsurf", type='SUBSURF')
    subsurf.levels = 2
    subsurf.render_levels = 2

    succulent_obj.location = (0, 0, 0)
    return succulent_obj


# Execute generator
generate_succulent()
