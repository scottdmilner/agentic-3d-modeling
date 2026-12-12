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
    """Generates a closed loop of 3D vertices for a rounded rectangle without gaps."""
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

def add_inset_cap(bm, ring_bm_verts, center_x, center_y, z_val, reverse=False):
    """Caps a ring of bmesh vertices using an inset quad ring + center fan to prevent subsurf artifacts."""
    c_pos = Vector((center_x, center_y, z_val))
    inset_verts = []
    for v in ring_bm_verts:
        in_co = c_pos + (v.co - c_pos) * 0.6
        inset_verts.append(bm.verts.new(in_co))
    
    n = len(ring_bm_verts)
    for j in range(n):
        next_j = (j + 1) % n
        if reverse:
            bm.faces.new([ring_bm_verts[j], ring_bm_verts[next_j], inset_verts[next_j], inset_verts[j]])
        else:
            bm.faces.new([ring_bm_verts[j], inset_verts[j], inset_verts[next_j], ring_bm_verts[next_j]])
            
    c_vert = bm.verts.new(c_pos)
    for j in range(n):
        next_j = (j + 1) % n
        if reverse:
            bm.faces.new([c_vert, inset_verts[j], inset_verts[next_j]])
        else:
            bm.faces.new([c_vert, inset_verts[next_j], inset_verts[j]])

def create_lofted_shape(name, ring_defs, material, close_bottom=True, close_top=True, subsurf_level=2):
    """Lofts a sequence of 2D rounded rectangle rings into a smooth 3D mesh."""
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
        r0_def = ring_defs[0]
        add_inset_cap(bm, ring_bm_verts[0], r0_def[4], r0_def[5], r0_def[0], reverse=True)

    if close_top and len(ring_bm_verts) > 0:
        r_top_def = ring_defs[-1]
        add_inset_cap(bm, ring_bm_verts[-1], r_top_def[4], r_top_def[5], r_top_def[0], reverse=False)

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

    c1 = bm.verts.new(points[0])
    c2 = bm.verts.new(points[-1])
    for j in range(num_sides):
        next_j = (j + 1) % num_sides
        bm.faces.new([c1, rings[0][next_j], rings[0][j]])
        bm.faces.new([c2, rings[-1][j], rings[-1][next_j]])

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    for f in bm.faces:
        f.smooth = True

    bm.to_mesh(mesh)
    bm.free()

    if material:
        obj.data.materials.append(material)

    return obj

def create_tapered_cylinder(name, pos, r_bottom, r_top, height, num_sides=24, material=None):
    """Creates a smooth tapered cylinder/disc with center fan caps."""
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

    cb = bm.verts.new(Vector((x0, y0, z0)))
    ct = bm.verts.new(Vector((x0, y0, z0 + height)))
    for i in range(num_sides):
        next_i = (i + 1) % num_sides
        bm.faces.new([cb, b_verts[next_i], b_verts[i]])
        bm.faces.new([ct, t_verts[i], t_verts[next_i]])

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

# 1. PEDESTAL COLUMN (Tapered & Flared Base/Capital with support loops to maintain flat ground base)
pedestal_rings = [
    # (z_height, width, depth, corner_radius, center_x, center_y)
    (0.000, 0.38, 0.38, 0.07, 0.0, 0.0),   # Ground base plate (bottom)
    (0.005, 0.38, 0.38, 0.07, 0.0, 0.0),   # Bottom edge support loop for stable flat contact
    (0.035, 0.38, 0.38, 0.07, 0.0, 0.0),   # Base step support loop
    (0.040, 0.38, 0.38, 0.07, 0.0, 0.0),   # Base thickness step top edge
    (0.090, 0.32, 0.32, 0.06, 0.0, 0.0),   # Lower taper
    (0.180, 0.22, 0.22, 0.045, 0.0, 0.0),  # Lower stem
    (0.380, 0.17, 0.17, 0.035, 0.0, 0.0),  # Slender waist
    (0.580, 0.21, 0.21, 0.045, 0.0, 0.0),  # Upper stem transition
    (0.680, 0.30, 0.27, 0.06, 0.0, 0.0),   # Flaring capital neck
    (0.735, 0.36, 0.31, 0.07, 0.0, 0.0),   # Top support capital inner edge
    (0.740, 0.36, 0.31, 0.07, 0.0, 0.0),   # Top support capital
]
pedestal_obj = create_lofted_shape("Pedestal", pedestal_rings, marble_mat, close_bottom=True, close_top=True)

# 2. SINK BASIN (Flared Square Outer Hull + Deck + Inner Curved Bowl Cavity)
basin_rings = [
    # --- Outer Hull ---
    (0.740, 0.36, 0.31, 0.07, 0.0, 0.0),      # Bottom mating edge
    (0.760, 0.58, 0.48, 0.08, 0.0, 0.0),      # Flaring outer underside
    (0.880, 0.65, 0.54, 0.09, 0.0, 0.0),      # Outer top rim edge
    
    # --- Deck Surface & Inner Bowl (Shifting inner bowl forward for back deck space) ---
    (0.880, 0.55, 0.34, 0.07, 0.0, -0.055),   # Inner top rim edge
    (0.840, 0.52, 0.31, 0.06, 0.0, -0.055),   # Upper bowl wall
    (0.790, 0.44, 0.25, 0.05, 0.0, -0.055),   # Mid bowl wall curve
    (0.755, 0.28, 0.18, 0.04, 0.0, -0.055),  # Lower bowl floor transition
    (0.745, 0.10, 0.10, 0.04, 0.0, -0.055),  # Central drain well bottom
]
basin_obj = create_lofted_shape("Basin", basin_rings, marble_mat, close_bottom=False, close_top=True)

# 3. CHROME GOOSENECK FAUCET
# Mounting Base Flange
faucet_base_pos = (0.0, 0.135, 0.88)
faucet_base = create_tapered_cylinder("FaucetBase", faucet_base_pos, 0.032, 0.024, 0.022, material=chrome_mat)

# Spout Tube Arc Points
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

# Aerator Tip Nozzle
aerator = create_tapered_cylinder("AeratorNozzle", (0.0, -0.060, 1.035), 0.014, 0.015, 0.02, material=chrome_mat)

# 4. CHROME HOT & COLD CROSS HANDLES (Unified single-object construction)
def create_cross_handle(name, x_pos, y_pos, z_pos):
    mesh = bpy.data.meshes.new(f"{name}_mesh")
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)

    bm = bmesh.new()

    # Base Escutcheon disc
    b_verts, t_verts = [], []
    num_s = 20
    for i in range(num_s):
        a = 2.0 * math.pi * i / num_s
        ca, sa = math.cos(a), math.sin(a)
        b_verts.append(bm.verts.new(Vector((x_pos + 0.028 * ca, y_pos + 0.028 * sa, z_pos))))
        t_verts.append(bm.verts.new(Vector((x_pos + 0.017 * ca, y_pos + 0.017 * sa, z_pos + 0.03))))
    for i in range(num_s):
        ni = (i + 1) % num_s
        bm.faces.new([b_verts[i], b_verts[ni], t_verts[ni], t_verts[i]])

    # Stem cylinder
    s_bverts, s_tverts = [], []
    for i in range(num_s):
        a = 2.0 * math.pi * i / num_s
        ca, sa = math.cos(a), math.sin(a)
        s_bverts.append(bm.verts.new(Vector((x_pos + 0.009 * ca, y_pos + 0.009 * sa, z_pos + 0.03))))
        s_tverts.append(bm.verts.new(Vector((x_pos + 0.009 * ca, y_pos + 0.009 * sa, z_pos + 0.055))))
    for i in range(num_s):
        ni = (i + 1) % num_s
        bm.faces.new([s_bverts[i], s_bverts[ni], s_tverts[ni], s_tverts[i]])

    # Hub & 4 Cross Arms
    hub_center = Vector((x_pos, y_pos, z_pos + 0.055))
    arm_dirs = [Vector((1, 0, 0)), Vector((-1, 0, 0)), Vector((0, 1, 0)), Vector((0, -1, 0))]
    arm_len = 0.032
    arm_r = 0.006

    for d in arm_dirs:
        p1 = hub_center
        p2 = hub_center + d * arm_len

        up = Vector((0, 0, 1))
        if abs(d.dot(up)) > 0.99:
            up = Vector((0, 1, 0))
        norm = d.cross(up).normalized()
        binorm = d.cross(norm).normalized()

        r1_v, r2_v = [], []
        num_arm_s = 12
        for s in range(num_arm_s):
            ang = 2.0 * math.pi * s / num_arm_s
            off = (norm * math.cos(ang) + binorm * math.sin(ang)) * arm_r
            r1_v.append(bm.verts.new(p1 + off))
            r2_v.append(bm.verts.new(p2 + off))

        for s in range(num_arm_s):
            ns = (s + 1) % num_arm_s
            bm.faces.new([r1_v[s], r1_v[ns], r2_v[ns], r2_v[s]])

        # Rounded tip sphere cap directly in bmesh
        sph_res = bmesh.ops.create_uvsphere(bm, u_segments=10, v_segments=10, radius=arm_r * 1.1)
        for v in sph_res['verts']:
            v.co += p2

    # Top Center Cap Button
    btn_bverts, btn_tverts = [], []
    for i in range(num_s):
        a = 2.0 * math.pi * i / num_s
        ca, sa = math.cos(a), math.sin(a)
        btn_bverts.append(bm.verts.new(Vector((x_pos + 0.012 * ca, y_pos + 0.012 * sa, z_pos + 0.055))))
        btn_tverts.append(bm.verts.new(Vector((x_pos + 0.010 * ca, y_pos + 0.010 * sa, z_pos + 0.067))))
    for i in range(num_s):
        ni = (i + 1) % num_s
        bm.faces.new([btn_bverts[i], btn_bverts[ni], btn_tverts[ni], btn_tverts[i]])

    c_btn = bm.verts.new(Vector((x_pos, y_pos, z_pos + 0.067)))
    for i in range(num_s):
        ni = (i + 1) % num_s
        bm.faces.new([c_btn, btn_tverts[i], btn_tverts[ni]])

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    for f in bm.faces:
        f.smooth = True

    bm.to_mesh(mesh)
    bm.free()

    obj.data.materials.append(chrome_mat)
    return obj

create_cross_handle("ColdHandle", x_pos=-0.165, y_pos=0.135, z_pos=0.88)
create_cross_handle("HotHandle",  x_pos=0.165,  y_pos=0.135, z_pos=0.88)

# 5. DRAIN HARDWARE & OVERFLOW ACCENT
drain_center = (0.0, -0.055, 0.745)
drain_ring = create_tapered_cylinder("DrainFlange", drain_center, 0.038, 0.038, 0.004, material=chrome_mat)
drain_stopper = create_tapered_cylinder("DrainStopper", (0.0, -0.055, 0.748), 0.024, 0.024, 0.003, material=chrome_mat)

# Overflow Hole Bevel Plate (on front bowl interior wall)
overflow_ring = create_tapered_cylinder("OverflowRing", (0.0, -0.198, 0.82), 0.012, 0.010, 0.004, material=chrome_mat)
overflow_ring.rotation_euler = (math.radians(75), 0, 0)
