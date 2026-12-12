import bpy
import bmesh
import math
import random

# Clear existing scene
bpy.ops.object.select_all(action='SELECT')
bpy.ops.object.delete(use_global=False)
for mesh in bpy.data.meshes:
    bpy.data.meshes.remove(mesh)
for mat in bpy.data.materials:
    bpy.data.materials.remove(mat)

# --------------------------------------------------------------------
# Material Setup
# --------------------------------------------------------------------
def create_material(name, color, roughness=0.6):
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs['Base Color'].default_value = color
        bsdf.inputs['Roughness'].default_value = roughness
    return mat

mat_cap  = create_material("CapMat",  (0.58, 0.40, 0.25, 1.0), roughness=0.50)  # Broad tan cap
mat_stem = create_material("StemMat", (0.92, 0.89, 0.82, 1.0), roughness=0.70)  # Pale textured stem
mat_gill = create_material("GillMat", (0.42, 0.30, 0.22, 1.0), roughness=0.85)  # Darker tan gills
mat_soil = create_material("SoilMat", (0.12, 0.08, 0.05, 1.0), roughness=0.95)  # Dark rich soil earth

# --------------------------------------------------------------------
# Mushroom Generator
# --------------------------------------------------------------------
def generate_mushroom(
    name="Mushroom",
    cap_radius=1.3,
    cap_height=0.45,
    stem_height=2.2,
    stem_r_base=0.20,
    stem_r_top=0.13,
    curve_tilt=(0.10, 0.04),
    has_ring=True,
    num_gills=56,
    seed=1
):
    random.seed(seed)
    mesh = bpy.data.meshes.new(name)
    bm = bmesh.new()

    # Face Material Indices:
    # 0 -> Cap, 1 -> Stem, 2 -> Gill

    # 1. STEM
    stem_segs = 24
    stem_rings = 16
    stem_grid = []

    for i in range(stem_rings + 1):
        t = i / stem_rings
        z = t * stem_height

        # Natural arch curve
        cx = curve_tilt[0] * math.sin(t * math.pi * 0.75)
        cy = curve_tilt[1] * math.sin(t * math.pi * 0.75)

        # Radius profile with flared base and top attachment
        r = stem_r_base * (1.0 - t) + stem_r_top * t
        if t < 0.2:
            r += (0.2 - t) * stem_r_base * 0.7
        elif t > 0.85:
            r += (t - 0.85) * stem_r_top * 0.8

        ring_verts = []
        for j in range(stem_segs):
            angle = 2.0 * math.pi * j / stem_segs
            # Subtle fibrous texture on stem
            stria = 1.0 + 0.025 * math.sin(10 * angle) + 0.015 * math.cos(6 * angle)
            vx = cx + r * stria * math.cos(angle)
            vy = cy + r * stria * math.sin(angle)
            ring_verts.append(bm.verts.new((vx, vy, z)))
        stem_grid.append(ring_verts)

    for i in range(stem_rings):
        for j in range(stem_segs):
            j_next = (j + 1) % stem_segs
            f = bm.faces.new((
                stem_grid[i][j],
                stem_grid[i][j_next],
                stem_grid[i + 1][j_next],
                stem_grid[i + 1][j]
            ))
            f.material_index = 1

    top_cx = curve_tilt[0] * math.sin(math.pi * 0.75)
    top_cy = curve_tilt[1] * math.sin(math.pi * 0.75)

    # 2. ANNULUS / RING (Flared skirt placed near upper stem)
    if has_ring:
        ring_idx = int(stem_rings * 0.78)
        ring_z = (ring_idx / stem_rings) * stem_height
        rcx = curve_tilt[0] * math.sin((ring_idx / stem_rings) * math.pi * 0.75)
        rcy = curve_tilt[1] * math.sin((ring_idx / stem_rings) * math.pi * 0.75)

        ring_inner = stem_grid[ring_idx]
        ring_outer = []
        skirt_r = stem_r_top * 1.9

        for j in range(stem_segs):
            angle = 2.0 * math.pi * j / stem_segs
            wavy = 0.03 * math.sin(5 * angle)
            vx = rcx + (skirt_r + wavy) * math.cos(angle)
            vy = rcy + (skirt_r + wavy) * math.sin(angle)
            vz = ring_z - 0.10 + wavy * 0.5
            ring_outer.append(bm.verts.new((vx, vy, vz)))

        for j in range(stem_segs):
            j_next = (j + 1) % stem_segs
            f = bm.faces.new((
                ring_inner[j],
                ring_inner[j_next],
                ring_outer[j_next],
                ring_outer[j]
            ))
            f.material_index = 1

    # 3. CAP (Smooth umbrella curve with thickness)
    cap_segs = 36
    cap_rings = 10
    cap_base_z = stem_height

    apex_v = bm.verts.new((top_cx, top_cy, cap_base_z + cap_height))
    cap_outer_grid = []

    for i in range(1, cap_rings + 1):
        u = i / cap_rings
        r = cap_radius * u

        # Smooth organic convex umbrella profile
        h = cap_height * (1.0 - math.pow(u, 1.8))
        # Central subtle dome bump
        umbo = 0.04 * cap_height * math.exp(-((u / 0.35)**2))
        z = cap_base_z + h + umbo

        ring = []
        for j in range(cap_segs):
            angle = 2.0 * math.pi * j / cap_segs
            wave = 0.02 * cap_radius * u * math.sin(4 * angle + seed)
            vx = top_cx + (r + wave) * math.cos(angle)
            vy = top_cy + (r + wave) * math.sin(angle)
            ring.append(bm.verts.new((vx, vy, z)))
        cap_outer_grid.append(ring)

    # Top Cap Faces
    for j in range(cap_segs):
        j_next = (j + 1) % cap_segs
        f = bm.faces.new((apex_v, cap_outer_grid[0][j], cap_outer_grid[0][j_next]))
        f.material_index = 0

    for i in range(cap_rings - 1):
        for j in range(cap_segs):
            j_next = (j + 1) % cap_segs
            f = bm.faces.new((
                cap_outer_grid[i][j],
                cap_outer_grid[i][j_next],
                cap_outer_grid[i + 1][j_next],
                cap_outer_grid[i + 1][j]
            ))
            f.material_index = 0

    # Under-Cap Rim & Underside Cavity
    rim_ring = cap_outer_grid[-1]
    under_ring = []
    under_r = stem_r_top * 1.15

    for j in range(cap_segs):
        angle = 2.0 * math.pi * j / cap_segs
        vx = top_cx + under_r * math.cos(angle)
        vy = top_cy + under_r * math.sin(angle)
        vz = cap_base_z - 0.02
        under_ring.append(bm.verts.new((vx, vy, vz)))

    for j in range(cap_segs):
        j_next = (j + 1) % cap_segs
        f = bm.faces.new((
            rim_ring[j],
            rim_ring[j_next],
            under_ring[j_next],
            under_ring[j]
        ))
        f.material_index = 0

    # 4. RADIATING GILLS
    for g in range(num_gills):
        angle = 2.0 * math.pi * g / num_gills

        is_short = (g % 2 != 0)
        r_in = cap_radius * 0.45 if is_short else stem_r_top * 1.2
        r_out = cap_radius * 0.96

        z_in = cap_base_z + (0.02 if is_short else 0.0)
        u_out = 0.96
        z_out = cap_base_z + cap_height * (1.0 - math.pow(u_out, 1.8)) - 0.01

        depth = 0.14 * cap_height * (0.7 if is_short else 1.0)

        ca, sa = math.cos(angle), math.sin(angle)
        v1 = bm.verts.new((top_cx + r_in * ca, top_cy + r_in * sa, z_in))
        v2 = bm.verts.new((top_cx + r_out * ca, top_cy + r_out * sa, z_out))
        v3 = bm.verts.new((top_cx + r_out * ca, top_cy + r_out * sa, z_out - depth * 0.5))
        v4 = bm.verts.new((top_cx + r_in * ca, top_cy + r_in * sa, z_in - depth))

        f = bm.faces.new((v1, v2, v3, v4))
        f.material_index = 2

    bm.to_mesh(mesh)
    bm.free()

    obj = bpy.data.objects.new(name, mesh)
    obj.data.materials.append(mat_cap)   # Slot 0
    obj.data.materials.append(mat_stem)  # Slot 1
    obj.data.materials.append(mat_gill)  # Slot 2
    return obj

# --------------------------------------------------------------------
# Soil Base Generator
# --------------------------------------------------------------------
def generate_soil_mound(name="SoilBase", radius=2.1, height=0.38, seed=42):
    random.seed(seed)
    mesh = bpy.data.meshes.new(name)
    bm = bmesh.new()

    rings, segs = 14, 36
    center_v = bm.verts.new((0, 0, height))
    grid = []

    for i in range(1, rings + 1):
        u = i / rings
        r = radius * u
        z = height * math.cos(u * math.pi * 0.5)

        ring = []
        for j in range(segs):
            angle = 2.0 * math.pi * j / segs
            n = 0.08 * math.sin(3 * angle + u * 4) + 0.05 * math.cos(7 * angle)
            rx = (r + n * u) * math.cos(angle)
            ry = (r + n * u) * math.sin(angle)
            rz = max(0.0, z + n * 0.25 * (1.0 - u * 0.5))
            ring.append(bm.verts.new((rx, ry, rz)))
        grid.append(ring)

    for j in range(segs):
        j_next = (j + 1) % segs
        f = bm.faces.new((center_v, grid[0][j], grid[0][j_next]))
        f.material_index = 0

    for i in range(rings - 1):
        for j in range(segs):
            j_next = (j + 1) % segs
            f = bm.faces.new((
                grid[i][j],
                grid[i][j_next],
                grid[i + 1][j_next],
                grid[i + 1][j]
            ))
            f.material_index = 0

    # Base bottom seal
    bot_v = bm.verts.new((0, 0, -0.02))
    for j in range(segs):
        j_next = (j + 1) % segs
        f = bm.faces.new((bot_v, grid[-1][j_next], grid[-1][j]))
        f.material_index = 0

    bm.to_mesh(mesh)
    bm.free()

    obj = bpy.data.objects.new(name, mesh)
    obj.data.materials.append(mat_soil)  # Slot 0
    return obj

# --------------------------------------------------------------------
# Assembly
# --------------------------------------------------------------------

# Main Mushroom
m_main = generate_mushroom(
    name="Main_Mushroom",
    cap_radius=1.35,
    cap_height=0.48,
    stem_height=2.3,
    stem_r_base=0.22,
    stem_r_top=0.14,
    curve_tilt=(0.12, 0.05),
    has_ring=True,
    num_gills=60,
    seed=10
)

# Medium Companion Mushroom
m_comp1 = generate_mushroom(
    name="Companion_Medium",
    cap_radius=0.75,
    cap_height=0.34,
    stem_height=1.45,
    stem_r_base=0.14,
    stem_r_top=0.09,
    curve_tilt=(-0.15, -0.06),
    has_ring=True,
    num_gills=44,
    seed=25
)
m_comp1.location = (0.85, -0.35, 0.08)
m_comp1.rotation_euler = (math.radians(12), math.radians(-10), math.radians(15))

# Small Companion Mushroom
m_comp2 = generate_mushroom(
    name="Companion_Small",
    cap_radius=0.45,
    cap_height=0.25,
    stem_height=0.90,
    stem_r_base=0.10,
    stem_r_top=0.06,
    curve_tilt=(0.08, -0.10),
    has_ring=False,
    num_gills=32,
    seed=55
)
m_comp2.location = (-0.75, 0.40, 0.05)
m_comp2.rotation_euler = (math.radians(-10), math.radians(14), math.radians(-30))

# Shared Earth Base
base_mound = generate_soil_mound(name="Soil_Base", radius=2.1, height=0.35, seed=77)

# Link all objects to collection
col = bpy.context.collection
objects_list = [m_main, m_comp1, m_comp2, base_mound]
for o in objects_list:
    col.objects.link(o)

# Join objects into one single cluster
bpy.ops.object.select_all(action='DESELECT')
for o in objects_list:
    o.select_set(True)

bpy.context.view_layer.objects.active = m_main
bpy.ops.object.join()

final_cluster = bpy.context.active_object
final_cluster.name = "Mushroom_Cluster"

# Smooth Shading and Subdivision Surface
for poly in final_cluster.data.polygons:
    poly.use_smooth = True

subsurf = final_cluster.modifiers.new(name="Subdivision", type='SUBSURF')
subsurf.levels = 1
subsurf.render_levels = 2