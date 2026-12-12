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
# QUAD PRIMITIVE GENERATORS (Strict Clean Quad Topology)
# ==============================================================================

def create_quad_sphere_mesh(name, radius=1.0, cuts=3):
    """Generates a pure quad sphere from a subdivided cube (zero triangles/fans)."""
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=2.0)
    if cuts > 0:
        bmesh.ops.subdivide_edges(bm, edges=list(bm.edges), cuts=cuts)
    for v in bm.verts:
        v.co.normalize()
        v.co *= radius
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    return mesh

def create_quad_box_cylinder(name, radius=0.015, height=0.2, cuts=3):
    """Generates a smooth quad box cylinder with quad top and bottom caps."""
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    for v in bm.verts:
        nx, ny = v.co.x, v.co.y
        d = math.hypot(nx, ny)
        if d > 0.0001:
            vx = (nx / d) * radius
            vy = (ny / d) * radius
        else:
            vx, vy = 0.0, 0.0
        vz = (v.co.z + 1.0) * 0.5 * height
        v.co = Vector((vx, vy, vz))
        
    if cuts > 0:
        vert_edges = [e for e in bm.edges if abs(e.verts[0].co.z - e.verts[1].co.z) > 0.001]
        bmesh.ops.subdivide_edges(bm, edges=vert_edges, cuts=cuts)
        
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    return mesh

def create_toe_mesh(name, length=0.12, base_rad=0.008, tip_rad=0.003, angle=0.0, segments=5):
    """Generates a curved toe tube with pure quad topology and clean quad caps."""
    bm = bmesh.new()
    rings = []
    
    for i in range(segments + 1):
        t = i / segments
        rad = base_rad * (1.0 - t) + tip_rad * t
        
        fwd = t * length
        drop = 0.05 * (t ** 1.5)
        
        cx = fwd * math.sin(angle)
        cy = fwd * math.cos(angle)
        cz = -drop
        
        ring = []
        for k in range(4):
            a = math.pi / 4.0 + k * (math.pi / 2.0)
            rx = rad * math.cos(a)
            ry = rad * math.sin(a)
            
            vx = cx + rx * math.cos(angle)
            vy = cy - rx * math.sin(angle)
            vz = cz + ry
            ring.append(bm.verts.new((vx, vy, vz)))
        rings.append(ring)
        
    for i in range(segments):
        for k in range(4):
            v1 = rings[i][k]
            v2 = rings[i][(k + 1) % 4]
            v3 = rings[i + 1][(k + 1) % 4]
            v4 = rings[i + 1][k]
            bm.faces.new((v1, v2, v3, v4))
            
    bm.faces.new(list(reversed(rings[0])))
    bm.faces.new(rings[-1])
    
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    return mesh

def create_beak_mesh(name, length=0.14, height=0.045, width=0.036):
    """Generates a curved salmon-pink quad beak mesh tapering to a fine tip."""
    bm = bmesh.new()
    segments = 6
    rings = []
    
    for i in range(segments + 1):
        t = i / segments
        w = width * (1.0 - t ** 0.85) + 0.002
        h = height * (1.0 - t ** 0.75) + 0.002
        
        y = t * length
        z = -0.015 * (t ** 1.5)
        
        v0 = bm.verts.new((-w * 0.5, y, z + h * 0.5))
        v1 = bm.verts.new(( w * 0.5, y, z + h * 0.5))
        v2 = bm.verts.new(( w * 0.5, y, z - h * 0.5))
        v3 = bm.verts.new((-w * 0.5, y, z - h * 0.5))
        rings.append([v0, v1, v2, v3])
        
    for i in range(segments):
        for k in range(4):
            v1 = rings[i][k]
            v2 = rings[i][(k + 1) % 4]
            v3 = rings[i + 1][(k + 1) % 4]
            v4 = rings[i + 1][k]
            bm.faces.new((v1, v2, v3, v4))
            
    bm.faces.new(list(reversed(rings[0])))
    bm.faces.new(rings[-1])
    
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    return mesh

# ==============================================================================
# UNIFIED BIRD BODY & HEAD GEOMETRY (Continuous Plump Form)
# ==============================================================================

mesh_body = create_quad_sphere_mesh("Bird_Body_Mesh", radius=1.0, cuts=4)
body_obj = bpy.data.objects.new("Bird_Body", mesh_body)
bpy.context.collection.objects.link(body_obj)

# Deform quad sphere into a seamless plump shorebird posture (Torso + Neck + Head)
for v in mesh_body.vertices:
    nx, ny, nz = v.co
    r_lat = math.sqrt(nx * nx + ny * ny)
    dir_x = nx / r_lat if r_lat > 1e-5 else 0.0
    dir_y = ny / r_lat if r_lat > 1e-5 else 0.0
    
    u = (nz + 1.0) * 0.5  # 0 at bottom, 1 at top crown
    z_out = 0.22 + 0.80 * u
    
    if u < 0.65:
        # Belly and lower body
        bu = u / 0.65
        rad_x = 0.05 + 0.17 * math.sin(bu * math.pi * 0.85)
        rad_y = 0.05 + 0.20 * math.sin(bu * math.pi * 0.85)
        center_y = 0.02 * math.sin(bu * math.pi)
    else:
        # Neck to Head transition
        hu = (u - 0.65) / 0.35
        head_rad = 0.095 * math.sin(hu * math.pi * 0.85) + 0.035 * (1.0 - hu)
        rad_x = head_rad
        rad_y = head_rad * 1.05
        center_y = 0.03 + 0.06 * math.sin(hu * math.pi * 0.8)
        
    # Cap rounding at extremities
    if u > 0.95:
        cap = math.sqrt(max(0.0, 1.0 - ((u - 0.95) / 0.05)**2))
        rad_x *= cap
        rad_y *= cap
    elif u < 0.08:
        bot = math.sqrt(max(0.0, 1.0 - ((0.08 - u) / 0.08)**2))
        rad_x *= bot
        rad_y *= bot
        
    x_out = dir_x * rad_x
    y_out = center_y + dir_y * rad_y
    
    # Slight back flattening
    if dir_y < 0:
        y_out *= 0.95
        
    v.co = Vector((x_out, y_out, z_out))

# Procedural vertex colors for feather plumage transition (Light chest/head -> Dark back)
color_layer = mesh_body.color_attributes.new(name="Col", type='FLOAT_COLOR', domain='POINT')
c_dark = Vector((0.12, 0.13, 0.15, 1.0))
c_light = Vector((0.82, 0.84, 0.87, 1.0))

for i, v in enumerate(mesh_body.vertices):
    co = v.co
    height_factor = max(0.0, min(1.0, (co.z - 0.35) / 0.65))
    front_factor = max(0.0, min(1.0, (co.y + 0.02) / 0.22))
    
    blend = 0.45 * height_factor + 0.55 * front_factor
    if co.y < -0.01 and co.z < 0.82:
        blend *= 0.20
        
    blend = max(0.0, min(1.0, blend))
    final_col = c_dark.lerp(c_light, blend)
    color_layer.data[i].color = (final_col.x, final_col.y, final_col.z, final_col.w)

body_obj.data.materials.append(mat_body)

mod_sub = body_obj.modifiers.new("Subsurf", 'SUBSURF')
mod_sub.levels = 2
mod_sub.render_levels = 2
for f in mesh_body.polygons:
    f.use_smooth = True

# ==============================================================================
# BEAK & EYES (EMBEDDED SOLIDLY IN HEAD)
# ==============================================================================

# Salmon-Pink Beak cleanly embedded into head front
beak_mesh = create_beak_mesh("BeakMesh", length=0.14, height=0.042, width=0.034)
beak_obj = bpy.data.objects.new("Beak", beak_mesh)
beak_obj.location = Vector((0.0, 0.130, 0.910))
beak_obj.rotation_euler = Euler((math.radians(6), 0, 0))
beak_obj.data.materials.append(mat_beak)

mod_beak = beak_obj.modifiers.new("Subsurf", 'SUBSURF')
mod_beak.levels = 1
for f in beak_mesh.polygons:
    f.use_smooth = True
bpy.context.collection.objects.link(beak_obj)

# Eyes (Glossy black quad spheres embedded into side head sockets)
for side in [-1, 1]:
    eye_mesh = create_quad_sphere_mesh(f"EyeMesh_{'L' if side==-1 else 'R'}", radius=0.020, cuts=2)
    eye_obj = bpy.data.objects.new(f"Eye_{'L' if side==-1 else 'R'}", eye_mesh)
    eye_obj.location = Vector((side * 0.088, 0.110, 0.930))
    eye_obj.data.materials.append(mat_eye)
    for f in eye_mesh.polygons:
        f.use_smooth = True
    bpy.context.collection.objects.link(eye_obj)

# ==============================================================================
# INTEGRATED FOLDED WINGS & FLAT TAIL
# ==============================================================================

def create_wing_mesh(name, side=-1):
    """Creates a smooth, solid, contoured 3D folded wing mantle fitting flush against body flank."""
    bm = bmesh.new()
    nu, nv = 4, 8
    grid_top, grid_bot = [], []
    
    for i in range(nu + 1):
        u = i / nu
        row_top, row_bot = [], []
        for j in range(nv + 1):
            v = j / nv
            
            # Wing sweeping back and down along body flank
            wy = 0.10 - v * 0.55
            wz = 0.78 - v * 0.36
            
            # Fitting curve directly into body flank
            body_x = side * (0.12 + 0.06 * math.sin(math.pi * v))
            
            height_span = 0.20 * (1.0 - 0.65 * v)
            thick = (0.024 * (1.0 - 0.75 * v)) * math.sin(u * math.pi)
            
            px = body_x + side * (thick + 0.005 * math.sin(u * math.pi))
            py = wy + (u - 0.5) * 0.02
            pz = wz + (u - 0.5) * height_span
            
            norm_x = side * 0.9
            norm_y = 0.2
            norm_z = 0.3 * (0.5 - u)
            norm = Vector((norm_x, norm_y, norm_z)).normalized()
            
            p_base = Vector((px, py, pz))
            row_top.append(bm.verts.new(p_base + norm * (thick * 0.5)))
            row_bot.append(bm.verts.new(p_base - norm * (thick * 0.5)))
            
        grid_top.append(row_top)
        grid_bot.append(row_bot)
        
    for i in range(nu):
        for j in range(nv):
            bm.faces.new((grid_top[i][j], grid_top[i+1][j], grid_top[i+1][j+1], grid_top[i][j+1]))
            bm.faces.new((grid_bot[i][j], grid_bot[i][j+1], grid_bot[i+1][j+1], grid_bot[i+1][j]))
            
    for j in range(nv):
        bm.faces.new((grid_top[0][j], grid_top[0][j+1], grid_bot[0][j+1], grid_bot[0][j]))
        bm.faces.new((grid_top[nu][j], grid_bot[nu][j], grid_bot[nu][j+1], grid_top[nu][j+1]))
    for i in range(nu):
        bm.faces.new((grid_top[i][0], grid_bot[i][0], grid_bot[i+1][0], grid_top[i+1][0]))
        bm.faces.new((grid_top[i][nv], grid_top[i+1][nv], grid_bot[i+1][nv], grid_bot[i][nv]))
        
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    return mesh

def create_highlight_feather_mesh(name, side=-1, scale_y=0.08, scale_z=0.03):
    """Creates a sleek feather covert highlight patch sitting flush on the wing surface."""
    bm = bmesh.new()
    v0 = bm.verts.new((0, -scale_y*0.5, 0))
    v1 = bm.verts.new((side*0.003, 0, scale_z*0.5))
    v2 = bm.verts.new((0, scale_y*0.5, 0))
    v3 = bm.verts.new((side*0.003, 0, -scale_z*0.5))
    
    bm.faces.new((v0, v1, v2, v3))
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    return mesh

for side in [-1, 1]:
    w_mesh = create_wing_mesh(f"WingMesh_{'L' if side==-1 else 'R'}", side=side)
    w_obj = bpy.data.objects.new(f"Wing_{'L' if side==-1 else 'R'}", w_mesh)
    w_obj.data.materials.append(mat_dark)
    
    mod_w = w_obj.modifiers.new("Subsurf", 'SUBSURF')
    mod_w.levels = 1
    for f in w_mesh.polygons:
        f.use_smooth = True
    bpy.context.collection.objects.link(w_obj)
    
    # White feather highlight accents cleanly placed flush on wing coverts
    hl_positions = [
        Vector((side * 0.155, -0.02, 0.68)),
        Vector((side * 0.145, -0.10, 0.62)),
        Vector((side * 0.130, -0.18, 0.56)),
        Vector((side * 0.110, -0.26, 0.50)),
    ]
    for h_idx, pos in enumerate(hl_positions):
        hl_mesh = create_highlight_feather_mesh(f"HighlightMesh_{'L' if side==-1 else 'R'}_{h_idx}", side=side, scale_y=0.07, scale_z=0.025)
        hl_obj = bpy.data.objects.new(f"WingHighlight_{'L' if side==-1 else 'R'}_{h_idx}", hl_mesh)
        hl_obj.location = pos
        hl_obj.rotation_euler = Euler((math.radians(15), 0, math.radians(side * -10)))
        hl_obj.data.materials.append(mat_white)
        for f in hl_mesh.polygons:
            f.use_smooth = True
        bpy.context.collection.objects.link(hl_obj)

# Flat Fan Tail
def create_tail_mesh(name):
    """Creates a cohesive flat fan tail extending backward from rump."""
    bm = bmesh.new()
    nu, nv = 4, 5
    grid_top, grid_bot = [], []
    
    for i in range(nu + 1):
        u = i / nu
        u_factor = (u - 0.5) * 2.0
        row_top, row_bot = [], []
        
        for j in range(nv + 1):
            v = j / nv
            y = -0.14 - v * 0.34
            z = 0.46 - v * 0.08 - 0.012 * (u_factor ** 2)
            
            w_base = 0.05
            w_tip = 0.14
            w = (1.0 - v) * w_base + v * w_tip
            x = u_factor * w
            
            p_center = Vector((x, y, z))
            row_top.append(bm.verts.new(p_center + Vector((0, 0, 0.005))))
            row_bot.append(bm.verts.new(p_center - Vector((0, 0, 0.005))))
            
        grid_top.append(row_top)
        grid_bot.append(row_bot)
        
    for i in range(nu):
        for j in range(nv):
            bm.faces.new((grid_top[i][j], grid_top[i+1][j], grid_top[i+1][j+1], grid_top[i][j+1]))
            bm.faces.new((grid_bot[i][j], grid_bot[i][j+1], grid_bot[i+1][j+1], grid_bot[i+1][j]))
            
    for j in range(nv):
        bm.faces.new((grid_top[0][j], grid_top[0][j+1], grid_bot[0][j+1], grid_bot[0][j]))
        bm.faces.new((grid_top[nu][j], grid_bot[nu][j], grid_bot[nu][j+1], grid_top[nu][j+1]))
    for i in range(nu):
        bm.faces.new((grid_top[i][0], grid_bot[i][0], grid_bot[i+1][0], grid_top[i+1][0]))
        bm.faces.new((grid_top[i][nv], grid_top[i+1][nv], grid_bot[i+1][nv], grid_bot[i][nv]))
        
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    return mesh

tail_mesh = create_tail_mesh("TailMesh")
tail_obj = bpy.data.objects.new("Tail", tail_mesh)
tail_obj.data.materials.append(mat_dark)
mod_tail = tail_obj.modifiers.new("Subsurf", 'SUBSURF')
mod_tail.levels = 1
for f in tail_mesh.polygons:
    f.use_smooth = True
bpy.context.collection.objects.link(tail_obj)

# ==============================================================================
# LEGS & FEET (SEAMLESSLY CONNECTED FROM LOWER BODY TO GROUND Z=0)
# ==============================================================================

def build_foot(side=-1):
    """Constructs contiguous leg assembly: thigh inside body, tarsus, and ground-resting toes."""
    leg_objects = []
    
    # 1. Feathered Thigh (Top penetrates deep into body z=0.32, knee at z=0.18, y=0.04)
    thigh_mesh = create_quad_box_cylinder(f"ThighMesh_{'L' if side==-1 else 'R'}", radius=0.024, height=0.145, cuts=2)
    thigh_obj = bpy.data.objects.new(f"Thigh_{'L' if side==-1 else 'R'}", thigh_mesh)
    thigh_obj.location = Vector((side * 0.065, 0.04, 0.18))  # Knee location (bottom of thigh)
    thigh_obj.rotation_euler = Euler((-math.radians(8.0), 0, 0))
    thigh_obj.data.materials.append(mat_body)
    for f in thigh_mesh.polygons:
        f.use_smooth = True
    bpy.context.collection.objects.link(thigh_obj)
    leg_objects.append(thigh_obj)

    # 2. Lower Leg (Tarsus) - Top touches knee (z=0.18, y=0.04), bottom at ankle (z=0.05, y=0.03)
    tarsus_mesh = create_quad_box_cylinder(f"TarsusMesh_{'L' if side==-1 else 'R'}", radius=0.009, height=0.13, cuts=3)
    tarsus_obj = bpy.data.objects.new(f"Tarsus_{'L' if side==-1 else 'R'}", tarsus_mesh)
    tarsus_obj.location = Vector((side * 0.065, 0.03, 0.05))  # Ankle location (bottom of tarsus)
    tarsus_obj.rotation_euler = Euler((math.radians(4.4), 0, 0))
    tarsus_obj.data.materials.append(mat_feet)
    for f in tarsus_mesh.polygons:
        f.use_smooth = True
    bpy.context.collection.objects.link(tarsus_obj)
    leg_objects.append(tarsus_obj)

    # 3. Toes (Base at ankle z=0.05, branching down to rest on ground z=0.0)
    toe_configs = [
        (math.radians(-22), 0.11),  # Inner front
        (math.radians(0),   0.13),  # Middle front
        (math.radians(22),  0.11),  # Outer front
        (math.radians(180), 0.07),  # Rear hallux
    ]

    ankle_pos = Vector((side * 0.065, 0.03, 0.05))

    for toe_idx, (angle, toe_len) in enumerate(toe_configs):
        t_mesh = create_toe_mesh(f"ToeMesh_{toe_idx}", length=toe_len, base_rad=0.008, tip_rad=0.003, angle=angle, segments=5)
        t_obj = bpy.data.objects.new(f"Toe_{'L' if side==-1 else 'R'}_{toe_idx}", t_mesh)
        t_obj.location = ankle_pos
        t_obj.data.materials.append(mat_feet)
        for f in t_mesh.polygons:
            f.use_smooth = True
        bpy.context.collection.objects.link(t_obj)
        leg_objects.append(t_obj)

    return leg_objects

build_foot(side=-1)  # Left leg & foot
build_foot(side=1)   # Right leg & foot

# ==============================================================================
# FINAL SCENE SELECTION & FOCUS
# ==============================================================================

bpy.ops.object.select_all(action='DESELECT')
body_obj.select_set(True)
bpy.context.view_layer.objects.active = body_obj
