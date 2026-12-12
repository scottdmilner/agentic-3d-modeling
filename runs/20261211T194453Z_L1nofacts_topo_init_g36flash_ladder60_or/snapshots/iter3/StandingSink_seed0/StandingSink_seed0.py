import bpy
import math
import mathutils
from mathutils import Vector

# Clear existing objects and materials from scene
bpy.ops.object.select_all(action='SELECT')
bpy.ops.object.delete()

for mesh in list(bpy.data.meshes):
    bpy.data.meshes.remove(mesh)
for mat in list(bpy.data.materials):
    bpy.data.materials.remove(mat)
for curve in list(bpy.data.curves):
    bpy.data.curves.remove(curve)

# ==============================================================================
# MATERIALS SETUP
# ==============================================================================

def create_forest_green_marble_material():
    mat = bpy.data.materials.new(name="DarkForestGreenMarble")
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    links = mat.node_tree.links
    nodes.clear()

    output = nodes.new(type='ShaderNodeOutputMaterial')
    bsdf = nodes.new(type='ShaderNodeBsdfPrincipled')
    
    tex_coord = nodes.new(type='ShaderNodeTexCoord')
    mapping = nodes.new(type='ShaderNodeMapping')
    mapping.inputs['Scale'].default_value = (3.0, 3.0, 3.0)
    
    noise = nodes.new(type='ShaderNodeTexNoise')
    noise.inputs['Scale'].default_value = 4.5
    noise.inputs['Detail'].default_value = 6.0
    noise.inputs['Roughness'].default_value = 0.55
    noise.inputs['Distortion'].default_value = 2.2
    
    color_ramp = nodes.new(type='ShaderNodeValToRGB')
    color_ramp.color_ramp.elements[0].position = 0.42
    color_ramp.color_ramp.elements[0].color = (0.005, 0.045, 0.018, 1.0)  # Dark Forest Green
    color_ramp.color_ramp.elements[1].position = 0.56
    color_ramp.color_ramp.elements[1].color = (0.28, 0.38, 0.30, 1.0)   # Light Marble Vein
    
    links.new(tex_coord.outputs['Object'], mapping.inputs['Vector'])
    links.new(mapping.outputs['Vector'], noise.inputs['Vector'])
    links.new(noise.outputs['Fac'], color_ramp.inputs['Fac'])
    links.new(color_ramp.outputs['Color'], bsdf.inputs['Base Color'])
    
    bsdf.inputs['Roughness'].default_value = 0.08
    
    if 'Coat Weight' in bsdf.inputs:
        bsdf.inputs['Coat Weight'].default_value = 1.0
        bsdf.inputs['Coat Roughness'].default_value = 0.02
    elif 'Clearcoat' in bsdf.inputs:
        bsdf.inputs['Clearcoat'].default_value = 1.0
        bsdf.inputs['Clearcoat Roughness'].default_value = 0.02

    links.new(bsdf.outputs['BSDF'], output.inputs['Surface'])
    return mat

def create_chrome_material():
    mat = bpy.data.materials.new(name="ChromeMetal")
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    bsdf = nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs['Base Color'].default_value = (0.92, 0.93, 0.95, 1.0)
        bsdf.inputs['Metallic'].default_value = 1.0
        bsdf.inputs['Roughness'].default_value = 0.05
    return mat

marble_mat = create_forest_green_marble_material()
chrome_mat = create_chrome_material()

# ==============================================================================
# GEOMETRY GENERATION HELPERS (PURE QUAD TOPOLOGY)
# ==============================================================================

def add_quad_cap_to_ring(all_verts, ring_indices, normal_dir, is_top=True):
    """
    Caps an ordered boundary ring of N = 4k vertices with pure quads (k x k grid).
    Zero triangles, zero poles of valence >= 5.
    """
    N = len(ring_indices)
    k = N // 4
    if N % 4 != 0 or k < 1:
        return []
    
    grid_idx = {}
    boundary_coords = []
    
    for i in range(k):
        boundary_coords.append((i, 0))
    for j in range(k):
        boundary_coords.append((k, j))
    for i in range(k, 0, -1):
        boundary_coords.append((i, k))
    for j in range(k, 0, -1):
        boundary_coords.append((0, j))
        
    for m, (gi, gj) in enumerate(boundary_coords):
        grid_idx[(gi, gj)] = ring_indices[m]
        
    for gi in range(1, k):
        u = gi / float(k)
        for gj in range(1, k):
            v = gj / float(k)
            p_bot = Vector(all_verts[grid_idx[(gi, 0)]])
            p_top = Vector(all_verts[grid_idx[(gi, k)]])
            p_left = Vector(all_verts[grid_idx[(0, gj)]])
            p_right = Vector(all_verts[grid_idx[(k, gj)]])
            
            pos_v = p_bot * (1.0 - v) + p_top * v
            pos_h = p_left * (1.0 - u) + p_right * u
            pos = (pos_v + pos_h) * 0.5
            
            new_idx = len(all_verts)
            all_verts.append((pos.x, pos.y, pos.z))
            grid_idx[(gi, gj)] = new_idx
            
    faces = []
    for gi in range(k):
        for gj in range(k):
            v0 = grid_idx[(gi, gj)]
            v1 = grid_idx[(gi + 1, gj)]
            v2 = grid_idx[(gi + 1, gj + 1)]
            v3 = grid_idx[(gi, gj + 1)]
            
            if is_top:
                faces.append([v0, v1, v2, v3])
            else:
                faces.append([v0, v3, v2, v1])
                
    return faces

def make_rounded_rect_ring(z, width, depth, radius, n_corner_pts=8, center_x=0.0, center_y=0.0):
    hw = max(width / 2.0 - radius, 0.001)
    hd = max(depth / 2.0 - radius, 0.001)
    verts = []
    
    corners = [
        (center_x + hw, center_y + hd, 0.0),                  # Top-Right
        (center_x - hw, center_y + hd, math.pi / 2.0),         # Top-Left
        (center_x - hw, center_y - hd, math.pi),               # Bottom-Left
        (center_x + hw, center_y - hd, 3.0 * math.pi / 2.0)    # Bottom-Right
    ]
    
    for cx, cy, start_angle in corners:
        for i in range(n_corner_pts):
            angle = start_angle + (math.pi / 2.0) * (i / float(n_corner_pts))
            x = cx + radius * math.cos(angle)
            y = cy + radius * math.sin(angle)
            verts.append((x, y, z))
            
    return verts

def create_lofted_rounded_rect_shape(name, ring_defs, material, cap_bottom=True, cap_top=True, subsurf_level=2):
    all_verts = []
    all_faces = []
    
    ring_vert_indices = []
    n_corner_pts = 8
    verts_per_ring = 4 * n_corner_pts
    
    for ring_idx, (z, w, d, r, cx, cy) in enumerate(ring_defs):
        ring_verts = make_rounded_rect_ring(z, w, d, r, n_corner_pts=n_corner_pts, center_x=cx, center_y=cy)
        start_idx = len(all_verts)
        all_verts.extend(ring_verts)
        ring_vert_indices.append([start_idx + i for i in range(verts_per_ring)])
        
    for k in range(len(ring_defs) - 1):
        r1 = ring_vert_indices[k]
        r2 = ring_vert_indices[k+1]
        for j in range(verts_per_ring):
            next_j = (j + 1) % verts_per_ring
            all_faces.append([r1[j], r1[next_j], r2[next_j], r2[j]])
            
    if cap_bottom and len(ring_defs) > 0:
        b_ring = ring_vert_indices[0]
        b_faces = add_quad_cap_to_ring(all_verts, b_ring, Vector((0, 0, 1)), is_top=False)
        all_faces.extend(b_faces)
            
    if cap_top and len(ring_defs) > 0:
        t_ring = ring_vert_indices[-1]
        t_faces = add_quad_cap_to_ring(all_verts, t_ring, Vector((0, 0, 1)), is_top=True)
        all_faces.extend(t_faces)
            
    mesh = bpy.data.meshes.new(name + "_mesh")
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    
    mesh.from_pydata(all_verts, [], all_faces)
    mesh.update()
    
    for poly in mesh.polygons:
        poly.use_smooth = True
        
    if material:
        obj.data.materials.append(material)
        
    if subsurf_level > 0:
        mod = obj.modifiers.new(name="Subdivision", type='SUBSURF')
        mod.levels = subsurf_level
        mod.render_levels = subsurf_level
        
    return obj

def make_cylinder_mesh_data(p1, p2, r1, r2, n_sides=16, cap_bottom=True, cap_top=True):
    if n_sides % 4 != 0:
        n_sides = int(math.ceil(n_sides / 4.0)) * 4
        
    p1 = Vector(p1)
    p2 = Vector(p2)
    axis = p2 - p1
    height = axis.magnitude
    if height < 1e-6:
        return [], []
    dir_z = axis.normalized()
    
    up = Vector((0, 0, 1))
    if abs(dir_z.dot(up)) > 0.99:
        up = Vector((0, 1, 0))
    dir_x = dir_z.cross(up).normalized()
    dir_y = dir_z.cross(dir_x).normalized()
    
    all_verts = []
    
    r1_indices = []
    for i in range(n_sides):
        angle = 2.0 * math.pi * i / n_sides
        offset = (dir_x * math.cos(angle) + dir_y * math.sin(angle)) * r1
        r1_indices.append(len(all_verts))
        all_verts.append(tuple(p1 + offset))
        
    r2_indices = []
    for i in range(n_sides):
        angle = 2.0 * math.pi * i / n_sides
        offset = (dir_x * math.cos(angle) + dir_y * math.sin(angle)) * r2
        r2_indices.append(len(all_verts))
        all_verts.append(tuple(p2 + offset))
        
    faces = []
    for i in range(n_sides):
        next_i = (i + 1) % n_sides
        faces.append([r1_indices[i], r1_indices[next_i], r2_indices[next_i], r2_indices[i]])
        
    if cap_bottom:
        b_faces = add_quad_cap_to_ring(all_verts, r1_indices, dir_z, is_top=False)
        faces.extend(b_faces)
        
    if cap_top:
        t_faces = add_quad_cap_to_ring(all_verts, r2_indices, dir_z, is_top=True)
        faces.extend(t_faces)
        
    return all_verts, faces

def make_sphere_mesh_data(cx, cy, cz, r, n=3):
    """
    Generates a normalized box-sphere with 6 * n^2 pure quad faces and consistent outward winding.
    """
    center = Vector((cx, cy, cz))
    all_verts = []
    vert_map = {}
    
    def get_vert_index(v_cube):
        v_norm = v_cube.normalized()
        pos = center + v_norm * r
        key = (round(pos.x, 6), round(pos.y, 6), round(pos.z, 6))
        if key not in vert_map:
            vert_map[key] = len(all_verts)
            all_verts.append((pos.x, pos.y, pos.z))
        return vert_map[key]
    
    faces = []
    # All 6 cube face basis configurations oriented with CCW outward normals
    cube_faces = [
        (Vector((-1, -1,  1)), Vector((2, 0, 0)), Vector((0, 2, 0))),  # +Z
        (Vector((-1,  1, -1)), Vector((2, 0, 0)), Vector((0, -2, 0))), # -Z
        (Vector(( 1, -1, -1)), Vector((0, 2, 0)), Vector((0, 0, 2))),  # +X
        (Vector((-1,  1, -1)), Vector((0, -2, 0)), Vector((0, 0, 2))), # -X
        (Vector((-1,  1, -1)), Vector((0, 0, 2)), Vector((2, 0, 0))),  # +Y
        (Vector(( 1, -1, -1)), Vector((0, 0, 2)), Vector((-2, 0, 0))), # -Y
    ]
    
    for origin, u_dir, v_dir in cube_faces:
        for i in range(n):
            for j in range(n):
                u0 = i / float(n)
                u1 = (i + 1) / float(n)
                v0 = j / float(n)
                v1 = (j + 1) / float(n)
                
                p00 = origin + u_dir * u0 + v_dir * v0
                p10 = origin + u_dir * u1 + v_dir * v0
                p11 = origin + u_dir * u1 + v_dir * v1
                p01 = origin + u_dir * u0 + v_dir * v1
                
                i00 = get_vert_index(p00)
                i10 = get_vert_index(p10)
                i11 = get_vert_index(p11)
                i01 = get_vert_index(p01)
                
                faces.append([i00, i10, i11, i01])
                
    return all_verts, faces

def create_cylinder_object(name, p1, p2, r1, r2, n_sides=16, material=None):
    verts, faces = make_cylinder_mesh_data(p1, p2, r1, r2, n_sides=n_sides)
    mesh = bpy.data.meshes.new(name + "_mesh")
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    mesh.from_pydata(verts, [], faces)
    mesh.update()
    
    for poly in mesh.polygons:
        poly.use_smooth = True
        
    if material:
        obj.data.materials.append(material)
    return obj

def create_lofted_tube(name, pts, radius=0.013, n_sides=16, material=None):
    if n_sides % 4 != 0:
        n_sides = int(math.ceil(n_sides / 4.0)) * 4
        
    all_verts = []
    all_faces = []
    
    N = len(pts)
    tangents = []
    for i in range(N):
        if i == 0:
            t = (pts[1] - pts[0]).normalized()
        elif i == N - 1:
            t = (pts[N-1] - pts[N-2]).normalized()
        else:
            t = (pts[i+1] - pts[i-1]).normalized()
        tangents.append(t)
        
    frames_x = []
    frames_y = []
    
    t0 = tangents[0]
    up = Vector((1, 0, 0)) if abs(t0.dot(Vector((0,0,1)))) > 0.9 else Vector((0, 0, 1))
    x0 = t0.cross(up).normalized()
    y0 = t0.cross(x0).normalized()
    frames_x.append(x0)
    frames_y.append(y0)
    
    for i in range(1, N):
        t_prev = tangents[i-1]
        t_curr = tangents[i]
        axis = t_prev.cross(t_curr)
        if axis.magnitude > 1e-6:
            axis.normalize()
            angle = math.acos(max(-1.0, min(1.0, t_prev.dot(t_curr))))
            q = mathutils.Quaternion(axis, angle)
            xi = q @ frames_x[-1]
            yi = q @ frames_y[-1]
        else:
            xi = Vector(frames_x[-1])
            yi = Vector(frames_y[-1])
        xi = (xi - t_curr * xi.dot(t_curr)).normalized()
        yi = t_curr.cross(xi).normalized()
        frames_x.append(xi)
        frames_y.append(yi)
        
    ring_indices = []
    for i in range(N):
        p = pts[i]
        fx = frames_x[i]
        fy = frames_y[i]
        ring = []
        for j in range(n_sides):
            angle = 2.0 * math.pi * j / n_sides
            v_pos = p + (fx * math.cos(angle) + fy * math.sin(angle)) * radius
            ring.append(len(all_verts))
            all_verts.append((v_pos.x, v_pos.y, v_pos.z))
        ring_indices.append(ring)
        
    for i in range(N - 1):
        r1 = ring_indices[i]
        r2 = ring_indices[i+1]
        for j in range(n_sides):
            next_j = (j + 1) % n_sides
            all_faces.append([r1[j], r1[next_j], r2[next_j], r2[j]])
            
    b_faces = add_quad_cap_to_ring(all_verts, ring_indices[0], tangents[0], is_top=False)
    all_faces.extend(b_faces)
    
    t_faces = add_quad_cap_to_ring(all_verts, ring_indices[-1], tangents[-1], is_top=True)
    all_faces.extend(t_faces)
    
    mesh = bpy.data.meshes.new(name + "_mesh")
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    mesh.from_pydata(all_verts, [], all_faces)
    mesh.update()
    
    for poly in mesh.polygons:
        poly.use_smooth = True
        
    if material:
        obj.data.materials.append(material)
        
    return obj

def build_cross_handle(x, y, z, name, material):
    v1, f1 = make_cylinder_mesh_data((x, y, z), (x, y, z + 0.022), 0.026, 0.016, n_sides=20)
    v2, f2 = make_cylinder_mesh_data((x, y, z + 0.022), (x, y, z + 0.050), 0.008, 0.008, n_sides=16)
    
    hub_z = z + 0.055
    v3, f3 = make_cylinder_mesh_data((x, y, hub_z - 0.008), (x, y, hub_z + 0.012), 0.011, 0.009, n_sides=16)
    
    all_verts = list(v1) + list(v2) + list(v3)
    all_faces = list(f1) + [[i + len(v1) for i in f] for f in f2] + [[i + len(v1) + len(v2) for i in f] for f in f3]
    
    arm_dirs = [(0.032, 0, 0), (-0.032, 0, 0), (0, 0.032, 0), (0, -0.032, 0)]
    for dx, dy, dz in arm_dirs:
        p_start = (x, y, hub_z)
        p_end = (x + dx, y + dy, hub_z + dz)
        
        off_a = len(all_verts)
        va, fa = make_cylinder_mesh_data(p_start, p_end, 0.0055, 0.005, n_sides=12)
        all_verts.extend(va)
        all_faces.extend([[i + off_a for i in f] for f in fa])
        
        off_s = len(all_verts)
        vs, fs = make_sphere_mesh_data(p_end[0], p_end[1], p_end[2], 0.007, n=3)
        all_verts.extend(vs)
        all_faces.extend([[i + off_s for i in f] for f in fs])
        
    mesh = bpy.data.meshes.new(name + "_mesh")
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    mesh.from_pydata(all_verts, [], all_faces)
    mesh.update()
    
    for poly in mesh.polygons:
        poly.use_smooth = True
        
    if material:
        obj.data.materials.append(material)
    return obj

# ==============================================================================
# MODEL ASSEMBLY
# ==============================================================================

# 1. PEDESTAL COLUMN
pedestal_rings = [
    (0.00, 0.42, 0.42, 0.08, 0.0, 0.0),   # Base plate floor
    (0.04, 0.42, 0.42, 0.08, 0.0, 0.0),   # Base plate top edge
    (0.08, 0.36, 0.36, 0.06, 0.0, 0.0),   # Lower moulding step
    (0.16, 0.26, 0.26, 0.05, 0.0, 0.0),   # Lower column taper
    (0.38, 0.20, 0.20, 0.04, 0.0, 0.0),   # Slender waist
    (0.58, 0.24, 0.24, 0.05, 0.0, 0.0),   # Upper stem flare
    (0.68, 0.32, 0.30, 0.06, 0.0, 0.0),   # Capital neck
    (0.75, 0.38, 0.34, 0.07, 0.0, 0.0),   # Top capital support
]
pedestal_obj = create_lofted_rounded_rect_shape("Pedestal", pedestal_rings, marble_mat, cap_bottom=True, cap_top=True)

# 2. SINK BASIN
basin_rings = [
    # Outer Flared Shell
    (0.75, 0.38, 0.34, 0.07, 0.0, 0.0),      # Mating bottom edge
    (0.78, 0.54, 0.46, 0.09, 0.0, 0.0),      # Flaring underside
    (0.88, 0.68, 0.56, 0.12, 0.0, 0.0),      # Outer top rim
    
    # Deck & Inner Bowl
    (0.88, 0.67, 0.55, 0.115, 0.0, 0.0),     # Flat deck edge
    (0.86, 0.58, 0.44, 0.09, 0.0, -0.02),    # Inner deck rim
    (0.80, 0.50, 0.38, 0.08, 0.0, -0.03),    # Upper bowl wall
    (0.75, 0.38, 0.28, 0.06, 0.0, -0.03),    # Mid bowl wall curve
    (0.725, 0.22, 0.18, 0.05, 0.0, -0.03),   # Lower bowl floor
    (0.71, 0.09, 0.09, 0.045, 0.0, -0.03),   # Drain well floor
]
basin_obj = create_lofted_rounded_rect_shape("Basin", basin_rings, marble_mat, cap_bottom=False, cap_top=True)

# 3. CHROME GOOSENECK FAUCET
faucet_base = create_cylinder_object("FaucetBase", (0.0, 0.16, 0.88), (0.0, 0.16, 0.90), 0.026, 0.020, n_sides=20, material=chrome_mat)

spout_pts = []
z_start = 0.90
z_arch_start = 1.05
for i in range(8):
    t = i / 7.0
    spout_pts.append(Vector((0.0, 0.16, z_start + t * (z_arch_start - z_start))))

arch_center_y = 0.075
arch_center_z = 1.05
arch_r = 0.085
for i in range(1, 17):
    angle = (i / 16.0) * math.pi
    y = arch_center_y + arch_r * math.cos(angle)
    z = arch_center_z + arch_r * math.sin(angle)
    spout_pts.append(Vector((0.0, y, z)))

spout_tip_y = arch_center_y - arch_r
spout_tip_z = arch_center_z - 0.035
spout_pts.append(Vector((0.0, spout_tip_y, spout_tip_z)))

gooseneck_obj = create_lofted_tube("GooseneckSpout", spout_pts, radius=0.013, n_sides=16, material=chrome_mat)

aerator = create_cylinder_object("AeratorNozzle", (0.0, spout_tip_y, spout_tip_z), (0.0, spout_tip_y, spout_tip_z - 0.015), 0.014, 0.015, n_sides=20, material=chrome_mat)

# 4. CHROME HOT & COLD HANDLES
cold_handle = build_cross_handle(x=-0.16, y=0.16, z=0.88, name="ColdHandle", material=chrome_mat)
hot_handle  = build_cross_handle(x=0.16,  y=0.16, z=0.88, name="HotHandle",  material=chrome_mat)

# 5. DRAIN HARDWARE & OVERFLOW ACCENT
drain_flange = create_cylinder_object("DrainFlange", (0.0, -0.03, 0.710), (0.0, -0.03, 0.714), 0.036, 0.036, n_sides=20, material=chrome_mat)
drain_stopper = create_cylinder_object("DrainStopper", (0.0, -0.03, 0.714), (0.0, -0.03, 0.717), 0.022, 0.022, n_sides=20, material=chrome_mat)

overflow_ring = create_cylinder_object("OverflowRing", (0.0, -0.195, 0.815), (0.0, -0.198, 0.815), 0.012, 0.010, n_sides=16, material=chrome_mat)
