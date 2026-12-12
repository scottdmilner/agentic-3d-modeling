import bpy
import bmesh
import math
import random
from mathutils import Vector

# -----------------------------------------------------------------------------
# 1. Clear scene
# -----------------------------------------------------------------------------
bpy.ops.object.select_all(action='SELECT')
bpy.ops.object.delete(confirm=False)

for collection in [bpy.data.meshes, bpy.data.materials, bpy.data.cameras, bpy.data.lights]:
    for block in list(collection):
        collection.remove(block)

# -----------------------------------------------------------------------------
# 2. Materials Setup
# -----------------------------------------------------------------------------
def create_material(name, color_rgba, roughness=0.6):
    mat = bpy.data.materials.new(name=name)
    mat.diffuse_color = color_rgba
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    nodes.clear()
    
    bsdf = nodes.new(type='ShaderNodeBsdfPrincipled')
    bsdf.inputs['Base Color'].default_value = color_rgba
    bsdf.inputs['Roughness'].default_value = roughness
    
    output = nodes.new(type='ShaderNodeOutputMaterial')
    mat.node_tree.links.new(bsdf.outputs['BSDF'], output.inputs['Surface'])
    return mat

mat_bowl = create_material("PastelPurpleBowl", (0.68, 0.58, 0.82, 1.0), roughness=0.35)
mat_soil = create_material("SandySoil", (0.55, 0.44, 0.32, 1.0), roughness=0.9)
mat_cap1 = create_material("MushroomCap_Peach", (0.82, 0.42, 0.32, 1.0), roughness=0.5)
mat_cap2 = create_material("MushroomCap_Cream", (0.88, 0.78, 0.64, 1.0), roughness=0.5)
mat_stem = create_material("MushroomStem", (0.90, 0.88, 0.82, 1.0), roughness=0.45)
mat_gills = create_material("MushroomGills", (0.45, 0.35, 0.28, 1.0), roughness=0.7)
mat_pebble = create_material("SoilPebble", (0.35, 0.32, 0.30, 1.0), roughness=0.8)

# -----------------------------------------------------------------------------
# 3. Wide Shallow Bowl Container
# -----------------------------------------------------------------------------
def create_bowl():
    bm = bmesh.new()
    segments = 64
    
    # Profile curve (r, z) defining a wide, shallow bowl
    profile = [
        (0.00, 0.00),
        (1.20, 0.00),
        (1.40, 0.05),
        (1.80, 0.35),
        (2.00, 0.65),
        (2.02, 0.75),
        (1.98, 0.78),
        (1.90, 0.75),
        (1.72, 0.48),
        (1.35, 0.22),
        (0.00, 0.20),
    ]
    
    rings = []
    for r, z in profile:
        if r == 0.0:
            v = bm.verts.new((0, 0, z))
            rings.append([v])
        else:
            ring = []
            for i in range(segments):
                ang = 2.0 * math.pi * i / segments
                v = bm.verts.new((r * math.cos(ang), r * math.sin(ang), z))
                ring.append(v)
            rings.append(ring)
            
    for idx in range(len(rings) - 1):
        r1 = rings[idx]
        r2 = rings[idx + 1]
        if len(r1) == 1 and len(r2) > 1:
            for i in range(segments):
                i_next = (i + 1) % segments
                bm.faces.new([r1[0], r2[i], r2[i_next]])
        elif len(r1) > 1 and len(r2) == 1:
            for i in range(segments):
                i_next = (i + 1) % segments
                bm.faces.new([r2[0], r1[i_next], r1[i]])
        else:
            for i in range(segments):
                i_next = (i + 1) % segments
                bm.faces.new([r1[i], r1[i_next], r2[i_next], r2[i]])
                
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    mesh = bpy.data.meshes.new("BowlMesh")
    bm.to_mesh(mesh)
    bm.free()
    
    obj = bpy.data.objects.new("PastelPurpleBowl", mesh)
    obj.data.materials.append(mat_bowl)
    
    subsurf = obj.modifiers.new(name="Subsurf", type='SUBSURF')
    subsurf.render_levels = 2
    subsurf.levels = 2
    
    for p in mesh.polygons:
        p.use_smooth = True
        
    return obj

# -----------------------------------------------------------------------------
# 4. Sandy Soil Surface
# -----------------------------------------------------------------------------
def create_soil():
    bm = bmesh.new()
    rings = 20
    segments = 48
    radius = 1.90
    base_z = 0.62
    
    center_v = bm.verts.new((0, 0, base_z + 0.08))
    ring_verts = [[center_v]]
    rng = random.Random(1234)
    
    for r_idx in range(1, rings + 1):
        frac = r_idx / rings
        r_dist = radius * frac
        z_curr = base_z + 0.08 * math.cos(frac * math.pi * 0.5)
        
        current_ring = []
        for i in range(segments):
            ang = 2.0 * math.pi * i / segments
            noise_z = 0.015 * (math.sin(ang * 6) + math.cos(r_dist * 10) + (rng.random() - 0.5) * 0.5)
            noise_r = 0.01 * (rng.random() - 0.5)
            
            vx = (r_dist + noise_r) * math.cos(ang)
            vy = (r_dist + noise_r) * math.sin(ang)
            vz = z_curr + noise_z
            
            v = bm.verts.new((vx, vy, vz))
            current_ring.append(v)
        ring_verts.append(current_ring)
        
    for r_idx in range(rings):
        r1 = ring_verts[r_idx]
        r2 = ring_verts[r_idx + 1]
        if len(r1) == 1:
            for i in range(segments):
                i_next = (i + 1) % segments
                bm.faces.new([r1[0], r2[i], r2[i_next]])
        else:
            for i in range(segments):
                i_next = (i + 1) % segments
                bm.faces.new([r1[i], r1[i_next], r2[i_next], r2[i]])
                
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    mesh = bpy.data.meshes.new("SoilMesh")
    bm.to_mesh(mesh)
    bm.free()
    
    obj = bpy.data.objects.new("SandySoil", mesh)
    obj.data.materials.append(mat_soil)
    for p in mesh.polygons:
        p.use_smooth = True
    return obj

# -----------------------------------------------------------------------------
# 5. Pebbles
# -----------------------------------------------------------------------------
def create_pebbles(count=35):
    bm = bmesh.new()
    rng = random.Random(5678)
    
    for _ in range(count):
        r_dist = rng.uniform(0.2, 1.6)
        ang = rng.uniform(0, 2 * math.pi)
        px = r_dist * math.cos(ang)
        py = r_dist * math.sin(ang)
        pz = 0.62 + 0.08 * math.cos((r_dist / 1.90) * math.pi * 0.5)
        
        sx = rng.uniform(0.04, 0.09)
        sy = sx * rng.uniform(0.7, 1.3)
        sz = rng.uniform(0.02, 0.05)
        
        sub_bm = bmesh.new()
        bmesh.ops.create_icosphere(sub_bm, subdivisions=2, radius=1.0)
        
        for v in sub_bm.verts:
            vx = v.co.x * sx
            vy = v.co.y * sy
            vz = v.co.z * sz
            v.co = Vector((vx + px, vy + py, vz + pz))
            
        for v in sub_bm.verts:
            bm.verts.new(v.co)
        bm.verts.ensure_lookup_table()
        
        vert_offset = len(bm.verts) - len(sub_bm.verts)
        for f in sub_bm.faces:
            bm.faces.new([bm.verts[vert_offset + v.index] for v in f.verts])
            
        sub_bm.free()
        
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    mesh = bpy.data.meshes.new("PebblesMesh")
    bm.to_mesh(mesh)
    bm.free()
    
    obj = bpy.data.objects.new("SoilPebbles", mesh)
    obj.data.materials.append(mat_pebble)
    for p in mesh.polygons:
        p.use_smooth = True
    return obj

# -----------------------------------------------------------------------------
# 6. Mushroom Generator
# -----------------------------------------------------------------------------
def build_mushroom(
    cap_radius=0.6,
    cap_height=0.25,
    stem_height=1.4,
    stem_r_base=0.10,
    stem_r_top=0.06,
    stem_bend=(0.15, 0.05),
    cap_mat=mat_cap1,
    seed=1
):
    rng = random.Random(seed)
    
    # Stem mesh
    bm_stem = bmesh.new()
    steps = 16
    segments = 16
    
    dx, dy = stem_bend
    p0 = Vector((0, 0, 0))
    p1 = Vector((dx * 0.5 + rng.uniform(-0.05, 0.05), dy * 0.5 + rng.uniform(-0.05, 0.05), stem_height * 0.5))
    p2 = Vector((dx, dy, stem_height))
    
    def get_stem_pt(t):
        return (1 - t)**2 * p0 + 2 * (1 - t) * t * p1 + t**2 * p2
        
    stem_rings = []
    for s in range(steps + 1):
        t = s / steps
        center = get_stem_pt(t)
        
        t_next = get_stem_pt(min(1.0, t + 0.01))
        tangent = (t_next - center).normalized() if (t_next - center).length > 0 else Vector((0,0,1))
        
        up = Vector((0, 0, 1))
        if abs(tangent.dot(up)) > 0.9:
            up = Vector((1, 0, 0))
        right = tangent.cross(up).normalized()
        normal = right.cross(tangent).normalized()
        
        r = stem_r_base * (1.0 - t) + stem_r_top * t
        if t < 0.1:
            r *= (1.2 - t * 2.0)
            
        ring_flare = 0.0
        if 0.65 <= t <= 0.75:
            ring_flare = math.sin((t - 0.65) / 0.10 * math.pi) * 0.08
            
        r_final = r + ring_flare
        
        ring_v = []
        for i in range(segments):
            ang = 2.0 * math.pi * i / segments
            disp = (right * math.cos(ang) + normal * math.sin(ang)) * r_final
            v = bm_stem.verts.new(center + disp)
            ring_v.append(v)
        stem_rings.append(ring_v)
        
    for s in range(steps):
        r1 = stem_rings[s]
        r2 = stem_rings[s + 1]
        for i in range(segments):
            i_next = (i + 1) % segments
            bm_stem.faces.new([r1[i], r1[i_next], r2[i_next], r2[i]])
            
    bmesh.ops.recalc_face_normals(bm_stem, faces=bm_stem.faces)
    stem_mesh = bpy.data.meshes.new("StemMesh")
    bm_stem.to_mesh(stem_mesh)
    bm_stem.free()
    
    stem_obj = bpy.data.objects.new("MushroomStem", stem_mesh)
    stem_obj.data.materials.append(mat_stem)
    for p in stem_mesh.polygons:
        p.use_smooth = True
        
    # Cap mesh
    bm_cap = bmesh.new()
    cap_rings = 14
    cap_segments = 36
    
    cap_verts = []
    wobble_freq = rng.randint(4, 7)
    
    for r_idx in range(cap_rings + 1):
        u = r_idx / cap_rings
        if u <= 0.85:
            u_norm = u / 0.85
            r_curr = cap_radius * u_norm
            z_curr = cap_height * (1.0 - u_norm**1.6)
        else:
            u_under = (u - 0.85) / 0.15
            r_curr = cap_radius * (1.0 - 0.08 * u_under)
            z_curr = -0.05 * u_under * cap_height
            
        ring_v = []
        for i in range(cap_segments):
            ang = 2.0 * math.pi * i / cap_segments
            wobble = 0.03 * cap_radius * math.sin(ang * wobble_freq)
            rw = r_curr + wobble * (u ** 2)
            
            vx = p2.x + rw * math.cos(ang)
            vy = p2.y + rw * math.sin(ang)
            vz = p2.z + z_curr
            
            v = bm_cap.verts.new((vx, vy, vz))
            ring_v.append(v)
        cap_verts.append(ring_v)
        
    for r_idx in range(cap_rings):
        r1 = cap_verts[r_idx]
        r2 = cap_verts[r_idx + 1]
        for i in range(cap_segments):
            i_next = (i + 1) % cap_segments
            bm_cap.faces.new([r1[i], r1[i_next], r2[i_next], r2[i]])
            
    top_v = bm_cap.verts.new(p2 + Vector((0, 0, cap_height + 0.01)))
    for i in range(cap_segments):
        i_next = (i + 1) % cap_segments
        bm_cap.faces.new([top_v, cap_verts[0][i], cap_verts[0][i_next]])
        
    bmesh.ops.recalc_face_normals(bm_cap, faces=bm_cap.faces)
    cap_mesh = bpy.data.meshes.new("CapMesh")
    bm_cap.to_mesh(cap_mesh)
    bm_cap.free()
    
    cap_obj = bpy.data.objects.new("MushroomCap", cap_mesh)
    cap_obj.data.materials.append(cap_mat)
    for p in cap_mesh.polygons:
        p.use_smooth = True
        
    # Gills mesh
    bm_gills = bmesh.new()
    num_gills = 40
    r_in = stem_r_top * 1.1
    r_out = cap_radius * 0.92
    z_g_top = p2.z + cap_height * 0.1
    z_g_bot = p2.z - 0.02
    
    for g in range(num_gills):
        ang = 2.0 * math.pi * g / num_gills
        cos_a = math.cos(ang)
        sin_a = math.sin(ang)
        nx = -sin_a * 0.005
        ny = cos_a * 0.005
        
        v1 = bm_gills.verts.new((p2.x + r_in * cos_a + nx, p2.y + r_in * sin_a + ny, z_g_top))
        v2 = bm_gills.verts.new((p2.x + r_out * cos_a + nx, p2.y + r_out * sin_a + ny, z_g_top))
        v3 = bm_gills.verts.new((p2.x + r_out * cos_a + nx, p2.y + r_out * sin_a + ny, z_g_bot))
        v4 = bm_gills.verts.new((p2.x + r_in * cos_a + nx, p2.y + r_in * sin_a + ny, z_g_bot - 0.03))
        
        bm_gills.faces.new([v1, v2, v3, v4])
        
    bmesh.ops.recalc_face_normals(bm_gills, faces=bm_gills.faces)
    gills_mesh = bpy.data.meshes.new("GillsMesh")
    bm_gills.to_mesh(gills_mesh)
    bm_gills.free()
    
    gills_obj = bpy.data.objects.new("MushroomGills", gills_mesh)
    gills_obj.data.materials.append(mat_gills)
    
    return stem_obj, cap_obj, gills_obj

# -----------------------------------------------------------------------------
# 7. Instantiate Scene
# -----------------------------------------------------------------------------
scene_col = bpy.context.scene.collection

bowl_obj = create_bowl()
scene_col.objects.link(bowl_obj)

soil_obj = create_soil()
scene_col.objects.link(soil_obj)

pebbles_obj = create_pebbles()
scene_col.objects.link(pebbles_obj)

mush_configs = [
    (0.0, 0.0, 0.70, 0.28, 1.45, 0.11, 0.07, (-0.18, 0.10), mat_cap1, 10),
    (0.55, 0.25, 0.55, 0.22, 1.20, 0.09, 0.06, (0.15, -0.10), mat_cap2, 20),
    (-0.60, 0.35, 0.50, 0.20, 1.05, 0.08, 0.05, (-0.12, -0.08), mat_cap1, 30),
    (0.30, -0.65, 0.45, 0.18, 0.85, 0.07, 0.045, (0.10, 0.12), mat_cap2, 40),
    (-0.50, -0.45, 0.38, 0.15, 0.65, 0.06, 0.04, (-0.08, 0.08), mat_cap2, 50),
]

for idx, (px, py, cr, ch, sh, sr1, sr2, bend, cmat, sd) in enumerate(mush_configs):
    stem_o, cap_o, gills_o = build_mushroom(
        cap_radius=cr, cap_height=ch, stem_height=sh,
        stem_r_base=sr1, stem_r_top=sr2, stem_bend=bend,
        cap_mat=cmat, seed=sd
    )
    
    soil_z = 0.62 + 0.08 * math.cos((math.hypot(px, py) / 1.90) * math.pi * 0.5)
    
    for obj in (stem_o, cap_o, gills_o):
        obj.location = (px, py, soil_z)
        scene_col.objects.link(obj)