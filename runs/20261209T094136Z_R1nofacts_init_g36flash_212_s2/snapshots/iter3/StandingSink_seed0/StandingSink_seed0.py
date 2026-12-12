import bpy
import bmesh
import math
import mathutils
from mathutils import Vector

# Clear existing objects, meshes, materials, and curves from scene robustly
for obj in list(bpy.data.objects):
    bpy.data.objects.remove(obj, do_unlink=True)
for mesh in list(bpy.data.meshes):
    bpy.data.meshes.remove(mesh, do_unlink=True)
for mat in list(bpy.data.materials):
    bpy.data.materials.remove(mat, do_unlink=True)
for curve in list(bpy.data.curves):
    bpy.data.curves.remove(curve, do_unlink=True)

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
# MESH GENERATION HELPERS
# ==============================================================================

def generate_rounded_rect_verts(z, width, depth, radius, center_x=0.0, center_y=0.0, num_corner_pts=6):
    """Generates a closed loop of 3D vertices for a rounded rectangle with smooth continuous arc angles."""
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
            t = i / float(num_corner_pts - 1)
            angle = a_start + t * (a_end - a_start)
            x = cx + radius * math.cos(angle)
            y = cy + radius * math.sin(angle)
            verts.append(Vector((x, y, z)))
    return verts

def cap_ring(bm, ring_verts, reverse=False, inset_ratio=0.75):
    """Caps a vertex ring cleanly with an inset quad ring and a central vertex fan."""
    if not ring_verts:
        return
    n = len(ring_verts)
    center = Vector((0.0, 0.0, 0.0))
    for v in ring_verts:
        center += v.co
    center /= float(n)

    inner_verts = []
    for v in ring_verts:
        pos = center + (v.co - center) * inset_ratio
        inner_verts.append(bm.verts.new(pos))

    vc = bm.verts.new(center)

    for j in range(n):
        next_j = (j + 1) % n
        if reverse:
            bm.faces.new([ring_verts[j], ring_verts[next_j], inner_verts[next_j], inner_verts[j]])
            bm.faces.new([inner_verts[j], inner_verts[next_j], vc])
        else:
            bm.faces.new([ring_verts[j], inner_verts[j], inner_verts[next_j], ring_verts[next_j]])
            bm.faces.new([inner_verts[j], vc, inner_verts[next_j]])

def create_lofted_shape(name, ring_defs, material, close_bottom=True, close_top=True, subsurf_level=2):
    """Lofts a sequence of 2D rounded rectangle rings into a 3D mesh."""
    mesh = bpy.data.meshes.new(name + "_mesh")
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)

    bm = bmesh.new()
    ring_bm_verts = []

    for ring in ring_defs:
        z, w, d, r, cx, cy = ring
        coords = generate_rounded_rect_verts(z, w, d, r, cx, cy)
        bm_verts = [bm.verts.new(c) for c in coords]
        ring_bm_verts.append(bm_verts)

    # Bridge adjacent rings
    for i in range(len(ring_bm_verts) - 1):
        r1 = ring_bm_verts[i]
        r2 = ring_bm_verts[i+1]
        n = len(r1)
        for j in range(n):
            next_j = (j + 1) % n
            bm.faces.new([r1[j], r1[next_j], r2[next_j], r2[j]])

    # Close top/bottom with clean topology
    if close_bottom and len(ring_bm_verts) > 0:
        cap_ring(bm, ring_bm_verts[0], reverse=True, inset_ratio=0.75)

    if close_top and len(ring_bm_verts) > 0:
        cap_ring(bm, ring_bm_verts[-1], reverse=False, inset_ratio=0.75)

    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=0.0001)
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

def create_tube_from_points(name, points, radius, num_sides=16, material=None):
    """Sweeps a circular cross-section along path points using parallel transport frame."""
    mesh = bpy.data.meshes.new(name + "_mesh")
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)

    bm = bmesh.new()
    n_pts = len(points)
    tangents = []
    for i in range(n_pts):
        if i == 0:
            t = (points[1] - points[0]).normalized()
        elif i == n_pts - 1:
            t = (points[-1] - points[-2]).normalized()
        else:
            t = (points[i+1] - points[i-1]).normalized()
        tangents.append(t)

    # Initial frame orientation
    t0 = tangents[0]
    ref = Vector((1, 0, 0)) if abs(t0.x) < 0.9 else Vector((0, 1, 0))
    normal = t0.cross(ref).normalized()
    binormal = t0.cross(normal).normalized()

    normals = [normal]
    binormals = [binormal]

    # Smooth parallel frame transport along path
    for i in range(1, n_pts):
        prev_t = tangents[i-1]
        curr_t = tangents[i]
        axis = prev_t.cross(curr_t)
        if axis.length > 1e-6:
            axis.normalize()
            angle = math.acos(max(-1.0, min(1.0, prev_t.dot(curr_t))))
            q = mathutils.Quaternion(axis, angle)
            normal = (q @ normals[-1]).normalized()
        else:
            normal = normals[-1]
        binormal = curr_t.cross(normal).normalized()
        normals.append(normal)
        binormals.append(binormal)

    rings = []
    for i in range(n_pts):
        pt = points[i]
        norm = normals[i]
        binorm = binormals[i]
        ring_verts = []
        for s in range(num_sides):
            angle = 2.0 * math.pi * s / num_sides
            offset = (norm * math.cos(angle) + binorm * math.sin(angle)) * radius
            v = bm.verts.new(pt + offset)
            ring_verts.append(v)
        rings.append(ring_verts)

    for i in range(len(rings) - 1):
        r1 = rings[i]
        r2 = rings[i+1]
        for j in range(num_sides):
            next_j = (j + 1) % num_sides
            bm.faces.new([r1[j], r1[next_j], r2[next_j], r2[j]])

    bm.faces.new(reversed(rings[0]))
    bm.faces.new(rings[-1])

    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=0.0001)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    for f in bm.faces:
        f.smooth = True

    bm.to_mesh(mesh)
    bm.free()

    if material:
        obj.data.materials.append(material)

    return obj

def create_tapered_cylinder(name, pos, r_bottom, r_top, height, num_sides=24, material=None):
    """Creates a smooth tapered cylinder/disc."""
    mesh = bpy.data.meshes.new(name + "_mesh")
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)

    bm = bmesh.new()
    b_verts, t_verts = [], []
    x0, y0, z0 = pos

    for i in range(num_sides):
        angle = 2.0 * math.pi * i / num_sides
        ca, sa = math.cos(angle), math.sin(angle)
        vb = bm.verts.new(Vector((x0 + r_bottom * ca, y0 + r_bottom * sa, z0)))
        vt = bm.verts.new(Vector((x0 + r_top * ca, y0 + r_top * sa, z0 + height)))
        b_verts.append(vb)
        t_verts.append(vt)

    for i in range(num_sides):
        next_i = (i + 1) % num_sides
        bm.faces.new([b_verts[i], b_verts[next_i], t_verts[next_i], t_verts[i]])

    bm.faces.new(reversed(b_verts))
    bm.faces.new(t_verts)

    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=0.0001)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    for f in bm.faces:
        f.smooth = True

    bm.to_mesh(mesh)
    bm.free()

    if material:
        obj.data.materials.append(material)

    return obj

# ==============================================================================
# MODEL CONSTRUCTION
# ==============================================================================

# 1. PEDESTAL COLUMN (Tapered & Flared Base/Capital)
pedestal_rings = [
    # (z_height, width, depth, corner_radius, center_x, center_y)
    (0.00, 0.40, 0.40, 0.08, 0.0, 0.0),   # Ground base bottom rim
    (0.01, 0.40, 0.40, 0.08, 0.0, 0.0),   # Ground base support step
    (0.04, 0.38, 0.38, 0.07, 0.0, 0.0),   # Base thickness step
    (0.09, 0.32, 0.32, 0.06, 0.0, 0.0),   # Lower taper
    (0.18, 0.22, 0.22, 0.045, 0.0, 0.0),  # Lower stem
    (0.38, 0.17, 0.17, 0.035, 0.0, 0.0),  # Slender waist
    (0.58, 0.21, 0.21, 0.045, 0.0, 0.0),  # Upper stem transition
    (0.68, 0.30, 0.27, 0.06, 0.0, 0.0),   # Flaring capital neck
    (0.74, 0.36, 0.31, 0.07, 0.0, 0.0),   # Top support capital
]
pedestal_obj = create_lofted_shape("Pedestal", pedestal_rings, marble_mat, close_bottom=True, close_top=True)

# 2. SINK BASIN (Flared Square Outer Hull + Deck Surface + Inner Curved Bowl Cavity)
basin_rings = [
    # --- Outer Hull ---
    (0.74, 0.36, 0.31, 0.07, 0.0, 0.0),      # Bottom mating edge
    (0.76, 0.58, 0.48, 0.08, 0.0, 0.0),      # Flaring outer underside
    (0.88, 0.65, 0.54, 0.09, 0.0, 0.0),      # Outer top rim edge
    
    # --- Deck Surface & Inner Bowl ---
    (0.88, 0.55, 0.34, 0.07, 0.0, -0.055),   # Inner top rim edge
    (0.84, 0.52, 0.31, 0.06, 0.0, -0.055),   # Upper bowl wall
    (0.79, 0.44, 0.25, 0.05, 0.0, -0.055),   # Mid bowl wall curve
    (0.755, 0.28, 0.18, 0.04, 0.0, -0.055),  # Lower bowl floor transition
    (0.745, 0.10, 0.10, 0.04, 0.0, -0.055),  # Central drain well bottom
]
basin_obj = create_lofted_shape("Basin", basin_rings, marble_mat, close_bottom=True, close_top=True)

# 3. CHROME GOOSENECK FAUCET
faucet_base_pos = (0.0, 0.135, 0.88)
faucet_base = create_tapered_cylinder("FaucetBase", faucet_base_pos, 0.032, 0.024, 0.022, material=chrome_mat)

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
gooseneck_tube = create_tube_from_points("GooseneckSpout", faucet_path, radius=0.0125, num_sides=20, material=chrome_mat)
aerator = create_tapered_cylinder("AeratorNozzle", (0.0, -0.060, 1.035), 0.014, 0.015, 0.02, material=chrome_mat)

# 4. CHROME HOT & COLD CROSS HANDLES
def create_cross_handle(name, x_pos, y_pos, z_pos):
    escutcheon = create_tapered_cylinder(f"{name}_Escutcheon", (x_pos, y_pos, z_pos), 0.028, 0.017, 0.03, material=chrome_mat)
    stem = create_tapered_cylinder(f"{name}_Stem", (x_pos, y_pos, z_pos + 0.03), 0.009, 0.009, 0.025, material=chrome_mat)
    
    hub_center = Vector((x_pos, y_pos, z_pos + 0.055))
    arm_dirs = [Vector((1, 0, 0)), Vector((-1, 0, 0)), Vector((0, 1, 0)), Vector((0, -1, 0))]
    arm_length = 0.032
    arm_r = 0.006
    
    for idx, d in enumerate(arm_dirs):
        p1 = hub_center
        p2 = hub_center + d * arm_length
        arm = create_tube_from_points(f"{name}_Arm_{idx}", [p1, p2], radius=arm_r, num_sides=12, material=chrome_mat)
        
        cap_mesh = bpy.data.meshes.new(f"{name}_Cap_{idx}_mesh")
        cap_obj = bpy.data.objects.new(f"{name}_Cap_{idx}", cap_mesh)
        bpy.context.collection.objects.link(cap_obj)
        bm = bmesh.new()
        bmesh.ops.create_uvsphere(bm, u_segments=12, v_segments=12, radius=arm_r * 1.1)
        for v in bm.verts:
            v.co += p2
        for f in bm.faces:
            f.smooth = True
        bm.to_mesh(cap_mesh)
        bm.free()
        cap_obj.data.materials.append(chrome_mat)
        
    hub_button = create_tapered_cylinder(f"{name}_Button", hub_center, 0.012, 0.010, 0.012, material=chrome_mat)

create_cross_handle("ColdHandle", x_pos=-0.165, y_pos=0.135, z_pos=0.88)
create_cross_handle("HotHandle",  x_pos=0.165,  y_pos=0.135, z_pos=0.88)

# 5. DRAIN HARDWARE & OVERFLOW ACCENT
drain_center = (0.0, -0.055, 0.745)
drain_ring = create_tapered_cylinder("DrainFlange", drain_center, 0.038, 0.038, 0.004, material=chrome_mat)
drain_stopper = create_tapered_cylinder("DrainStopper", (0.0, -0.055, 0.748), 0.024, 0.024, 0.003, material=chrome_mat)

overflow_ring = create_tapered_cylinder("OverflowRing", (0.0, -0.198, 0.82), 0.012, 0.010, 0.004, material=chrome_mat)
overflow_ring.rotation_euler = (math.radians(75), 0, 0)

# ==============================================================================
# POST-PROCESSING CLEANUP (Removes stray isolated vertices or tiny islands)
# ==============================================================================

def cleanup_isolated_geometry(obj):
    if obj.type != 'MESH':
        return
    bm = bmesh.new()
    bm.from_mesh(obj.data)

    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=0.0001)

    loose_v = [v for v in bm.verts if not v.link_faces]
    if loose_v:
        bmesh.ops.delete(bm, geom=loose_v, action='VERTS')

    loose_e = [e for e in bm.edges if not e.link_faces]
    if loose_e:
        bmesh.ops.delete(bm, geom=loose_e, action='EDGES')

    visited = set()
    islands = []
    for v in bm.verts:
        if v not in visited:
            island_verts = set()
            queue = [v]
            visited.add(v)
            while queue:
                curr = queue.pop()
                island_verts.add(curr)
                for edge in curr.link_edges:
                    other = edge.other_vert(curr)
                    if other not in visited:
                        visited.add(other)
                        queue.append(other)
            islands.append(island_verts)

    if len(islands) > 1:
        max_size = max(len(isl) for isl in islands)
        for island in islands:
            if len(island) < max(4, max_size * 0.05):
                bmesh.ops.delete(bm, geom=list(island), action='VERTS')

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(obj.data)
    bm.free()

for obj in list(bpy.data.objects):
    if obj.type == 'MESH':
        cleanup_isolated_geometry(obj)
        # Purge any object that ended up with 0 faces
        if len(obj.data.polygons) == 0:
            bpy.data.objects.remove(obj, do_unlink=True)