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
# 1. HOLDFAST BASE & TRUNK
# ==============================================================================

bm_base = bmesh.new()

rings = 14
segments = 30
base_height = 0.22

ring_verts = []
for r in range(rings):
    v_factor = r / (rings - 1)
    z = v_factor * base_height
    
    # Flared base radius tapering into trunk
    flare = math.pow(1.0 - v_factor, 2.8)
    radius = 0.028 + 0.15 * flare
    
    current_ring = []
    for s in range(segments):
        angle = (s / segments) * 2.0 * math.pi
        
        # Organic, irregular root fluting
        flute = 1.0 + 0.14 * math.sin(7 * angle) + 0.07 * math.cos(11 * angle) * (1.0 - v_factor)
        r_dist = radius * flute
        
        x = math.cos(angle) * r_dist
        y = math.sin(angle) * r_dist * 0.65  # Flattened depth
        
        v = bm_base.verts.new((x, y, z))
        current_ring.append(v)
    
    ring_verts.append(current_ring)

# Quad mesh faces
for r in range(rings - 1):
    for s in range(segments):
        s_next = (s + 1) % segments
        bm_base.faces.new((
            ring_verts[r][s],
            ring_verts[r][s_next],
            ring_verts[r+1][s_next],
            ring_verts[r+1][s]
        ))

# Fill bottom cap
bm_base.faces.new(reversed(ring_verts[0]))

base_mesh = bpy.data.meshes.new("Holdfast_Mesh")
bm_base.to_mesh(base_mesh)
bm_base.free()

holdfast_obj = bpy.data.objects.new("SeaFan_Holdfast", base_mesh)
bpy.context.collection.objects.link(holdfast_obj)

# ==============================================================================
# 2. BROAD FAN BRANCHING LATTICE CURVES
# ==============================================================================

curve_data = bpy.data.curves.new('SeaFan_Curves', type='CURVE')
curve_data.dimensions = '3D'
curve_data.fill_mode = 'FULL'
curve_data.bevel_depth = 0.0012
curve_data.bevel_resolution = 3

def add_spline_path(pts):
    spline = curve_data.splines.new('POLY')
    spline.points.add(len(pts) - 1)
    for idx, (x, y, z, r_m) in enumerate(pts):
        spline.points[idx].co = (x, y, z, 1.0)
        spline.points[idx].radius = max(0.4, r_m / curve_data.bevel_depth)

# Grid parameters for broad spreading fan network
nv = 46
z_start = base_height * 0.85
fan_height = 1.35

grid_nodes = {}

for j in range(nv):
    v_norm = j / (nv - 1)
    z = z_start + v_norm * fan_height
    
    # Broad fan width profile (expands outward and STAYS wide at top arc)
    row_width = 0.06 + 1.35 * math.pow(v_norm, 0.55)
    if v_norm > 0.82:
        # Mild gentle rounding at top outer edge only
        edge_cap = math.sqrt(max(0.1, 1.0 - math.pow((v_norm - 0.82) / 0.18, 2) * 0.4))
        row_width *= edge_cap
    
    nu = int(5 + v_norm * 44)
    
    for i in range(nu):
        u_norm = (i / (nu - 1)) * 2.0 - 1.0  # -1 to 1
        
        x = u_norm * (row_width * 0.5)
        
        # Organic waviness in depth (Y) and spatial jitter
        y = math.sin(u_norm * 3.2 + v_norm * 3.0) * 0.028 + math.cos(x * 7.0) * 0.012
        x_jit = x + random.uniform(-0.005, 0.005) * row_width
        z_jit = z + random.uniform(-0.004, 0.004)
        
        grid_nodes[(i, j)] = (x_jit, y, z_jit, nu)

# 2A. Primary Main Radiating Ribs
num_main_ribs = 15
for r_idx in range(num_main_ribs):
    t_angle = (r_idx / (num_main_ribs - 1)) * 2.0 - 1.0
    steps = 26
    rib_pts = []
    
    for s in range(steps):
        fv = s / (steps - 1)
        z = z_start + fv * fan_height
        
        w = 0.06 + 1.35 * math.pow(fv, 0.55)
        if fv > 0.82:
            w *= math.sqrt(max(0.1, 1.0 - math.pow((fv - 0.82) / 0.18, 2) * 0.4))
            
        x_target = t_angle * w * 0.48
        
        wobble_x = math.sin(fv * 9.0 + r_idx) * 0.012 * fv
        y = math.sin(t_angle * 3.0 + fv * 2.5) * 0.025
        
        radius_m = max(0.0022, 0.010 * (1.0 - fv * 0.6))
        rib_pts.append((x_target + wobble_x, y, z, radius_m))
        
    add_spline_path(rib_pts)

# 2B. Reticulated Lattice Net (Anastomosis connections)
for (i, j), (x_curr, y_curr, z_curr, nu_curr) in grid_nodes.items():
    v_norm = j / (nv - 1)
    u_norm = (i / (nu_curr - 1)) * 2.0 - 1.0
    
    r_branch = max(0.0014, (0.0034 - 0.0016 * v_norm) * (1.0 - 0.2 * abs(u_norm)))
    p_curr = (x_curr, y_curr, z_curr)
    
    # Vertical upward growth
    if (i, j+1) in grid_nodes and random.random() < 0.88:
        nx, ny, nz, _ = grid_nodes[(i, j+1)]
        add_spline_path([(p_curr[0], p_curr[1], p_curr[2], r_branch), (nx, ny, nz, r_branch * 0.92)])
        
    # Diagonal upward connections (bifurcations & crossing)
    if (i + 1, j + 1) in grid_nodes and random.random() < 0.55:
        nx, ny, nz, _ = grid_nodes[(i + 1, j + 1)]
        add_spline_path([(p_curr[0], p_curr[1], p_curr[2], r_branch), (nx, ny, nz, r_branch * 0.90)])
        
    if i > 0 and (i - 1, j + 1) in grid_nodes and random.random() < 0.35:
        nx, ny, nz, _ = grid_nodes[(i - 1, j + 1)]
        add_spline_path([(p_curr[0], p_curr[1], p_curr[2], r_branch), (nx, ny, nz, r_branch * 0.90)])

    # Horizontal cross-struts (anastomosis)
    if (i + 1, j) in grid_nodes and random.random() < 0.65:
        nx, ny, nz, _ = grid_nodes[(i + 1, j)]
        r_cross = r_branch * 0.82
        add_spline_path([(p_curr[0], p_curr[1], p_curr[2], r_cross), (nx, ny, nz, r_cross)])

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

# Smooth shading
for poly in final_sea_fan.data.polygons:
    poly.use_smooth = True

# ==============================================================================
# 3. PROCEDURAL WARM SANDY BEIGE / TAN MATERIAL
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

# Color ramp gradient: dark brown root -> warm sandy tan -> sandy beige upper fan
node_ramp.color_ramp.elements[0].position = 0.02
node_ramp.color_ramp.elements[0].color = (0.22, 0.11, 0.05, 1.0) # Dark reddish brown base

node_ramp.color_ramp.elements[1].position = 0.18
node_ramp.color_ramp.elements[1].color = (0.52, 0.36, 0.22, 1.0) # Warm brown tan gradient

elem_mid = node_ramp.color_ramp.elements.new(0.50)
elem_mid.color = (0.72, 0.54, 0.36, 1.0) # Warm sandy tan

elem_top = node_ramp.color_ramp.elements.new(0.95)
elem_top.color = (0.78, 0.64, 0.46, 1.0) # Warm sandy beige

node_bsdf.inputs['Roughness'].default_value = 0.85

# Assign material to final object
if final_sea_fan.data.materials:
    final_sea_fan.data.materials[0] = mat
else:
    final_sea_fan.data.materials.append(mat)

# Ensure central placement
final_sea_fan.location = (0.0, 0.0, 0.0)

bpy.ops.object.select_all(action='DESELECT')
final_sea_fan.select_set(True)
bpy.context.view_layer.objects.active = final_sea_fan