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

# Ground material
ground_mat = create_material("Ground_Material", (0.22, 0.22, 0.21, 1.0), roughness=0.95)

# Create Ground Plane mesh
plane_mesh = bpy.data.meshes.new("GroundPlane_Mesh")
plane_bm = bmesh.new()
bmesh.ops.create_grid(plane_bm, x_segments=4, y_segments=4, size=3.5)
plane_bm.to_mesh(plane_mesh)
plane_bm.free()

ground_obj = bpy.data.objects.new("GroundPlane", plane_mesh)
bpy.context.collection.objects.link(ground_obj)
ground_obj.location = (0, 0, 0)
ground_obj.data.materials.append(ground_mat)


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
placed_info = []  # Stores (x, y, radius, max_z) of placed rocks

for i in range(num_rocks):
    if i < 12:
        size = random.uniform(0.45, 0.70)
    elif i < 45:
        size = random.uniform(0.20, 0.40)
    else:
        size = random.uniform(0.06, 0.18)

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

    # First ~80 rocks form the ground layer scatter, remaining ~30 stack on top near center
    if i < 80:
        r = math.sqrt(random.uniform(0.01, 1.0)) * 2.2
        a = random.uniform(0, 2 * math.pi)
        x = r * math.cos(a) * 1.18
        y = r * math.sin(a) * 0.88
        target_min_z = 0.0
    else:
        r = math.sqrt(random.uniform(0.0, 1.0)) * 1.0
        a = random.uniform(0, 2 * math.pi)
        x = r * math.cos(a) * 1.0
        y = r * math.sin(a) * 0.80

        # Find underlying height from existing base rocks
        highest_z = 0.0
        for px, py, pr, pmaxz in placed_info:
            dist_2d = math.hypot(x - px, y - py)
            if dist_2d < (pr * 0.85 + 0.08):
                if pmaxz > highest_z:
                    highest_z = pmaxz

        if highest_z > 0.05:
            # Slight overlap ensures solid contact and prevents floating
            target_min_z = highest_z - 0.03
        else:
            target_min_z = 0.0

    obj.location.x = x
    obj.location.y = y
    obj.location.z = 0.0
    bpy.context.view_layer.update()

    # Align lowest vertex to target elevation (ground plane or supporting rock)
    world_verts_z = [(obj.matrix_world @ v.co).z for v in obj.data.vertices]
    min_z = min(world_verts_z)
    obj.location.z += (target_min_z - min_z)
    bpy.context.view_layer.update()

    # Store position and Z extent for top-layer stacking calculations
    world_verts = [obj.matrix_world @ v.co for v in obj.data.vertices]
    max_z = max(v.z for v in world_verts)
    r_est = max(math.hypot(v.x - x, v.y - y) for v in world_verts)
    placed_info.append((x, y, r_est, max_z))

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