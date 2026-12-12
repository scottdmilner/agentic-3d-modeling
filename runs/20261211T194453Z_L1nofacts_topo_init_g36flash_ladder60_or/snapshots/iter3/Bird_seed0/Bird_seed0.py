import bpy
import bmesh
import math
from mathutils import Vector, Euler

# Clear existing objects in scene
bpy.ops.object.select_all(action='SELECT')
bpy.ops.object.delete()

# ==============================================================================
# MATERIALS SETUP
# ==============================================================================

# 1. Main Body Material (Uses Vertex Colors for pale gray chest/head & charcoal back)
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

# 3. Salmon Pink Beak Material
mat_beak = bpy.data.materials.new(name="Mat_Beak")
mat_beak.use_nodes = True
bsdf_beak = mat_beak.node_tree.nodes.get("Principled BSDF")
bsdf_beak.inputs['Base Color'].default_value = (0.96, 0.48, 0.38, 1.0)
bsdf_beak.inputs['Roughness'].default_value = 0.35

# 4. Orange-Red Feet Material
mat_feet = bpy.data.materials.new(name="Mat_Feet")
mat_feet.use_nodes = True
bsdf_feet = mat_feet.node_tree.nodes.get("Principled BSDF")
bsdf_feet.inputs['Base Color'].default_value = (0.92, 0.25, 0.08, 1.0)
bsdf_feet.inputs['Roughness'].default_value = 0.45

# 5. Glossy Black Eye Material
mat_eye = bpy.data.materials.new(name="Mat_Eye")
mat_eye.use_nodes = True
bsdf_eye = mat_eye.node_tree.nodes.get("Principled BSDF")
bsdf_eye.inputs['Base Color'].default_value = (0.01, 0.01, 0.01, 1.0)
bsdf_eye.inputs['Roughness'].default_value = 0.05

# ==============================================================================
# QUAD MESH GENERATOR HELPER (Guarantees pure quad topology)
# ==============================================================================

def create_subdivided_box_mesh(name, cuts=3):
    """Creates a base mesh from a unit cube subdivided with 100% quads."""
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=2.0)  # Standard [-1, 1] box
    if cuts > 0:
        bmesh.ops.subdivide_edges(bm, edges=bm.edges, cuts=cuts, use_grid_fill=True)
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    return mesh

# ==============================================================================
# BIRD BODY & HEAD (Anatomical ovoid torso + smooth neck & rounded head crown)
# ==============================================================================

body_mesh = create_subdivided_box_mesh("BirdBodyMesh", cuts=4)
body_obj = bpy.data.objects.new("Bird_Body", body_mesh)
bpy.context.collection.objects.link(body_obj)

# Deform the subdivided box into an upright shorebird torso + neck + rounded dome crown head
for v in body_mesh.vertices:
    x0, y0, z0 = v.co
    zn = (z0 + 1.0) / 2.0  # Normalized 0 to 1
    
    if zn < 0.58:  # Torso & Chest
        t = zn / 0.58
        sx = 0.08 + 0.14 * math.sin(t * math.pi)**0.75
        sy = 0.09 + 0.16 * math.sin(t * math.pi)**0.75
        yc = -0.10 + 0.14 * math.sin(t * math.pi * 0.5)
        z = 0.35 + 0.52 * t
        v.co = Vector((x0 * sx, yc + y0 * sy, z))
    elif zn < 0.78:  # Neck transition
        t = (zn - 0.58) / 0.20
        sx = 0.22 * (1.0 - 0.43 * t)
        sy = 0.25 * (1.0 - 0.43 * t)
        yc = 0.04 + 0.02 * t
        z = 0.87 + 0.18 * t
        v.co = Vector((x0 * sx, yc + y0 * sy, z))
    else:  # Smoothly rounded head crown dome
        t = (zn - 0.78) / 0.22
        vz = max(0.05, (z0 - 0.56) / 0.44)
        head_dir = Vector((x0 * 0.85, y0 * 0.95, vz)).normalized()
        
        rx = 0.128 * (1.0 + 0.12 * math.sin(t * math.pi))
        ry = 0.145 * (1.0 + 0.10 * math.sin(t * math.pi))
        rz = 0.22
        
        yc = 0.06 + 0.01 * math.sin(t * math.pi)
        z_base = 1.05
        
        x = head_dir.x * rx
        y = yc + head_dir.y * ry
        z = z_base + head_dir.z * rz
        
        v.co = Vector((x, y, z))

# Procedural vertex color gradient (Light pale gray chest/head, dark back)
color_layer = body_mesh.color_attributes.new(name="Col", type='FLOAT_COLOR', domain='POINT')
c_dark = Vector((0.12, 0.13, 0.15, 1.0))
c_light = Vector((0.80, 0.82, 0.85, 1.0))

for i, v in enumerate(body_mesh.vertices):
    co = v.co
    h_factor = (co.z - 0.35) / 0.90
    f_factor = (co.y + 0.12) / 0.35
    blend = max(0.0, min(1.0, h_factor * 0.4 + f_factor * 0.6))
    
    if co.y < -0.02 and co.z < 0.95:
        blend *= 0.15
        
    final_col = c_dark.lerp(c_light, blend)
    color_layer.data[i].color = (final_col.x, final_col.y, final_col.z, final_col.w)

body_obj.data.materials.append(mat_body)
mod_body = body_obj.modifiers.new("Subsurf", 'SUBSURF')
mod_body.levels = 2
mod_body.render_levels = 2
for f in body_mesh.polygons:
    f.use_smooth = True

# ==============================================================================
# FOLDED WINGS (Curved along back contour in natural resting pose)
# ==============================================================================

def build_folded_wing(side=-1):
    w_mesh = create_subdivided_box_mesh(f"WingMesh_{'L' if side==-1 else 'R'}", cuts=3)
    w_obj = bpy.data.objects.new(f"Wing_{'L' if side==-1 else 'R'}", w_mesh)
    bpy.context.collection.objects.link(w_obj)
    
    for v in w_mesh.vertices:
        x0, y0, z0 = v.co
        yn = (y0 + 1.0) / 2.0  # 0 (shoulder/front) to 1 (primary wingtip/rear)
        
        # Wing position curving snugly along body flank toward upper tail resting back
        y = 0.11 - 0.58 * yn
        z = 0.87 - 0.42 * yn + 0.04 * math.sin(yn * math.pi)
        
        # Wing wrap inward along back contour toward primary tips
        wrap_inward = 0.045 * (yn ** 2)
        x_body = side * (0.08 + 0.11 * math.sin((1.0 - yn) * math.pi * 0.8) - wrap_inward)
        
        # Profile thickness and height along wing
        height_profile = 0.14 * (1.0 - 0.75 * yn)
        thick_profile = 0.028 * (1.0 - 0.5 * yn)
        
        x = x_body + side * (thick_profile * (x0 + 1.0) * 0.5)
        z = z + z0 * height_profile
        
        v.co = Vector((x, y, z))
        
    w_obj.data.materials.append(mat_dark)
    mod_w = w_obj.modifiers.new("Subsurf", 'SUBSURF')
    mod_w.levels = 2
    for f in w_mesh.polygons:
        f.use_smooth = True
    return w_obj

build_folded_wing(side=-1)
build_folded_wing(side=1)

# ==============================================================================
# TAIL (Tapered quad fan resting beneath folded wingtips)
# ==============================================================================

tail_mesh = create_subdivided_box_mesh("TailMesh", cuts=2)
tail_obj = bpy.data.objects.new("Tail", tail_mesh)
bpy.context.collection.objects.link(tail_obj)

for v in tail_mesh.vertices:
    x0, y0, z0 = v.co
    yn = (y0 + 1.0) / 2.0
    
    y = -0.20 - 0.38 * yn
    z = 0.50 - 0.14 * yn - 0.02 * (yn**2)
    
    width = 0.07 + 0.08 * yn
    thick = 0.018 * (1.0 - 0.3 * yn)
    
    v.co = Vector((x0 * width, y, z + z0 * thick))

tail_obj.data.materials.append(mat_dark)
mod_tail = tail_obj.modifiers.new("Subsurf", 'SUBSURF')
mod_tail.levels = 2
for f in tail_mesh.polygons:
    f.use_smooth = True

# ==============================================================================
# SALMON-PINK CURVED BEAK
# ==============================================================================

beak_mesh = create_subdivided_box_mesh("BeakMesh", cuts=2)
beak_obj = bpy.data.objects.new("Beak", beak_mesh)
bpy.context.collection.objects.link(beak_obj)

for v in beak_mesh.vertices:
    x0, y0, z0 = v.co
    yn = (y0 + 1.0) / 2.0
    
    y = 0.18 + 0.20 * yn
    z_drop = -0.035 * (yn**1.5)
    scale = (1.0 - 0.85 * yn)
    
    x = x0 * 0.022 * scale
    z = 1.13 + z_drop + z0 * 0.022 * scale
    
    v.co = Vector((x, y, z))

beak_obj.data.materials.append(mat_beak)
mod_beak = beak_obj.modifiers.new("Subsurf", 'SUBSURF')
mod_beak.levels = 2
for f in beak_mesh.polygons:
    f.use_smooth = True

# ==============================================================================
# EYES (Flush, recessed corneal domes set into subtle orbits)
# ==============================================================================

for side in [-1, 1]:
    eye_mesh = create_subdivided_box_mesh(f"EyeMesh_{'L' if side==-1 else 'R'}", cuts=2)
    eye_obj = bpy.data.objects.new(f"Eye_{'L' if side==-1 else 'R'}", eye_mesh)
    bpy.context.collection.objects.link(eye_obj)
    
    # Position recessed slightly inside head surface to prevent bug-eye protrusion
    center = Vector((side * 0.098, 0.138, 1.145))
    radius = 0.024
    
    for v in eye_mesh.vertices:
        p = v.co.normalized()
        # Flatten along X axis to create a natural flush curvature against the head surface
        vx = center.x + p.x * radius * 0.55
        vy = center.y + p.y * radius * 0.88
        vz = center.z + p.z * radius * 0.88
        v.co = Vector((vx, vy, vz))
        
    eye_obj.data.materials.append(mat_eye)
    mod_eye = eye_obj.modifiers.new("Subsurf", 'SUBSURF')
    mod_eye.levels = 1
    for f in eye_mesh.polygons:
        f.use_smooth = True

# ==============================================================================
# LEGS & CLAWED FEET (Smoothly flared thigh connection & quad toes)
# ==============================================================================

def build_leg_and_foot(side=-1):
    # 1. Thighs (Feathered flare blending smoothly into body contour)
    thigh_mesh = create_subdivided_box_mesh(f"ThighMesh_{'L' if side==-1 else 'R'}", cuts=2)
    thigh_obj = bpy.data.objects.new(f"Thigh_{'L' if side==-1 else 'R'}", thigh_mesh)
    bpy.context.collection.objects.link(thigh_obj)
    
    hip = Vector((side * 0.075, -0.02, 0.42))  # Recessed into lower torso geometry
    knee = Vector((side * 0.095, 0.03, 0.22))
    
    for v in thigh_mesh.vertices:
        x0, y0, z0 = v.co
        zn = (z0 + 1.0) / 2.0  # 0 (knee) to 1 (hip)
        center = knee.lerp(hip, zn)
        
        # Feather flare: smooth expansion into abdomen at upper end, tapering down to knee
        r_base = 0.016 + 0.022 * zn
        flare = 0.038 * (zn ** 2.5)
        r = r_base + flare
        
        rx = r * 0.85
        ry = r * 1.15
        v.co = Vector((center.x + x0 * rx, center.y + y0 * ry, center.z))
        
    thigh_obj.data.materials.append(mat_body)
    mod_thigh = thigh_obj.modifiers.new("Subsurf", 'SUBSURF')
    mod_thigh.levels = 2
    for f in thigh_mesh.polygons:
        f.use_smooth = True

    # 2. Tarsus (Lower Leg)
    tarsus_mesh = create_subdivided_box_mesh(f"TarsusMesh_{'L' if side==-1 else 'R'}", cuts=1)
    tarsus_obj = bpy.data.objects.new(f"Tarsus_{'L' if side==-1 else 'R'}", tarsus_mesh)
    bpy.context.collection.objects.link(tarsus_obj)
    
    ankle = Vector((side * 0.095, 0.04, 0.06))
    
    for v in tarsus_mesh.vertices:
        x0, y0, z0 = v.co
        zn = (z0 + 1.0) / 2.0
        center = ankle.lerp(knee, zn)
        r = 0.009
        v.co = Vector((center.x + x0 * r, center.y + y0 * r, center.z))
        
    tarsus_obj.data.materials.append(mat_feet)
    mod_tarsus = tarsus_obj.modifiers.new("Subsurf", 'SUBSURF')
    mod_tarsus.levels = 1
    for f in tarsus_mesh.polygons:
        f.use_smooth = True

    # 3. Ankle Joint
    ankle_mesh = create_subdivided_box_mesh(f"AnkleMesh_{'L' if side==-1 else 'R'}", cuts=1)
    ankle_obj = bpy.data.objects.new(f"Ankle_{'L' if side==-1 else 'R'}", ankle_mesh)
    bpy.context.collection.objects.link(ankle_obj)
    
    for v in ankle_mesh.vertices:
        p = v.co.normalized()
        v.co = ankle + p * 0.013
        
    ankle_obj.data.materials.append(mat_feet)
    mod_ank = ankle_obj.modifiers.new("Subsurf", 'SUBSURF')
    mod_ank.levels = 1
    for f in ankle_mesh.polygons:
        f.use_smooth = True

    # 4. Toes (3 front, 1 hind hallux with claws)
    toe_configs = [
        (math.radians(-30), 0.12),   # Inner front
        (math.radians(0),   0.15),   # Middle front
        (math.radians(30),  0.12),   # Outer front
        (math.radians(180), 0.09),   # Hallux (Rear)
    ]
    
    for toe_idx, (angle, length) in enumerate(toe_configs):
        toe_mesh = create_subdivided_box_mesh(f"ToeMesh_{'L' if side==-1 else 'R'}_{toe_idx}", cuts=2)
        toe_obj = bpy.data.objects.new(f"Toe_{'L' if side==-1 else 'R'}_{toe_idx}", toe_mesh)
        bpy.context.collection.objects.link(toe_obj)
        
        for v in toe_mesh.vertices:
            x0, y0, z0 = v.co
            yn = (y0 + 1.0) / 2.0
            
            fwd = length * yn
            if yn < 0.75:
                t = yn / 0.75
                dz = -0.05 * t
                r = 0.010 * (1.0 - 0.4 * t)
            else:
                t = (yn - 0.75) / 0.25
                dz = -0.05 - 0.02 * (t**1.5)
                r = 0.006 * (1.0 - 0.85 * t)
                
            dx = fwd * math.sin(angle)
            dy = fwd * math.cos(angle)
            
            vx = ankle.x + dx + x0 * r
            vy = ankle.y + dy + z0 * r * math.sin(angle)
            vz = ankle.z + dz + z0 * r * math.cos(angle)
            
            v.co = Vector((vx, vy, vz))
            
        toe_obj.data.materials.append(mat_feet)
        mod_toe = toe_obj.modifiers.new("Subsurf", 'SUBSURF')
        mod_toe.levels = 1
        for f in toe_mesh.polygons:
            f.use_smooth = True

build_leg_and_foot(side=-1)
build_leg_and_foot(side=1)

# ==============================================================================
# FINAL SCENE SELECTION
# ==============================================================================

bpy.ops.object.select_all(action='DESELECT')
body_obj.select_set(True)
bpy.context.view_layer.objects.active = body_obj
