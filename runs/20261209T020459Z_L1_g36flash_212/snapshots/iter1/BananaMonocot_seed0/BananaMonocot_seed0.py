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
mat_leaf = create_material("Banana_Leaf_Mat", (0.12, 0.38, 0.06, 1.0), 0.35)
mat_stem = create_material("Banana_Stem_Mat", (0.30, 0.42, 0.12, 1.0), 0.55)
mat_cigar = create_material("Banana_Cigar_Mat", (0.32, 0.58, 0.08, 1.0), 0.30)

# Create main object
mesh = bpy.data.meshes.new("BananaPlantMesh")
obj = bpy.data.objects.new("BananaPlant", mesh)
bpy.context.collection.objects.link(obj)

obj.data.materials.append(mat_leaf)  # Slot 0
obj.data.materials.append(mat_stem)  # Slot 1
obj.data.materials.append(mat_cigar)  # Slot 2

bm = bmesh.new()


# -------------------------------------------------------------------
# 1. Pseudostem Generator (Flared Base + Sheathed Trunk Geometry)
# -------------------------------------------------------------------
def build_pseudostem(bm, height=1.85, base_r=0.22, top_r=0.095, n_rings=36, n_rad=28):
    ring_verts = []

    for i in range(n_rings + 1):
        t = i / n_rings
        z = t * height

        # Flared bulbous base at ground level, tapering into pseudostem
        if t < 0.20:
            flare = 1.0 + 0.65 * ((1.0 - t / 0.20) ** 2.5)
        else:
            flare = 1.0

        r_curr = (base_r + (top_r - base_r) * t) * flare

        row = []
        for j in range(n_rad):
            angle = (2.0 * math.pi * j) / n_rad

            # Overlapping fibrous sheath ridges wrapped around central stalk
            sheath_ripple = (
                0.05 * math.sin(z * 8.0 + angle * 3.0)
                + 0.025 * math.cos(angle * 2.0 - z * 14.0)
                + 0.015 * math.sin(z * 30.0)
            )

            r_final = r_curr * (1.0 + sheath_ripple)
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

    # Bottom cap at ground plane (z=0)
    bottom_center = bm.verts.new(Vector((0, 0, 0)))
    for j in range(n_rad):
        j_next = (j + 1) % n_rad
        face = bm.faces.new((bottom_center, ring_verts[0][j_next], ring_verts[0][j]))
        face.material_index = 1


# -------------------------------------------------------------------
# 2. Broad Arching Banana Leaf Generator (Paddle Shape + Prominent Midrib)
# -------------------------------------------------------------------
def build_leaf(
    bm,
    attach_pos,
    azimuth_deg,
    start_elev_deg,
    max_droop_deg,
    petiole_len,
    blade_len,
    blade_width,
    wave_phase=0.0,
):
    azimuth = math.radians(azimuth_deg)
    start_elev = math.radians(start_elev_deg)
    droop = math.radians(max_droop_deg)

    Nu = 38  # Lengthwise resolution
    Nv = 16  # Crosswise resolution (even Nv gives exact center vertex for midrib)

    L_total = petiole_len + blade_len
    ds = L_total / Nu

    # Calculate main spine trajectory with downward arching curvature
    spine_pts = []
    spine_tangents = []
    curr_p = Vector(attach_pos)

    for i in range(Nu + 1):
        t = i / Nu
        # Curvature arches downwards progressively along the length
        ang = start_elev - droop * (t**1.35)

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

        # Local orientation frame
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
            # Channel-shaped petiole base
            w_curr = 0.11 * (1.0 - 0.35 * t_pet)
            u_blade = 0.0
        else:
            u_blade = (s - petiole_len) / max(blade_len, 1e-4)
            u_blade = max(0.0, min(1.0, u_blade))

            # Broad paddle/elliptic envelope with rounded apex typical of banana leaves
            w_profile = (u_blade**0.32) * (max(0.0, 1.0 - (u_blade**3.5)) ** 0.5)
            w_curr = 0.07 + (blade_width - 0.07) * w_profile * 1.18
            w_curr = max(w_curr, 0.02)

        row = []
        for j in range(Nv + 1):
            v = (j - Nv / 2.0) / (Nv / 2.0)  # -1.0 to +1.0 across leaf width

            if not is_blade:
                # Concave U-channel petiole
                x_off = v * (w_curr / 2.0)
                z_off = 0.045 * (v**2 - 1.0)
                pos = p_mid + binormal * x_off + normal * z_off
            else:
                # Broad leaf blade: V-fold along midrib, flattening toward leaf apex
                fold_deg = 38.0 * (1.0 - 0.62 * u_blade)
                fold_angle = math.radians(fold_deg)

                x_off = v * (w_curr / 2.0) * math.cos(fold_angle)
                z_off = abs(v) * (w_curr / 2.0) * math.sin(fold_angle)

                # Prominent thick midrib keel underneath center seam
                if abs(v) < 0.12:
                    midrib_keel = 0.022 * (1.0 - 0.65 * u_blade) * (1.0 - (abs(v) / 0.12) ** 2)
                    z_off -= midrib_keel

                # Transverse lateral veins running outward to margins
                vein_ripple = 0.003 * math.sin(u_blade * 85.0 + abs(v) * 4.0) * (1.0 - abs(v))

                # Natural wavy margin frills along broad paddle edges
                edge_wave = (
                    0.026
                    * blade_width
                    * math.sin(u_blade * 20.0 + wave_phase)
                    * (abs(v) ** 1.8)
                    * u_blade
                )

                pos = p_mid + binormal * x_off + normal * (z_off + vein_ripple + edge_wave)

            bm_v = bm.verts.new(pos)
            row.append(bm_v)

        grid_verts.append(row)

    # Face construction for leaf blade and petiole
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
    height=1.45,
    base_r=0.038,
    top_r=0.003,
    tilt_deg=5.0,
    azimuth_deg=45.0,
    unfurl=0.0,
):
    azimuth = math.radians(azimuth_deg)
    tilt = math.radians(tilt_deg)

    Nu = 28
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
        max_angle = 2.0 * math.pi * (1.30 - 0.50 * unfurl * t)

        for j in range(Nv + 1):
            v_frac = j / Nv
            theta = v_frac * max_angle

            # Tightly rolled spiral tube cross section
            r_spiral = r_curr * (1.0 - 0.24 * (v_frac**1.1))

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

# 1. Build Pseudostem Trunk
build_pseudostem(bm, height=1.85, base_r=0.22, top_r=0.095)

# 2. Build Leaves in Spiral Canopy with Broad Paddle Shapes & Arching Droop
leaves_data = [
    # (attach_h, azimuth_deg, start_elev, max_droop, petiole_len, blade_len, blade_width, wave_phase)
    # Lower older leaves: large, wide paddle leaves arching dramatically downward
    (0.95, 0.0, 30.0, 75.0, 0.50, 2.10, 0.78, 0.0),
    (1.10, 137.5, 35.0, 70.0, 0.52, 2.20, 0.82, 1.2),
    (1.25, 275.0, 42.0, 65.0, 0.55, 2.30, 0.85, 2.4),
    # Mid-canopy leaves: broadest paddles gracefully arching outwards
    (1.38, 52.5, 50.0, 58.0, 0.58, 2.35, 0.88, 3.6),
    (1.50, 190.0, 58.0, 52.0, 0.55, 2.25, 0.84, 4.8),
    (1.60, 327.5, 65.0, 45.0, 0.52, 2.10, 0.80, 0.8),
    # Upper younger leaves: standing more upright before bending over
    (1.68, 105.0, 72.0, 38.0, 0.48, 1.85, 0.74, 2.0),
    (1.74, 242.5, 78.0, 30.0, 0.42, 1.55, 0.65, 3.2),
    (1.79, 20.0, 82.0, 22.0, 0.35, 1.25, 0.55, 4.4),
]

for ldata in leaves_data:
    h, az, start_el, max_dr, p_len, b_len, b_w, w_phase = ldata
    # Attachment point integrated smoothly into tapered stem radius
    r_attach = 0.22 + (0.095 - 0.22) * (h / 1.85)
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
        start_el,
        max_dr,
        p_len,
        b_len,
        b_w,
        wave_phase=w_phase,
    )

# 3. Central Vertical Tightly Rolled Emerging Leaves (Cigar Shoots)
cigar_attach1 = Vector((0.0, 0.0, 1.82))
build_cigar_leaf(
    bm,
    cigar_attach1,
    height=1.45,
    base_r=0.035,
    top_r=0.003,
    tilt_deg=4.0,
    azimuth_deg=60.0,
    unfurl=0.0,
)

cigar_attach2 = Vector((0.018, -0.012, 1.78))
build_cigar_leaf(
    bm,
    cigar_attach2,
    height=1.15,
    base_r=0.028,
    top_r=0.005,
    tilt_deg=12.0,
    azimuth_deg=210.0,
    unfurl=0.40,
)

# Set smooth shading for all mesh faces
for face in bm.faces:
    face.smooth = True

# Convert BMESH to Mesh Object
bm.to_mesh(mesh)
bm.free()

# Apply Solidify and Subdivision modifiers for smooth, organic plant surfaces
mod_solid = obj.modifiers.new(name="Solidify", type="SOLIDIFY")
mod_solid.thickness = 0.0038
mod_solid.offset = 0.0

mod_sub = obj.modifiers.new(name="Subsurf", type="SUBSURF")
mod_sub.levels = 1
mod_sub.render_levels = 2

# Place object centered at origin
obj.location = (0, 0, 0)
