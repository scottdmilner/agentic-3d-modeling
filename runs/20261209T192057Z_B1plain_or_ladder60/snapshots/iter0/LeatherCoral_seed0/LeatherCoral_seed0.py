import math
import random
import bmesh
import bpy
from mathutils import Vector, Quaternion, Matrix

# Clear default scene completely
bpy.ops.wm.read_factory_settings(use_empty=True)

for obj in list(bpy.data.objects):
    bpy.data.objects.remove(obj, do_unlink=True)
for mesh in list(bpy.data.meshes):
    bpy.data.meshes.remove(mesh, do_unlink=True)
for mat in list(bpy.data.materials):
    bpy.data.materials.remove(mat, do_unlink=True)

# Set random seed for reproducible organic variation
random.seed(42)

# --- Mesh Generation Setup ---
N_SEC = 90       # Angular resolution
N_RINGS = 70     # Radial/profile resolution

def get_radial_margin(theta):
    """Calculates irregular circular footprint radius for a given angle."""
    r = 1.65
    r += 0.22 * math.sin(3.0 * theta + 0.3)
    r += 0.16 * math.sin(5.0 * theta + 1.2)
    r += 0.09 * math.cos(7.0 * theta)
    r += 0.05 * math.sin(11.0 * theta)
    return max(0.8, r)

verts = []
ring_indices = []

# --- 1. Base Coral Geometry Generation ---

# Ring 0: Spire tip
verts.append(Vector((0.04, 0.02, 0.88)))
spire_tip_idx = 0

for i in range(1, N_RINGS):
    ring_idx_map = []
    
    for j in range(N_SEC):
        theta = (j / N_SEC) * 2.0 * math.pi
        r_edge = get_radial_margin(theta)
        
        # Macro lobed fold waves (7 primary radiating lobes)
        n_lobes = 7
        lobe_wave = math.sin(n_lobes * theta + 0.45 * math.sin(3.0 * theta))
        ruffle_wave = 0.35 * math.sin(21.0 * theta) + 0.20 * math.cos(14.0 * theta)
        
        if i <= 12:
            # Zone 1: Central Spire
            t = i / 12.0
            r = 0.24 * (t ** 1.1)
            
            spire_tilt_x = 0.04 * ((1.0 - t) ** 1.8)
            spire_tilt_y = 0.02 * ((1.0 - t) ** 1.8)
            
            x = r * math.cos(theta) + spire_tilt_x
            y = r * math.sin(theta) + spire_tilt_y
            z = 0.88 - 0.58 * (t ** 1.8) + 0.02 * math.sin(6.0 * theta) * (1.0 - t)
            
        elif i <= 42:
            # Zone 2: Capitulum Top Surface (Fleshy Lobes)
            u = (i - 12) / 30.0  # 0.0 to 1.0
            r = 0.24 + u * (r_edge - 0.24)
            
            z_base = 0.30 - 0.16 * u
            amp_lobe = 0.26 * (u ** 1.3) * (1.15 - 0.25 * u)
            z_lobe = amp_lobe * lobe_wave
            
            amp_ruffle = 0.05 * (u ** 2)
            z_ruffle = amp_ruffle * ruffle_wave
            z_noise = 0.02 * math.sin(7.0 * u * math.pi) * math.cos(5.0 * theta)
            
            z = z_base + z_lobe + z_ruffle + z_noise
            
            xy_disp = 0.05 * (u ** 2) * lobe_wave
            x = r * math.cos(theta) + xy_disp * math.sin(theta)
            y = r * math.sin(theta) - xy_disp * math.cos(theta)
            
        elif i <= 50:
            # Zone 3: Outer Margin Curve (Drooping Edge)
            v = (i - 42) / 8.0
            alpha = v * (math.pi / 2.0)
            
            r_top = r_edge
            z_top = (0.30 - 0.16) + 0.26 * 0.9 * lobe_wave + 0.05 * ruffle_wave
            
            r = r_top - 0.10 * (1.0 - math.cos(alpha))
            z = z_top - 0.22 * math.sin(alpha)
            
            x = r * math.cos(theta)
            y = r * math.sin(theta)
            
        elif i <= 62:
            # Zone 4: Cap Underside
            w = (i - 50) / 12.0
            r_start = r_edge - 0.10
            r_stalk = 0.45 + 0.04 * math.sin(3.0 * theta)
            
            r = r_start * (1.0 - w) + r_stalk * w
            
            z_start = (0.30 - 0.16) + 0.26 * 0.9 * lobe_wave - 0.22
            z_stalk_top = 0.06
            
            z = z_start * (1.0 - w) + z_stalk_top * w - 0.06 * math.sin(math.pi * w)
            
            x = r * math.cos(theta)
            y = r * math.sin(theta)
            
        else:
            # Zone 5: Stalk / Base
            s = (i - 62) / 6.0
            r_stalk = 0.45 + 0.04 * math.sin(3.0 * theta)
            r_base = 0.52 + 0.05 * math.cos(4.0 * theta)
            
            r = r_stalk * (1.0 - s) + r_base * s
            z = 0.06 * (1.0 - s)
            
            x = r * math.cos(theta)
            y = r * math.sin(theta)

        idx = len(verts)
        verts.append(Vector((x, y, z)))
        ring_idx_map.append(idx)
        
    ring_indices.append(ring_idx_map)

# Bottom Base Center
base_tip_idx = len(verts)
verts.append(Vector((0.0, 0.0, 0.0)))

# --- Face Topology Construction ---
faces = []

# Spire Top Triangles
for j in range(N_SEC):
    jn = (j + 1) % N_SEC
    faces.append((spire_tip_idx, ring_indices[0][j], ring_indices[0][jn]))

# Body Quad Strip
for i in range(len(ring_indices) - 1):
    r_curr = ring_indices[i]
    r_next = ring_indices[i + 1]
    for j in range(N_SEC):
        jn = (j + 1) % N_SEC
        faces.append((r_curr[j], r_next[j], r_next[jn], r_curr[jn]))

# Base Bottom Triangles
last_ring = ring_indices[-1]
for j in range(N_SEC):
    jn = (j + 1) % N_SEC
    faces.append((base_tip_idx, last_ring[jn], last_ring[j]))

mesh_data = bpy.data.meshes.new("LeatherCoralMesh")
mesh_data.from_pydata(verts, [], faces)
mesh_data.update()

coral_obj = bpy.data.objects.new("LeatherCoral", mesh_data)
bpy.context.collection.objects.link(coral_obj)

for poly in mesh_data.polygons:
    poly.use_smooth = True


# --- 2. Granular Polyp Scattering (Micro Geometry) ---

def build_polyp_template():
    """Builds template geometry for a star-shaped 8-tentacled soft coral polyp."""
    p_verts = []
    p_faces = []
    
    p_verts.append(Vector((0.0, 0.0, 0.016)))  # Center top / mouth
    p_verts.append(Vector((0.0, 0.0, 0.000)))  # Base center
    
    n_t = 8
    r_base = 0.005
    r_tip = 0.012
    for k in range(n_t):
        ang = k * 2.0 * math.pi / n_t
        xb = r_base * math.cos(ang)
        yb = r_base * math.sin(ang)
        p_verts.append(Vector((xb, yb, 0.004)))
        
        xt = r_tip * math.cos(ang)
        yt = r_tip * math.sin(ang)
        p_verts.append(Vector((xt, yt, 0.011)))

    for k in range(n_t):
        kn = (k + 1) % n_t
        b_curr = 2 + k * 2
        t_curr = 3 + k * 2
        b_next = 2 + kn * 2
        
        p_faces.append((0, t_curr, b_curr))
        p_faces.append((0, b_curr, b_next))
        p_faces.append((1, b_next, b_curr))
        
    return p_verts, p_faces

p_verts_tpl, p_faces_tpl = build_polyp_template()

bm = bmesh.new()
bm.from_mesh(mesh_data)
bm.faces.ensure_lookup_table()

polyps_bm = bmesh.new()
up_vector = Vector((0, 0, 1))

# Scatter polyps over upper surface
for face in bm.faces:
    f_center = face.calc_center_median()
    if face.normal.z > 0.15 and f_center.z > 0.03:
        area = face.calc_area()
        num_polyps = int(area * 1400) + random.choice([0, 1])
        
        v_coords = [v.co for v in face.verts]
        if len(v_coords) < 3:
            continue
            
        for _ in range(num_polyps):
            r1 = math.sqrt(random.random())
            r2 = random.random()
            p_pos = (1 - r1) * v_coords[0] + (r1 * (1 - r2)) * v_coords[1] + (r1 * r2) * v_coords[2]
            
            p_norm = face.normal.normalized()
            rot_align = up_vector.rotation_difference(p_norm)
            rot_azimuth = Quaternion(p_norm, random.uniform(0, 2.0 * math.pi))
            tot_rot = rot_azimuth @ rot_align
            scale = random.uniform(0.6, 1.2)
            
            pv_map = {}
            for idx, pv in enumerate(p_verts_tpl):
                tf_v = p_pos + tot_rot @ (pv * scale)
                pv_map[idx] = polyps_bm.verts.new(tf_v)
                
            for pf in p_faces_tpl:
                try:
                    polyps_bm.faces.new([pv_map[i] for i in pf])
                except ValueError:
                    pass

polyps_mesh_data = bpy.data.meshes.new("CoralPolypsMesh")
polyps_bm.to_mesh(polyps_mesh_data)
polyps_bm.free()
bm.free()

polyps_obj = bpy.data.objects.new("CoralPolyps", polyps_mesh_data)
bpy.context.collection.objects.link(polyps_obj)

for p_face in polyps_mesh_data.polygons:
    p_face.use_smooth = True

# Join coral body and polyps into a single unified mesh object
bpy.ops.object.select_all(action='DESELECT')
coral_obj.select_set(True)
polyps_obj.select_set(True)
bpy.context.view_layer.objects.active = coral_obj
bpy.ops.object.join()


# --- 3. Modifiers ---

subsurf = coral_obj.modifiers.new(name="Subdivision", type='SUBSURF')
subsurf.levels = 1
subsurf.render_levels = 2


# --- 4. Procedural Material Setup ---

mat = bpy.data.materials.new(name="LeatherCoralMaterial")
mat.use_nodes = True
nodes = mat.node_tree.nodes
links = mat.node_tree.links

nodes.clear()

node_output = nodes.new(type='ShaderNodeOutputMaterial')

node_bsdf = nodes.new(type='ShaderNodeBsdfPrincipled')
node_bsdf.inputs['Roughness'].default_value = 0.88

# Color Noise (Sandy brown with olive green variation)
node_noise_col = nodes.new(type='ShaderNodeTexNoise')
node_noise_col.inputs['Scale'].default_value = 5.0
node_noise_col.inputs['Detail'].default_value = 5.0
node_noise_col.inputs['Roughness'].default_value = 0.65

node_ramp = nodes.new(type='ShaderNodeValToRGB')
cr = node_ramp.color_ramp
cr.interpolation = 'LINEAR'

# Color Stops
cr.elements[0].position = 0.15
cr.elements[0].color = (0.55, 0.42, 0.25, 1.0)  # Warm Sandy Brown

cr.elements.new(0.48)
cr.elements[1].position = 0.48
cr.elements[1].color = (0.28, 0.36, 0.16, 1.0)  # Living Olive Green

cr.elements.new(0.80)
cr.elements[2].position = 0.80
cr.elements[2].color = (0.68, 0.58, 0.40, 1.0)  # Pale Buff / Tan

# High-Frequency Micro Noise for Rough Granular Surface
node_bump_noise = nodes.new(type='ShaderNodeTexNoise')
node_bump_noise.inputs['Scale'].default_value = 55.0
node_bump_noise.inputs['Detail'].default_value = 8.0

node_bump = nodes.new(type='ShaderNodeBump')
node_bump.inputs['Strength'].default_value = 0.40
node_bump.inputs['Distance'].default_value = 0.012

# Link Material Graph
links.new(node_noise_col.outputs['Factor'], node_ramp.inputs['Fac'])
links.new(node_ramp.outputs['Color'], node_bsdf.inputs['Base Color'])

links.new(node_bump_noise.outputs['Factor'], node_bump.inputs['Height'])
links.new(node_bump.outputs['Normal'], node_bsdf.inputs['Normal'])

links.new(node_bsdf.outputs['BSDF'], node_output.inputs['Surface'])

# Assign Material to Final Coral Mesh
coral_obj.data.materials.append(mat)

# Ensure object position is perfectly centered at origin
coral_obj.location = (0.0, 0.0, 0.0)