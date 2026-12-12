import bpy
import bmesh
import math
from mathutils import Vector, Matrix, Euler

# Clear default scene
bpy.ops.object.select_all(action='SELECT')
bpy.ops.object.delete(confirm=False)

# -------------------------------------------------------------
# Materials Setup
# -------------------------------------------------------------
def create_material(name, color, roughness=0.5):
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    bsdf = nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs['Base Color'].default_value = color
        bsdf.inputs['Roughness'].default_value = roughness
    return mat

mat_dark = create_material("Feather_DarkBrown", (0.08, 0.05, 0.03, 1.0), 0.6)
mat_redbrown = create_material("Feather_RedBrown", (0.22, 0.08, 0.04, 1.0), 0.5)
mat_white = create_material("Feather_White", (0.90, 0.90, 0.88, 1.0), 0.6)
mat_yellow = create_material("Beak_Yellow", (0.95, 0.65, 0.05, 1.0), 0.3)
mat_black = create_material("Feather_BlackTip", (0.02, 0.02, 0.02, 1.0), 0.5)

created_objects = []

def add_obj(obj):
    bpy.context.collection.objects.link(obj)
    created_objects.append(obj)
    return obj

# -------------------------------------------------------------
# Feather Geometry Generator Function
# -------------------------------------------------------------
def create_feather_mesh(name, length=1.0, width=0.18, curve_z=0.03, slotted=False):
    bm = bmesh.new()
    segments = 10
    
    v_mid_list = []
    v_left_list = []
    v_right_list = []
    
    for i in range(segments + 1):
        t = i / segments
        y = -t * length
        
        if slotted and t > 0.6:
            t_slot = (t - 0.6) / 0.4
            w_factor = math.sin(t * math.pi * 0.7) * (1.0 - t_slot * 0.6)
        else:
            w_factor = math.sin(math.pow(t, 0.55) * math.pi)
        
        w_factor = max(0.015, w_factor)
        w = width * w_factor
        
        z = -math.sin(t * math.pi) * curve_z * length
        
        vm = bm.verts.new((0, y, z + 0.003 * length * (1.0 - t)))
        vl = bm.verts.new((-w * 0.48, y, z))
        vr = bm.verts.new((w * 0.52, y, z))
        
        v_mid_list.append(vm)
        v_left_list.append(vl)
        v_right_list.append(vr)
        
    bm.verts.ensure_lookup_table()
    
    for i in range(segments):
        bm.faces.new((v_mid_list[i], v_left_list[i], v_left_list[i+1], v_mid_list[i+1]))
        bm.faces.new((v_mid_list[i], v_mid_list[i+1], v_right_list[i+1], v_right_list[i]))
        
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    
    for p in mesh.polygons:
        p.use_smooth = True
        
    return mesh

mesh_primary = create_feather_mesh("Mesh_Primary", length=1.0, width=0.18, curve_z=0.04, slotted=True)
mesh_secondary = create_feather_mesh("Mesh_Secondary", length=1.0, width=0.20, curve_z=0.03, slotted=False)
mesh_covert = create_feather_mesh("Mesh_Covert", length=1.0, width=0.22, curve_z=0.02, slotted=False)

def instance_feather(name, base_mesh, scale, loc, rot, material):
    mesh_copy = base_mesh.copy()
    obj = bpy.data.objects.new(name, mesh_copy)
    obj.scale = scale
    obj.location = loc
    obj.rotation_euler = rot
    obj.data.materials.append(material)
    add_obj(obj)
    return obj

# -------------------------------------------------------------
# 1. Torso & Body Mesh
# -------------------------------------------------------------
bm_body = bmesh.new()
bmesh.ops.create_icosphere(bm_body, subdivisions=3, radius=0.2)
for v in bm_body.verts:
    v.co.y *= 2.2
    v.co.z *= 0.85
    v.co.x *= 1.1
    if v.co.y < 0:
        t_rear = -v.co.y / 0.44
        v.co.x *= max(0.2, 1.0 - t_rear * 0.5)
        v.co.z *= max(0.2, 1.0 - t_rear * 0.5)

mesh_body = bpy.data.meshes.new("BodyMesh")
bm_body.to_mesh(mesh_body)
bm_body.free()

for p in mesh_body.polygons:
    p.use_smooth = True

obj_body = bpy.data.objects.new("Body", mesh_body)
obj_body.location = (0, 0, 0)
obj_body.data.materials.append(mat_redbrown)
obj_body.data.materials.append(mat_white)

for p in obj_body.data.polygons:
    if p.center.z < -0.02 or (p.center.y > -0.1 and p.center.z < 0.05):
        p.material_index = 1
    else:
        p.material_index = 0

add_obj(obj_body)

# -------------------------------------------------------------
# 2. Head, Beak & Eyes
# -------------------------------------------------------------
bm_head = bmesh.new()
bmesh.ops.create_icosphere(bm_head, subdivisions=3, radius=0.13)
for v in bm_head.verts:
    v.co.y *= 1.3
    v.co.x *= 0.95
    if v.co.z > 0.04 and v.co.y > 0.02:
        v.co.z += 0.025
        v.co.y += 0.02

mesh_head = bpy.data.meshes.new("HeadMesh")
bm_head.to_mesh(mesh_head)
bm_head.free()

for p in mesh_head.polygons:
    p.use_smooth = True

obj_head = bpy.data.objects.new("Head", mesh_head)
obj_head.location = (0, 0.40, 0.06)
obj_head.data.materials.append(mat_white)
add_obj(obj_head)

bm_beak = bmesh.new()
bmesh.ops.create_cone(bm_beak, cap_ends=True, radius1=0.065, radius2=0.005, depth=0.22, segments=16)
for v in bm_beak.verts:
    y_orig = v.co.z
    z_orig = -v.co.y
    v.co.y = y_orig
    v.co.z = z_orig
    if v.co.y > 0.05:
        t_hook = (v.co.y - 0.05) / 0.17
        v.co.z -= t_hook * t_hook * 0.12

mesh_beak = bpy.data.meshes.new("BeakMesh")
bm_beak.to_mesh(mesh_beak)
bm_beak.free()

for p in mesh_beak.polygons:
    p.use_smooth = True

obj_beak = bpy.data.objects.new("Beak", mesh_beak)
obj_beak.location = (0, 0.52, 0.04)
obj_beak.data.materials.append(mat_yellow)
add_obj(obj_beak)

for side in [-1, 1]:
    bm_eye = bmesh.new()
    bmesh.ops.create_icosphere(bm_eye, subdivisions=2, radius=0.028)
    mesh_eye = bpy.data.meshes.new(f"EyeMesh_{side}")
    bm_eye.to_mesh(mesh_eye)
    bm_eye.free()
    
    for p in mesh_eye.polygons:
        p.use_smooth = True
        
    obj_eye = bpy.data.objects.new(f"Eye_{side}", mesh_eye)
    obj_eye.location = (side * 0.09, 0.46, 0.09)
    obj_eye.data.materials.append(mat_black)
    add_obj(obj_eye)

# -------------------------------------------------------------
# 3. Wings Generation (Left & Right)
# -------------------------------------------------------------
def generate_wing_side(is_left=False):
    sx = -1.0 if is_left else 1.0
    suffix = "L" if is_left else "R"

    bm_arm = bmesh.new()
    curve_pts = [
        Vector((0.15 * sx, 0.12, 0.02)),
        Vector((0.55 * sx, 0.08, 0.05)),
        Vector((0.95 * sx, -0.02, 0.07)),
        Vector((1.40 * sx, -0.18, 0.10))
    ]
    
    steps = 12
    rings = []
    for i in range(steps):
        t = i / (steps - 1)
        p0 = curve_pts[0].lerp(curve_pts[1], t)
        p1 = curve_pts[1].lerp(curve_pts[2], t)
        p2 = curve_pts[2].lerp(curve_pts[3], t)
        q0 = p0.lerp(p1, t)
        q1 = p1.lerp(p2, t)
        center = q0.lerp(q1, t)
        
        radius = (0.07 * (1.0 - t * 0.7))
        ring_verts = []
        num_ring = 8
        for r in range(num_ring):
            ang = r * math.pi * 2 / num_ring
            rx = math.cos(ang) * radius * 0.6
            rz = math.sin(ang) * radius
            ry = -radius * 0.8 * (0.5 + 0.5 * math.cos(ang))
            ring_verts.append(bm_arm.verts.new(center + Vector((rx, ry, rz))))
        rings.append(ring_verts)

    for i in range(steps - 1):
        for r in range(num_ring):
            r_next = (r + 1) % num_ring
            bm_arm.faces.new((rings[i][r], rings[i+1][r], rings[i+1][r_next], rings[i][r_next]))

    mesh_arm = bpy.data.meshes.new(f"WingArm_{suffix}")
    bm_arm.to_mesh(mesh_arm)
    bm_arm.free()

    for p in mesh_arm.polygons:
        p.use_smooth = True

    obj_arm = bpy.data.objects.new(f"WingArm_{suffix}", mesh_arm)
    obj_arm.data.materials.append(mat_dark)
    add_obj(obj_arm)

    # Primary Feathers
    num_primaries = 10
    for i in range(num_primaries):
        t = i / (num_primaries - 1)
        px = (0.90 + t * 0.55) * sx
        py = -0.02 - t * 0.18
        pz = 0.06 + t * 0.04
        
        f_len = 0.42 + 0.18 * math.sin(t * math.pi * 0.85)
        f_width = 0.08 - t * 0.015
        
        yaw = (-12 - t * 34) if not is_left else (12 + t * 34)
        pitch = 6 + t * 4
        roll = (-12 + t * 4) if not is_left else (12 - t * 4)
        
        mat = mat_black if i >= 6 else mat_dark
        
        instance_feather(
            f"Primary_{i}_{suffix}", mesh_primary,
            Vector((f_width, f_len, 1.0)),
            Vector((px, py, pz)),
            (math.radians(pitch), math.radians(roll), math.radians(yaw)),
            mat
        )

    # Secondary Feathers
    num_secondaries = 13
    for i in range(num_secondaries):
        t = i / (num_secondaries - 1)
        px = (0.18 + t * 0.72) * sx
        py = 0.08 - t * 0.10
        pz = 0.02 + t * 0.04
        
        f_len = 0.36 + t * 0.06
        f_width = 0.085
        
        yaw = (-4 - t * 8) if not is_left else (4 + t * 8)
        pitch = 4
        roll = (-14 if not is_left else 14)
        
        mat = mat_redbrown if i < 7 else mat_dark
        
        instance_feather(
            f"Secondary_{i}_{suffix}", mesh_secondary,
            Vector((f_width, f_len, 1.0)),
            Vector((px, py, pz)),
            (math.radians(pitch), math.radians(roll), math.radians(yaw)),
            mat
        )

    # Upper Coverts
    for row in [0, 1]:
        num_cov = 16
        for i in range(num_cov):
            t = i / (num_cov - 1)
            px = (0.18 + t * 1.20) * sx
            py = 0.09 - t * 0.16 + (row * 0.03)
            pz = 0.03 + t * 0.05 + (row * 0.012)
            
            f_len = (0.24 - t * 0.06) * (0.8 if row == 1 else 1.0)
            f_width = 0.075
            
            yaw = (-6 - t * 26) if not is_left else (6 + t * 26)
            pitch = 5
            roll = (-10 if not is_left else 10)
            
            mat = mat_redbrown if t < 0.6 else mat_dark
            
            instance_feather(
                f"Covert_{row}_{i}_{suffix}", mesh_covert,
                Vector((f_width, f_len, 1.0)),
                Vector((px, py, pz)),
                (math.radians(pitch), math.radians(roll), math.radians(yaw)),
                mat
            )

    # Underside White Coverts
    num_under = 9
    for i in range(num_under):
        t = i / (num_under - 1)
        px = (0.16 + t * 0.48) * sx
        py = 0.06 - t * 0.08
        pz = 0.00 + t * 0.02
        
        f_len = 0.22 - t * 0.03
        f_width = 0.08
        
        yaw = (-4 - t * 6) if not is_left else (4 + t * 6)
        pitch = -5
        roll = (8 if not is_left else -8)
        
        instance_feather(
            f"UnderCovert_{i}_{suffix}", mesh_covert,
            Vector((f_width, f_len, 1.0)),
            Vector((px, py, pz)),
            (math.radians(pitch), math.radians(roll), math.radians(yaw)),
            mat_white
        )

generate_wing_side(is_left=False)
generate_wing_side(is_left=True)

# -------------------------------------------------------------
# 4. Tail Feathers
# -------------------------------------------------------------
num_tail = 12
for i in range(num_tail):
    t = i / (num_tail - 1)
    angle_deg = -28 + t * 56
    
    len_factor = math.cos(math.radians(angle_deg * 0.8))
    f_len = 0.44 * len_factor
    f_width = 0.08
    
    px = (t - 0.5) * 0.08
    py = -0.40 - abs(t - 0.5) * 0.04
    pz = -0.01 + math.cos(math.radians(angle_deg)) * 0.015
    
    yaw = angle_deg
    pitch = -2
    roll = (t - 0.5) * 8
    
    instance_feather(
        f"Tail_{i}", mesh_secondary,
        Vector((f_width, f_len, 1.0)),
        Vector((px, py, pz)),
        (math.radians(pitch), math.radians(roll), math.radians(yaw)),
        mat_white
    )

# -------------------------------------------------------------
# 5. Feet / Talons
# -------------------------------------------------------------
for side in [-1, 1]:
    bm_leg = bmesh.new()
    bmesh.ops.create_cone(bm_leg, cap_ends=True, radius1=0.025, radius2=0.012, depth=0.14, segments=12)
    mesh_leg = bpy.data.meshes.new(f"LegMesh_{side}")
    bm_leg.to_mesh(mesh_leg)
    bm_leg.free()
    
    for p in mesh_leg.polygons:
        p.use_smooth = True
        
    obj_leg = bpy.data.objects.new(f"Leg_{side}", mesh_leg)
    obj_leg.location = (side * 0.05, -0.32, -0.06)
    obj_leg.rotation_euler = (math.radians(80), 0, math.radians(side * 10))
    obj_leg.data.materials.append(mat_yellow)
    add_obj(obj_leg)

# -------------------------------------------------------------
# Join Components into Final Model
# -------------------------------------------------------------
bpy.ops.object.select_all(action='DESELECT')
for obj in created_objects:
    obj.select_set(True)

bpy.context.view_layer.objects.active = obj_body
bpy.ops.object.join()

final_bird = bpy.context.view_layer.objects.active
final_bird.name = "Soaring_Raptor_Bird"
final_bird.location = (0, 0, 0)
