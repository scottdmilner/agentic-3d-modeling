import bpy
import bmesh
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
    
    # Surface finish properties (Glossy / Polish)
    bsdf.inputs['Roughness'].default_value = 0.08
    
    # Blender version compatibility for clearcoat/coat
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

def generate_rounded_rect_verts(z, width, depth, radius, center_x=0.0, center_y=0.0, num_corner_pts=8):
    """Generates a closed loop of 3D vertices for a rounded rectangle."""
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

    if close_bottom and len(ring_bm_verts) > 0:
        bm.faces.new(ring_bm_verts[0])

    if close_top and len(ring_bm_verts) > 0:
        bm.faces.new(reversed(ring_bm_verts[-1]))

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
    """Sweeps a circular cross-section along a list of 3D path points."""
    mesh = bpy.data.meshes.new(name + "_mesh")
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)

    bm = bmesh.new()
    rings = []

    for i, pt in enumerate(points):
        if i == 0:
            tangent = (points[1] - points[0]).normalized()
        elif i == len(points) - 1:
            tangent = (points[-1] - points[-2]).normalized()
        else:
            tangent = (points[i+1] - points[i-1]).normalized()

        up = Vector((0, 0, 1))
        if abs(tangent.dot(up)) > 0.99:
            up = Vector((0, 1, 0))
        normal = tangent.cross(up).normalized()
        binormal = tangent.cross(normal).normalized()

        ring_verts = []
        for s in range(num_sides):
            angle = 2.0 * math.pi * s / num_sides
            offset = (normal * math.cos(angle) + binormal * math.sin(angle)) * radius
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

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    for f in bm.faces:
        f.smooth = True

    bm.to_mesh(mesh)
    bm.free()

    if material:
        obj.data.materials.append(material)

    return obj

def create_tapered_cylinder(name, pos, r_bottom, r_top, height, num_sides=24, material=None):
    """Creates a smooth tapered cylinder/disc with origin centered at local (0,0,0)."""
    mesh = bpy.data.meshes.new(name + "_mesh")
    obj = bpy.data.objects.new(name, mesh)
    obj.location = Vector(pos)
    bpy.context.collection.objects.link(obj)

    bm = bmesh.new()
    b_verts, t_verts = [], []

    for i in range(num_sides):
        angle = 2.0 * math.pi * i / num_sides
        ca, sa = math.cos(angle), math.sin(angle)
        vb = bm.verts.new(Vector((r_bottom * ca, r_bottom * sa, 0.0)))
        vt = bm.verts.new(Vector((r_top * ca, r_top * sa, height)))
        b_verts.append(vb)
        t_verts.append(vt)

    for i in range(num_sides):
        next_i = (i + 1) % num_sides
        bm.faces.new([b_verts[i], b_verts[next_i], t_verts[next_i], t_verts[i]])

    bm.faces.new(reversed(b_verts))
    bm.faces.new(t_verts)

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
    (0.00, 0.42, 0.42, 0.08, 0.0, 0.0),   # Ground base plate
    (0.05, 0.42, 0.42, 0.08, 0.0, 0.0),   # Base thickness step
    (0.10, 0.34, 0.34, 0.06, 0.0, 0.0),   # Lower taper
    (0.20, 0.24, 0.24, 0.05, 0.0, 0.0),   # Lower stem
    (0.40, 0.19, 0.19, 0.04, 0.0, 0.0),   # Slender waist
    (0.58, 0.24, 0.24, 0.05, 0.0, 0.0),   # Upper stem transition
    (0.66, 0.32, 0.28, 0.06, 0.0, 0.0),   # Flaring capital neck
    (0.70, 0.38, 0.32, 0.07, 0.0, 0.0),   # Top support capital
]
pedestal_obj = create_lofted_shape("Pedestal", pedestal_rings, marble_mat, close_bottom=True, close_top=True)

# 2. SINK BASIN (Deeper & Well-Proportioned Flared Square Outer Hull + Deck + Inner Curved Bowl)
basin_rings = [
    # --- Outer Hull ---
    (0.70, 0.38, 0.32, 0.07, 0.0, 0.0),      # Bottom mating edge with pedestal capital
    (0.72, 0.48, 0.40, 0.08, 0.0, 0.0),      # Lower flared underside
    (0.80, 0.60, 0.50, 0.09, 0.0, 0.0),      # Mid flared outer wall
    (0.94, 0.68, 0.56, 0.10, 0.0, 0.0),      # Outer top rim edge
    
    # --- Deck Surface & Inner Bowl ---
    (0.94, 0.58, 0.36, 0.08, 0.0, -0.055),   # Inner top rim edge (recessed rear deck)
    (0.88, 0.55, 0.33, 0.07, 0.0, -0.055),   # Upper bowl wall
    (0.80, 0.48, 0.28, 0.06, 0.0, -0.055),   # Mid bowl wall curve
    (0.74, 0.32, 0.20, 0.05, 0.0, -0.055),   # Lower bowl floor transition
    (0.71, 0.12, 0.12, 0.04, 0.0, -0.055),   # Central drain well bottom
]
basin_obj = create_lofted_shape("Basin", basin_rings, marble_mat, close_bottom=False, close_top=True)

# 3. CHROME GOOSENECK FAUCET
# Mounting Base Flange
faucet_base_pos = (0.0, 0.15, 0.94)
faucet_base = create_tapered_cylinder("FaucetBase", faucet_base_pos, 0.032, 0.024, 0.022, material=chrome_mat)

# Spout Tube Arc Points
faucet_path = [
    Vector((0.0, 0.15, 0.962)),
    Vector((0.0, 0.15, 1.040)),
    Vector((0.0, 0.148, 1.110)),
    Vector((0.0, 0.125, 1.170)),
    Vector((0.0, 0.075, 1.205)),
    Vector((0.0, 0.015, 1.210)),
    Vector((0.0, -0.030, 1.170)),
    Vector((0.0, -0.045, 1.115)),
]
gooseneck_tube = create_tube_from_points("GooseneckSpout", faucet_path, radius=0.0125, num_sides=20, material=chrome_mat)

# Aerator Tip Nozzle
aerator = create_tapered_cylinder("AeratorNozzle", (0.0, -0.045, 1.095), 0.014, 0.015, 0.02, material=chrome_mat)

# 4. CHROME HOT & COLD CROSS HANDLES
def create_cross_handle(name, x_pos, y_pos, z_pos):
    # Base Escutcheon
    escutcheon = create_tapered_cylinder(f"{name}_Escutcheon", (x_pos, y_pos, z_pos), 0.028, 0.017, 0.03, material=chrome_mat)
    
    # Stem
    stem = create_tapered_cylinder(f"{name}_Stem", (x_pos, y_pos, z_pos + 0.03), 0.009, 0.009, 0.025, material=chrome_mat)
    
    # Hub Center
    hub_center = Vector((x_pos, y_pos, z_pos + 0.055))
    
    # 4 Cross Prongs
    arm_dirs = [Vector((1, 0, 0)), Vector((-1, 0, 0)), Vector((0, 1, 0)), Vector((0, -1, 0))]
    arm_length = 0.032
    arm_r = 0.006
    
    for idx, d in enumerate(arm_dirs):
        p1 = hub_center
        p2 = hub_center + d * arm_length
        arm = create_tube_from_points(f"{name}_Arm_{idx}", [p1, p2], radius=arm_r, num_sides=12, material=chrome_mat)
        
        # Rounded Arm Tip Cap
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
        
    # Center Cap Button
    hub_button = create_tapered_cylinder(f"{name}_Button", (hub_center.x, hub_center.y, hub_center.z), 0.012, 0.010, 0.012, material=chrome_mat)

create_cross_handle("ColdHandle", x_pos=-0.17, y_pos=0.15, z_pos=0.94)
create_cross_handle("HotHandle",  x_pos=0.17,  y_pos=0.15, z_pos=0.94)

# 5. DRAIN HARDWARE & OVERFLOW ACCENT
drain_center = (0.0, -0.055, 0.71)
drain_ring = create_tapered_cylinder("DrainFlange", drain_center, 0.038, 0.038, 0.004, material=chrome_mat)
drain_stopper = create_tapered_cylinder("DrainStopper", (0.0, -0.055, 0.713), 0.024, 0.024, 0.003, material=chrome_mat)

# Overflow Hole Bevel Plate (mounted directly on interior front wall of the basin)
overflow_ring = create_tapered_cylinder("OverflowRing", (0.0, -0.185, 0.85), 0.012, 0.010, 0.005, material=chrome_mat)
overflow_ring.rotation_euler = (math.radians(75), 0, 0)
