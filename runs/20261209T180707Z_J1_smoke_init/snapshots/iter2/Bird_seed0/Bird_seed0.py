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

# 1. Main Body Material (Vertex Color gradient: pale gray head/chest to dark back)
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
node_bsdf.inputs['Roughness'].default_value = 0.70
links_body.new(node_bsdf.outputs['BSDF'], node_out.inputs['Surface'])

# 2. Dark Charcoal Feathers (Wings & Tail)
mat_dark = bpy.data.materials.new(name="Mat_DarkFeather")
mat_dark.use_nodes = True
bsdf_dark = mat_dark.node_tree.nodes.get("Principled BSDF")
bsdf_dark.inputs['Base Color'].default_value = (0.09, 0.10, 0.12, 1.0)
bsdf_dark.inputs['Roughness'].default_value = 0.60

# 3. White Feather Highlight Material
mat_white = bpy.data.materials.new(name="Mat_WhiteHighlight")
mat_white.use_nodes = True
bsdf_white = mat_white.node_tree.nodes.get("Principled BSDF")
bsdf_white.inputs['Base Color'].default_value = (0.92, 0.93, 0.95, 1.0)
bsdf_white.inputs['Roughness'].default_value = 0.50

# 4. Salmon Pink Beak Material
mat_beak = bpy.data.materials.new(name="Mat_Beak")
mat_beak.use_nodes = True
bsdf_beak = mat_beak.node_tree.nodes.get("Principled BSDF")
bsdf_beak.inputs['Base Color'].default_value = (0.95, 0.45, 0.35, 1.0)
bsdf_beak.inputs['Roughness'].default_value = 0.30

# 5. Orange-Red Feet Material
mat_feet = bpy.data.materials.new(name="Mat_Feet")
mat_feet.use_nodes = True
bsdf_feet = mat_feet.node_tree.nodes.get("Principled BSDF")
bsdf_feet.inputs['Base Color'].default_value = (0.92, 0.22, 0.05, 1.0)
bsdf_feet.inputs['Roughness'].default_value = 0.40

# 6. Eye Material
mat_eye = bpy.data.materials.new(name="Mat_Eye")
mat_eye.use_nodes = True
bsdf_eye = mat_eye.node_tree.nodes.get("Principled BSDF")
bsdf_eye.inputs['Base Color'].default_value = (0.01, 0.01, 0.01, 1.0)
bsdf_eye.inputs['Roughness'].default_value = 0.05

# ==============================================================================
# HELPER GEOMETRY FUNCTIONS
# ==============================================================================

def create_cylinder_mesh(name, radius1=0.015, radius2=0.012, depth=0.2, segments=12):
    """Generates a clean tapered cylinder mesh along local Z axis."""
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
# 1. INTEGRATED PLUMP BIRD BODY & HEAD
# ==============================================================================

bpy.ops.mesh.primitive_uv_sphere_add(segments=48, ring_count=36, radius=1.0, location=(0, 0, 0))
body_obj = bpy.context.active_object
body_obj.name = "Bird_Body"

mesh = body_obj.data

# Deform UV sphere into continuous plump teardrop body with integrated head and chest
for v in mesh.vertices:
    x0, y0, z0 = v.co
    t = (z0 + 1.0) / 2.0  # normalized vertical position [0, 1]
    
    # Height distribution (smooth monotonic Z mapping)
    z_new = 0.22 + 0.82 * t + 0.21 * (t**2)
    
    # Width and depth scaling along body curve
    scale_x = 0.14 + 0.28 * math.sin(math.pi * (t**0.65)) * (1.0 - 0.35 * t)
    scale_y = 0.16 + 0.32 * math.sin(math.pi * (t**0.65)) * (1.0 - 0.25 * t)
    
    # Forward chest bulge (+Y) and head shift
    shift_y = 0.14 * (math.sin(math.pi * t)**1.5) + 0.08 * t
    
    x_new = x0 * scale_x
    y_new = y0 * scale_y + shift_y
    
    # Taper tail base backward at low Z
    if z0 < -0.4 and y0 < 0:
        k = (-z0 - 0.4) / 0.6
        y_new -= 0.16 * (k**1.4)
        z_new -= 0.04 * (k**1.4)
        
    v.co = Vector((x_new, y_new, z_new))

# Vertex colors for feather plumage transition (pale chest/head, dark charcoal back)
color_layer = mesh.color_attributes.new(name="Col", type='FLOAT_COLOR', domain='POINT')
c_dark = Vector((0.09, 0.10, 0.12, 1.0))
c_light = Vector((0.82, 0.84, 0.88, 1.0))

for i, v in enumerate(mesh.vertices):
    co = v.co
    height_factor = (co.z - 0.22) / 1.0
    front_factor = (co.y + 0.10) / 0.45
    
    blend = height_factor * 0.45 + front_factor * 0.55
    if co.y < -0.04 and co.z < 1.0:
        blend *= 0.15  # Dark back
        
    blend = max(0.0, min(1.0, blend))
    final_col = c_dark.lerp(c_light, blend)
    color_layer.data[i].color = (final_col.x, final_col.y, final_col.z, final_col.w)

body_obj.data.materials.append(mat_body)

mod_sub = body_obj.modifiers.new("Subsurf", 'SUBSURF')
mod_sub.levels = 2
mod_sub.render_levels = 2
for f in mesh.polygons:
    f.use_smooth = True

# ==============================================================================
# 2. SALMON-PINK BEAK & GLOSSY EYES
# ==============================================================================

# Curved Salmon-Pink Beak
bm_beak = bmesh.new()
beak_length = 0.18
ring_segs = 16
length_segs = 10

beak_grid = []
for j in range(length_segs + 1):
    t = j / length_segs
    radius_x = 0.040 * (1.0 - t**0.85) + 0.003
    radius_z = 0.045 * (1.0 - t**0.85) + 0.003
    
    y_pos = t * beak_length
    z_drop = -0.035 * (t**1.8)  # Subtle downward hook tip
    
    ring = []
    for i in range(ring_segs):
        ang = 2 * math.pi * i / ring_segs
        bx = radius_x * math.cos(ang)
        bz = radius_z * math.sin(ang) + z_drop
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
beak_obj.location = Vector((0, 0.21, 1.08))
beak_obj.rotation_euler = Euler((math.radians(6), 0, 0))
beak_obj.data.materials.append(mat_beak)

mod_beak = beak_obj.modifiers.new("Subsurf", 'SUBSURF')
mod_beak.levels = 1
for f in beak_mesh.polygons:
    f.use_smooth = True

bpy.context.collection.objects.link(beak_obj)

# Eyes
for side in [-1, 1]:
    bpy.ops.mesh.primitive_uv_sphere_add(segments=16, ring_count=16, radius=0.032, location=(side * 0.09, 0.17, 1.11))
    eye_obj = bpy.context.active_object
    eye_obj.name = f"Eye_{'L' if side==-1 else 'R'}"
    eye_obj.data.materials.append(mat_eye)
    for f in eye_obj.data.polygons:
        f.use_smooth = True

# ==============================================================================
# 3. FOLDED SHOREBIRD WINGS & TAIL FEATHERS
# ==============================================================================

def create_folded_wing(side=-1):
    """Builds a smooth, volumetric folded wing resting along the flank."""
    bm = bmesh.new()
    
    # Path along folded wing contour from shoulder back to primary tip crossing above tail
    wing_path = [
        Vector((side * 0.19, 0.14, 0.82)),   # 0: Upper shoulder
        Vector((side * 0.25, 0.04, 0.78)),   # 1: Scapulars curve
        Vector((side * 0.26, -0.08, 0.68)),  # 2: Mid flank
        Vector((side * 0.22, -0.20, 0.58)),  # 3: Greater coverts
        Vector((side * 0.15, -0.32, 0.50)),  # 4: Secondaries / Primaries base
        Vector((side * 0.07, -0.44, 0.44)),  # 5: Extended primaries
        Vector((side * 0.02, -0.52, 0.40)),  # 6: Wingtip crossover
    ]
    
    ring_radii = [
        (0.05, 0.07),
        (0.06, 0.11),
        (0.05, 0.14),
        (0.04, 0.12),
        (0.03, 0.08),
        (0.02, 0.05),
        (0.006, 0.012),
    ]
    
    rings = []
    num_pts = 12
    for idx, center in enumerate(wing_path):
        rx, rz = ring_radii[idx]
        ring = []
        for i in range(num_pts):
            ang = 2 * math.pi * i / num_pts
            # Aerodynamic teardrop cross-section flattened against body
            vx = center.x + rx * math.cos(ang) * (1.0 + 0.2 * math.sin(ang))
            vy = center.y
            vz = center.z + rz * math.sin(ang)
            ring.append(bm.verts.new((vx, vy, vz)))
        rings.append(ring)

    for idx in range(len(rings) - 1):
        for i in range(num_pts):
            v1 = rings[idx][i]
            v2 = rings[idx][(i + 1) % num_pts]
            v3 = rings[idx + 1][(i + 1) % num_pts]
            v4 = rings[idx + 1][i]
            bm.faces.new((v1, v2, v3, v4))

    # Cap wing tip
    bm.faces.new(rings[-1])
    bm.faces.new(list(reversed(rings[0])))

    mesh_w = bpy.data.meshes.new(f"WingMesh_{'L' if side==-1 else 'R'}")
    bm.to_mesh(mesh_w)
    bm.free()

    wing_obj = bpy.data.objects.new(f"Wing_{'L' if side==-1 else 'R'}", mesh_w)
    wing_obj.data.materials.append(mat_dark)

    mod_w = wing_obj.modifiers.new("Subsurf", 'SUBSURF')
    mod_w.levels = 2
    for f in mesh_w.polygons:
        f.use_smooth = True

    bpy.context.collection.objects.link(wing_obj)
    
    # Add flat white highlight feather coverts layered neatly on wing surface
    num_highlights = 8
    for h in range(num_highlights):
        t = (h + 1) / (num_highlights + 1)
        # Position along covert region of wing
        pos = wing_path[1].lerp(wing_path[3], t)
        pos.x += side * 0.02
        
        bm_h = bmesh.new()
        w_len = 0.05
        w_width = 0.02
        
        v0 = bm_h.verts.new((0, 0, 0))
        v1 = bm_h.verts.new((-w_width*0.5, -w_len*0.5, 0))
        v2 = bm_h.verts.new((0, -w_len, 0))
        v3 = bm_h.verts.new((w_width*0.5, -w_len*0.5, 0))
        bm_h.faces.new((v0, v1, v2, v3))
        
        hm = bpy.data.meshes.new(f"Highlight_{'L' if side==-1 else 'R'}_{h}")
        bm_h.to_mesh(hm)
        bm_h.free()
        
        ho = bpy.data.objects.new(f"HighlightObj_{'L' if side==-1 else 'R'}_{h}", hm)
        ho.location = pos
        ho.rotation_euler = Euler((math.radians(35), math.radians(side * 15), math.radians(-side * 10)))
        ho.data.materials.append(mat_white)
        for f in hm.polygons:
            f.use_smooth = True
        bpy.context.collection.objects.link(ho)

create_folded_wing(side=-1)
create_folded_wing(side=1)

# Tail Feathers Fan
bm_tail = bmesh.new()
tail_count = 6
t_length = 0.22
t_width = 0.038

for i in range(tail_count):
    frac = (i / (tail_count - 1)) - 0.5
    angle = math.radians(frac * 24)
    
    x_off = frac * 0.07
    z_off = 0.44 - abs(frac) * 0.015
    y_start = -0.32
    
    # Flat tail feather blade
    v0 = bm_tail.verts.new((x_off - t_width*0.4, y_start, z_off))
    v1 = bm_tail.verts.new((x_off + t_width*0.4, y_start, z_off))
    
    y_end = y_start - t_length * math.cos(angle)
    x_end = x_off + t_length * math.sin(angle)
    z_end = z_off - 0.06
    
    v2 = bm_tail.verts.new((x_end + t_width*0.5, y_end, z_end))
    v3 = bm_tail.verts.new((x_end - t_width*0.5, y_end, z_end))
    
    bm_tail.faces.new((v0, v1, v2, v3))

tail_mesh = bpy.data.meshes.new("TailMesh")
bm_tail.to_mesh(tail_mesh)
bm_tail.free()

tail_obj = bpy.data.objects.new("Tail", tail_mesh)
tail_obj.data.materials.append(mat_dark)
for f in tail_mesh.polygons:
    f.use_smooth = True
bpy.context.collection.objects.link(tail_obj)

# ==============================================================================
# 4. CLEAN ORANGE-RED LEGS & CLAWED FEET
# ==============================================================================

def build_clean_foot(side=-1):
    """Constructs smooth bird legs with 3 front toes and 1 back toe."""
    hip_pos = Vector((side * 0.13, 0.01, 0.40))
    knee_pos = Vector((side * 0.12, 0.03, 0.24))
    ankle_pos = Vector((side * 0.12, 0.05, 0.08))

    # Upper Feathered Thigh (Feathered, body material)
    thigh_mesh = create_cylinder_mesh(f"ThighMesh_{'L' if side==-1 else 'R'}", radius1=0.045, radius2=0.022, depth=0.16, segments=14)
    thigh_obj = bpy.data.objects.new(f"Thigh_{'L' if side==-1 else 'R'}", thigh_mesh)
    thigh_obj.location = hip_pos.lerp(knee_pos, 0.5)
    thigh_obj.rotation_euler = Euler((math.radians(-12), math.radians(side * 6), 0))
    thigh_obj.data.materials.append(mat_body)
    bpy.context.collection.objects.link(thigh_obj)

    # Bare Lower Leg / Tarsus (Orange-red)
    tarsus_mesh = create_cylinder_mesh(f"TarsusMesh_{'L' if side==-1 else 'R'}", radius1=0.012, radius2=0.010, depth=0.16, segments=12)
    tarsus_obj = bpy.data.objects.new(f"Tarsus_{'L' if side==-1 else 'R'}", tarsus_mesh)
    tarsus_obj.location = knee_pos.lerp(ankle_pos, 0.5)
    tarsus_obj.rotation_euler = Euler((math.radians(8), math.radians(-side * 3), 0))
    tarsus_obj.data.materials.append(mat_feet)
    bpy.context.collection.objects.link(tarsus_obj)

    # Ankle Joint
    bpy.ops.mesh.primitive_uv_sphere_add(segments=12, ring_count=12, radius=0.014, location=ankle_pos)
    ankle_obj = bpy.context.active_object
    ankle_obj.name = f"Ankle_{'L' if side==-1 else 'R'}"
    ankle_obj.data.materials.append(mat_feet)
    for f in ankle_obj.data.polygons:
        f.use_smooth = True

    # Toes Configuration: (Angle relative to +Y forward, Length, IsRear)
    toes_data = [
        (math.radians(-32 * side), 0.14, False),  # Inner front toe
        (math.radians(0),          0.17, False),  # Middle front toe
        (math.radians(32 * side),  0.14, False),  # Outer front toe
        (math.radians(180),        0.10, True),   # Rear toe (Hallux)
    ]

    for toe_idx, (angle, toe_len, is_rear) in enumerate(toes_data):
        bm_toe = bmesh.new()
        
        dir_vec = Vector((math.sin(angle), math.cos(angle), 0)).normalized()
        
        # Clean smooth toe path points extending outward from ankle
        p0 = ankle_pos
        p1 = ankle_pos + dir_vec * (toe_len * 0.40) + Vector((0, 0, -0.035))
        p2 = ankle_pos + dir_vec * (toe_len * 0.80) + Vector((0, 0, -0.065))
        p3 = ankle_pos + dir_vec * (toe_len * 1.08) + Vector((0, 0, -0.075))  # Curved claw tip
        
        points = [p0, p1, p2, p3]
        radii = [0.011, 0.010, 0.008, 0.002]
        
        num_sides = 8
        rings = []
        
        for pt_idx, pt in enumerate(points):
            r = radii[pt_idx]
            ring = []
            for k in range(num_sides):
                rot_ang = 2 * math.pi * k / num_sides
                # Ring perpendicular to toe direction
                rx = r * math.cos(rot_ang)
                rz = r * math.sin(rot_ang)
                
                vx = pt.x + rx * math.cos(angle)
                vy = pt.y - rx * math.sin(angle)
                vz = pt.z + rz
                ring.append(bm_toe.verts.new((vx, vy, vz)))
            rings.append(ring)

        # Connect ring segments
        for i in range(len(rings) - 1):
            for k in range(num_sides):
                v1 = rings[i][k]
                v2 = rings[i][(k + 1) % num_sides]
                v3 = rings[i + 1][(k + 1) % num_sides]
                v4 = rings[i + 1][k]
                bm_toe.faces.new((v1, v2, v3, v4))

        # Seal claw tip cone
        v_tip = bm_toe.verts.new(p3 + dir_vec * 0.015 + Vector((0, 0, -0.005)))
        for k in range(num_sides):
            v1 = rings[-1][k]
            v2 = rings[-1][(k + 1) % num_sides]
            bm_toe.faces.new((v1, v2, v_tip))

        toe_mesh = bpy.data.meshes.new(f"ToeMesh_{'L' if side==-1 else 'R'}_{toe_idx}")
        bm_toe.to_mesh(toe_mesh)
        bm_toe.free()

        toe_obj = bpy.data.objects.new(f"Toe_{'L' if side==-1 else 'R'}_{toe_idx}", toe_mesh)
        toe_obj.data.materials.append(mat_feet)
        for f in toe_mesh.polygons:
            f.use_smooth = True
            
        bpy.context.collection.objects.link(toe_obj)

build_clean_foot(side=-1)
build_clean_foot(side=1)

# ==============================================================================
# FINAL ALIGNMENT & SELECTION
# ==============================================================================

bpy.ops.object.select_all(action='DESELECT')
body_obj.select_set(True)
bpy.context.view_layer.objects.active = body_obj
