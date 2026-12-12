import bpy
import bmesh
import math
from mathutils import Vector

# Clear existing objects and materials from scene
if bpy.context.object and bpy.context.object.mode != 'OBJECT':
    bpy.ops.object.mode_set(mode='OBJECT')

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
    if 'Scale' in mapping.inputs:
        mapping.inputs['Scale'].default_value = (3.0, 3.0, 3.0)
    
    noise = nodes.new(type='ShaderNodeTexNoise')
    if 'Scale' in noise.inputs:
        noise.inputs['Scale'].default_value = 4.0
    if 'Detail' in noise.inputs:
        noise.inputs['Detail'].default_value = 5.0
    if 'Roughness' in noise.inputs:
        noise.inputs['Roughness'].default_value = 0.6
    if 'Distortion' in noise.inputs:
        noise.inputs['Distortion'].default_value = 2.2
    
    color_ramp = nodes.new(type='ShaderNodeValToRGB')
    color_ramp.color_ramp.elements[0].position = 0.42
    color_ramp.color_ramp.elements[0].color = (0.008, 0.045, 0.02, 1.0)  # Dark Forest Green
    color_ramp.color_ramp.elements[1].position = 0.52
    color_ramp.color_ramp.elements[1].color = (0.28, 0.38, 0.30, 1.0)   # Light Marble Vein
    
    vec_out = tex_coord.outputs.get('Object') or tex_coord.outputs[0]
    vec_in = mapping.inputs.get('Vector') or mapping.inputs[0]
    links.new(vec_out, vec_in)
    
    map_out = mapping.outputs.get('Vector') or mapping.outputs[0]
    noise_in = noise.inputs.get('Vector') or noise.inputs[0]
    links.new(map_out, noise_in)
    
    noise_out = noise.outputs.get('Fac') or noise.outputs[0]
    ramp_in = color_ramp.inputs.get('Fac') or color_ramp.inputs[0]
    links.new(noise_out, ramp_in)
    
    ramp_out = color_ramp.outputs.get('Color') or color_ramp.outputs[0]
    bsdf_in = bsdf.inputs.get('Base Color') or bsdf.inputs[0]
    links.new(ramp_out, bsdf_in)
    
    if 'Roughness' in bsdf.inputs:
        bsdf.inputs['Roughness'].default_value = 0.08
    
    if 'Coat Weight' in bsdf.inputs:
        bsdf.inputs['Coat Weight'].default_value = 1.0
        if 'Coat Roughness' in bsdf.inputs:
            bsdf.inputs['Coat Roughness'].default_value = 0.02
    elif 'Clearcoat' in bsdf.inputs:
        bsdf.inputs['Clearcoat'].default_value = 1.0
        if 'Clearcoat Roughness' in bsdf.inputs:
            bsdf.inputs['Clearcoat Roughness'].default_value = 0.02

    out_in = output.inputs.get('Surface') or output.inputs[0]
    bsdf_out = bsdf.outputs.get('BSDF') or bsdf.outputs[0]
    links.new(bsdf_out, out_in)
    return mat

def create_chrome_material():
    mat = bpy.data.materials.new(name="ChromeMetal")
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    if bsdf:
        if 'Base Color' in bsdf.inputs:
            bsdf.inputs['Base Color'].default_value = (0.92, 0.93, 0.95, 1.0)
        if 'Metallic' in bsdf.inputs:
            bsdf.inputs['Metallic'].default_value = 1.0
        if 'Roughness' in bsdf.inputs:
            bsdf.inputs['Roughness'].default_value = 0.05
    return mat

marble_mat = create_forest_green_marble_material()
chrome_mat = create_chrome_material()

# ==============================================================================
# MESH GENERATION HELPERS
# ==============================================================================

def generate_rounded_rect_verts(z, width, depth, radius, center_x=0.0, center_y=0.0, num_corner_pts=6):
    """Generates a closed, evenly sampled loop of 3D vertices for a rounded rectangle."""
    half_w = max(width / 2.0 - radius, 0.0)
    half_d = max(depth / 2.0 - radius, 0.0)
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
            t = i / float(num_corner_pts - 1) if num_corner_pts > 1 else 0.0
            angle = a_start + t * (a_end - a_start)
            x = cx + radius * math.cos(angle)
            y = cy + radius * math.sin(angle)
            verts.append(Vector((x, y, z)))
    return verts

def clean_bmesh_internal(bm):
    """Cleans up loose vertices, loose edges, and near-duplicate vertices in a BMesh."""
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=0.0002)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    
    loose_v = [v for v in bm.verts if len(v.link_faces) == 0]
    if loose_v:
        bmesh.ops.delete(bm, geom=loose_v, context='VERTS')
        
    loose_e = [e for e in bm.edges if len(e.link_faces) == 0]
    if loose_e:
        bmesh.ops.delete(bm, geom=loose_e, context='EDGES')

def create_lofted_shape(name, ring_defs, material, close_bottom=True, close_top=True, subsurf_level=2, num_corner_pts=6):
    """Lofts a sequence of 2D rounded rectangle rings into a clean 3D mesh."""
    mesh = bpy.data.meshes.new(name + "_mesh")
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)

    bm = bmesh.new()
    ring_bm_verts = []

    for ring in ring_defs:
        z, w, d, r, cx, cy = ring
        coords = generate_rounded_rect_verts(z, w, d, r, cx, cy, num_corner_pts=num_corner_pts)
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

    # Close bottom cap cleanly with correct normal orientation (facing -Z)
    if close_bottom and len(ring_bm_verts) > 0:
        try:
            f = bm.faces.new(reversed(ring_bm_verts[0]))
            bmesh.ops.inset_individual(bm, faces=[f], thickness=0.005)
        except ValueError:
            pass

    # Close top cap cleanly with correct normal orientation (facing +Z)
    if close_top and len(ring_bm_verts) > 0:
        try:
            f = bm.faces.new(ring_bm_verts[-1])
            bmesh.ops.inset_individual(bm, faces=[f], thickness=0.005)
        except ValueError:
            pass

    clean_bmesh_internal(bm)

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

def create_tube_from_points(name, points, radius, num_sides=32, material=None):
    """Sweeps a smooth circular cross-section along a list of 3D path points."""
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

    try:
        bm.faces.new(reversed(rings[0]))
        bm.faces.new(rings[-1])
    except ValueError:
        pass

    clean_bmesh_internal(bm)

    for f in bm.faces:
        f.smooth = True

    bm.to_mesh(mesh)
    bm.free()

    if material:
        obj.data.materials.append(material)

    return obj

def create_tapered_cylinder(name, pos, r_bottom, r_top, height, num_sides=32, material=None):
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

    try:
        bm.faces.new(reversed(b_verts))
        bm.faces.new(t_verts)
    except ValueError:
        pass

    clean_bmesh_internal(bm)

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

# 1. PEDESTAL COLUMN (Tapered & Flared Base/Capital with crisp geometry steps)
pedestal_rings = [
    # (z_height, width, depth, corner_radius, center_x, center_y)
    (0.000, 0.38, 0.38, 0.07, 0.0, 0.0),   # Base ground contact
    (0.005, 0.38, 0.38, 0.07, 0.0, 0.0),   # Base bottom edge support
    (0.020, 0.38, 0.38, 0.07, 0.0, 0.0),   # Base thickness step
    (0.025, 0.375, 0.375, 0.068, 0.0, 0.0),# Bevel transition
    (0.060, 0.35, 0.35, 0.065, 0.0, 0.0),  # Base top shoulder
    (0.120, 0.28, 0.28, 0.055, 0.0, 0.0),  # Lower taper
    (0.220, 0.20, 0.20, 0.040, 0.0, 0.0),  # Lower stem
    (0.420, 0.17, 0.17, 0.035, 0.0, 0.0),  # Slender waist
    (0.600, 0.22, 0.22, 0.045, 0.0, 0.0),  # Upper stem transition
    (0.690, 0.30, 0.27, 0.060, 0.0, 0.0),  # Flaring capital neck
    (0.735, 0.36, 0.31, 0.070, 0.0, 0.0),  # Top support capital
    (0.740, 0.36, 0.31, 0.070, 0.0, 0.0),  # Capital top edge support
]
pedestal_obj = create_lofted_shape("Pedestal", pedestal_rings, marble_mat, close_bottom=True, close_top=True)

# 2. SINK BASIN (Flared Outer Hull + Deck Surface + Inner Bowl Cavity + Recessed Drain Hole Cut)
basin_rings = [
    # --- Outer Hull ---
    (0.740, 0.36, 0.31, 0.070, 0.0, 0.0),     # Bottom mating edge
    (0.745, 0.36, 0.31, 0.070, 0.0, 0.0),     # Bottom rim support
    (0.760, 0.58, 0.48, 0.080, 0.0, 0.0),     # Flaring outer underside
    (0.875, 0.66, 0.55, 0.090, 0.0, 0.0),     # Outer top rim shoulder
    (0.880, 0.66, 0.55, 0.090, 0.0, 0.0),     # Top outer edge support
    
    # --- Top Deck Rim & Inner Bowl Interior ---
    (0.880, 0.56, 0.35, 0.070, 0.0, -0.055),  # Flat top rim edge -> inner boundary
    (0.875, 0.56, 0.35, 0.070, 0.0, -0.055),  # Top inner edge support
    (0.840, 0.53, 0.32, 0.060, 0.0, -0.055),  # Upper inner bowl wall
    (0.790, 0.44, 0.25, 0.050, 0.0, -0.055),  # Mid bowl wall curve
    (0.755, 0.28, 0.18, 0.040, 0.0, -0.055),  # Lower bowl floor transition
    
    # --- Recessed Drain Hole Interior Cavity ---
    (0.742, 0.08, 0.08, 0.040, 0.0, -0.055),  # Drain well recess rim
    (0.710, 0.08, 0.08, 0.040, 0.0, -0.055),  # Recessed drain hole bottom
]
basin_obj = create_lofted_shape("Basin", basin_rings, marble_mat, close_bottom=True, close_top=True)

# 3. HIGH-RESOLUTION CHROME GOOSENECK FAUCET
faucet_base_pos = (0.0, 0.135, 0.88)
faucet_base = create_tapered_cylinder("FaucetBase", faucet_base_pos, 0.032, 0.024, 0.022, material=chrome_mat)

def generate_gooseneck_path(num_samples=48):
    points = []
    z_start = 0.902
    z_bend_start = 1.04
    y_base = 0.135
    for i in range(10):
        t = i / 9.0
        points.append(Vector((0.0, y_base, z_start + t * (z_bend_start - z_start))))
        
    center_y = 0.035
    center_z = 1.04
    r_y = 0.10
    r_z = 0.11
    for i in range(1, num_samples + 1):
        t = i / float(num_samples)
        angle = t * math.pi * 1.06
        y = center_y + r_y * math.cos(angle)
        z = center_z + r_z * math.sin(angle)
        points.append(Vector((0.0, y, z)))
    return points

faucet_path = generate_gooseneck_path(num_samples=48)
gooseneck_tube = create_tube_from_points("GooseneckSpout", faucet_path, radius=0.0125, num_sides=32, material=chrome_mat)

aerator = create_tapered_cylinder("AeratorNozzle", (0.0, -0.064, 1.02), 0.014, 0.015, 0.025, num_sides=32, material=chrome_mat)

# 4. CHROME HOT & COLD CROSS HANDLES
def create_cross_handle(name, x_pos, y_pos, z_pos):
    escutcheon = create_tapered_cylinder(f"{name}_Escutcheon", (x_pos, y_pos, z_pos), 0.028, 0.017, 0.03, num_sides=32, material=chrome_mat)
    stem = create_tapered_cylinder(f"{name}_Stem", (x_pos, y_pos, z_pos + 0.03), 0.009, 0.009, 0.025, num_sides=24, material=chrome_mat)
    
    hub_center = Vector((x_pos, y_pos, z_pos + 0.055))
    arm_dirs = [Vector((1, 0, 0)), Vector((-1, 0, 0)), Vector((0, 1, 0)), Vector((0, -1, 0))]
    arm_length = 0.032
    arm_r = 0.006
    
    for idx, d in enumerate(arm_dirs):
        p1 = hub_center
        p2 = hub_center + d * arm_length
        arm = create_tube_from_points(f"{name}_Arm_{idx}", [p1, p2], radius=arm_r, num_sides=16, material=chrome_mat)
        
        cap_mesh = bpy.data.meshes.new(f"{name}_Cap_{idx}_mesh")
        cap_obj = bpy.data.objects.new(f"{name}_Cap_{idx}", cap_mesh)
        bpy.context.collection.objects.link(cap_obj)
        cap_obj.location = p2
        bm = bmesh.new()
        bmesh.ops.create_uvsphere(bm, u_segments=16, v_segments=16, radius=arm_r * 1.1)
        for f in bm.faces:
            f.smooth = True
        bm.to_mesh(cap_mesh)
        bm.free()
        cap_obj.data.materials.append(chrome_mat)
        
    hub_button = create_tapered_cylinder(f"{name}_Button", hub_center, 0.012, 0.010, 0.012, num_sides=24, material=chrome_mat)

create_cross_handle("ColdHandle", x_pos=-0.165, y_pos=0.135, z_pos=0.88)
create_cross_handle("HotHandle",  x_pos=0.165,  y_pos=0.135, z_pos=0.88)

# 5. RECESSED DRAIN FLANGE & POP-UP STOPPER ASSEMBLY
drain_center = (0.0, -0.055, 0.740)
drain_flange_outer = create_tapered_cylinder("DrainFlangeRim", drain_center, 0.042, 0.042, 0.004, num_sides=32, material=chrome_mat)
drain_well_inner = create_tapered_cylinder("DrainWellInner", (0.0, -0.055, 0.715), 0.032, 0.032, 0.025, num_sides=32, material=chrome_mat)
drain_stopper = create_tapered_cylinder("DrainStopperCap", (0.0, -0.055, 0.743), 0.025, 0.025, 0.003, num_sides=32, material=chrome_mat)

# Overflow Hole Accent
overflow_ring = create_tapered_cylinder("OverflowRing", (0.0, -0.198, 0.82), 0.012, 0.010, 0.004, num_sides=24, material=chrome_mat)
overflow_ring.rotation_euler = (math.radians(75), 0, 0)

# ==============================================================================
# POST-PROCESSING CLEANUP
# ==============================================================================

def cleanup_all_objects():
    """Traverses all mesh objects in the scene and removes loose geometry or disconnected specks."""
    for obj in list(bpy.data.objects):
        if obj.type == 'MESH':
            bm = bmesh.new()
            bm.from_mesh(obj.data)
            
            # Delete loose vertices
            loose_v = [v for v in bm.verts if len(v.link_faces) == 0]
            if loose_v:
                bmesh.ops.delete(bm, geom=loose_v, context='VERTS')
                
            # Delete loose edges
            loose_e = [e for e in bm.edges if len(e.link_faces) == 0]
            if loose_e:
                bmesh.ops.delete(bm, geom=loose_e, context='EDGES')
                
            # Merge close vertices
            bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=0.0002)
            bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
            
            # Find and prune small isolated floating mesh components (specks)
            visited_verts = set()
            components = []
            for v in bm.verts:
                if v not in visited_verts:
                    comp = set()
                    queue = [v]
                    visited_verts.add(v)
                    while queue:
                        curr = queue.pop()
                        comp.add(curr)
                        for edge in curr.link_edges:
                            other = edge.other_vert(curr)
                            if other not in visited_verts:
                                visited_verts.add(other)
                                queue.append(other)
                    components.append(comp)
            
            if len(components) > 1:
                max_size = max(len(c) for c in components)
                for comp in components:
                    if len(comp) < max_size * 0.2:
                        bmesh.ops.delete(bm, geom=list(comp), context='VERTS')
            
            bm.to_mesh(obj.data)
            bm.free()
            obj.data.update()

cleanup_all_objects()
