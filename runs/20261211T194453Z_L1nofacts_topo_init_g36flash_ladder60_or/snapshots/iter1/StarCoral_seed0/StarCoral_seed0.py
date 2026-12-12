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
# PURE-QUAD STAR POLYP GEOMETRY & COLOR DATA GENERATOR
# ==============================================================================
def generate_star_polyp_data(num_rays=8, outer_radius=0.10, height=0.04):
    """
    Generates parametric vertex positions, quad faces, and vertex colors 
    for a starburst / chrysanthemum coral polyp with zero triangle faces.
    Uses a 5x5 quad grid for the central cup and concentric 16-vert quad rings.
    """
    verts = []
    
    # 1. Center Cup: 5x5 Quad Grid (25 vertices)
    r_cup = 0.035
    for r in range(5):
        for c in range(5):
            dx = c - 2.0
            dy = r - 2.0
            dist = math.hypot(dx, dy)
            x = (dx / 2.0) * r_cup
            y = (dy / 2.0) * r_cup
            z = -height * 0.4 * max(0.0, 1.0 - (dist / 2.0) ** 2)
            
            t = dist / 2.0
            col = (
                0.36 + 0.12 * t,
                0.24 + 0.12 * t,
                0.16 + 0.10 * t,
                1.0
            )
            verts.append((Vector((x, y, z)), col))
            
    # Faces for 5x5 grid (16 quads)
    faces = []
    for r in range(4):
        for c in range(4):
            v1 = r * 5 + c
            v2 = r * 5 + (c + 1)
            v3 = (r + 1) * 5 + (c + 1)
            v4 = (r + 1) * 5 + c
            faces.append([v1, v2, v3, v4])
            
    # Perimeter mapping (16 indices CCW around 5x5 grid perimeter)
    perim_indices = [14, 19, 24, 23, 22, 21, 20, 15, 10, 5, 0, 1, 2, 3, 4, 9]
    
    # 2. Outer Concentric Quad Rings (16 verts per ring)
    n_rings = 5
    radii = [0.052, 0.070, 0.086, 0.096, outer_radius]
    base_z = [height * 0.7, height * 1.0, height * 0.4, height * 0.1, 0.0]
    
    for r_idx in range(n_rings):
        r_base = radii[r_idx]
        z_base = base_z[r_idx]
        
        for k in range(16):
            grid_idx = perim_indices[k]
            dx = (grid_idx % 5) - 2.0
            dy = (grid_idx // 5) - 2.0
            angle = math.atan2(dy, dx)
            
            # Radial septal modulation
            star_mod = (0.65 * math.cos(num_rays * angle) + 
                        0.35 * math.cos(num_rays * 2 * angle))
            
            if 0 <= r_idx <= 2:
                r_eff = r_base * (1.0 + 0.25 * star_mod)
                z_eff = z_base + (height * 0.35) * max(0.0, star_mod)
            elif r_idx == 3:
                r_eff = r_base * (1.0 + 0.12 * star_mod)
                z_eff = z_base + (height * 0.12) * max(0.0, star_mod)
            else:
                r_eff = r_base
                z_eff = z_base
                
            x = r_eff * math.cos(angle)
            y = r_eff * math.sin(angle)
            
            # Color gradient: dark cup interior -> bright star tips -> sandy beige base
            if r_idx == 0:
                col = (0.50, 0.38, 0.26, 1.0)
            elif 1 <= r_idx <= 2:
                t = max(0.0, min(1.0, (star_mod + 1.0) / 2.0))
                col = (
                    0.78 + 0.20 * t,
                    0.70 + 0.25 * t,
                    0.56 + 0.32 * t,
                    1.0
                )
            elif r_idx == 3:
                col = (0.84, 0.74, 0.60, 1.0)
            else:
                col = (0.78, 0.67, 0.52, 1.0)
                
            verts.append((Vector((x, y, z_eff)), col))
            
    # Connect grid perimeter to Ring 0
    for k in range(16):
        k_next = (k + 1) % 16
        v1 = perim_indices[k]
        v2 = perim_indices[k_next]
        v3 = 25 + k_next
        v4 = 25 + k
        faces.append([v1, v2, v3, v4])
        
    # Connect outer concentric rings
    for r_idx in range(n_rings - 1):
        start1 = 25 + r_idx * 16
        start2 = 25 + (r_idx + 1) * 16
        for k in range(16):
            k_next = (k + 1) % 16
            v1 = start1 + k
            v2 = start1 + k_next
            v3 = start2 + k_next
            v4 = start2 + k
            faces.append([v1, v2, v3, v4])
            
    return verts, faces

# Pre-generate polyp variants
polyp_prototypes = [
    generate_star_polyp_data(num_rays=8, outer_radius=0.105, height=0.042),
    generate_star_polyp_data(num_rays=8, outer_radius=0.095, height=0.038),
    generate_star_polyp_data(num_rays=8, outer_radius=0.110, height=0.045),
]

# ==============================================================================
# BASE BOULDER DOME MESH GENERATION (QUAD-SPHERE TOPOLOGY)
# ==============================================================================
def organic_noise(co):
    x, y, z = co.x * 1.1, co.y * 1.1, co.z * 1.1
    n1 = (math.sin(x * 1.4 + y * 0.9) + math.cos(y * 1.2 - z * 1.1) + math.sin(z * 1.6 + x * 0.8)) * 0.14
    n2 = (math.sin(x * 2.8 - y * 2.2) + math.cos(y * 2.5 + z * 3.1)) * 0.05
    n3 = (math.sin(x * 5.2 + z * 4.1)) * 0.02
    return n1 + n2 + n3

bm_dome = bmesh.new()
bmesh.ops.create_cube(bm_dome, size=2.0)
bmesh.ops.subdivide_edges(bm_dome, edges=bm_dome.edges, cuts=10, use_grid_fill=True)

# Normalize into a spherical quad dome
for v in bm_dome.verts:
    v.co.normalize()

# Scale into rounded boulder shape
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
# SURFACE SAMPLING & DENSE POLYP COVERAGE VIA BVHTREE
# ==============================================================================
bvh = BVHTree.FromBMesh(bm_dome)

candidates = 2400
min_distance = 0.13
polyp_instances = []
placed_positions = []

for i in range(candidates):
    # Cover entire outer hemisphere down to near base (z_factor from 1.0 down to 0.03)
    t = (i + 0.5) / candidates
    z_factor = 1.0 - 0.97 * t
    phi = math.acos(z_factor)
    theta = math.pi * (1.0 + 5.0**0.5) * i
    
    dir_x = math.sin(phi) * math.cos(theta)
    dir_y = math.sin(phi) * math.sin(theta)
    dir_z = math.cos(phi)
    
    ray_origin = Vector((dir_x * 4.0, dir_y * 4.0, dir_z * 3.5 + 0.5))
    ray_target = Vector((0.0, 0.0, 0.5))
    ray_dir = (ray_target - ray_origin).normalized()
    
    hit_loc, hit_normal, hit_idx, hit_dist = bvh.ray_cast(ray_origin, ray_dir)
    
    if hit_loc is not None and hit_loc.z > 0.04 and hit_normal.z > -0.2:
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
            
            s = random.uniform(0.85, 1.15)
            proto_idx = random.randint(0, len(polyp_prototypes) - 1)
            polyp_instances.append((hit_loc, final_rot, s, proto_idx))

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

for poly in final_mesh.polygons:
    poly.use_smooth = True

star_coral_obj = bpy.data.objects.new("Star_Coral", final_mesh)
bpy.context.scene.collection.objects.link(star_coral_obj)
bpy.context.view_layer.objects.active = star_coral_obj
star_coral_obj.select_set(True)

# Ensure object base sits exactly on Z = 0 plane
bpy.ops.object.origin_set(type='ORIGIN_GEOMETRY', center='BOUNDS')
star_coral_obj.location.z -= star_coral_obj.location.z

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

links.new(node_bsdf.outputs[0], node_output.inputs[0])

star_coral_obj.data.materials.append(mat)
star_coral_obj.select_set(False)
