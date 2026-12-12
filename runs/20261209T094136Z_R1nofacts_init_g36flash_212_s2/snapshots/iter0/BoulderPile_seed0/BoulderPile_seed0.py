import bpy
import bmesh
import mathutils
import random
import math

# Clear existing objects in scene
for obj in list(bpy.data.objects):
    bpy.data.objects.remove(obj, do_unlink=True)
for mesh in list(bpy.data.meshes):
    bpy.data.meshes.remove(mesh, do_unlink=True)
for mat in list(bpy.data.materials):
    bpy.data.materials.remove(mat, do_unlink=True)

random.seed(42)

def create_material(name, color, roughness=0.75):
    """Creates a PBR material with specified base color and roughness."""
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs["Base Color"].default_value = color
        bsdf.inputs["Roughness"].default_value = roughness
    return mat

# Pale white-gray materials palette
mat_w1 = create_material("Rock_White_1", (0.88, 0.87, 0.85, 1.0), roughness=0.82)
mat_w2 = create_material("Rock_White_2", (0.75, 0.76, 0.74, 1.0), roughness=0.78)
mat_w3 = create_material("Rock_White_3", (0.92, 0.91, 0.89, 1.0), roughness=0.88)
white_mats = [mat_w1, mat_w2, mat_w3]

# Dark near-black materials palette
mat_d1 = create_material("Rock_Dark_1", (0.04, 0.04, 0.05, 1.0), roughness=0.60)
mat_d2 = create_material("Rock_Dark_2", (0.08, 0.08, 0.09, 1.0), roughness=0.70)
mat_d3 = create_material("Rock_Dark_3", (0.02, 0.02, 0.03, 1.0), roughness=0.50)
dark_mats = [mat_d1, mat_d2, mat_d3]

def generate_rock_mesh(name, size, aspect, seed):
    """Generates an angular rock mesh using convex hull over planar-clipped point clouds."""
    rnd = random.Random(seed)
    bm = bmesh.new()

    num_pts = rnd.randint(22, 36)
    
    planes = []
    for _ in range(rnd.randint(3, 6)):
        p_norm = mathutils.Vector((
            rnd.uniform(-1, 1),
            rnd.uniform(-1, 1),
            rnd.uniform(-1, 1)
        ))
        if p_norm.length > 0:
            p_norm.normalize()
            p_dist = rnd.uniform(0.35, 0.70)
            planes.append((p_norm, p_dist))

    sx, sy, sz = aspect
    for _ in range(num_pts * 3):
        v = mathutils.Vector((
            rnd.gauss(0, 1),
            rnd.gauss(0, 1),
            rnd.gauss(0, 1)
        ))
        if v.length == 0:
            continue
        v.normalize()
        
        r = rnd.uniform(0.7, 1.1)
        for p_norm, p_dist in planes:
            dot = v.dot(p_norm)
            if dot > p_dist:
                v = v - p_norm * (dot - p_dist)

        px = v.x * r * sx * size
        py = v.y * r * sy * size
        pz = v.z * r * sz * size
        bm.verts.new((px, py, pz))

    res = bmesh.ops.convex_hull(bm, input=bm.verts)
    geom_hull = res["geom"]
    verts_in_hull = {e for e in geom_hull if isinstance(e, bmesh.types.BMVert)}
    verts_to_delete = [v for v in bm.verts if v not in verts_in_hull]
    bmesh.ops.delete(bm, geom=verts_to_delete, context="VERTS")

    bm.normal_update()
    
    for f in bm.faces:
        f.smooth = False

    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    
    return mesh

rock_objs = []
num_rocks = 110

for i in range(num_rocks):
    if i < 10:
        size = random.uniform(0.45, 0.75)
    elif i < 40:
        size = random.uniform(0.20, 0.40)
    else:
        size = random.uniform(0.05, 0.18)

    aspect = (
        random.uniform(0.7, 1.4),
        random.uniform(0.7, 1.4),
        random.uniform(0.4, 0.9)
    )

    mesh = generate_rock_mesh(f"Rock_Mesh_{i:03d}", size, aspect, seed=i * 17 + 101)
    obj = bpy.data.objects.new(f"Rock_{i:03d}", mesh)
    bpy.context.collection.objects.link(obj)

    obj.rotation_euler = (
        random.uniform(0, 2 * math.pi),
        random.uniform(0, 2 * math.pi),
        random.uniform(0, 2 * math.pi)
    )

    # Cluster distribution across horizontal plane
    radius = math.sqrt(random.uniform(0.02, 1.0)) * 2.2
    angle = random.uniform(0, 2 * math.pi)
    
    x = radius * math.cos(angle) * 1.15
    y = radius * math.sin(angle) * 0.85
    
    dist = math.hypot(x, y)
    mound_z = max(0.0, (2.0 - dist) * 0.12) if dist < 2.0 else 0.0

    obj.location = (x, y, mound_z)
    bpy.context.view_layer.update()

    # Align lowest vertex to local ground elevation
    min_z = min((obj.matrix_world @ v.co).z for v in obj.data.vertices)
    obj.location.z += (mound_z - min_z)

    # Color split logic (Negative X = Pale White-Gray, Positive X = Dark Near-Black)
    split_margin = 0.15
    if x < -split_margin:
        mat = random.choice(white_mats)
    elif x > split_margin:
        mat = random.choice(dark_mats)
    else:
        p_dark = (x + split_margin) / (2.0 * split_margin)
        mat = random.choice(dark_mats) if random.random() < p_dark else random.choice(white_mats)

    obj.data.materials.append(mat)
    rock_objs.append(obj)

# Join all individual rocks into a single cohesive pile assembly
bpy.ops.object.select_all(action='DESELECT')
for obj in rock_objs:
    obj.select_set(True)

bpy.context.view_layer.objects.active = rock_objs[0]
bpy.ops.object.join()

final_obj = bpy.context.active_object
final_obj.name = "Scattered_Rock_Pile"

bpy.ops.object.origin_set(type='ORIGIN_GEOMETRY', center='BOUNDS')