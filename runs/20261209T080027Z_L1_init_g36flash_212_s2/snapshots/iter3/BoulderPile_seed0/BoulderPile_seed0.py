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

def generate_rock_mesh(name, size, aspect, seed, rot_euler, pos_x, pos_y):
    """Generates an angular rock mesh positioned firmly on/in the ground plane."""
    rnd = random.Random(seed)
    bm = bmesh.new()

    num_pts = rnd.randint(30, 50)
    
    # Generate clipping planes for flat faceted cuts
    planes = []
    for _ in range(rnd.randint(5, 9)):
        p_norm = mathutils.Vector((
            rnd.uniform(-1, 1),
            rnd.uniform(-1, 1),
            rnd.uniform(-1, 1)
        ))
        if p_norm.length > 0:
            p_norm.normalize()
            p_dist = rnd.uniform(0.35, 0.65)
            planes.append((p_norm, p_dist))

    sx, sy, sz = aspect
    for _ in range(num_pts * 3):
        u = rnd.random()
        v_vec = mathutils.Vector((
            rnd.uniform(-1, 1),
            rnd.uniform(-1, 1),
            rnd.uniform(-1, 1)
        ))
        if v_vec.length == 0:
            continue
        v_vec.normalize()
        
        r = (u ** (1/3)) * rnd.uniform(0.7, 1.0)
        for p_norm, p_dist in planes:
            dot = v_vec.dot(p_norm)
            if dot > p_dist:
                v_vec = v_vec - p_norm * (dot - p_dist)

        px = v_vec.x * r * sx * size
        py = v_vec.y * r * sy * size
        pz = v_vec.z * r * sz * size
        bm.verts.new((px, py, pz))

    res = bmesh.ops.convex_hull(bm, input=bm.verts)
    geom_hull = res["geom"]
    verts_in_hull = {e for e in geom_hull if isinstance(e, bmesh.types.BMVert)}
    verts_to_delete = [v for v in bm.verts if v not in verts_in_hull]
    bmesh.ops.delete(bm, geom=verts_to_delete, context="VERTS")

    # Apply 3D rotation in BMesh
    rot_mat = rot_euler.to_matrix()
    bmesh.ops.transform(bm, matrix=rot_mat.to_4x4(), verts=bm.verts)

    # Calculate Z offset so bottom-most vertex sinks slightly below z=0 ground plane
    min_z = min(v.co.z for v in bm.verts)
    sink_depth = min(0.012, max(0.004, size * 0.08))
    
    # Apply position translation directly to BMesh vertices
    translation = mathutils.Vector((pos_x, pos_y, -min_z - sink_depth))
    bmesh.ops.transform(bm, matrix=mathutils.Matrix.Translation(translation), verts=bm.verts)

    bm.normal_update()
    for f in bm.faces:
        f.smooth = False

    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    
    return mesh

rock_objs = []
num_rocks = 140

for i in range(num_rocks):
    if i < 18:
        size = random.uniform(0.28, 0.42)
    elif i < 55:
        size = random.uniform(0.14, 0.26)
    else:
        size = random.uniform(0.04, 0.12)

    aspect = (
        random.uniform(0.8, 1.3),
        random.uniform(0.8, 1.3),
        random.uniform(0.4, 0.7)
    )

    rot_euler = mathutils.Euler((
        random.uniform(0, 2 * math.pi),
        random.uniform(0, 2 * math.pi),
        random.uniform(0, 2 * math.pi)
    ))

    # Cluster distribution across horizontal plane
    radius = math.sqrt(random.uniform(0.005, 1.0)) * 2.2
    angle = random.uniform(0, 2 * math.pi)
    
    x = radius * math.cos(angle) * 1.25
    y = radius * math.sin(angle) * 0.95

    mesh = generate_rock_mesh(
        f"Rock_Mesh_{i:03d}",
        size,
        aspect,
        seed=i * 17 + 101,
        rot_euler=rot_euler,
        pos_x=x,
        pos_y=y
    )

    obj = bpy.data.objects.new(f"Rock_{i:03d}", mesh)
    bpy.context.collection.objects.link(obj)

    # Color split logic (Negative X = Pale White-Gray, Positive X = Dark Near-Black)
    split_margin = 0.18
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
