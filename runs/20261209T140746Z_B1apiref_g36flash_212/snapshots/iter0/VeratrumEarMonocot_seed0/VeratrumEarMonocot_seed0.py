import bpy
import bmesh
import math
from mathutils import Vector, Matrix

# ------------------------------------------------------------------------------
# 1. Clear Default Scene and Reset 3D Cursor
# ------------------------------------------------------------------------------
if bpy.context.object and bpy.context.object.mode != 'OBJECT':
    bpy.ops.object.mode_set(mode='OBJECT')

bpy.ops.object.select_all(action='SELECT')
bpy.ops.object.delete(use_global=False)

bpy.context.scene.cursor.location = (0, 0, 0)

# ------------------------------------------------------------------------------
# 2. Setup Master BMesh & Main Parameters
# ------------------------------------------------------------------------------
main_bm = bmesh.new()

stem_height = 2.4
stem_r_base = 0.070
stem_r_top = 0.010
stem_segments_z = 64
stem_ring_verts = 32

# ------------------------------------------------------------------------------
# 3. Build Central Stem (Ribbed & Tapered Cylinder)
# ------------------------------------------------------------------------------
stem_grid = []
for i in range(stem_segments_z + 1):
    t = i / stem_segments_z
    z = t * stem_height
    r = stem_r_base * (1.0 - t) + stem_r_top * t
    
    ring = []
    for j in range(stem_ring_verts):
        angle = (j / stem_ring_verts) * math.pi * 2.0
        # Subtle longitudinal ribs along stem
        rib_factor = 1.0 + 0.025 * math.cos(angle * 12.0)
        x = r * rib_factor * math.cos(angle)
        y = r * rib_factor * math.sin(angle)
        v = main_bm.verts.new((x, y, z))
        ring.append(v)
    stem_grid.append(ring)

# Connect stem faces
for i in range(stem_segments_z):
    for j in range(stem_ring_verts):
        j_next = (j + 1) % stem_ring_verts
        v1 = stem_grid[i][j]
        v2 = stem_grid[i][j_next]
        v3 = stem_grid[i+1][j_next]
        v4 = stem_grid[i+1][j]
        main_bm.faces.new((v1, v2, v3, v4))

# Bottom stem cap
main_bm.faces.new(stem_grid[0])
# Top stem cap
main_bm.faces.new(list(reversed(stem_grid[-1])))

# ------------------------------------------------------------------------------
# 4. Helper Function: Generator for Pleated Bract Mesh
# ------------------------------------------------------------------------------
def create_bract_bmesh(length, width, curvature, pleat_count, pleat_depth, stem_r):
    bm_b = bmesh.new()
    rows = 16
    cols = 13  # Odd number ensures central ridge
    
    vert_grid = []
    for r in range(rows):
        v = r / (rows - 1)  # 0 (base) to 1 (tip)
        
        # Envelope profile for leaf shape (broad middle, tapered tip)
        if v < 0.30:
            w_factor = math.sin((v / 0.30) * (math.pi / 2.0))
        else:
            w_factor = math.cos(((v - 0.30) / 0.70) * (math.pi / 2.0))
            
        w_factor = max(w_factor, 0.30) if v < 0.12 else w_factor
        curr_w = width * w_factor
        
        # Outward arching bend along length
        outward_bend = math.sin(v * math.pi * 0.80) * curvature * length
        
        row = []
        for c in range(cols):
            u = (c / (cols - 1)) - 0.5  # -0.5 to 0.5 across width
            
            # Pleating / longitudinal corrugated veins
            pleat = math.cos(u * math.pi * 2.0 * pleat_count) * pleat_depth * (1.0 - 0.65 * v)
            
            # Concave boat-like cup shape
            boat = (0.25 - u * u) * curr_w * 0.40
            
            # Stem wrapping near insertion base
            if v < 0.18:
                blend = (0.18 - v) / 0.18
                wrap_angle = u * (curr_w / max(stem_r, 0.005))
                wrap_angle = max(min(wrap_angle, math.pi * 0.82), -math.pi * 0.82)
                
                r_curr = stem_r + 0.003 + pleat
                lx = (r_curr * math.sin(wrap_angle)) * (1.0 - blend) + (u * curr_w) * blend
                ly = (r_curr * (math.cos(wrap_angle) - 1.0) + outward_bend) * (1.0 - blend) + (outward_bend - boat) * blend
                lz = v * length
            else:
                lx = u * curr_w
                ly = outward_bend - boat
                lz = v * length + pleat
            
            # Tip convergence
            if r == rows - 1:
                lx = 0.0
                ly = outward_bend
                lz = length
                
            v_mesh = bm_b.verts.new((lx, ly, lz))
            row.append(v_mesh)
        vert_grid.append(row)
        
    for r in range(rows - 1):
        for c in range(cols - 1):
            v1 = vert_grid[r][c]
            v2 = vert_grid[r][c+1]
            v3 = vert_grid[r+1][c+1]
            v4 = vert_grid[r+1][c]
            bm_b.faces.new((v1, v2, v3, v4))
            
    # Weld tip vertices
    bmesh.ops.remove_doubles(bm_b, verts=bm_b.verts, dist=0.001)
    
    # Solidify to give realistic leaf thickness (using geom keyword)
    if len(bm_b.faces) > 0:
        bmesh.ops.solidify(bm_b, geom=list(bm_b.faces), thickness=0.0018)
    
    return bm_b

# ------------------------------------------------------------------------------
# 5. Generate and Position Bracts & Flower Buds along Stem
# ------------------------------------------------------------------------------
num_bracts = 115
z_min = 0.12
z_max = 2.32

for i in range(num_bracts):
    t = i / (num_bracts - 1)
    
    # Non-linear distribution (denser towards upper ear)
    z_fac = math.pow(t, 0.90)
    z = z_min + z_fac * (z_max - z_min)
    
    # Radius of stem at current height
    stem_r = stem_r_base * (1.0 - (z / stem_height)) + stem_r_top * (z / stem_height)
    
    # Tristichous / 3-column spiral phyllotaxis characteristic of Veratrum
    angle = i * math.radians(124.6)
    
    # Bract size tapering upwards
    length = 0.42 * (1.0 - 0.85 * math.pow(t, 0.75))
    width = 0.24 * (1.0 - 0.88 * math.pow(t, 0.75))
    curvature = 0.25 * (1.0 - 0.5 * t)
    pleat_count = 5.0
    pleat_depth = 0.035 * width
    
    # Generate bract geometry
    bract_bm = create_bract_bmesh(length, width, curvature, pleat_count, pleat_depth, stem_r)
    
    # Outward tilt angle (bottom bracts flare outward, top ones hug stem)
    tilt_deg = 36.0 * (1.0 - 0.75 * math.pow(t, 0.8))
    tilt_rad = math.radians(tilt_deg)
    
    # Transformation matrices
    mat_tilt = Matrix.Rotation(tilt_rad, 4, 'X')
    mat_rot_z = Matrix.Rotation(angle - math.pi / 2.0, 4, 'Z')
    mat_trans = Matrix.Translation(Vector((stem_r * math.cos(angle), stem_r * math.sin(angle), z)))
    
    transform_matrix = mat_trans @ mat_rot_z @ mat_tilt
    
    # Apply transformation to bract
    bmesh.ops.transform(bract_bm, matrix=transform_matrix, verts=bract_bm.verts)
    
    # Append bract vertices and faces into master BMesh safely
    vert_map = {}
    for v in bract_bm.verts:
        vert_map[v] = main_bm.verts.new(v.co)
    for f in bract_bm.faces:
        f_verts_mapped = []
        for v in f.verts:
            mv = vert_map[v]
            if not f_verts_mapped or mv != f_verts_mapped[-1]:
                f_verts_mapped.append(mv)
        if len(f_verts_mapped) > 1 and f_verts_mapped[0] == f_verts_mapped[-1]:
            f_verts_mapped.pop()
        if len(f_verts_mapped) >= 3:
            try:
                main_bm.faces.new(f_verts_mapped)
            except ValueError:
                pass
        
    bract_bm.free()
    
    # Add small axillary flower buds tucked inside bract bases (upper half of stalk)
    if t > 0.22:
        num_buds = 3 if t < 0.75 else 1
        bud_r = 0.009 * (1.0 - 0.5 * t)
        
        for b_idx in range(num_buds):
            offset_angle = angle + (b_idx - (num_buds - 1) / 2.0) * 0.22
            pos_r = stem_r + 0.004 + 0.004 * b_idx
            pos_z = z + 0.010 + 0.006 * b_idx
            
            bx = pos_r * math.cos(offset_angle)
            by = pos_r * math.sin(offset_angle)
            bz = pos_z
            
            # Create UV sphere for bud and transform vertices
            sph_res = bmesh.ops.create_uvsphere(
                main_bm, 
                u_segments=8, 
                v_segments=6, 
                radius=bud_r
            )
            
            bud_scale = Matrix.Scale(1.4, 4, (0, 0, 1))  # Elongate vertically
            bud_trans = Matrix.Translation(Vector((bx, by, bz)))
            
            bmesh.ops.transform(
                main_bm,
                matrix=bud_trans @ bud_scale,
                verts=sph_res["verts"]
            )

# Recalculate face normals for consistent shading
bmesh.ops.recalc_face_normals(main_bm, faces=main_bm.faces)

# ------------------------------------------------------------------------------
# 6. Finalize Mesh, Create Object & Apply Smooth Shading
# ------------------------------------------------------------------------------
mesh_data = bpy.data.meshes.new("Veratrum_Ear_Mesh")
main_bm.to_mesh(mesh_data)
main_bm.free()

mesh_data.update()

veratrum_obj = bpy.data.objects.new("Veratrum_Ear", mesh_data)
bpy.context.collection.objects.link(veratrum_obj)

bpy.context.view_layer.objects.active = veratrum_obj
veratrum_obj.select_set(True)

# Smooth shading for organic stem and bract surfaces
bpy.ops.object.shade_smooth()
