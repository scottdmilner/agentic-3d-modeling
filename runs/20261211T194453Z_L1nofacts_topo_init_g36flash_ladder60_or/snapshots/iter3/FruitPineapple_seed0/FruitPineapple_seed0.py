import bpy
import bmesh
import math
from mathutils import Vector, Matrix

# Clear existing objects, meshes, and materials from scene
for obj in list(bpy.data.objects):
    bpy.data.objects.remove(obj, do_unlink=True)
for mesh in list(bpy.data.meshes):
    bpy.data.meshes.remove(mesh, do_unlink=True)
for mat in list(bpy.data.materials):
    bpy.data.materials.remove(mat, do_unlink=True)

# ---------------------------------------------------------
# CONSTANTS & SHAPE PARAMETERS
# ---------------------------------------------------------
U_COUNT = 16   # Circumferential division count
V_COUNT = 14   # Vertical ring count for diamond scale grid
HEIGHT = 2.30
R_MAX = 0.86

def barrel_radius(t):
    """Smooth organic pineapple profile function from bottom (t=0) to top (t=1)."""
    s = (t - 0.45) * 2.1
    s = max(-1.0, min(1.0, s))
    return R_MAX * (math.cos(s * math.pi * 0.46) ** 0.5) + 0.03

def add_quad_cap(bm, ring_verts, z_center, radius, reverse=False):
    """Fills a 16-vertex boundary ring with a 100% quad grid cap."""
    center_x = sum(v.co.x for v in ring_verts) / len(ring_verts)
    center_y = sum(v.co.y for v in ring_verts) / len(ring_verts)
    
    grid = []
    for gy in range(5):
        row = []
        for gx in range(5):
            u = (gx / 4.0 - 0.5) * 2.0
            v = (gy / 4.0 - 0.5) * 2.0
            r_grid = math.sqrt(u*u + v*v)
            u_p, v_p = u, v
            if r_grid > 1e-4:
                factor = min(1.0, max(abs(u), abs(v)) / r_grid)
                u_p = u * (0.70 + 0.30 * factor)
                v_p = v * (0.70 + 0.30 * factor)
            x = center_x + u_p * radius * 0.75
            y = center_y + v_p * radius * 0.75
            row.append(bm.verts.new((x, y, z_center)))
        grid.append(row)
    
    for gy in range(4):
        for gx in range(4):
            v00 = grid[gy][gx]
            v10 = grid[gy][gx+1]
            v11 = grid[gy+1][gx+1]
            v01 = grid[gy+1][gx]
            if reverse:
                bm.faces.new([v00, v01, v11, v10])
            else:
                bm.faces.new([v00, v10, v11, v01])
                
    boundary = []
    for gx in range(4): boundary.append(grid[0][gx])
    for gy in range(4): boundary.append(grid[gy][4])
    for gx in range(4, 0, -1): boundary.append(grid[4][gx])
    for gy in range(4, 0, -1): boundary.append(grid[gy][0])
    
    boundary_sorted = sorted(boundary, key=lambda v: math.atan2(v.co.y - center_y, v.co.x - center_x))
    ring_sorted = sorted(ring_verts, key=lambda v: math.atan2(v.co.y - center_y, v.co.x - center_x))
    
    for i in range(len(ring_sorted)):
        v1 = ring_sorted[i]
        v2 = ring_sorted[(i + 1) % len(ring_sorted)]
        b1 = boundary_sorted[i]
        b2 = boundary_sorted[(i + 1) % len(boundary_sorted)]
        if reverse:
            bm.faces.new([v1, b1, b2, v2])
        else:
            bm.faces.new([v1, v2, b2, b1])

# ---------------------------------------------------------
# 1. PINEAPPLE BODY (PROMINENT QUAD-BASED DIAMOND SCALES)
# ---------------------------------------------------------
bm_body = bmesh.new()

# Generate base barrel vertex grid
vert_grid = []
for j in range(V_COUNT + 1):
    t = j / float(V_COUNT)
    z = -HEIGHT / 2.0 + HEIGHT * t
    r = barrel_radius(t)
    shift = 0.5 if (j % 2 == 1) else 0.0
    row = []
    for i in range(U_COUNT):
        angle = (2.0 * math.pi / U_COUNT) * (i + shift)
        x = r * math.cos(angle)
        y = r * math.sin(angle)
        v = bm_body.verts.new((x, y, z))
        row.append(v)
    vert_grid.append(row)

bm_body.verts.ensure_lookup_table()

# Create 3D raised scale pyramids out of clean QUADS
for j in range(V_COUNT - 1):
    for i in range(U_COUNT):
        if j % 2 == 0:
            v_bot = vert_grid[j][i]
            v_right = vert_grid[j+1][i]
            v_top = vert_grid[j+2][i]
            v_left = vert_grid[j+1][(i - 1) % U_COUNT]
        else:
            v_bot = vert_grid[j][i]
            v_right = vert_grid[j+1][(i + 1) % U_COUNT]
            v_top = vert_grid[j+2][i]
            v_left = vert_grid[j+1][i]

        coords = [v_bot.co, v_right.co, v_top.co, v_left.co]
        center_co = (coords[0] + coords[1] + coords[2] + coords[3]) * 0.25
        
        radial = Vector((center_co.x, center_co.y, 0.0))
        r_len = radial.length
        radial_norm = radial / r_len if r_len > 1e-4 else Vector((1.0, 0.0, 0.0))
        normal = (radial_norm + Vector((0.0, 0.0, (center_co.z / HEIGHT) * 0.35))).normalized()

        # Inset margin & scale protrusion heights
        inset_factor = 0.26
        scale_out = 0.11
        
        # Calculate inner diamond corners
        I_co = [center_co + (c - center_co) * (1.0 - inset_factor) + normal * scale_out for c in coords]
        I_verts = [bm_body.verts.new(pt) for pt in I_co]

        # Inner edge midpoints
        M_co = [
            (I_co[0] + I_co[1]) * 0.5,
            (I_co[1] + I_co[2]) * 0.5,
            (I_co[2] + I_co[3]) * 0.5,
            (I_co[3] + I_co[0]) * 0.5
        ]
        M_verts = [bm_body.verts.new(pt) for pt in M_co]

        # Sharp central scale peak point
        peak_out = scale_out + 0.075
        P_co = center_co + normal * peak_out + Vector((0.0, 0.0, -0.025))
        
        # Small spine tip protrusion on lower scales
        if center_co.z < -0.15:
            P_co += radial_norm * 0.015 + Vector((0.0, 0.0, -0.012))

        P_vert = bm_body.verts.new(P_co)

        # 4 outer border quads around scale perimeter
        bm_body.faces.new([v_bot, v_right, I_verts[1], I_verts[0]])
        bm_body.faces.new([v_right, v_top, I_verts[2], I_verts[1]])
        bm_body.faces.new([v_top, v_left, I_verts[3], I_verts[2]])
        bm_body.faces.new([v_left, v_bot, I_verts[0], I_verts[3]])

        # 4 inner pyramid quads meeting at sharp scale peak
        bm_body.faces.new([I_verts[0], M_verts[0], P_vert, M_verts[3]])
        bm_body.faces.new([I_verts[1], M_verts[1], P_vert, M_verts[0]])
        bm_body.faces.new([I_verts[2], M_verts[2], P_vert, M_verts[1]])
        bm_body.faces.new([I_verts[3], M_verts[3], P_vert, M_verts[2]])

# Bottom cap (recessed quad socket)
bottom_rim = vert_grid[0]
bottom_ring_inner = []
for v in bottom_rim:
    pt = Vector((v.co.x * 0.65, v.co.y * 0.65, -HEIGHT / 2.0 - 0.05))
    bottom_ring_inner.append(bm_body.verts.new(pt))
for i in range(U_COUNT):
    bm_body.faces.new([bottom_rim[i], bottom_rim[(i+1)%U_COUNT], bottom_ring_inner[(i+1)%U_COUNT], bottom_ring_inner[i]])
add_quad_cap(bm_body, bottom_ring_inner, -HEIGHT / 2.0 - 0.08, 0.18, reverse=True)

# Top cap (deep crown attachment socket)
top_rim = vert_grid[-1]
top_socket_lip = []
top_socket_floor = []

for v in top_rim:
    pt_lip = Vector((v.co.x * 0.75, v.co.y * 0.75, HEIGHT / 2.0 - 0.10))
    pt_floor = Vector((v.co.x * 0.50, v.co.y * 0.50, HEIGHT / 2.0 - 0.22))
    top_socket_lip.append(bm_body.verts.new(pt_lip))
    top_socket_floor.append(bm_body.verts.new(pt_floor))

for i in range(U_COUNT):
    bm_body.faces.new([top_rim[i], top_socket_lip[i], top_socket_lip[(i+1)%U_COUNT], top_rim[(i+1)%U_COUNT]])
    bm_body.faces.new([top_socket_lip[i], top_socket_floor[i], top_socket_floor[(i+1)%U_COUNT], top_socket_lip[(i+1)%U_COUNT]])

add_quad_cap(bm_body, top_socket_floor, HEIGHT / 2.0 - 0.24, 0.12, reverse=False)

bm_body.verts.ensure_lookup_table()
bm_body.faces.ensure_lookup_table()
bm_body.normal_update()

mesh_body = bpy.data.meshes.new("PineappleBodyMesh")
bm_body.to_mesh(mesh_body)
bm_body.free()

obj_body = bpy.data.objects.new("PineappleBody", mesh_body)
bpy.context.collection.objects.link(obj_body)

# ---------------------------------------------------------
# 2. CROWN (DENSE ROSETTE WITH CENTRAL ANCHOR CORE)
# ---------------------------------------------------------
bm_crown = bmesh.new()

# Central solid stem core anchoring leaves seamlessly into body socket
STEM_R = 0.09
STEM_Z_MIN = HEIGHT / 2.0 - 0.22
STEM_Z_MAX = HEIGHT / 2.0 + 0.45
STEM_V_STEPS = 6
STEM_U_STEPS = 12

stem_rings = []
for sj in range(STEM_V_STEPS + 1):
    st = sj / float(STEM_V_STEPS)
    sz = STEM_Z_MIN + (STEM_Z_MAX - STEM_Z_MIN) * st
    s_row = []
    for si in range(STEM_U_STEPS):
        sa = si * 2.0 * math.pi / STEM_U_STEPS
        sx = STEM_R * math.cos(sa)
        sy = STEM_R * math.sin(sa)
        s_row.append(bm_crown.verts.new((sx, sy, sz)))
    stem_rings.append(s_row)

for sj in range(STEM_V_STEPS):
    for si in range(STEM_U_STEPS):
        sv1 = stem_rings[sj][si]
        sv2 = stem_rings[sj][(si + 1) % STEM_U_STEPS]
        sv3 = stem_rings[sj + 1][(si + 1) % STEM_U_STEPS]
        sv4 = stem_rings[sj + 1][si]
        bm_crown.faces.new([sv1, sv2, sv3, sv4])

# Dense sword-shaped rosette leaves
NUM_LEAVES = 84

for k in range(NUM_LEAVES):
    t_layer = k / float(NUM_LEAVES - 1)  # 0: outer/bottom, 1: inner/top
    angle = k * 2.3999632297286533  # Golden angle
    
    r_base = 0.16 * (1.0 - 0.75 * t_layer)
    z_base = (HEIGHT / 2.0 - 0.20) + 0.65 * (t_layer ** 0.75)
    
    leaf_len = 0.52 + 0.68 * math.sin(math.pi * (t_layer ** 0.50))
    leaf_width = 0.11 * (1.0 - 0.45 * t_layer)
    
    tilt_base = math.radians(52.0 * ((1.0 - t_layer) ** 0.65) + 5.0)
    tilt_extra = math.radians(30.0 * ((1.0 - t_layer) ** 0.5))
    
    SEGMENTS = 10
    leaf_verts = []
    
    y_loc = 0.0
    z_loc = 0.0
    ds = leaf_len / float(SEGMENTS)
    
    for s in range(SEGMENTS + 1):
        u = s / float(SEGMENTS)
        
        w = leaf_width * (math.sin(math.pi * (0.05 + 0.95 * u)) ** 0.5) * (1.0 - 0.80 * (u ** 1.5))
        w = max(0.003, w)
        
        curr_tilt = tilt_base + tilt_extra * (u ** 1.35)
        if s > 0:
            y_loc += ds * math.sin(curr_tilt)
            z_loc += ds * math.cos(curr_tilt)
            
        v_depth = w * 0.45  # Deep V-shape keel along leaf center
        
        v_left = Vector((-w, y_loc, z_loc))
        v_mid = Vector((0.0, y_loc + 0.003 * u, z_loc - v_depth))
        v_right = Vector((w, y_loc, z_loc))
        
        mat_rot = Matrix.Rotation(angle, 4, 'Z')
        mat_trans = Matrix.Translation(Vector((r_base * math.cos(angle), r_base * math.sin(angle), z_base)))
        mat = mat_trans @ mat_rot
        
        vl = bm_crown.verts.new(mat @ v_left)
        vm = bm_crown.verts.new(mat @ v_mid)
        vr = bm_crown.verts.new(mat @ v_right)
        
        leaf_verts.append([vl, vm, vr])

    # Connect leaf length with quads
    for s in range(SEGMENTS):
        v_curr = leaf_verts[s]
        v_next = leaf_verts[s+1]
        
        bm_crown.faces.new([v_curr[0], v_curr[1], v_next[1], v_next[0]])
        bm_crown.faces.new([v_curr[1], v_curr[2], v_next[2], v_next[1]])

bm_crown.faces.ensure_lookup_table()
bm_crown.normal_update()

mesh_crown = bpy.data.meshes.new("PineappleCrownMesh")
bm_crown.to_mesh(mesh_crown)
bm_crown.free()

obj_crown = bpy.data.objects.new("PineappleCrown", mesh_crown)
bpy.context.collection.objects.link(obj_crown)

# ---------------------------------------------------------
# 3. MATERIALS AND FINAL ASSEMBLY
# ---------------------------------------------------------
mat_body = bpy.data.materials.new(name="Pineapple_Fruit")
mat_body.use_nodes = True
bsdf_body = mat_body.node_tree.nodes.get("Principled BSDF")
if bsdf_body:
    bsdf_body.inputs['Base Color'].default_value = (0.86, 0.50, 0.08, 1.0)
    bsdf_body.inputs['Roughness'].default_value = 0.35

mat_crown = bpy.data.materials.new(name="Pineapple_Crown")
mat_crown.use_nodes = True
bsdf_crown = mat_crown.node_tree.nodes.get("Principled BSDF")
if bsdf_crown:
    bsdf_crown.inputs['Base Color'].default_value = (0.14, 0.35, 0.24, 1.0)
    bsdf_crown.inputs['Roughness'].default_value = 0.28

obj_body.data.materials.append(mat_body)
obj_crown.data.materials.append(mat_crown)

# Set smooth shading
for poly in obj_body.data.polygons:
    poly.use_smooth = True
for poly in obj_crown.data.polygons:
    poly.use_smooth = True

# Join body and crown into single cohesive object
bpy.ops.object.select_all(action='DESELECT')
obj_body.select_set(True)
obj_crown.select_set(True)
bpy.context.view_layer.objects.active = obj_body
bpy.ops.object.join()

pineapple = bpy.context.active_object
pineapple.name = "Pineapple"
pineapple.location = (0, 0, 0)

# Apply level-1 Subdivision Surface modifier
subsurf = pineapple.modifiers.new(name="Subdivision", type='SUBSURF')
subsurf.levels = 1
subsurf.render_levels = 1