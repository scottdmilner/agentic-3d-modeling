import bpy
import bmesh
import math
from mathutils import Vector, Euler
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
    """Generates a parametric tapered cylinder mesh."""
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
# BIRD BODY & HEAD GEOMETRY
# ==============================================================================

bpy.ops.mesh.primitive_uv_sphere_add(segments=48, ring_count=36, radius=1.0, location=(0, 0, 0))
body_obj = bpy.context.active_object
body_obj.name = "Bird_Body"

mesh = body_obj.data

# Deform UV sphere into a smooth plump upright egg/teardrop shorebird body shape
for v in mesh.vertices:
    x0, y0, z0 = v.co
    z_norm = (z0 + 1.0) / 2.0  # Normalized 0.0 to 1.0
    
    # Smooth continuous height mapping from Z=0.25 to Z=1.10
    z_new = 0.25 + 0.85 * z_norm
    
    # Radius profile with smooth continuous functions
    r_torso = 0.32 * math.exp(-((z_norm - 0.35) / 0.28)**2)
    r_head = 0.22 * math.exp(-((z_norm - 0.82) / 0.18)**2)
    r_total = max(r_torso, r_head) + 0.03 * (1.0 - z_norm**2)
    
    # Forward chest shift (+Y) and head shift
    y_shift = 0.09 * math.exp(-((z_norm - 0.38) / 0.28)**2) + 0.06 * math.exp(-((z_norm - 0.82) / 0.18)**2)
    
    # Scale profile for smooth egg shape
    scale_x = r_total * 0.82
    scale_y = r_total * 0.95
    
    h_dist = math.hypot(x0, y0)
    if h_dist > 1e-5:
        nx = x0 / h_dist
        ny = y0 / h_dist
    else:
        nx, ny = 0.0, 0.0
        
    v.co = Vector((nx * scale_x, ny * scale_y + y_shift, z_new))

# Vertex color gradient: Light gray on chest/head, dark charcoal on back/spine
color_layer = mesh.color_attributes.new(name="Col", type='FLOAT_COLOR', domain='POINT')
c_dark = Vector((0.12, 0.13, 0.15, 1.0))       # Dark charcoal back
c_light = Vector((0.82, 0.84, 0.88, 1.0))      # Pale light gray chest/face

for i, v in enumerate(mesh.vertices):
    co = v.co
    # Front vs back blend
    front_blend = math.sin(max(0.0, min(1.0, (co.y + 0.05) / 0.35)) * math.pi * 0.5)
    height_blend = max(0.0, min(1.0, (co.z - 0.70) / 0.35))
    
    blend = max(front_blend, height_blend * 0.8)
    if co.y < -0.05 and co.z < 0.80:
        blend *= 0.15
        
    final_col = c_dark.lerp(c_light, blend)
    color_layer.data[i].color = (final_col.x, final_col.y, final_col.z, final_col.w)

body_obj.data.materials.append(mat_body)

mod_sub = body_obj.modifiers.new("Subsurf", 'SUBSURF')
mod_sub.levels = 2
mod_sub.render_levels = 2
for f in mesh.polygons:
    f.use_smooth = True

# ==============================================================================
# BEAK & EYES
# ==============================================================================

# Salmon-pink slightly curved beak
bm_beak = bmesh.new()
beak_length = 0.20
ring_segs = 16
length_segs = 8

beak_grid = []
for j in range(length_segs + 1):
    t = j / length_segs
    radius = (0.045 * (1.0 - t**0.85)) + 0.004
    y_pos = t * beak_length
    z_drop = -0.035 * (t**1.8)
    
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
beak_obj.location = Vector((0, 0.19, 0.98))
beak_obj.rotation_euler = Euler((math.radians(6), 0, 0))
beak_obj.data.materials.append(mat_beak)

mod_beak = beak_obj.modifiers.new("Subsurf", 'SUBSURF')
mod_beak.levels = 1
for f in beak_mesh.polygons:
    f.use_smooth = True

bpy.context.collection.objects.link(beak_obj)

# Eyes (Dark glossy spheres)
for side in [-1, 1]:
    bpy.ops.mesh.primitive_uv_sphere_add(segments=16, ring_count=16, radius=0.032, location=(side * 0.11, 0.13, 1.01))
    eye_obj = bpy.context.active_object
    eye_obj.name = f"Eye_{'L' if side==-1 else 'R'}"
    eye_obj.data.materials.append(mat_eye)
    for f in eye_obj.data.polygons:
        f.use_smooth = True

# ==============================================================================
# FOLDED WINGS (Smooth 3D Contoured Structures)
# ==============================================================================

def create_folded_wing_mesh(name="FoldedWing", side=-1):
    """Creates a smooth, contoured folded wing volume tucked against the bird's flank."""
    bm = bmesh.new()
    steps = 14
    ring_segs = 12
    
    # Wing spine curve trajectory along side of body
    spine = []
    for i in range(steps + 1):
        t = i / steps
        wx = side * (0.16 + 0.08 * math.sin(t * math.pi * 0.85))
        wy = 0.10 - 0.52 * t
        wz = 0.78 - 0.36 * (t**0.85)
        spine.append(Vector((wx, wy, wz)))
        
    rings = []
    for i in range(steps + 1):
        t = i / steps
        pos = spine[i]
        
        tangent = (spine[min(i+1, steps)] - spine[max(i-1, 0)]).normalized()
        outward = Vector((side * 1.0, 0.2 * (1.0 - t), 0.15)).normalized()
        up = tangent.cross(outward).normalized()
        outward = up.cross(tangent).normalized()
        
        # Wing width and thickness along curve
        w = 0.11 * math.sin(t * math.pi * 0.7) + 0.02 * (1.0 - t) if t < 0.88 else 0.02 * (1.0 - t) + 0.003
        th = (0.038 * math.sin(t * math.pi * 0.75) + 0.006) * (1.0 - 0.45 * t)
        
        ring = []
        for s in range(ring_segs):
            ang = 2 * math.pi * s / ring_segs
            rx = math.cos(ang) * w
            rz = math.sin(ang) * th
            
            v_co = pos + outward * rx + up * rz
            ring.append(bm.verts.new(v_co))
        rings.append(ring)
        
    for i in range(steps):
        for s in range(ring_segs):
            v1 = rings[i][s]
            v2 = rings[i][(s + 1) % ring_segs]
            v3 = rings[i + 1][(s + 1) % ring_segs]
            v4 = rings[i + 1][s]
            bm.faces.new((v1, v2, v3, v4))
            
    bm.faces.new(list(reversed(rings[0])))
    bm.faces.new(rings[-1])
    
    wmesh = bpy.data.meshes.new(name)
    bm.to_mesh(wmesh)
    bm.free()
    
    for f in wmesh.polygons:
        f.use_smooth = True
    return wmesh

# Build left and right main folded wings
for side in [-1, 1]:
    s_name = 'L' if side == -1 else 'R'
    w_mesh = create_folded_wing_mesh(f"WingMesh_{s_name}", side=side)
    w_obj = bpy.data.objects.new(f"Wing_{s_name}", w_mesh)
    w_obj.data.materials.append(mat_dark)
    
    mod_sub_w = w_obj.modifiers.new("Subsurf", 'SUBSURF')
    mod_sub_w.levels = 1
    bpy.context.collection.objects.link(w_obj)
    
    # Add smooth covert panel highlights (white feather highlights) flat against wing surface
    for h_idx in range(4):
        ht = (h_idx + 1) / 5.0
        h_pos = Vector((side * (0.21 + 0.02 * ht), 0.02 - 0.20 * ht, 0.72 - 0.12 * ht))
        
        # Create small flat covert feather highlight tile
        bm_h = bmesh.new()
        hw, hl = 0.025, 0.06
        v0 = bm_h.verts.new((-hw*0.5, 0, 0))
        v1 = bm_h.verts.new((hw*0.5, 0, 0))
        v2 = bm_h.verts.new((hw*0.4, -hl, -0.005))
        v3 = bm_h.verts.new((-hw*0.4, -hl, -0.005))
        bm_h.faces.new((v0, v1, v2, v3))
        
        hmesh = bpy.data.meshes.new(f"WingHighlightMesh_{s_name}_{h_idx}")
        bm_h.to_mesh(hmesh)
        bm_h.free()
        
        h_obj = bpy.data.objects.new(f"WingHighlight_{s_name}_{h_idx}", hmesh)
        h_obj.location = h_pos
        h_obj.rotation_euler = Euler((math.radians(35 + h_idx * 5), math.radians(side * 15), math.radians(-side * 10)))
        
        # Assign white highlight material
        h_obj.data.materials.append(mat_white)
        for f in hmesh.polygons:
            f.use_smooth = True
        bpy.context.collection.objects.link(h_obj)

# ==============================================================================
# TAIL WEDGE GEOMETRY
# ==============================================================================

def create_tail_wedge():
    """Constructs a coherent wedge-shaped tail structure extending from lower rear."""
    bm = bmesh.new()
    steps = 10
    length = 0.32
    
    rings = []
    for i in range(steps + 1):
        t = i / steps
        y = -0.18 - t * length
        z = 0.52 - t * 0.12 - 0.015 * math.sin(t * math.pi)
        
        # Fan width spreading outward towards tail tip
        w = 0.07 + 0.11 * (t**0.85)
        th = 0.018 * (1.0 - 0.55 * t)
        
        v0 = bm.verts.new((-w * 0.5, y, z))
        v1 = bm.verts.new((0.0, y, z + th * 0.5))
        v2 = bm.verts.new((w * 0.5, y, z))
        v3 = bm.verts.new((0.0, y, z - th * 0.5))
        rings.append((v0, v1, v2, v3))
        
    for i in range(steps):
        r1 = rings[i]
        r2 = rings[i+1]
        bm.faces.new((r1[0], r1[1], r2[1], r2[0]))
        bm.faces.new((r1[1], r1[2], r2[2], r2[1]))
        bm.faces.new((r1[2], r1[3], r2[3], r2[2]))
        bm.faces.new((r1[3], r1[0], r2[0], r2[3]))
        
    bm.faces.new((rings[0][0], rings[0][3], rings[0][2], rings[0][1]))
    bm.faces.new((rings[-1][0], rings[-1][1], rings[-1][2], rings[-1][3]))
    
    tmesh = bpy.data.meshes.new("TailWedgeMesh")
    bm.to_mesh(tmesh)
    bm.free()
    
    for f in tmesh.polygons:
        f.use_smooth = True
    return tmesh

tail_mesh = create_tail_wedge()
tail_obj = bpy.data.objects.new("Bird_Tail", tail_mesh)
tail_obj.data.materials.append(mat_dark)

mod_sub_t = tail_obj.modifiers.new("Subsurf", 'SUBSURF')
mod_sub_t.levels = 1
bpy.context.collection.objects.link(tail_obj)

# ==============================================================================
# LEGS & CLAWED FEET (Orange-Red)
# ==============================================================================

def build_foot(side=-1):
    """Constructs a detailed orange-red leg and clawed foot in perching pose."""
    leg_objects = []
    
    hip_pos = Vector((side * 0.10, 0.01, 0.38))
    ankle_pos = Vector((side * 0.11, 0.03, 0.16))
    
    # Upper Feathered Thigh
    thigh_mesh = create_cylinder_mesh("ThighMesh", radius1=0.045, radius2=0.025, depth=0.14, segments=12)
    thigh_obj = bpy.data.objects.new(f"Thigh_{'L' if side==-1 else 'R'}", thigh_mesh)
    thigh_obj.location = hip_pos.lerp(ankle_pos, 0.3)
    thigh_obj.rotation_euler = Euler((math.radians(-12), math.radians(side*8), 0))
    thigh_obj.data.materials.append(mat_body)
    bpy.context.collection.objects.link(thigh_obj)
    leg_objects.append(thigh_obj)

    # Lower Leg (Tarsus) - Orange Red cylinder
    tarsus_mesh = create_cylinder_mesh("TarsusMesh", radius1=0.014, radius2=0.012, depth=0.18, segments=12)
    tarsus_obj = bpy.data.objects.new(f"Tarsus_{'L' if side==-1 else 'R'}", tarsus_mesh)
    tarsus_obj.location = ankle_pos.lerp(hip_pos, 0.3)
    tarsus_obj.rotation_euler = Euler((math.radians(8), math.radians(-side*4), 0))
    tarsus_obj.data.materials.append(mat_feet)
    bpy.context.collection.objects.link(tarsus_obj)
    leg_objects.append(tarsus_obj)

    # Foot Joint / Ankle Sphere
    bpy.ops.mesh.primitive_uv_sphere_add(segments=12, ring_count=12, radius=0.018, location=ankle_pos)
    ankle_obj = bpy.context.active_object
    ankle_obj.name = f"Ankle_{'L' if side==-1 else 'R'}"
    ankle_obj.data.materials.append(mat_feet)
    for f in ankle_obj.data.polygons:
        f.use_smooth = True

    # Toes (3 front, 1 hind hallux)
    toe_configs = [
        (math.radians(-28), 0.14),   # Inner front toe
        (math.radians(0),   0.17),   # Middle front toe
        (math.radians(28),  0.14),   # Outer front toe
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
            r = max(0.0025, (0.010 * (1.0 - t * 0.65)) + knuckle)
            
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
        claw_fwd = toe_len + 0.028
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
# FINAL ALIGNMENT & SELECTION
# ==============================================================================

bpy.ops.object.select_all(action='DESELECT')
body_obj.select_set(True)
bpy.context.view_layer.objects.active = body_obj