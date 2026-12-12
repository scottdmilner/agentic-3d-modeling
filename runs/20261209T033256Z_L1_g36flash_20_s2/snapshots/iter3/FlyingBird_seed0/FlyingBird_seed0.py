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
# Base Feather Geometry Generators (Normalized Scale: length=1, width=1)
# -------------------------------------------------------------
def create_feather_mesh(name, curve_z=0.04, slotted=False):
    bm = bmesh.new()
    segments = 14
    v_mid_list = []
    v_left_list = []
    v_right_list = []
    
    for i in range(segments + 1):
        t = i / segments
        y = -t
        
        # Realistic feather width profile
        if slotted and t > 0.55:
            t_slot = (t - 0.55) / 0.45
            w_factor = math.sin(t * math.pi * 0.8) * (1.0 - t_slot * 0.5)
        else:
            w_factor = math.sin(math.pow(t, 0.45) * math.pi * 0.9)
        
        w_factor = max(0.02, w_factor)
        w = w_factor
        
        z = -math.sin(t * math.pi) * curve_z
        
        # Central rachis spine slightly elevated
        vm = bm.verts.new((0, y, z + 0.005 * (1.0 - t)))
        vl = bm.verts.new((-w * 0.5, y, z))
        vr = bm.verts.new((w * 0.5, y, z))
        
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

mesh_primary = create_feather_mesh("Mesh_Primary", curve_z=0.05, slotted=True)
mesh_secondary = create_feather_mesh("Mesh_Secondary", curve_z=0.03, slotted=False)
mesh_covert = create_feather_mesh("Mesh_Covert", curve_z=0.02, slotted=False)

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
# 1. Torso & Body Mesh (Sculpted Raptor Silhouette)
# -------------------------------------------------------------
bm_body = bmesh.new()

rings_data = [
    (0.38, 0.05, 0.09, 0.09),    # Neck base
    (0.24, 0.03, 0.18, 0.16),    # Upper chest / shoulders
    (0.08, 0.00, 0.20, 0.18),    # Deep pectoral chest
    (-0.10, -0.01, 0.17, 0.15),  # Mid torso
    (-0.26, -0.01, 0.13, 0.11),  # Lower belly
    (-0.42, -0.01, 0.08, 0.07),  # Rump
    (-0.52, -0.01, 0.04, 0.03),  # Tail root
]

num_ring_verts = 16
ring_v_lists = []

for y_pos, z_pos, rx, rz in rings_data:
    r_verts = []
    for r in range(num_ring_verts):
        ang = r * math.pi * 2 / num_ring_verts
        vx = math.sin(ang) * rx
        cos_a = math.cos(ang)
        # Deepen chest keel on underside
        vz_scale = 1.25 if (cos_a < 0 and y_pos > -0.15) else 0.95
        vz = cos_a * rz * vz_scale + z_pos
        r_verts.append(bm_body.verts.new((vx, y_pos, vz)))
    ring_v_lists.append(r_verts)

for i in range(len(rings_data) - 1):
    for r in range(num_ring_verts):
        r_next = (r + 1) % num_ring_verts
        bm_body.faces.new((
            ring_v_lists[i][r],
            ring_v_lists[i+1][r],
            ring_v_lists[i+1][r_next],
            ring_v_lists[i][r_next]
        ))

# Cap front and back
bm_body.faces.new(ring_v_lists[0][::-1])
bm_body.faces.new(ring_v_lists[-1])

mesh_body = bpy.data.meshes.new("BodyMesh")
bm_body.to_mesh(mesh_body)
bm_body.free()

for p in mesh_body.polygons:
    p.use_smooth = True

obj_body = bpy.data.objects.new("Body", mesh_body)

# Add subdivision modifier for smooth organic curvature
subsurf = obj_body.modifiers.new(name="Subsurf", type='SUBSURF')
subsurf.levels = 2
subsurf.render_levels = 2

obj_body.data.materials.append(mat_redbrown)
obj_body.data.materials.append(mat_white)

for p in obj_body.data.polygons:
    if p.center.z < 0.01 or p.center.y > 0.15:
        p.material_index = 1
    else:
        p.material_index = 0

add_obj(obj_body)

# Apply subsurf to obj_body before joining
bpy.context.view_layer.objects.active = obj_body
bpy.ops.object.modifier_apply(modifier="Subsurf")

# -------------------------------------------------------------
# 2. Head, Beak & Eyes
# -------------------------------------------------------------
bm_head = bmesh.new()
bmesh.ops.create_icosphere(bm_head, subdivisions=3, radius=0.13)
for v in bm_head.verts:
    v.co.y *= 1.3
    v.co.x *= 0.95
    if v.co.z > 0.03 and v.co.y > 0.02:
        v.co.z += 0.025
        v.co.y += 0.02

mesh_head = bpy.data.meshes.new("HeadMesh")
bm_head.to_mesh(mesh_head)
bm_head.free()

for p in mesh_head.polygons:
    p.use_smooth = True

obj_head = bpy.data.objects.new("Head", mesh_head)
obj_head.location = (0, 0.44, 0.06)
obj_head.data.materials.append(mat_white)
add_obj(obj_head)

bm_beak = bmesh.new()
bmesh.ops.create_cone(bm_beak, cap_ends=True, radius1=0.065, radius2=0.005, depth=0.22, segments=16)
for v in bm_beak.verts:
    y_orig = v.co.z
    z_orig = -v.co.y
    v.co.y = y_orig
    v.co.z = z_orig
    if v.co.y > 0.04:
        t_hook = (v.co.y - 0.04) / 0.18
        v.co.z -= t_hook * t_hook * 0.13

mesh_beak = bpy.data.meshes.new("BeakMesh")
bm_beak.to_mesh(mesh_beak)
bm_beak.free()

for p in mesh_beak.polygons:
    p.use_smooth = True

obj_beak = bpy.data.objects.new("Beak", mesh_beak)
obj_beak.location = (0, 0.57, 0.04)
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
    obj_eye.location = (side * 0.09, 0.50, 0.09)
    obj_eye.data.materials.append(mat_black)
    add_obj(obj_eye)

# -------------------------------------------------------------
# 3. Wings Generation (Solid, Overlapping Feather Layers)
# -------------------------------------------------------------
def generate_wing_side(is_left=False):
    sx = -1.0 if is_left else 1.0
    suffix = "L" if is_left else "R"

    # Wing structural arm
    bm_arm = bmesh.new()
    curve_pts = [
        Vector((0.15 * sx, 0.14, 0.02)),
        Vector((0.55 * sx, 0.10, 0.05)),
        Vector((0.95 * sx, 0.00, 0.07)),
        Vector((1.50 * sx, -0.16, 0.10))
    ]
    
    steps = 14
    rings = []
    for i in range(steps):
        t = i / (steps - 1)
        p0 = curve_pts[0].lerp(curve_pts[1], t)
        p1 = curve_pts[1].lerp(curve_pts[2], t)
        p2 = curve_pts[2].lerp(curve_pts[3], t)
        q0 = p0.lerp(p1, t)
        q1 = p1.lerp(p2, t)
        center = q0.lerp(q1, t)
        
        radius = (0.08 * (1.0 - t * 0.65))
        ring_verts = []
        num_ring = 8
        for r in range(num_ring):
            ang = r * math.pi * 2 / num_ring
            rx = math.cos(ang) * radius * 0.7
            rz = math.sin(ang) * radius * 0.8
            ry = -radius * 0.9 * (0.5 + 0.5 * math.cos(ang))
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

    # --- A. Secondary Feathers (Forearm to Wing Base) ---
    num_secondaries = 16
    for i in range(num_secondaries):
        t = i / (num_secondaries - 1)
        px = (0.15 + t * 0.72) * sx
        py = 0.08 - t * 0.08
        pz = 0.02 + t * 0.03
        
        f_len = 0.42 + t * 0.04
        f_width = 0.16  # Wide overlap relative to ~0.048 spacing step
        
        yaw = (-6 - t * 8) if not is_left else (6 + t * 8)
        pitch = 3
        roll = (-12 if not is_left else 12)
        
        mat = mat_redbrown if i < 8 else mat_dark
        
        instance_feather(
            f"Secondary_{i}_{suffix}", mesh_secondary,
            Vector((f_width, f_len, 1.0)),
            Vector((px, py, pz)),
            (math.radians(pitch), math.radians(roll), math.radians(yaw)),
            mat
        )

    # --- B. Primary Feathers (Hand / Wingtip) ---
    num_primaries = 12
    for i in range(num_primaries):
        t = i / (num_primaries - 1)
        px = (0.86 + t * 0.68) * sx
        py = 0.00 - t * 0.16
        pz = 0.05 + t * 0.04
        
        f_len = 0.46 + 0.16 * math.sin(t * math.pi * 0.85)
        f_width = 0.15 - t * 0.02
        
        yaw = (-14 - t * 34) if not is_left else (14 + t * 34)
        pitch = 5 + t * 3
        roll = (-10 + t * 4) if not is_left else (10 - t * 4)
        
        mat = mat_black if t > 0.5 else mat_dark
        
        instance_feather(
            f"Primary_{i}_{suffix}", mesh_primary,
            Vector((f_width, f_len, 1.0)),
            Vector((px, py, pz)),
            (math.radians(pitch), math.radians(roll), math.radians(yaw)),
            mat
        )

    # --- C. Upper Coverts (Dorsal Side - Layered Overlap) ---
    # Greater Coverts (Row 1)
    num_cov1 = 18
    for i in range(num_cov1):
        t = i / (num_cov1 - 1)
        px = (0.14 + t * 1.30) * sx
        py = 0.10 - t * 0.15
        pz = 0.035 + t * 0.045
        
        f_len = 0.28 - t * 0.05
        f_width = 0.14
        
        yaw = (-7 - t * 24) if not is_left else (7 + t * 24)
        pitch = 4
        roll = (-10 if not is_left else 10)
        
        mat = mat_redbrown if t < 0.55 else mat_dark
        
        instance_feather(
            f"GreaterCovert_{i}_{suffix}", mesh_covert,
            Vector((f_width, f_len, 1.0)),
            Vector((px, py, pz)),
            (math.radians(pitch), math.radians(roll), math.radians(yaw)),
            mat
        )

    # Median Coverts (Row 2)
    num_cov2 = 20
    for i in range(num_cov2):
        t = i / (num_cov2 - 1)
        px = (0.13 + t * 1.25) * sx
        py = 0.12 - t * 0.14
        pz = 0.045 + t * 0.045
        
        f_len = 0.20 - t * 0.04
        f_width = 0.12
        
        yaw = (-8 - t * 22) if not is_left else (8 + t * 22)
        pitch = 4
        roll = (-9 if not is_left else 9)
        
        mat = mat_redbrown if t < 0.65 else mat_dark
        
        instance_feather(
            f"MedianCovert_{i}_{suffix}", mesh_covert,
            Vector((f_width, f_len, 1.0)),
            Vector((px, py, pz)),
            (math.radians(pitch), math.radians(roll), math.radians(yaw)),
            mat
        )

    # Lesser Coverts (Row 3 - Leading Edge Fill)
    num_cov3 = 22
    for i in range(num_cov3):
        t = i / (num_cov3 - 1)
        px = (0.12 + t * 1.20) * sx
        py = 0.14 - t * 0.14
        pz = 0.05 + t * 0.04
        
        f_len = 0.14 - t * 0.03
        f_width = 0.10
        
        yaw = (-9 - t * 20) if not is_left else (9 + t * 20)
        pitch = 3
        roll = (-8 if not is_left else 8)
        
        mat = mat_redbrown if t < 0.7 else mat_dark
        
        instance_feather(
            f"LesserCovert_{i}_{suffix}", mesh_covert,
            Vector((f_width, f_len, 1.0)),
            Vector((px, py, pz)),
            (math.radians(pitch), math.radians(roll), math.radians(yaw)),
            mat
        )

    # --- D. Underside Coverts (Ventral Side - White to Dark Transition) ---
    num_under = 16
    for i in range(num_under):
        t = i / (num_under - 1)
        px = (0.14 + t * 1.15) * sx
        py = 0.08 - t * 0.12
        pz = 0.00 + t * 0.03
        
        f_len = 0.25 - t * 0.04
        f_width = 0.14
        
        yaw = (-6 - t * 22) if not is_left else (6 + t * 22)
        pitch = -4
        roll = (8 if not is_left else -8)
        
        # Color gradient on underside: White -> RedBrown -> Dark
        if t < 0.40:
            mat_u = mat_white
        elif t < 0.70:
            mat_u = mat_redbrown
        else:
            mat_u = mat_dark
        
        instance_feather(
            f"UnderCovert_{i}_{suffix}", mesh_covert,
            Vector((f_width, f_len, 1.0)),
            Vector((px, py, pz)),
            (math.radians(pitch), math.radians(roll), math.radians(yaw)),
            mat_u
        )

generate_wing_side(is_left=False)
generate_wing_side(is_left=True)

# -------------------------------------------------------------
# 4. Tail Feathers (Fanned Rectrices)
# -------------------------------------------------------------
num_tail = 12
for i in range(num_tail):
    t = i / (num_tail - 1)
    angle_deg = -32 + t * 64
    
    len_factor = math.cos(math.radians(angle_deg * 0.75))
    f_len = 0.46 * len_factor
    f_width = 0.14
    
    px = (t - 0.5) * 0.10
    py = -0.44 - abs(t - 0.5) * 0.05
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
    obj_leg.location = (side * 0.05, -0.34, -0.06)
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
