import bpy
import bmesh
import math
from mathutils import Vector

# Clear existing scene
if bpy.context.object and bpy.context.object.mode != 'OBJECT':
    bpy.ops.object.mode_set(mode='OBJECT')
bpy.ops.object.select_all(action='SELECT')
bpy.ops.object.delete(confirm=False)

# Create dark teal-green glossy metallic material
mat = bpy.data.materials.new(name="DarkTealMetallic")
mat.use_nodes = True
nodes = mat.node_tree.nodes
nodes.clear()

output_node = nodes.new(type='ShaderNodeOutputMaterial')
bsdf_node = nodes.new(type='ShaderNodeBsdfPrincipled')

bsdf_node.inputs['Base Color'].default_value = (0.010, 0.115, 0.090, 1.0)
bsdf_node.inputs['Metallic'].default_value = 0.95
bsdf_node.inputs['Roughness'].default_value = 0.12

mat.node_tree.links.new(bsdf_node.outputs['BSDF'], output_node.inputs['Surface'])

created_objects = []

def create_quad_cylinder_mesh(radius, depth, k=6, z_rings=1):
    """
    Creates a cylinder mesh with 100% quad topology (quad caps via grid fill mapping).
    k: subdivisions per side of the cap grid. Perimeter has 4*k vertices.
    """
    bm = bmesh.new()
    
    def grid_uv(i, j, k):
        u = -1.0 + 2.0 * i / k
        v = -1.0 + 2.0 * j / k
        return u, v

    def uv_to_disk(u, v, r):
        x = u * math.sqrt(max(0.0, 1.0 - (v * v) / 2.0)) * r
        y = v * math.sqrt(max(0.0, 1.0 - (u * u) / 2.0)) * r
        return x, y

    z_coords = [-depth / 2.0 + depth * r / z_rings for r in range(z_rings + 1)]
    
    # Bottom cap grid
    bot_grid = {}
    for i in range(k + 1):
        for j in range(k + 1):
            u, v = grid_uv(i, j, k)
            x, y = uv_to_disk(u, v, radius)
            vtx = bm.verts.new((x, y, z_coords[0]))
            bot_grid[(i, j)] = vtx
            
    for i in range(k):
        for j in range(k):
            v0 = bot_grid[(i, j)]
            v1 = bot_grid[(i + 1, j)]
            v2 = bot_grid[(i + 1, j + 1)]
            v3 = bot_grid[(i, j + 1)]
            bm.faces.new((v0, v3, v2, v1))
            
    # Top cap grid
    top_grid = {}
    for i in range(k + 1):
        for j in range(k + 1):
            u, v = grid_uv(i, j, k)
            x, y = uv_to_disk(u, v, radius)
            vtx = bm.verts.new((x, y, z_coords[-1]))
            top_grid[(i, j)] = vtx
            
    for i in range(k):
        for j in range(k):
            v0 = top_grid[(i, j)]
            v1 = top_grid[(i + 1, j)]
            v2 = top_grid[(i + 1, j + 1)]
            v3 = top_grid[(i, j + 1)]
            bm.faces.new((v0, v1, v2, v3))
            
    def get_perimeter(grid_dict):
        perim = []
        for i in range(k):
            perim.append(grid_dict[(i, 0)])
        for j in range(k):
            perim.append(grid_dict[(k, j)])
        for i in range(k, 0, -1):
            perim.append(grid_dict[(i, k)])
        for j in range(k, 0, -1):
            perim.append(grid_dict[(0, j)])
        return perim

    bot_perim = get_perimeter(bot_grid)
    top_perim = get_perimeter(top_grid)
    
    prev_perim = bot_perim
    for r in range(1, z_rings):
        z = z_coords[r]
        curr_perim = []
        for v_bot in bot_perim:
            vtx = bm.verts.new((v_bot.co.x, v_bot.co.y, z))
            curr_perim.append(vtx)
        num_p = len(prev_perim)
        for idx in range(num_p):
            next_idx = (idx + 1) % num_p
            bm.faces.new((prev_perim[idx], prev_perim[next_idx], curr_perim[next_idx], curr_perim[idx]))
        prev_perim = curr_perim
        
    num_p = len(prev_perim)
    for idx in range(num_p):
        next_idx = (idx + 1) % num_p
        bm.faces.new((prev_perim[idx], prev_perim[next_idx], top_perim[next_idx], top_perim[idx]))
        
    bm.normal_update()
    return bm

def create_quad_cylinder(name, radius, depth, location=(0, 0, 0), rotation_euler=(0, 0, 0), k=6, z_rings=1):
    bm = create_quad_cylinder_mesh(radius, depth, k=k, z_rings=z_rings)
    mesh = bpy.data.meshes.new(name + "_mesh")
    bm.to_mesh(mesh)
    bm.free()
    
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    obj.location = location
    obj.rotation_euler = rotation_euler
    created_objects.append(obj)
    return obj

def create_quad_sphere_mesh(radius, N=6):
    """
    Creates a sphere mesh with 100% quad topology (normalized cube sphere).
    N: grid resolution per cube face.
    """
    bm = bmesh.new()
    
    def normalize_pt(p):
        v = Vector(p)
        return v.normalized() * radius

    def build_face_grid(dir_u, dir_v, dir_normal, reverse_winding=False):
        grid = {}
        for i in range(N + 1):
            for j in range(N + 1):
                u = -1.0 + 2.0 * i / N
                v = -1.0 + 2.0 * j / N
                p = dir_normal + dir_u * u + dir_v * v
                sp = normalize_pt(p)
                grid[(i, j)] = bm.verts.new(sp)
                
        for i in range(N):
            for j in range(N):
                v00 = grid[(i, j)]
                v10 = grid[(i + 1, j)]
                v11 = grid[(i + 1, j + 1)]
                v01 = grid[(i, j + 1)]
                if reverse_winding:
                    bm.faces.new((v00, v01, v11, v10))
                else:
                    bm.faces.new((v00, v10, v11, v01))

    X = Vector((1, 0, 0))
    Y = Vector((0, 1, 0))
    Z = Vector((0, 0, 1))

    build_face_grid(X, Y, Z, False)   # +Z
    build_face_grid(X, Y, -Z, True)   # -Z
    build_face_grid(Y, Z, X, False)   # +X
    build_face_grid(Y, Z, -X, True)   # -X
    build_face_grid(Z, X, Y, False)   # +Y
    build_face_grid(Z, X, -Y, True)   # -Y

    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-5)
    bm.normal_update()
    return bm

def create_quad_sphere(name, radius, location, N=6):
    bm = create_quad_sphere_mesh(radius, N=N)
    mesh = bpy.data.meshes.new(name + "_mesh")
    bm.to_mesh(mesh)
    bm.free()
    
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    obj.location = location
    created_objects.append(obj)
    return obj

def create_rod_between(name, p1, p2, radius=0.0075, k=6):
    v1 = Vector(p1)
    v2 = Vector(p2)
    vec = v2 - v1
    length = vec.length
    if length < 1e-6:
        return None
    
    midpoint = (v1 + v2) / 2.0
    axis = Vector((0, 0, 1))
    direction = vec.normalized()
    rot_quat = axis.rotation_difference(direction)
    rot_euler = rot_quat.to_euler()
    
    return create_quad_cylinder(name, radius=radius, depth=length, location=midpoint, rotation_euler=rot_euler, k=k)

# 1. Circular Wall-Mount Rosette & Extension Stem
# Layered backplate against wall (Y = 0)
create_quad_cylinder("Rosette_Base", radius=0.045, depth=0.006, location=(0, 0.003, 0), rotation_euler=(math.pi/2, 0, 0))
create_quad_cylinder("Rosette_Step1", radius=0.038, depth=0.006, location=(0, 0.009, 0), rotation_euler=(math.pi/2, 0, 0))
create_quad_cylinder("Rosette_Step2", radius=0.030, depth=0.006, location=(0, 0.015, 0), rotation_euler=(math.pi/2, 0, 0))

# Horizontal stem extending forward to pivot hub
create_rod_between("Rosette_Stem", (0, 0.018, 0), (0, 0.045, 0), radius=0.015)

# 2. Central Pivot Hub Assembly
create_rod_between("Hub_Shaft", (0, 0.045, -0.048), (0, 0.045, 0.048), radius=0.013)
create_quad_sphere("Hub_TopCap", radius=0.0145, location=(0, 0.045, 0.048))
create_quad_sphere("Hub_BottomCap", radius=0.0145, location=(0, 0.045, -0.048))
create_quad_cylinder("Hub_CenterRing", radius=0.016, depth=0.010, location=(0, 0.045, 0))

# 3. Upper Swivel Rod (Angle = 12 degrees from horizontal X-axis)
z_upper = 0.022
p_hub_upper = Vector((0, 0.045, z_upper))
create_quad_cylinder("Arm1_Collar", radius=0.0175, depth=0.012, location=p_hub_upper)

rad1 = math.radians(12.0)
dir1 = Vector((math.cos(rad1), math.sin(rad1), 0.0))

p_start1 = p_hub_upper + dir1 * 0.016
p_bend1 = p_start1 + dir1 * 0.20
p_tip1 = p_bend1 + Vector((0, 0, 0.025))

create_rod_between("Arm1_MainRod", p_start1, p_bend1, radius=0.0075)
create_quad_sphere("Arm1_Elbow", radius=0.0075, location=p_bend1)
create_rod_between("Arm1_Hook", p_bend1, p_tip1, radius=0.0075)
create_quad_sphere("Arm1_TipCap", radius=0.008, location=p_tip1)

# 4. Lower Swivel Rod (Angle = 55 degrees from horizontal X-axis)
z_lower = -0.022
p_hub_lower = Vector((0, 0.045, z_lower))
create_quad_cylinder("Arm2_Collar", radius=0.0175, depth=0.012, location=p_hub_lower)

rad2 = math.radians(55.0)
dir2 = Vector((math.cos(rad2), math.sin(rad2), 0.0))

p_start2 = p_hub_lower + dir2 * 0.016
p_bend2 = p_start2 + dir2 * 0.23
p_tip2 = p_bend2 + Vector((0, 0, 0.025))

create_rod_between("Arm2_MainRod", p_start2, p_bend2, radius=0.0075)
create_quad_sphere("Arm2_Elbow", radius=0.0075, location=p_bend2)
create_rod_between("Arm2_Hook", p_bend2, p_tip2, radius=0.0075)
create_quad_sphere("Arm2_TipCap", radius=0.008, location=p_tip2)

# Combine all mesh elements into one object
bpy.ops.object.select_all(action='DESELECT')
for obj in created_objects:
    obj.select_set(True)

bpy.context.view_layer.objects.active = created_objects[0]
bpy.ops.object.join()

final_obj = bpy.context.active_object
final_obj.name = "BathroomHardwareFixture"

# Apply Material
final_obj.data.materials.append(mat)

# Smooth shading
mesh = final_obj.data
for poly in mesh.polygons:
    poly.use_smooth = True

# Edge Bevel Modifier for clean metallic highlights
bevel_mod = final_obj.modifiers.new(name="Bevel", type='BEVEL')
bevel_mod.width = 0.0008
bevel_mod.segments = 2
bevel_mod.limit_method = 'ANGLE'
bevel_mod.angle_limit = math.radians(30)