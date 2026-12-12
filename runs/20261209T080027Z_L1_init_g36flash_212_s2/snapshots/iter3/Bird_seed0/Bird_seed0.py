import bpy
import bmesh
import math
from mathutils import Vector, Matrix, Euler
import random

# Clear existing objects in scene
bpy.ops.object.select_all(action='SELECT')
bpy.ops.object.delete()

random.seed(42)

# ==============================================================================
# MATERIALS SETUP
# ==============================================================================

# 1. Main Body Material (Vertex color gradient for chest & head vs back)
mat_body = bpy.data.materials.new(name="Mat_BirdBody")
mat_body.use_nodes = True
nodes_body = mat_body.node_tree.nodes
links_body = mat_body.node_tree.links
nodes_body.clear()

node_out = nodes_body.new(type='ShaderNodeOutputMaterial')
node_bsdf = nodes_body.new(type='ShaderNodeBsdfPrincipled')
node_attr = nodes_body.new(type='ShaderNodeAttribute')
node_attr.attribute_name = "Col"

links_body.new(node_attr.outputs['Color'], node_bsdf.inputs['Base Color'])
node_bsdf.inputs['Roughness'].default_value = 0.75
links_body.new(node_bsdf.outputs['BSDF'], node_out.inputs['Surface'])

# 2. Dark Charcoal Feathers (Wings & Tail)
mat_dark = bpy.data.materials.new(name="Mat_DarkFeather")
mat_dark.use_nodes = True
bsdf_dark = mat_dark.node_tree.nodes.get("Principled BSDF")
bsdf_dark.inputs['Base Color'].default_value = (0.12, 0.13, 0.15, 1.0)
bsdf_dark.inputs['Roughness'].default_value = 0.65

# 3. White Feather Highlight Material
mat_white = bpy.data.materials.new(name="Mat_WhiteHighlight")
mat_white.use_nodes = True
bsdf_white = mat_white.node_tree.nodes.get("Principled BSDF")
bsdf_white.inputs['Base Color'].default_value = (0.92, 0.93, 0.95, 1.0)
bsdf_white.inputs['Roughness'].default_value = 0.55

# 4. Salmon Pink Beak Material
mat_beak = bpy.data.materials.new(name="Mat_Beak")
mat_beak.use_nodes = True
bsdf_beak = mat_beak.node_tree.nodes.get("Principled BSDF")
bsdf_beak.inputs['Base Color'].default_value = (0.96, 0.48, 0.38, 1.0)
bsdf_beak.inputs['Roughness'].default_value = 0.35

# 5. Orange-Red Feet Material
mat_feet = bpy.data.materials.new(name="Mat_Feet")
mat_feet.use_nodes = True
bsdf_feet = mat_feet.node_tree.nodes.get("Principled BSDF")
bsdf_feet.inputs['Base Color'].default_value = (0.92, 0.25, 0.08, 1.0)
bsdf_feet.inputs['Roughness'].default_value = 0.45

# 6. Eye Material (Glossy black)
mat_eye = bpy.data.materials.new(name="Mat_Eye")
mat_eye.use_nodes = True
bsdf_eye = mat_eye.node_tree.nodes.get("Principled BSDF")
bsdf_eye.inputs['Base Color'].default_value = (0.01, 0.01, 0.01, 1.0)
bsdf_eye.inputs['Roughness'].default_value = 0.05

# ==============================================================================
# HELPER GEOMETRY FUNCTIONS
# ==============================================================================

def create_cylinder_mesh(name, radius1=0.015, radius2=0.012, depth=0.2, segments=12):
    """Generates a smooth tapered cylinder mesh."""
    bm = bmesh.new()
    half_d = depth / 2.0
    
    r1_verts = [bm.verts.new((radius1 * math.cos(2 * math.pi * i / segments), radius1 * math.sin(2 * math.pi * i / segments), -half_d)) for i in range(segments)]
    r2_verts = [bm.verts.new((radius2 * math.cos(2 * math.pi * i / segments), radius2 * math.sin(2 * math.pi * i / segments), half_d)) for i in range(segments)]
    
    for i in range(segments):
        v1 = r1_verts[i]
        v2 = r1_verts[(i + 1) % segments]
        v3 = r2_verts[(i + 1) % segments]
        v4 = r2_verts[i]
        bm.faces.new((v1, v2, v3, v4))
        
    bm.faces.new(list(reversed(r1_verts)))
    bm.faces.new(r2_verts)
    
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    for f in mesh.polygons:
        f.use_smooth = True
    return mesh

# ==============================================================================
# 1. ANATOMICAL BIRD BODY & HEAD
# ==============================================================================

bpy.ops.mesh.primitive_uv_sphere_add(segments=48, ring_count=36, radius=1.0, location=(0, 0, 0))
body_obj = bpy.context.active_object
body_obj.name = "Bird_Body"

mesh = body_obj.data

# Deform base sphere into realistic plump bird silhouette with slender neck & head
for v in mesh.vertices:
    x, y, z = v.co.x, v.co.y, v.co.z
    
    if z < 0.25:
        # Torso & belly region
        t = (z + 1.0) / 1.25  # normalized 0.0 to 1.0
        
        rad_x = 0.17 * math.sin(t * math.pi * 0.85 + 0.15)
        rad_y = 0.23 * math.sin(t * math.pi * 0.85 + 0.15)
        
        x = x * rad_x
        if y >= 0:
            y = y * rad_y * 1.15  # Plump chest
        else:
            y = y * rad_y * 0.85  # Tapered rump
            
        z_new = 0.18 + t * 0.36
    else:
        # Upper neck and head region
        t = (z - 0.25) / 0.75  # normalized 0.0 to 1.0
        head_rad = 0.095 + 0.015 * math.sin(t * math.pi)
        
        x = x * head_rad * 0.88
        y = y * head_rad * 0.95 + 0.035 * t  # Shift head forward
        z_new = 0.54 + t * 0.19
        
    v.co = Vector((x, y, z_new))

# Vertex colors for soft transition between pale gray (head/chest) and dark charcoal (back)
color_layer = mesh.color_attributes.new(name="Col", type='FLOAT_COLOR', domain='POINT')
c_dark = Vector((0.12, 0.13, 0.15, 1.0))
c_light = Vector((0.78, 0.80, 0.84, 1.0))

for i, v in enumerate(mesh.vertices):
    co = v.co
    height_factor = (co.z - 0.18) / 0.55
    front_factor = (co.y + 0.1) / 0.35
    
    blend = height_factor * 0.45 + front_factor * 0.55
    blend = max(0.0, min(1.0, blend))
    
    if co.y < -0.02 and co.z < 0.52:
        blend *= 0.25
        
    final_col = c_dark.lerp(c_light, blend)
    color_layer.data[i].color = (final_col.x, final_col.y, final_col.z, final_col.w)

body_obj.data.materials.append(mat_body)

mod_sub = body_obj.modifiers.new("Subsurf", 'SUBSURF')
mod_sub.levels = 2
mod_sub.render_levels = 2
for f in mesh.polygons:
    f.use_smooth = True

# ==============================================================================
# 2. BEAK & EYES (Securely attached to head mesh)
# ==============================================================================

# Salmon-pink slightly curved shorebird beak
bm_beak = bmesh.new()
beak_length = 0.11
ring_segs = 16
length_segs = 10

beak_grid = []
for j in range(length_segs + 1):
    t = j / length_segs
    radius = (0.026 * (1.0 - t**0.85)) + 0.002
    y_pos = t * beak_length
    z_drop = -0.018 * (t**1.8)
    
    ring = []
    for i in range(ring_segs):
        ang = 2 * math.pi * i / ring_segs
        bx = radius * math.cos(ang) * 0.75
        bz = radius * math.sin(ang) + z_drop
        ring.append(bm_beak.verts.new((bx, y_pos, bz)))
    beak_grid.append(ring)

for j in range(length_segs):
    for i in range(ring_segs):
        v1 = beak_grid[j][i]
        v2 = beak_grid[j][(i + 1) % ring_segs]
        v3 = beak_grid[j + 1][(i + 1) % ring_segs]
        v4 = beak_grid[j + 1][i]
        bm_beak.faces.new((v1, v2, v3, v4))

beak_mesh = bpy.data.meshes.new("BeakMesh")
bm_beak.to_mesh(beak_mesh)
bm_beak.free()

beak_obj = bpy.data.objects.new("Beak", beak_mesh)
# Shifted backward to intersect fully with front of head geometry
beak_obj.location = Vector((0, 0.072, 0.665))
beak_obj.rotation_euler = Euler((math.radians(8), 0, 0))
beak_obj.data.materials.append(mat_beak)

mod_beak = beak_obj.modifiers.new("Subsurf", 'SUBSURF')
mod_beak.levels = 1
for f in beak_mesh.polygons:
    f.use_smooth = True
bpy.context.collection.objects.link(beak_obj)

# Glossy black eyes - positioned to firmly intersect sides of the head
for side in [-1, 1]:
    bpy.ops.mesh.primitive_uv_sphere_add(segments=16, ring_count=16, radius=0.014, location=(side * 0.048, 0.050, 0.672))
    eye_obj = bpy.context.active_object
    eye_obj.name = f"Eye_{'L' if side==-1 else 'R'}"
    eye_obj.data.materials.append(mat_eye)
    for f in eye_obj.data.polygons:
        f.use_smooth = True

# ==============================================================================
# 3. FOLDED WING VOLUMES & TAIL (Hugging body flanks naturally)
# ==============================================================================

def build_folded_wing_volume(name, side=-1):
    """Constructs a smooth 3D volumetric folded wing hugging the flank of the body."""
    bm = bmesh.new()
    sections_count = 10
    num_verts = 12
    rings = []
    
    for s in range(sections_count):
        t = s / (sections_count - 1)
        
        # Center trajectory hugging body side profile back toward rump
        cx = side * (0.115 + 0.02 * math.sin(t * math.pi * 0.75) - 0.09 * (t**1.8))
        cy = 0.07 - 0.38 * t
        cz = 0.48 - 0.11 * (t**0.8)
        
        # Cross section scale (thickness rx, vertical height rz)
        rx = 0.032 * (1.0 - 0.70 * t**1.3) + 0.003
        rz = (0.065 * math.sin((1.0 - t * 0.7) * math.pi * 0.8) + 0.008) * (1.0 - 0.55 * t)
        
        ring = []
        for i in range(num_verts):
            ang = 2 * math.pi * i / num_verts
            vx_local = rx * math.cos(ang)
            
            # Flatten slightly on inner side against torso flank
            if (side < 0 and vx_local > 0) or (side > 0 and vx_local < 0):
                vx_local *= 0.50
                
            vz_local = rz * math.sin(ang)
            
            vx = cx + vx_local
            vy = cy
            vz = cz + vz_local
            ring.append(bm.verts.new((vx, vy, vz)))
        rings.append(ring)
        
    for s in range(sections_count - 1):
        for i in range(num_verts):
            v1 = rings[s][i]
            v2 = rings[s][(i + 1) % num_verts]
            v3 = rings[s + 1][(i + 1) % num_verts]
            v4 = rings[s + 1][i]
            bm.faces.new((v1, v2, v3, v4))
            
    bm.faces.new(list(reversed(rings[0])))
    bm.faces.new(rings[-1])
    
    wmesh = bpy.data.meshes.new(name)
    bm.to_mesh(wmesh)
    bm.free()
    
    w_obj = bpy.data.objects.new(name, wmesh)
    w_obj.data.materials.append(mat_dark)
    
    mod_w = w_obj.modifiers.new("Subsurf", 'SUBSURF')
    mod_w.levels = 1
    for f in wmesh.polygons:
        f.use_smooth = True
        
    bpy.context.collection.objects.link(w_obj)
    return w_obj

# Main wing volumes for left and right side
wing_l = build_folded_wing_volume("Wing_Main_L", side=-1)
wing_r = build_folded_wing_volume("Wing_Main_R", side=1)

# Covert feather overlay plates & white highlight accents resting closely on wing volume
def add_wing_covert_details(side=-1):
    bm = bmesh.new()
    steps = 6
    rows = []
    for i in range(steps + 1):
        t = i / steps
        w = 0.042 * math.sin(t * math.pi)
        len_y = 0.18
        
        y = 0.05 - t * len_y
        x = side * (0.13 + 0.015 * math.sin(t * math.pi))
        z = 0.485 - t * 0.05
        
        v_mid = bm.verts.new((x, y, z + 0.005))
        v_l = bm.verts.new((x - w * 0.5, y, z))
        v_r = bm.verts.new((x + w * 0.5, y, z))
        rows.append((v_mid, v_l, v_r))
        
    for i in range(steps):
        v_m1, v_l1, v_r1 = rows[i]
        v_m2, v_l2, v_r2 = rows[i + 1]
        bm.faces.new((v_m1, v_m2, v_l2, v_l1))
        bm.faces.new((v_m1, v_r1, v_r2, v_m2))
        
    cmesh = bpy.data.meshes.new(f"CovertPatch_{side}")
    bm.to_mesh(cmesh)
    bm.free()
    
    c_obj = bpy.data.objects.new(f"Covert_{'L' if side==-1 else 'R'}", cmesh)
    c_obj.data.materials.append(mat_white)
    for f in cmesh.polygons:
        f.use_smooth = True
    bpy.context.collection.objects.link(c_obj)

add_wing_covert_details(side=-1)
add_wing_covert_details(side=1)

# Tail Assembly (Fan of flat overlapping tail feathers)
def create_tail():
    bm = bmesh.new()
    feather_count = 6
    length = 0.16
    
    for k in range(feather_count):
        t_f = (k / (feather_count - 1)) - 0.5  # -0.5 to 0.5
        angle = t_f * math.radians(22)
        
        center_x = t_f * 0.04
        start_y = -0.22
        start_z = 0.38
        
        steps = 5
        rows = []
        for i in range(steps + 1):
            t = i / steps
            w = 0.024 * math.sin(t * math.pi) if t > 0 else 0.005
            dist = t * length
            
            y = start_y - dist * math.cos(angle)
            x = center_x + dist * math.sin(angle)
            z = start_z - dist * 0.15 - 0.005 * (k % 2)
            
            v_m = bm.verts.new((x, y, z + 0.002))
            v_l = bm.verts.new((x - w * 0.5 * math.cos(angle), y - w * 0.5 * math.sin(angle), z))
            v_r = bm.verts.new((x + w * 0.5 * math.cos(angle), y + w * 0.5 * math.sin(angle), z))
            rows.append((v_m, v_l, v_r))
            
        for i in range(steps):
            v_m1, v_l1, v_r1 = rows[i]
            v_m2, v_l2, v_r2 = rows[i + 1]
            bm.faces.new((v_m1, v_m2, v_l2, v_l1))
            bm.faces.new((v_m1, v_r1, v_r2, v_m2))
            
    tmesh = bpy.data.meshes.new("TailMesh")
    bm.to_mesh(tmesh)
    bm.free()
    
    tail_obj = bpy.data.objects.new("Bird_Tail", tmesh)
    tail_obj.data.materials.append(mat_dark)
    for f in tmesh.polygons:
        f.use_smooth = True
    bpy.context.collection.objects.link(tail_obj)

create_tail()

# ==============================================================================
# 4. LEGS & CLAWED FEET (Orange-Red)
# ==============================================================================

def build_foot(side=-1):
    """Constructs orange-red leg and clawed foot in perching stance."""
    leg_objects = []
    
    hip_pos = Vector((side * 0.07, 0.01, 0.26))
    ankle_pos = Vector((side * 0.08, 0.03, 0.08))
    
    # Upper Feathered Thigh base
    bpy.ops.mesh.primitive_uv_sphere_add(segments=16, ring_count=12, radius=0.040, location=hip_pos)
    thigh_obj = bpy.context.active_object
    thigh_obj.name = f"Thigh_{'L' if side==-1 else 'R'}"
    thigh_obj.scale = (0.7, 1.0, 1.2)
    thigh_obj.data.materials.append(mat_body)
    leg_objects.append(thigh_obj)

    # Lower Leg (Tarsus) - Orange-red cylinder
    tarsus_mesh = create_cylinder_mesh(f"TarsusMesh_{side}", radius1=0.011, radius2=0.009, depth=0.18, segments=12)
    tarsus_obj = bpy.data.objects.new(f"Tarsus_{'L' if side==-1 else 'R'}", tarsus_mesh)
    tarsus_obj.location = hip_pos.lerp(ankle_pos, 0.5)
    
    dir_vec = (ankle_pos - hip_pos).normalized()
    rot_quat = Vector((0, 0, 1)).rotation_difference(dir_vec)
    tarsus_obj.rotation_mode = 'QUATERNION'
    tarsus_obj.rotation_quaternion = rot_quat
    tarsus_obj.data.materials.append(mat_feet)
    bpy.context.collection.objects.link(tarsus_obj)
    leg_objects.append(tarsus_obj)

    # Ankle Joint
    bpy.ops.mesh.primitive_uv_sphere_add(segments=12, ring_count=10, radius=0.013, location=ankle_pos)
    ankle_obj = bpy.context.active_object
    ankle_obj.name = f"Ankle_{'L' if side==-1 else 'R'}"
    ankle_obj.data.materials.append(mat_feet)

    # Toes (3 front, 1 hind hallux)
    toe_configs = [
        (math.radians(-28), 0.105),  # Inner front toe
        (math.radians(0),   0.125),  # Middle front toe
        (math.radians(28),  0.105),  # Outer front toe
        (math.radians(180), 0.075),  # Rear toe (Hallux)
    ]

    for toe_idx, (angle, toe_len) in enumerate(toe_configs):
        bm_toe = bmesh.new()
        segments = 6
        num_sides = 8
        ring_verts = []
        
        for i in range(segments + 1):
            t = i / segments
            knuckle = 0.002 * math.sin(t * math.pi * 3) if t < 0.8 else 0.0
            r = max(0.002, (0.0085 * (1.0 - t * 0.6)) + knuckle)
            
            fwd = t * toe_len
            drop = -0.05 * (t**1.5) if angle != math.radians(180) else -0.03 * (t**1.5)
            
            dx = fwd * math.sin(angle)
            dy = fwd * math.cos(angle)
            dz = drop
            
            ring = []
            for k in range(num_sides):
                rot_ang = 2 * math.pi * k / num_sides
                rx = r * math.cos(rot_ang)
                ry = r * math.sin(rot_ang)
                
                vx = dx + rx * math.cos(angle)
                vy = dy - rx * math.sin(angle)
                vz = dz + ry
                ring.append(bm_toe.verts.new((vx, vy, vz)))
            ring_verts.append(ring)

        for i in range(segments):
            for k in range(num_sides):
                v1 = ring_verts[i][k]
                v2 = ring_verts[i][(k + 1) % num_sides]
                v3 = ring_verts[i + 1][(k + 1) % num_sides]
                v4 = ring_verts[i + 1][k]
                bm_toe.faces.new((v1, v2, v3, v4))

        # Sharp claw tip cone
        claw_fwd = toe_len + 0.02
        claw_drop = (-0.05 if angle != math.radians(180) else -0.03) - 0.015
        claw_tip = Vector((claw_fwd * math.sin(angle), claw_fwd * math.cos(angle), claw_drop))
        
        v_claw = bm_toe.verts.new(claw_tip)
        for k in range(num_sides):
            v1 = ring_verts[segments][k]
            v2 = ring_verts[segments][(k + 1) % num_sides]
            bm_toe.faces.new((v1, v2, v_claw))

        toe_mesh = bpy.data.meshes.new(f"Toe_{side}_{toe_idx}")
        bm_toe.to_mesh(toe_mesh)
        bm_toe.free()
        
        toe_obj = bpy.data.objects.new(f"Toe_{'L' if side==-1 else 'R'}_{toe_idx}", toe_mesh)
        toe_obj.location = ankle_pos
        toe_obj.data.materials.append(mat_feet)
        for f in toe_mesh.polygons:
            f.use_smooth = True
            
        bpy.context.collection.objects.link(toe_obj)
        leg_objects.append(toe_obj)

    return leg_objects

build_foot(side=-1)  # Left foot
build_foot(side=1)   # Right foot

# ==============================================================================
# FINAL SELECTION & ALIGNMENT
# ==============================================================================

bpy.ops.object.select_all(action='DESELECT')
body_obj.select_set(True)
bpy.context.view_layer.objects.active = body_obj
