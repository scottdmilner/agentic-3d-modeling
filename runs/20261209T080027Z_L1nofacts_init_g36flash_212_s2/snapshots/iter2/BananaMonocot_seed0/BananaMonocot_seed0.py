import math
import bmesh
import bpy
from mathutils import Vector

# Clear existing scene objects
if bpy.context.object and bpy.context.object.mode != "OBJECT":
    bpy.ops.object.mode_set(mode="OBJECT")

bpy.ops.object.select_all(action="SELECT")
bpy.ops.object.delete(use_global=False)


def create_material(name, base_color, roughness=0.4):
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    bsdf = nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs["Base Color"].default_value = base_color
        bsdf.inputs["Roughness"].default_value = roughness
    return mat


# Create materials
mat_leaf = create_material("Banana_Leaf_Mat", (0.11, 0.38, 0.08, 1.0), 0.35)
mat_stem = create_material("Banana_Stem_Mat", (0.26, 0.42, 0.12, 1.0), 0.50)
mat_cigar = create_material("Banana_Cigar_Mat", (0.30, 0.56, 0.10, 1.0), 0.30)

# Create main object
mesh = bpy.data.meshes.new("BananaPlantMesh")
obj = bpy.data.objects.new("BananaPlant", mesh)
bpy.context.collection.objects.link(obj)

obj.data.materials.append(mat_leaf)  # Slot 0
obj.data.materials.append(mat_stem)  # Slot 1
obj.data.materials.append(mat_cigar)  # Slot 2

bm = bmesh.new()


# -------------------------------------------------------------------
# 1. Pseudostem (Stalk) Generator
# -------------------------------------------------------------------
def build_pseudostem(bm, height=1.90, base_r=0.18, top_r=0.085, n_rings=36, n_rad=24):
    ring_verts = []

    for i in range(n_rings + 1):
        t = i / n_rings
        z = t * height

        # Root collar flare at ground level
        if t < 0.15:
            flare = 1.0 + 0.55 * ((1.0 - t / 0.15) ** 2.2)
        else:
            flare = 1.0

        r_curr = (base_r + (top_r - base_r) * t) * flare

        row = []
        for j in range(n_rad):
            angle = (2.0 * math.pi * j) / n_rad

            # Fibrous overlapping sheath ridges along pseudostem body
            ripple = (
                0.045 * math.sin(z * 9.0 + angle * 2.0)
                + 0.02 * math.cos(angle * 3.0 + z * 6.0)
                + 0.015 * math.sin(z * 24.0)
            )

            r_final = r_curr * (1.0 + ripple)
            x = r_final * math.cos(angle)
            y = r_final * math.sin(angle)

            v = bm.verts.new(Vector((x, y, z)))
            row.append(v)
        ring_verts.append(row)

    # Quad faces along pseudostem trunk
    for i in range(n_rings):
        for j in range(n_rad):
            j_next = (j + 1) % n_rad
            v1 = ring_verts[i][j]
            v2 = ring_verts[i + 1][j]
            v3 = ring_verts[i + 1][j_next]
            v4 = ring_verts[i][j_next]
            face = bm.faces.new((v1, v2, v3, v4))
            face.material_index = 1  # Stem material

    # Base cap at z=0
    bottom_center = bm.verts.new(Vector((0, 0, 0)))
    for j in range(n_rad):
        j_next = (j + 1) % n_rad
        face = bm.faces.new(
            (bottom_center, ring_verts[0][j_next], ring_verts[0][j])
        )
        face.material_index = 1


# -------------------------------------------------------------------
# 2. Broad Banana Leaf Generator (Flared Petiole + Paddle Blade + Droop)
# -------------------------------------------------------------------
def build_leaf(
    bm,
    attach_pos,
    azimuth_deg,
    elevation_deg,
    droop_factor,
    petiole_len,
    blade_len,
    blade_width,
    wave_phase=0.0,
):
    azimuth = math.radians(azimuth_deg)

    Nu = 36  # Lengthwise resolution
    Nv = 16  # Crosswise resolution

    L_total = petiole_len + blade_len

    # Spine trajectory with natural arching droop
    spine_pts = []
    spine_tangents = []

    curr_p = Vector(attach_pos)
    ds = L_total / Nu

    for i in range(Nu + 1):
        t = i / Nu

        # Angle starts high near stalk, arches outward and curves down towards leaf tip
        ang_deg = elevation_deg - (55.0 + 40.0 * droop_factor) * (t**1.4)
        ang = math.radians(ang_deg)

        dir_v = Vector(
            (
                math.cos(ang) * math.cos(azimuth),
                math.cos(ang) * math.sin(azimuth),
                math.sin(ang),
            )
        )

        spine_pts.append(curr_p.copy())
        spine_tangents.append(dir_v)
        curr_p += dir_v * ds

    grid_verts = []

    for i in range(Nu + 1):
        s = (i / Nu) * L_total
        p_mid = spine_pts[i]
        tang = spine_tangents[i]

        up_ref = Vector((0, 0, 1))
        binormal = tang.cross(up_ref)
        if binormal.length < 1e-4:
            binormal = Vector((-math.sin(azimuth), math.cos(azimuth), 0))
        else:
            binormal.normalize()

        normal = binormal.cross(tang).normalized()

        is_blade = s > petiole_len
        if not is_blade:
            t_pet = s / max(petiole_len, 1e-4)
            t_pet = max(0.0, min(1.0, t_pet))

            # Thick petiole sheath base flaring wide to clasp around pseudostem
            w_curr = 0.26 * ((1.0 - t_pet) ** 1.8) + 0.11 * (t_pet**0.5)
            u_depth = 0.085 * (1.0 - 0.5 * t_pet)
            u_blade = 0.0
        else:
            u_blade = (s - petiole_len) / max(blade_len, 1e-4)
            u_blade = max(0.0, min(1.0, u_blade))

            # Iconic broad paddle shape for banana leaf
            sin_val = math.sin(math.pi * (u_blade**0.55))
            shape = max(0.0, sin_val) ** 0.45

            # Taper tip nicely at very apex
            if u_blade > 0.85:
                tip_t = (u_blade - 0.85) / 0.15
                shape *= 1.0 - (tip_t**2) * 0.82

            w_curr = blade_width * shape
            w_curr = max(w_curr, 0.015)

        row = []
        for j in range(Nv + 1):
            v = (j - Nv / 2.0) / (Nv / 2.0)  # -1.0 to +1.0

            if not is_blade:
                # Flared U-channel petiole clasping stem
                x_off = v * (w_curr / 2.0)
                z_off = u_depth * (v**2 - 1.0)
                pos = p_mid + binormal * x_off + normal * z_off
            else:
                # Deep central midrib V-fold flattening toward tip
                fold_angle = math.radians(38.0 * (1.0 - 0.68 * u_blade))
                x_off = v * (w_curr / 2.0) * math.cos(fold_angle)
                z_off = abs(v) * (w_curr / 2.0) * math.sin(fold_angle)

                # Heavy lower midrib keel
                if abs(v) < 0.12:
                    k_factor = 1.0 - (abs(v) / 0.12)
                    z_off -= 0.026 * k_factor * (1.0 - 0.7 * u_blade)

                # Transverse lateral vein ribbing along broad leaf
                rib = (
                    0.0045
                    * math.sin(u_blade * 135.0 + abs(v) * 4.0)
                    * (1.0 - 0.3 * u_blade)
                    * (1.0 - v**2)
                )

                # Subtle wavy margin frills on broad blade edge
                wave = (
                    0.038
                    * blade_width
                    * math.sin(u_blade * 20.0 + wave_phase)
                    * (u_blade**0.8)
                    * (abs(v) ** 1.8)
                )

                pos = p_mid + binormal * x_off + normal * (z_off + rib + wave)

            bm_v = bm.verts.new(pos)
            row.append(bm_v)

        grid_verts.append(row)

    # Face construction
    for i in range(Nu):
        for j in range(Nv):
            v1 = grid_verts[i][j]
            v2 = grid_verts[i + 1][j]
            v3 = grid_verts[i + 1][j + 1]
            v4 = grid_verts[i][j + 1]
            face = bm.faces.new((v1, v2, v3, v4))
            face.material_index = 0  # Leaf material


# -------------------------------------------------------------------
# 3. Emerging Leaf Shoot (Cigar Leaf) Generator
# -------------------------------------------------------------------
def build_cigar_leaf(
    bm,
    attach_pos,
    height=1.35,
    base_r=0.032,
    top_r=0.003,
    tilt_deg=6.0,
    azimuth_deg=50.0,
    unfurl=0.0,
):
    azimuth = math.radians(azimuth_deg)
    tilt = math.radians(tilt_deg)

    Nu = 24
    Nv = 16

    dir_v = Vector(
        (
            math.sin(tilt) * math.cos(azimuth),
            math.sin(tilt) * math.sin(azimuth),
            math.cos(tilt),
        )
    )

    curr_p = Vector(attach_pos)
    grid_verts = []

    for i in range(Nu + 1):
        t = i / Nu
        p_mid = curr_p + dir_v * (t * height)
        r_curr = base_r + (top_r - base_r) * t

        up_ref = Vector((0, 0, 1))
        binormal = dir_v.cross(up_ref)
        if binormal.length < 1e-4:
            binormal = Vector((-math.sin(azimuth), math.cos(azimuth), 0))
        else:
            binormal.normalize()
        normal = binormal.cross(dir_v).normalized()

        row = []
        max_angle = 2.0 * math.pi * (1.25 - 0.45 * unfurl * t)

        for j in range(Nv + 1):
            v_frac = j / Nv
            theta = v_frac * max_angle

            # Tight spiral roll cross-section
            r_spiral = r_curr * (1.0 - 0.22 * (v_frac**1.2))

            x_loc = r_spiral * math.cos(theta)
            y_loc = r_spiral * math.sin(theta)

            pos = p_mid + binormal * x_loc + normal * y_loc
            bm_v = bm.verts.new(pos)
            row.append(bm_v)

        grid_verts.append(row)

    for i in range(Nu):
        for j in range(Nv):
            v1 = grid_verts[i][j]
            v2 = grid_verts[i + 1][j]
            v3 = grid_verts[i + 1][j + 1]
            v4 = grid_verts[i][j + 1]
            face = bm.faces.new((v1, v2, v3, v4))
            face.material_index = 2  # Cigar leaf material


# -------------------------------------------------------------------
# Execute Procedural Assembly
# -------------------------------------------------------------------

# 1. Build Pseudostem
build_pseudostem(bm, height=1.90, base_r=0.18, top_r=0.085)

# 2. Build Broad Paddle Leaves in Phyllotactic Spiral (Golden Angle ~137.5 deg)
# Format: (attach_h, azimuth, elevation, droop, petiole_len, blade_len, blade_width, wave_phase)
leaves_data = [
    # Older, lower fronds: heavy outward arching, strong tip droop, broad paddle blades
    (0.95, 0.0, 16.0, 1.15, 0.42, 2.15, 1.05, 0.0),
    (1.08, 137.5, 24.0, 1.05, 0.45, 2.30, 1.12, 1.2),
    (1.20, 275.0, 32.0, 0.92, 0.48, 2.45, 1.20, 2.4),
    (1.32, 52.5, 40.0, 0.80, 0.52, 2.50, 1.22, 3.6),
    (1.43, 190.0, 48.0, 0.68, 0.52, 2.38, 1.16, 4.8),
    (1.54, 327.5, 56.0, 0.54, 0.50, 2.20, 1.08, 0.8),
    (1.64, 105.0, 64.0, 0.42, 0.45, 1.95, 0.96, 2.0),
    (1.72, 242.5, 72.0, 0.30, 0.40, 1.65, 0.84, 3.2),
    (1.78, 20.0, 80.0, 0.18, 0.35, 1.30, 0.70, 4.4),
]

for ldata in leaves_data:
    h, az, el, dr, p_len, b_len, b_w, w_phase = ldata
    r_attach = 0.18 + (0.085 - 0.18) * (h / 1.90)
    attach_p = Vector(
        (
            r_attach * math.cos(math.radians(az)),
            r_attach * math.sin(math.radians(az)),
            h,
        )
    )
    build_leaf(
        bm,
        attach_p,
        az,
        el,
        dr,
        p_len,
        b_len,
        b_w,
        wave_phase=w_phase,
    )

# 3. Build Central Emerging Cigar Leaves (Shoots)
cigar_attach1 = Vector((0.0, 0.0, 1.85))
build_cigar_leaf(
    bm,
    cigar_attach1,
    height=1.40,
    base_r=0.032,
    top_r=0.002,
    tilt_deg=5.0,
    azimuth_deg=60.0,
    unfurl=0.0,
)

cigar_attach2 = Vector((0.015, -0.01, 1.80))
build_cigar_leaf(
    bm,
    cigar_attach2,
    height=1.10,
    base_r=0.028,
    top_r=0.005,
    tilt_deg=14.0,
    azimuth_deg=210.0,
    unfurl=0.40,
)

# Set smooth shading on all faces
for face in bm.faces:
    face.smooth = True

# Convert BMESH to Mesh Object
bm.to_mesh(mesh)
bm.free()

# Apply Modifiers for Surface Smoothness & Solid Depth
mod_solid = obj.modifiers.new(name="Solidify", type="SOLIDIFY")
mod_solid.thickness = 0.003
mod_solid.offset = 0.0

mod_sub = obj.modifiers.new(name="Subsurf", type="SUBSURF")
mod_sub.levels = 1
mod_sub.render_levels = 2

# Position object cleanly at origin
obj.location = (0, 0, 0)
