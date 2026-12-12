import bpy
import bmesh
import math
from mathutils import Vector, Matrix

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
    noise.inputs['Scale'].default_value = 4.0
    noise.inputs['Detail'].default_value = 5.0
    noise.inputs['Roughness'].default_value = 0.6
    noise.inputs['Distortion'].default_value = 2.2
    
    color_ramp = nodes.new(type='ShaderNodeValToRGB')
    color_ramp.color_ramp.elements[0].position = 0.42
    color_ramp.color_ramp.elements[0].color = (0.008, 0.045, 0.02, 1.0)  # Dark Forest Green
    color_ramp.color_ramp.elements[1].position = 0.52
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
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs['Base Color'].default_value = (0.92, 0.93, 0.95, 1.0)
        bsdf.inputs['Metallic'].default_value = 1.0
        bsdf.inputs['Roughness'].default_value = 0.05
    return mat

marble_mat = create_forest_green_marble_material()
chrome_mat = create_chrome_material()

# ==============================================================================
# GEOMETRY HELPERS (100% QUAD TOPOLOGY)
# ==============================================================================

def fill_quad_cap(bm, ring_verts, reverse=False):
    """Fills a closed loop of 4k vertices with a 100% quad grid cap using transfinite interpolation."""
    N = len(ring_verts)
    if N % 4 != 0 or N < 4:
        return
    k = N // 4

    grid = [[None for _ in range(k + 1)] for _ in range(k + 1)]

    # Assign perimeter vertices along the 4 edges of the quad grid
    for u in range(k):
        grid[u][0] = ring_verts[u]
    for v in range(k):
        grid[k][v] = ring_verts[k + v]
    for u in range(k):
        grid[k - u][k] = ring_verts[2 * k + u]
    for v in range(k):
        grid[0][k - v] = ring_verts[3 * k + v]

    # Bilinear Coons patch for interior grid vertices
    for u in range(1, k):
        s = u / float(k)
        for v in range(1, k):
            t = v / float(k)

            P_s0 = grid[u][0].co
            P_s1 = grid[u][k].co
            P_0t = grid[0][v].co
            P_1t = grid[k][v].co

            P_00 = grid[0][0].co
            P_10 = grid[k][0].co
            P_01 = grid[0][k].co
            P_11 = grid[k][k].co

            co = (1.0 - t) * P_s0 + t * P_s1 + (1.0 - s) * P_0t + s * P_1t - (
                (1.0 - s) * (1.0 - t) * P_00 + s * (1.0 - t) * P_10 +
                (1.0 - s) * t * P_01 + s * t * P_11
            )
            grid[u][v] = bm.verts.new(co)

    # Create all quad faces across the grid cap
    for u in range(k):
        for v in range(k):
            v1 = grid[u][v]
            v2 = grid[u + 1][v]
            v3 = grid[u + 1][v + 1]
            v4 = grid[u][v + 1]
            try:
                if reverse:
                    bm.faces.new([v1, v4, v3, v2])
                else:
                    bm.faces.new([v1, v2, v3, v4])
            except ValueError:
                pass

def generate_rounded_rect_verts(z, width, depth, radius, center_x=0.0, center_y=0.0, num_corner_pts=8):
    """Generates a closed loop of 3D vertices for a rounded rectangle (total vertices = 4 * num_corner_pts)."""
    half_w = max(width / 2.0 - radius, 0.0005)
    half_d = max(depth / 2.0 - radius, 0.0005)
    verts = []
    centers = [
        (center_x + half_w, center_y + half_d),
        (center_x - half_w, center_y + half_d),
        (center_x - half_w, center_y - half_d),
        (center_x + half_w, center_y - half_d)
    ]
    angles = [
        (0.0, math.pi / 2.0),
        (math.pi / 2.0, math.pi),
        (math.pi, 3.0 * math.pi / 2.0),
        (3.0 * math.pi / 2.0, 2.0 * math.pi)
    ]
    for (cx, cy), (a_start, a_end) in zip(centers, angles):
        for i in range(num_corner_pts):
            t = i / float(num_corner_pts)
            angle = a_start + t * (a_end - a_start)
            x = cx + radius * math.cos(angle)
            y = cy + radius * math.sin(angle)
            verts.append(Vector((x, y, z)))
    return verts

def create_lofted_shape(name, ring_defs, material, close_bottom=True, close_top=True, subsurf_level=2):
    """Lofts rounded rectangle rings into a smooth object capped with clean quad grids."""
    mesh = bpy.data.meshes.new(name + "_mesh")
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)

    bm = bmesh.new()
    ring_bm_verts = []

    for ring in ring_defs:
        z, w, d, r, cx, cy = ring
        coords = generate_rounded_rect_verts(z, w, d, r, cx, cy, num_corner_pts=8)
        bm_verts = [bm.verts.new(c) for c in coords]
        ring_bm_verts.append(bm_verts)

    for i in range(len(ring_bm_verts) - 1):
        r1 = ring_bm_verts[i]
        r2 = ring_bm_verts[i+1]
        n = len(r1)
        for j in range(n):
            next_j = (j + 1) % n
            bm.faces.new([r1[j], r1[next_j], r2[next_j], r2[j]])

    if close_bottom and len(ring_bm_verts) > 0:
        fill_quad_cap(bm, ring_bm_verts[0], reverse=True)

    if close_top and len(ring_bm_verts) > 0:
        fill_quad_cap(bm, ring_bm_verts[-1], reverse=False)

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    for f in bm.faces:
        f.smooth = True

    bm.to_mesh(mesh)
    bm.free()

    if material:
        obj.data.materials.append(material)

    if subsurf_level > 0:
        mod = obj.modifiers.new(name="Subdivision", type='SUBSURF')
        mod.levels = subsurf_level
        mod.render_levels = subsurf_level

    return obj

def add_cylinder_to_bm(bm, center_bottom, radius_bottom, radius_top, height, num_sides=16, cap_bottom=True, cap_top=True):
    """Adds a quad-topologized tapered cylinder to an existing BMesh."""
    x0, y0, z0 = center_bottom
    b_verts, t_verts = [], []

    for i in range(num_sides):
        angle = 2.0 * math.pi * i / num_sides
        ca, sa = math.cos(angle), math.sin(angle)
        vb = bm.verts.new(Vector((x0 + radius_bottom * ca, y0 + radius_bottom * sa, z0)))
        vt = bm.verts.new(Vector((x0 + radius_top * ca, y0 + radius_top * sa, z0 + height)))
        b_verts.append(vb)
        t_verts.append(vt)

    for i in range(num_sides):
        next_i = (i + 1) % num_sides
        bm.faces.new([b_verts[i], b_verts[next_i], t_verts[next_i], t_verts[i]])

    if cap_bottom:
        fill_quad_cap(bm, b_verts, reverse=True)
    if cap_top:
        fill_quad_cap(bm, t_verts, reverse=False)

    return b_verts, t_verts

def add_tube_to_bm(bm, points, radii, num_sides=16, cap_start=True, cap_end=True):
    """Sweeps a quad-topologized tube along a path into an existing BMesh."""
    rings = []
    num_pts = len(points)
    
    if isinstance(radii, (int, float)):
        radii = [radii] * num_pts

    for i, pt in enumerate(points):
        if i == 0:
            tangent = (points[1] - points[0]).normalized()
        elif i == num_pts - 1:
            tangent = (points[-1] - points[-2]).normalized()
        else:
            tangent = (points[i+1] - points[i-1]).normalized()

        up = Vector((0, 0, 1))
        if abs(tangent.dot(up)) > 0.99:
            up = Vector((0, 1, 0))
        normal = tangent.cross(up).normalized()
        binormal = tangent.cross(normal).normalized()

        r = radii[i]
        ring_verts = []
        for s in range(num_sides):
            angle = 2.0 * math.pi * s / num_sides
            offset = (normal * math.cos(angle) + binormal * math.sin(angle)) * r
            v = bm.verts.new(pt + offset)
            ring_verts.append(v)
        rings.append(ring_verts)

    for i in range(len(rings) - 1):
        r1 = rings[i]
        r2 = rings[i+1]
        for j in range(num_sides):
            next_j = (j + 1) % num_sides
            bm.faces.new([r1[j], r1[next_j], r2[next_j], r2[j]])

    if cap_start:
        fill_quad_cap(bm, rings[0], reverse=True)
    if cap_end:
        fill_quad_cap(bm, rings[-1], reverse=False)

    return rings

# ==============================================================================
# MODEL CONSTRUCTION
# ==============================================================================

# 1. PEDESTAL COLUMN
pedestal_rings = [
    (0.00, 0.38, 0.38, 0.07, 0.0, 0.0),   # Base plate
    (0.04, 0.38, 0.38, 0.07, 0.0, 0.0),   # Step
    (0.09, 0.32, 0.32, 0.06, 0.0, 0.0),   # Lower taper
    (0.18, 0.22, 0.22, 0.045, 0.0, 0.0),  # Lower stem
    (0.38, 0.17, 0.17, 0.035, 0.0, 0.0),  # Waist
    (0.58, 0.21, 0.21, 0.045, 0.0, 0.0),  # Upper stem transition
    (0.68, 0.30, 0.27, 0.06, 0.0, 0.0),   # Capital neck
    (0.74, 0.36, 0.31, 0.07, 0.0, 0.0),   # Top support capital
]
pedestal_obj = create_lofted_shape("Pedestal", pedestal_rings, marble_mat, close_bottom=True, close_top=True)

# 2. SINK BASIN
basin_rings = [
    (0.74, 0.36, 0.31, 0.07, 0.0, 0.0),      # Bottom mating edge
    (0.76, 0.58, 0.48, 0.08, 0.0, 0.0),      # Outer flare underside
    (0.88, 0.65, 0.54, 0.09, 0.0, 0.0),      # Outer top rim
    (0.88, 0.55, 0.34, 0.07, 0.0, -0.055),   # Inner rim deck edge
    (0.84, 0.52, 0.31, 0.06, 0.0, -0.055),   # Upper bowl wall
    (0.79, 0.44, 0.25, 0.05, 0.0, -0.055),   # Mid bowl wall
    (0.755, 0.28, 0.18, 0.04, 0.0, -0.055),  # Lower bowl curve
    (0.745, 0.10, 0.10, 0.04, 0.0, -0.055),  # Central drain well
]
basin_obj = create_lofted_shape("Basin", basin_rings, marble_mat, close_bottom=False, close_top=True)

# 3. FAUCET SPOUT ASSEMBLY
def create_faucet_spout_obj():
    mesh = bpy.data.meshes.new("FaucetSpout_mesh")
    obj = bpy.data.objects.new("FaucetSpout", mesh)
    bpy.context.collection.objects.link(obj)

    bm = bmesh.new()

    # Mounting Base
    add_cylinder_to_bm(bm, (0.0, 0.135, 0.88), 0.032, 0.024, 0.022, num_sides=16)

    # Gooseneck Tube
    faucet_path = [
        Vector((0.0, 0.135, 0.902)),
        Vector((0.0, 0.135, 0.980)),
        Vector((0.0, 0.133, 1.050)),
        Vector((0.0, 0.110, 1.110)),
        Vector((0.0, 0.060, 1.145)),
        Vector((0.0, 0.000, 1.150)),
        Vector((0.0, -0.045, 1.110)),
        Vector((0.0, -0.060, 1.055)),
    ]
    add_tube_to_bm(bm, faucet_path, radii=0.0125, num_sides=16)

    # Aerator Nozzle
    add_cylinder_to_bm(bm, (0.0, -0.060, 1.035), 0.014, 0.015, 0.02, num_sides=16)

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    for f in bm.faces:
        f.smooth = True

    bm.to_mesh(mesh)
    bm.free()

    obj.data.materials.append(chrome_mat)
    mod = obj.modifiers.new(name="Subdivision", type='SUBSURF')
    mod.levels = 2
    mod.render_levels = 2
    return obj

faucet_spout_obj = create_faucet_spout_obj()

# 4. CHROME HOT & COLD HANDLES
def create_cross_handle_obj(name, x_pos, y_pos, z_pos):
    mesh = bpy.data.meshes.new(f"{name}_mesh")
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)

    bm = bmesh.new()

    # Escutcheon
    add_cylinder_to_bm(bm, (x_pos, y_pos, z_pos), 0.028, 0.017, 0.03, num_sides=16)

    # Stem
    add_cylinder_to_bm(bm, (x_pos, y_pos, z_pos + 0.03), 0.009, 0.009, 0.025, num_sides=16)

    # Center Hub
    hub_center = Vector((x_pos, y_pos, z_pos + 0.055))
    add_cylinder_to_bm(bm, (x_pos, y_pos, z_pos + 0.052), 0.014, 0.014, 0.012, num_sides=16)

    # 4 Cross Arms with Tapered Rounded Tips
    arm_dirs = [Vector((1, 0, 0)), Vector((-1, 0, 0)), Vector((0, 1, 0)), Vector((0, -1, 0))]
    arm_length = 0.032

    for d in arm_dirs:
        p1 = hub_center
        p2 = hub_center + d * (arm_length * 0.85)
        p3 = hub_center + d * arm_length
        add_tube_to_bm(bm, [p1, p2, p3], radii=[0.007, 0.0065, 0.005], num_sides=16)

    # Top Center Button
    add_cylinder_to_bm(bm, (x_pos, y_pos, z_pos + 0.062), 0.011, 0.009, 0.008, num_sides=16)

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    for f in bm.faces:
        f.smooth = True

    bm.to_mesh(mesh)
    bm.free()

    obj.data.materials.append(chrome_mat)
    mod = obj.modifiers.new(name="Subdivision", type='SUBSURF')
    mod.levels = 2
    mod.render_levels = 2
    return obj

cold_handle = create_cross_handle_obj("ColdHandle", x_pos=-0.165, y_pos=0.135, z_pos=0.88)
hot_handle  = create_cross_handle_obj("HotHandle",  x_pos=0.165,  y_pos=0.135, z_pos=0.88)

# 5. DRAIN HARDWARE & OVERFLOW
def create_drain_hardware_obj():
    mesh = bpy.data.meshes.new("DrainHardware_mesh")
    obj = bpy.data.objects.new("DrainHardware", mesh)
    bpy.context.collection.objects.link(obj)

    bm = bmesh.new()

    # Drain Flange
    add_cylinder_to_bm(bm, (0.0, -0.055, 0.745), 0.038, 0.038, 0.004, num_sides=16)

    # Drain Stopper
    add_cylinder_to_bm(bm, (0.0, -0.055, 0.748), 0.024, 0.024, 0.003, num_sides=16)

    # Overflow Accent Ring
    overflow_center = Vector((0.0, -0.198, 0.82))
    b_verts, t_verts = add_cylinder_to_bm(bm, (0, 0, 0), 0.012, 0.010, 0.004, num_sides=16)

    rot_matrix = Matrix.Rotation(math.radians(75), 4, 'X')
    trans_matrix = Matrix.Translation(overflow_center)
    transform = trans_matrix @ rot_matrix

    for v in b_verts + t_verts:
        v.co = transform @ v.co

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    for f in bm.faces:
        f.smooth = True

    bm.to_mesh(mesh)
    bm.free()

    obj.data.materials.append(chrome_mat)
    mod = obj.modifiers.new(name="Subdivision", type='SUBSURF')
    mod.levels = 2
    mod.render_levels = 2
    return obj

drain_obj = create_drain_hardware_obj()