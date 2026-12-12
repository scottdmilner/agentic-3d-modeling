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
# STAR POLYP GEOMETRY & COLOR DATA GENERATOR
# ==============================================================================
def generate_star_polyp_data(num_rays=12, outer_radius=0.075, height=0.035):
    """
    Generates parametric vertex positions, face indices, and vertex colors 
    for a starburst coral polyp with a central cup, elevated calyx ring,
    and radiating septal tentacle rays.
    """
    n_radial = num_rays * 4
    n_rings = 6
    radii = [0.0, 0.012, 0.030, 0.050, 0.064, outer_radius]
    base_z = [-height * 0.4, -height * 0.2, height * 0.75, height * 0.95, height * 0.35, 0.0]
    
    verts = []
    # Ring 0: Center cup pit (dark brown/tan base)
    verts.append((Vector((0.0, 0.0, base_z[0])), (0.35, 0.24, 0.16, 1.0)))
    
    for r_idx in range(1, n_rings):
        r_base = radii[r_idx]
        z_base = base_z[r_idx]
        
        for i in range(n_radial):
            angle = 2.0 * math.pi * i / n_radial
            
            # Starburst modulation: primary rays and secondary sub-rays
            star_mod = (0.70 * math.cos(num_rays * angle) + 
                        0.30 * math.cos(num_rays * 2 * angle))
            
            if 2 <= r_idx <= 3:
                r_eff = r_base * (1.0 + 0.28 * star_mod)
                z_eff = z_base + (height * 0.35) * max(0.0, star_mod)
            elif r_idx == 4:
                r_eff = r_base * (1.0 + 0.12 * star_mod)
                z_eff = z_base + (height * 0.12) * max(0.0, star_mod)
            else:
                r_eff = r_base
                z_eff = z_base
                
            x = r_eff * math.cos(angle)
            y = r_eff * math.sin(angle)
            
            # Color gradient: dark pit -> pale cream/white star tips -> sandy beige base
            if r_idx == 1:
                col = (0.45, 0.33, 0.22, 1.0)
            elif 2 <= r_idx <= 3:
                t = max(0.0, min(1.0, (star_mod + 1.0) / 2.0))
                col = (
                    0.82 + 0.16 * t,  # R: 0.82 to 0.98
                    0.77 + 0.20 * t,  # G: 0.77 to 0.97
                    0.65 + 0.28 * t,  # B: 0.65 to 0.93
                    1.0
                )
            elif r_idx == 4:
                col = (0.84, 0.74, 0.60, 1.0)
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
    generate_star_polyp_data(num_rays=12, outer_radius=0.075, height=0.035),
    generate_star_polyp_data(num_rays=10, outer_radius=0.080, height=0.038),
    generate_star_polyp_data(num_rays=14, outer_radius=0.070, height=0.032),
]

# ==============================================================================
# BASE BOULDER DOME MESH GENERATION
# ==============================================================================
def organic_noise(co):
    x, y, z = co.x * 1.2, co.y * 1.2, co.z * 1.2
    n1 = (math.sin(x * 1.4 + y * 0.9) + math.cos(y * 1.2 - z * 1.1) + math.sin(z * 1.6 + x * 0.8)) * 0.12
    n2 = (math.sin(x * 3.1 - y * 2.4) + math.cos(y * 2.8 + z * 3.3)) * 0.04
    return n1 + n2

bm_dome = bmesh.new()
bmesh.ops.create_icosphere(bm_dome, subdivisions=5, radius=1.0)

rx, ry, rz = 1.6, 1.4, 1.0

for v in bm_dome.verts:
    v.co.x *= rx
    v.co.y *= ry
    v.co.z *= rz
    v.co.z += rz * 0.85

    disp = organic_noise(v.co)
    v.co += v.co.normalized() * disp

    # Flatten base at Z=0 contact plane
    if v.co.z < 0.12:
        blend = max(0.0, v.co.z / 0.12)
        v.co.z = v.co.z * (blend ** 2)

bm_dome.normal_update()
bvh = BVHTree.FromBMesh(bm_dome)

# ==============================================================================
# UNIFORM DENSE POLYP SAMPLING (FIBONACCI HEMISPHERE)
# ==============================================================================
num_samples = 3200
min_distance = 0.115
placed_positions = []
polyp_instances = []

golden_ratio = (1.0 + 5.0 ** 0.5) / 2.0

for i in range(num_samples):
    # Uniform hemisphere sampling
    z = 0.02 + 0.98 * (i / num_samples)
    r = math.sqrt(max(0.0, 1.0 - z * z))
    theta = 2.0 * math.pi * i / golden_ratio
    
    dir_vec = Vector((r * math.cos(theta) * rx, r * math.sin(theta) * ry, z * rz * 2.0))
    ray_origin = dir_vec * 2.5
    ray_dir = -dir_vec.normalized()
    
    hit_loc, hit_normal, hit_idx, hit_dist = bvh.ray_cast(ray_origin, ray_dir)
    
    if hit_loc is not None and hit_loc.z > 0.05:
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

# 1. Base dome mesh with porous texture color
v_map_dome = {}
for v in bm_dome.verts:
    new_v = master_bm.verts.new(v.co)
    v_map_dome[v] = new_v

for f in bm_dome.faces:
    new_face = master_bm.faces.new([v_map_dome[v] for v in f.verts])
    for loop in new_face.loops:
        v_co = loop.vert.co
        n_val = (math.sin(v_co.x * 10.0) + math.cos(v_co.y * 10.0)) * 0.02
        r = min(1.0, max(0.0, 0.76 + n_val))
        g = min(1.0, max(0.0, 0.65 + n_val))
        b = min(1.0, max(0.0, 0.50 + n_val))
        loop[color_layer] = (r, g, b, 1.0)

# 2. Add polyp instances tightly tiling the surface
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

# Ensure object base sits firmly on Z = 0 plane
bpy.ops.object.origin_set(type='ORIGIN_GEOMETRY', center='BOUNDS')
star_coral_obj.location.z -= star_coral_obj.location.z

# ==============================================================================
# MATERIAL DEFINITION WITH VERTEX COLOR SHADING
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
    node_bsdf.inputs['Roughness'].default_value = 0.70

links.new(node_bsdf.outputs[0], node_output.inputs[0])

star_coral_obj.data.materials.append(mat)
star_coral_obj.select_set(False)