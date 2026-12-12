import math
import random
import bmesh
import bpy
from mathutils import Matrix, Quaternion, Vector

# ==============================================================================
# CLEAR EXISTING SCENE
# ==============================================================================
bpy.ops.object.select_all(action='SELECT')
bpy.ops.object.delete()

for mesh in bpy.data.meshes:
    bpy.data.meshes.remove(mesh)
for mat in bpy.data.materials:
    bpy.data.materials.remove(mat)

random.seed(42)

# ==============================================================================
# STAR POLYP GEOMETRY & COLOR DATA GENERATOR
# ==============================================================================
def generate_star_polyp_data(num_rays=12, outer_radius=0.10, height=0.04):
    """
    Generates parametric vertex positions, face indices, and vertex colors 
    for a starburst / chrysanthemum coral polyp with a central cup, elevated
    calyx ring, and radiating septal tentacle rays.
    """
    n_radial = num_rays * 4
    n_rings = 7
    radii = [0.0, 0.018, 0.038, 0.058, 0.078, 0.095, outer_radius]
    base_z = [-height * 0.5, -height * 0.3, height * 0.7, height * 1.0, height * 0.4, height * 0.1, 0.0]
    
    verts = []
    
    # Ring 0: Center cup depression (dark brown base tone)
    verts.append((Vector((0.0, 0.0, base_z[0])), (0.38, 0.26, 0.18, 1.0)))
    
    for r_idx in range(1, n_rings):
        r_base = radii[r_idx]
        z_base = base_z[r_idx]
        
        for i in range(n_radial):
            angle = 2.0 * math.pi * i / n_radial
            
            # Starburst modulation: primary rays and secondary sub-rays
            star_mod = (0.65 * math.cos(num_rays * angle) + 
                        0.35 * math.cos(num_rays * 2 * angle))
            
            if 2 <= r_idx <= 4:
                r_eff = r_base * (1.0 + 0.30 * star_mod)
                z_eff = z_base + (height * 0.4) * max(0.0, star_mod)
            elif r_idx == 5:
                r_eff = r_base * (1.0 + 0.15 * star_mod)
                z_eff = z_base + (height * 0.15) * max(0.0, star_mod)
            else:
                r_eff = r_base
                z_eff = z_base
                
            x = r_eff * math.cos(angle)
            y = r_eff * math.sin(angle)
            
            # Color gradient: dark cup interior -> pale cream/white star tips -> sandy beige base
            if r_idx == 1:
                col = (0.42, 0.30, 0.20, 1.0)
            elif 2 <= r_idx <= 4:
                t = max(0.0, min(1.0, (star_mod + 1.0) / 2.0))
                col = (
                    0.75 + 0.23 * t,  # R: 0.75 to 0.98
                    0.68 + 0.27 * t,  # G: 0.68 to 0.95
                    0.54 + 0.34 * t,  # B: 0.54 to 0.88
                    1.0
                )
            elif r_idx == 5:
                col = (0.83, 0.73, 0.58, 1.0)
            else:
                col = (0.78, 0.67, 0.52, 1.0)
                
            verts.append((Vector((x, y, z_eff)), col))
            
    faces = []
    # Center fan
    for i in range(n_radial):
        i_next = (i + 1) % n_radial
        faces.append([0, 1 + i, 1 + i_next])
        
    # Concentric quad rings
    for r_idx in range(1, n_rings - 1):
        start1 = 1 + (r_idx - 1) * n_radial
        start2 = 1 + r_idx * n_radial
        for i in range(n_radial):
            i_next = (i + 1) % n_radial
            v1 = start1 + i
            v2 = start1 + i_next
            v3 = start2 + i_next
            v4 = start2 + i
            faces.append([v1, v2, v3, v4])
            
    return verts, faces

# Pre-generate polyp variants
polyp_prototypes = [
    generate_star_polyp_data(num_rays=12, outer_radius=0.105, height=0.042),
    generate_star_polyp_data(num_rays=14, outer_radius=0.098, height=0.038),
    generate_star_polyp_data(num_rays=10, outer_radius=0.110, height=0.045),
]

# ==============================================================================
# BASE BOULDER DOME MESH GENERATION
# ==============================================================================
def organic_noise(co):
    x, y, z = co.x * 1.1, co.y * 1.1, co.z * 1.1
    n1 = (math.sin(x * 1.4 + y * 0.9) + math.cos(y * 1.2 - z * 1.1) + math.sin(z * 1.6 + x * 0.8)) * 0.14
    n2 = (math.sin(x * 2.8 - y * 2.2) + math.cos(y * 2.5 + z * 3.1)) * 0.05
    n3 = (math.sin(x * 5.2 + z * 4.1)) * 0.02
    return n1 + n2 + n3

bm_dome = bmesh.new()
bmesh.ops.create_icosphere(bm_dome, subdivisions=5, radius=1.0)

# Scale into rounded boulder shape
rx, ry, rz = 1.65, 1.50, 1.15

for v in bm_dome.verts:
    v.co.x *= rx
    v.co.y *= ry
    v.co.z *= rz
    v.co.z += rz * 0.85

    disp = organic_noise(v.co)
    v.co += v.co.normalized() * disp

    # Flatten base at ground contact
    if v.co.z < 0.15:
        blend = max(0.0, v.co.z / 0.15)
        v.co.z = v.co.z * (blend ** 2)

bm_dome.normal_update()

# ==============================================================================
# DENSE POISSON SURFACE SAMPLING ACROSS ENTIRE DOME DOWN TO FLAT BASE
# ==============================================================================
candidate_points = []
for f in bm_dome.faces:
    norm = f.normal.copy()
    # Skip only bottom-facing flat ground faces (normal pointing straight down)
    if norm.z <= -0.60:
        continue

    verts = [v.co for v in f.verts]
    if len(verts) >= 3:
        v0, v1, v2 = verts[0], verts[1], verts[2]
        center = f.calc_center_median()
        if center.z > 0.005:
            candidate_points.append((center, norm))
        
        # Additional surface samples per face to ensure dense, complete coverage on lower sides
        for _ in range(2):
            u = random.random()
            v = random.random()
            if u + v > 1.0:
                u = 1.0 - u
                v = 1.0 - v
            p = v0 + u * (v1 - v0) + v * (v2 - v0)
            if p.z > 0.005:
                candidate_points.append((p, norm))

random.shuffle(candidate_points)

min_distance = 0.125
cell_size = min_distance
grid = {}
placed_positions = []
polyp_instances = []

def get_cell(p):
    return (int(math.floor(p.x / cell_size)), 
            int(math.floor(p.y / cell_size)), 
            int(math.floor(p.z / cell_size)))

for pos, norm in candidate_points:
    cell = get_cell(pos)
    too_close = False
    
    for dx in (-1, 0, 1):
        for dy in (-1, 0, 1):
            for dz in (-1, 0, 1):
                neighbor_cell = (cell[0] + dx, cell[1] + dy, cell[2] + dz)
                if neighbor_cell in grid:
                    for p in grid[neighbor_cell]:
                        if (pos - p).length < min_distance:
                            too_close = True
                            break
                if too_close:
                    break
            if too_close:
                break
        if too_close:
            break
            
    if not too_close:
        if cell not in grid:
            grid[cell] = []
        grid[cell].append(pos)
        placed_positions.append(pos)
        
        up = Vector((0.0, 0.0, 1.0))
        rot_q = up.rotation_difference(norm)
        yaw_q = Quaternion(norm, random.uniform(0.0, 2.0 * math.pi))
        final_rot = yaw_q @ rot_q
        
        s = random.uniform(0.88, 1.12)
        proto_idx = random.randint(0, len(polyp_prototypes) - 1)
        polyp_instances.append((pos, final_rot, s, proto_idx))

# ==============================================================================
# COMBINE DOME & POLYPS INTO SINGLE MASTER BMESH
# ==============================================================================
master_bm = bmesh.new()
color_layer = master_bm.loops.layers.color.new("Color")

# 1. Add base dome geometry to master BMesh
v_map_dome = {}
for v in bm_dome.verts:
    micro = (math.sin(v.co.x * 35.0) * math.cos(v.co.y * 35.0) + math.sin(v.co.z * 40.0)) * 0.003
    co = v.co + v.normal * micro
    new_v = master_bm.verts.new(co)
    v_map_dome[v] = new_v

for f in bm_dome.faces:
    new_face = master_bm.faces.new([v_map_dome[v] for v in f.verts])
    new_face.smooth = True
    for loop in new_face.loops:
        v_co = loop.vert.co
        n_val = (math.sin(v_co.x * 12.0) + math.cos(v_co.y * 12.0)) * 0.02
        r = min(1.0, max(0.0, 0.80 + n_val))
        g = min(1.0, max(0.0, 0.70 + n_val))
        b = min(1.0, max(0.0, 0.55 + n_val))
        loop[color_layer] = (r, g, b, 1.0)

# 2. Add polyp instances to master BMesh
for loc, rot, scale, proto_idx in polyp_instances:
    p_verts, p_faces = polyp_prototypes[proto_idx]
    
    mat_loc = Matrix.Translation(loc)
    mat_rot = rot.to_matrix().to_4x4()
    mat_scale = Matrix.Scale(scale, 4)
    transform_mat = mat_loc @ mat_rot @ mat_scale
    
    inst_verts = []
    for pos, col in p_verts:
        world_co = transform_mat @ pos
        new_v = master_bm.verts.new(world_co)
        inst_verts.append((new_v, col))
        
    for f_indices in p_faces:
        face_verts = [inst_verts[idx][0] for idx in f_indices]
        face_cols = [inst_verts[idx][1] for idx in f_indices]
        try:
            new_face = master_bm.faces.new(face_verts)
            new_face.smooth = True
            for i_loop, loop in enumerate(new_face.loops):
                loop[color_layer] = face_cols[i_loop]
        except ValueError:
            pass

bm_dome.free()

# Finalize master mesh geometry
master_bm.normal_update()
final_mesh = bpy.data.meshes.new("StarCoralMesh")
master_bm.to_mesh(final_mesh)
master_bm.free()

star_coral_obj = bpy.data.objects.new("Star_Coral", final_mesh)
bpy.context.scene.collection.objects.link(star_coral_obj)
bpy.context.view_layer.objects.active = star_coral_obj
star_coral_obj.select_set(True)

# Ensure object base sits exactly on Z = 0 plane
min_z = min(v.co.z for v in final_mesh.vertices)
for v in final_mesh.vertices:
    v.co.z -= min_z
final_mesh.update()

# ==============================================================================
# MATERIAL DEFINITION WITH VERTEX COLORING
# ==============================================================================
mat = bpy.data.materials.new(name="StarCoralMaterial")
mat.use_nodes = True
nodes = mat.node_tree.nodes
links = mat.node_tree.links
nodes.clear()

node_output = nodes.new(type='ShaderNodeOutputMaterial')
node_bsdf = nodes.new(type='ShaderNodeBsdfPrincipled')
node_attr = nodes.new(type='ShaderNodeAttribute')
node_attr.attribute_name = "Color"

links.new(node_attr.outputs['Color'], node_bsdf.inputs['Base Color'])

if 'Roughness' in node_bsdf.inputs:
    node_bsdf.inputs['Roughness'].default_value = 0.72

links.new(node_bsdf.outputs['BSDF'], node_output.inputs['Surface'])

star_coral_obj.data.materials.append(mat)
star_coral_obj.select_set(False)
