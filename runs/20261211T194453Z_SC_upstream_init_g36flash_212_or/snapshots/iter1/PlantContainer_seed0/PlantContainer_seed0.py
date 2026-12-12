import bpy
import bmesh
import math
import random
from mathutils import Vector

# Clear existing scene objects and data
bpy.ops.object.select_all(action='SELECT')
bpy.ops.object.delete(confirm=False)

for block in bpy.data.meshes:
    bpy.data.meshes.remove(block)
for block in bpy.data.materials:
    bpy.data.materials.remove(block)
for block in bpy.data.cameras:
    bpy.data.cameras.remove(block)
for block in bpy.data.lights:
    bpy.data.lights.remove(block)

# -----------------------------------------------------------------------------
# Material Creation Helper
# -----------------------------------------------------------------------------
def create_material(name, base_color, roughness=0.5, metallic=0.0):
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    bsdf = nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs['Base Color'].default_value = base_color
        bsdf.inputs['Roughness'].default_value = roughness
        if 'Metallic' in bsdf.inputs:
            bsdf.inputs['Metallic'].default_value = metallic
    return mat

# Pastel & natural color palette
mat_bowl = create_material("PastelPurpleBowl", (0.52, 0.42, 0.68, 1.0), roughness=0.3)
mat_soil = create_material("SandySoil", (0.38, 0.30, 0.22, 1.0), roughness=0.9)
mat_cap1 = create_material("MushroomCap_Peach", (0.75, 0.38, 0.28, 1.0), roughness=0.5)
mat_cap2 = create_material("MushroomCap_Cream", (0.82, 0.70, 0.55, 1.0), roughness=0.55)
mat_stem = create_material("MushroomStem", (0.85, 0.82, 0.75, 1.0), roughness=0.4)
mat_gills = create_material("MushroomGills", (0.50, 0.38, 0.30, 1.0), roughness=0.6)
mat_pebble = create_material("SoilPebble", (0.25, 0.22, 0.20, 1.0), roughness=0.85)

scene_collection = bpy.context.scene.collection

# -----------------------------------------------------------------------------
# 1. Wide Shallow Container (Pastel Purple Bowl)
# -----------------------------------------------------------------------------
def create_bowl_mesh(name, mat):
    bm = bmesh.new()
    segments = 64
    
    # Outer/inner profile curve points (X radius, Z height)
    profile = [
        (0.000, 0.000),      # Center base bottom
        (0.140, 0.000),      # Outer base foot ring
        (0.150, 0.008),      # Base curve transition
        (0.220, 0.035),      # Lower bowl curve expansion
        (0.280, 0.075),      # Upper body flare
        (0.285, 0.095),      # Outer rim top peak
        (0.280, 0.100),      # Lip curve
        (0.270, 0.098),      # Inner rim top
        (0.260, 0.082),      # Soil contact lip
        (0.250, 0.050),      # Inner bowl bottom edge
        (0.000, 0.050),      # Inner bowl center floor
    ]
    
    rings = []
    for x, z in profile:
        if x == 0.0:
            v = bm.verts.new((0, 0, z))
            rings.append([v])
        else:
            ring_v = []
            for i in range(segments):
                angle = 2.0 * math.pi * i / segments
                vx = x * math.cos(angle)
                vy = x * math.sin(angle)
                v = bm.verts.new((vx, vy, z))
                ring_v.append(v)
            rings.append(ring_v)
            
    for r in range(len(rings) - 1):
        r1 = rings[r]
        r2 = rings[r + 1]
        
        if len(r1) == 1 and len(r2) > 1:
            for i in range(segments):
                i_next = (i + 1) % segments
                bm.faces.new([r1[0], r2[i], r2[i_next]])
        elif len(r1) > 1 and len(r2) == 1:
            for i in range(segments):
                i_next = (i + 1) % segments
                bm.faces.new([r2[0], r1[i_next], r1[i]])
        elif len(r1) == segments and len(r2) == segments:
            for i in range(segments):
                i_next = (i + 1) % segments
                bm.faces.new([r1[i], r1[i_next], r2[i_next], r2[i]])
                
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    
    obj = bpy.data.objects.new(name, mesh)
    obj.data.materials.append(mat)
    
    subsurf = obj.modifiers.new(name="Subsurf", type='SUBSURF')
    subsurf.render_levels = 2
    subsurf.levels = 2
    
    for poly in mesh.polygons:
        poly.use_smooth = True
        
    return obj

bowl_obj = create_bowl_mesh("PastelPurpleBowl", mat_bowl)
scene_collection.objects.link(bowl_obj)

# -----------------------------------------------------------------------------
# 2. Sandy Soil Surface
# -----------------------------------------------------------------------------
def create_soil_mesh(name, mat, radius=0.265, base_height=0.082):
    bm = bmesh.new()
    rings = 24
    segments = 48
    
    center_v = bm.verts.new((0, 0, base_height + 0.015))
    ring_verts = [[center_v]]
    
    rng = random.Random(42)
    
    for r in range(1, rings + 1):
        frac = r / rings
        r_dist = radius * frac
        z_base = base_height + 0.015 * (1.0 - (frac ** 1.5))
        
        current_ring = []
        for i in range(segments):
            angle = 2.0 * math.pi * i / segments
            noise_z = 0.002 * (math.sin(angle * 7) + math.cos(r_dist * 35.0) + (rng.random() - 0.5) * 0.8)
            noise_r = 0.001 * (math.cos(angle * 5) + (rng.random() - 0.5))
            
            curr_r = r_dist + noise_r
            vx = curr_r * math.cos(angle)
            vy = curr_r * math.sin(angle)
            vz = z_base + noise_z
            
            v = bm.verts.new((vx, vy, vz))
            current_ring.append(v)
        ring_verts.append(current_ring)
        
    for r in range(rings):
        r1 = ring_verts[r]
        r2 = ring_verts[r + 1]
        if len(r1) == 1:
            for i in range(segments):
                i_next = (i + 1) % segments
                bm.faces.new([r1[0], r2[i], r2[i_next]])
        else:
            for i in range(segments):
                i_next = (i + 1) % segments
                bm.faces.new([r1[i], r1[i_next], r2[i_next], r2[i]])
                
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    
    obj = bpy.data.objects.new(name, mesh)
    obj.data.materials.append(mat)
    
    for poly in mesh.polygons:
        poly.use_smooth = True
        
    return obj

soil_obj = create_soil_mesh("SandySoilSurface", mat_soil)
scene_collection.objects.link(soil_obj)

# Scatter pebbles
def add_pebbles(mat, count=30):
    rng = random.Random(88)
    for i in range(count):
        r = rng.uniform(0.04, 0.22)
        ang = rng.uniform(0, 2 * math.pi)
        x = r * math.cos(ang)
        y = r * math.sin(ang)
        z = 0.082 + 0.012 * (1.0 - (r / 0.265)**1.5)
        
        scale_x = rng.uniform(0.005, 0.012)
        scale_y = scale_x * rng.uniform(0.7, 1.3)
        scale_z = rng.uniform(0.003, 0.007)
        
        bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=2, radius=1.0, location=(x, y, z))
        pebble = bpy.context.active_object
        pebble.name = f"SoilPebble_{i}"
        pebble.scale = (scale_x, scale_y, scale_z)
        pebble.rotation_euler = (rng.uniform(-0.3, 0.3), rng.uniform(-0.3, 0.3), rng.uniform(0, 6.28))
        pebble.data.materials.append(mat)
        
        for p in pebble.data.polygons:
            p.use_smooth = True

add_pebbles(mat_pebble)

# -----------------------------------------------------------------------------
# 3. Procedural Mushroom Generator
# -----------------------------------------------------------------------------
def generate_mushroom_mesh(
    cap_radius=0.08,
    cap_height=0.035,
    stem_height=0.20,
    stem_r_base=0.014,
    stem_r_top=0.008,
    stem_curve_offset=(0.02, 0.01),
    num_gills=40,
    has_ring=True,
    cap_flatness=1.0,
    cap_color_mat=None,
    stem_color_mat=None,
    gills_color_mat=None,
    seed=0
):
    rng = random.Random(seed)
    bm = bmesh.new()
    
    # --- STEM ---
    dx, dy = stem_curve_offset
    p0 = Vector((0, 0, 0))
    p1 = Vector((dx * 0.45 + (rng.random() - 0.5) * 0.008, dy * 0.45 + (rng.random() - 0.5) * 0.008, stem_height * 0.5))
    p2 = Vector((dx, dy, stem_height))
    
    def get_stem_point(t):
        return (1 - t)**2 * p0 + 2 * (1 - t) * t * p1 + t**2 * p2

    def get_stem_tangent(t):
        return (2 * (1 - t) * (p1 - p0) + 2 * t * (p2 - p1)).normalized()

    stem_steps = 18
    stem_segments = 16
    stem_verts_grid = []
    
    for s in range(stem_steps + 1):
        t = s / stem_steps
        center = get_stem_point(t)
        tangent = get_stem_tangent(t)
        
        up = Vector((0, 0, 1))
        if abs(tangent.dot(up)) > 0.9:
            up = Vector((1, 0, 0))
        right = tangent.cross(up).normalized()
        normal = right.cross(tangent).normalized()
        
        r = stem_r_base * (1.0 - 0.45 * t) + stem_r_top * t
        if t < 0.15:
            r *= 1.35 - 2.0 * (t - 0.075)**2
        
        ring_factor = 0.0
        if has_ring and 0.65 <= t <= 0.77:
            ring_factor = math.sin((t - 0.65) / 0.12 * math.pi) * (stem_r_base * 0.5)
            
        r_total = r + ring_factor
        
        ring_v = []
        for i in range(stem_segments):
            angle = 2.0 * math.pi * i / stem_segments
            rib = 1.0 + 0.03 * math.sin(angle * 6)
            disp = (right * math.cos(angle) + normal * math.sin(angle)) * (r_total * rib)
            v = bm.verts.new(center + disp)
            ring_v.append(v)
        stem_verts_grid.append(ring_v)
        
    for s in range(stem_steps):
        r1 = stem_verts_grid[s]
        r2 = stem_verts_grid[s + 1]
        for i in range(stem_segments):
            i_next = (i + 1) % stem_segments
            f = bm.faces.new([r1[i], r1[i_next], r2[i_next], r2[i]])
            f.material_index = 1

    # --- BROAD CAP ---
    cap_top_z = cap_height * (0.85 / cap_flatness)
    cap_rings = 12
    cap_segments = 36
    cap_verts_grid = []
    
    wobble_freq = rng.randint(4, 7)
    wobble_amp = cap_radius * 0.04
    
    for r_idx in range(cap_rings + 1):
        u = r_idx / cap_rings
        
        if u <= 0.82:
            u_norm = u / 0.82
            r_curr = cap_radius * u_norm
            z_curr = cap_top_z * (1.0 - (u_norm ** (1.5 * cap_flatness)))
        else:
            u_under = (u - 0.82) / 0.18
            r_curr = cap_radius * (1.0 - 0.08 * u_under)
            z_curr = -0.008 * u_under * cap_height
            
        ring_v = []
        for i in range(cap_segments):
            angle = 2.0 * math.pi * i / cap_segments
            wobble = wobble_amp * math.sin(angle * wobble_freq)
            r_w = r_curr + wobble * (u ** 2)
            
            vx = p2.x + r_w * math.cos(angle)
            vy = p2.y + r_w * math.sin(angle)
            vz = p2.z + z_curr
            
            v = bm.verts.new((vx, vy, vz))
            ring_v.append(v)
        cap_verts_grid.append(ring_v)
        
    for r_idx in range(cap_rings):
        r1 = cap_verts_grid[r_idx]
        r2 = cap_verts_grid[r_idx + 1]
        for i in range(cap_segments):
            i_next = (i + 1) % cap_segments
            f = bm.faces.new([r1[i], r1[i_next], r2[i_next], r2[i]])
            f.material_index = 0

    center_top_v = bm.verts.new(p2 + Vector((0, 0, cap_top_z + 0.001)))
    for i in range(cap_segments):
        i_next = (i + 1) % cap_segments
        f = bm.faces.new([center_top_v, cap_verts_grid[0][i], cap_verts_grid[0][i_next]])
        f.material_index = 0

    # --- GILLS ---
    r_inner_gills = stem_r_top * 1.2
    r_outer_gills = cap_radius * 0.92
    z_top_gills = p2.z + cap_top_z * 0.15
    z_bot_gills = p2.z - 0.002
    gill_thickness = 0.0008
    
    for g in range(num_gills):
        angle = 2.0 * math.pi * g / num_gills
        is_minor = (g % 2 == 1)
        
        r_start = (r_inner_gills + (r_outer_gills - r_inner_gills) * 0.35) if is_minor else r_inner_gills
        r_end = r_outer_gills
        
        cos_a = math.cos(angle)
        sin_a = math.sin(angle)
        
        nx = -sin_a * (gill_thickness * 0.5)
        ny = cos_a * (gill_thickness * 0.5)
        
        v1_p = Vector((p2.x + r_start * cos_a + nx, p2.y + r_start * sin_a + ny, z_top_gills))
        v1_m = Vector((p2.x + r_start * cos_a - nx, p2.y + r_start * sin_a - ny, z_top_gills))
        
        v2_p = Vector((p2.x + r_end * cos_a + nx, p2.y + r_end * sin_a + ny, z_top_gills + 0.001))
        v2_m = Vector((p2.x + r_end * cos_a - nx, p2.y + r_end * sin_a - ny, z_top_gills + 0.001))
        
        v3_p = Vector((p2.x + r_end * cos_a + nx, p2.y + r_end * sin_a + ny, z_bot_gills))
        v3_m = Vector((p2.x + r_end * cos_a - nx, p2.y + r_end * sin_a - ny, z_bot_gills))
        
        v4_p = Vector((p2.x + r_start * cos_a + nx, p2.y + r_start * sin_a + ny, z_bot_gills - 0.004))
        v4_m = Vector((p2.x + r_start * cos_a - nx, p2.y + r_start * sin_a - ny, z_bot_gills - 0.004))
        
        v1 = bm.verts.new(v1_p)
        v2 = bm.verts.new(v2_p)
        v3 = bm.verts.new(v3_p)
        v4 = bm.verts.new(v4_p)
        
        v1_b = bm.verts.new(v1_m)
        v2_b = bm.verts.new(v2_m)
        v3_b = bm.verts.new(v3_m)
        v4_b = bm.verts.new(v4_m)
        
        f1 = bm.faces.new([v1, v2, v3, v4])
        f1.material_index = 2
        f2 = bm.faces.new([v4_b, v3_b, v2_b, v1_b])
        f2.material_index = 2

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    
    mesh = bpy.data.meshes.new("MushroomMesh")
    bm.to_mesh(mesh)
    bm.free()
    
    obj = bpy.data.objects.new("MushroomPlant", mesh)
    obj.data.materials.append(cap_color_mat)
    obj.data.materials.append(stem_color_mat)
    obj.data.materials.append(gills_color_mat)
    
    for poly in mesh.polygons:
        poly.use_smooth = True
        
    return obj

# -----------------------------------------------------------------------------
# 4. Instantiate Mushroom Cluster
# -----------------------------------------------------------------------------
mushrooms_data = [
    {
        "pos": (-0.03, -0.02, 0.088),
        "rot": (0.08, -0.10, 0.2),
        "cap_r": 0.095, "cap_h": 0.035, "stem_h": 0.21,
        "stem_r1": 0.015, "stem_r2": 0.009, "curve": (-0.025, 0.015),
        "gills": 44, "ring": True, "flatness": 1.2,
        "cap_mat": mat_cap1, "seed": 101
    },
    {
        "pos": (0.08, 0.03, 0.089),
        "rot": (-0.08, 0.08, -0.4),
        "cap_r": 0.080, "cap_h": 0.032, "stem_h": 0.17,
        "stem_r1": 0.013, "stem_r2": 0.008, "curve": (0.02, -0.015),
        "gills": 38, "ring": True, "flatness": 1.1,
        "cap_mat": mat_cap2, "seed": 202
    },
    {
        "pos": (-0.09, 0.08, 0.086),
        "rot": (0.10, 0.08, 0.8),
        "cap_r": 0.070, "cap_h": 0.028, "stem_h": 0.14,
        "stem_r1": 0.012, "stem_r2": 0.007, "curve": (-0.018, -0.01),
        "gills": 36, "ring": True, "flatness": 1.3,
        "cap_mat": mat_cap1, "seed": 303
    },
    {
        "pos": (0.04, -0.10, 0.088),
        "rot": (-0.12, -0.04, -0.2),
        "cap_r": 0.055, "cap_h": 0.024, "stem_h": 0.11,
        "stem_r1": 0.010, "stem_r2": 0.006, "curve": (0.01, 0.015),
        "gills": 30, "ring": False, "flatness": 0.95,
        "cap_mat": mat_cap2, "seed": 404
    },
    {
        "pos": (-0.11, -0.05, 0.085),
        "rot": (0.08, -0.12, 0.5),
        "cap_r": 0.035, "cap_h": 0.018, "stem_h": 0.065,
        "stem_r1": 0.008, "stem_r2": 0.005, "curve": (-0.008, 0.008),
        "gills": 22, "ring": False, "flatness": 0.85,
        "cap_mat": mat_cap2, "seed": 606
    },
]

for idx, mdata in enumerate(mushrooms_data):
    m_obj = generate_mushroom_mesh(
        cap_radius=mdata["cap_r"],
        cap_height=mdata["cap_h"],
        stem_height=mdata["stem_h"],
        stem_r_base=mdata["stem_r1"],
        stem_r_top=mdata["stem_r2"],
        stem_curve_offset=mdata["curve"],
        num_gills=mdata["gills"],
        has_ring=mdata["ring"],
        cap_flatness=mdata["flatness"],
        cap_color_mat=mdata["cap_mat"],
        stem_color_mat=mat_stem,
        gills_color_mat=mat_gills,
        seed=mdata["seed"]
    )
    m_obj.name = f"Mushroom_{idx+1}"
    m_obj.location = mdata["pos"]
    m_obj.rotation_euler = mdata["rot"]
    scene_collection.objects.link(m_obj)

# -----------------------------------------------------------------------------
# 5. Perspective Camera & Balanced Studio Lighting
# -----------------------------------------------------------------------------
cam_data = bpy.data.cameras.new(name="PerspectiveCamera")
cam_data.lens = 50
cam_obj = bpy.data.objects.new("Camera", cam_data)
scene_collection.objects.link(cam_obj)

cam_obj.location = (0.60, -0.70, 0.50)
target_loc = Vector((0.0, 0.0, 0.12))
direction = target_loc - cam_obj.location
cam_obj.rotation_euler = direction.to_track_quat('-Z', 'Y').to_euler()

bpy.context.scene.camera = cam_obj

# Sun light for natural soft shadow direction
sun_data = bpy.data.lights.new(name="SunLight", type='SUN')
sun_data.energy = 2.2
sun_data.angle = math.radians(15)
sun_obj = bpy.data.objects.new("SunLight", sun_data)
sun_obj.rotation_euler = (math.radians(45), math.radians(15), math.radians(35))
scene_collection.objects.link(sun_obj)

# Soft Fill Light
fill_data = bpy.data.lights.new(name="FillLight", type='AREA')
fill_data.energy = 1.5
fill_data.size = 1.2
fill_obj = bpy.data.objects.new("FillLight", fill_data)
fill_obj.location = (-0.6, -0.5, 0.6)
fill_obj.rotation_euler = (0.8, -0.4, -0.6)
scene_collection.objects.link(fill_obj)

# Set world background softness
world = bpy.context.scene.world
if world and world.use_nodes:
    bg_node = world.node_tree.nodes.get("Background")
    if bg_node:
        bg_node.inputs['Color'].default_value = (0.05, 0.05, 0.06, 1.0)
        bg_node.inputs['Strength'].default_value = 0.5