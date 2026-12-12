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
def build_material(name, color, roughness=0.6):
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs['Base Color'].default_value = color
        bsdf.inputs['Roughness'].default_value = roughness
    return mat

mat_stem = build_material("StemMat", (0.92, 0.89, 0.82, 1.0), roughness=0.75)  # Pale cream
mat_cap  = build_material("CapMat",  (0.68, 0.46, 0.28, 1.0), roughness=0.55)  # Tan brown
mat_gill = build_material("GillMat", (0.50, 0.36, 0.26, 1.0), roughness=0.80)  # Darker tan/pink-brown
mat_soil = build_material("SoilMat", (0.22, 0.17, 0.13, 1.0), roughness=0.95)  # Rich dirt

# --------------------------------------------------------------------
# Single Mushroom Mesh Generator
# --------------------------------------------------------------------
def generate_mushroom(
    name="Mushroom",
    cap_radius=1.3,
    cap_height=0.45,
    stem_height=2.3,
    stem_r_base=0.22,
    stem_r_top=0.14,
    tilt=(0.12, 0.05),
    has_ring=True,
    num_gills=64,
    seed=1
):
    random.seed(seed)
    mesh = bpy.data.meshes.new(name)
    bm = bmesh.new()

    # Create Material Indices: 0: Stem, 1: Cap, 2: Gills
    
    # 1. Stem Generation
    stem_steps = 20
    stem_rings = []
    
    for i in range(stem_steps + 1):
        t = i / stem_steps
        z = t * stem_height
        
        # Natural curve/bend along stem
        bend = math.sin(t * math.pi * 0.8)
        cx = tilt[0] * bend
        cy = tilt[1] * bend
        
        # Tapering & slight flare at base/top
        r = stem_r_base * (1.0 - t) + stem_r_top * t
        if t < 0.2:
            r += (0.2 - t) * stem_r_base * 0.8
        elif t > 0.8:
            r += (t - 0.8) * stem_r_top * 1.2
            
        n_seg = 24
        ring_v = []
        for j in range(n_seg):
            ang = 2.0 * math.pi * j / n_seg
            # Subtle vertical ridge texture
            stria = 0.015 * r * math.sin(8 * ang) + 0.008 * r * math.cos(14 * ang)
            r_c = r + stria
            vx = cx + r_c * math.cos(ang)
            vy = cy + r_c * math.sin(ang)
            ring_v.append(bm.verts.new((vx, vy, z)))
        stem_rings.append(ring_v)

    for i in range(stem_steps):
        for j in range(24):
            j_next = (j + 1) % 24
            f = bm.faces.new((
                stem_rings[i][j],
                stem_rings[i][j_next],
                stem_rings[i + 1][j_next],
                stem_rings[i + 1][j]
            ))
            f.material_index = 0

    # Ring / Annulus on Stem
    if has_ring:
        r_idx = int(stem_steps * 0.78)
        z_ring = (r_idx / stem_steps) * stem_height
        bend_r = math.sin((r_idx / stem_steps) * math.pi * 0.8)
        cx_r = tilt[0] * bend_r
        cy_r = tilt[1] * bend_r
        
        skirt_v = []
        skirt_r = stem_r_base * 2.0
        for j in range(24):
            ang = 2.0 * math.pi * j / 24
            wavy = 0.02 * math.sin(5 * ang)
            vx = cx_r + (skirt_r + wavy) * math.cos(ang)
            vy = cy_r + (skirt_r + wavy) * math.sin(ang)
            vz = z_ring - 0.12 * stem_height + wavy
            skirt_v.append(bm.verts.new((vx, vy, vz)))
            
        for j in range(24):
            j_next = (j + 1) % 24
            f = bm.faces.new((
                stem_rings[r_idx][j],
                stem_rings[r_idx][j_next],
                skirt_v[j_next],
                skirt_v[j]
            ))
            f.material_index = 0

    # 2. Cap Generation (Solid dome with underside cavity)
    apex_bend = math.sin(0.8 * math.pi)
    cap_cx = tilt[0] * apex_bend
    cap_cy = tilt[1] * apex_bend
    cap_z_base = stem_height
    
    cap_rings = 12
    cap_segs = 48
    
    # Outer Top Surface
    apex_v = bm.verts.new((cap_cx, cap_cy, cap_z_base + cap_height))
    top_grid = []
    
    for i in range(1, cap_rings + 1):
        u = i / cap_rings
        r = cap_radius * u
        # Curved profile (broad umbrella/convex cap)
        h_profile = cap_height * (1.0 - math.pow(u, 1.5))
        # Central umbo (slight bump)
        umbo = 0.05 * cap_height * math.exp(-((u / 0.3)**2))
        z = cap_z_base + h_profile + umbo
        
        # Subtle rim wave
        edge_wave = 0.03 * cap_radius * math.pow(u, 3) * math.sin(6 * 2.0 * math.pi * (r / cap_radius))
        
        ring = []
        for j in range(cap_segs):
            ang = 2.0 * math.pi * j / cap_segs
            w = edge_wave * math.sin(5 * ang + seed)
            vx = cap_cx + (r + w * 0.5) * math.cos(ang)
            vy = cap_cy + (r + w * 0.5) * math.sin(ang)
            ring.append(bm.verts.new((vx, vy, z + w)))
        top_grid.append(ring)

    # Top Cap Faces
    for j in range(cap_segs):
        j_next = (j + 1) % cap_segs
        f = bm.faces.new((apex_v, top_grid[0][j], top_grid[0][j_next]))
        f.material_index = 1

    for i in range(cap_rings - 1):
        for j in range(cap_segs):
            j_next = (j + 1) % cap_segs
            f = bm.faces.new((
                top_grid[i][j],
                top_grid[i][j_next],
                top_grid[i + 1][j_next],
                top_grid[i + 1][j]
            ))
            f.material_index = 1

    # Cap Underside Cavity
    under_ring = []
    under_r = stem_r_top * 1.1
    for j in range(cap_segs):
        ang = 2.0 * math.pi * j / cap_segs
        vx = cap_cx + under_r * math.cos(ang)
        vy = cap_cy + under_r * math.sin(ang)
        vz = cap_z_base - 0.02
        under_ring.append(bm.verts.new((vx, vy, vz)))

    # Inset Rim connecting top cap rim to underside
    rim_verts = top_grid[-1]
    for j in range(cap_segs):
        j_next = (j + 1) % cap_segs
        f = bm.faces.new((
            rim_verts[j],
            rim_verts[j_next],
            under_ring[j_next],
            under_ring[j]
        ))
        f.material_index = 1

    # 3. Radiating Gills (Safely contained under the cap)
    for g in range(num_gills):
        ang = 2.0 * math.pi * g / num_gills
        
        # Alternating gill lengths for realism
        if g % 4 == 0:
            r_in_fac = 0.18
        elif g % 2 == 0:
            r_in_fac = 0.40
        else:
            r_in_fac = 0.65
            
        r_in = cap_radius * r_in_fac
        r_out = cap_radius * 0.94  # Keep inside cap edge to avoid clipping
        
        z_top_in = cap_z_base + cap_height * (1.0 - math.pow(r_in_fac, 1.5)) - 0.02
        z_top_out = cap_z_base + cap_height * (1.0 - math.pow(0.94, 1.5)) - 0.02
        
        depth = 0.12 * cap_height * (1.0 - 0.3 * r_in_fac)
        
        cos_a, sin_a = math.cos(ang), math.sin(ang)
        p_ti = (cap_cx + r_in * cos_a, cap_cy + r_in * sin_a, z_top_in)
        p_to = (cap_cx + r_out * cos_a, cap_cy + r_out * sin_a, z_top_out)
        p_bo = (cap_cx + r_out * cos_a, cap_cy + r_out * sin_a, z_top_out - depth * 0.5)
        p_bi = (cap_cx + r_in * cos_a, cap_cy + r_in * sin_a, z_top_in - depth)
        
        v1 = bm.verts.new(p_ti)
        v2 = bm.verts.new(p_to)
        v3 = bm.verts.new(p_bo)
        v4 = bm.verts.new(p_bi)
        f = bm.faces.new((v1, v2, v3, v4))
        f.material_index = 2

    bm.to_mesh(mesh)
    bm.free()

    obj = bpy.data.objects.new(name, mesh)
    return obj

# --------------------------------------------------------------------
# Shared Mound Base Generator
# --------------------------------------------------------------------
def generate_base_mound(name="SharedBase", radius=1.8, height=0.35, seed=42):
    random.seed(seed)
    mesh = bpy.data.meshes.new(name)
    bm = bmesh.new()

    rings, segs = 14, 36
    center_v = bm.verts.new((0, 0, height))
    
    grid = []
    for i in range(1, rings + 1):
        u = i / rings
        r = radius * u
        z = height * (1.0 - u * u)
        
        ring = []
        for j in range(segs):
            ang = 2.0 * math.pi * j / segs
            n1 = 0.06 * radius * math.sin(3 * ang + u * 4)
            n2 = 0.04 * radius * math.cos(6 * ang - u * 2)
            r_c = max(0.01, r + n1 + n2)
            z_c = max(-0.05, z + 0.4 * (n1 + n2))
            
            ring.append(bm.verts.new((r_c * math.cos(ang), r_c * math.sin(ang), z_c)))
        grid.append(ring)

    for j in range(segs):
        j_next = (j + 1) % segs
        f = bm.faces.new((center_v, grid[0][j], grid[0][j_next]))
        f.material_index = 3

    for i in range(rings - 1):
        for j in range(segs):
            j_next = (j + 1) % segs
            f = bm.faces.new((
                grid[i][j],
                grid[i][j_next],
                grid[i + 1][j_next],
                grid[i + 1][j]
            ))
            f.material_index = 3

    # Bottom sealing face
    bot_v = bm.verts.new((0, 0, -0.05))
    for j in range(segs):
        j_next = (j + 1) % segs
        f = bm.faces.new((bot_v, grid[-1][j_next], grid[-1][j]))
        f.material_index = 3

    bm.to_mesh(mesh)
    bm.free()

    obj = bpy.data.objects.new(name, mesh)
    return obj

# --------------------------------------------------------------------
# Assembly & Scene Setup
# --------------------------------------------------------------------

# Main Mushroom
m_main = generate_mushroom(
    name="Main_Mushroom",
    cap_radius=1.35,
    cap_height=0.48,
    stem_height=2.4,
    stem_r_base=0.22,
    stem_r_top=0.15,
    tilt=(0.15, 0.06),
    has_ring=True,
    num_gills=72,
    seed=10
)

# Companion Mushroom 1 (Medium)
m_comp1 = generate_mushroom(
    name="Companion_Medium",
    cap_radius=0.75,
    cap_height=0.36,
    stem_height=1.5,
    stem_r_base=0.15,
    stem_r_top=0.10,
    tilt=(-0.20, -0.08),
    has_ring=True,
    num_gills=52,
    seed=25
)
m_comp1.location = (0.85, -0.35, 0.05)
m_comp1.rotation_euler = (math.radians(10), math.radians(-12), math.radians(20))

# Companion Mushroom 2 (Small)
m_comp2 = generate_mushroom(
    name="Companion_Small",
    cap_radius=0.45,
    cap_height=0.28,
    stem_height=0.95,
    stem_r_base=0.10,
    stem_r_top=0.07,
    tilt=(0.12, -0.15),
    has_ring=False,
    num_gills=36,
    seed=55
)
m_comp2.location = (-0.75, 0.45, 0.02)
m_comp2.rotation_euler = (math.radians(-8), math.radians(15), math.radians(-35))

# Shared Earth Base
base_mound = generate_base_mound(name="Soil_Base", radius=1.85, height=0.35, seed=77)

# Link objects to active collection
col = bpy.context.collection
for o in [m_main, m_comp1, m_comp2, base_mound]:
    col.objects.link(o)

# Assign Material Slots to Objects before joining
for o in [m_main, m_comp1, m_comp2, base_mound]:
    o.data.materials.append(mat_stem)  # Slot 0
    o.data.materials.append(mat_cap)   # Slot 1
    o.data.materials.append(mat_gill)  # Slot 2
    o.data.materials.append(mat_soil)  # Slot 3

# Join into a single mesh object
bpy.ops.object.select_all(action='DESELECT')
for o in [m_main, m_comp1, m_comp2, base_mound]:
    o.select_set(True)

bpy.context.view_layer.objects.active = m_main
bpy.ops.object.join()

final_cluster = bpy.context.active_object
final_cluster.name = "Mushroom_Cluster"

# Smooth shading and subdivision modifier for organic look
for poly in final_cluster.data.polygons:
    poly.use_smooth = True

subsurf = final_cluster.modifiers.new(name="Subdivision", type='SUBSURF')
subsurf.levels = 1
subsurf.render_levels = 2