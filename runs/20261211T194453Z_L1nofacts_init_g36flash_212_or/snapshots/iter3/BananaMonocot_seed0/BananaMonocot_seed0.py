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
mat_leaf = create_material("Banana_Leaf_Mat", (0.08, 0.35, 0.06, 1.0), 0.35)
mat_stem = create_material("Banana_Stem_Mat", (0.25, 0.38, 0.12, 1.0), 0.50)
mat_cigar = create_material("Banana_Cigar_Mat", (0.22, 0.48, 0.08, 1.0), 0.30)

# Create main object
mesh = bpy.data.meshes.new("BananaPlantMesh")
obj = bpy.data.objects.new("BananaPlant", mesh)
bpy.context.collection.objects.link(obj)

obj.data.materials.append(mat_leaf)   # Slot 0
obj.data.materials.append(mat_stem)   # Slot 1
obj.data.materials.append(mat_cigar)  # Slot 2

bm = bmesh.new()


# -------------------------------------------------------------------
# 1. Pseudostem (Stalk) Generator
# -------------------------------------------------------------------
def build_pseudostem(bm, height=1.85, base_r=0.18, top_r=0.085, n_rings=32, n_rad=24):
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

            # Fibrous sheath texture / overlapping petiole bases
            ripple = (
                0.035 * math.sin(z * 12.0 + angle * 2.0)
                + 0.018 * math.cos(angle * 3.0 + z * 6.0)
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
# 2. Broad Paddle Leaf Generator (Petiole + Wide Arching Blade)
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
):
    azimuth = math.radians(azimuth_deg)
    elevation = math.radians(elevation_deg)

    Nu = 28  # Lengthwise resolution
    Nv = 16  # Crosswise resolution

    L_total = petiole_len + blade_len

    spine_pts = []
    spine_tangents = []

    curr_p = Vector(attach_pos)
    ds = L_total / Nu

    for i in range(Nu + 1):
        t = i / Nu

        # Downward drooping arch along length
        ang = elevation - droop * (t ** 1.35) * 1.5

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
            w_curr = 0.09 * (1.0 - t_pet * 0.2)
        else:
            u_blade = (s - petiole_len) / max(blade_len, 1e-4)
            u_blade = max(0.0, min(1.0, u_blade))

            # Iconic broad banana paddle envelope: wide midsection, abruptly rounded ends
            paddle_shape = (1.0 - (2.0 * u_blade - 1.0) ** 6) ** 0.25
            paddle_shape = max(0.01, paddle_shape)
            w_curr = blade_width * paddle_shape

        row = []
        for j in range(Nv + 1):
            v = (j - Nv / 2.0) / (Nv / 2.0)  # -1.0 to +1.0

            if not is_blade:
                # Channelled U-shape petiole
                x_off = v * (w_curr / 2.0)
                z_off = 0.025 * (v**2 - 1.0)
                pos = p_mid + binormal * x_off + normal * z_off
            else:
                # Wide shallow V-channel with central midrib keel
                fold_angle = math.radians(22.0 * (1.0 - 0.5 * u_blade))
                x_off = v * (w_curr / 2.0) * math.cos(fold_angle)
                z_off = abs(v) * (w_curr / 2.0) * math.sin(fold_angle)

                # Midrib keel depth at center
                midrib_factor = math.exp(-25.0 * (v**2))
                z_off -= 0.028 * midrib_factor * (1.0 - 0.7 * u_blade)

                # Wavy margin frills along broad edges
                wave = (
                    0.022
                    * blade_width
                    * math.sin(u_blade * 18.0 + wave_phase)
                    * (abs(v) ** 1.8)
                    * u_blade
                )

                pos = p_mid + binormal * x_off + normal * (z_off + wave)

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
# 3. Tightly Rolled Emerging Shoot (Cigar Leaf) Generator
# -------------------------------------------------------------------
def build_cigar_leaf(
    bm,
    attach_pos,
    height=1.55,
    base_r=0.035,
    top_r=0.004,
    tilt_deg=1.5,
    azimuth_deg=0.0,
    turns=3.2,
):
    azimuth = math.radians(azimuth_deg)
    tilt = math.radians(tilt_deg)

    Nu = 28
    Nv = 18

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
        r_curr = base_r + (top_r - base_r) * (t ** 0.85)

        up_ref = Vector((0, 0, 1))
        binormal = dir_v.cross(up_ref)
        if binormal.length < 1e-4:
            binormal = Vector((-math.sin(azimuth), math.cos(azimuth), 0))
        else:
            binormal.normalize()
        normal = binormal.cross(dir_v).normalized()

        row = []
        max_angle = 2.0 * math.pi * turns

        for j in range(Nv + 1):
            v_frac = j / Nv
            theta = v_frac * max_angle

            # Tight Archimedean spiral roll wrapping around central axis
            r_spiral = r_curr * (0.35 + 0.65 * v_frac)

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

# 1. Pseudostem
build_pseudostem(bm, height=1.85, base_r=0.18, top_r=0.085)

# 2. Broad Paddle Leaves in Spiral Arrangement
# Broad blade width (0.85m to 1.15m wide) and drooping arch
leaves_data = [
    # (attach_h, azimuth_deg, elevation_deg, droop, petiole_len, blade_len, blade_width, wave_phase)
    (1.05, 0.0, 12.0, 0.72, 0.45, 1.85, 0.88, 0.0),
    (1.18, 137.5, 22.0, 0.65, 0.48, 2.05, 0.98, 1.2),
    (1.30, 275.0, 32.0, 0.55, 0.52, 2.25, 1.08, 2.4),
    (1.42, 52.5, 42.0, 0.45, 0.55, 2.38, 1.12, 3.6),
    (1.52, 190.0, 52.0, 0.36, 0.52, 2.22, 1.05, 4.8),
    (1.62, 327.5, 60.0, 0.28, 0.48, 1.98, 0.96, 0.8),
    (1.70, 105.0, 68.0, 0.20, 0.42, 1.68, 0.86, 2.0),
    (1.76, 242.5, 76.0, 0.13, 0.36, 1.38, 0.76, 3.2),
]

for ldata in leaves_data:
    h, az, el, dr, p_len, b_len, b_w, w_phase = ldata
    r_attach = 0.18 + (0.085 - 0.18) * (h / 1.85)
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

# 3. Tightly Rolled Central Cigar Leaves (Emerging Vertical Shoots)
# Primary central vertical cigar leaf emerging straight up from stem apex
cigar_attach1 = Vector((0.0, 0.0, 1.85))
build_cigar_leaf(
    bm,
    cigar_attach1,
    height=1.60,
    base_r=0.036,
    top_r=0.004,
    tilt_deg=1.5,
    azimuth_deg=45.0,
    turns=3.5,
)

# Secondary tightly rolled inner shoot
cigar_attach2 = Vector((0.008, -0.005, 1.82))
build_cigar_leaf(
    bm,
    cigar_attach2,
    height=1.20,
    base_r=0.026,
    top_r=0.003,
    tilt_deg=7.0,
    azimuth_deg=220.0,
    turns=3.0,
)

# Set smooth shading
for face in bm.faces:
    face.smooth = True

# Convert BMESH to Mesh Object
bm.to_mesh(mesh)
bm.free()

# Modifiers for smooth surface quality and realistic leaf depth
mod_solid = obj.modifiers.new(name="Solidify", type="SOLIDIFY")
mod_solid.thickness = 0.0035
mod_solid.offset = 0.0

mod_sub = obj.modifiers.new(name="Subsurf", type="SUBSURF")
mod_sub.levels = 1
mod_sub.render_levels = 2

# Place object at origin
obj.location = (0, 0, 0)
