import bpy
import bmesh
import math
from mathutils import Vector, Quaternion

def clear_scene():
    bpy.ops.object.select_all(action='SELECT')
    bpy.ops.object.delete(use_global=False)
    for mesh in bpy.data.meshes:
        bpy.data.meshes.remove(mesh)
    for mat in bpy.data.materials:
        bpy.data.materials.remove(mat)
    bpy.context.scene.cursor.location = (0, 0, 0)

clear_scene()

def compute_frames(points):
    frames = []
    n = len(points)
    T = (points[1] - points[0]).normalized()
    if abs(T.x) < 0.9:
        up = Vector((1, 0, 0))
    else:
        up = Vector((0, 1, 0))
    N = (up - up.dot(T) * T).normalized()
    B = T.cross(N).normalized()
    frames.append((T, N, B))

    for i in range(1, n):
        P_prev = points[i-1]
        P_curr = points[i]
        if i < n - 1:
            T_next = (points[i+1] - P_curr).normalized()
        else:
            T_next = (P_curr - P_prev).normalized()
        
        q = T.rotation_difference(T_next)
        N = (q @ N).normalized()
        B = T_next.cross(N).normalized()
        T = T_next
        frames.append((T, N, B))
    return frames

def get_needle_radius(t):
    if t < 0.03:
        u = t / 0.03
        return 0.020 + 0.005 * math.sin(u * math.pi)
    elif t < 0.06:
        u = (t - 0.03) / 0.03
        return 0.023 - 0.006 * u
    elif t <= 0.90:
        u = (t - 0.06) / 0.84
        return 0.017 * (1.0 - 0.35 * u)
    else:
        u = (t - 0.90) / 0.10
        return 0.017 * (1.0 - 0.35) * ((1.0 - u) ** 1.5) + 0.0003

# Pine needle cross-section profile (semi-circular with rounded top and flat/keeled underside)
profile_2d = [
    Vector(( 0.00,  0.35)),
    Vector(( 0.50,  0.28)),
    Vector(( 0.85,  0.10)),
    Vector(( 0.70, -0.25)),
    Vector(( 0.35, -0.48)),
    Vector(( 0.00, -0.55)),
    Vector((-0.35, -0.48)),
    Vector((-0.70, -0.25)),
    Vector((-0.85,  0.10)),
    Vector((-0.50,  0.28)),
]

N_LENGTH = 140
L = 3.4

points = []
for i in range(N_LENGTH):
    t = i / (N_LENGTH - 1)
    y = t * L - (L / 2.0)
    x = 0.28 * math.sin(math.pi * (t ** 0.92)) + 0.05 * math.sin(2.0 * math.pi * t)
    z = 0.06 * (1.0 - math.cos(math.pi * t)) + 0.02 * math.sin(3.0 * math.pi * t)
    points.append(Vector((x, y, z)))

frames = compute_frames(points)

bm = bmesh.new()
rings = []

for i in range(N_LENGTH):
    t = i / (N_LENGTH - 1)
    P = points[i]
    T, N_vec, B_vec = frames[i]
    r = get_needle_radius(t)
    twist_angle = 0.35 * t
    
    rot_twist = Quaternion(T, twist_angle)
    N_rot = rot_twist @ N_vec
    B_rot = rot_twist @ B_vec
    
    ring_verts = []
    for p2d in profile_2d:
        v_pos = P + r * (p2d.x * N_rot + p2d.y * B_rot)
        v = bm.verts.new(v_pos)
        ring_verts.append(v)
    rings.append(ring_verts)

M = len(profile_2d)
for i in range(N_LENGTH - 1):
    r1 = rings[i]
    r2 = rings[i + 1]
    for j in range(M):
        j_next = (j + 1) % M
        bm.faces.new([r1[j], r1[j_next], r2[j_next], r2[j]])

bm.faces.new(list(reversed(rings[0])))
bm.faces.new(rings[-1])

bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])

mesh = bpy.data.meshes.new("PineNeedleMesh")
bm.to_mesh(mesh)
bm.free()

obj = bpy.data.objects.new("PineNeedle", mesh)
bpy.context.collection.objects.link(obj)

bpy.context.view_layer.objects.active = obj
obj.select_set(True)
bpy.ops.object.shade_smooth()

# Material setup: subtle brownish-tan tone
mat = bpy.data.materials.new(name="PineNeedleMaterial")
nodes = mat.node_tree.nodes
principled = nodes.get("Principled BSDF")

if principled:
    principled.inputs["Base Color"].default_value = (0.44, 0.30, 0.17, 1.0)
    principled.inputs["Roughness"].default_value = 0.42

obj.data.materials.append(mat)