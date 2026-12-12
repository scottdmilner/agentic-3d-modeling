import math
import bpy

# Clear existing scene objects, meshes, and materials
for obj in list(bpy.data.objects):
    bpy.data.objects.remove(obj, do_unlink=True)
for mesh in list(bpy.data.meshes):
    bpy.data.meshes.remove(mesh, do_unlink=True)
for mat in list(bpy.data.materials):
    bpy.data.materials.remove(mat, do_unlink=True)

# Auger Shell Parametric Parameters
Nt = 400          # Number of steps along the spiral spire
Nu = 32           # Number of steps across the whorl profile
t_start = 0.35    # Apex start parameter
t_end = 14.5      # Base aperture end parameter (14+ turns)
H = 13.5          # Total height of shell spire
R_max = 1.65      # Maximum radius at base
N_turns = 14.0    # Total turns

vertices = []
colors = []

# Color palettes for procedural vertex pattern
cream = (0.93, 0.87, 0.76, 1.0)
brown = (0.30, 0.14, 0.06, 1.0)
med_brown = (0.52, 0.30, 0.14, 1.0)


def lerp_color(c1, c2, factor):
    f = max(0.0, min(1.0, factor))
    return (
        c1[0] * (1.0 - f) + c2[0] * f,
        c1[1] * (1.0 - f) + c2[1] * f,
        c1[2] * (1.0 - f) + c2[2] * f,
        1.0
    )


# Generate shell vertices and procedural surface color pattern
for i in range(Nt + 1):
    t = t_start + (t_end - t_start) * (i / Nt)
    s = t / N_turns

    # Spire profile envelope
    z_spire = H * (1.0 - math.pow(s, 0.92))
    r_spire = R_max * math.pow(s, 0.94)

    # Height per whorl turn
    dz = (H * 0.92 / N_turns) * math.pow(s, -0.08)

    # Flare near aperture mouth
    if t > 12.5:
        flare = 1.0 + 0.22 * math.pow((t - 12.5) / 2.0, 2)
        r_spire *= flare

    theta = 2.0 * math.pi * t
    cos_t = math.cos(theta)
    sin_t = math.sin(theta)

    for j in range(Nu + 1):
        u = j / Nu

        if u <= 0.75:
            # Outer Whorl Surface
            v = u / 0.75
            
            # Whorl convex bulge
            f_base = 0.82 + 0.26 * math.sin(math.pi * math.pow(v, 0.85))

            # Subsutural groove (band near top suture)
            g_sub = -0.065 * math.exp(-math.pow((v - 0.20) / 0.07, 2))

            # Wavy axial ribs (growth lines)
            phi_rib = 2.0 * math.pi * 18.0 * (t + 0.07 * math.sin(math.pi * v) - 0.04 * v)
            a_rib = 0.042 * math.pow(math.sin(math.pi * v), 0.6)
            d_rib = a_rib * math.cos(phi_rib)

            # Spiral horizontal cords
            d_cord = 0.012 * math.cos(14.0 * math.pi * v) * math.sin(math.pi * v)

            r = r_spire * (f_base + g_sub + d_rib + d_cord)
            z = z_spire - (v - 0.08) * dz

            # Wavy brown-and-cream pattern following growth lines
            rib_val = 0.5 + 0.5 * math.cos(phi_rib)
            stripe = math.pow(rib_val, 2.5)
            sub_accent = math.exp(-math.pow((v - 0.20) / 0.08, 2))

            col_pat = lerp_color(cream, brown, stripe * 0.85)
            col = lerp_color(col_pat, med_brown, sub_accent * 0.4)
        else:
            # Inner Wall & Columella Pillar
            w = (u - 0.75) / 0.25
            r_columella = r_spire * (0.82 * (1.0 - w) + 0.20 * w + 0.015 * math.cos(36.0 * math.pi * t))
            r = r_columella
            z = z_spire - (0.92 - 0.75 * w) * dz
            col = lerp_color(cream, (0.78, 0.68, 0.55, 1.0), w * 0.6)

        x = r * cos_t
        y = r * sin_t

        # Siphonal canal curve at base tip
        if t > 13.5:
            canal_f = math.pow((t - 13.5) / 1.0, 1.5)
            x -= 0.12 * canal_f * sin_t
            y += 0.12 * canal_f * cos_t
            z -= 0.20 * canal_f * (1.0 - u)

        vertices.append((x, y, z))
        colors.append(col)

# Add Apex Tip Vertex
z_apex = H * (1.0 - math.pow(t_start / N_turns, 0.92)) + 0.25
vertices.append((0.0, 0.0, z_apex))
apex_idx = len(vertices) - 1
colors.append(cream)

# Center mesh along Z axis
z_coords = [v[2] for v in vertices]
z_center = (max(z_coords) + min(z_coords)) / 2.0
vertices = [(v[0], v[1], v[2] - z_center) for v in vertices]

# Construct Faces
faces = []
# Grid quads
for i in range(Nt):
    for j in range(Nu):
        v0 = i * (Nu + 1) + j
        v1 = (i + 1) * (Nu + 1) + j
        v2 = (i + 1) * (Nu + 1) + (j + 1)
        v3 = i * (Nu + 1) + (j + 1)
        faces.append((v0, v1, v2, v3))

# Apex tip triangles
for j in range(Nu):
    v0 = j
    v1 = j + 1
    faces.append((apex_idx, v1, v0))

# Create Mesh and Object in Blender
mesh = bpy.data.meshes.new("AugerShellMesh")
mesh.from_pydata(vertices, [], faces)
mesh.update()

# Assign Vertex Colors
color_attr = mesh.color_attributes.new(name="Color", type="FLOAT_COLOR", domain="POINT")
for idx, col in enumerate(colors):
    color_attr.data[idx].color = col

# Create Object
obj = bpy.data.objects.new("AugerShell", mesh)
bpy.context.collection.objects.link(obj)

# Smooth Shading
for poly in mesh.polygons:
    poly.use_smooth = True

# Create PBR Shader Material
mat = bpy.data.materials.new(name="AugerShellMaterial")
mat.use_nodes = True
nodes = mat.node_tree.nodes
links = mat.node_tree.links
nodes.clear()

node_out = nodes.new(type="ShaderNodeOutputMaterial")
node_bsdf = nodes.new(type="ShaderNodeBsdfPrincipled")
node_attr = nodes.new(type="ShaderNodeAttribute")
node_attr.attribute_name = "Color"

node_bsdf.inputs["Roughness"].default_value = 0.30

links.new(node_attr.outputs["Color"], node_bsdf.inputs["Base Color"])
links.new(node_bsdf.outputs["BSDF"], node_out.inputs["Surface"])

obj.data.materials.append(mat)

# Add Subdivision Surface Modifier for high surface fidelity
subsurf = obj.modifiers.new(name="Subsurf", type="SUBSURF")
subsurf.levels = 1
subsurf.render_levels = 2

# Rotate object for dynamic three-quarter perspective display
obj.rotation_euler = (math.radians(65), math.radians(12), math.radians(35))
obj.select_set(True)
bpy.context.view_layer.objects.active = obj