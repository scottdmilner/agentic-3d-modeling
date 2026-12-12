import bpy
import bmesh
import math
from mathutils import Vector, Matrix

# ==============================================================================
# 1. SCENE CLEANUP
# ==============================================================================
bpy.ops.object.select_all(action='SELECT')
bpy.ops.object.delete(confirm=False)

# ==============================================================================
# 2. MATERIAL SETUP
# ==============================================================================
def create_forest_green_marble_material():
    mat = bpy.data.materials.new(name="ForestGreenMarble")
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    links = mat.node_tree.links
    
    # Clear default nodes
    nodes.clear()
    
    # Create nodes
    output_node = nodes.new(type='ShaderNodeOutputMaterial')
    bsdf = nodes.new(type='ShaderNodeBsdfPrincipled')
    
    # Marble noise texture
    noise = nodes.new(type='ShaderNodeTexNoise')
    noise.inputs['Scale'].default_value = 5.0
    noise.inputs['Detail'].default_value = 4.0
    noise.inputs['Roughness'].default_value = 0.6
    noise.inputs['Distortion'].default_value = 2.5
    
    # Color Ramp for Marble Veins
    ramp = nodes.new(type='ShaderNodeValToRGB')
    elements = ramp.color_ramp.elements
    
    # Base deep forest green
    elements[0].position = 0.0
    elements[0].color = (0.01, 0.05, 0.02, 1.0)
    
    # Secondary dark green
    elements[1].position = 0.65
    elements[1].color = (0.02, 0.09, 0.04, 1.0)
    
    # Vein highlight 1 (sage green)
    el2 = ramp.color_ramp.elements.new(0.82)
    el2.color = (0.25, 0.38, 0.28, 1.0)
    
    # Vein highlight 2 (pale cream/gold marble line)
    el3 = ramp.color_ramp.elements.new(0.88)
    el3.color = (0.75, 0.78, 0.68, 1.0)
    
    # Connect texture pipeline
    links.new(noise.outputs['Factor'], ramp.inputs['Factor'])
    links.new(ramp.outputs['Color'], bsdf.inputs['Base Color'])
    
    # Glossy ceramic surface parameters
    if 'Roughness' in bsdf.inputs:
        bsdf.inputs['Roughness'].default_value = 0.12
    if 'Coat Weight' in bsdf.inputs:
        bsdf.inputs['Coat Weight'].default_value = 1.0
    elif 'Coat' in bsdf.inputs:
        bsdf.inputs['Coat'].default_value = 1.0
        
    if 'Coat Roughness' in bsdf.inputs:
        bsdf.inputs['Coat Roughness'].default_value = 0.03
        
    links.new(bsdf.outputs['BSDF'], output_node.inputs['Surface'])
    return mat

def create_chrome_material():
    mat = bpy.data.materials.new(name="ChromeHardware")
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    links = mat.node_tree.links
    
    nodes.clear()
    output_node = nodes.new(type='ShaderNodeOutputMaterial')
    bsdf = nodes.new(type='ShaderNodeBsdfPrincipled')
    
    bsdf.inputs['Base Color'].default_value = (0.92, 0.92, 0.94, 1.0)
    bsdf.inputs['Metallic'].default_value = 1.0
    bsdf.inputs['Roughness'].default_value = 0.05
    
    links.new(bsdf.outputs['BSDF'], output_node.inputs['Surface'])
    return mat

marble_mat = create_forest_green_marble_material()
chrome_mat = create_chrome_material()

# ==============================================================================
# 3. HELPER GEOMETRY FUNCTIONS (QUAD TOPOLOGY)
# ==============================================================================
def generate_rounded_rect_ring(cx, cy, cz, width, depth, r, num_verts=24):
    """ Generates a smooth 24-vertex squircle/rounded-rectangle ring in XY at height cz """
    verts = []
    hx = width / 2.0
    hy = depth / 2.0
    r = max(0.001, min(r, hx - 0.001, hy - 0.001))

    centers = [
        (cx + hx - r, cy + hy - r),  # Q1
        (cx - hx + r, cy + hy - r),  # Q2
        (cx - hx + r, cy - hy + r),  # Q3
        (cx + hx - r, cy - hy + r),  # Q4
    ]

    q_verts = num_verts // 4
    for q in range(4):
        ccx, ccy = centers[q]
        start_angle = q * (math.pi / 2.0)
        for i in range(q_verts):
            a = start_angle + (i / float(q_verts)) * (math.pi / 2.0)
            vx = ccx + r * math.cos(a)
            vy = ccy + r * math.sin(a)
            verts.append(Vector((vx, vy, cz)))
    return verts

def build_lofted_mesh(bm, rings):
    """ Loft consecutive ring vertex lists together with clean quad faces """
    all_bm_verts = []
    for ring_coords in rings:
        bm_ring = [bm.verts.new(pt) for pt in ring_coords]
        all_bm_verts.append(bm_ring)

    num_rings = len(all_bm_verts)
    num_verts_per_ring = len(rings[0])

    for r in range(num_rings - 1):
        ring_curr = all_bm_verts[r]
        ring_next = all_bm_verts[r + 1]
        for i in range(num_verts_per_ring):
            i_next = (i + 1) % num_verts_per_ring
            v1 = ring_curr[i]
            v2 = ring_curr[i_next]
            v3 = ring_next[i_next]
            v4 = ring_next[i]
            bm.faces.new((v1, v2, v3, v4))

    return all_bm_verts

def create_pipe_along_path(bm, path_points, radius=0.013, num_sides=12):
    """ Sweeps a circular profile along a 3D path with quad topology """
    ring_verts_list = []
    n_pts = len(path_points)
    
    for i in range(n_pts):
        p = path_points[i]
        if i == 0:
            tangent = (path_points[1] - p).normalized()
        elif i == n_pts - 1:
            tangent = (p - path_points[i-1]).normalized()
        else:
            tangent = (path_points[i+1] - path_points[i-1]).normalized()

        up = Vector((0, 1, 0)) if abs(tangent.y) < 0.9 else Vector((1, 0, 0))
        normal = tangent.cross(up).normalized()
        binormal = tangent.cross(normal).normalized()

        ring = []
        for j in range(num_sides):
            angle = 2.0 * math.pi * j / num_sides
            offset = radius * (math.cos(angle) * normal + math.sin(angle) * binormal)
            ring.append(p + offset)
        ring_verts_list.append(ring)

    build_lofted_mesh(bm, ring_verts_list)

# ==============================================================================
# 4. BUILD PEDESTAL COLUMN
# ==============================================================================
def create_pedestal_mesh():
    bm = bmesh.new()
    
    # Profile definitions for architectural pedestal base and column
    pedestal_profile = [
        # (Z, Width, Depth, CornerRadius)
        (0.000, 0.38, 0.38, 0.04),  # Base plinth bottom
        (0.025, 0.38, 0.38, 0.04),  # Base plinth vertical step
        (0.035, 0.35, 0.35, 0.03),  # Base step 1 inset flare
        (0.070, 0.35, 0.35, 0.03),  # Base step 2 vertical
        (0.085, 0.31, 0.31, 0.03),  # Inset molding
        (0.120, 0.32, 0.32, 0.04),  # Ogee bulge
        (0.170, 0.25, 0.25, 0.05),  # Lower necking
        (0.320, 0.21, 0.21, 0.05),  # Column lower shaft
        (0.480, 0.20, 0.20, 0.05),  # Column waist (tapered central shaft)
        (0.600, 0.23, 0.23, 0.05),  # Upper column flare
        (0.670, 0.28, 0.28, 0.05),  # Capital lower flare
        (0.700, 0.32, 0.32, 0.04),  # Capital top rim
        (0.720, 0.32, 0.32, 0.04),  # Top face sitting under basin
    ]

    rings = [generate_rounded_rect_ring(0.0, 0.0, z, w, d, r, num_verts=24) 
             for z, w, d, r in pedestal_profile]
    
    bm_rings = build_lofted_mesh(bm, rings)
    
    # Cap bottom face cleanly
    bm.faces.new(reversed(bm_rings[0]))
    
    mesh = bpy.data.meshes.new("Pedestal_Mesh")
    bm.to_mesh(mesh)
    bm.free()
    
    obj = bpy.data.objects.new("Pedestal", mesh)
    obj.data.materials.append(marble_mat)
    return obj

# ==============================================================================
# 5. BUILD BASIN
# ==============================================================================
def create_basin_mesh():
    bm = bmesh.new()
    
    # Concentric lofting profile from drain up to top rim, and down outer skirt
    # Format: (Z, CenterX, CenterY, Width, Depth, CornerRadius)
    basin_profile = [
        # Drain hole & bowl bottom
        (0.680,  0.0, -0.04, 0.07, 0.07, 0.035), # Drain pipe wall bottom
        (0.700,  0.0, -0.04, 0.07, 0.07, 0.035), # Drain opening edge
        (0.710,  0.0, -0.04, 0.12, 0.12, 0.055), # Bowl floor transition
        (0.740,  0.0, -0.04, 0.28, 0.22, 0.090), # Inner bowl lower curve
        (0.780,  0.0, -0.04, 0.42, 0.32, 0.120), # Inner bowl mid depth
        (0.835,  0.0, -0.04, 0.52, 0.38, 0.130), # Inner bowl top edge
        # Top Deck & Lip Surface
        (0.850,  0.0,  0.01, 0.63, 0.51, 0.100), # Outer top deck edge
        (0.830,  0.0,  0.01, 0.64, 0.52, 0.100), # Flared outer lip drop
        # Underside Skirt curving down to meet pedestal
        (0.780,  0.0,  0.01, 0.54, 0.44, 0.080), # Under-basin curve
        (0.720,  0.0,  0.00, 0.32, 0.32, 0.040), # Skirt bottom meeting pedestal top
    ]

    rings = [generate_rounded_rect_ring(cx, cy, z, w, d, r, num_verts=24) 
             for z, cx, cy, w, d, r in basin_profile]
    
    build_lofted_mesh(bm, rings)
    
    mesh = bpy.data.meshes.new("Basin_Mesh")
    bm.to_mesh(mesh)
    bm.free()
    
    obj = bpy.data.objects.new("Basin", mesh)
    obj.data.materials.append(marble_mat)
    return obj

# ==============================================================================
# 6. BUILD FAUCET & HARDWARE (CHROME)
# ==============================================================================
def create_hardware_mesh():
    bm = bmesh.new()
    
    # --------------------------------------------------------------------------
    # A. GOOSENECK FAUCET SPOUT
    # --------------------------------------------------------------------------
    faucet_deck_y = 0.18
    faucet_base_z = 0.850
    
    # Base Escutcheon Flange
    flange_rings = [
        generate_rounded_rect_ring(0.0, faucet_deck_y, faucet_base_z,       0.055, 0.055, 0.027, 16),
        generate_rounded_rect_ring(0.0, faucet_deck_y, faucet_base_z + 0.015, 0.032, 0.032, 0.016, 16),
    ]
    build_lofted_mesh(bm, flange_rings)

    # Gooseneck Pipe Curve Path
    gooseneck_pts = []
    num_pts = 20
    for i in range(num_pts):
        t = i / float(num_pts - 1)
        if t < 0.5:
            # Vertical rise and smooth forward arch
            u = t / 0.5
            x = 0.0
            y = faucet_deck_y - 0.06 * (1 - math.cos(u * math.pi * 0.5))
            z = (faucet_base_z + 0.015) + 0.22 * math.sin(u * math.pi * 0.5)
        else:
            # Arc downwards into basin spout tip
            u = (t - 0.5) / 0.5
            x = 0.0
            y = (faucet_deck_y - 0.06) - 0.09 * math.sin(u * math.pi * 0.6)
            z = (faucet_base_z + 0.235) - 0.09 * (1 - math.cos(u * math.pi * 0.6))
        gooseneck_pts.append(Vector((x, y, z)))
        
    create_pipe_along_path(bm, gooseneck_pts, radius=0.012, num_sides=16)

    # Aerator Nozzle Tip Collar
    tip_pt = gooseneck_pts[-1]
    aerator_rings = [
        generate_rounded_rect_ring(tip_pt.x, tip_pt.y, tip_pt.z,         0.028, 0.028, 0.014, 16),
        generate_rounded_rect_ring(tip_pt.x, tip_pt.y - 0.005, tip_pt.z - 0.012, 0.025, 0.025, 0.012, 16),
    ]
    build_lofted_mesh(bm, aerator_rings)

    # --------------------------------------------------------------------------
    # B. TWO CLASSIC CROSS HANDLES (HOT & COLD)
    # --------------------------------------------------------------------------
    for side in [-1, 1]:
        hx = side * 0.15
        hy = faucet_deck_y
        
        # Base Escutcheon
        h_flange = [
            generate_rounded_rect_ring(hx, hy, faucet_base_z,       0.050, 0.050, 0.025, 16),
            generate_rounded_rect_ring(hx, hy, faucet_base_z + 0.020, 0.028, 0.028, 0.014, 16),
        ]
        build_lofted_mesh(bm, h_flange)
        
        # Vertical Stem Hub
        stem_z_start = faucet_base_z + 0.020
        stem_z_top   = faucet_base_z + 0.055
        h_stem = [
            generate_rounded_rect_ring(hx, hy, stem_z_start, 0.024, 0.024, 0.012, 16),
            generate_rounded_rect_ring(hx, hy, stem_z_top,   0.028, 0.028, 0.014, 16),
        ]
        build_lofted_mesh(bm, h_stem)
        
        # 4 Cross Handle Spokes
        spoke_z = stem_z_top - 0.005
        for angle_deg in [0, 90, 180, 270]:
            rad = math.radians(angle_deg)
            dir_x = math.cos(rad)
            dir_y = math.sin(rad)
            
            spoke_pts = [
                Vector((hx + 0.010 * dir_x, hy + 0.010 * dir_y, spoke_z)),
                Vector((hx + 0.038 * dir_x, hy + 0.038 * dir_y, spoke_z)),
                Vector((hx + 0.042 * dir_x, hy + 0.042 * dir_y, spoke_z)),
            ]
            
            # Tapered spoke tube ending in a spherical end cap
            spoke_rings = [
                generate_rounded_rect_ring(spoke_pts[0].x, spoke_pts[0].y, spoke_pts[0].z, 0.012, 0.012, 0.006, 12),
                generate_rounded_rect_ring(spoke_pts[1].x, spoke_pts[1].y, spoke_pts[1].z, 0.016, 0.016, 0.008, 12),
                generate_rounded_rect_ring(spoke_pts[2].x, spoke_pts[2].y, spoke_pts[2].z, 0.006, 0.006, 0.003, 12),
            ]
            build_lofted_mesh(bm, spoke_rings)

        # Center Top Cap Button
        cap_rings = [
            generate_rounded_rect_ring(hx, hy, stem_z_top,         0.026, 0.026, 0.013, 16),
            generate_rounded_rect_ring(hx, hy, stem_z_top + 0.008, 0.022, 0.022, 0.011, 16),
            generate_rounded_rect_ring(hx, hy, stem_z_top + 0.012, 0.010, 0.010, 0.005, 16),
        ]
        build_lofted_mesh(bm, cap_rings)

    # --------------------------------------------------------------------------
    # C. DRAIN STRAINER PLUG
    # --------------------------------------------------------------------------
    drain_rings = [
        generate_rounded_rect_ring(0.0, -0.04, 0.701, 0.072, 0.072, 0.036, 16),
        generate_rounded_rect_ring(0.0, -0.04, 0.699, 0.050, 0.050, 0.025, 16),
        generate_rounded_rect_ring(0.0, -0.04, 0.703, 0.042, 0.042, 0.021, 16),
    ]
    build_lofted_mesh(bm, drain_rings)

    mesh = bpy.data.meshes.new("Hardware_Mesh")
    bm.to_mesh(mesh)
    bm.free()
    
    obj = bpy.data.objects.new("Hardware", mesh)
    obj.data.materials.append(chrome_mat)
    return obj

# ==============================================================================
# 7. GENERATE, ASSEMBLE AND APPLY MODIFIERS
# ==============================================================================
pedestal_obj = create_pedestal_mesh()
basin_obj    = create_basin_mesh()
hardware_obj = create_hardware_mesh()

# Link objects to collection
collection = bpy.context.collection
collection.objects.link(pedestal_obj)
collection.objects.link(basin_obj)
collection.objects.link(hardware_obj)

# Apply Subdivision Surface Modifiers for pristine smooth porcelain curves
for obj in [pedestal_obj, basin_obj]:
    mod = obj.modifiers.new(name="Subdivision", type='SUBSURF')
    mod.levels = 2
    mod.render_levels = 2

# Apply smooth shading
for obj in [pedestal_obj, basin_obj, hardware_obj]:
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    bpy.ops.object.shade_smooth()

# Join all parts into one unified master object
bpy.ops.object.select_all(action='DESELECT')
pedestal_obj.select_set(True)
basin_obj.select_set(True)
hardware_obj.select_set(True)

bpy.context.view_layer.objects.active = basin_obj
bpy.ops.object.join()

final_sink = bpy.context.active_object
final_sink.name = "Pedestal_Bathroom_Sink"
final_sink.location = (0, 0, 0)