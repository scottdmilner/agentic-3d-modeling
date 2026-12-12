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
mat_leaf = create_material("Banana_Leaf_Mat", (0.12, 0.40, 0.08, 1.0), 0.35)
mat_stem = create_material("Banana_Stem_Mat", (0.30, 0.44, 0.14, 1.0), 0.50)
mat_cigar = create_material("Banana_Cigar_Mat", (0.32, 0.58, 0.12, 1.0), 0.30)

# Create main object
mesh = bpy.data.meshes.new("BananaPlantMesh")
obj = bpy.data.objects.new("BananaPlant", mesh)
bpy.context.collection.objects.link(obj)

obj.data.materials.append(mat_leaf)  # Slot 0
obj.data.materials.append(mat_stem)  # Slot 1
obj.data.materials.append(mat_cigar)  # Slot 2

bm = bmesh.new()


# -------------------------------------------------------------------
# 1. Thickened Pseudostem (Stalk) with Overlapping Petiole Sheaths
# -------------------------------------------------------------------
def build_pseudostem(
    bm, height=2.0, base_r=0.32, top_r=0.15, n_rings=36, n_rad=28
):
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

            # Layered leaf sheath bulges overlapping helically up the trunk
            sheath_bulge = 0.06 * math.sin(z * 4.5 + angle * 2.0) + 0.03 * math.cos(
                angle * 3.0 - z * 2.0
            )
            fine_fibers = 0.015 * math.sin(angle * 12.0 + z * 15.0)

            r_final = r_curr * (1.0 + sheath_bulge + fine_fibers)
            x = r_final * math.cos(angle)
            y = r_final * math.sin(angle)

            v = bm.verts.new(Vector((x, y, z)))
            row.append(v)
        ring_verts.append(row)

    # Quad faces along pseudostem trunk body
    for i in range(n_rings):
        for j in range(n_rad):
            j_next = (j + 1) % n_rad
            v1 = ring_verts[i][j]
            v2 = ring_verts[i + 1][j]
            v3 = ring_verts[i + 1][j_next]
            v4 = ring_verts[i][j_next]
            face = bm.faces.new((v1, v2, v3, v4))
            face.material_index = 1  # Stem material

    # Base cap at ground level (z=0)
    bottom_center = bm.verts.new(Vector((0, 0, 0)))
    for j in range(n_rad):
        j_next = (j + 1) % n_rad
        face = bm.faces.new(
            (bottom_center, ring_verts[0][j_next], ring_verts[0][j])
        )
        face.material_index = 1

    # Overlapping petiole sheath bases flaring outward at stem top
    n_sheaths = 6
    for k in range(n_sheaths):
        s_angle = k * (2.0 * math.pi / n_sheaths) + 0.3
        s_height = height * (0.55 + 0.07 * k)
        s_r = (base_r + (top_r - base_r) * (s_height / height)) * 1.08

        # Curved collar sheath wrapping stem
        s_w = 0.55
        s_h = 0.40
        nu_s, nv_s = 6, 8
        s_verts = []
        for i_s in range(nu_s + 1):
            t_s = i_s / nu_s
            z_s = s_height + t_s * s_h
            r_s = s_r + 0.04 * (t_s**1.5)
            s_row = []
            for j_s in range(nv_s + 1):
                u_s = (j_s / nv_s - 0.5) * s_w
                a_s = s_angle + u_s
                x = r_s * math.cos(a_s)
                y = r_s * math.sin(a_s)
                v = bm.verts.new(Vector((x, y, z_s)))
                s_row.append(v)
            s_verts.append(s_row)

        for i_s in range(nu_s):
            for j_s in range(nv_s):
                face = bm.faces.new(
                    (
                        s_verts[i_s][j_s],
                        s_verts[i_s + 1][j_s],
                        s_verts[i_s + 1][j_s + 1],
                        s_verts[i_s][j_s + 1],
                    )
                )
                face.material_index = 1


# -------------------------------------------------------------------
# 2. Broad Paddle Leaf Generator (Stout Petiole, Thick Midrib, Broad Blade)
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

    Nu = 40  # Lengthwise resolution along spine
    Nv = 16  # Crosswise resolution across broad paddle blade

    L_total = petiole_len + blade_len

    # Spine curve calculation with natural parabolic droop
    spine_pts = []
    spine_tangents = []

    curr_p = Vector(attach_pos)
    ds = L_total / Nu

    for i in range(Nu + 1):
        t = i / Nu

        # Progressive downward curve (stronger droop towards outer tip)
        ang = elevation - droop * (t**1.6)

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

        # Local orthogonal frame along spine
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
            # Deep U-channel petiole transition into leaf blade base
            w_curr = 0.14 * (1.0 - t_pet * 0.25)
            u_blade = 0.0
        else:
            u_blade = (s - petiole_len) / max(blade_len, 1e-4)
            u_blade = max(0.0, min(1.0, u_blade))

            # Banana leaf envelope: broad paddle profile (wide center, rounded base, tapered tip)
            if u_blade < 0.18:
                # Rounded flare at blade base
                shape = math.sin(math.pi * (u_blade / 0.18) * 0.5) ** 0.7
            else:
                # Wide main body tapering gracefully to tip
                t_rem = (u_blade - 0.18) / 0.82
                shape = math.cos(math.pi * 0.5 * (t_rem**1.15))

            w_curr = blade_width * max(0.02, shape)

        row = []
        for j in range(Nv + 1):
            v = (j - Nv / 2.0) / (Nv / 2.0)  # -1.0 (left margin) to +1.0 (right margin)
            abs_v = abs(v)

            if not is_blade:
                # Deep U-channel petiole section
                x_off = v * (w_curr / 2.0)
                z_off = 0.045 * (v**2 - 1.0) * (1.0 - t_pet * 0.4)
                pos = p_mid + binormal * x_off + normal * z_off
            else:
                # V-folded blade with distinct structural central midrib keel
                fold_angle = math.radians(28.0 * (1.0 - 0.70 * u_blade))
                x_off = v * (w_curr / 2.0) * math.cos(fold_angle)
                z_off = abs_v * (w_curr / 2.0) * math.sin(fold_angle)

                # Midrib structural keel along center line
                if abs_v < 0.12:
                    midrib_depth = -0.04 * (1.0 - abs_v / 0.12) * (1.0 - 0.6 * u_blade)
                    z_off += midrib_depth

                # Transverse lateral vein ridges along leaf blade
                vein_ripple = (
                    0.0035
                    * math.sin(u_blade * 140.0 + abs_v * 4.0)
                    * (1.0 - 0.5 * u_blade)
                    * (1.0 - abs_v**2)
                )

                # Gentle undulation along outer leaf margins
                margin_wave = (
                    0.035
                    * blade_width
                    * math.sin(u_blade * 22.0 + wave_phase + abs_v * 2.0)
                    * u_blade
                    * (abs_v**1.8)
                )

                pos = p_mid + binormal * x_off + normal * (z_off + vein_ripple + margin_wave)

            bm_v = bm.verts.new(pos)
            row.append(bm_v)

        grid_verts.append(row)

    # Quad faces for leaf blade mesh
    for i in range(Nu):
        for j in range(Nv):
            v1 = grid_verts[i][j]
            v2 = grid_verts[i + 1][j]
            v3 = grid_verts[i + 1][j + 1]
            v4 = grid_verts[i][j + 1]
            face = bm.faces.new((v1, v2, v3, v4))
            face.material_index = 0  # Leaf material


# -------------------------------------------------------------------
# 3. Tightly Wound Cylindrical Emerging Cigar Leaf Shoot
# -------------------------------------------------------------------
def build_cigar_leaf(
    bm,
    attach_pos,
    height=1.40,
    base_r=0.045,
    top_r=0.004,
    tilt_deg=3.0,
    azimuth_deg=45.0,
    rolls=3.5,
):
    azimuth = math.radians(azimuth_deg)
    tilt = math.radians(tilt_deg)

    Nu = 32  # Heightwise resolution
    Nv = 24  # Tight spiral resolution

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

        # Cylindrical taper from base to sharp top needle tip
        r_curr = base_r * ((1.0 - t) ** 0.85) + top_r * t

        up_ref = Vector((0, 0, 1))
        binormal = dir_v.cross(up_ref)
        if binormal.length < 1e-4:
            binormal = Vector((-math.sin(azimuth), math.cos(azimuth), 0))
        else:
            binormal.normalize()
        normal = binormal.cross(dir_v).normalized()

        row = []
        max_angle = 2.0 * math.pi * rolls

        for j in range(Nv + 1):
            v_frac = j / Nv
            theta = v_frac * max_angle

            # Tightly wound Archimedean spiral cross-section forming thin cylinder tube
            spiral_r = r_curr * (0.45 + 0.55 * (v_frac**0.9))

            x_loc = spiral_r * math.cos(theta)
            y_loc = spiral_r * math.sin(theta)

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
            face.material_index = 2  # Cigar leaf shoot material


# -------------------------------------------------------------------
# Execute Procedural Assembly
# -------------------------------------------------------------------

# 1. Build Pseudostem Trunk with Root Collar and Petiole Sheaths
build_pseudostem(bm, height=2.0, base_r=0.32, top_r=0.15)

# 2. Build Broad Paddle Leaves in Golden Spiral Canopy (Broad paddle proportions: width ~1.0-1.3m)
leaves_data = [
    # (attach_h, azimuth, elevation, droop, petiole_len, blade_len, blade_width, wave_phase)
    (1.15, 0.0, -10.0, 0.65, 0.55, 2.20, 1.15, 0.0),
    (1.28, 137.5, 5.0, 0.58, 0.60, 2.45, 1.25, 1.2),
    (1.40, 275.0, 18.0, 0.50, 0.62, 2.60, 1.30, 2.4),
    (1.52, 52.5, 30.0, 0.42, 0.65, 2.70, 1.35, 3.6),
    (1.63, 190.0, 42.0, 0.35, 0.62, 2.55, 1.28, 4.8),
    (1.74, 327.5, 54.0, 0.28, 0.58, 2.35, 1.20, 0.8),
    (1.83, 105.0, 65.0, 0.20, 0.52, 2.05, 1.10, 2.0),
    (1.90, 242.5, 74.0, 0.12, 0.45, 1.70, 0.95, 3.2),
    (1.95, 20.0, 82.0, 0.06, 0.38, 1.30, 0.80, 4.4),
]

for ldata in leaves_data:
    h, az, el, dr, p_len, b_len, b_w, w_phase = ldata
    # Radial position at attachment height on pseudostem
    t_stem = h / 2.0
    r_attach = (0.32 + (0.15 - 0.32) * t_stem) * 0.92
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

# 3. Build Central Emerging Shoot (Tightly Wound Tapered Cylinder Cigar Leaf)
cigar_attach1 = Vector((0.0, 0.0, 1.95))
build_cigar_leaf(
    bm,
    cigar_attach1,
    height=1.55,
    base_r=0.045,
    top_r=0.003,
    tilt_deg=2.5,
    azimuth_deg=45.0,
    rolls=3.8,
)

cigar_attach2 = Vector((0.012, -0.008, 1.92))
build_cigar_leaf(
    bm,
    cigar_attach2,
    height=1.20,
    base_r=0.035,
    top_r=0.004,
    tilt_deg=6.0,
    azimuth_deg=190.0,
    rolls=3.0,
)

# Smooth shading for all mesh faces
for face in bm.faces:
    face.smooth = True

# Convert BMESH to Mesh Object
bm.to_mesh(mesh)
bm.free()

# Apply Solidify and Subsurf Modifiers for structural depth and smooth surface curves
mod_solid = obj.modifiers.new(name="Solidify", type="SOLIDIFY")
mod_solid.thickness = 0.004
mod_solid.offset = 0.0

mod_sub = obj.modifiers.new(name="Subsurf", type="SUBSURF")
mod_sub.levels = 1
mod_sub.render_levels = 2

# Place object properly at origin
obj.location = (0, 0, 0)