import bpy
import bmesh
import math
import random

# Set random seed for organic reproducibility
random.seed(2024)

# Clear existing objects
if bpy.context.object and bpy.context.object.mode != 'OBJECT':
    bpy.ops.object.mode_set(mode='OBJECT')

bpy.ops.object.select_all(action='SELECT')
bpy.ops.object.delete(confirm=False)

# ==============================================================================
# 1. ENCRUSTING HOLDFAST BASE & TRUNK
# ==============================================================================

bm_base = bmesh.new()

rings = 12
segments = 28
base_height = 0.20

ring_verts = []
for r in range(rings):
    v_factor = r / (rings - 1)
    z = v_factor * base_height
    
    # Flared base radius tapering smoothly into central trunk
    flare = math.pow(1.0 - v_factor, 2.5)
    radius = 0.025 + 0.14 * flare
    
    current_ring = []
    for s in range(segments):
        angle = (s / segments) * 2.0 * math.pi
        
        # Organic, irregular root fluting at the rock interface
        flute = 1.0 + 0.12 * math.sin(7 * angle) + 0.06 * math.cos(11 * angle) * (1.0 - v_factor)
        r_dist = radius * flute
        
        x = math.cos(angle) * r_dist
        y = math.sin(angle) * r_dist * 0.75  # Flatten slightly along thickness axis
        
        v = bm_base.verts.new((x, y, z))
        current_ring.append(v)
    
    ring_verts.append(current_ring)

# Create quad mesh faces
for r in range(rings - 1):
    for s in range(segments):
        s_next = (s + 1) % segments
        v1 = ring_verts[r][s]
        v2 = ring_verts[r][s_next]
        v3 = ring_verts[r+1][s_next]
        v4 = ring_verts[r+1][s]
        bm_base.faces.new((v1, v2, v3, v4))

# Fill bottom cap
bm_base.faces.new(reversed(ring_verts[0]))

base_mesh = bpy.data.meshes.new("Holdfast_Mesh")
bm_base.to_mesh(base_mesh)
bm_base.free()

holdfast_obj = bpy.data.objects.new("SeaFan_Holdfast", base_mesh)
bpy.context.collection.objects.link(holdfast_obj)

# ==============================================================================
# 2. FAN BRANCHING LATTICE CURVES
# ==============================================================================

curve_data = bpy.data.curves.new('SeaFan_Curves', type='CURVE')
curve_data.dimensions = '3D'
curve_data.fill_mode = 'FULL'
curve_data.bevel_depth = 0.001
curve_data.bevel_resolution = 3

def add_spline_path(pts):
    spline = curve_data.splines.new('POLY')
    spline.points.add(len(pts) - 1)
    for idx, (x, y, z, r_m) in enumerate(pts):
        spline.points[idx].co = (x, y, z, 1.0)
        spline.points[idx].radius = max(0.5, r_m / curve_data.bevel_depth)

# Grid parameters for broad spreading fan network
nv = 42
z_start = base_height * 0.85
fan_height = 1.35

grid_nodes = {}

for j in range(nv):
    v_norm = j / (nv - 1)
    z = z_start + v_norm * fan_height
    
    # Broad fan width profile (expanding rapidly, staying wide at upper arc)
    row_width = 0.06 + 1.25 * math.sin(math.pi * math.pow(v_norm, 0.52))
    
    # Node density increases with height and width
    nu = int(5 + v_norm * 42)
    
    for i in range(nu):
        u_norm = (i / (nu - 1)) * 2.0 - 1.0  # -1 to 1
        
        # Round top boundary envelope
        if v_norm > 0.65:
            top_arch = math.sqrt(max(0.0, 1.0 - 0.85 * (u_norm ** 2)))
            if (v_norm - 0.65) / 0.35 > top_arch:
                continue
                
        x = u_norm * (row_width * 0.5)
        
        # Organic waviness in depth (Y) and spatial jitter
        y = math.sin(u_norm * 3.5 + v_norm * 2.5) * 0.035 + math.cos(x * 6.0) * 0.015
        x_jit = x + random.uniform(-0.006, 0.006) * row_width
        z_jit = z + random.uniform(-0.005, 0.005)
        
        grid_nodes[(i, j)] = (x_jit, y, z_jit)

# 2A. Primary Thick Supporting Ribs
num_main_ribs = 9
for r_idx in range(num_main_ribs):
    t_angle = (r_idx / (num_main_ribs - 1)) * 2.0 - 1.0
    steps = 22
    rib_pts = []
    
    for s in range(steps):
        fv = s / (steps - 1)
        z = z_start + fv * fan_height * 0.95
        
        w = 0.05 + 1.18 * math.sin(math.pi * math.pow(fv, 0.52))
        x_target = t_angle * w * 0.45
        
        wobble_x = math.sin(fv * 8.0 + r_idx) * 0.02 * fv
        y = math.sin(t_angle * 3.0 + fv * 2.0) * 0.03
        
        radius_m = max(0.0025, 0.012 * (1.0 - fv * 0.65))
        rib_pts.append((x_target + wobble_x, y, z, radius_m))
        
    add_spline_path(rib_pts)

# 2B. Reticulated Lattice Net (Anastomosis connections)
for (i, j), p_curr in grid_nodes.items():
    v_norm = j / (nv - 1)
    u_norm = (i / (nu - 1)) * 2.0 - 1.0
    
    r_branch = max(0.0016, (0.0038 - 0.0018 * v_norm) * (1.0 - 0.25 * abs(u_norm)))
    
    # Vertical upward growth
    if (i, j+1) in grid_nodes and random.random() < 0.90:
        p_next = grid_nodes[(i, j+1)]
        add_spline_path([(p_curr[0], p_curr[1], p_curr[2], r_branch), (p_next[0], p_next[1], p_next[2], r_branch * 0.92)])
    elif (i + 1, j+1) in grid_nodes and random.random() < 0.60:
        p_next = grid_nodes[(i + 1, j+1)]
        add_spline_path([(p_curr[0], p_curr[1], p_curr[2], r_branch), (p_next[0], p_next[1], p_next[2], r_branch * 0.92)])

    # Horizontal cross-struts
    if (i+1, j) in grid_nodes and random.random() < 0.62:
        p_next = grid_nodes[(i+1, j)]
        r_cross = r_branch * 0.82
        add_spline_path([(p_curr[0], p_curr[1], p_curr[2], r_cross), (p_next[0], p_next[1], p_next[2], r_cross)])
        
    # Diagonal anastomoses
    if (i+1, j+1) in grid_nodes and random.random() < 0.35:
        p_next = grid_nodes[(i+1, j+1)]
        r_diag = r_branch * 0.75
        add_spline_path([(p_curr[0], p_curr[1], p_curr[2], r_diag), (p_next[0], p_next[1], p_next[2], r_diag)])

# Convert curve network object
lattice_obj = bpy.data.objects.new("SeaFan_Lattice", curve_data)
bpy.context.collection.objects.link(lattice_obj)

# Convert curve to mesh
bpy.ops.object.select_all(action='DESELECT')
lattice_obj.select_set(True)
bpy.context.view_layer.objects.active = lattice_obj
bpy.ops.object.convert(target='MESH')

# Join base and lattice mesh
holdfast_obj.select_set(True)
lattice_obj.select_set(True)
bpy.context.view_layer.objects.active = holdfast_obj
bpy.ops.object.join()

final_sea_fan = holdfast_obj
final_sea_fan.name = "Sea_Fan_Coral"

# Set smooth shading
for poly in final_sea_fan.data.polygons:
    poly.use_smooth = True

# ==============================================================================
# 3. PROCEDURAL SANDY BEIGE / TAN GRADIENT MATERIAL
# ==============================================================================

mat = bpy.data.materials.new(name="SeaFan_SandyBeige_Material")
mat.use_nodes = True
nodes = mat.node_tree.nodes
links = mat.node_tree.links

nodes.clear()

node_tex_coord = nodes.new('ShaderNodeTexCoord')
node_sep_xyz = nodes.new('ShaderNodeSeparateXYZ')
node_ramp = nodes.new('ShaderNodeValToRGB')
node_bsdf = nodes.new('ShaderNodeBsdfPrincipled')
node_output = nodes.new('ShaderNodeOutputMaterial')

node_tex_coord.location = (-600, 0)
node_sep_xyz.location = (-400, 0)
node_ramp.location = (-200, 0)
node_bsdf.location = (100, 0)
node_output.location = (300, 0)

links.new(node_tex_coord.outputs['Object'], node_sep_xyz.inputs['Vector'])
links.new(node_sep_xyz.outputs['Z'], node_ramp.inputs['Fac'])
links.new(node_ramp.outputs['Color'], node_bsdf.inputs['Base Color'])
links.new(node_bsdf.outputs['BSDF'], node_output.inputs['Surface'])

# Color ramp gradient: dark brown root -> warm sandy tan -> light beige upper fan
node_ramp.color_ramp.elements[0].position = 0.05
node_ramp.color_ramp.elements[0].color = (0.24, 0.14, 0.08, 1.0)

node_ramp.color_ramp.elements[1].position = 0.30
node_ramp.color_ramp.elements[1].color = (0.82, 0.68, 0.50, 1.0)

# Add top lighter beige stop
elem_top = node_ramp.color_ramp.elements.new(0.90)
elem_top.color = (0.88, 0.77, 0.61, 1.0)

node_bsdf.inputs['Roughness'].default_value = 0.80

# Assign material to final coral object
if final_sea_fan.data.materials:
    final_sea_fan.data.materials[0] = mat
else:
    final_sea_fan.data.materials.append(mat)

# Ensure central placement
final_sea_fan.location = (0.0, 0.0, 0.0)

bpy.ops.object.select_all(action='DESELECT')
final_sea_fan.select_set(True)
bpy.context.view_layer.objects.active = final_sea_fan