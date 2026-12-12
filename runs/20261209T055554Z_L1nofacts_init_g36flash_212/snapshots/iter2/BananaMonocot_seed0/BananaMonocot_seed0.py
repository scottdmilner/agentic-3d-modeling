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
mat_leaf = create_material("Banana_Leaf_Mat", (0.10, 0.36, 0.07, 1.0), 0.35)
mat_stem = create_material("Banana_Stem_Mat", (0.28, 0.40, 0.14, 1.0), 0.50)
mat_cigar = create_material("Banana_Cigar_Mat", (0.28, 0.55, 0.10, 1.0), 0.30)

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
def build_pseudostem(bm, height=1.85, base_r=0.17, top_r=0.08, n_rings=36, n_rad=24):
    ring_verts = []

    for i in range(n_rings + 1):
        t = i / n_rings
        z = t * height

        # Root collar flare at ground level
        if t < 0.15:
            flare = 1.0 + 0.50 * (max(0.0, 1.0 - t / 0.15) ** 2.2)
        else:
            flare = 1.0

        r_curr = (base_r + (top_r - base_r) * t) * flare

        row = []
        for j in range(n_rad):
            angle = (2.0 * math.pi * j) / n_rad

            # Fibrous overlapping leaf sheath ridges along pseudostem
            ripple = (
                0.035 * math.sin(z * 12.0 + angle * 2.0)
                + 0.02 * math.cos(angle * 3.0 + z * 6.0)
                + 0.012 * math.sin(z * 24.0)
            )

            r_final = r_curr * (1.0 + ripple)
            x = r_final * math.cos(angle)
            y = r_final * math.sin(angle)

            v = bm.verts.new(Vector((x, y, z)))
            row.append(v)
        ring_verts.append(row)

    # Quad faces along trunk body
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
# 2. Broad Banana Leaf Generator (Wrapping Petiole + Wide Paddle Blade)
# -------------------------------------------------------------------
def build_leaf(
    bm,
    attach_pos,
    azimuth_deg,
    elevation_deg,
    droop,
    petiole_len,
    blade_len,
    blade_width,
    wave_phase=0.0,
    stem_r=0.08,
):
    azimuth = math.radians(azimuth_deg)

    Nu = 40  # Lengthwise resolution
    Nv = 16  # Crosswise resolution

    L_total = petiole_len + blade_len

    # Spine trajectory calculation with smooth parabolic downward curvature
    spine_pts = []
    spine_tangents = []

    curr_p = Vector(attach_pos)
    ds = L_total / Nu

    for i in range(Nu + 1):
        t = i / Nu

        # Arching curvature along length
        ang = (
            math.radians(elevation_deg)
            - droop * (t**1.3)
            - 0.40 * (t**2.2)
        )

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

        # Local coordinate frame
        up_ref = Vector((0, 0, 1))
        binormal = tang.cross(up_ref)
        if binormal.length < 1e-4:
            binormal = Vector((-math.sin(azimuth), math.cos(azimuth), 0))
        else:
            binormal.normalize()

        normal = binormal.cross(tang).normalized()

        is_blade = s > petiole_len

        row = []
        for j in range(Nv + 1):
            v = (j - Nv / 2.0) / (Nv / 2.0)  # normalized cross-coordinate -1.0 to +1.0

            if not is_blade:
                # Petiole section: wraps around pseudostem at base, transitioning into U-channel
                t_pet = s / max(petiole_len, 1e-4)

                # Width wraps around stem at attachment base (t_pet=0)
                w_sheath = stem_r * math.pi * 0.85
                w_curr = (1.0 - t_pet) * w_sheath + t_pet * 0.09

                wrap_angle = v * (math.pi * 0.65 * (1.0 - 0.45 * t_pet))
                x_off = (w_curr / (math.pi * 0.65)) * math.sin(wrap_angle)
                z_off = -(w_curr / (math.pi * 0.65)) * (1.0 - math.cos(wrap_angle)) * 0.4 - 0.015 * (1.0 - t_pet)

                pos = p_mid + binormal * x_off + normal * z_off
            else:
                # Broad paddle leaf blade
                u_blade = (s - petiole_len) / max(blade_len, 1e-4)
                u_blade = max(0.0, min(1.0, u_blade))

                # Wide paddle envelope: expands quickly near base, remains broad, rounded tip
                sin_val = max(0.0, math.sin(math.pi * (u_blade**0.48)))
                shape_factor = sin_val**0.38
                if u_blade > 0.82:
                    tip_t = max(0.0, min(1.0, (u_blade - 0.82) / 0.18))
                    cos_val = max(0.0, math.cos(tip_t * math.pi * 0.5))
                    shape_factor *= cos_val**0.5

                w_curr = max(0.02, blade_width * shape_factor)

                # Characteristic V-fold angle (flatter towards tip)
                fold_rad = math.radians(32.0 * (1.0 - 0.50 * u_blade))
                x_off = v * (w_curr / 2.0) * math.cos(fold_rad)

                # V-fold elevation + downward drooping of leaf margins under weight
                z_vfold = abs(v) * (w_curr / 2.0) * math.sin(fold_rad)
                z_margin_droop = -0.16 * (v**4) * w_curr * (0.5 + 0.5 * u_blade)
                z_off = z_vfold + z_margin_droop

                # Midrib keel on bottom at center (abs(v) near 0)
                if abs(v) < 0.12:
                    midrib_keel = -0.018 * (1.0 - (abs(v) / 0.12) ** 2) * (1.0 - 0.7 * u_blade)
                    z_off += midrib_keel

                # Lateral parallel vein ripples
                rib = (
                    0.003
                    * math.sin(u_blade * 140.0 + v * 4.0)
                    * (1.0 - v**2)
                    * (1.0 - 0.3 * u_blade)
                )

                # Natural wavy margin frills
                wave = (
                    0.018
                    * blade_width
                    * math.sin(u_blade * 22.0 + wave_phase)
                    * u_blade
                    * (abs(v) ** 1.5)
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
# 3. Tightly Rolled Cigar Leaf Shoot (Spike at Central Top)
# -------------------------------------------------------------------
def build_cigar_leaf(
    bm,
    attach_pos,
    height=1.45,
    base_r=0.038,
    top_r=0.003,
    tilt_deg=2.5,
    azimuth_deg=45.0,
):
    azimuth = math.radians(azimuth_deg)
    tilt = math.radians(tilt_deg)

    Nu = 36
    Nv = 24

    dir_v = Vector(
        (
            math.sin(tilt) * math.cos(azimuth),
            math.sin(tilt) * math.sin(azimuth),
            math.cos(tilt),
        )
    ).normalized()

    up_ref = Vector((0, 0, 1))
    binormal = dir_v.cross(up_ref)
    if binormal.length < 1e-4:
        binormal = Vector((1, 0, 0))
    else:
        binormal.normalize()
    normal = binormal.cross(dir_v).normalized()

    grid_verts = []

    for i in range(Nu + 1):
        t = i / Nu
        p_mid = attach_pos + dir_v * (t * height)

        # Conical taper towards a sharp tip
        r_curr = base_r * (1.0 - t**0.88) + top_r * (t**0.88)

        row = []
        n_turns = 2.6  # Tightly wound spiral roll

        for j in range(Nv + 1):
            v_frac = j / Nv
            theta = v_frac * (2.0 * math.pi * n_turns)

            # Archimedean spiral roll cross section
            r_spiral = r_curr * (1.0 - 0.28 * (v_frac / n_turns))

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
build_pseudostem(bm, height=1.85, base_r=0.17, top_r=0.08)

# 2. Build Broad Paddle Leaves in Phyllotactic Spiral (Golden Angle ~137.5 deg)
leaves_data = [
    # (attach_h, azimuth, elevation, droop, petiole_len, blade_len, blade_width, wave_phase)
    (0.95, 0.0, -10.0, 0.72, 0.40, 1.65, 0.82, 0.0),
    (1.10, 137.5, 0.0, 0.65, 0.42, 1.80, 0.88, 1.2),
    (1.25, 275.0, 12.0, 0.58, 0.45, 1.95, 0.92, 2.4),
    (1.38, 52.5, 24.0, 0.50, 0.48, 2.05, 0.95, 3.6),
    (1.50, 190.0, 36.0, 0.42, 0.46, 1.95, 0.90, 4.8),
    (1.60, 327.5, 48.0, 0.33, 0.44, 1.80, 0.85, 0.8),
    (1.68, 105.0, 60.0, 0.24, 0.40, 1.60, 0.78, 2.0),
    (1.74, 242.5, 70.0, 0.16, 0.36, 1.35, 0.70, 3.2),
    (1.78, 20.0, 80.0, 0.08, 0.30, 1.10, 0.60, 4.4),
]

for ldata in leaves_data:
    h, az, el, dr, p_len, b_len, b_w, w_phase = ldata
    r_attach = 0.17 + (0.08 - 0.17) * (h / 1.85)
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
        stem_r=r_attach,
    )

# 3. Build Prominent Central Tightly Rolled Cigar Leaf Shoot (Standing Upright at Top)
cigar_attach = Vector((0.0, 0.0, 1.82))
build_cigar_leaf(
    bm,
    cigar_attach,
    height=1.50,
    base_r=0.038,
    top_r=0.003,
    tilt_deg=2.0,
    azimuth_deg=45.0,
)

# Secondary emerging cigar shoot inside the center core
cigar_attach2 = Vector((0.008, -0.005, 1.84))
build_cigar_leaf(
    bm,
    cigar_attach2,
    height=1.10,
    base_r=0.026,
    top_r=0.002,
    tilt_deg=5.0,
    azimuth_deg=190.0,
)

# Smooth shading for all faces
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

# Place object properly at origin
obj.location = (0, 0, 0)
