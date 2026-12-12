import bpy
import bmesh
import math
from mathutils import Vector, Matrix, Euler
import random

# Clear existing objects in scene
bpy.ops.object.select_all(action='SELECT')
bpy.ops.object.delete()

random.seed(101)

# ==============================================================================
# MATERIALS SETUP
# ==============================================================================

# 1. Main Body Material (Uses Vertex Color gradient for pale gray head/chest & charcoal back)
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

# 6. Eye Material
mat_eye = bpy.data.materials.new(name="Mat_Eye")
mat_eye.use_nodes = True
bsdf_eye = mat_eye.node_tree.nodes.get("Principled BSDF")
bsdf_eye.inputs['Base Color'].default_value = (0.01, 0.01, 0.01, 1.0)
bsdf_eye.inputs['Roughness'].default_value = 0.05

# ==============================================================================
# HELPER MESH GENERATORS
# ==============================================================================

def create_cylinder_mesh(name, radius1=0.015, radius2=0.012, depth=0.2, segments=12):
    """Generates a parametric tapered cylinder mesh cleanly using stored references."""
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

def create_feather_mesh(name, length=0.18, width=0.038, curve=0.005):
    """Generates a procedural feather blade mesh hugging the body contour cleanly."""
    bm = bmesh.new()
    steps = 6
    rows = []
    for i in range(steps + 1):
        t = i / steps
        w = width * math.sin(t * math.pi) if t > 0 else 0.003
        y = t * length
        z = -curve * math.sin(t * math.pi)
        
        v_mid = bm.verts.new((0, y, z + 0.001))
        v_left = bm.verts.new((-w * 0.5, y, z))
        v_right = bm.verts.new((w * 0.5, y, z))
        rows.append((v_mid, v_left, v_right))
        
    for i in range(steps):
        v_mid1, v_left1, v_right1 = rows[i]
        v_mid2, v_left2, v_right2 = rows[i + 1]
        bm.faces.new((v_mid1, v_mid2, v_left2, v_left1))
        bm.faces.new((v_mid1, v_right1, v_right2, v_mid2))
        
    fmesh = bpy.data.meshes.new(name)
    bm.to_mesh(fmesh)
    bm.free()
    for f in fmesh.polygons:
        f.use_smooth = True
    return fmesh

def get_flat_feather_rotation(pos, side):
    """Computes orientation matrix so feather lies perfectly flush against flank contour."""
    # Outward normal from body flank
    n_vec = Vector((side * 0.9, (pos.y - 0.0) * 0.3, (pos.z - 0.65) * 0.3)).normalized()
    # Backward sweep direction along wing length
    y_vec = Vector((side * -0.1, -0.85, -0.45)).normalized()
    # Tangent across wing height
    x_vec = n_vec.cross(y_vec).normalized()
    # Strict orthogonal outward normal
    z_vec = y_vec.cross(x_vec).normalized()
    
    mat = Matrix((
        (x_vec.x, y_vec.x, z_vec.x),
        (x_vec.y, y_vec.y, z_vec.y),
        (x_vec.z, y_vec.z, z_vec.z)
    ))
    return mat.to_euler()

# ==============================================================================
# BIRD BODY & HEAD GEOMETRY (SMOOTH ROUNDED CROWN & BODY OVAL)
# ==============================================================================

bpy.ops.mesh.primitive_uv_sphere_add(segments=48, ring_count=36, radius=1.0, location=(0, 0, 0))
body_obj = bpy.context.active_object
body_obj.name = "Bird_Body"

mesh = body_obj.data

# Smooth, continuous deformation into an upright plump shorebird body with a rounded head crown
for v in mesh.vertices:
    x, y, z = v.co
    t = (z + 1.0) / 2.0  # 0 at bottom pole, 1 at top pole
    
    # Smooth vertical stretch
    z_out = 0.22 + 0.85 * (t + 0.03 * math.sin(t * math.pi))
    
    # Radii profile: smooth transition between body belly, neck, and rounded head dome
    if t < 0.70:
        # Torso profile
        s_base = 0.18 + 0.12 * math.sin((t / 0.70) * math.pi * 0.8 + 0.3)
        scale_x = s_base
        scale_y = s_base * 1.12 if y > 0 else s_base * 0.95
    else:
        # Neck to Head dome profile (retains smooth spherical cap at top pole)
        tn = (t - 0.70) / 0.30
        s_head = 0.15 + 0.03 * math.sin(tn * math.pi * 0.7)
        scale_x = s_head
        scale_y = s_head * 1.05 if y > 0 else s_head * 0.95
    
    # Smooth chest projection
    y_off = 0.06 * math.exp(-(((t - 0.35) / 0.25) ** 2)) + 0.02 * math.exp(-(((t - 0.88) / 0.12) ** 2))
    
    v.co = Vector((x * scale_x, y * scale_y + y_off, z_out))

# Procedural vertex colors for feather plumage transition (Light chest/head, dark back)
color_layer = mesh.color_attributes.new(name="Col", type='FLOAT_COLOR', domain='POINT')
c_dark = Vector((0.12, 0.13, 0.15, 1.0))       # Dark charcoal back
c_light = Vector((0.78, 0.80, 0.84, 1.0))      # Pale gray chest/head

for i, v in enumerate(mesh.vertices):
    co = v.co
    height_factor = (co.z - 0.22) / 0.85
    front_factor = (co.y + 0.10) / 0.35
    
    blend = height_factor * 0.4 + front_factor * 0.6
    blend = max(0.0, min(1.0, blend))
    
    if co.y < 0.0:
        blend *= 0.3
        
    final_col = c_dark.lerp(c_light, blend)
    color_layer.data[i].color = (final_col.x, final_col.y, final_col.z, final_col.w)

body_obj.data.materials.append(mat_body)

mod_sub = body_obj.modifiers.new("Subsurf", 'SUBSURF')
mod_sub.levels = 2
mod_sub.render_levels = 2
for f in mesh.polygons:
    f.use_smooth = True

# ==============================================================================
# BEAK & EMBEDDED EYES
# ==============================================================================

# Salmon-pink slightly curved beak
bm_beak = bmesh.new()
beak_length = 0.20
ring_segs = 16
length_segs = 8

beak_grid = []
for j in range(length_segs + 1):
    t = j / length_segs
    radius = (0.045 * (1.0 - t**0.8)) + 0.004
    y_pos = t * beak_length
    z_drop = -0.03 * (t**1.8)
    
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
beak_obj.location = Vector((0, 0.15, 0.94))
beak_obj.rotation_euler = Euler((math.radians(4), 0, 0))
beak_obj.data.materials.append(mat_beak)

mod_beak = beak_obj.modifiers.new("Subsurf", 'SUBSURF')
mod_beak.levels = 1
for f in beak_mesh.polygons:
    f.use_smooth = True

bpy.context.collection.objects.link(beak_obj)

# Embedded Eyes (Dark glossy spheres sunken partially into head geometry)
for side in [-1, 1]:
    bpy.ops.mesh.primitive_uv_sphere_add(segments=16, ring_count=16, radius=0.026, location=(side * 0.095, 0.09, 0.95))
    eye_obj = bpy.context.active_object
    eye_obj.name = f"Eye_{'L' if side==-1 else 'R'}"
    eye_obj.data.materials.append(mat_eye)
    for f in eye_obj.data.polygons:
        f.use_smooth = True

# ==============================================================================
# FOLDED WINGS & UNIFIED TAIL STRUCTURE
# ==============================================================================

def build_folded_wing(side=-1):
    """Constructs a smooth folded wing structure with feathers lying flat against flank."""
    wing_objects = []
    
    # 1. Main Wing Base Mesh (flush against flank)
    bm_wing = bmesh.new()
    u_steps = 12
    ring_segs = 10
    
    wing_grid = []
    for i in range(u_steps + 1):
        u = i / u_steps
        px = side * (0.13 + 0.05 * math.sin(u * math.pi) - 0.07 * (u**1.4))
        py = 0.07 - 0.44 * u
        pz = 0.74 - 0.26 * u + 0.02 * math.sin(u * math.pi)
        
        h = 0.11 * (1.0 - 0.75 * u**0.8) + 0.008
        th = 0.028 * math.sin(u * math.pi * 0.85) + 0.005
        
        ring = []
        for k in range(ring_segs):
            ang = 2 * math.pi * k / ring_segs
            dx = th * math.cos(ang) * side
            dz = h * math.sin(ang)
            dy = -0.008 * math.cos(ang)
            ring.append(bm_wing.verts.new((px + dx, py + dy, pz + dz)))
        wing_grid.append(ring)
        
    for i in range(u_steps):
        for k in range(ring_segs):
            v1 = wing_grid[i][k]
            v2 = wing_grid[i][(k + 1) % ring_segs]
            v3 = wing_grid[i + 1][(k + 1) % ring_segs]
            v4 = wing_grid[i + 1][k]
            bm_wing.faces.new((v1, v2, v3, v4))
            
    wing_mesh = bpy.data.meshes.new(f"WingBaseMesh_{'L' if side==-1 else 'R'}")
    bm_wing.to_mesh(wing_mesh)
    bm_wing.free()
    
    wing_obj = bpy.data.objects.new(f"WingBase_{'L' if side==-1 else 'R'}", wing_mesh)
    wing_obj.data.materials.append(mat_dark)
    for f in wing_mesh.polygons:
        f.use_smooth = True
    bpy.context.collection.objects.link(wing_obj)
    wing_objects.append(wing_obj)
    
    mod_w = wing_obj.modifiers.new("Subsurf", 'SUBSURF')
    mod_w.levels = 1

    # 2. Covert Feather Overlays aligned flat along the wing flank
    covert_mesh_med = create_feather_mesh("CovertMed", length=0.16, width=0.038, curve=0.006)
    covert_mesh_short = create_feather_mesh("CovertShort", length=0.10, width=0.032, curve=0.004)
    
    covert_rows = [
        (8, Vector((side*0.14, 0.08, 0.74)), Vector((side*0.15, -0.18, 0.60)), 0.35, covert_mesh_med),
        (9, Vector((side*0.15, 0.10, 0.76)), Vector((side*0.16, -0.10, 0.66)), 0.45, covert_mesh_short),
        (6, Vector((side*0.13, 0.04, 0.71)), Vector((side*0.14, -0.22, 0.55)), 0.25, covert_mesh_med),
    ]

    for c_idx, (count, p_start, p_end, white_prob, f_mesh) in enumerate(covert_rows):
        for i in range(count):
            t = i / max(1, count - 1)
            pos = p_start.lerp(p_end, t)
            pos.x += side * 0.008 * math.sin(t * math.pi)
            
            rot_euler = get_flat_feather_rotation(pos, side)
            
            f_obj = bpy.data.objects.new(f"WingCovert_{'L' if side==-1 else 'R'}_{c_idx}_{i}", f_mesh)
            f_obj.location = pos
            f_obj.rotation_euler = rot_euler
            
            if random.random() < white_prob:
                f_obj.data.materials.append(mat_white)
            else:
                f_obj.data.materials.append(mat_dark)
                
            bpy.context.collection.objects.link(f_obj)
            wing_objects.append(f_obj)

    # 3. Primary flight feather tips extending smoothly along wing sweep
    prim_mesh = create_feather_mesh("PrimFeather", length=0.22, width=0.034, curve=0.008)
    for i in range(5):
        pos = Vector((side * (0.12 - 0.018 * i), -0.20 - 0.03 * i, 0.58 - 0.025 * i))
        rot_euler = get_flat_feather_rotation(pos, side)
        
        p_obj = bpy.data.objects.new(f"WingPrimary_{'L' if side==-1 else 'R'}_{i}", prim_mesh)
        p_obj.location = pos
        p_obj.rotation_euler = rot_euler
        p_obj.data.materials.append(mat_dark)
        bpy.context.collection.objects.link(p_obj)
        wing_objects.append(p_obj)
        
    return wing_objects

build_folded_wing(side=-1) # Left Wing
build_folded_wing(side=1)  # Right Wing

# Unified Fan/Wedge Tail Structure
def create_tail_fan():
    """Generates a solid fan/wedge-shaped tail mesh extending from rump."""
    bm = bmesh.new()
    rows = 10
    cols = 8
    
    grid = []
    for r in range(rows + 1):
        u = r / rows
        y = -0.18 - 0.28 * u
        z = 0.52 - 0.10 * u - 0.02 * math.sin(u * math.pi)
        width = 0.08 + 0.12 * u
        thick = 0.02 * (1.0 - 0.7 * u)
        
        row_verts = []
        for c in range(cols + 1):
            v_t = c / cols
            x = (v_t - 0.5) * width
            z_arch = z + thick * (1.0 - (2 * v_t - 1)**2)
            row_verts.append(bm.verts.new((x, y, z_arch)))
        grid.append(row_verts)

    for r in range(rows):
        for c in range(cols):
            v1 = grid[r][c]
            v2 = grid[r][c + 1]
            v3 = grid[r + 1][c + 1]
            v4 = grid[r + 1][c]
            bm.faces.new((v1, v2, v3, v4))

    tmesh = bpy.data.meshes.new("TailMesh")
    bm.to_mesh(tmesh)
    bm.free()
    
    tail_obj = bpy.data.objects.new("Tail_Fan", tmesh)
    tail_obj.data.materials.append(mat_dark)
    for f in tmesh.polygons:
        f.use_smooth = True
    bpy.context.collection.objects.link(tail_obj)
    
    mod_t = tail_obj.modifiers.new("Subsurf", 'SUBSURF')
    mod_t.levels = 1

create_tail_fan()

# ==============================================================================
# LEGS & CLAWED FEET (Orange-Red)
# ==============================================================================

def build_foot(side=-1):
    """Constructs an orange-red leg and clawed foot in standing pose."""
    leg_objects = []
    
    hip_pos = Vector((side * 0.09, 0.02, 0.38))
    ankle_pos = Vector((side * 0.10, 0.04, 0.16))
    
    # Upper Feathered Thigh
    thigh_mesh = create_cylinder_mesh("ThighMesh", radius1=0.05, radius2=0.025, depth=0.12, segments=12)
    thigh_obj = bpy.data.objects.new(f"Thigh_{'L' if side==-1 else 'R'}", thigh_mesh)
    thigh_obj.location = hip_pos.lerp(ankle_pos, 0.3)
    thigh_obj.rotation_euler = Euler((math.radians(-15), math.radians(side*10), 0))
    thigh_obj.data.materials.append(mat_body)
    bpy.context.collection.objects.link(thigh_obj)
    leg_objects.append(thigh_obj)

    # Lower Leg (Tarsus) - Orange Red cylinder
    tarsus_mesh = create_cylinder_mesh("TarsusMesh", radius1=0.014, radius2=0.012, depth=0.18, segments=12)
    tarsus_obj = bpy.data.objects.new(f"Tarsus_{'L' if side==-1 else 'R'}", tarsus_mesh)
    tarsus_obj.location = ankle_pos.lerp(hip_pos, 0.3)
    tarsus_obj.rotation_euler = Euler((math.radians(8), math.radians(-side*5), 0))
    tarsus_obj.data.materials.append(mat_feet)
    bpy.context.collection.objects.link(tarsus_obj)
    leg_objects.append(tarsus_obj)

    # Foot Joint / Ankle Sphere
    bpy.ops.mesh.primitive_uv_sphere_add(segments=12, ring_count=12, radius=0.016, location=ankle_pos)
    ankle_obj = bpy.context.active_object
    ankle_obj.name = f"Ankle_{'L' if side==-1 else 'R'}"
    ankle_obj.data.materials.append(mat_feet)
    for f in ankle_obj.data.polygons:
        f.use_smooth = True

    # Toes (3 front, 1 hind hallux)
    toe_configs = [
        (math.radians(-30), 0.14),   # Inner front toe
        (math.radians(0),   0.17),   # Middle front toe
        (math.radians(30),  0.14),   # Outer front toe
        (math.radians(180), 0.11),   # Rear toe (Hallux)
    ]

    for toe_idx, (angle, toe_len) in enumerate(toe_configs):
        bm_toe = bmesh.new()
        segments = 6
        num_sides = 8
        
        ring_verts = []
        for i in range(segments + 1):
            t = i / segments
            knuckle = 0.0025 * math.sin(t * math.pi * 3) if t < 0.8 else 0.0
            r = max(0.0025, (0.010 * (1.0 - t * 0.7)) + knuckle)
            
            fwd = t * toe_len
            drop = -0.035 * (t**2) if angle != math.radians(180) else -0.018 * (t**2)
            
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
        claw_fwd = toe_len + 0.03
        claw_drop = (-0.035 if angle != math.radians(180) else -0.018) - 0.02
        claw_tip = Vector((claw_fwd * math.sin(angle), claw_fwd * math.cos(angle), claw_drop))
        
        v_claw = bm_toe.verts.new(claw_tip)
        for k in range(num_sides):
            v1 = ring_verts[segments][k]
            v2 = ring_verts[segments][(k + 1) % num_sides]
            bm_toe.faces.new((v1, v2, v_claw))

        toe_mesh = bpy.data.meshes.new(f"Toe_{toe_idx}")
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

build_foot(side=-1) # Left foot
build_foot(side=1)  # Right foot

# ==============================================================================
# FINAL SELECTION
# ==============================================================================

bpy.ops.object.select_all(action='DESELECT')
body_obj.select_set(True)
bpy.context.view_layer.objects.active = body_obj