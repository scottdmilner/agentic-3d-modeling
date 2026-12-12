import math
import bmesh
import bpy
from mathutils import Vector


def smoothstep(e0, e1, x):
    t = max(0.0, min(1.0, (x - e0) / (e1 - e0)))
    return t * t * (3.0 - 2.0 * t)


# Clear existing objects in the scene
bpy.ops.object.select_all(action="SELECT")
bpy.ops.object.delete(confirm=False)

# Create a new BMesh for the Auger Shell
bm = bmesh.new()

# Grid resolution for parametric shell surface
Nu = 320  # Steps along spiral growth
Nv = 28   # Steps around tube cross-section

N_turns = 14.0  # Number of spiral whorls
H_total = 9.0   # Total height of the shell
R_base = 1.15   # Maximum radius at the base

grid_data = []

for i in range(Nu):
    u = i / (Nu - 1)  # 0 (apex tip) to 1 (base aperture)

    theta = 2.0 * math.pi * N_turns * u
    Rc = R_base * u
    Zc = H_total * (1.0 - u)

    # Cross-section radii
    rz = 0.50 * (H_total / N_turns) * u
    rr = 0.42 * Rc

    # Fade out surface noise and ribs near apex tip
    apex_fade = smoothstep(0.02, 0.15, u)

    row = []
    for j in range(Nv):
        v_param = j / Nv
        phi = 2.0 * math.pi * v_param

        # Suture groove dipping profile between whorls
        suture = 1.0 - 0.22 * (math.sin(phi - 0.2) ** 4) * apex_fade

        # Subsutural shoulder band
        d_sub = phi - (math.pi * 0.32)
        sub_band = 0.09 * math.exp(-15.0 * d_sub * d_sub) * apex_fade

        # Axial ribs (wavy vertical ridges across whorls)
        N_ribs = 20
        rib_phase = N_ribs * theta + 2.0 * math.sin(phi)
        rib_mask = max(0.0, math.cos(phi - 0.15))
        rib_disp = 0.038 * rr * math.cos(rib_phase) * rib_mask * apex_fade

        # Fine spiral striae
        spiral_disp = 0.012 * rr * math.sin(8.0 * phi) * rib_mask * apex_fade

        # Combined profile radius
        r_eff = rr * suture + sub_band * rr + rib_disp + spiral_disp

        # Aperture flaring and siphonal notch at base
        if u > 0.82:
            t_ap = (u - 0.82) / 0.18
            cos_p = math.cos(phi)
            sin_p = math.sin(phi)

            if cos_p > 0:
                flare = 1.0 + 0.35 * (t_ap**1.3) * (cos_p**1.2)
                r_eff *= flare

            if sin_p < 0:
                notch = (max(0.0, -sin_p) ** 2.0) * t_ap
                rz += 0.28 * rz * notch

        # Local cross-section coordinates
        dx_loc = r_eff * math.cos(phi)
        dz_loc = rz * math.sin(phi)

        cos_t = math.cos(theta)
        sin_t = math.sin(theta)

        # Global 3D position
        x = (Rc + dx_loc) * cos_t
        y = (Rc + dx_loc) * sin_t
        z = Zc + dz_loc

        # Inner columella boundary constraint
        r_xy = math.sqrt(x * x + y * y)
        r_col = 0.12 * Rc
        if r_xy < r_col and math.cos(phi) < 0:
            factor = r_col / max(1e-5, r_xy)
            x *= factor
            y *= factor

        v_obj = bm.verts.new((x, y, z))
        row.append(v_obj)

    grid_data.append(row)

# Create quad faces across the parametric grid
for i in range(Nu - 1):
    for j in range(Nv):
        j_next = (j + 1) % Nv
        v0 = grid_data[i][j]
        v1 = grid_data[i + 1][j]
        v2 = grid_data[i + 1][j_next]
        v3 = grid_data[i][j_next]
        bm.faces.new((v0, v1, v2, v3))

# Merge tip vertices at apex
bmesh.ops.remove_doubles(bm, verts=bm.verts[: Nv * 3], dist=0.01)

# Construct hollow aperture interior at base
outer_verts = grid_data[-1]
theta_base = 2.0 * math.pi * N_turns
P_center = Vector((R_base * math.cos(theta_base), R_base * math.sin(theta_base), 0.0))

rim_verts = []
throat_verts = []

for j in range(Nv):
    v_out = outer_verts[j]
    p_out = Vector(v_out.co)

    dir_in = P_center - p_out
    dir_in.z += 0.25 * R_base
    dir_in = dir_in.normalized()

    # Outer lip thickness
    p_rim = p_out + dir_in * (0.08 * R_base)
    v_rim = bm.verts.new(p_rim)
    rim_verts.append(v_rim)

    # Throat cavity wall
    p_throat = p_out + dir_in * (0.32 * R_base) + Vector((0, 0, 0.2 * R_base))
    v_throat = bm.verts.new(p_throat)
    throat_verts.append(v_throat)

# Lip rim faces
for j in range(Nv):
    j_next = (j + 1) % Nv
    v0 = outer_verts[j]
    v1 = outer_verts[j_next]
    v2 = rim_verts[j_next]
    v3 = rim_verts[j]
    bm.faces.new((v0, v1, v2, v3))

# Throat interior faces
for j in range(Nv):
    j_next = (j + 1) % Nv
    v0 = rim_verts[j]
    v1 = rim_verts[j_next]
    v2 = throat_verts[j_next]
    v3 = throat_verts[j]
    bm.faces.new((v0, v1, v2, v3))

# Deep throat inner cap
v_throat_cap = bm.verts.new(P_center + Vector((0, 0, 0.5 * R_base)))
for j in range(Nv):
    j_next = (j + 1) % Nv
    v0 = throat_verts[j]
    v1 = throat_verts[j_next]
    bm.faces.new((v_throat_cap, v1, v0))

# Orient face normals outward
try:
    bmesh.ops.orient_outwards(bm, faces=bm.faces)
except Exception:
    pass

for face in bm.faces:
    face.smooth = True

# Convert BMesh to Mesh Object
mesh = bpy.data.meshes.new("AugerShellMesh")
bm.to_mesh(mesh)
bm.free()

obj = bpy.data.objects.new("AugerShell", mesh)
bpy.context.collection.objects.link(obj)

# Create procedural material for brown-and-cream wavy growth lines
mat = bpy.data.materials.new(name="AugerShellMaterial")
mat.use_nodes = True
nodes = mat.node_tree.nodes
links = mat.node_tree.links
nodes.clear()

node_output = nodes.new(type="ShaderNodeOutputMaterial")
node_output.location = (600, 0)

node_bsdf = nodes.new(type="ShaderNodeBsdfPrincipled")
node_bsdf.location = (300, 0)
if "Roughness" in node_bsdf.inputs:
    node_bsdf.inputs["Roughness"].default_value = 0.25

node_tex_coord = nodes.new(type="ShaderNodeTexCoord")
node_tex_coord.location = (-700, 0)

node_mapping = nodes.new(type="ShaderNodeMapping")
node_mapping.location = (-500, 0)
node_mapping.inputs["Scale"].default_value = (1.5, 1.5, 4.0)

node_wave = nodes.new(type="ShaderNodeTexWave")
node_wave.location = (-280, 0)
node_wave.wave_type = "RINGS"
node_wave.rings_direction = "Z"
node_wave.inputs["Scale"].default_value = 2.0
node_wave.inputs["Distortion"].default_value = 5.0
node_wave.inputs["Detail"].default_value = 4.0
node_wave.inputs["Detail Roughness"].default_value = 0.6

node_ramp = nodes.new(type="ShaderNodeValToRGB")
node_ramp.location = (0, 0)
elements = node_ramp.color_ramp.elements
elements[0].position = 0.2
elements[0].color = (0.93, 0.86, 0.75, 1.0)  # Cream
elements.new(0.6)
elements[1].position = 0.6
elements[1].color = (0.52, 0.32, 0.16, 1.0)  # Medium Brown
elements.new(0.85)
elements[2].position = 0.85
elements[2].color = (0.24, 0.11, 0.04, 1.0)  # Dark Brown

links.new(node_tex_coord.outputs["Object"], node_mapping.inputs["Vector"])
links.new(node_mapping.outputs["Vector"], node_wave.inputs["Vector"])
links.new(node_wave.outputs[0], node_ramp.inputs["Fac"])
links.new(node_ramp.outputs["Color"], node_bsdf.inputs["Base Color"])
links.new(node_bsdf.outputs["BSDF"], node_output.inputs["Surface"])

obj.data.materials.append(mat)

# Add Subdivision Surface Modifier for organic curvature
subd_mod = obj.modifiers.new(name="Subdivision", type="SUBSURF")
subd_mod.levels = 2
subd_mod.render_levels = 2

# Orient shell into three-quarter perspective presentation at origin
obj.rotation_euler = (math.radians(70), math.radians(10), math.radians(35))
bpy.context.view_layer.objects.active = obj
obj.select_set(True)
bpy.ops.object.origin_set(type="ORIGIN_GEOMETRY", center="BOUNDS")
obj.location = (0, 0, 0)
