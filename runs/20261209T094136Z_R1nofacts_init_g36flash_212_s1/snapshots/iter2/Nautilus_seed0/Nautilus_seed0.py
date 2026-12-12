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
    cos_2p = math.cos(2.0 * phi)

    # Chevron wave shift: stripes bow backward on outer keel (phi=0)
    wave_shift = 0.38 * cos_p - 0.15 * cos_2p
    th_w = theta + wave_shift

    # Stripe frequency along the spiral
    freq = 6.2
    wiggles = 0.12 * math.sin(2.5 * theta) + 0.06 * math.sin(5.1 * theta)

    stripe_val = math.sin(freq * th_w + wiggles)
    stripe_val2 = math.sin(freq * 2.0 * th_w + wiggles * 1.4)
    combined = 0.72 * stripe_val + 0.28 * stripe_val2

    # Section mask: stripes are strong on outer keel and sides, fade toward inner wall
    sec_mask = max(0.0, min(1.0, 0.5 + 0.65 * cos_p))

    # Aperture mask: newest shell growth near aperture is pure cream
    aperture_dist = theta_max - theta
    aperture_mask = max(0.0, min(1.0, aperture_dist / (0.75 * math.pi)))

    # Deep center fade
    center_mask = max(0.0, min(1.0, (theta - 0.8) / (1.5 * math.pi)))

    total_mask = sec_mask * aperture_mask * center_mask

    # Map combined wave to [0, 1]
    norm_val = 0.5 + 0.5 * combined
    stripe_factor = max(0.0, min(1.0, (norm_val - 0.42) / 0.25)) * total_mask

    # Color Palette: Ivory cream, Chestnut brown, Warm transition
    if stripe_factor < 0.15:
        r = 0.93 - 0.03 * (1.0 - sec_mask)
        g = 0.89 - 0.03 * (1.0 - sec_mask)
        b = 0.81 - 0.03 * (1.0 - sec_mask)
    elif stripe_factor > 0.7:
        t_b = (stripe_factor - 0.7) / 0.3
        r = 0.50 * (1.0 - t_b) + 0.25 * t_b
        g = 0.18 * (1.0 - t_b) + 0.07 * t_b
        b = 0.06 * (1.0 - t_b) + 0.02 * t_b
    else:
        t_m = (stripe_factor - 0.15) / 0.55
        r = 0.93 * (1.0 - t_m) + 0.50 * t_m
        g = 0.89 * (1.0 - t_m) + 0.18 * t_m
        b = 0.81 * (1.0 - t_m) + 0.06 * t_m

    return (r, g, b)


# ---------------------------------------------------------
# Build Nautilus Mesh (Involute Coiled Geometry)
# ---------------------------------------------------------
turns = 2.5
theta_min = 0.3 * math.pi
theta_max = theta_min + turns * 2.0 * math.pi
a = 0.075
b_growth = 0.172

n_rings = 240
n_pts = 64

bm = bmesh.new()

grid = []
vertex_params = []

for i in range(n_rings + 1):
    u = i / n_rings
    theta = theta_min + u * (theta_max - theta_min)

    # Smooth non-zero taper at inner origin to prevent zero-area degenerate faces
    if u < 0.08:
        t_val = u / 0.08
        taper = 0.08 + 0.92 * (t_val * t_val * (3.0 - 2.0 * t_val))
    else:
        taper = 1.0

    r_center = a * math.exp(b_growth * theta)

    # Center position in XZ plane
    cx = r_center * math.cos(theta)
    cz = r_center * math.sin(theta)
    cy = 0.0
    C = Vector((cx, cy, cz))

    # Tangent vector in XZ plane
    dr_dtheta = b_growth * r_center
    dcx = dr_dtheta * math.cos(theta) - r_center * math.sin(theta)
    dcz = dr_dtheta * math.sin(theta) + r_center * math.cos(theta)
    T = Vector((dcx, 0.0, dcz)).normalized()

    # Normal (radial outward) & Binormal (lateral Y)
    N_rad = Vector((math.cos(theta), 0.0, math.sin(theta)))
    B_lat = Vector((0.0, 1.0, 0.0))

    # Cross-section local axes
    X_loc = (N_rad - (N_rad.dot(T)) * T).normalized()
    Y_loc = B_lat

    ring_verts = []
    for j in range(n_pts):
        phi = (j / n_pts) * 2.0 * math.pi
        cos_p = math.cos(phi)
        sin_p = math.sin(phi)

        # Involute cross-section: inner wall (phi=pi) extends deep inward (-0.71*r_center)
        # to tightly contact and overlap previous whorls without hollow gaps.
        px = r_center * taper * (0.555 * cos_p - 0.095 - 0.06 * math.cos(2.0 * phi))
        py = r_center * taper * 0.38 * sin_p * (1.0 - 0.18 * cos_p)

        # Fine growth line ripples
        th_eff = theta + 0.35 * cos_p - 0.12 * math.cos(2.0 * phi)
        disp = 0.003 * r_center * math.sin(48.0 * th_eff)

        # Final 3D position
        pos = C + (px + disp * cos_p) * X_loc + (py + disp * sin_p) * Y_loc

        v = bm.verts.new(pos)
        ring_verts.append(v)
        vertex_params.append((theta, phi))

    grid.append(ring_verts)

# Create shell surface quads
for i in range(n_rings):
    for j in range(n_pts):
        v1 = grid[i][j]
        v2 = grid[i + 1][j]
        v3 = grid[i + 1][(j + 1) % n_pts]
        v4 = grid[i][(j + 1) % n_pts]
        bm.faces.new((v1, v2, v3, v4))

# Clean end-cap cap for spiral center (prevents pinched/floating mesh artifacts)
r_start = a * math.exp(b_growth * theta_min)
cx_start = r_start * math.cos(theta_min)
cz_start = r_start * math.sin(theta_min)
dr_start = b_growth * r_start
dcx_s = dr_start * math.cos(theta_min) - r_start * math.sin(theta_min)
dcz_s = dr_start * math.sin(theta_min) + r_start * math.cos(theta_min)
T_start = Vector((dcx_s, 0.0, dcz_s)).normalized()

cap_pos = Vector((cx_start, 0.0, cz_start)) - T_start * (0.04 * r_start)
v_start = bm.verts.new(cap_pos)
vertex_params.append((theta_min, 0.0))

for j in range(n_pts):
    v1 = grid[0][(j + 1) % n_pts]
    v2 = grid[0][j]
    bm.faces.new((v1, v2, v_start))

# Ensure all normals are consistently oriented
bmesh.ops.recalc_face_normals(bm, faces=bm.faces)

# Create Mesh object
mesh = bpy.data.meshes.new("NautilusShellMesh")
bm.to_mesh(mesh)
bm.free()

obj = bpy.data.objects.new("NautilusShell", mesh)
bpy.context.collection.objects.link(obj)

# ---------------------------------------------------------
# Set Vertex Colors
# ---------------------------------------------------------
color_layer = mesh.color_attributes.new(
    name="Col", type="FLOAT_COLOR", domain="POINT"
)

for i, (th, ph) in enumerate(vertex_params):
    col = compute_nautilus_color(th, ph, theta_max)
    color_layer.data[i].color = (col[0], col[1], col[2], 1.0)

# ---------------------------------------------------------
# Create & Assign Material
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
noise_node.inputs["Scale"].default_value = 45.0
noise_node.inputs["Detail"].default_value = 3.0

bump_node = nodes.new(type="ShaderNodeBump")
bump_node.inputs["Strength"].default_value = 0.025

# Connect material graph
links.new(attr_node.outputs["Color"], principled.inputs["Base Color"])
links.new(noise_node.outputs["Factor"], bump_node.inputs["Height"])
links.new(bump_node.outputs["Normal"], principled.inputs["Normal"])
links.new(principled.outputs["BSDF"], output_node.inputs["Surface"])

principled.inputs["Roughness"].default_value = 0.32

obj.data.materials.append(mat)

# ---------------------------------------------------------
# Add Modifiers & Smooth Shading
# ---------------------------------------------------------
bpy.context.view_layer.objects.active = obj
obj.select_set(True)

# Smooth shading
bpy.ops.object.shade_smooth()

# Solidify modifier for physical shell wall thickness
solid_mod = obj.modifiers.new(name="Solidify", type="SOLIDIFY")
solid_mod.thickness = 0.010
solid_mod.offset = -1.0
solid_mod.use_even_offset = True

# Subdivision modifier for smooth organic surface
subsurf_mod = obj.modifiers.new(name="Subsurf", type="SUBSURF")
subsurf_mod.levels = 1
subsurf_mod.render_levels = 2

# ---------------------------------------------------------
# Center Object at Origin
# ---------------------------------------------------------
bpy.context.view_layer.update()
bbox = [obj.matrix_world @ Vector(b) for b in obj.bound_box]
center = sum(bbox, Vector()) / 8.0

# Shift geometry to origin
for v in mesh.vertices:
    v.co -= center

mesh.update()
obj.location = (0, 0, 0)
obj.rotation_euler = (0.0, 0.0, math.radians(-15.0))
