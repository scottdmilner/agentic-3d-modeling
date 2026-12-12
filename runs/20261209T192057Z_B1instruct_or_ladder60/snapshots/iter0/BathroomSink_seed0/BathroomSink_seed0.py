import bpy
import bmesh
from mathutils import Vector, Matrix
import math

# ------------------------------------------------------------------------------
# Scene Cleanup
# ------------------------------------------------------------------------------
bpy.ops.wm.read_factory_settings(use_empty=True)

# Delete any pre-existing objects in data
for obj in list(bpy.data.objects):
    bpy.data.objects.remove(obj, do_unlink=True)
for mesh in list(bpy.data.meshes):
    bpy.data.meshes.remove(mesh, do_unlink=True)
for mat in list(bpy.data.materials):
    bpy.data.materials.remove(mat, do_unlink=True)

# ------------------------------------------------------------------------------
# Material Setup
# ------------------------------------------------------------------------------
# 1. Dark Green Stone / Marble Material (Glossy interior & stone exterior)
mat_marble = bpy.data.materials.new(name="DarkGreenMarble")
mat_marble.use_nodes = True
nodes_m = mat_marble.node_tree.nodes
links_m = mat_marble.node_tree.links
nodes_m.clear()

out_m = nodes_m.new(type='ShaderNodeOutputMaterial')
principled_m = nodes_m.new(type='ShaderNodeBsdfPrincipled')

# Procedural green marble veining
tex_noise = nodes_m.new(type='ShaderNodeTexNoise')
tex_noise.inputs['Scale'].default_value = 7.0
tex_noise.inputs['Detail'].default_value = 6.0
tex_noise.inputs['Distortion'].default_value = 1.8

color_ramp = nodes_m.new(type='ShaderNodeValToRGB')
color_ramp.color_ramp.elements[0].position = 0.0
color_ramp.color_ramp.elements[0].color = (0.01, 0.045, 0.02, 1.0) # Deep dark green
color_ramp.color_ramp.elements.new(0.65)
color_ramp.color_ramp.elements[1].color = (0.025, 0.11, 0.05, 1.0) # Rich jade green
color_ramp.color_ramp.elements.new(0.88)
color_ramp.color_ramp.elements[2].color = (0.12, 0.32, 0.18, 1.0) # Subtle pale green vein

links_m.new(tex_noise.outputs['Fac'], color_ramp.inputs['Fac'])
links_m.new(color_ramp.outputs['Color'], principled_m.inputs['Base Color'])

principled_m.inputs['Roughness'].default_value = 0.08  # Highly reflective glossy surface
if 'IOR' in principled_m.inputs:
    principled_m.inputs['IOR'].default_value = 1.56

links_m.new(principled_m.outputs['BSDF'], out_m.inputs['Surface'])

# 2. Chrome Material for Faucet & Hardware
mat_chrome = bpy.data.materials.new(name="Chrome")
mat_chrome.use_nodes = True
nodes_c = mat_chrome.node_tree.nodes
links_c = mat_chrome.node_tree.links
nodes_c.clear()

out_c = nodes_c.new(type='ShaderNodeOutputMaterial')
principled_c = nodes_c.new(type='ShaderNodeBsdfPrincipled')
principled_c.inputs['Base Color'].default_value = (0.95, 0.96, 0.97, 1.0)
principled_c.inputs['Metallic'].default_value = 1.0
principled_c.inputs['Roughness'].default_value = 0.04

links_c.new(principled_c.outputs['BSDF'], out_c.inputs['Surface'])

# 3. Dark Interior Drain Material
mat_dark = bpy.data.materials.new(name="DarkMetal")
mat_dark.use_nodes = True
nodes_d = mat_dark.node_tree.nodes
links_d = mat_dark.node_tree.links
nodes_d.clear()

out_d = nodes_d.new(type='ShaderNodeOutputMaterial')
principled_d = nodes_d.new(type='ShaderNodeBsdfPrincipled')
principled_d.inputs['Base Color'].default_value = (0.04, 0.04, 0.04, 1.0)
principled_d.inputs['Roughness'].default_value = 0.4

links_d.new(principled_d.outputs['BSDF'], out_d.inputs['Surface'])

# ------------------------------------------------------------------------------
# Helper Functions for Clean Quad Topology
# ------------------------------------------------------------------------------
def create_quad_disk_verts(bm, center, radius, z_offset=0.0, grid_size=4):
    """Creates a 100% quad-based circular disk mapped from a regular grid."""
    verts_grid = []
    n = grid_size
    for j in range(n + 1):
        row = []
        v_fac = (j / n) * 2.0 - 1.0
        for i in range(n + 1):
            u_fac = (i / n) * 2.0 - 1.0
            
            if abs(u_fac) < 1e-6 and abs(v_fac) < 1e-6:
                x, y = 0.0, 0.0
            else:
                max_val = max(abs(u_fac), abs(v_fac))
                x = (u_fac / max_val) * radius * math.sqrt(u_fac**2 + v_fac**2) / (math.sqrt(2) if abs(u_fac)==abs(v_fac) else 1.0)
                y = (v_fac / max_val) * radius * math.sqrt(u_fac**2 + v_fac**2) / (math.sqrt(2) if abs(u_fac)==abs(v_fac) else 1.0)
                
            v = bm.verts.new((center[0] + x, center[1] + y, center[2] + z_offset))
            row.append(v)
        verts_grid.append(row)
        
    faces = []
    for j in range(n):
        for i in range(n):
            f = bm.faces.new((verts_grid[j][i], verts_grid[j][i+1], verts_grid[j+1][i+1], verts_grid[j+1][i]))
            faces.append(f)
            
    return verts_grid, faces

def create_quad_tube(bm, path_points, radius_func, segments=16):
    """Sweeps a circular quad ring along a sequence of 3D path points."""
    num_pts = len(path_points)
    rings = []
    
    # Calculate initial frame
    tangent = (path_points[1] - path_points[0]).normalized()
    ref_vec = Vector((1, 0, 0)) if abs(tangent.x) < 0.9 else Vector((0, 1, 0))
    normal = tangent.cross(ref_vec).normalized()
    binormal = tangent.cross(normal).normalized()
    
    for k in range(num_pts):
        pt = path_points[k]
        if k < num_pts - 1:
            t_curr = (path_points[k+1] - pt).normalized()
        else:
            t_curr = (pt - path_points[k-1]).normalized()
            
        # Rotate frame along path
        if k > 0:
            rot = tangent.rotation_difference(t_curr)
            normal = (rot @ normal).normalized()
            binormal = (rot @ binormal).normalized()
            tangent = t_curr
            
        rad = radius_func(k / (num_pts - 1))
        ring = []
        for i in range(segments):
            angle = (i / segments) * 2.0 * math.pi
            v_pos = pt + rad * (math.cos(angle) * normal + math.sin(angle) * binormal)
            ring.append(bm.verts.new(v_pos))
        rings.append(ring)
        
    faces = []
    for k in range(num_pts - 1):
        for i in range(segments):
            i_next = (i + 1) % segments
            v1 = rings[k][i]
            v2 = rings[k][i_next]
            v3 = rings[k+1][i_next]
            v4 = rings[k+1][i]
            faces.append(bm.faces.new((v1, v2, v3, v4)))
            
    return rings, faces

# ------------------------------------------------------------------------------
# 1. Sink Block & Basin Geometry Construction
# ------------------------------------------------------------------------------
mesh_sink = bpy.data.meshes.new("SinkBlock")
obj_sink = bpy.data.objects.new("SinkBlock", mesh_sink)
bpy.context.scene.collection.objects.link(obj_sink)

bm_sink = bmesh.new()

# Dimensions
nx, ny = 24, 24
width, depth, height = 0.56, 0.48, 0.16
half_w, half_d = width / 2.0, depth / 2.0
bowl_depth = 0.13

# Create top surface grid with carved basin shape
vert_grid = []
for j in range(ny + 1):
    row = []
    v_fac = (j / ny) * 2.0 - 1.0  # -1 to 1
    y = v_fac * half_d
    for i in range(nx + 1):
        u_fac = (i / nx) * 2.0 - 1.0  # -1 to 1
        x = u_fac * half_w
        
        # Superellipse metric for rounded square rim curve
        u_norm = u_fac / 0.80
        v_norm = v_fac / 0.80
        d_val = (abs(u_norm)**5 + abs(v_norm)**5)**(1.0 / 5.0)
        
        if d_val >= 1.0:
            z = 0.0
        else:
            t = 1.0 - d_val
            s = math.sin(t * math.pi / 2.0)
            z = -bowl_depth * (s ** 1.35)
            
        v = bm_sink.verts.new((x, y, z))
        row.append(v)
    vert_grid.append(row)

# Create top surface faces
top_faces = []
for j in range(ny):
    for i in range(nx):
        v1 = vert_grid[j][i]
        v2 = vert_grid[j][i+1]
        v3 = vert_grid[j+1][i+1]
        v4 = vert_grid[j+1][i]
        f = bm_sink.faces.new((v1, v2, v3, v4))
        top_faces.append(f)

# Extrude outer boundary down to build solid outer block walls
boundary_verts_top = []
# Collect boundary ring in order
for i in range(nx): boundary_verts_top.append(vert_grid[0][i])
for j in range(ny): boundary_verts_top.append(vert_grid[j][nx])
for i in range(nx, 0, -1): boundary_verts_top.append(vert_grid[ny][i])
for j in range(ny, 0, -1): boundary_verts_top.append(vert_grid[j][0])

boundary_verts_bottom = []
for v in boundary_verts_top:
    v_bot = bm_sink.verts.new((v.co.x, v.co.y, -height))
    boundary_verts_bottom.append(v_bot)

N_bnd = len(boundary_verts_top)
for k in range(N_bnd):
    k_next = (k + 1) % N_bnd
    v1 = boundary_verts_top[k]
    v2 = boundary_verts_top[k_next]
    v3 = boundary_verts_bottom[k_next]
    v4 = boundary_verts_bottom[k]
    bm_sink.faces.new((v1, v2, v3, v4))

# Bottom inset rim (thick hollow base)
bottom_inner_verts = []
for v in boundary_verts_bottom:
    v_in = bm_sink.verts.new((v.co.x * 0.85, v.co.y * 0.85, -height))
    bottom_inner_verts.append(v_in)

for k in range(N_bnd):
    k_next = (k + 1) % N_bnd
    v1 = boundary_verts_bottom[k]
    v2 = boundary_verts_bottom[k_next]
    v3 = bottom_inner_verts[k_next]
    v4 = bottom_inner_verts[k]
    bm_sink.faces.new((v1, v2, v3, v4))

# Inner bottom base cap
bottom_cap_center = bm_sink.verts.new((0, 0, -height))
for k in range(N_bnd):
    k_next = (k + 1) % N_bnd
    bm_sink.faces.new((bottom_inner_verts[k], bottom_inner_verts[k_next], bottom_cap_center))

# ------------------------------------------------------------------------------
# 2. Recessed Drain Hole in Sink Basin
# ------------------------------------------------------------------------------
# Find vertices near center of basin and form a circular drain recess
center_verts = [v for v in bm_sink.verts if (v.co.x**2 + v.co.y**2) < 0.045**2 and v.co.z < -0.10]
drain_r = 0.038
for v in center_verts:
    dist = math.sqrt(v.co.x**2 + v.co.y**2)
    if dist > 1e-4:
        factor = drain_r / dist
        v.co.x *= factor
        v.co.y *= factor
        v.co.z = -bowl_depth - 0.003

bm_sink.verts.ensure_lookup_table()
bm_sink.faces.ensure_lookup_table()

for f in bm_sink.faces:
    f.smooth = True

bm_sink.to_mesh(mesh_sink)
bm_sink.free()

# Add Bevel and Subsurf Modifiers to Sink Block
mod_bevel = obj_sink.modifiers.new(name="Bevel", type='BEVEL')
mod_bevel.width = 0.004
mod_bevel.segments = 3
mod_bevel.limit_method = 'ANGLE'
mod_bevel.angle_limit = math.radians(35)

mod_subsurf = obj_sink.modifiers.new(name="Subsurf", type='SUBSURF')
mod_subsurf.levels = 2
mod_subsurf.render_levels = 2

obj_sink.data.materials.append(mat_marble)

# ------------------------------------------------------------------------------
# 3. Chrome Drain Assembly
# ------------------------------------------------------------------------------
mesh_drain = bpy.data.meshes.new("DrainAssembly")
obj_drain = bpy.data.objects.new("DrainAssembly", mesh_drain)
bpy.context.scene.collection.objects.link(obj_drain)
bm_drain = bmesh.new()

# Outer flange ring
g_grid, g_faces = create_quad_disk_verts(bm_drain, (0, 0, 0), radius=0.036, z_offset=-bowl_depth-0.002, grid_size=4)
# Inset center for pop-up stopper disk
g_grid_top, g_faces_top = create_quad_disk_verts(bm_drain, (0, 0, 0), radius=0.024, z_offset=-bowl_depth+0.002, grid_size=4)

# Extrude stopper rim down to give depth
top_outer_ring = []
n_grid = 4
for i in range(n_grid): top_outer_ring.append(g_grid_top[0][i])
for j in range(n_grid): top_outer_ring.append(g_grid_top[j][n_grid])
for i in range(n_grid, 0, -1): top_outer_ring.append(g_grid_top[n_grid][i])
for j in range(n_grid, 0, -1): top_outer_ring.append(g_grid_top[j][0])

top_bot_ring = []
for v in top_outer_ring:
    v_b = bm_drain.verts.new((v.co.x, v.co.y, v.co.z - 0.005))
    top_bot_ring.append(v_b)

N_tr = len(top_outer_ring)
for k in range(N_tr):
    k_next = (k + 1) % N_tr
    bm_drain.faces.new((top_outer_ring[k], top_outer_ring[k_next], top_bot_ring[k_next], top_bot_ring[k]))

for f in bm_drain.faces:
    f.smooth = True

bm_drain.to_mesh(mesh_drain)
bm_drain.free()

mod_d_bevel = obj_drain.modifiers.new(name="Bevel", type='BEVEL')
mod_d_bevel.width = 0.001
mod_d_bevel.segments = 2

obj_drain.data.materials.append(mat_chrome)

# ------------------------------------------------------------------------------
# 4. Chrome Gooseneck Faucet & Single Lever Handle
# ------------------------------------------------------------------------------
faucet_x, faucet_y = -0.17, 0.165  # Back-left rim location

mesh_faucet = bpy.data.meshes.new("ChromeFaucet")
obj_faucet = bpy.data.objects.new("ChromeFaucet", mesh_faucet)
bpy.context.scene.collection.objects.link(obj_faucet)
bm_faucet = bmesh.new()

# A. Mounting Escutcheon Collar / Base Flange
collar_grid_bot, _ = create_quad_disk_verts(bm_faucet, (faucet_x, faucet_y, 0), radius=0.028, z_offset=0.0, grid_size=4)
collar_grid_top, _ = create_quad_disk_verts(bm_faucet, (faucet_x, faucet_y, 0), radius=0.024, z_offset=0.014, grid_size=4)

c_ring_bot = []
c_ring_top = []
for i in range(4): c_ring_bot.append(collar_grid_bot[0][i]); c_ring_top.append(collar_grid_top[0][i])
for j in range(4): c_ring_bot.append(collar_grid_bot[j][4]); c_ring_top.append(collar_grid_top[j][4])
for i in range(4, 0, -1): c_ring_bot.append(collar_grid_bot[4][i]); c_ring_top.append(collar_grid_top[4][i])
for j in range(4, 0, -1): c_ring_bot.append(collar_grid_bot[j][0]); c_ring_top.append(collar_grid_top[j][0])

for k in range(16):
    k_next = (k + 1) % 16
    bm_faucet.faces.new((c_ring_bot[k], c_ring_bot[k_next], c_ring_top[k_next], c_ring_top[k]))

# B. Main Gooseneck Spout Tube
path_pts = []
num_path_steps = 36
for s in range(num_path_steps + 1):
    t = s / num_path_steps
    # Smooth curved spine path from base rising up and arching into basin center
    px = faucet_x + 0.10 * (3 * t**2 - 2 * t**3)
    py = faucet_y - 0.145 * (3 * t**2 - 2 * t**3)
    
    # Arch height profile
    pz = 0.014 + 0.42 * t - 0.26 * (t ** 1.7)
    if t > 0.65:
        drop = (t - 0.65) / 0.35
        pz -= 0.065 * (drop ** 2)
        
    path_pts.append(Vector((px, py, pz)))

def spout_radius(t):
    if t > 0.92:
        # Flared aerator nozzle ring at tip
        return 0.010 + 0.003 * math.sin((t - 0.92) / 0.08 * math.pi)
    return 0.0105 - 0.0015 * t  # Sleek taper

spout_rings, spout_faces = create_quad_tube(bm_faucet, path_pts, spout_radius, segments=16)

# Cap nozzle opening inwards (quad recessed aerator tip)
nozzle_end_ring = spout_rings[-1]
nozzle_center = sum((v.co for v in nozzle_end_ring), Vector()) / len(nozzle_end_ring)
aerator_verts = []
for v in nozzle_end_ring:
    v_in = bm_faucet.verts.new(v.co + (nozzle_center - v.co) * 0.35 + Vector((0, 0, 0.004)))
    aerator_verts.append(v_in)

for i in range(16):
    i_next = (i + 1) % 16
    bm_faucet.faces.new((nozzle_end_ring[i], nozzle_end_ring[i_next], aerator_verts[i_next], aerator_verts[i]))

# Recessed aerator cap face
aerator_center_v = bm_faucet.verts.new(nozzle_center + Vector((0, 0, 0.004)))
for i in range(16):
    i_next = (i + 1) % 16
    bm_faucet.faces.new((aerator_verts[i], aerator_verts[i_next], aerator_center_v))

# C. Single Lever Handle (Mounted on right side of stem base)
handle_base_center = Vector((faucet_x + 0.012, faucet_y - 0.005, 0.055))
handle_dir = Vector((0.7, -0.4, 0.55)).normalized()  # Angled upwards & right

handle_pts = [
    handle_base_center,
    handle_base_center + handle_dir * 0.018,  # Stub connector
    handle_base_center + handle_dir * 0.025,  # Hub joint
    handle_base_center + handle_dir * 0.100   # Lever tip
]

def handle_radius(t):
    if t < 0.2:
        return 0.0075
    elif t < 0.35:
        return 0.009  # Hub bulge
    else:
        return 0.005 - 0.0025 * ((t - 0.35) / 0.65)  # Sleek tapered rod

handle_rings, _ = create_quad_tube(bm_faucet, handle_pts, handle_radius, segments=12)

# Cap tip of lever handle
handle_tip_ring = handle_rings[-1]
handle_tip_center = sum((v.co for v in handle_tip_ring), Vector()) / len(handle_tip_ring)
handle_tip_v = bm_faucet.verts.new(handle_tip_center + handle_dir * 0.003)
for i in range(12):
    i_next = (i + 1) % 12
    bm_faucet.faces.new((handle_tip_ring[i], handle_tip_ring[i_next], handle_tip_v))

for f in bm_faucet.faces:
    f.smooth = True

bm_faucet.to_mesh(mesh_faucet)
bm_faucet.free()

mod_f_bevel = obj_faucet.modifiers.new(name="Bevel", type='BEVEL')
mod_f_bevel.width = 0.0012
mod_f_bevel.segments = 2
mod_f_bevel.limit_method = 'ANGLE'

mod_f_subsurf = obj_faucet.modifiers.new(name="Subsurf", type='SUBSURF')
mod_f_subsurf.levels = 1

obj_faucet.data.materials.append(mat_chrome)

# ------------------------------------------------------------------------------
# Final Scene Assembly & Hierarchy
# ------------------------------------------------------------------------------
# Parent drain and faucet to main sink block
obj_drain.parent = obj_sink
obj_faucet.parent = obj_sink

# Ensure scene update
bpy.context.view_layer.update()
