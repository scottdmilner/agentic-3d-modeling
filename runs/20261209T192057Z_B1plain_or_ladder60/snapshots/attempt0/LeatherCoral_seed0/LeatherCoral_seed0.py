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

# Profile ring allocation:
# Ring 0: Spire tip (1 vertex)
# Ring 1..12: Central spire sides
# Ring 13..42: Capitulum top surface (broad undulating lobes)
# Ring 43..50: Outer margin curve (drooping fleshy edge)
# Ring 51..62: Cap underside sloping inward
# Ring 63..68: Central trunk/stalk
# Ring 69: Stalk bottom base center (1 vertex)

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

# --- 1. Vertex Generation ---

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
            
            # Spire tilt and organic taper
            spire_tilt_x = 0.04 * ((1.0 - t) ** 1.8)
            spire_tilt_y = 0.02 * ((1.0 - t) ** 1.8)
            
            x = r * math.cos(theta) + spire_tilt_x
            y = r * math.sin(theta) + spire_tilt_y
            z = 0.88 - 0.58 * (t ** 1.8) + 0.02 * math.sin(6.0 * theta) * (1.0 - t)
            
        elif i <= 42:
            # Zone 2: Capitulum Top Surface (Fleshy Lobes)
            u = (i - 12) / 30.0  # 0.0 to 1.0
            r = 0.24 + u * (r_edge - 0.24)
            
            # Dish profile height
            z_base = 0.30 - 0.16 * u
            
            # Lobe elevation increases outwards
            amp_lobe = 0.26 * (u ** 1.3) * (1.15 - 0.25 * u)
            z_lobe = amp_lobe * lobe_wave
            
            # Surface micro-ruffles and organic noise
            amp_ruffle = 0.05 * (u ** 2)
            z_ruffle = amp_ruffle * ruffle_wave
            z_noise = 0.02 * math.sin(7.0 * u * math.pi) * math.cos(5.0 * theta)
            
            z = z_base + z_lobe + z_ruffle + z_noise
            
            # XY fold ruffling along perimeter
            xy_disp = 0.05 * (u ** 2) * lobe_wave
            x = r * math.cos(theta) + xy_disp * math.sin(theta)
            y = r * math.sin(theta) - xy_disp * math.cos(theta)
            
        elif i <= 50:
            # Zone 3: Outer Margin Curve (Drooping Edge)
            v = (i - 42) / 8.0
            alpha = v * (math.pi / 2.0)
            
            # Obtain edge coords from end of Zone 2
            u = 1.0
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
            
            # Concave underside sweep
            z = z_start * (1.0 - w) + z_stalk_top * w - 0.06 * math.sin(math.pi * w)
            
            x = r * math.cos(theta)
            y = r * math.sin(theta)
            
        else:
            # Zone 5: Stalk / Central Column
            s = (i - 62) / 6.0
            r_stalk = 0.45 + 0.04 * math.sin(3.0 * theta)
            r_base = 0.52 + 0.05 * math.cos(4.0 * theta)  # Flare out at ground
            
            r = r_stalk * (1.0 - s) + r_base * s
            z = 0.06 * (1.0 - s)
            
            x = r * math.cos(theta)
            y = r * math.sin(theta)

        idx = len(verts)
        verts.append(Vector((x, y, z)))
        ring_idx_map.append(idx)
        
    ring_indices.append(ring_idx_map)

# Ring 69: Bottom Base Center
base_tip_idx = len(verts)
verts.append(Vector((0.0, 0.0, 0.0)))


# --- 2. Face Topology Construction ---

faces = []

# Spire Top Triangles (Ring 0 to Ring 1)
for j in range(N_SEC):
    jn = (j + 1) % N_SEC
    faces.append((spire_tip_idx, ring_indices[0][j], ring_indices[0][jn]))

# Body Quad Strip (Ring 1 to Ring 68)
for i in range(len(ring_indices) - 1):
    r_curr = ring_indices[i]
    r_next = ring_indices[i + 1]
    for j in range(N_SEC):
        jn = (j + 1) % N_SEC
        faces.append((r_curr[j], r_next[j], r_next[jn], r_curr[jn]))

# Base Bottom Triangles (Ring 68 to Ring 69)
last_ring = ring_indices[-1]
for j in range(N_SEC):
    jn = (j + 1) % N_SEC
    faces.append((base_tip_idx, last_ring[jn], last_ring[j]))

# Create Main Mesh Object
mesh_data = bpy.data.meshes.new("LeatherCoralMesh")
mesh_data.from_pydata(verts, [], faces)
mesh_data.update()

coral_obj = bpy.data.objects.new("LeatherCoral", mesh_data)
bpy.context.collection.objects.link(coral_obj)

# Set smooth shading
for poly in mesh_data.polygons:
    poly.use_smooth = True


# --- 3. Granular Polyps Generation (Micro Geometry) ---

def build_polyp_mesh():
    """Builds template geometry for an 8-tentacled soft coral polyp."""
    p_verts = []
    p_faces = []
    
    n_p = 8
    r_stem = 0.007
    h_stem = 0.020
    
    # Stem base ring (0..7)
    for k in range(n_p):
        a = k * 2.0 * math.pi / n_p
        p_verts.append(Vector((r_stem * math.cos(a), r_stem * math.sin(a), 0.0)))
        
    # Stem top ring (8..15)
    for k in range(n_p):
        a = k * 2.0 * math.pi / n_p
        p_verts.append(Vector((r_stem * math.cos(a), r_stem * math.sin(a), h_stem)))
        
    # Stem quads
    for k in range(n_p):
        kn = (k + 1) % n_p
        p_faces.append((k, kn, kn + n_p, k + n_p))
        
    # 8 Radiating Tentacle Tips (16..23)
    r_tentacle = 0.017
    for k in range(n_p):
        a = k * 2.0 * math.pi / n_p
        t_tip = Vector((r_tentacle * math.cos(a), r_tentacle * math.sin(a), h_stem - 0.002))
        tip_idx = len(p_verts)
        p_verts.append(t_tip)
        
        kn = (k + 1) % n_p
        p_faces.append((k + n_p, kn + n_p, tip_idx))
        
    # Central mouth vertex
    mouth_idx = len(p_verts)
    p_verts.append(Vector((0.0, 0.0, h_stem - 0.003)))
    
    for k in range(n_p):
        kn = (k + 1) % n_p
        p_faces.append((kn + n_p, k + n_p, mouth_idx))
        
    return p_verts, p_faces

polyp_v_template, polyp_f_template = build_polyp_mesh()

# Scatter polyps over upper surface using BMesh
bm = bmesh.new()
bm.from_mesh(mesh_data)
bm.faces.ensure_lookup_table()

polyps_bm = bmesh.new()

# Candidate faces for polyps (Top cap & spire faces)
up_vector = Vector((0, 0, 1))

for face in bm.faces:
    # Check if face normal points upward and is in the top section
    if face.normal.z > 0.15 and face.center.z > 0.05:
        face_area = face.calc_area()
        # Number of polyps based on face area
        num_polyps = int(face_area * 3500) + random.choice([0, 1, 1])
        
        for _ in range(num_polyps):
            # Calculate barycentric sample on face
            v_coords = [v.co for v in face.verts]
            if len(v_coords) < 3:
                continue
                
            r1 = math.sqrt(random.random())
            r2 = random.random()
            
            p_pos = (1 - r1) * v_coords[0] + (r1 * (1 - r2)) * v_coords[1] + (r1 * r2) * v_coords[2]
            p_norm = face.normal.normalized()
            
            # Align polyp to face normal with random rotation and scale
            rot_align = up_vector.rotation_difference(p_norm)
            rot_azimuth = Quaternion(p_norm, random.uniform(0, 2.0 * math.pi))
            tot_rot = rot_azimuth @ rot_align
            scale = random.uniform(0.7, 1.3)
            
            # Append transformed polyp vertices & faces to polyps_bm
            pv_map = {}
            for idx, pv in enumerate(polyp_v_template):
                transformed_v = p_pos + tot_rot @ (pv * scale)
                bm_v = polyps_bm.verts.new(transformed_v)
                pv_map[idx] = bm_v
                
            for pf in polyp_f_template:
                try:
                    polyps_bm.faces.new([pv_map[i] for i in pf])
                except ValueError:
                    pass  # Skip duplicate faces if any

# Merge polyps bmesh into a secondary mesh and join with main coral
polyps_mesh_data = bpy.data.meshes.new("PolypsMesh")
polyps_bm.to_mesh(polyps_mesh_data)
polyps_bm.free()
bm.free()

polyps_obj = bpy.data.objects.new("CoralPolyps", polyps_mesh_data)
bpy.context.collection.objects.link(polyps_obj)

for p_face in polyps_mesh_data.polygons:
    p_face.use_smooth = True

# Join Main Coral Body and Polyps into single final object
bpy.ops.object.select_all(action='DESELECT')
coral_obj.select_set(True)
polyps_obj.select_set(True)
bpy.context.view_layer.objects.active = coral_obj
bpy.ops.object.join()


# --- 4. Modifiers Setup ---

# Subdivision Surface Modifier for smooth organic curves
subsurf = coral_obj.modifiers.new(name="Subdivision", type='SUBSURF')
subsurf.levels = 2
subsurf.render_levels = 2


# --- 5. Procedural Material Setup ---

mat = bpy.data.materials.new(name="LeatherCoralMaterial")
mat.use_nodes = True
nodes = mat.node_tree.nodes
links = mat.node_tree.links

nodes.clear()

# Output Node
node_output = nodes.new(type='ShaderNodeOutputMaterial')

# Principled BSDF Node
node_bsdf = nodes.new(type='ShaderNodeBsdfPrincipled')
node_bsdf.inputs['Roughness'].default_value = 0.85

# Primary Noise Texture for Organic Color Variation
node_noise_col = nodes.new(type='ShaderNodeTexNoise')
node_noise_col.inputs['Scale'].default_value = 6.0
node_noise_col.inputs['Detail'].default_value = 4.0
node_noise_col.inputs['Roughness'].default_value = 0.60

# ColorRamp (Warm Sandy Brown with Olive Green Tones)
node_ramp = nodes.new(type='ShaderNodeValToRGB')
cr = node_ramp.color_ramp
cr.interpolation = 'LINEAR'

# Color Stops
cr.elements[0].position = 0.20
cr.elements[0].color = (0.62, 0.46, 0.27, 1.0)  # Sandy Warm Brown

cr.elements.new(0.50)
cr.elements[1].position = 0.50
cr.elements[1].color = (0.33, 0.42, 0.18, 1.0)  # Living Olive Green

cr.elements.new(0.80)
cr.elements[2].position = 0.80
cr.elements[2].color = (0.76, 0.68, 0.50, 1.0)  # Pale Buff / Light Tan

# High-Frequency Micro Noise for Granular Skin Bump
node_bump_noise = nodes.new(type='ShaderNodeTexNoise')
node_bump_noise.inputs['Scale'].default_value = 45.0
node_bump_noise.inputs['Detail'].default_value = 8.0

node_bump = nodes.new(type='ShaderNodeBump')
node_bump.inputs['Strength'].default_value = 0.35
node_bump.inputs['Distance'].default_value = 0.015

# Connect Shader Nodes
links.new(node_noise_col.outputs['Factor'], node_ramp.inputs['Fac'])
links.new(node_ramp.outputs['Color'], node_bsdf.inputs['Base Color'])

links.new(node_bump_noise.outputs['Factor'], node_bump.inputs['Height'])
links.new(node_bump.outputs['Normal'], node_bsdf.inputs['Normal'])

links.new(node_bsdf.outputs['BSDF'], node_output.inputs['Surface'])

# Assign Material to Object
coral_obj.data.materials.append(mat)

# Ensure object is centered at origin
coral_obj.location = (0.0, 0.0, 0.0)