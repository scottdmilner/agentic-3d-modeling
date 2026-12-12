import bpy
import bmesh
import math
import random
from mathutils import Vector

# -----------------------------------------------------------------------------
# 1. SCENE CLEANUP & SETUP
# -----------------------------------------------------------------------------
if bpy.context.object and bpy.context.object.mode != 'OBJECT':
    bpy.ops.object.mode_set(mode='OBJECT')

bpy.ops.object.select_all(action='SELECT')
bpy.ops.object.delete(use_global=False)

bpy.context.scene.cursor.location = (0, 0, 0)

# -----------------------------------------------------------------------------
# 2. MATERIAL CREATION (Clean untextured Principled BSDFs)
# -----------------------------------------------------------------------------
def create_material(name, base_color, roughness=0.4):
    mat = bpy.data.materials.new(name=name)
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs["Base Color"].default_value = base_color
        bsdf.inputs["Roughness"].default_value = roughness
    return mat

lavender_mat = create_material("Pastel_Lavender", (0.72, 0.65, 0.85, 1.0), roughness=0.35)
soil_mat = create_material("Dark_Soil", (0.12, 0.08, 0.05, 1.0), roughness=0.9)
foliage_mat = create_material("Leaf_Green", (0.08, 0.42, 0.12, 1.0), roughness=0.25)

# -----------------------------------------------------------------------------
# 3. CONTAINER (WIDE SHALLOW BOWL)
# -----------------------------------------------------------------------------
def create_pot():
    bm = bmesh.new()
    
    # Profile curve (radius, height) defining shallow bowl with foot ring and rim
    profile = [
        (0.0,   0.04),   # Inner bottom center
        (1.9,   0.04),   # Inner floor
        (2.1,   0.08),   # Inner fillet
        (2.42,  0.78),   # Inner upper wall
        (2.42,  0.85),   # Rim top inner
        (2.55,  0.85),   # Rim top outer
        (2.55,  0.78),   # Rim outer lip
        (2.25,  0.30),   # Outer wall mid curve
        (1.60,  0.05),   # Outer bottom curve
        (1.40,  0.0),    # Foot outer bottom
        (1.20,  0.0),    # Foot inner bottom
        (1.25,  0.02),   # Under-foot inset
        (0.0,   0.02),   # Bottom center
    ]
    
    segments = 48
    ring_verts = []
    
    for r, z in profile:
        if r < 1e-4:
            v = bm.verts.new((0, 0, z))
            ring_verts.append([v])
        else:
            ring = []
            for i in range(segments):
                angle = 2.0 * math.pi * i / segments
                x = r * math.cos(angle)
                y = r * math.sin(angle)
                ring.append(bm.verts.new((x, y, z)))
            ring_verts.append(ring)
            
    for idx in range(len(profile) - 1):
        list1 = ring_verts[idx]
        list2 = ring_verts[idx+1]
        
        if len(list1) == 1 and len(list2) > 1:
            v_center = list1[0]
            for i in range(segments):
                bm.faces.new((v_center, list2[i], list2[(i + 1) % segments]))
        elif len(list1) > 1 and len(list2) == 1:
            v_center = list2[0]
            for i in range(segments):
                bm.faces.new((v_center, list1[(i + 1) % segments], list1[i]))
        elif len(list1) > 1 and len(list2) > 1:
            for i in range(segments):
                i_next = (i + 1) % segments
                bm.faces.new((list1[i], list1[i_next], list2[i_next], list2[i]))
                
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    
    mesh = bpy.data.meshes.new("PotMesh")
    bm.to_mesh(mesh)
    bm.free()
    
    pot_obj = bpy.data.objects.new("Pot", mesh)
    bpy.context.collection.objects.link(pot_obj)
    pot_obj.data.materials.append(lavender_mat)
    
    for f in pot_obj.data.polygons:
        f.use_smooth = True
        
    # Subsurf for smooth ceramic curve
    subsurf = pot_obj.modifiers.new(name="Subsurf", type='SUBSURF')
    subsurf.levels = 1
    subsurf.render_levels = 1
    
    return pot_obj

# -----------------------------------------------------------------------------
# 4. SOIL SURFACE & CLUMPS
# -----------------------------------------------------------------------------
def create_soil():
    bm = bmesh.new()
    rings = 14
    segments = 36
    
    center_v = bm.verts.new((0, 0, 0.70))
    prev_ring = [center_v]
    
    random.seed(42)
    
    for r_step in range(1, rings + 1):
        r_frac = r_step / rings
        r = r_frac * 2.39
        current_ring = []
        for s in range(segments):
            angle = 2.0 * math.pi * s / segments
            mound = (1.0 - r_frac**1.4) * 0.10
            noise_z = (random.random() - 0.5) * 0.03
            noise_xy = (random.random() - 0.5) * 0.015
            
            x = (r + noise_xy) * math.cos(angle)
            y = (r + noise_xy) * math.sin(angle)
            z = 0.70 + mound + noise_z
            
            v = bm.verts.new((x, y, z))
            current_ring.append(v)
            
        if r_step == 1:
            for s in range(segments):
                s_next = (s + 1) % segments
                bm.faces.new((center_v, current_ring[s], current_ring[s_next]))
        else:
            for s in range(segments):
                s_next = (s + 1) % segments
                bm.faces.new((prev_ring[s], prev_ring[s_next], current_ring[s_next], current_ring[s]))
                
        prev_ring = current_ring

    # Soil granule / pebble clumps
    for _ in range(50):
        pr = math.sqrt(random.random()) * 2.2
        p_angle = random.random() * 2.0 * math.pi
        px = pr * math.cos(p_angle)
        py = pr * math.sin(p_angle)
        pz = 0.70 + (1.0 - (pr/2.39)**1.4) * 0.10
        
        scale = random.uniform(0.02, 0.055)
        ret = bmesh.ops.create_icosphere(bm, subdivisions=1, radius=scale)
        clump_verts = ret['verts']
        sx = random.uniform(0.7, 1.3)
        sy = random.uniform(0.7, 1.3)
        sz = random.uniform(0.5, 0.85)
        for cv in clump_verts:
            cv.co.x = cv.co.x * sx + px
            cv.co.y = cv.co.y * sy + py
            cv.co.z = cv.co.z * sz + pz + scale * 0.2
            
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    
    mesh = bpy.data.meshes.new("SoilMesh")
    bm.to_mesh(mesh)
    bm.free()
    
    soil_obj = bpy.data.objects.new("Soil", mesh)
    bpy.context.collection.objects.link(soil_obj)
    soil_obj.data.materials.append(soil_mat)
    
    for f in soil_obj.data.polygons:
        f.use_smooth = True
        
    return soil_obj

# -----------------------------------------------------------------------------
# 5. PLANT FOLIAGE (PETIOLES, BROAD LEAVES, MIDRIBS)
# -----------------------------------------------------------------------------
def add_leaf_to_bmesh(bm, stem_base, stem_tip, dir_angle, length, max_width, arch, twist, wave_freq, wave_amp):
    # --- Petiole / Stem ---
    stem_segments = 10
    stem_sides = 6
    stem_r_base = 0.04
    stem_r_tip = 0.022
    
    p0 = Vector(stem_base)
    p1 = Vector(stem_base) + Vector((
        math.cos(dir_angle) * length * 0.25,
        math.sin(dir_angle) * length * 0.25,
        (stem_tip[2] - stem_base[2]) * 0.65 + 0.12
    ))
    p2 = Vector(stem_tip)
    
    stem_grid = []
    for i in range(stem_segments + 1):
        t = i / stem_segments
        pos = (1-t)**2 * p0 + 2*(1-t)*t * p1 + t**2 * p2
        tangent = 2*(1-t)*(p1 - p0) + 2*t*(p2 - p1)
        if tangent.length < 1e-5:
            tangent = Vector((0, 0, 1))
        else:
            tangent.normalize()
            
        up = Vector((0, 0, 1))
        if abs(tangent.dot(up)) > 0.92:
            up = Vector((1, 0, 0))
        side = tangent.cross(up).normalized()
        norm = side.cross(tangent).normalized()
        
        r = stem_r_base * (1.0 - t) + stem_r_tip * t
        ring = []
        for s in range(stem_sides):
            a = 2.0 * math.pi * s / stem_sides
            v_pos = pos + (side * math.cos(a) + norm * math.sin(a)) * r
            ring.append(bm.verts.new(v_pos))
        stem_grid.append(ring)
        
    for i in range(stem_segments):
        for s in range(stem_sides):
            s_next = (s + 1) % stem_sides
            bm.faces.new((stem_grid[i][s], stem_grid[i][s_next], stem_grid[i+1][s_next], stem_grid[i+1][s]))

    # --- Leaf Blade ---
    u_segments = 14
    v_segments = 8  # Even number for center spine
    leaf_grid = []
    
    dir_vec = Vector((math.cos(dir_angle), math.sin(dir_angle), 0)).normalized()
    side_vec = Vector((-math.sin(dir_angle), math.cos(dir_angle), 0)).normalized()
    
    for iu in range(u_segments + 1):
        u = iu / u_segments
        
        # Envelope shape: tapered base, broad middle, sharp tip
        w_factor = 0.06 + 0.94 * (math.sin(u * math.pi)**0.55 * (1.0 - 0.22 * u))
        if iu == u_segments:
            w_factor = 0.02
        w = max_width * w_factor
        
        spine_pos = stem_tip + dir_vec * (u * length)
        spine_pos.z -= arch * (u ** 1.65)
        
        if iu < u_segments:
            next_u = (iu + 1) / u_segments
            next_spine = stem_tip + dir_vec * (next_u * length)
            next_spine.z -= arch * (next_u ** 1.65)
            spine_tangent = (next_spine - spine_pos).normalized()
        else:
            spine_tangent = dir_vec.copy()
            spine_tangent.z -= arch * 1.65
            spine_tangent.normalize()
            
        local_side = spine_tangent.cross(Vector((0, 0, 1))).normalized()
        if local_side.length < 1e-4:
            local_side = side_vec.copy()
        local_norm = local_side.cross(spine_tangent).normalized()
        
        twist_ang = twist * u
        cos_tw, sin_tw = math.cos(twist_ang), math.sin(twist_ang)
        eff_side = local_side * cos_tw + local_norm * sin_tw
        eff_norm = -local_side * sin_tw + local_norm * cos_tw
        
        row = []
        for iv in range(v_segments + 1):
            v_frac = (iv / v_segments) * 2.0 - 1.0
            pos = spine_pos + eff_side * (v_frac * w * 0.5)
            
            v_abs = abs(v_frac)
            crease = (v_abs * 0.13 - (1.0 - v_abs**2) * 0.04) * w
            wave = math.sin(u * wave_freq * 2.0 * math.pi + (1.0 if v_frac > 0 else -1.0)) * (v_abs**2) * wave_amp
            
            pos += eff_norm * (crease + wave)
            row.append(bm.verts.new(pos))
        leaf_grid.append(row)
        
    for iu in range(u_segments):
        for iv in range(v_segments):
            v1 = leaf_grid[iu][iv]
            v2 = leaf_grid[iu][iv+1]
            v3 = leaf_grid[iu+1][iv+1]
            v4 = leaf_grid[iu+1][iv]
            if v1 != v2 and v3 != v4:
                bm.faces.new((v1, v2, v3, v4))

    # --- Midrib Ridge ---
    mid_idx = v_segments // 2
    midrib_verts = []
    for iu in range(u_segments + 1):
        u = iu / u_segments
        if u > 0.92:
            continue
        center_v = leaf_grid[iu][mid_idx]
        r_mid = (1.0 - u * 0.75) * 0.022
        pos_mid = center_v.co - Vector((0, 0, r_mid * 0.85))
        midrib_verts.append(bm.verts.new(pos_mid))
        
    for i in range(len(midrib_verts) - 1):
        v_top1 = leaf_grid[i][mid_idx]
        v_top2 = leaf_grid[i+1][mid_idx]
        v_bot1 = midrib_verts[i]
        v_bot2 = midrib_verts[i+1]
        bm.faces.new((v_top1, v_top2, v_bot2, v_bot1))

def create_plant():
    bm = bmesh.new()
    random.seed(101)
    
    base_center = Vector((0, 0, 0.72))
    
    # Central stem base sheaths
    for i in range(8):
        angle = (i / 8.0) * 2.0 * math.pi + random.uniform(-0.15, 0.15)
        r = random.uniform(0.06, 0.18)
        sp_x = base_center.x + r * math.cos(angle)
        sp_y = base_center.y + r * math.sin(angle)
        
        v1 = bm.verts.new((sp_x, sp_y, base_center.z))
        v2 = bm.verts.new((sp_x + 0.07 * math.cos(angle + 0.4), sp_y + 0.07 * math.sin(angle + 0.4), base_center.z + 0.22))
        v3 = bm.verts.new((sp_x + 0.07 * math.cos(angle - 0.4), sp_y + 0.07 * math.sin(angle - 0.4), base_center.z + 0.22))
        bm.faces.new((v1, v2, v3))
        
    # Tiered Leaf Foliage Assembly
    tiers = [
        # (count, stem_r, stem_h, length, width, arch, twist)
        (5, (0.08, 0.22), (1.25, 1.55), (1.3, 1.7), (0.55, 0.70), (0.15, 0.35), (-0.2, 0.2)),  # Inner young upright
        (8, (0.18, 0.45), (1.00, 1.30), (1.9, 2.4), (0.75, 0.95), (0.45, 0.75), (-0.4, 0.4)),  # Middle canopy
        (9, (0.32, 0.65), (0.78, 0.98), (2.3, 2.9), (0.85, 1.10), (0.85, 1.30), (-0.5, 0.5)),  # Outer low arching
    ]
    
    golden_angle = 137.5 * (math.pi / 180.0)
    leaf_idx = 0
    
    for count, r_range, h_range, l_range, w_range, arch_range, twist_range in tiers:
        for c in range(count):
            angle = leaf_idx * golden_angle + random.uniform(-0.12, 0.12)
            leaf_idx += 1
            
            stem_r = random.uniform(*r_range)
            stem_h = random.uniform(*h_range)
            
            stem_base = Vector((
                base_center.x + stem_r * math.cos(angle) * 0.4,
                base_center.y + stem_r * math.sin(angle) * 0.4,
                base_center.z
            ))
            
            stem_tip = Vector((
                base_center.x + stem_r * math.cos(angle) * 1.45,
                base_center.y + stem_r * math.sin(angle) * 1.45,
                stem_h
            ))
            
            length = random.uniform(*l_range)
            max_width = random.uniform(*w_range)
            arch = random.uniform(*arch_range)
            twist = random.uniform(*twist_range)
            wave_freq = random.uniform(1.3, 2.2)
            wave_amp = random.uniform(0.025, 0.05)
            
            add_leaf_to_bmesh(
                bm, stem_base, stem_tip, angle, 
                length, max_width, arch, twist, wave_freq, wave_amp
            )

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    
    mesh = bpy.data.meshes.new("PlantMesh")
    bm.to_mesh(mesh)
    bm.free()
    
    plant_obj = bpy.data.objects.new("Plant", mesh)
    bpy.context.collection.objects.link(plant_obj)
    plant_obj.data.materials.append(foliage_mat)
    
    for f in plant_obj.data.polygons:
        f.use_smooth = True
        
    solidify = plant_obj.modifiers.new(name="Solidify", type='SOLIDIFY')
    solidify.thickness = 0.012
    solidify.offset = 0
    
    subsurf = plant_obj.modifiers.new(name="Subsurf", type='SUBSURF')
    subsurf.levels = 1
    subsurf.render_levels = 1
    
    return plant_obj

# -----------------------------------------------------------------------------
# 6. GENERATE & ASSEMBLE INTO FINAL SINGLE 3D OBJECT
# -----------------------------------------------------------------------------
pot_obj = create_pot()
soil_obj = create_soil()
plant_obj = create_plant()

# Apply modifiers before merging
for obj in [pot_obj, soil_obj, plant_obj]:
    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)
    for mod in list(obj.modifiers):
        try:
            bpy.ops.object.modifier_apply(modifier=mod.name)
        except Exception:
            pass

# Select all three objects and join into one single container model
bpy.ops.object.select_all(action='DESELECT')
for obj in [pot_obj, soil_obj, plant_obj]:
    obj.select_set(True)

bpy.context.view_layer.objects.active = pot_obj
bpy.ops.object.join()

final_container_assembly = bpy.context.active_object
final_container_assembly.name = "Wide_Shallow_Plant_Container"
final_container_assembly.location = (0, 0, 0)
print("3D Model of Wide Shallow Plant Container successfully generated!")
