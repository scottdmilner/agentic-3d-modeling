import math
import bmesh
import bpy
from mathutils import Vector, Matrix

# ---------------------------------------------------------
# Clear default scene
# ---------------------------------------------------------
if bpy.context.object and bpy.context.object.mode != 'OBJECT':
    bpy.ops.object.mode_set(mode='OBJECT')

bpy.ops.object.select_all(action='SELECT')
bpy.ops.object.delete(confirm=False)


# ---------------------------------------------------------
# Color computation for procedural wavy stripes
# ---------------------------------------------------------
def compute_nautilus_color(theta, phi, theta_max):
    cos_p = math.cos(phi)

    # Wave shift along shell cross-section (chevron pattern bowing back at outer keel)
    wave_shift = 0.42 * cos_p - 0.16 * math.cos(2.0 * phi)
    th_w = theta + wave_shift

    # Frequency of radiating stripes along the spiral
    freq = 6.5
    wiggles = 0.12 * math.sin(2.8 * theta) + 0.05 * math.sin(5.5 * theta)

    stripe_raw = math.sin(freq * th_w + wiggles)
    stripe_raw2 = math.sin(freq * 2.0 * th_w + wiggles * 1.3)
    combined = 0.75 * stripe_raw + 0.25 * stripe_raw2

    # Masking:
    # 1. Outer vs inner wall: stripes are vivid on outer keel (phi=0), fade on inner wall (phi=pi)
    sec_mask = max(0.0, min(1.0, 0.5 + 0.6 * cos_p))

    # 2. Aperture mask: newest shell growth near opening is smooth cream
    aperture_dist = theta_max - theta
    aperture_mask = max(0.0, min(1.0, aperture_dist / (0.65 * math.pi)))

    # 3. Inner core mask: deep center transitions to warm chestnut tint
    center_factor = max(0.0, min(1.0, (theta - 0.6 * math.pi) / (1.2 * math.pi)))

    total_stripe_mask = sec_mask * aperture_mask * center_factor

    # Normalize stripe factor
    norm_val = 0.5 + 0.5 * combined
    stripe_f = max(0.0, min(1.0, (norm_val - 0.40) / 0.28)) * total_stripe_mask

    # Color blending (Ivory cream, Chestnut brown, Dark mahogany)
    if stripe_f < 0.05:
        r, g, b = 0.94, 0.90, 0.82
    elif stripe_f > 0.65:
        t_d = (stripe_f - 0.65) / 0.35
        r = 0.42 * (1.0 - t_d) + 0.22 * t_d
        g = 0.14 * (1.0 - t_d) + 0.06 * t_d
        b = 0.04 * (1.0 - t_d) + 0.02 * t_d
    else:
        t_m = (stripe_f - 0.05) / 0.60
        r = 0.94 * (1.0 - t_m) + 0.42 * t_m
        g = 0.90 * (1.0 - t_m) + 0.14 * t_m
        b = 0.82 * (1.0 - t_m) + 0.04 * t_m

    # Dark central umbilicus accent near origin
    if theta < 1.2 * math.pi:
        c_blend = max(0.0, min(1.0, (1.2 * math.pi - theta) / (0.8 * math.pi)))
        r = r * (1.0 - 0.4 * c_blend) + 0.18 * c_blend
        g = g * (1.0 - 0.4 * c_blend) + 0.08 * c_blend
        b = b * (1.0 - 0.4 * c_blend) + 0.03 * c_blend

    return (r, g, b)


# ---------------------------------------------------------
# Parametric Shell Generation
# ---------------------------------------------------------
turns = 2.45
theta_min = 0.35 * math.pi
theta_max = theta_min + turns * 2.0 * math.pi
a = 0.065
b_growth = 0.170

n_rings = 240
n_pts = 64

bm = bmesh.new()

grid = []
vertex_colors_list = []

for i in range(n_rings + 1):
    u = i / n_rings
    
    # Smooth start taper near spiral origin to seal central coil smoothly
    taper = min(1.0, math.pow(u / 0.06, 0.75)) if u < 0.06 else 1.0

    ring_verts = []
    for j in range(n_pts):
        phi = (j / n_pts) * 2.0 * math.pi
        cos_p = math.cos(phi)
        sin_p = math.sin(phi)

        # Dynamic aperture rim shaping: lip bows gracefully into sinuses
        theta_end_phi = theta_max + (0.16 * cos_p - 0.08 * math.cos(2.0 * phi))
        theta = theta_min + u * (theta_end_phi - theta_min)

        r_center = a * math.exp(b_growth * theta)

        # Spiral center position in XZ plane
        cx = r_center * math.cos(theta)
        cz = r_center * math.sin(theta)
        cy = 0.0
        C = Vector((cx, cy, cz))

        # Tangent vector along spiral path
        dr_dtheta = b_growth * r_center
        dcx = dr_dtheta * math.cos(theta) - r_center * math.sin(theta)
        dcz = dr_dtheta * math.sin(theta) + r_center * math.cos(theta)
        T = Vector((dcx, 0.0, dcz)).normalized()

        # Local coordinate axes
        N_rad = Vector((math.cos(theta), 0.0, math.sin(theta)))
        B_lat = Vector((0.0, 1.0, 0.0))

        X_loc = (N_rad - (N_rad.dot(T)) * T).normalized()
        Y_loc = B_lat

        # Radii of cross-section
        R_x = 0.42 * r_center
        R_y = 0.34 * r_center

        # Cross-section profile (rounded outer keel, smooth indented inner wall)
        if cos_p >= -0.15:
            r_scale = 1.0 - 0.06 * math.cos(2.0 * phi)
        else:
            r_scale = 1.0 + 0.25 * (sin_p**2)

        px = R_x * cos_p * r_scale * taper
        py = R_y * sin_p * (1.0 + 0.10 * cos_p) * taper

        # Fine surface growth ridges
        disp = 0.004 * r_center * math.sin(56.0 * (theta + 0.3 * cos_p))

        pos = C + (px + disp * cos_p) * X_loc + (py + disp * sin_p) * Y_loc

        v = bm.verts.new(pos)
        ring_verts.append(v)

        col = compute_nautilus_color(theta, phi, theta_max)
        vertex_colors_list.append(col)

    grid.append(ring_verts)

# Cap the inner tip (ring 0) smoothly with a central vertex
r0_center = a * math.exp(b_growth * theta_min)
center_0 = Vector((r0_center * math.cos(theta_min), 0.0, r0_center * math.sin(theta_min)))
v_start_cap = bm.verts.new(center_0)
vertex_colors_list.append(compute_nautilus_color(theta_min, 0.0, theta_max))

for j in range(n_pts):
    v1 = grid[0][j]
    v2 = grid[0][(j + 1) % n_pts]
    bm.faces.new((v_start_cap, v2, v1))

# Create continuous tube quads across spiral whorls
for i in range(n_rings):
    for j in range(n_pts):
        v1 = grid[i][j]
        v2 = grid[i + 1][j]
        v3 = grid[i + 1][(j + 1) % n_pts]
        v4 = grid[i][(j + 1) % n_pts]
        bm.faces.new((v1, v2, v3, v4))

# ---------------------------------------------------------
# Create Mesh Object
# ---------------------------------------------------------
mesh = bpy.data.meshes.new("NautilusShellMesh")
bm.to_mesh(mesh)
bm.free()

obj = bpy.data.objects.new("NautilusShell", mesh)
bpy.context.collection.objects.link(obj)

# Assign Vertex Colors
color_layer = mesh.color_attributes.new(
    name="Col", type="FLOAT_COLOR", domain="POINT"
)
for i, col in enumerate(vertex_colors_list):
    color_layer.data[i].color = (col[0], col[1], col[2], 1.0)

# ---------------------------------------------------------
# Material Setup
# ---------------------------------------------------------
mat = bpy.data.materials.new(name="NautilusMaterial")
mat.use_nodes = True
nodes = mat.node_tree.nodes
links = mat.node_tree.links
nodes.clear()

output_node = nodes.new(type="ShaderNodeOutputMaterial")
principled = nodes.new(type="ShaderNodeBsdfPrincipled")

attr_node = nodes.new(type="ShaderNodeAttribute")
attr_node.attribute_name = "Col"

noise_node = nodes.new(type="ShaderNodeTexNoise")
noise_node.inputs["Scale"].default_value = 50.0
noise_node.inputs["Detail"].default_value = 3.0

bump_node = nodes.new(type="ShaderNodeBump")
bump_node.inputs["Strength"].default_value = 0.02

# Connect material nodes
links.new(attr_node.outputs["Color"], principled.inputs["Base Color"])
links.new(noise_node.outputs["Factor"], bump_node.inputs["Height"])
links.new(bump_node.outputs["Normal"], principled.inputs["Normal"])
links.new(principled.outputs["BSDF"], output_node.inputs["Surface"])

principled.inputs["Roughness"].default_value = 0.28

obj.data.materials.append(mat)

# ---------------------------------------------------------
# Modifiers & Smoothing
# ---------------------------------------------------------
bpy.context.view_layer.objects.active = obj
obj.select_set(True)

bpy.ops.object.shade_smooth()

# Solidify modifier generates physical thickness & a smooth hollow aperture lip
solid_mod = obj.modifiers.new(name="Solidify", type="SOLIDIFY")
solid_mod.thickness = 0.012
solid_mod.offset = -1.0
solid_mod.use_rim = True
solid_mod.use_even_offset = True

# Subdivision modifier for organic curvature
subsurf_mod = obj.modifiers.new(name="Subsurf", type="SUBSURF")
subsurf_mod.levels = 1
subsurf_mod.render_levels = 2

# ---------------------------------------------------------
# Centering and Framing
# ---------------------------------------------------------
bpy.context.view_layer.update()
bbox = [obj.matrix_world @ Vector(b) for b in obj.bound_box]
center = sum(bbox, Vector()) / 8.0

for v in mesh.vertices:
    v.co -= center

mesh.update()
obj.location = (0, 0, 0)
obj.rotation_euler = (0.0, 0.0, math.radians(-15.0))
