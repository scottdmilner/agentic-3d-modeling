import math
import random
import bmesh
import bpy
from mathutils import Matrix, Quaternion, Vector
from mathutils.bvhtree import BVHTree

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
# ALL-QUAD STAR POLYP GEOMETRY GENERATOR
# ==============================================================================
def generate_star_polyp_quads(grid_n=6, outer_radius=0.10, height=0.04):
    """
    Generates 100% quad-based geometry and color data for a starburst polyp.
    Uses a quad grid patch at the center (no triangle fan / high-valence poles)
    and concentric quad rings for radiating tentacles.
    """
    verts = []
    grid_verts_map = {}
    r_cup_inner = 0.025
    
    # 1. Central Quad Patch (Cup Interior)
    for i in range(grid_n + 1):
        u = -1.0 + 2.0 * i / grid_n
        for j in range(grid_n + 1):
            v = -1.0 + 2.0 * j / grid_n
            
            # Square to disc mapping
            x_d = u * math.sqrt(1.0 - (v * v) / 2.0) if abs(v) < 1.0 else u * math.sqrt(0.5)
            y_d = v * math.sqrt(1.0 - (u * u) / 2.0) if abs(u) < 1.0 else v * math.sqrt(0.5)
            
            r_d = math.sqrt(x_d * x_d + y_d * y_d)
            r_scale = r_cup_inner * r_d
            
            if r_d > 0.0001:
                cos_a, sin_a = x_d / r_d, y_d / r_d
            else:
                cos_a, sin_a = 1.0, 0.0
                
            x = r_scale * cos_a
            y = r_scale * sin_a
            
            # Cup depth profile
            z = -height * 0.45 * (1.0 - (r_d ** 2))
            
            # Dark base cup color transitioning outwards
            t_center = r_d
            col = (
                0.38 + 0.25 * t_center,
                0.26 + 0.25 * t_center,
                0.18 + 0.20 * t_center,
                1.0
            )
            
            idx = len(verts)
            grid_verts_map[(i, j)] = idx
            verts.append((Vector((x, y, z)), col))
            
    faces = []
    # Quads for inner grid
    for i in range(grid_n):
        for j in range(grid_n):
            v0 = grid_verts_map[(i, j)]
            v1 = grid_verts_map[(i + 1, j)]
            v2 = grid_verts_map[(i + 1, j + 1)]
            v3 = grid_verts_map[(i, j + 1)]
            faces.append([v0, v1, v2, v3])
            
    # Trace boundary vertices in counter-clockwise order
    boundary_indices = []
    for i in range(grid_n):
        boundary_indices.append(grid_verts_map[(i, 0)])
    for j in range(grid_n):
        boundary_indices.append(grid_verts_map[(grid_n, j)])
    for i in range(grid_n, 0, -1):
        boundary_indices.append(grid_verts_map[(i, grid_n)])
    for j in range(grid_n, 0, -1):
        boundary_indices.append(grid_verts_map[(0, j)])
        
    n_boundary = len(boundary_indices)  # 4 * grid_n
    num_rays = n_boundary // 2
    
    # 2. Concentric Outer Quad Rings for Star Rays
    ring_radii = [0.042, 0.065, 0.085, 0.098, outer_radius]
    ring_z_base = [height * 0.5, height * 1.0, height * 0.4, height * 0.1, 0.0]
    
    prev_loop = boundary_indices
    
    for r_idx, (r_base, z_base) in enumerate(zip(ring_radii, ring_z_base)):
        current_loop = []
        for b_idx in boundary_indices:
            pos_b, _ = verts[b_idx]
            angle = math.atan2(pos_b.y, pos_b.x)
            
            # Starburst ray modulation
            star_mod = (0.65 * math.cos(num_rays * angle) + 
                        0.35 * math.cos(num_rays * 2 * angle))
            
            if r_idx in (0, 1, 2):
                r_eff = r_base * (1.0 + 0.28 * star_mod)
                z_eff = z_base + (height * 0.35) * max(0.0, star_mod)
            elif r_idx == 3:
                r_eff = r_base * (1.0 + 0.12 * star_mod)
                z_eff = z_base + (height * 0.1) * max(0.0, star_mod)
            else:
                r_eff = r_base
                z_eff = z_base
                
            x = r_eff * math.cos(angle)
            y = r_eff * math.sin(angle)
            
            # Color gradient: warm sandy beige to pale cream polyp tips
            if r_idx == 0:
                col = (0.55, 0.42, 0.30, 1.0)
            elif r_idx in (1, 2):
                t = max(0.0, min(1.0, (star_mod + 1.0) / 2.0))
                col = (
                    0.78 + 0.20 * t,
                    0.70 + 0.25 * t,
                    0.56 + 0.32 * t,
                    1.0
                )
            elif r_idx == 3:
                col = (0.83, 0.73, 0.58, 1.0)
            else:
                col = (0.78, 0.67, 0.52, 1.0)
                
            idx = len(verts)
            verts.append((Vector((x, y, z_eff)), col))
            current_loop.append(idx)
            
        # Quad faces connecting rings
        for k in range(n_boundary):
            k_next = (k + 1) % n_boundary
            v1 = prev_loop[k]
            v2 = prev_loop[k_next]
            v3 = current_loop[k_next]
            v4 = current_loop[k]
            faces.append([v1, v2, v3, v4])
            
        prev_loop = current_loop
        
    return verts, faces

# Pre-generate polyp quad variants
polyp_prototypes = [
    generate_star_polyp_quads(grid_n=6, outer_radius=0.11, height=0.042),
    generate_star_polyp_quads(grid_n=6, outer_radius=0.10, height=0.038),
    generate_star_polyp_quads(grid_n=8, outer_radius=0.115, height=0.045),
]

# ==============================================================================
# QUAD-BASED BOULDER DOME MESH (SUBDIVIDED CUBE SPHERE)
# ==============================================================================
def organic_noise(co):
    x, y, z = co.x * 1.1, co.y * 1.1, co.z * 1.1
    n1 = (math.sin(x * 1.4 + y * 0.9) + math.cos(y * 1.2 - z * 1.1) + math.sin(z * 1.6 + x * 0.8)) * 0.14
    n2 = (math.sin(x * 2.8 - y * 2.2) + math.cos(y * 2.5 + z * 3.1)) * 0.05
    n3 = (math.sin(x * 5.2 + z * 4.1)) * 0.02
    return n1 + n2 + n3

bm_dome = bmesh.new()
# Start from a cube (100% quads) instead of an icosphere
bmesh.ops.create_cube(bm_dome, size=2.0)

# Subdivide cube faces into a smooth quad grid
for _ in range(4):
    bmesh.ops.subdivide_edges(bm_dome, edges=bm_dome.edges, cuts=1, use_grid_fill=True)

# Normalize vertices to form a quad-sphere
for v in bm_dome.verts:
    v.co.normalize()

# Scale into rounded boulder dome shape
rx, ry, rz = 1.65, 1.50, 1.15

for v in bm_dome.verts:
    v.co.x *= rx
    v.co.y *= ry
    v.co.z *= rz
    v.co.z += rz * 0.85

    disp = organic_noise(v.co)
    v.co += v.co.normalized() * disp

    # Flatten base at ground contact Z=0
    if v.co.z < 0.15:
        blend = max(0.0, v.co.z / 0.15)
        v.co.z = v.co.z * (blend ** 2)

bm_dome.normal_update()

# ==============================================================================
# SURFACE SAMPLING & POLYP PLACEMENT VIA BVHTREE
# ==============================================================================
bvh = BVHTree.FromBMesh(bm_dome)

candidates = 650
min_distance = 0.165
polyp_instances = []
placed_positions = []

for i in range(candidates):
    phi = math.acos(1.0 - 0.84 * (i + 0.5) / candidates)
    theta = math.pi * (1.0 + 5.0**0.5) * i
    
    dir_x = math.sin(phi) * math.cos(theta)
    dir_y = math.sin(phi) * math.sin(theta)
    dir_z = math.cos(phi)
    
    ray_origin = Vector((dir_x * 4.0, dir_y * 4.0, dir_z * 4.0 + 0.5))
    ray_target = Vector((0.0, 0.0, 0.4))
    ray_dir = (ray_target - ray_origin).normalized()
    
    hit_loc, hit_normal, hit_idx, hit_dist = bvh.ray_cast(ray_origin, ray_dir)
    
    if hit_loc is not None and hit_loc.z > 0.08 and hit_normal.z > 0.05:
        too_close = False
        for p in placed_positions:
            if (hit_loc - p).length < min_distance:
                too_close = True
                break
        if not too_close:
            placed_positions.append(hit_loc)
            
            up = Vector((0.0, 0.0, 1.0))
            rot_q = up.rotation_difference(hit_normal)
            yaw_q = Quaternion(hit_normal, random.uniform(0.0, 2.0 * math.pi))
            final_rot = yaw_q @ rot_q
            
            s = random.uniform(0.88, 1.12)
            proto_idx = random.randint(0, len(polyp_prototypes) - 1)
            polyp_instances.append((hit_loc, final_rot, s, proto_idx))

# ==============================================================================
# COMBINE QUAD DOME & QUAD POLYPS INTO SINGLE MASTER BMESH
# ==============================================================================
master_bm = bmesh.new()
color_layer = master_bm.loops.layers.color.new("Color")

# 1. Base quad dome geometry
v_map_dome = {}
for v in bm_dome.verts:
    micro = (math.sin(v.co.x * 35.0) * math.cos(v.co.y * 35.0) + math.sin(v.co.z * 40.0)) * 0.003
    co = v.co + v.normal * micro
    new_v = master_bm.verts.new(co)
    v_map_dome[v] = new_v

for f in bm_dome.faces:
    new_face = master_bm.faces.new([v_map_dome[v] for v in f.verts])
    for loop in new_face.loops:
        v_co = loop.vert.co
        n_val = (math.sin(v_co.x * 12.0) + math.cos(v_co.y * 12.0)) * 0.02
        r = min(1.0, max(0.0, 0.80 + n_val))
        g = min(1.0, max(0.0, 0.70 + n_val))
        b = min(1.0, max(0.0, 0.55 + n_val))
        loop[color_layer] = (r, g, b, 1.0)

# 2. Quad polyp instances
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
            for i_loop, loop in enumerate(new_face.loops):
                loop[color_layer] = face_cols[i_loop]
        except ValueError:
            pass

bm_dome.free()

# Finalize mesh geometry
master_bm.normal_update()
final_mesh = bpy.data.meshes.new("StarCoralMesh")
master_bm.to_mesh(final_mesh)
master_bm.free()

for poly in final_mesh.polygons:
    poly.use_smooth = True

star_coral_obj = bpy.data.objects.new("Star_Coral", final_mesh)
bpy.context.scene.collection.objects.link(star_coral_obj)
bpy.context.view_layer.objects.active = star_coral_obj
star_coral_obj.select_set(True)

# Ensure object base sits firmly on Z = 0 plane
bpy.ops.object.origin_set(type='ORIGIN_GEOMETRY', center='BOUNDS')
star_coral_obj.location.z -= star_coral_obj.location.z

# ==============================================================================
# MATERIAL DEFINITION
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

links.new(node_bsdf.outputs[0], node_output.inputs[0])

star_coral_obj.data.materials.append(mat)
star_coral_obj.select_set(False)