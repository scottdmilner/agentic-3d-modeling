import math
import bmesh
import bpy
from mathutils import Vector, Matrix


def clear_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)


def create_volute_shell():
    mesh = bpy.data.meshes.new("VoluteShellMesh")
    obj = bpy.data.objects.new("VoluteShell", mesh)
    bpy.context.scene.collection.objects.link(obj)

    bm = bmesh.new()

    # Spiral parameters
    Nu = 140  # steps along spiral growth
    Nv = 40   # steps around tube cross-section

    # Total turns (low spire + large body whorl)
    total_turns = 3.8
    max_theta = total_turns * 2.0 * math.pi

    grid = []
    uv_layer = bm.loops.layers.uv.new("UVMap")

    # Generate vertex grid along logarithmic-like spiral curve
    for i in range(Nu + 1):
        t = i / Nu  # 0 (apex) to 1 (aperture)
        theta = t * max_theta

        # Radius of spiral center path from central Z axis
        # Low spire initially, rapidly inflating body whorl towards end
        r_path = 0.02 + 0.55 * (t ** 2.2)

        # Height profile: low spire apex (top), dropping down
        z_path = 0.65 * (1.0 - (t ** 1.3))

        # Tube radius (cross-section size) expanding along spiral
        rx = 0.018 + 0.38 * (t ** 1.8)
        ry = 0.022 + 0.46 * (t ** 1.8)

        # Aperture flaring on final part of body whorl
        if t > 0.82:
            f = (t - 0.82) / 0.18
            rx *= (1.0 + 0.25 * (f ** 2))
            ry *= (1.0 + 0.35 * (f ** 2))

        # Tangent directions for spiral curve frame
        # Center curve point
        cx = r_path * math.cos(theta)
        cy = r_path * math.sin(theta)
        cz = z_path

        # Radial unit vectors in XY plane
        ux = math.cos(theta)
        uy = math.sin(theta)

        row = []
        for j in range(Nv):
            v_param = j / Nv
            phi = v_param * 2.0 * math.pi

            # Tube cross-section shape (slightly flattened/egglike for realistic shell wall)
            # Modulate cross-section to flatten inner whorl side
            shape_mod = 1.0 + 0.12 * math.cos(phi) - 0.08 * math.cos(2 * phi)

            dx = rx * math.cos(phi) * shape_mod
            dy = ry * math.sin(phi) * shape_mod

            # Orient cross section: dx radial out, dy vertical Z
            px = cx + dx * ux
            py = cy + dx * uy
            pz = cz + dy

            v = bm.verts.new((px, py, pz))
            row.append(v)

        grid.append(row)

    # Connect grid into quads
    for i in range(Nu):
        for j in range(Nv):
            v1 = grid[i][j]
            v2 = grid[i + 1][j]
            v3 = grid[i + 1][(j + 1) % Nv]
            v4 = grid[i][(j + 1) % Nv]

            try:
                face = bm.faces.new((v1, v2, v3, v4))
                # UV mapping: U along spiral growth, V around cross section
                u1, u2 = i / Nu, (i + 1) / Nu
                v1_uv, v2_uv = j / Nv, (j + 1) / Nv

                for loop in face.loops:
                    if loop.vert == v1:
                        loop[uv_layer].uv = (u1, v1_uv)
                    elif loop.vert == v2:
                        loop[uv_layer].uv = (u2, v1_uv)
                    elif loop.vert == v3:
                        loop[uv_layer].uv = (u2, v2_uv)
                    elif loop.vert == v4:
                        loop[uv_layer].uv = (u1, v2_uv)
            except ValueError:
                pass

    # Smooth apex cap (protoconch dome)
    apex_pt = Vector((0.0, 0.0, 0.67))
    v_apex = bm.verts.new(apex_pt)
    for j in range(Nv):
        v1 = v_apex
        v2 = grid[0][j]
        v3 = grid[0][(j + 1) % Nv]
        try:
            face = bm.faces.new((v1, v3, v2))
            for loop in face.loops:
                if loop.vert == v_apex:
                    loop[uv_layer].uv = (0.0, 0.5)
                elif loop.vert == v2:
                    loop[uv_layer].uv = (0.0, j / Nv)
                elif loop.vert == v3:
                    loop[uv_layer].uv = (0.0, (j + 1) / Nv)
        except ValueError:
            pass

    bm.to_mesh(mesh)
    bm.free()

    # Modifiers
    mod_solid = obj.modifiers.new(name="Solidify", type="SOLIDIFY")
    mod_solid.thickness = 0.015
    mod_solid.offset = -1.0

    mod_sub = obj.modifiers.new(name="Subsurf", type="SUBSURF")
    mod_sub.levels = 2
    mod_sub.render_levels = 2

    for poly in mesh.polygons:
        poly.use_smooth = True

    return obj


def create_volute_material():
    mat = bpy.data.materials.new(name="VoluteShellMaterial")
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    links = mat.node_tree.links
    nodes.clear()

    node_out = nodes.new("ShaderNodeOutputMaterial")
    node_out.location = (800, 0)

    node_bsdf = nodes.new("ShaderNodeBsdfPrincipled")
    node_bsdf.location = (500, 0)
    links.new(node_bsdf.outputs["BSDF"], node_out.inputs["Surface"])

    # Base shell properties
    if "Roughness" in node_bsdf.inputs:
        node_bsdf.inputs["Roughness"].default_value = 0.18
    if "Specular IOR Level" in node_bsdf.inputs:
        node_bsdf.inputs["Specular IOR Level"].default_value = 0.65
    elif "Specular" in node_bsdf.inputs:
        node_bsdf.inputs["Specular"].default_value = 0.65

    # Texture coordinates (UV)
    node_uv = nodes.new("ShaderNodeTexCoord")
    node_uv.location = (-900, 0)

    node_sep = nodes.new("ShaderNodeSeparateXYZ")
    node_sep.location = (-700, 0)
    links.new(node_uv.outputs["UV"], node_sep.inputs["Vector"])

    # Wavy axial radiating stripe math:
    # U runs along whorl spiral (length), V runs across whorls (axial direction).
    # Radiating/axial stripes repeat along U and wiggle with V!

    # Fine noise distortion for organic wavy edges
    node_noise = nodes.new("ShaderNodeTexNoise")
    node_noise.location = (-700, 250)
    node_noise.inputs["Scale"].default_value = 16.0
    node_noise.inputs["Detail"].default_value = 4.0
    node_noise.inputs["Roughness"].default_value = 0.55

    # Sine wave modulation based on V
    node_v_mult = nodes.new("ShaderNodeMath")
    node_v_mult.operation = "MULTIPLY"
    node_v_mult.location = (-500, -150)
    node_v_mult.inputs[1].default_value = 25.0  # Wave frequency across whorl
    links.new(node_sep.outputs["Y"], node_v_mult.inputs[0])

    node_v_sine = nodes.new("ShaderNodeMath")
    node_v_sine.operation = "SINE"
    node_v_sine.location = (-340, -150)
    links.new(node_v_mult.outputs["Value"], node_v_sine.inputs[0])

    # Scale U to generate multiple radiating stripes along shell growth
    node_u_mult = nodes.new("ShaderNodeMath")
    node_u_mult.operation = "MULTIPLY"
    node_u_mult.location = (-500, 50)
    node_u_mult.inputs[1].default_value = 18.0  # Number of radiating stripes
    links.new(node_sep.outputs["X"], node_u_mult.inputs[0])

    # Combine U + Wavy Sine(V) + Noise
    node_add_wave = nodes.new("ShaderNodeMath")
    node_add_wave.operation = "ADD"
    node_add_wave.location = (-180, 0)
    links.new(node_u_mult.outputs["Value"], node_add_wave.inputs[0])
    links.new(node_v_sine.outputs["Value"], node_add_wave.inputs[1])

    node_add_noise = nodes.new("ShaderNodeMath")
    node_add_noise.operation = "ADD"
    node_add_noise.location = (-20, 0)
    links.new(node_add_wave.outputs["Value"], node_add_noise.inputs[0])
    links.new(node_noise.outputs["Fac"], node_add_noise.inputs[1])

    # Sawtooth/sine pattern for repeating sharp stripes
    node_stripe_sine = nodes.new("ShaderNodeMath")
    node_stripe_sine.operation = "SINE"
    node_stripe_sine.location = (140, 0)
    links.new(node_add_noise.outputs["Value"], node_stripe_sine.inputs[0])

    node_ramp = nodes.new("ShaderNodeValToRGB")
    node_ramp.location = (300, 0)
    links.new(node_stripe_sine.outputs["Value"], node_ramp.inputs["Fac"])

    ramp = node_ramp.color_ramp
    ramp.interpolation = "EASE"
    # Radiating wavy brown stripes on creamy background
    ramp.elements[0].position = 0.15
    ramp.elements[0].color = (0.95, 0.90, 0.81, 1.0)  # Ivory / Cream

    ramp.elements[1].position = 0.48
    ramp.elements[1].color = (0.88, 0.78, 0.65, 1.0)  # Soft Tan

    e2 = ramp.elements.new(0.62)
    e2.color = (0.42, 0.20, 0.07, 1.0)  # Chestnut Brown

    e3 = ramp.elements.new(0.82)
    e3.color = (0.22, 0.09, 0.03, 1.0)  # Dark Chocolate Brown

    links.new(node_ramp.outputs["Color"], node_bsdf.inputs["Base Color"])

    # Micro bump texture for smooth porcelain shell growth lines
    node_bump_noise = nodes.new("ShaderNodeTexNoise")
    node_bump_noise.location = (100, -250)
    node_bump_noise.inputs["Scale"].default_value = 60.0

    node_bump = nodes.new("ShaderNodeBump")
    node_bump.location = (300, -200)
    node_bump.inputs["Strength"].default_value = 0.015
    links.new(node_bump_noise.outputs["Fac"], node_bump.inputs["Height"])
    links.new(node_bump.outputs["Normal"], node_bsdf.inputs["Normal"])

    return mat


# Clear existing objects
clear_scene()

# Create volute shell model
shell = create_volute_shell()
mat = create_volute_material()
shell.data.materials.append(mat)

# Position and tilt for classic three-quarter perspective display
shell.rotation_euler = (math.radians(25), math.radians(-15), math.radians(40))
shell.location = (0.0, 0.0, 0.0)