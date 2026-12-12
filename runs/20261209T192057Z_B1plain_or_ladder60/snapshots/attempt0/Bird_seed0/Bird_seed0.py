import bpy
import bmesh
import math
from mathutils import Vector, Matrix, Euler

# Clear existing objects in scene
bpy.ops.object.select_all(action='SELECT')
bpy.ops.object.delete(confirm=False)

# -------------------------------------------------------------
# MATERIALS
# -------------------------------------------------------------
def create_material(name, color, roughness=0.5, specular=0.5):
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    bsdf = nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs['Base Color'].default_value = color
        bsdf.inputs['Roughness'].default_value = roughness
        if 'Specular IOR Level' in bsdf.inputs:
            bsdf.inputs['Specular IOR Level'].default_value = specular
        elif 'Specular' in bsdf.inputs:
            bsdf.inputs['Specular'].default_value = specular
    return mat

mat_pale_gray = create_material("PaleGray_Plumage", (0.82, 0.84, 0.86, 1.0), roughness=0.75)
mat_dark_gray = create_material("DarkGray_Plumage", (0.22, 0.23, 0.25, 1.0), roughness=0.6)
mat_charcoal = create_material("Charcoal_Plumage", (0.10, 0.11, 0.12, 1.0), roughness=0.55)
mat_white = create_material("White_Highlight", (0.95, 0.96, 0.98, 1.0), roughness=0.5)
mat_beak = create_material("Salmon_Beak", (0.95, 0.42, 0.35, 1.0), roughness=0.35)
mat_feet = create_material("OrangeRed_Feet", (0.90, 0.22, 0.08, 1.0), roughness=0.4)
mat_eye = create_material("Eye_Black", (0.01, 0.01, 0.015, 1.0), roughness=0.05)
mat_claw = create_material("Claw_Dark", (0.12, 0.10, 0.09, 1.0), roughness=0.3)

# -------------------------------------------------------------
# 1. MAIN BODY & HEAD
# -------------------------------------------------------------
def create_body():
    mesh = bpy.data.meshes.new("BodyMesh")
    obj = bpy.data.objects.new("Bird_Body", mesh)
    bpy.context.collection.objects.link(obj)
    
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=32, v_segments=20, radius=0.18)
    
    for v in bm.verts:
        x, y, z = v.co.x, v.co.y, v.co.z
        tz = (z + 0.18) / 0.36
        chest_push = math.sin(tz * math.pi)
        
        if tz < 0.6:
            # Belly / Plump breast
            y_shift = chest_push * 0.07 if y > -0.02 else -chest_push * 0.03
            x_scale = 1.0 + chest_push * 0.25
            z_scale = 1.15
            v.co = Vector((x * x_scale, (y + y_shift) * 1.05, z * z_scale + 0.32))
        else:
            # Neck & Head
            head_t = (tz - 0.6) / 0.4
            head_scale = 0.75 + math.sin(head_t * math.pi) * 0.15
            y_shift = 0.03 + head_t * 0.04
            z_shift = 0.32 + head_t * 0.05
            v.co = Vector((x * head_scale, y * head_scale + y_shift, z * 1.1 + z_shift))

    bm.to_mesh(mesh)
    bm.free()
    
    subsurf = obj.modifiers.new(name="Subsurf", type='SUBSURF')
    subsurf.render_levels = 2
    subsurf.levels = 2
    
    mesh.materials.append(mat_pale_gray)
    mesh.materials.append(mat_dark_gray)
    
    for poly in mesh.polygons:
        center = poly.center
        if center.y < 0.02 and 0.32 < center.z < 0.52:
            poly.material_index = 1
            
    return obj

# -------------------------------------------------------------
# 2. BEAK
# -------------------------------------------------------------
def create_beak():
    # Upper Mandible
    bm_upper = bmesh.new()
    bmesh.ops.create_cone(
        bm_upper,
        cap_ends=True,
        cap_triangles=False,
        segments=16,
        radius1=0.022,
        radius2=0.002,
        depth=0.08
    )
    for v in bm_upper.verts:
        t = (v.co.z + 0.04) / 0.08
        v.co.x *= 0.75 * (1.0 - t * 0.2)
        v.co.y -= (t ** 2.2) * 0.015
        
    mesh_upper = bpy.data.meshes.new("UpperBeak")
    bm_upper.to_mesh(mesh_upper)
    bm_upper.free()
    
    obj_upper = bpy.data.objects.new("Beak_Upper", mesh_upper)
    bpy.context.collection.objects.link(obj_upper)
    obj_upper.rotation_euler = (math.radians(82), 0, 0)
    obj_upper.location = (0, 0.115, 0.515)
    obj_upper.data.materials.append(mat_beak)
    
    # Lower Mandible
    bm_lower = bmesh.new()
    bmesh.ops.create_cone(
        bm_lower,
        cap_ends=True,
        cap_triangles=False,
        segments=12,
        radius1=0.018,
        radius2=0.002,
        depth=0.065
    )
    for v in bm_lower.verts:
        t = (v.co.z + 0.0325) / 0.065
        v.co.x *= 0.65
        v.co.y -= (t ** 2) * 0.005
        
    mesh_lower = bpy.data.meshes.new("LowerBeak")
    bm_lower.to_mesh(mesh_lower)
    bm_lower.free()
    
    obj_lower = bpy.data.objects.new("Beak_Lower", mesh_lower)
    bpy.context.collection.objects.link(obj_lower)
    obj_lower.rotation_euler = (math.radians(87), 0, 0)
    obj_lower.location = (0, 0.112, 0.502)
    obj_lower.data.materials.append(mat_beak)

# -------------------------------------------------------------
# 3. EYES
# -------------------------------------------------------------
def create_eyes():
    for side in [-1, 1]:
        bm = bmesh.new()
        bmesh.ops.create_uvsphere(bm, u_segments=16, v_segments=12, radius=0.011)
        mesh = bpy.data.meshes.new(f"EyeMesh_{side}")
        bm.to_mesh(mesh)
        bm.free()
        
        obj = bpy.data.objects.new(f"Eye_{'L' if side > 0 else 'R'}", mesh)
        bpy.context.collection.objects.link(obj)
        obj.location = (side * 0.052, 0.082, 0.522)
        obj.scale = (0.7, 1.0, 1.0)
        obj.data.materials.append(mat_eye)
        
        # Eye Ring / Eyelid surround
        bm_ring = bmesh.new()
        bmesh.ops.create_uvsphere(bm_ring, u_segments=16, v_segments=12, radius=0.0135)
        for v in bm_ring.verts:
            v.co.x *= 0.35
            
        mesh_ring = bpy.data.meshes.new(f"EyeRingMesh_{side}")
        bm_ring.to_mesh(mesh_ring)
        bm_ring.free()
        
        ring_obj = bpy.data.objects.new(f"EyeRing_{'L' if side > 0 else 'R'}", mesh_ring)
        bpy.context.collection.objects.link(ring_obj)
        ring_obj.location = (side * 0.052, 0.082, 0.522)
        ring_obj.data.materials.append(mat_pale_gray)

# -------------------------------------------------------------
# 4. FOLDED WINGS WITH FEATHER HIGHLIGHTS
# -------------------------------------------------------------
def create_feather_shape(bm, length, width, thickness=0.002):
    verts = []
    steps = 8
    for i in range(steps + 1):
        t = i / steps
        y = t * length
        w = math.sin(t * math.pi) * width * (1.0 - 0.2 * t)
        z = math.sin(t * math.pi) * (width * 0.15)
        
        v0 = bm.verts.new((-w, y, z))
        v1 = bm.verts.new((0, y, z + thickness))
        v2 = bm.verts.new((w, y, z))
        verts.append((v0, v1, v2))
        
    for i in range(steps):
        v0_a, v1_a, v2_a = verts[i]
        v0_b, v1_b, v2_b = verts[i+1]
        
        bm.faces.new([v0_a, v1_a, v1_b, v0_b])
        bm.faces.new([v1_a, v2_a, v2_b, v1_b])
        
    bm.verts.ensure_lookup_table()

def create_wing(side):
    # Base Wing Shell
    bm = bmesh.new()
    bmesh.ops.create_icosphere(bm, subdivisions=2, radius=0.1)
    for v in bm.verts:
        v.co.x *= 0.22
        v.co.y *= 1.8
        v.co.z *= 0.9
        if v.co.y < 0:
            v.co.x -= (v.co.y ** 2) * 0.4
            
    mesh = bpy.data.meshes.new(f"WingBase_{side}")
    bm.to_mesh(mesh)
    bm.free()
    
    wing_obj = bpy.data.objects.new(f"Wing_{'L' if side > 0 else 'R'}", mesh)
    bpy.context.collection.objects.link(wing_obj)
    wing_obj.location = (side * 0.125, -0.02, 0.32)
    wing_obj.rotation_euler = (math.radians(25), math.radians(-10 * side), math.radians(-8 * side))
    wing_obj.data.materials.append(mat_charcoal)
    
    # Primary Flight Feathers
    bm_primaries = bmesh.new()
    num_primaries = 7
    for i in range(num_primaries):
        t = i / (num_primaries - 1)
        length = 0.22 + t * 0.05
        width = 0.022 - t * 0.003
        
        f_bm = bmesh.new()
        create_feather_shape(f_bm, length, width)
        
        rot = Euler((math.radians(-110 - i * 2), math.radians(side * (5 + i)), math.radians(side * -5)))
        loc = Vector((side * (i * 0.006), -i * 0.012, i * 0.005))
        
        bmesh.ops.transform(f_bm, matrix=Matrix.Translation(loc) @ rot.to_matrix().to_4x4(), verts=f_bm.verts)
        
        temp_m = bpy.data.meshes.new("temp")
        f_bm.to_mesh(temp_m)
        bm_primaries.from_mesh(temp_m)
        bpy.data.meshes.remove(temp_m)
        f_bm.free()
        
    mesh_primaries = bpy.data.meshes.new(f"Primaries_{side}")
    bm_primaries.to_mesh(mesh_primaries)
    bm_primaries.free()
    
    prim_obj = bpy.data.objects.new(f"Wing_Primaries_{'L' if side > 0 else 'R'}", mesh_primaries)
    bpy.context.collection.objects.link(prim_obj)
    prim_obj.location = (side * 0.11, -0.05, 0.34)
    prim_obj.data.materials.append(mat_charcoal)
    
    # Wing Coverts with White Highlights
    bm_coverts = bmesh.new()
    bm_white_tips = bmesh.new()
    
    rows, cols = 4, 6
    for r in range(rows):
        for c in range(cols):
            f_len = 0.05 - r * 0.005
            f_w = 0.016
            
            f_bm = bmesh.new()
            create_feather_shape(f_bm, f_len, f_w)
            
            x_pos = side * (0.01 + r * 0.008)
            y_pos = -0.06 + c * 0.035 - (r * 0.01)
            z_pos = 0.04 - r * 0.02 + math.sin(c * 0.5) * 0.01
            
            rot = Euler((math.radians(-75 - c * 5), math.radians(side * (15 + r * 5)), math.radians(side * -10)))
            loc = Vector((x_pos, y_pos, z_pos))
            
            bmesh.ops.transform(f_bm, matrix=Matrix.Translation(loc) @ rot.to_matrix().to_4x4(), verts=f_bm.verts)
            
            temp_m = bpy.data.meshes.new("temp")
            f_bm.to_mesh(temp_m)
            
            if (r + c) % 3 == 0 or (r == 1 and c % 2 == 1):
                bm_white_tips.from_mesh(temp_m)
            else:
                bm_coverts.from_mesh(temp_m)
                
            bpy.data.meshes.remove(temp_m)
            f_bm.free()
            
    mesh_cov = bpy.data.meshes.new(f"Coverts_Dark_{side}")
    bm_coverts.to_mesh(mesh_cov)
    bm_coverts.free()
    obj_cov = bpy.data.objects.new(f"Wing_Coverts_{'L' if side > 0 else 'R'}", mesh_cov)
    bpy.context.collection.objects.link(obj_cov)
    obj_cov.location = (side * 0.12, 0.0, 0.30)
    obj_cov.data.materials.append(mat_charcoal)
    
    mesh_white_cov = bpy.data.meshes.new(f"Coverts_White_{side}")
    bm_white_tips.to_mesh(mesh_white_cov)
    bm_white_tips.free()
    obj_white_cov = bpy.data.objects.new(f"Wing_Highlights_{'L' if side > 0 else 'R'}", mesh_white_cov)
    bpy.context.collection.objects.link(obj_white_cov)
    obj_white_cov.location = (side * 0.1205, 0.001, 0.3005)
    obj_white_cov.data.materials.append(mat_white)

# -------------------------------------------------------------
# 5. TAIL
# -------------------------------------------------------------
def create_tail():
    bm = bmesh.new()
    num_feathers = 10
    
    for i in range(num_feathers):
        angle = (i - (num_feathers - 1) / 2.0) * 4.0
        f_bm = bmesh.new()
        create_feather_shape(f_bm, length=0.20, width=0.024)
        
        rot = Euler((math.radians(-125), math.radians(angle), 0))
        loc = Vector((i * 0.004 - 0.018, -i * 0.002, 0))
        
        bmesh.ops.transform(f_bm, matrix=Matrix.Translation(loc) @ rot.to_matrix().to_4x4(), verts=f_bm.verts)
        temp_m = bpy.data.meshes.new("temp")
        f_bm.to_mesh(temp_m)
        bm.from_mesh(temp_m)
        bpy.data.meshes.remove(temp_m)
        f_bm.free()
        
    mesh = bpy.data.meshes.new("TailMesh")
    bm.to_mesh(mesh)
    bm.free()
    
    tail_obj = bpy.data.objects.new("Bird_Tail", mesh)
    bpy.context.collection.objects.link(tail_obj)
    tail_obj.location = (0, -0.14, 0.28)
    tail_obj.data.materials.append(mat_charcoal)

# -------------------------------------------------------------
# 6. LEGS & FEET
# -------------------------------------------------------------
def create_toe(bm_feet, bm_claws, start_pos, direction, length, num_joints=3, toe_radius=0.004):
    curr_pos = Vector(start_pos)
    dir_norm = Vector(direction).normalized()
    seg_len = length / num_joints
    
    prev_ring = None
    joint_center = curr_pos
    
    for j in range(num_joints + 1):
        curve_down = Vector((0, 0, -0.0015 * (j ** 1.5)))
        joint_center = curr_pos + dir_norm * (j * seg_len) + curve_down
        r = toe_radius * (1.2 if (0 < j < num_joints) else (1.0 - j * 0.15))
        
        ring_verts = []
        segments = 8
        
        up = Vector((0, 0, 1))
        if abs(dir_norm.dot(up)) > 0.9:
            up = Vector((1, 0, 0))
        side_vec = dir_norm.cross(up).normalized()
        up_vec = side_vec.cross(dir_norm).normalized()
        
        for s in range(segments):
            angle = (s / segments) * 2 * math.pi
            v_offset = (side_vec * math.cos(angle) + up_vec * math.sin(angle)) * r
            v = bm_feet.verts.new(joint_center + v_offset)
            ring_verts.append(v)
            
        if prev_ring:
            for s in range(segments):
                s_next = (s + 1) % segments
                bm_feet.faces.new([prev_ring[s], prev_ring[s_next], ring_verts[s_next], ring_verts[s]])
                
        prev_ring = ring_verts
        
    # Claw
    claw_bm = bmesh.new()
    bmesh.ops.create_cone(
        claw_bm,
        cap_ends=True,
        segments=8,
        radius1=toe_radius * 0.8,
        radius2=0.0005,
        depth=0.014
    )
    for v in claw_bm.verts:
        t = (v.co.z + 0.007) / 0.014
        v.co.y += (t ** 2) * 0.004
        v.co.x *= 0.7
        
    claw_rot = dir_norm.to_track_quat('Z', 'Y').to_matrix().to_4x4()
    claw_rot = claw_rot @ Matrix.Rotation(math.radians(-70), 4, 'X')
    claw_loc = Matrix.Translation(joint_center + dir_norm * 0.006 - Vector((0, 0, 0.002)))
    
    bmesh.ops.transform(claw_bm, matrix=claw_loc @ claw_rot, verts=claw_bm.verts)
    temp_m = bpy.data.meshes.new("temp")
    claw_bm.to_mesh(temp_m)
    bm_claws.from_mesh(temp_m)
    bpy.data.meshes.remove(temp_m)
    claw_bm.free()

def create_legs_and_feet():
    bm_feet = bmesh.new()
    bm_claws = bmesh.new()
    
    for side in [-1, 1]:
        leg_x = side * 0.048
        
        # Feathered Upper Thigh
        bm_thigh = bmesh.new()
        bmesh.ops.create_cone(
            bm_thigh,
            cap_ends=True,
            segments=12,
            radius1=0.032,
            radius2=0.012,
            depth=0.09
        )
        mesh_thigh = bpy.data.meshes.new(f"Thigh_{side}")
        bm_thigh.to_mesh(mesh_thigh)
        bm_thigh.free()
        
        thigh_obj = bpy.data.objects.new(f"Leg_Thigh_{'L' if side > 0 else 'R'}", mesh_thigh)
        bpy.context.collection.objects.link(thigh_obj)
        thigh_obj.location = (leg_x, 0.01, 0.20)
        thigh_obj.rotation_euler = (math.radians(15), math.radians(-side * 5), 0)
        thigh_obj.data.materials.append(mat_pale_gray)
        
        # Lower Leg Tarsus
        tarsus_top = Vector((leg_x, 0.02, 0.16))
        tarsus_bottom = Vector((leg_x, 0.025, 0.04))
        
        bm_tarsus = bmesh.new()
        bmesh.ops.create_cone(
            bm_tarsus,
            cap_ends=True,
            segments=12,
            radius1=0.007,
            radius2=0.0055,
            depth=(tarsus_top - tarsus_bottom).length
        )
        tarsus_mid = (tarsus_top + tarsus_bottom) / 2.0
        tarsus_dir = (tarsus_bottom - tarsus_top).normalized()
        tarsus_rot = tarsus_dir.to_track_quat('Z', 'Y').to_matrix().to_4x4()
        
        bmesh.ops.transform(bm_tarsus, matrix=Matrix.Translation(tarsus_mid) @ tarsus_rot, verts=bm_tarsus.verts)
        temp_m = bpy.data.meshes.new("temp")
        bm_tarsus.to_mesh(temp_m)
        bm_feet.from_mesh(temp_m)
        bpy.data.meshes.remove(temp_m)
        bm_tarsus.free()
        
        foot_center = tarsus_bottom
        # 3 Forward toes, 1 Back toe
        create_toe(bm_feet, bm_claws, start_pos=foot_center, direction=(0.0, 1.0, -0.35), length=0.062, num_joints=3)
        create_toe(bm_feet, bm_claws, start_pos=foot_center, direction=(-side * 0.4, 0.9, -0.35), length=0.052, num_joints=3)
        create_toe(bm_feet, bm_claws, start_pos=foot_center, direction=(side * 0.55, 0.8, -0.35), length=0.050, num_joints=3)
        create_toe(bm_feet, bm_claws, start_pos=foot_center, direction=(0.0, -0.95, -0.2), length=0.028, num_joints=2)

    mesh_feet = bpy.data.meshes.new("OrangeFeetMesh")
    bm_feet.to_mesh(mesh_feet)
    bm_feet.free()
    feet_obj = bpy.data.objects.new("Bird_Feet", mesh_feet)
    bpy.context.collection.objects.link(feet_obj)
    feet_obj.data.materials.append(mat_feet)
    
    mesh_claws = bpy.data.meshes.new("ClawsMesh")
    bm_claws.to_mesh(mesh_claws)
    bm_claws.free()
    claws_obj = bpy.data.objects.new("Bird_Claws", mesh_claws)
    bpy.context.collection.objects.link(claws_obj)
    claws_obj.data.materials.append(mat_claw)

# -------------------------------------------------------------
# 7. CHEST FEATHER TUFTS / TEXTURE
# -------------------------------------------------------------
def create_feather_tufts():
    bm = bmesh.new()
    for r in range(5):
        y_pos = 0.07 + r * 0.012
        z_pos = 0.36 + r * 0.025
        num_tufts = 6 - r
        for i in range(num_tufts):
            x_pos = (i - (num_tufts - 1) / 2.0) * 0.022
            f_bm = bmesh.new()
            create_feather_shape(f_bm, length=0.025, width=0.012)
            rot = Euler((math.radians(20 + r * 5), math.radians(x_pos * 200), 0))
            loc = Vector((x_pos, y_pos - abs(x_pos)*0.2, z_pos))
            
            bmesh.ops.transform(f_bm, matrix=Matrix.Translation(loc) @ rot.to_matrix().to_4x4(), verts=f_bm.verts)
            temp_m = bpy.data.meshes.new("temp")
            f_bm.to_mesh(temp_m)
            bm.from_mesh(temp_m)
            bpy.data.meshes.remove(temp_m)
            f_bm.free()
            
    mesh = bpy.data.meshes.new("ChestTuftsMesh")
    bm.to_mesh(mesh)
    bm.free()
    
    tufts_obj = bpy.data.objects.new("Bird_Chest_Tufts", mesh)
    bpy.context.collection.objects.link(tufts_obj)
    tufts_obj.data.materials.append(mat_pale_gray)

# -------------------------------------------------------------
# BUILD AND ASSEMBLY
# -------------------------------------------------------------
body_obj = create_body()
create_beak()
create_eyes()
create_wing(side=1)
create_wing(side=-1)
create_tail()
create_legs_and_feet()
create_feather_tufts()

# Parent parts to body & smooth shading
for obj in bpy.context.collection.objects:
    if obj.type == 'MESH':
        for poly in obj.data.polygons:
            poly.use_smooth = True
        if obj != body_obj:
            obj.parent = body_obj

body_obj.location = (0, 0, 0)
