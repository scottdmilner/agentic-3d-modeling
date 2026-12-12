import bpy
import bmesh
import math
from mathutils import Vector

# Clear all existing objects in the scene
for obj in list(bpy.data.objects):
    bpy.data.objects.remove(obj, do_unlink=True)

# ---------------------------------------------------------
# 1. PARAMETERS & CONFIGURATION
# ---------------------------------------------------------
num_segments = 28               # Radiating leaf segments across the fan
v_res = 28                      # Radial subdivisions along leaf blade length
v_split = 18                    # Index where continuous webbed blade splits (64% fused, 36% split tips)

fan_angle = math.radians(205)   # Classic palmate fan spread (~205 degrees)
start_angle = -fan_angle / 2.0
end_angle = fan_angle / 2.0

r_inner = 0.04                  # Hastula attachment radius at base
r_outer_max = 1.25              # Reach of central blade segments
r_outer_min = 0.65              # Reach of lateral side segments

stem_length = 1.4               # Petiole stem length extending downwards
stem_subdivs = 32
stem_radial_pts = 16

# ---------------------------------------------------------
# 2. BUILD PALM BLADE MESH (CONTINUOUS WEBBED BASE + SPLIT MARGINAL TIPS)
# ---------------------------------------------------------
mesh_blade = bpy.data.meshes.new("PalmBladeMesh")
obj_blade = bpy.data.objects.new("PalmBlade", mesh_blade)
bpy.context.scene.collection.objects.link(obj_blade)

bm_blade = bmesh.new()

grid_verts = []
d_ang = (end_angle - start_angle) / num_segments

for v in range(v_res):
    t = v / (v_res - 1)
    
    if v < v_split:
        # Continuous accordion-pleated webbed blade near hastula base
        pts_in_ring = num_segments * 4 + 1
        ring_verts = []
        
        for k in range(pts_in_ring):
            frac = k / (num_segments * 4)
            ang = start_angle + frac * (end_angle - start_angle)
            
            s = min(int(k // 4), num_segments - 1)
            local_k = k % 4
            if k == num_segments * 4:
                s = num_segments - 1
                local_u = 1.0
            else:
                local_u = (local_k - 2) / 2.0
            
            s_center_frac = (s + 0.5) / num_segments
            center_weight = math.cos((s_center_frac - 0.5) * math.pi)
            length_factor = 0.52 + 0.48 * (center_weight ** 0.65)
            r_max_s = r_outer_max * length_factor
            r = r_inner + (r_max_s - r_inner) * (t ** 0.95)
            
            x = r * math.sin(ang)
            y = r * math.cos(ang)
            
            # Palmate accordion fold profile & longitudinal arching
            pleat_sign = 1.0 if (s % 2 == 0) else -1.0
            pleat_amp = 0.035 * pleat_sign * (1.0 - abs(local_u)) * math.sin(t * math.pi * 0.92)
            rib_height = 0.012 * math.exp(-6.0 * (local_u ** 2)) * math.sin(t * math.pi * 0.88)
            
            arch = 0.14 * math.sin(t * math.pi * 0.85)
            droop = -0.28 * (t ** 2.4) * (0.6 + 0.4 * center_weight)
            cupping = -0.05 * (1.0 - center_weight ** 2) * (t ** 1.3)
            
            z = pleat_amp + rib_height + arch + droop + cupping
            
            vert = bm_blade.verts.new((x, y, z))
            ring_verts.append(vert)
            
        grid_verts.append(ring_verts)
        
    else:
        # Radiating leaf segment fingers splitting apart near outer margin
        s_ratio = (v - v_split) / max(1, v_res - 1 - v_split)
        gap_shrinkage = 1.0 - 0.35 * (s_ratio ** 1.2)
        
        ring_segments = []
        for s in range(num_segments):
            s_center_frac = (s + 0.5) / num_segments
            center_ang = start_angle + s_center_frac * (end_angle - start_angle)
            center_weight = math.cos((s_center_frac - 0.5) * math.pi)
            length_factor = 0.52 + 0.48 * (center_weight ** 0.65)
            r_max_s = r_outer_max * length_factor
            r = r_inner + (r_max_s - r_inner) * (t ** 0.95)
            
            seg_verts = []
            for local_k in range(5):
                local_u = (local_k - 2) / 2.0
                ang = center_ang + local_u * (d_ang / 2.0) * gap_shrinkage
                
                x = r * math.sin(ang)
                y = r * math.cos(ang)
                
                pleat_sign = 1.0 if (s % 2 == 0) else -1.0
                pleat_amp = 0.035 * pleat_sign * (1.0 - abs(local_u)) * math.sin(t * math.pi * 0.92)
                rib_height = 0.012 * math.exp(-6.0 * (local_u ** 2)) * math.sin(t * math.pi * 0.88)
                
                arch = 0.14 * math.sin(t * math.pi * 0.85)
                droop = -0.28 * (t ** 2.4) * (0.6 + 0.4 * center_weight)
                cupping = -0.05 * (1.0 - center_weight ** 2) * (t ** 1.3)
                tip_curl = -0.04 * (s_ratio ** 2) * (1.0 - 0.5 * abs(local_u))
                
                z = pleat_amp + rib_height + arch + droop + cupping + tip_curl
                
                vert = bm_blade.verts.new((x, y, z))
                seg_verts.append(vert)
                
            ring_segments.append(seg_verts)
            
        grid_verts.append(ring_segments)

# Build quad faces for blade grid
for v in range(v_res - 1):
    if v < v_split - 1:
        R1 = grid_verts[v]
        R2 = grid_verts[v+1]
        for k in range(num_segments * 4):
            v1 = R1[k]
            v2 = R1[k+1]
            v3 = R2[k+1]
            v4 = R2[k]
            bm_blade.faces.new((v1, v2, v3, v4))
    elif v == v_split - 1:
        R1 = grid_verts[v]
        R2 = grid_verts[v+1]
        for s in range(num_segments):
            for local_k in range(4):
                k1 = s * 4 + local_k
                k2 = s * 4 + local_k + 1
                v1 = R1[k1]
                v2 = R1[k2]
                v3 = R2[s][local_k + 1]
                v4 = R2[s][local_k]
                bm_blade.faces.new((v1, v2, v3, v4))
    else:
        R1 = grid_verts[v]
        R2 = grid_verts[v+1]
        for s in range(num_segments):
            for local_k in range(4):
                v1 = R1[s][local_k]
                v2 = R1[s][local_k + 1]
                v3 = R2[s][local_k + 1]
                v4 = R2[s][local_k]
                bm_blade.faces.new((v1, v2, v3, v4))

bm_blade.to_mesh(mesh_blade)
bm_blade.free()

# Give realistic thickness to the leaf blade surface
mod_sol = obj_blade.modifiers.new(name="Solidify", type='SOLIDIFY')
mod_sol.thickness = 0.0028
mod_sol.offset = 0.0

# Apply Solidify modifier prior to object consolidation
depsgraph = bpy.context.evaluated_depsgraph_get()
obj_blade_eval = obj_blade.evaluated_get(depsgraph)
mesh_from_eval = bpy.data.meshes.new_from_object(obj_blade_eval)
obj_blade.modifiers.clear()
obj_blade.data = mesh_from_eval

# ---------------------------------------------------------
# 3. BUILD UPRIGHT CURVED PETIOLE STEM
# ---------------------------------------------------------
mesh_stem = bpy.data.meshes.new("PalmStemMesh")
obj_stem = bpy.data.objects.new("PalmStem", mesh_stem)
bpy.context.scene.collection.objects.link(obj_stem)

bm_stem = bmesh.new()

stem_rings = []
for i in range(stem_subdivs):
    t = i / (stem_subdivs - 1)
    
    # Petiole stem curves downwards (-Z) and backwards (-Y) from hastula base (0,0,0)
    sy = -0.42 * (t ** 1.2)
    sz = -stem_length * t + 0.05 * math.sin(t * math.pi)
    sx = 0.0
    center = Vector((sx, sy, sz))
    
    if i < stem_subdivs - 1:
        t_next = (i + 1) / (stem_subdivs - 1)
        next_center = Vector((0.0, -0.42 * (t_next ** 1.2), -stem_length * t_next + 0.05 * math.sin(t_next * math.pi)))
        tangent = (next_center - center).normalized()
    else:
        tangent = Vector((0.0, -0.42, -stem_length)).normalized()
        
    normal = Vector((1.0, 0.0, 0.0))
    binormal = tangent.cross(normal).normalized()
    normal = binormal.cross(tangent).normalized()
    
    # Dorsiventral petiole cross-section with bottom-to-top taper
    rx = 0.016 * (1.0 + 0.7 * t)
    ry = 0.014 * (1.0 + 0.8 * t)
    
    ring_verts = []
    for r in range(stem_radial_pts):
        ang = 2.0 * math.pi * r / stem_radial_pts
        cos_a = math.cos(ang)
        sin_a = math.sin(ang)
        
        local_x = rx * sin_a
        local_y = ry * cos_a
        if local_y > 0:
            local_y *= 0.6  # Flatten adaxial top face
            
        pt = center + normal * local_x + binormal * local_y
        vert = bm_stem.verts.new(pt)
        ring_verts.append(vert)
        
    stem_rings.append(ring_verts)

# Connect petiole stem rings
for i in range(stem_subdivs - 1):
    r1 = stem_rings[i]
    r2 = stem_rings[i+1]
    for r in range(stem_radial_pts):
        r_next = (r + 1) % stem_radial_pts
        v1 = r1[r]
        v2 = r1[r_next]
        v3 = r2[r_next]
        v4 = r2[r]
        bm_stem.faces.new((v1, v2, v3, v4))

# Cap top and bottom of petiole stem
bm_stem.faces.new(reversed(stem_rings[-1]))
bm_stem.faces.new(stem_rings[0])

bm_stem.to_mesh(mesh_stem)
bm_stem.free()

# ---------------------------------------------------------
# 4. BUILD TRIANGULAR HASTULA (JUNCTION BOSS)
# ---------------------------------------------------------
mesh_hastula = bpy.data.meshes.new("HastulaMesh")
obj_hastula = bpy.data.objects.new("Hastula", mesh_hastula)
bpy.context.scene.collection.objects.link(obj_hastula)

bm_hast = bmesh.new()

hast_pts = [
    Vector((0.0, 0.12, 0.022)),       # Tip extending forward along blade (+Y)
    Vector((-0.038, 0.01, 0.008)),     # Left lateral corner flange
    Vector((0.038, 0.01, 0.008)),      # Right lateral corner flange
    Vector((0.0, 0.02, 0.032)),        # Raised upper crest apex
    Vector((0.0, -0.03, -0.012)),      # Lower stem attachment base
]

h_verts = [bm_hast.verts.new(p) for p in hast_pts]

# Faces forming 3D hastula collar
bm_hast.faces.new((h_verts[0], h_verts[1], h_verts[3]))
bm_hast.faces.new((h_verts[0], h_verts[3], h_verts[2]))
bm_hast.faces.new((h_verts[1], h_verts[2], h_verts[3]))
bm_hast.faces.new((h_verts[0], h_verts[2], h_verts[4]))
bm_hast.faces.new((h_verts[0], h_verts[4], h_verts[1]))
bm_hast.faces.new((h_verts[1], h_verts[4], h_verts[2]))

bm_hast.to_mesh(mesh_hastula)
bm_hast.free()

# ---------------------------------------------------------
# 5. CONSOLIDATE AND POSITION FINAL OBJECT
# ---------------------------------------------------------
for o in [obj_blade, obj_stem, obj_hastula]:
    o.select_set(True)

bpy.context.view_layer.objects.active = obj_blade
bpy.ops.object.join()

final_obj = bpy.context.active_object
final_obj.name = "Fan_Palm_Leaf"

# Enable smooth shading across joined geometry
for poly in final_obj.data.polygons:
    poly.use_smooth = True

# Add subdivision surface modifier for organic smoothness
mod_sub = final_obj.modifiers.new(name="Subsurf", type='SUBSURF')
mod_sub.levels = 1
mod_sub.render_levels = 1

# Position and tilt for a clear, natural perspective view
final_obj.location = (0.0, 0.0, 0.3)
final_obj.rotation_euler = (math.radians(25), math.radians(-12), math.radians(18))

# Clean scene state with final object selected
bpy.ops.object.select_all(action='DESELECT')
final_obj.select_set(True)
