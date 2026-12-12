import math
import random
import bmesh
import bpy
from mathutils import Vector

# Seed for reproducible organic variation
random.seed(42)

# ==========================================
# 1. SCENE CLEANUP
# ==========================================
bpy.ops.object.select_all(action="SELECT")
bpy.ops.object.delete(use_global=False)

for block in bpy.data.meshes:
    if block.users == 0:
        bpy.data.meshes.remove(block)
for block in bpy.data.materials:
    if block.users == 0:
        bpy.data.materials.remove(block)

# ==========================================
# 2. HELPER FUNCTIONS & GEOMETRY GENERATORS
# ==========================================


def create_materials(obj):
    """Creates Principled BSDF materials for Cactus Body, Spines, and Wool."""
    # Material 1: Cactus Body (Deep Vibrant Green)
    mat_body = bpy.data.materials.new(name="Cactus_Body")
    mat_body.use_nodes = True
    nodes = mat_body.node_tree.nodes
    bsdf = nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs["Base Color"].default_value = (0.07, 0.32, 0.10, 1.0)
        bsdf.inputs["Roughness"].default_value = 0.35

    # Material 2: Spines (Sharp Ivory White)
    mat_spine = bpy.data.materials.new(name="Spine_White")
    mat_spine.use_nodes = True
    nodes = mat_spine.node_tree.nodes
    bsdf = nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs["Base Color"].default_value = (0.94, 0.91, 0.82, 1.0)
        bsdf.inputs["Roughness"].default_value = 0.25

    # Material 3: Wool / Indumentum (Soft Creamy White)
    mat_wool = bpy.data.materials.new(name="Wool_White")
    mat_wool.use_nodes = True
    nodes = mat_wool.node_tree.nodes
    bsdf = nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs["Base Color"].default_value = (0.96, 0.95, 0.90, 1.0)
        bsdf.inputs["Roughness"].default_value = 0.85

    obj.data.materials.append(mat_body)
    obj.data.materials.append(mat_spine)
    obj.data.materials.append(mat_wool)


def add_wool_tuft(
    bm, pos, normal, radius=0.022, height=0.012, num_sub=6, mat_index=2
):
    """Adds a small woolly cushion/tuft at an areole site."""
    up = normal.normalized()
    ref = Vector((0, 0, 1)) if abs(up.z) < 0.85 else Vector((1, 0, 0))
    t1 = up.cross(ref).normalized()
    t2 = up.cross(t1).normalized()

    center_v = bm.verts.new(pos + up * height)

    ring_verts = []
    for i in range(num_sub):
        ang = 2.0 * math.pi * i / num_sub
        r_jit = radius * random.uniform(0.85, 1.15)
        p = pos + (t1 * math.cos(ang) + t2 * math.sin(ang)) * r_jit
        ring_verts.append(bm.verts.new(p))

    for i in range(num_sub):
        ni = (i + 1) % num_sub
        f = bm.faces.new([center_v, ring_verts[i], ring_verts[ni]])
        f.material_index = mat_index


def add_spine(
    bm,
    origin,
    direction,
    length,
    base_radius,
    curve_dir,
    curve_amount,
    num_sides=5,
    segments=3,
    mat_index=1,
):
    """Adds a tapered, slightly curved spine cone to the BMesh."""
    dir_n = direction.normalized()
    ref = Vector((0, 0, 1)) if abs(dir_n.z) < 0.85 else Vector((1, 0, 0))
    t1 = dir_n.cross(ref).normalized()
    t2 = dir_n.cross(t1).normalized()

    rings = []
    for seg in range(segments):
        t = seg / (segments - 1) if segments > 1 else 0.0
        p_center = (
            origin
            + dir_n * (length * t)
            + curve_dir * (curve_amount * (t**1.8) * length)
        )
        r = base_radius * ((1.0 - t * 0.88) ** 0.85)

        ring = []
        for i in range(num_sides):
            ang = 2.0 * math.pi * i / num_sides
            p = p_center + (t1 * math.cos(ang) + t2 * math.sin(ang)) * r
            ring.append(bm.verts.new(p))
        rings.append(ring)

    # Sharp tip vertex with slight natural tip jitter
    tip_p = (
        origin
        + dir_n * length
        + curve_dir * (curve_amount * length)
        + Vector(
            (
                random.uniform(-0.001, 0.001),
                random.uniform(-0.001, 0.001),
                random.uniform(-0.001, 0.001),
            )
        )
    )
    tip_v = bm.verts.new(tip_p)

    # Quad faces along shaft
    for seg in range(segments - 1):
        r1 = rings[seg]
        r2 = rings[seg + 1]
        for i in range(num_sides):
            ni = (i + 1) % num_sides
            f = bm.faces.new([r1[i], r1[ni], r2[ni], r2[i]])
            f.material_index = mat_index

    # Triangle fan at tip
    r_last = rings[-1]
    for i in range(num_sides):
        ni = (i + 1) % num_sides
        f = bm.faces.new([r_last[i], r_last[ni], tip_v])
        f.material_index = mat_index


# ==========================================
# 3. BUILD CACTUS BODY & SPINES IN BMESH
# ==========================================
bm = bmesh.new()

MAT_BODY = 0
MAT_SPINE = 1
MAT_WOOL = 2

NUM_RIBS = 18
LON_PER_RIB = 8  # 18 * 8 = 144 vertices per latitude ring
LAT_RES = 48  # 48 vertical rings from base to crown

RADIUS = 0.95
HEIGHT = 1.10
A_RIB = 0.125  # Rib depth factor

grid_verts = []

# --- Generate Body Grid ---
for lat in range(LAT_RES + 1):
    v = lat / LAT_RES  # Normalized height 0.0 -> 1.0

    # Squat globular / barrel envelope function
    env = math.sin(math.pi * v) ** 0.45 if 0.0 < v < 1.0 else 0.0

    z_base = (v - 0.5) * HEIGHT

    # Top apex crater depression
    z_offset = 0.0
    if v > 0.82:
        t_top = (v - 0.82) / 0.18
        z_offset = -0.16 * (t_top**2)
        env *= 1.0 - 0.20 * (t_top**2)

    # Bottom base rounding/flattening
    if v < 0.10:
        t_bot = (0.10 - v) / 0.10
        z_offset += 0.04 * (t_bot**2)
        env *= 1.0 - 0.12 * (t_bot**2)

    z = z_base + z_offset
    r_base = RADIUS * env

    # Rib profile depth fades at extreme top and bottom poles
    rib_weight = math.sin(math.pi * v) ** 0.35 if 0.0 < v < 1.0 else 0.0

    ring = []
    tot_lon = NUM_RIBS * LON_PER_RIB
    for lon in range(tot_lon):
        theta = (lon / tot_lon) * 2.0 * math.pi
        phi_rib = NUM_RIBS * theta

        # Rib profile: sharpened crests and deep furrows
        w = math.cos(phi_rib)
        rib_shape = (
            math.copysign(abs(w) ** 0.65, w) - 0.12 * math.cos(2.0 * phi_rib)
        )

        r = r_base * (1.0 + A_RIB * rib_weight * rib_shape)

        # Subtle natural wobble
        noise = 1.0 + 0.004 * math.sin(7.0 * theta + 4.0 * v)

        x = r * noise * math.cos(theta)
        y = r * noise * math.sin(theta)

        vert = bm.verts.new(Vector((x, y, z)))
        ring.append(vert)

    grid_verts.append(ring)

# Create body faces
tot_lon = NUM_RIBS * LON_PER_RIB
for lat in range(LAT_RES):
    for lon in range(tot_lon):
        next_lon = (lon + 1) % tot_lon
        v0 = grid_verts[lat][lon]
        v1 = grid_verts[lat][next_lon]
        v2 = grid_verts[lat + 1][next_lon]
        v3 = grid_verts[lat + 1][lon]

        face = bm.faces.new([v0, v1, v2, v3])
        face.material_index = MAT_BODY

# Cap bottom pole
bottom_center = bm.verts.new(Vector((0, 0, -HEIGHT * 0.5 + 0.04)))
for lon in range(tot_lon):
    next_lon = (lon + 1) % tot_lon
    v0 = grid_verts[0][lon]
    v1 = grid_verts[0][next_lon]
    face = bm.faces.new([bottom_center, v1, v0])
    face.material_index = MAT_BODY

# Cap top apical center
top_center = bm.verts.new(Vector((0, 0, (1.0 - 0.5) * HEIGHT - 0.16)))
for lon in range(tot_lon):
    next_lon = (lon + 1) % tot_lon
    v0 = grid_verts[LAT_RES][lon]
    v1 = grid_verts[LAT_RES][next_lon]
    face = bm.faces.new([top_center, v0, v1])
    face.material_index = MAT_BODY

# --- Generate Areoles & Spines Along Rib Crests ---
AREOLES_PER_RIB = 13

for rib_idx in range(NUM_RIBS):
    lon_idx = rib_idx * LON_PER_RIB

    for a_i in range(AREOLES_PER_RIB):
        v_frac = 0.14 + (a_i / (AREOLES_PER_RIB - 1)) * 0.72  # 0.14 to 0.86
        lat_idx = int(round(v_frac * LAT_RES))

        v_curr = grid_verts[lat_idx][lon_idx]
        pos = v_curr.co.copy()

        # Compute surface normal at areole
        rad_dir = Vector((pos.x, pos.y, 0)).normalized()
        if 0 < lat_idx < LAT_RES:
            dz = (
                grid_verts[lat_idx + 1][lon_idx].co
                - grid_verts[lat_idx - 1][lon_idx].co
            )
            tangent_z = dz.normalized()
            normal = tangent_z.cross(rad_dir.cross(tangent_z)).normalized()
        else:
            normal = rad_dir

        # Add felt/wool cushion at areole base
        add_wool_tuft(
            bm,
            pos,
            normal,
            radius=0.022,
            height=0.012,
            num_sub=6,
            mat_index=MAT_WOOL,
        )

        # Coordinate frame for spine orientation
        down_dir = Vector((0, 0, -1))
        curve_down = (down_dir - normal * down_dir.dot(normal)).normalized()

        ref_tangent = normal.cross(Vector((0, 0, 1))).normalized()
        if ref_tangent.length < 0.1:
            ref_tangent = Vector((1, 0, 0))
        ref_tangent2 = normal.cross(ref_tangent).normalized()

        # --- Radial Spines (Star-like outward cluster) ---
        num_radials = random.randint(8, 11)
        for r_i in range(num_radials):
            angle = (2.0 * math.pi * r_i / num_radials) + random.uniform(
                -0.12, 0.12
            )
            t_dir = ref_tangent * math.cos(angle) + ref_tangent2 * math.sin(
                angle
            )

            # Angled out flush with surface
            tilt = random.uniform(0.18, 0.40)
            spine_dir = (t_dir + normal * tilt).normalized()

            length = random.uniform(0.10, 0.15)
            base_r = random.uniform(0.004, 0.006)

            add_spine(
                bm,
                pos + normal * 0.004,
                spine_dir,
                length,
                base_r,
                curve_dir=curve_down,
                curve_amount=random.uniform(0.15, 0.35),
                num_sides=5,
                segments=3,
                mat_index=MAT_SPINE,
            )

        # --- Central Spines (Thicker, longer, curved downward) ---
        num_centrals = random.randint(1, 3)
        for c_i in range(num_centrals):
            spread = random.uniform(-0.18, 0.18)
            c_dir = (
                normal
                + ref_tangent * spread
                + ref_tangent2 * random.uniform(-0.15, 0.15)
            ).normalized()

            length = random.uniform(0.18, 0.25)
            base_r = random.uniform(0.007, 0.009)

            add_spine(
                bm,
                pos + normal * 0.007,
                c_dir,
                length,
                base_r,
                curve_dir=curve_down,
                curve_amount=random.uniform(0.35, 0.55),
                num_sides=5,
                segments=4,
                mat_index=MAT_SPINE,
            )

# --- Dense Apical Wool Crown at Top ---
top_z = grid_verts[LAT_RES][0].co.z
for _ in range(85):
    r_rand = math.sqrt(random.uniform(0.0, 1.0)) * 0.24
    ang_rand = random.uniform(0, 2.0 * math.pi)

    px = r_rand * math.cos(ang_rand)
    py = r_rand * math.sin(ang_rand)
    pz = top_z - 0.05 * (r_rand / 0.24) ** 2 + random.uniform(-0.008, 0.008)

    p_wool = Vector((px, py, pz))
    norm_wool = (
        Vector((px, py, 0.28)) + Vector((0, 0, random.uniform(0.3, 0.6)))
    ).normalized()

    add_wool_tuft(
        bm,
        p_wool,
        norm_wool,
        radius=random.uniform(0.02, 0.035),
        height=random.uniform(0.015, 0.025),
        num_sub=6,
        mat_index=MAT_WOOL,
    )

    # Young emerging central spines at crown
    if random.random() < 0.35:
        s_dir = (
            norm_wool
            + Vector(
                (
                    random.uniform(-0.3, 0.3),
                    random.uniform(-0.3, 0.3),
                    random.uniform(0.2, 0.5),
                )
            )
        ).normalized()
        add_spine(
            bm,
            p_wool,
            s_dir,
            length=random.uniform(0.08, 0.13),
            base_radius=0.005,
            curve_dir=Vector((0, 0, -1)),
            curve_amount=0.2,
            num_sides=5,
            segments=3,
            mat_index=MAT_SPINE,
        )

# ==========================================
# 4. MESH CONVERSION & FINALIZATION
# ==========================================
mesh = bpy.data.meshes.new("Globular_Barrel_Cactus_Mesh")
bm.to_mesh(mesh)
bm.free()

cactus_obj = bpy.data.objects.new("Globular_Barrel_Cactus", mesh)
bpy.context.collection.objects.link(cactus_obj)

# Make active object
bpy.context.view_layer.objects.active = cactus_obj
cactus_obj.select_set(True)

# Assign Materials
create_materials(cactus_obj)

# Enable Smooth Shading
bpy.ops.object.shade_smooth()
