import math
import bmesh
import bpy
from mathutils import Vector

# Clear existing objects in the scene
bpy.ops.object.select_all(action="SELECT")
bpy.ops.object.delete(confirm=False)

# Create a new BMesh for the Auger Shell
bm = bmesh.new()

# Grid resolution for parametric shell surface
Nu = 400  # Longitudinal steps along spiral
Nv = 36  # Circumferential steps around whorl tube

N_turns = 14.0  # Number of spiral whorls
H_total = 9.0  # Total height of the shell
R_base = 1.05  # Maximum radius at the base

grid_data = []

for i in range(Nu):
    u = i / (Nu - 1)  # 0 (apex tip) to 1 (base aperture)
    u_eff = max(0.005, u)

    # Spiral rotation angle (tapering towards top)
    theta = 2.0 * math.pi * N_turns * (u_eff**0.92)

    # Centerline path of the whorl spiral
    Rc = R_base * (u_eff**1.12)
    Zc = H_total * (1.0 - u_eff**0.88)

    # Local whorl cross-section radii
    rz = 0.54 * (H_total / N_turns) * (u_eff**0.82)
    rr = 0.46 * Rc + 0.08 * (u_eff**0.82)

    row = []
    for j in range(Nv):
        v = j / Nv
        phi = 2.0 * math.pi * v

        # Suture groove dipping profile between whorls
        suture = 1.0 - 0.24 * (math.sin(phi) ** 4)

        # Subsutural band (characteristic raised shoulder of auger shells)
        d_sub = phi - (math.pi * 0.32)
        sub_band = 0.09 * math.exp(-18.0 * d_sub * d_sub)

        # Axial ribs (wavy vertical ridges across whorls)
        N_ribs = 22
        rib_phase = N_ribs * theta + 2.2 * math.sin(phi)
        rib_mask = max(0.0, math.cos(phi))  # Outer facing surface
        rib_disp = 0.038 * rr * math.cos(rib_phase) * rib_mask

        # Fine spiral striae / grooves
        spiral_disp = 0.014 * rr * math.sin(7.0 * phi) * rib_mask

        # Total profile radius modulation
        r_eff = rr * suture + sub_band * rr + rib_disp + spiral_disp

        # Local cross-section coordinates
        dx_loc = r_eff * math.cos(phi)
        dz_loc = rz * math.sin(phi)

        cos_t = math.cos(theta)
        sin_t = math.sin(theta)

        # Global 3D position
        x = (Rc + dx_loc) * cos_t
        y = (Rc + dx_loc) * sin_t
        z = Zc + dz_loc

        # Clamp inner boundary to construct a solid columella pillar
        r_xy = math.sqrt(x * x + y * y)
        r_col = 0.14 * Rc
        if r_xy < r_col and math.cos(phi) < 0:
            factor = r_col / max(1e-5, r_xy)
            x *= factor
            y *= factor

        # Smooth sharp taper at apex tip
        if u < 0.025:
            t_apex = u / 0.025
            x *= t_apex
            y *= t_apex
            z = H_total * (1.0 - t_apex) + z * t_apex

        # Flare outward at the aperture outer lip
        if u > 0.94:
            flare = 1.0 + 0.25 * ((u - 0.94) / 0.06) ** 2 * max(
                0.0, math.cos(phi - 0.2)
            )
            x *= flare
            y *= flare

        v_obj = bm.verts.new((x, y, z))
        row.append((v_obj, u, phi, theta))

    grid_data.append(row)

# Create quad faces across the parametric grid
for i in range(Nu - 1):
    for j in range(Nv):
        j_next = (j + 1) % Nv
        v0 = grid_data[i][j][0]
        v1 = grid_data[i + 1][j][0]
        v2 = grid_data[i + 1][j_next][0]
        v3 = grid_data[i][j_next][0]
        bm.faces.new((v0, v3, v2, v1))

# Close apex tip with a triangle fan
v_apex = bm.verts.new((0.0, 0.0, H_total))
for j in range(Nv):
    j_next = (j + 1) % Nv
    v0 = grid_data[0][j][0]
    v1 = grid_data[0][j_next][0]
    bm.faces.new((v_apex, v0, v1))

# Close bottom aperture inner base
v_bottom_center = bm.verts.new((0.0, 0.0, grid_data[-1][0][0].co.z))
for j in range(Nv):
    j_next = (j + 1) % Nv
    v0 = grid_data[-1][j][0]
    v1 = grid_data[-1][j_next][0]
    bm.faces.new((v_bottom_center, v1, v0))

# Convert BMesh to Mesh Object
mesh = bpy.data.meshes.new("AugerShellMesh")
bm.to_mesh(mesh)
bm.free()

obj = bpy.data.objects.new("AugerShell", mesh)
bpy.context.collection.objects.link(obj)

# Smooth shading setup
bpy.context.view_layer.objects.active = obj
obj.select_set(True)
bpy.ops.object.mode_set(mode="EDIT")
bpy.ops.mesh.select_all(action="SELECT")
bpy.ops.mesh.normals_make_consistent(inside=False)
bpy.ops.object.mode_set(mode="OBJECT")

for poly in mesh.polygons:
    poly.use_smooth = True

# Create Vertex Color attribute for brown-and-cream wavy growth patterns
color_attr = mesh.color_attributes.new(
    name="ShellPattern", type="FLOAT_COLOR", domain="CORNER"
)

cream = Vector((0.92, 0.86, 0.74, 1.0))
brown_dark = Vector((0.28, 0.15, 0.07, 1.0))
brown_med = Vector((0.58, 0.38, 0.22, 1.0))

# Assign vertex colors following spiral growth lines and axial wavy patterns
for poly in mesh.polygons:
    for loop_idx in poly.loop_indices:
        vert_idx = mesh.loops[loop_idx].vertex_index
        pos = mesh.vertices[vert_idx].co

        z_norm = max(0.0, min(1.0, pos.z / H_total))
        ang = math.atan2(pos.y, pos.x)

        # Wavy axial flammules (brown growth stripes)
        S = (1.0 - z_norm) * N_turns * 2.0 * math.pi
        w1 = math.sin(22.0 * ang + 2.5 * math.cos(S) + 6.0 * z_norm)
        w2 = math.sin(11.0 * ang - 4.0 * z_norm)
        flammule = max(0.0, w1 * 0.65 + w2 * 0.35)
        flammule = flammule**2.2

        # Subsutural spots along spiral line
        phase_suture = (S - ang) % (2.0 * math.pi)
        spot_dist = abs(phase_suture - 1.2)
        spot = math.exp(-12.0 * spot_dist * spot_dist) * max(
            0.0, math.cos(22.0 * ang)
        )

        t_brown = max(0.0, min(1.0, flammule * 0.85 + spot * 0.6))

        if t_brown > 0.5:
            col = brown_dark.lerp(brown_med, (t_brown - 0.5) * 2.0)
        else:
            col = cream.lerp(brown_med, t_brown * 2.0)

        color_attr.data[loop_idx].color = (col.x, col.y, col.z, col.w)

# Create material rendering procedural color attributes
mat = bpy.data.materials.new(name="AugerShellMaterial")
mat.use_nodes = True
nodes = mat.node_tree.nodes
links = mat.node_tree.links

nodes.clear()

node_output = nodes.new(type="ShaderNodeOutputMaterial")
node_output.location = (400, 0)

node_bsdf = nodes.new(type="ShaderNodeBsdfPrincipled")
node_bsdf.location = (100, 0)

node_vcol = nodes.new(type="ShaderNodeColorAttribute")
node_vcol.layer_name = "ShellPattern"
node_vcol.location = (-200, 0)

links.new(node_vcol.outputs["Color"], node_bsdf.inputs["Base Color"])

if "Roughness" in node_bsdf.inputs:
    node_bsdf.inputs["Roughness"].default_value = 0.25
if "Subsurface Weight" in node_bsdf.inputs:
    node_bsdf.inputs["Subsurface Weight"].default_value = 0.06

links.new(node_bsdf.outputs["BSDF"], node_output.inputs["Surface"])

obj.data.materials.append(mat)

# Add Subdivision Surface Modifier for smooth organic curvature
subd_mod = obj.modifiers.new(name="Subdivision", type="SUBSURF")
subd_mod.levels = 2
subd_mod.render_levels = 2

# Position shell in a classic 3/4 perspective presentation pose
obj.rotation_euler = (math.radians(68), math.radians(12), math.radians(38))
bpy.ops.object.origin_set(type="ORIGIN_GEOMETRY", center="BOUNDS")
obj.location = (0, 0, 0)
