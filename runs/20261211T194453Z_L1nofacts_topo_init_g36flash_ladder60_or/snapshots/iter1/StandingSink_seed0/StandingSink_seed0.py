import bpy
import math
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
# GEOMETRY GENERATION HELPERS
# ==============================================================================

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
        b_center_x = sum(all_verts[i][0] for i in b_ring) / float(verts_per_ring)
        b_center_y = sum(all_verts[i][1] for i in b_ring) / float(verts_per_ring)
        b_center_z = all_verts[b_ring[0]][2]
        b_center_idx = len(all_verts)
        all_verts.append((b_center_x, b_center_y, b_center_z))
        
        for j in range(verts_per_ring):
            next_j = (j + 1) % verts_per_ring
            all_faces.append([b_center_idx, b_ring[next_j], b_ring[j]])
            
    if cap_top and len(ring_defs) > 0:
        t_ring = ring_vert_indices[-1]
        t_center_x = sum(all_verts[i][0] for i in t_ring) / float(verts_per_ring)
        t_center_y = sum(all_verts[i][1] for i in t_ring) / float(verts_per_ring)
        t_center_z = all_verts[t_ring[0]][2]
        t_center_idx = len(all_verts)
        all_verts.append((t_center_x, t_center_y, t_center_z))
        
        for j in range(verts_per_ring):
            next_j = (j + 1) % verts_per_ring
            all_faces.append([t_center_idx, t_ring[j], t_ring[next_j]])
            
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
    
    verts = []
    for i in range(n_sides):
        angle = 2.0 * math.pi * i / n_sides
        offset = (dir_x * math.cos(angle) + dir_y * math.sin(angle)) * r1
        verts.append(p1 + offset)
        
    for i in range(n_sides):
        angle = 2.0 * math.pi * i / n_sides
        offset = (dir_x * math.cos(angle) + dir_y * math.sin(angle)) * r2
        verts.append(p2 + offset)
        
    faces = []
    for i in range(n_sides):
        next_i = (i + 1) % n_sides
        faces.append([i, next_i, n_sides + next_i, n_sides + i])
        
    if cap_bottom:
        verts.append(p1)
        b_idx = len(verts) - 1
        for i in range(n_sides):
            next_i = (i + 1) % n_sides
            faces.append([b_idx, next_i, i])
            
    if cap_top:
        verts.append(p2)
        t_idx = len(verts) - 1
        for i in range(n_sides):
            next_i = (i + 1) % n_sides
            faces.append([t_idx, n_sides + i, n_sides + next_i])
            
    return [tuple(v) for v in verts], faces

def make_sphere_mesh_data(cx, cy, cz, r, n_lat=10, n_lon=16):
    verts = [(cx, cy, cz + r)]
    for i in range(1, n_lat):
        phi = math.pi * i / n_lat
        z = cz + r * math.cos(phi)
        r_slice = r * math.sin(phi)
        for j in range(n_lon):
            theta = 2.0 * math.pi * j / n_lon
            x = cx + r_slice * math.cos(theta)
            y = cy + r_slice * math.sin(theta)
            verts.append((x, y, z))
    verts.append((cx, cy, cz - r))
    
    faces = []
    for j in range(n_lon):
        next_j = (j + 1) % n_lon
        faces.append([0, 1 + j, 1 + next_j])
        
    for i in range(n_lat - 2):
        r1 = 1 + i * n_lon
        r2 = 1 + (i + 1) * n_lon
        for j in range(n_lon):
            next_j = (j + 1) % n_lon
            faces.append([r1 + j, r1 + next_j, r2 + next_j, r2 + j])
            
    s_idx = len(verts) - 1
    last_r = 1 + (n_lat - 2) * n_lon
    for j in range(n_lon):
        next_j = (j + 1) % n_lon
        faces.append([s_idx, last_r + next_j, last_r + j])
        
    return verts, faces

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
        vs, fs = make_sphere_mesh_data(p_end[0], p_end[1], p_end[2], 0.007, n_lat=8, n_lon=12)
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

curve_data = bpy.data.curves.new(name="Gooseneck_curve", type='CURVE')
curve_data.dimensions = '3D'
curve_data.bevel_depth = 0.013
curve_data.bevel_resolution = 8
curve_data.use_fill_caps = True

spline = curve_data.splines.new('POLY')

pts = []
z_start = 0.90
z_arch_start = 1.05
for i in range(8):
    t = i / 7.0
    pts.append((0.0, 0.16, z_start + t * (z_arch_start - z_start)))

arch_center_y = 0.075
arch_center_z = 1.05
arch_r = 0.085
for i in range(1, 17):
    angle = (i / 16.0) * math.pi
    y = arch_center_y + arch_r * math.cos(angle)
    z = arch_center_z + arch_r * math.sin(angle)
    pts.append((0.0, y, z))

spout_tip_y = arch_center_y - arch_r
spout_tip_z = arch_center_z - 0.035
pts.append((0.0, spout_tip_y, spout_tip_z))

spline.points.add(len(pts) - 1)
for i, pt in enumerate(pts):
    spline.points[i].co = (pt[0], pt[1], pt[2], 1.0)

gooseneck_obj = bpy.data.objects.new("GooseneckSpout", curve_data)
bpy.context.collection.objects.link(gooseneck_obj)

bpy.context.view_layer.objects.active = gooseneck_obj
gooseneck_obj.select_set(True)
bpy.ops.object.convert(target='MESH')

if chrome_mat:
    gooseneck_obj.data.materials.append(chrome_mat)

for poly in gooseneck_obj.data.polygons:
    poly.use_smooth = True

aerator = create_cylinder_object("AeratorNozzle", (0.0, spout_tip_y, spout_tip_z), (0.0, spout_tip_y, spout_tip_z - 0.015), 0.014, 0.015, n_sides=20, material=chrome_mat)

# 4. CHROME HOT & COLD HANDLES
cold_handle = build_cross_handle(x=-0.16, y=0.16, z=0.88, name="ColdHandle", material=chrome_mat)
hot_handle  = build_cross_handle(x=0.16,  y=0.16, z=0.88, name="HotHandle",  material=chrome_mat)

# 5. DRAIN HARDWARE & OVERFLOW ACCENT
drain_flange = create_cylinder_object("DrainFlange", (0.0, -0.03, 0.710), (0.0, -0.03, 0.714), 0.036, 0.036, n_sides=20, material=chrome_mat)
drain_stopper = create_cylinder_object("DrainStopper", (0.0, -0.03, 0.714), (0.0, -0.03, 0.717), 0.022, 0.022, n_sides=20, material=chrome_mat)

overflow_ring = create_cylinder_object("OverflowRing", (0.0, -0.195, 0.815), (0.0, -0.198, 0.815), 0.012, 0.010, n_sides=16, material=chrome_mat)