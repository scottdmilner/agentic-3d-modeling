import bpy
import bmesh
import math
import random
from mathutils import Vector, Euler

def reset_scene():
    bpy.ops.object.select_all(action='SELECT')
    bpy.ops.object.delete(use_global=False)
    
    for mesh in bpy.data.meshes:
        if mesh.users == 0:
            bpy.data.meshes.remove(mesh)
    for mat in bpy.data.materials:
        if mat.users == 0:
            bpy.data.materials.remove(mat)
            
    bpy.context.scene.cursor.location = (0, 0, 0)

def build_rock_bmesh(rng, scale_base):
    bm = bmesh.new()
    
    shape = rng.choice(['blocky', 'slab', 'elongated', 'wedge'])
    if shape == 'blocky':
        sx = scale_base * rng.uniform(0.85, 1.15)
        sy = scale_base * rng.uniform(0.85, 1.15)
        sz = scale_base * rng.uniform(0.70, 1.05)
    elif shape == 'slab':
        sx = scale_base * rng.uniform(1.20, 1.60)
        sy = scale_base * rng.uniform(0.90, 1.30)
        sz = scale_base * rng.uniform(0.35, 0.55)
    elif shape == 'elongated':
        sx = scale_base * rng.uniform(1.40, 1.90)
        sy = scale_base * rng.uniform(0.55, 0.85)
        sz = scale_base * rng.uniform(0.55, 0.85)
    else:
        sx = scale_base * rng.uniform(1.00, 1.40)
        sy = scale_base * rng.uniform(0.80, 1.10)
        sz = scale_base * rng.uniform(0.80, 1.20)
        
    complexity = rng.randint(20, 32)
    for _ in range(complexity):
        u = rng.random()
        r = u ** (1.0 / 3.0)
        theta = rng.uniform(0, 2 * math.pi)
        phi = rng.uniform(-math.pi / 2, math.pi / 2)
        
        x = r * math.cos(phi) * math.cos(theta) * sx
        y = r * math.cos(phi) * math.sin(theta) * sy
        z = r * math.sin(phi) * sz
        
        if z < -0.2 * sz:
            z *= 0.4
            
        bm.verts.new((x, y, z))
        
    bm.verts.ensure_lookup_table()
    
    res = bmesh.ops.convex_hull(bm, input=bm.verts[:])
    unused = [v for v in bm.verts if v not in res['geom']]
    bmesh.ops.delete(bm, geom=unused, context='VERTS')
    
    num_cuts = rng.randint(2, 5)
    for _ in range(num_cuts):
        if len(bm.verts) < 4:
            break
        cut_no = Vector((
            rng.uniform(-1, 1),
            rng.uniform(-1, 1),
            rng.uniform(-0.5, 1)
        )).normalized()
        
        cut_dist = rng.uniform(0.25, 0.60) * min(sx, sy, sz)
        cut_co = cut_no * cut_dist
        
        bmesh.ops.bisect_plane(
            bm,
            geom=bm.verts[:] + bm.edges[:] + bm.faces[:],
            plane_co=cut_co,
            plane_no=cut_no,
            clear_outer=True,
            clear_inner=False
        )
        
        if len(bm.verts) >= 4:
            res = bmesh.ops.convex_hull(bm, input=bm.verts[:])
            unused = [v for v in bm.verts if v not in res['geom']]
            bmesh.ops.delete(bm, geom=unused, context='VERTS')
            
    bm.edges.ensure_lookup_table()
    edges_to_bevel = [e for e in bm.edges if e.calc_face_angle(0.0) > 0.35]
    if edges_to_bevel:
        try:
            bmesh.ops.bevel(
                bm,
                geom=edges_to_bevel,
                offset=scale_base * 0.035,
                offset_type='OFFSET',
                segments=1,
                affect='EDGES'
            )
        except Exception:
            pass

    for v in bm.verts:
        v.co += Vector((
            rng.uniform(-0.008, 0.008),
            rng.uniform(-0.008, 0.008),
            rng.uniform(-0.008, 0.008)
        )) * scale_base

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    return bm

def setup_materials():
    materials = {'light': [], 'dark': []}
    
    light_colors = [
        (0.88, 0.87, 0.84, 1.0),
        (0.79, 0.78, 0.75, 1.0),
        (0.84, 0.82, 0.78, 1.0),
    ]
    
    dark_colors = [
        (0.05, 0.05, 0.06, 1.0),
        (0.09, 0.09, 0.11, 1.0),
        (0.07, 0.07, 0.08, 1.0),
    ]
    
    for i, col in enumerate(light_colors):
        mat = bpy.data.materials.new(name=f"Mat_Light_{i+1}")
        bsdf = mat.node_tree.nodes.get("Principled BSDF")
        if bsdf:
            bsdf.inputs['Base Color'].default_value = col
            bsdf.inputs['Roughness'].default_value = 0.82
        materials['light'].append(mat)
        
    for i, col in enumerate(dark_colors):
        mat = bpy.data.materials.new(name=f"Mat_Dark_{i+1}")
        bsdf = mat.node_tree.nodes.get("Principled BSDF")
        if bsdf:
            bsdf.inputs['Base Color'].default_value = col
            bsdf.inputs['Roughness'].default_value = 0.68
        materials['dark'].append(mat)
        
    return materials

def select_material(x_pos, materials, rng):
    boundary_width = 0.25
    if x_pos < -boundary_width / 2:
        return rng.choice(materials['light'])
    elif x_pos > boundary_width / 2:
        return rng.choice(materials['dark'])
    else:
        prob_dark = (x_pos + boundary_width / 2) / boundary_width
        if rng.random() < prob_dark:
            return rng.choice(materials['dark'])
        else:
            return rng.choice(materials['light'])

def generate_scattered_rocks():
    reset_scene()
    rng = random.Random(101)
    materials = setup_materials()
    
    rock_configs = []
    
    # Central mound (large stacked rocks)
    for _ in range(16):
        r = rng.uniform(0.0, 0.5)
        theta = rng.uniform(0, 2 * math.pi)
        z_offset = rng.uniform(0.06, 0.28) if r < 0.32 else 0.0
        scale = rng.uniform(0.28, 0.48)
        rock_configs.append((r, theta, z_offset, scale))
        
    # Mid ring cluster
    for _ in range(36):
        r = rng.uniform(0.45, 1.15)
        theta = rng.uniform(0, 2 * math.pi)
        z_offset = 0.0
        scale = rng.uniform(0.12, 0.28)
        rock_configs.append((r, theta, z_offset, scale))
        
    # Outer sparse scatter
    for _ in range(55):
        r = rng.uniform(1.05, 2.25)
        theta = rng.uniform(0, 2 * math.pi)
        z_offset = 0.0
        scale = rng.uniform(0.03, 0.12)
        rock_configs.append((r, theta, z_offset, scale))

    created_objects = []

    for idx, (r, theta, z_target, scale_base) in enumerate(rock_configs):
        x = r * math.cos(theta)
        y = r * math.sin(theta)
        
        bm = build_rock_bmesh(rng, scale_base)
        mesh = bpy.data.meshes.new(f"RockMesh_{idx}")
        bm.to_mesh(mesh)
        bm.free()
        
        obj = bpy.data.objects.new(f"Rock_{idx}", mesh)
        bpy.context.collection.objects.link(obj)
        
        mat = select_material(x, materials, rng)
        obj.data.materials.append(mat)
        
        rot = Euler((
            rng.uniform(0, 2 * math.pi),
            rng.uniform(0, 2 * math.pi),
            rng.uniform(0, 2 * math.pi)
        ))
        obj.rotation_euler = rot
        obj.location = Vector((x, y, z_target))
        
        bpy.context.view_layer.update()
        
        min_z = min((obj.matrix_world @ v.co).z for v in obj.data.vertices)
        obj.location.z += (z_target - min_z)
        
        created_objects.append(obj)
        
    bpy.ops.object.select_all(action='DESELECT')
    for obj in created_objects:
        obj.select_set(True)
        
    bpy.context.view_layer.objects.active = created_objects[0]
    bpy.ops.object.join()
    
    final_obj = bpy.context.view_layer.objects.active
    final_obj.name = "Scattered_Rock_Pile"
    
    bpy.ops.object.shade_auto_smooth()

generate_scattered_rocks()