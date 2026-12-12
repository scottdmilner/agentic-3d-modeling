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

obj.data.materials.append(mat_leaf)   # Slot 0
obj.data.materials.append(mat_stem)   # Slot 1
obj.data.materials.append(mat_cigar)  # Slot 2

bm = bmesh.new()


# -------------------------------------------------------------------
# 1. Thick Pseudostem (Stalk) Generator with Leaf-Sheath Layers
# -------------------------------------------------------------------
def build_pseudostem(bm, height=1.75, base_r=0.32, top_r=0.14, n_rings=36, n_rad=28):
    ring_verts = []

    for i in range(n_rings + 1):
        t = i / n_rings
        z = t * height

        # Root collar flare at ground level
        if t < 0.20:
            flare = 1.0 + 0.65 * ((1.0 - t / 0.20) ** 2.2)
        else:
            flare = 1.0

        r_curr = (base_r + (top_r - base_r) * t) * flare

        row = []
        for j in range(n_rad):
            angle = (2.0 * math.pi * j) / n_rad

            # Fibrous overlapping leaf sheath ridges along pseudostem body
            sheath_ripple = (
                0.06 * math.sin(angle * 3.0 + z * 3.5)
                + 0.03 * math.cos(angle * 6.0 - z * 8.0)
                + 0.015 * math.sin(z * 18.0)
            )

            r_final = r_curr * (1.0 + sheath_ripple)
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
# 2. Broad Paddle Leaf Generator (Petiole + Wide Frond + Midrib)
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

    Nu = 36  # Lengthwise resolution
    Nv = 20  # Crosswise resolution (even count gives exact center midrib vertex)

    L_total = petiole_len + blade_len

    # Spine trajectory calculation with downward curving droop
    spine_pts = []
    spine_tangents = []

    curr_p = Vector(attach_pos)
    ds = L_total / Nu

    for i in range(Nu + 1):
        t = i / Nu

        # Arching path: initial upward elevation transitioning to downward droop
        ang = elevation - droop * (t ** 1.55)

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
        if not is_blade:
            t_pet = s / max(petiole_len, 1e-4)
            t_pet = max(0.0, min(1.0, t_pet))
            # Petiole flares wider at base where it wraps into pseudostem
            flare_base = 1.0 + 1.25 * ((1.0 - t_pet) ** 2.2)
            w_curr = 0.15 * flare_base
            u_blade = 0.0
        else:
            u_blade = (s - petiole_len) / max(blade_len, 1e-4)
            u_blade = max(0.0, min(1.0, u_blade))
            
            # Iconic banana paddle leaf silhouette: broad middle, rounded tip & base
            paddle_envelope = math.sin(math.pi * max(0.01, min(0.99, u_blade))) ** 0.32
            w_curr = blade_width * paddle_envelope
            w_curr = max(w_curr, 0.02)

        row = []
        for j in range(Nv + 1):
            v = (j - Nv / 2.0) / (Nv / 2.0)  # Normalized -1.0 to +1.0

            if not is_blade:
                # Deep U-channel sheath petiole
                x_off = v * (w_curr / 2.0)
                z_off = -0.05 * (1.0 - v**2) * (1.0 - 0.4 * t_pet)
                pos = p_mid + binormal * x_off + normal * z_off
            else:
                # V-folded broad blade with distinct central midrib keel
                fold_angle = math.radians(26.0 * (1.0 - 0.5 * u_blade))
                x_off = v * (w_curr / 2.0) * math.cos(fold_angle)
                
                # V-shape elevation
                z_blade = abs(v) * (w_curr / 2.0) * math.sin(fold_angle)

                # Prominent central midrib spine on leaf center
                midrib_width = 0.12
                if abs(v) < midrib_width:
                    v_mid = abs(v) / midrib_width
                    # Thick lower keel on midrib
                    midrib_thick = 0.038 * (1.0 - 0.7 * u_blade) * (1.0 - v_mid**2)
                    z_blade -= midrib_thick

                # Lateral parallel vein corrugation
                rib = (
                    0.0035
                    * math.sin(u_blade * 140.0 + v * 4.0)
                    * (1.0 - 0.4 * u_blade)
                    * (1.0 - v**2)
                )

                # Gentle undulating margin frills on outer blade edges
                wave = (
                    0.022
                    * blade_width
                    * math.sin(u_blade * 24.0 + wave_phase)
                    * u_blade
                    * (abs(v) ** 1.6)
                )

                pos = p_mid + binormal * x_off + normal * (z_blade + rib + wave)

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
    height=1.45,
    base_r=0.045,
    top_r=0.003,
    tilt_deg=6.0,
    azimuth_deg=45.0,
    unfurl=0.0,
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
        r_curr = base_r + (top_r - base_r) * t

        up_ref = Vector((0, 0, 1))
        binormal = dir_v.cross(up_ref)
        if binormal.length < 1e-4:
            binormal = Vector((-math.sin(azimuth), math.cos(azimuth), 0))
        else:
            binormal.normalize()
        normal = binormal.cross(dir_v).normalized()

        row = []
        max_angle = 2.0 * math.pi * (1.35 - 0.5 * unfurl * t)

        for j in range(Nv + 1):
            v_frac = j / Nv
            theta = v_frac * max_angle

            # Spiral roll cross-section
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

# 1. Build Thick Pseudostem
build_pseudostem(bm, height=1.70, base_r=0.34, top_r=0.15)

# 2. Build Broad Paddle Leaves in Phyllotactic Spiral (Golden Angle ~137.5 deg)
# Format: (attach_h, azimuth, elevation, droop, petiole_len, blade_len, blade_width, wave_phase)
leaves_data = [
    (0.85, 0.0, -5.0, 0.58, 0.45, 1.95, 0.82, 0.0),
    (0.98, 137.5, 10.0, 0.52, 0.48, 2.15, 0.88, 1.2),
    (1.10, 275.0, 24.0, 0.46, 0.50, 2.35, 0.94, 2.4),
    (1.22, 52.5, 36.0, 0.39, 0.52, 2.45, 0.98, 3.6),
    (1.33, 190.0, 48.0, 0.32, 0.50, 2.30, 0.95, 4.8),
    (1.44, 327.5, 58.0, 0.25, 0.46, 2.10, 0.88, 0.8),
    (1.53, 105.0, 68.0, 0.18, 0.42, 1.80, 0.78, 2.0),
    (1.61, 242.5, 76.0, 0.12, 0.36, 1.50, 0.68, 3.2),
    (1.67, 20.0, 84.0, 0.06, 0.30, 1.15, 0.55, 4.4),
]

for ldata in leaves_data:
    h, az, el, dr, p_len, b_len, b_w, w_phase = ldata
    # Radial attachment point on pseudostem wall
    r_attach = 0.34 + (0.15 - 0.34) * (h / 1.70)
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

# 3. Build Central Emerging Cigar Leaves (Tightly Rolled Shoots)
cigar_attach1 = Vector((0.0, 0.0, 1.68))
build_cigar_leaf(
    bm,
    cigar_attach1,
    height=1.40,
    base_r=0.042,
    top_r=0.003,
    tilt_deg=4.0,
    azimuth_deg=60.0,
    unfurl=0.0,
)

cigar_attach2 = Vector((0.02, -0.015, 1.64))
build_cigar_leaf(
    bm,
    cigar_attach2,
    height=1.10,
    base_r=0.035,
    top_r=0.006,
    tilt_deg=12.0,
    azimuth_deg=210.0,
    unfurl=0.45,
)

# Smooth shading for all faces
for face in bm.faces:
    face.smooth = True

# Convert BMESH to Mesh Object
bm.to_mesh(mesh)
bm.free()

# Apply Modifiers for Surface Smoothness & Solid Depth
mod_solid = obj.modifiers.new(name="Solidify", type="SOLIDIFY")
mod_solid.thickness = 0.0035
mod_solid.offset = 0.0

mod_sub = obj.modifiers.new(name="Subsurf", type="SUBSURF")
mod_sub.levels = 1
mod_sub.render_levels = 2

# Place object properly at origin
obj.location = (0, 0, 0)