import math
import bmesh
import bpy
from mathutils import Vector


def get_input(node, name, fallback_idx=0):
    if name in node.inputs:
        return node.inputs[name]
    return node.inputs[fallback_idx]


# Clear existing scene
bpy.ops.wm.read_factory_settings(use_empty=True)
collection = bpy.context.scene.collection


def create_volute_shell():
    mesh = bpy.data.meshes.new("VoluteShellMesh")
    obj = bpy.data.objects.new("VoluteShell", mesh)
    collection.objects.link(obj)

    bm = bmesh.new()

    Nu = 160  # Lengthwise spiral steps
    Nv = 48   # Radial cross-section steps

    grid = []
    uv_layer = bm.loops.layers.uv.new("UVMap")

    # Generate shell whorls (low spire + large inflated body whorl)
    for i in range(Nu + 1):
        t = i / Nu  # 0.0 (apex) to 1.0 (aperture lip)

        # 4.3 turns total
        turns = 4.3
        theta = t * turns * 2.0 * math.pi

        # Radial distance and Z center elevation
        if t < 0.42:
            # Low spire region - smooth protoconch tapering gracefully to center axis
            s = t / 0.42
            # Power exponent > 1.5 ensures zero radial derivative at apex (s=0), preventing whip/twist
            r_c = 0.25 * (s ** 1.6)
            z_c = 0.95 - 0.48 * s
            rx = 0.008 + 0.177 * (s ** 0.9)
            ry = 0.010 + 0.210 * (s ** 0.9)
        else:
            # Large inflated body whorl
            b = (t - 0.42) / 0.58
            r_c = 0.25 + 0.44 * (b ** 0.82)
            z_c = 0.47 - 1.22 * (b ** 1.08)
            rx = 0.185 + 0.48 * (b ** 0.88)
            ry = 0.22 + 0.64 * (b ** 0.92)

        # Outer lip flaring near aperture end
        if t > 0.86:
            flare = ((t - 0.86) / 0.14) ** 2
            rx += 0.07 * flare
            ry += 0.09 * flare

        # Wavy axial growth ridges
        wave_amp = 0.010 * (t ** 1.5)

        # Center axis position
        cx = r_c * math.cos(theta)
        cy = r_c * math.sin(theta)
        cz = z_c

        rad_x = math.cos(theta)
        rad_y = math.sin(theta)

        row = []
        for j in range(Nv):
            phi = j / Nv * 2.0 * math.pi

            # Surface undulations
            w = wave_amp * math.sin(theta * 18.0 + 2.5 * math.cos(phi))

            # D-shaped cross section (convex outer, flattened inner)
            shape_mod = 1.0 + 0.13 * math.cos(phi) - 0.05 * math.cos(2 * phi)

            local_x = (rx + w) * math.cos(phi) * shape_mod
            local_y = (ry + w) * math.sin(phi) * shape_mod

            px = cx + local_x * rad_x
            py = cy + local_x * rad_y
            pz = cz + local_y

            v = bm.verts.new((px, py, pz))
            row.append(v)

        grid.append(row)

    # Build Quad Mesh & assign UVs
    for i in range(Nu):
        for j in range(Nv):
            v1 = grid[i][j]
            v2 = grid[i + 1][j]
            v3 = grid[i + 1][(j + 1) % Nv]
            v4 = grid[i][(j + 1) % Nv]

            try:
                face = bm.faces.new((v1, v2, v3, v4))
                for loop in face.loops:
                    if loop.vert == v1:
                        loop[uv_layer].uv = (i / Nu, j / Nv)
                    elif loop.vert == v2:
                        loop[uv_layer].uv = ((i + 1) / Nu, j / Nv)
                    elif loop.vert == v3:
                        loop[uv_layer].uv = ((i + 1) / Nu, (j + 1) / Nv)
                    elif loop.vert == v4:
                        loop[uv_layer].uv = (i / Nu, (j + 1) / Nv)
            except ValueError:
                pass

    # Cap apex button at the top (smooth, non-twisted protoconch apex)
    apex_center = Vector((0.0, 0.0, 0.962))
    v_apex = bm.verts.new(apex_center)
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

    # Modifiers for shell thickness and smooth curvature
    mod_solid = obj.modifiers.new(name="Solidify", type="SOLIDIFY")
    mod_solid.thickness = 0.022
    mod_solid.offset = -1.0

    mod_sub = obj.modifiers.new(name="Subsurf", type="SUBSURF")
    mod_sub.levels = 2
    mod_sub.render_levels = 2

    for poly in mesh.polygons:
        poly.use_smooth = True

    return obj


def create_columella():
    """Inner columella pillar with angled columellar folds (plicae)."""
    mesh = bpy.data.meshes.new("ColumellaMesh")
    obj = bpy.data.objects.new("Columella", mesh)
    collection.objects.link(obj)

    bm = bmesh.new()

    Nz = 50
    Nphi = 24

    z_min = -0.65
    z_max = 0.20

    grid = []
    for i in range(Nz + 1):
        tz = i / Nz
        z = z_min + (z_max - z_min) * tz

        # Taper ends to form a clean solid pillar inside the main body whorl
        end_taper = math.sin(tz * math.pi) ** 0.5
        r_base = (0.04 + 0.07 * math.sin(tz * math.pi)) * end_taper

        row = []
        for j in range(Nphi):
            phi = j / Nphi * 2.0 * math.pi

            # Prominent angled columellar plaits/folds near aperture
            fold_offset = 0.0
            if -0.4 < z < 0.15:
                z_norm = (z + 0.4) / 0.55
                fold_angle = phi * 1.0 + z * 10.0
                fold_pattern = (math.sin(fold_angle * 4.0) + 1.0) * 0.5
                fold_pattern = fold_pattern ** 4
                fold_offset = 0.035 * fold_pattern * math.sin(z_norm * math.pi)

            r = r_base + fold_offset
            x = r * math.cos(phi) + 0.03 * math.cos(z * 3.0)
            y = r * math.sin(phi) + 0.03 * math.sin(z * 3.0)

            v = bm.verts.new((x, y, z))
            row.append(v)
        grid.append(row)

    for i in range(Nz):
        for j in range(Nphi):
            v1 = grid[i][j]
            v2 = grid[i + 1][j]
            v3 = grid[i + 1][(j + 1) % Nphi]
            v4 = grid[i][(j + 1) % Nphi]
            bm.faces.new((v1, v2, v3, v4))

    # Cap bottom end
    v_bot = bm.verts.new((0.0, 0.0, z_min - 0.01))
    for j in range(Nphi):
        v1 = v_bot
        v2 = grid[0][j]
        v3 = grid[0][(j + 1) % Nphi]
        bm.faces.new((v1, v3, v2))

    # Cap top end
    v_top = bm.verts.new((0.0, 0.0, z_max + 0.01))
    for j in range(Nphi):
        v1 = v_top
        v2 = grid[Nz][j]
        v3 = grid[Nz][(j + 1) % Nphi]
        bm.faces.new((v1, v2, v3))

    bm.to_mesh(mesh)
    bm.free()

    mod_sub = obj.modifiers.new(name="Subsurf", type="SUBSURF")
    mod_sub.levels = 2

    for poly in mesh.polygons:
        poly.use_smooth = True

    return obj


def create_volute_material():
    mat = bpy.data.materials.new(name="VoluteShellPattern")
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    links = mat.node_tree.links

    nodes.clear()

    # Output node
    node_out = nodes.new(type="ShaderNodeOutputMaterial")
    node_out.location = (800, 0)

    # BSDF node
    node_bsdf = nodes.new(type="ShaderNodeBsdfPrincipled")
    node_bsdf.location = (500, 0)
    links.new(node_bsdf.outputs["BSDF"], node_out.inputs["Surface"])

    # UV Coordinates
    node_uv = nodes.new(type="ShaderNodeTexCoord")
    node_uv.location = (-800, 0)

    # Separate UV mapping
    node_sep = nodes.new(type="ShaderNodeSeparateXYZ")
    node_sep.location = (-600, 0)
    links.new(node_uv.outputs["UV"], node_sep.inputs["Vector"])

    # Noise for wavy stripe distortion
    node_noise = nodes.new(type="ShaderNodeTexNoise")
    node_noise.location = (-600, 200)
    get_input(node_noise, "Scale").default_value = 12.0
    get_input(node_noise, "Detail").default_value = 4.0
    get_input(node_noise, "Roughness").default_value = 0.5

    # Wavy modulation along whorl
    node_math_v = nodes.new(type="ShaderNodeMath")
    node_math_v.operation = "MULTIPLY"
    node_math_v.location = (-400, -200)
    node_math_v.inputs[0].default_value = 18.85
    links.new(node_sep.outputs["Y"], node_math_v.inputs[1])

    node_sine_v = nodes.new(type="ShaderNodeMath")
    node_sine_v.operation = "SINE"
    node_sine_v.location = (-240, -200)
    links.new(node_math_v.outputs["Value"], node_sine_v.inputs[0])

    node_scale_u = nodes.new(type="ShaderNodeMath")
    node_scale_u.operation = "MULTIPLY"
    node_scale_u.location = (-400, 0)
    links.new(node_sep.outputs["X"], node_scale_u.inputs[0])
    node_scale_u.inputs[1].default_value = 28.0

    node_add1 = nodes.new(type="ShaderNodeMath")
    node_add1.operation = "ADD"
    node_add1.location = (-240, 0)
    links.new(node_scale_u.outputs["Value"], node_add1.inputs[0])
    links.new(node_noise.outputs["Fac"], node_add1.inputs[1])

    node_add2 = nodes.new(type="ShaderNodeMath")
    node_add2.operation = "ADD"
    node_add2.location = (-80, 0)
    links.new(node_add1.outputs["Value"], node_add2.inputs[0])
    links.new(node_sine_v.outputs["Value"], node_add2.inputs[1])

    node_wave_sine = nodes.new(type="ShaderNodeMath")
    node_wave_sine.operation = "SINE"
    node_wave_sine.location = (80, 0)
    links.new(node_add2.outputs["Value"], node_wave_sine.inputs[0])

    node_map = nodes.new(type="ShaderNodeMath")
    node_map.operation = "MULTIPLY_ADD"
    node_map.location = (220, 0)
    links.new(node_wave_sine.outputs["Value"], node_map.inputs[0])
    node_map.inputs[1].default_value = 0.5
    node_map.inputs[2].default_value = 0.5

    # ColorRamp for wavy brown-and-cream radiating stripes
    node_ramp = nodes.new(type="ShaderNodeValToRGB")
    node_ramp.location = (360, 0)
    links.new(node_map.outputs["Value"], node_ramp.inputs["Fac"])

    ramp = node_ramp.color_ramp
    ramp.interpolation = "EASE"

    ramp.elements[0].position = 0.0
    ramp.elements[0].color = (0.94, 0.88, 0.78, 1.0)  # Ivory Cream

    ramp.elements[1].position = 0.42
    ramp.elements[1].color = (0.92, 0.84, 0.72, 1.0)  # Base Cream

    e2 = ramp.elements.new(0.50)
    e2.color = (0.16, 0.06, 0.02, 1.0)  # Dark Chestnut Brown

    e3 = ramp.elements.new(0.68)
    e3.color = (0.58, 0.32, 0.12, 1.0)  # Warm Golden Tan

    e4 = ramp.elements.new(0.78)
    e4.color = (0.94, 0.88, 0.78, 1.0)  # Ivory Cream

    links.new(node_ramp.outputs["Color"], get_input(node_bsdf, "Base Color"))

    if "Roughness" in node_bsdf.inputs:
        node_bsdf.inputs["Roughness"].default_value = 0.20
    if "Specular IOR Level" in node_bsdf.inputs:
        node_bsdf.inputs["Specular IOR Level"].default_value = 0.6
    elif "Specular" in node_bsdf.inputs:
        node_bsdf.inputs["Specular"].default_value = 0.6
    if "Subsurface Weight" in node_bsdf.inputs:
        node_bsdf.inputs["Subsurface Weight"].default_value = 0.04

    # Subtle surface growth-line bump texture
    node_bump_noise = nodes.new(type="ShaderNodeTexNoise")
    node_bump_noise.location = (80, -300)
    get_input(node_bump_noise, "Scale").default_value = 45.0

    node_bump = nodes.new(type="ShaderNodeBump")
    node_bump.location = (300, -200)
    node_bump.inputs["Strength"].default_value = 0.03
    links.new(node_bump_noise.outputs["Fac"], node_bump.inputs["Height"])
    links.new(node_bump.outputs["Normal"], get_input(node_bsdf, "Normal"))

    return mat


# Generate elements
shell_obj = create_volute_shell()
columella_obj = create_columella()

# Join columella into main shell geometry
bpy.ops.object.select_all(action="DESELECT")
shell_obj.select_set(True)
columella_obj.select_set(True)
bpy.context.view_layer.objects.active = shell_obj
bpy.ops.object.join()

# Mesh cleanup pass to remove loose vertices and double geometry
bm_clean = bmesh.new()
bm_clean.from_mesh(shell_obj.data)
bmesh.ops.remove_doubles(bm_clean, verts=bm_clean.verts, dist=0.0005)
loose_verts = [v for v in bm_clean.verts if not v.link_edges]
if loose_verts:
    bmesh.ops.delete(bm_clean, geom=loose_verts, context="VERTS")
bm_clean.to_mesh(shell_obj.data)
bm_clean.free()

# Assign material
mat = create_volute_material()
shell_obj.data.materials.append(mat)

# Present shell in a dramatic three-quarter perspective orientation
shell_obj.rotation_euler = (math.radians(18), math.radians(-12), math.radians(50))
shell_obj.location = (0.0, 0.0, 0.0)
