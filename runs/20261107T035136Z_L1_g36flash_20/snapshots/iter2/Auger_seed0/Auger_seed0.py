import math
import bmesh
import bpy
from mathutils import Vector

# 1. Clear existing scene objects
bpy.ops.object.select_all(action="SELECT")
bpy.ops.object.delete(confirm=False)

# 2. Parameters for Auger Shell (Terebra)
num_turns = 14.0
u_max = num_turns * 2.0 * math.pi
Nu = 400  # Resolution along spiral length
Nv = 32   # Resolution around whorl section

total_height = 10.0
base_radius = 1.2
taper_pow = 0.88
dz_per_turn = total_height / num_turns

verts = []
faces = []

# 3. Generate vertices for continuous auger shell geometry
for i in range(Nu + 1):
    t = i / Nu  # Parameter from 0 (aperture base) to 1 (apex tip)
    u = t * u_max
    s = max(0.0, 1.0 - t) ** taper_pow

    # Radii calibration for continuous body
    r_outer = base_radius * s
    r_suture = 0.72 * r_outer
    r_columella = 0.15 * r_outer

    z_center = total_height * t

    # Ribs & surface details fading near tip
    tip_fade = min(1.0, (1.0 - t) / 0.05)
    num_ribs = 16.0

    # Aperture sculpting factor for lowest portion
    aperture_blend = max(0.0, 1.0 - t / 0.08)

    for j in range(Nv):
        v = (j / Nv) * 2.0 * math.pi
        cos_v = math.cos(v)
        sin_v = math.sin(v)

        # Cross-section radial profile
        if cos_v >= 0:
            # Outer whorl face
            whorl_profile = math.pow(cos_v, 1.1)
            r_val = r_suture + (r_outer - r_suture) * whorl_profile
        else:
            # Inner columella side
            inner_profile = math.pow(-cos_v, 1.25)
            r_val = r_suture + (r_columella - r_suture) * inner_profile

        # Vertical profile offset spanning turn step
        z_offset = 0.45 * dz_per_turn * s * sin_v

        # --- Surface Details ---
        # 1. Axial ridges / growth costae
        rib_phase = num_ribs * t * num_turns + 0.3 * sin_v
        rib_mask = max(0.0, cos_v) ** 1.5
        rib_disp = 0.035 * s * rib_mask * (math.cos(rib_phase) ** 3) * tip_fade

        # 2. Fine spiral cords
        spiral_cords = 0.007 * s * math.sin(10.0 * v) * max(0.0, cos_v) * tip_fade

        r_val += (rib_disp + spiral_cords)
        r_val = max(0.01, r_val)

        # --- Aperture sculpting at base ---
        if aperture_blend > 0:
            if cos_v > 0:
                r_val += 0.25 * base_radius * aperture_blend * (cos_v ** 0.8)
            if sin_v < -0.2:
                z_offset -= 0.30 * dz_per_turn * aperture_blend * (-sin_v)

        # Cylindrical to Cartesian coordinates
        x = r_val * math.cos(u)
        y = r_val * math.sin(u)
        z = z_center + z_offset

        verts.append((x, y, z))

# Add pointed apex tip vertex
apex_z = total_height + 0.05
verts.append((0.0, 0.0, apex_z))
apex_idx = len(verts) - 1

# Quad faces for spiraling shell body
for i in range(Nu):
    for j in range(Nv):
        next_j = (j + 1) % Nv
        v1 = i * Nv + j
        v2 = i * Nv + next_j
        v3 = (i + 1) * Nv + next_j
        v4 = (i + 1) * Nv + j
        faces.append([v1, v2, v3, v4])

# Triangle fan at pointed tip
last_row = Nu * Nv
for j in range(Nv):
    next_j = (j + 1) % Nv
    faces.append([last_row + j, last_row + next_j, apex_idx])

# 4. Construct mesh in BMesh
mesh = bpy.data.meshes.new("AugerShellMesh")
mesh.from_pydata(verts, [], faces)
mesh.update()

bm = bmesh.new()
bm.from_mesh(mesh)

# Recalculate face normals outward
bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
bm.normal_update()

bm.to_mesh(mesh)
bm.free()

# 5. Create Object and Apply Modifiers
shell_obj = bpy.data.objects.new("AugerShell", mesh)
bpy.context.collection.objects.link(shell_obj)
bpy.context.view_layer.objects.active = shell_obj
shell_obj.select_set(True)

# Set smooth shading
bpy.ops.object.shade_smooth()

# Add Solidify modifier for realistic shell wall thickness
solid_mod = shell_obj.modifiers.new(name="Solidify", type='SOLIDIFY')
solid_mod.thickness = 0.03
solid_mod.offset = -1.0

# Add Subsurf modifier for high-quality smooth geometry
subsurf_mod = shell_obj.modifiers.new(name="Subsurf", type='SUBSURF')
subsurf_mod.levels = 2
subsurf_mod.render_levels = 2

# 6. Orient and center object at origin for presentation
shell_obj.rotation_euler = (math.radians(25), math.radians(-35), math.radians(45))
bpy.context.view_layer.update()

bbox = [shell_obj.matrix_world @ Vector(corner) for corner in shell_obj.bound_box]
centroid = sum(bbox, Vector()) / len(bbox)
shell_obj.location = shell_obj.location - centroid
