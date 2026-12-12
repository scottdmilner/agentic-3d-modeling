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
mat_leaf = create_material("Banana_Leaf_Mat", (0.07, 0.32, 0.05, 1.0), 0.35)
mat_stem = create_material("Banana_Stem_Mat", (0.22, 0.38, 0.10, 1.0), 0.50)
mat_cigar = create_material("Banana_Cigar_Mat", (0.32, 0.58, 0.08, 1.0), 0.28)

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
def build_pseudostem(bm, height=1.65, base_r=0.18, top_r=0.09, n_rings=32, n_rad=24):
    ring_verts = []

    for i in range(n_rings + 1):
        t = i / n_rings
        z = t * height

        # Swollen root collar flaring at ground level
        if t < 0.18:
            flare = 1.0 + 0.65 * ((1.0 - t / 0.18) ** 2.5)
        else:
            flare = 1.0

        r_curr = (base_r + (top_r - base_r) * t) * flare

        row = []
        for j in range(n_rad):
            angle = (2.0 * math.pi * j) / n_rad

            # Natural fibrous sheath overlapping ridges along trunk
            ripple = (
                0.045 * math.sin(z * 8.0 + angle * 2.0)
                + 0.02 * math.cos(angle * 3.0 + z * 6.0)
                + 0.015 * math.sin(z * 20.0)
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
        face = bm.faces.new((bottom_center, ring_verts[0][j_next], ring_verts[0][j]))
        face.material_index = 1


# -------------------------------------------------------------------
# 2. Broad Paddle Leaf Generator (Broad shape + Arching curve)
# -------------------------------------------------------------------
def build_broad_banana_leaf(
    bm,
    attach_pos,
    azimuth_deg,
    start_elevation_deg,
    total_droop_deg,
    petiole_len,
    blade_len,
    blade_width,
    wave_phase=0.0,
):
    azimuth = math.radians(azimuth_deg)

    Nu = 36  # High lengthwise resolution for smooth arching
    Nv = 16  # Crosswise resolution (even count = 17 vertices, exact center midrib)

    L_total = petiole_len + blade_len

    # Calculate arching spine trajectory
    spine_pts = []
    spine_tangents = []

    curr_p = Vector(attach_pos)
    ds = L_total / Nu

    for i in range(Nu + 1):
        t = i / Nu

        # Parabolic downward droop profile (starts upward/outward, arches heavily downward)
        ang = math.radians(start_elevation_deg) - math.radians(total_droop_deg) * (t ** 1.35)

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

        # Coordinate frame along spine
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
            w_curr = 0.09 * (1.0 - t_pet * 0.25)
            u_blade = 0.0
        else:
            u_blade = (s - petiole_len) / max(blade_len, 1e-4)
            u_blade = max(0.0, min(1.0, u_blade))

            # Iconic banana leaf oblong paddle envelope:
            # Expands rapidly from petiole, maintains broad width through midsection, rounds off at tip
            paddle_profile = (math.sin(math.pi * (u_blade ** 0.45))) ** 0.55
            w_curr = blade_width * paddle_profile
            w_curr = max(w_curr, 0.02)

        row = []
        for j in range(Nv + 1):
            v = (j - Nv / 2.0) / (Nv / 2.0)  # Normalized cross position from -1.0 to +1.0

            if not is_blade:
                # U-channel petiole stalk
                x_off = v * (w_curr / 2.0)
                z_off = 0.035 * (v ** 2 - 1.0) * (1.0 - t_pet * 0.5)
                pos = p_mid + binormal * x_off + normal * z_off
            else:
                # V-folded broad blade with subtle downward curve at outer leaf margins
                fold_angle = math.radians(32.0 * (1.0 - 0.70 * u_blade))
                x_off = v * (w_curr / 2.0) * math.cos(fold_angle)
                
                # Shallow V cross-section with subtle edge droop
                z_fold = abs(v) * (w_curr / 2.0) * math.sin(fold_angle)
                edge_curl = -0.06 * (w_curr / 2.0) * (abs(v) ** 2.2)
                z_off = z_fold + edge_curl

                # Sturdy midrib lower keel along center spine
                if abs(v) < 0.12:
                    z_off -= 0.028 * (1.0 - abs(v) / 0.12) * (1.0 - u_blade * 0.6)

                # Lateral parallel vein micro-ripples
                rib = (
                    0.0035
                    * math.sin(u_blade * 110.0 + v * 4.0)
                    * (1.0 - 0.4 * u_blade)
                    * (1.0 - v ** 2)
                )

                # Wavy margin frills along outer edges
                wave = (
                    0.03
                    * blade_width
                    * math.sin(u_blade * 22.0 + wave_phase)
                    * (u_blade ** 0.6)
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
# 3. Tightly Rolled Central 'Cigar Leaf' Shoot Generator
# -------------------------------------------------------------------
def build_cigar_shoot(
    bm,
    attach_pos,
    height=1.45,
    base_r=0.038,
    top_r=0.004,
    tilt_deg=3.0,
    azimuth_deg=45.0,
    spiral_turns=2.5,
):
    azimuth = math.radians(azimuth_deg)
    tilt = math.radians(tilt_deg)

    Nu = 32  # Lengthwise resolution
    Nv = 24  # Spiral resolution around cylinder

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
        max_theta = 2.0 * math.pi * spiral_turns

        for j in range(Nv + 1):
            v_frac = j / Nv
            theta = v_frac * max_theta

            # Tightly wound Archimedean spiral cross-section forming a true rolled tube
            r_spiral = r_curr * (1.0 - 0.24 * (v_frac ** 1.1))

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
            face.material_index = 2  # Cigar leaf shoot material


# -------------------------------------------------------------------
# Execute Procedural Assembly
# -------------------------------------------------------------------

# 1. Build Pseudostem Trunk
build_pseudostem(bm, height=1.65, base_r=0.18, top_r=0.09)

# 2. Build Large Broad Paddle Leaves in Phyllotactic Spiral
# Format: (attach_h, azimuth, start_elevation, total_droop, petiole_len, blade_len, blade_width, wave_phase)
leaves_data = [
    # Lowest older leaves: heavy downward droop, very broad blades
    (0.95, 0.0, 28.0, 82.0, 0.42, 1.85, 0.72, 0.0),
    (1.08, 137.5, 34.0, 78.0, 0.45, 1.95, 0.75, 1.2),
    (1.20, 275.0, 42.0, 72.0, 0.48, 2.10, 0.78, 2.4),
    # Mid-tier mature leaves: iconic arching paddle profile
    (1.31, 52.5, 52.0, 65.0, 0.50, 2.25, 0.82, 3.6),
    (1.41, 190.0, 60.0, 58.0, 0.48, 2.15, 0.80, 4.8),
    (1.49, 327.5, 66.0, 50.0, 0.44, 2.00, 0.76, 0.8),
    # Upper younger leaves: upward reaching before drooping outwards
    (1.56, 105.0, 74.0, 42.0, 0.40, 1.80, 0.70, 2.0),
    (1.61, 242.5, 80.0, 32.0, 0.35, 1.55, 0.62, 3.2),
    (1.64, 20.0, 84.0, 22.0, 0.30, 1.25, 0.52, 4.4),
]

for ldata in leaves_data:
    h, az, start_el, droop, p_len, b_len, b_w, w_phase = ldata
    # Compute attachment point on pseudostem surface
    r_attach = 0.18 + (0.09 - 0.18) * (h / 1.65)
    attach_p = Vector(
        (
            r_attach * math.cos(math.radians(az)),
            r_attach * math.sin(math.radians(az)),
            h,
        )
    )
    build_broad_banana_leaf(
        bm,
        attach_p,
        az,
        start_el,
        droop,
        p_len,
        b_len,
        b_w,
        wave_phase=w_phase,
    )

# 3. Build Central Vertically Emerging Tightly Rolled 'Cigar Leaf' Shoot
cigar_attach1 = Vector((0.0, 0.0, 1.62))
build_cigar_shoot(
    bm,
    cigar_attach1,
    height=1.40,
    base_r=0.038,
    top_r=0.003,
    tilt_deg=2.5,
    azimuth_deg=45.0,
    spiral_turns=2.6,
)

# Secondary inner emerging shoot right at the apex center
cigar_attach2 = Vector((0.01, -0.01, 1.58))
build_cigar_shoot(
    bm,
    cigar_attach2,
    height=1.05,
    base_r=0.032,
    top_r=0.005,
    tilt_deg=8.0,
    azimuth_deg=210.0,
    spiral_turns=2.0,
)

# Set smooth shading on all faces
for face in bm.faces:
    face.smooth = True

# Convert BMesh to Mesh Object
bm.to_mesh(mesh)
bm.free()

# Apply Modifiers for Surface Smoothness & Solid Geometry Depth
mod_solid = obj.modifiers.new(name="Solidify", type="SOLIDIFY")
mod_solid.thickness = 0.004
mod_solid.offset = 0.0

mod_sub = obj.modifiers.new(name="Subsurf", type="SUBSURF")
mod_sub.levels = 1
mod_sub.render_levels = 2

# Place object properly at origin
obj.location = (0, 0, 0)