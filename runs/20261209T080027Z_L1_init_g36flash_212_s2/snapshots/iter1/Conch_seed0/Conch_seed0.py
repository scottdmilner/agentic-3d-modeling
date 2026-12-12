import math
import bmesh
import bpy
from mathutils import Vector

# Clear default scene
bpy.ops.wm.read_factory_settings(use_empty=True)

# ------------------------------------------------------------------------------
# Parametric Logarithmic Conch Shell Generation
# ------------------------------------------------------------------------------

def generate_conch_mesh():
    mesh = bpy.data.meshes.new("ConchShellMesh")
    obj = bpy.data.objects.new("ConchShell", mesh)
    bpy.context.collection.objects.link(obj)

    bm = bmesh.new()

    turns = 3.7
    theta_max = turns * 2.0 * math.pi

    Nu = 200  # Steps along spiral length
    Nv = 56   # Steps around cross-section

    # Shell growth parameters (logarithmic spiral equations)
    k = 0.118           # Growth rate multiplier per radian
    R_center = 0.085    # Center axis spiral radius
    Z_center = 0.112    # Vertical drop per spiral unit
    R_tube = 0.072      # Cross-sectional tube radius scale

    grid = []

    for i in range(Nu):
        u = i / (Nu - 1)
        theta = u * theta_max
        g = math.exp(k * theta)  # Logarithmic growth factor

        # Central spiral axis
        cx = R_center * g * math.cos(theta)
        cy = R_center * g * math.sin(theta)
        cz = -Z_center * g
        center = Vector((cx, cy, cz))

        # Tangent vector along spiral path
        dcx = R_center * g * (k * math.cos(theta) - math.sin(theta))
        dcy = R_center * g * (k * math.sin(theta) + math.cos(theta))
        dcz = -Z_center * g * k
        T = Vector((dcx, dcy, dcz)).normalized()

        # Radial orientation vector
        N_rad = Vector((math.cos(theta), math.sin(theta), 0.18)).normalized()

        # Local coordinate frame (N, B) perpendicular to spiral direction
        N = (N_rad - N_rad.dot(T) * T).normalized()
        B = T.cross(N).normalized()

        r_base = R_tube * g

        row = []
        for j in range(Nv):
            v = (j / Nv) * 2.0 * math.pi

            # 1. Base asymmetrical tube shape
            a_v = 1.0 + 0.14 * math.cos(v - 0.25) - 0.08 * math.sin(2.0 * v)

            # 2. Transverse spiral cords / ridges (28 distinct ridges around perimeter)
            ridge_trans = 1.0 + 0.045 * math.sin(28.0 * v) + 0.020 * math.cos(56.0 * v)

            # 3. Longitudinal undulating growth ribs
            rib_long = 1.0 + 0.035 * math.sin(16.0 * theta + 2.0 * v)

            r = r_base * a_v * ridge_trans * rib_long

            # 4. Prominent Shoulder Knobs / Spines along spire and body whorl
            v_shoulder = math.pi * 0.32
            v_diff = math.atan2(math.sin(v - v_shoulder), math.cos(v - v_shoulder))
            w_shoulder = math.exp(-((v_diff / 0.28) ** 2))
            knob_signal = max(0.0, math.cos(8.5 * theta)) ** 2.8
            knob_amp = r_base * 0.55 * (0.12 + 0.88 * (u ** 1.1))
            r += knob_amp * knob_signal * w_shoulder

            # 5. Wide Flared Outer Lip (Aperture) on the final body whorl
            if u > 0.58:
                u_flare = (u - 0.58) / 0.42
                f_flare = u_flare ** 1.6

                # Flaring spreads across outer lip
                v_lip_diff = math.atan2(math.sin(v - 0.1), math.cos(v - 0.1))
                w_lip = math.exp(-((v_lip_diff / 0.90) ** 2))

                r += f_flare * r_base * 2.15 * w_lip

            # Base cross-section offset
            offset = r * (math.cos(v) * N + math.sin(v) * B)

            # 6. Extended Siphonal Canal & notch bending at shell base
            if u > 0.80:
                u_canal = (u - 0.80) / 0.20
                f_canal = u_canal ** 1.7
                canal_offset = Vector((0.12 * math.cos(theta), 0.12 * math.sin(theta), -0.55 * g * R_tube))
                offset += canal_offset * f_canal

            pos = center + offset
            vert = bm.verts.new(pos)
            row.append(vert)

        grid.append(row)

    # Apex tip cap (u = 0)
    apex_pos = Vector((R_center * math.cos(0), R_center * math.sin(0), 0))
    apex_vert = bm.verts.new(apex_pos)

    for j in range(Nv):
        j_next = (j + 1) % Nv
        bm.faces.new((apex_vert, grid[0][j_next], grid[0][j]))

    # Connect spiral tube quads
    for i in range(len(grid) - 1):
        for j in range(Nv):
            j_next = (j + 1) % Nv
            v1 = grid[i][j]
            v2 = grid[i][j_next]
            v3 = grid[i + 1][j_next]
            v4 = grid[i + 1][j]
            bm.faces.new((v1, v2, v3, v4))

    bm.to_mesh(mesh)
    bm.free()

    # Recalculate normals & smooth shading
    bpy.ops.object.select_all(action='DESELECT')
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj

    bpy.ops.object.mode_set(mode='EDIT')
    bpy.ops.mesh.select_all(action='SELECT')
    bpy.ops.mesh.normals_make_consistent(inside=False)
    bpy.ops.object.mode_set(mode='OBJECT')

    for poly in mesh.polygons:
        poly.use_smooth = True

    # Center object geometry at origin
    local_verts = [v.co for v in mesh.vertices]
    center_pos = sum(local_verts, Vector((0, 0, 0))) / len(local_verts)
    for v in mesh.vertices:
        v.co -= center_pos

    # Physical wall thickness modifier
    mod_solid = obj.modifiers.new(name="Solidify", type='SOLIDIFY')
    mod_solid.thickness = 0.035
    mod_solid.offset = -0.5
    mod_solid.use_rim = True

    # Subdivision modifier for smooth organic shell surface
    mod_subsurf = obj.modifiers.new(name="Subdivision", type='SUBSURF')
    mod_subsurf.levels = 2
    mod_subsurf.render_levels = 2

    # Rotate to 3/4 perspective view showing spire, flared lip, and aperture
    obj.rotation_euler = (math.radians(20), math.radians(-30), math.radians(35))

    return obj

# ------------------------------------------------------------------------------
# Procedural Undulating Pattern Material
# ------------------------------------------------------------------------------

def apply_conch_material(obj):
    mat = bpy.data.materials.new(name="ConchMaterial")
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    links = mat.node_tree.links
    nodes.clear()

    node_out = nodes.new("ShaderNodeOutputMaterial")
    node_bsdf = nodes.new("ShaderNodeBsdfPrincipled")
    links.new(node_bsdf.outputs["BSDF"], node_out.inputs["Surface"])

    node_coord = nodes.new("ShaderNodeTexCoord")
    node_mapping = nodes.new("ShaderNodeMapping")
    node_mapping.inputs["Scale"].default_value = (2.5, 2.5, 3.8)
    links.new(node_coord.outputs["Object"], node_mapping.inputs["Vector"])

    # Noise distortion for natural pattern variance
    node_noise = nodes.new("ShaderNodeTexNoise")
    node_noise.inputs["Scale"].default_value = 4.5
    node_noise.inputs["Detail"].default_value = 5.0
    node_noise.inputs["Distortion"].default_value = 1.5
    links.new(node_mapping.outputs["Vector"], node_noise.inputs["Vector"])

    # Wave texture for undulating color bands
    node_wave = nodes.new("ShaderNodeTexWave")
    node_wave.wave_type = 'RINGS'
    node_wave.rings_direction = 'Z'
    node_wave.inputs["Scale"].default_value = 6.0
    node_wave.inputs["Distortion"].default_value = 4.5
    node_wave.inputs["Detail"].default_value = 3.5
    links.new(node_noise.outputs["Color"], node_wave.inputs["Vector"])

    # Brown-and-cream color ramp
    node_ramp = nodes.new("ShaderNodeValToRGB")
    ramp = node_ramp.color_ramp

    ramp.elements[0].position = 0.0
    ramp.elements[0].color = (0.15, 0.06, 0.02, 1.0)   # Dark chestnut brown

    ramp.elements.new(0.30)
    ramp.elements[1].color = (0.48, 0.22, 0.09, 1.0)   # Warm reddish brown

    ramp.elements.new(0.58)
    ramp.elements[2].color = (0.80, 0.60, 0.38, 1.0)   # Ochre tan

    ramp.elements.new(0.82)
    ramp.elements[3].color = (0.96, 0.90, 0.82, 1.0)   # Ivory cream

    links.new(node_wave.outputs["Color"], node_ramp.inputs["Fac"])
    links.new(node_ramp.outputs["Color"], node_bsdf.inputs["Base Color"])

    node_bsdf.inputs["Roughness"].default_value = 0.30

    # Fine surface bump map
    node_bump = nodes.new("ShaderNodeBump")
    node_bump.inputs["Strength"].default_value = 0.15
    links.new(node_wave.outputs["Color"], node_bump.inputs["Height"])
    links.new(node_bump.outputs["Normal"], node_bsdf.inputs["Normal"])

    obj.data.materials.append(mat)

# Generate final shell
shell_obj = generate_conch_mesh()
apply_conch_material(shell_obj)
