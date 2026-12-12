import bpy
import bmesh
import math
from mathutils import Vector

# -----------------------------------------------------------------------------
# 1. Clear Default Scene
# -----------------------------------------------------------------------------
bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene

# -----------------------------------------------------------------------------
# 2. Procedural Materials Setup
# -----------------------------------------------------------------------------
def create_material(name, color, roughness=0.5, metallic=0.0):
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    bsdf = nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs['Base Color'].default_value = color
        bsdf.inputs['Roughness'].default_value = roughness
        bsdf.inputs['Metallic'].default_value = metallic
    return mat

mat_wood = create_material("Warm_Wood", (0.26, 0.13, 0.05, 1.0), roughness=0.35)
mat_mattress = create_material("Green_Mattress", (0.24, 0.42, 0.26, 1.0), roughness=0.7)
mat_blanket = create_material("Pink_Blanket", (0.92, 0.70, 0.74, 1.0), roughness=0.8)
mat_comforter = create_material("White_Comforter", (0.95, 0.94, 0.90, 1.0), roughness=0.85)
mat_pillow = create_material("White_Pillow", (0.98, 0.97, 0.95, 1.0), roughness=0.6)

# -----------------------------------------------------------------------------
# 3. Bed Frame Components Construction
# -----------------------------------------------------------------------------
def build_leg(name, location, post_height, total_height):
    """Builds a tapered leg transitioning into a square post with a cap."""
    mesh = bpy.data.meshes.new(name)
    obj = bpy.data.objects.new(name, mesh)
    scene.collection.objects.link(obj)
    
    bm = bmesh.new()
    segments = 16
    r_bot, r_top = 0.025, 0.04
    z_mid = 0.32
    
    bot_verts = [bm.verts.new((r_bot * math.cos(2*math.pi*i/segments), r_bot * math.sin(2*math.pi*i/segments), 0)) for i in range(segments)]
    mid_verts = [bm.verts.new((r_top * math.cos(2*math.pi*i/segments), r_top * math.sin(2*math.pi*i/segments), z_mid)) for i in range(segments)]
    
    bm.faces.new(reversed(bot_verts))
    for i in range(segments):
        ni = (i + 1) % segments
        bm.faces.new([bot_verts[i], bot_verts[ni], mid_verts[ni], mid_verts[i]])
        
    pw = 0.042
    top_square = [
        bm.verts.new((-pw, -pw, post_height)),
        bm.verts.new(( pw, -pw, post_height)),
        bm.verts.new(( pw,  pw, post_height)),
        bm.verts.new((-pw,  pw, post_height))
    ]
    
    for i in range(segments):
        ni = (i + 1) % segments
        sq_i = (i * 4) // segments
        sq_ni = (ni * 4) // segments
        if sq_i == sq_ni:
            bm.faces.new([mid_verts[i], mid_verts[ni], top_square[sq_i]])
        else:
            bm.faces.new([mid_verts[i], mid_verts[ni], top_square[sq_ni], top_square[sq_i]])
            
    cap_top = bm.verts.new((0, 0, total_height))
    for i in range(4):
        ni = (i + 1) % 4
        bm.faces.new([top_square[i], top_square[ni], cap_top])
        
    bm.to_mesh(mesh)
    bm.free()
    
    obj.location = location
    obj.data.materials.append(mat_wood)
    
    for poly in mesh.polygons:
        poly.use_smooth = True
        
    bev = obj.modifiers.new("Bevel", "BEVEL")
    bev.width = 0.004
    bev.segments = 2
    return obj

def add_box(bm, center, size):
    res = bmesh.ops.create_cube(bm, size=1.0)
    for v in res['verts']:
        v.co.x = v.co.x * size[0] + center[0]
        v.co.y = v.co.y * size[1] + center[1]
        v.co.z = v.co.z * size[2] + center[2]

def create_headboard():
    mesh = bpy.data.meshes.new("Headboard")
    obj = bpy.data.objects.new("Headboard", mesh)
    scene.collection.objects.link(obj)
    bm = bmesh.new()
    
    add_box(bm, (0, 0, 0.40), (1.48, 0.04, 0.08))
    
    n_arch = 24
    xs = [-0.74 + i * (1.48 / n_arch) for i in range(n_arch + 1)]
    thick_y = 0.045
    rail_h = 0.07
    
    for i in range(n_arch):
        x1, x2 = xs[i], xs[i+1]
        z1 = 1.12 + 0.08 * math.cos((x1 / 0.74) * (math.pi / 2))
        z2 = 1.12 + 0.08 * math.cos((x2 / 0.74) * (math.pi / 2))
        
        v0 = bm.verts.new((x1, -thick_y/2, z1 - rail_h/2))
        v1 = bm.verts.new((x2, -thick_y/2, z2 - rail_h/2))
        v2 = bm.verts.new((x2,  thick_y/2, z2 - rail_h/2))
        v3 = bm.verts.new((x1,  thick_y/2, z1 - rail_h/2))
        
        v4 = bm.verts.new((x1, -thick_y/2, z1 + rail_h/2))
        v5 = bm.verts.new((x2, -thick_y/2, z2 + rail_h/2))
        v6 = bm.verts.new((x2,  thick_y/2, z2 + rail_h/2))
        v7 = bm.verts.new((x1,  thick_y/2, z1 + rail_h/2))
        
        bm.faces.new([v0, v1, v2, v3])
        bm.faces.new([v4, v7, v6, v5])
        bm.faces.new([v0, v4, v5, v1])
        bm.faces.new([v3, v2, v6, v7])
        if i == 0:
            bm.faces.new([v0, v3, v7, v4])
        if i == n_arch - 1:
            bm.faces.new([v1, v5, v6, v2])
            
    num_slats = 7
    for i in range(num_slats):
        slat_x = -0.58 + i * (1.16 / (num_slats - 1))
        z_bot = 0.44
        z_top = 1.12 + 0.08 * math.cos((slat_x / 0.74) * (math.pi / 2)) - rail_h/2
        slat_h = z_top - z_bot
        if slat_h > 0.05:
            add_box(bm, (slat_x, 0, z_bot + slat_h/2), (0.09, 0.02, slat_h))
            
    bm.to_mesh(mesh)
    bm.free()
    
    obj.location = (0, 1.01, 0)
    obj.data.materials.append(mat_wood)
    
    for poly in mesh.polygons:
        poly.use_smooth = True
    bev = obj.modifiers.new("Bevel", "BEVEL")
    bev.width = 0.004
    bev.segments = 2
    return obj

def create_footboard():
    mesh = bpy.data.meshes.new("Footboard")
    obj = bpy.data.objects.new("Footboard", mesh)
    scene.collection.objects.link(obj)
    bm = bmesh.new()
    
    add_box(bm, (0, 0, 0.40), (1.48, 0.04, 0.08))
    add_box(bm, (0, 0, 0.58), (1.48, 0.05, 0.06))
    
    num_slats = 5
    for i in range(num_slats):
        slat_x = -0.52 + i * (1.04 / (num_slats - 1))
        add_box(bm, (slat_x, 0, 0.49), (0.10, 0.02, 0.12))
        
    bm.to_mesh(mesh)
    bm.free()
    
    obj.location = (0, -1.01, 0)
    obj.data.materials.append(mat_wood)
    
    for poly in mesh.polygons:
        poly.use_smooth = True
    bev = obj.modifiers.new("Bevel", "BEVEL")
    bev.width = 0.004
    bev.segments = 2
    return obj

def create_side_rails():
    mesh = bpy.data.meshes.new("SideRails")
    obj = bpy.data.objects.new("SideRails", mesh)
    scene.collection.objects.link(obj)
    bm = bmesh.new()
    
    add_box(bm, (-0.76, 0, 0.34), (0.04, 1.98, 0.14))
    add_box(bm, (0.76, 0, 0.34), (0.04, 1.98, 0.14))
    
    for i in range(10):
        y = -0.90 + i * (1.80 / 9)
        add_box(bm, (0, y, 0.29), (1.48, 0.08, 0.02))
        
    bm.to_mesh(mesh)
    bm.free()
    
    obj.data.materials.append(mat_wood)
    for poly in mesh.polygons:
        poly.use_smooth = True
    bev = obj.modifiers.new("Bevel", "BEVEL")
    bev.width = 0.003
    bev.segments = 2
    return obj

# Build wooden frame structure
build_leg("Leg_RL", (-0.78, 1.01, 0), post_height=1.22, total_height=1.26)
build_leg("Leg_RR", (0.78, 1.01, 0), post_height=1.22, total_height=1.26)
build_leg("Leg_FL", (-0.78, -1.01, 0), post_height=0.58, total_height=0.62)
build_leg("Leg_FR", (0.78, -1.01, 0), post_height=0.58, total_height=0.62)
create_headboard()
create_footboard()
create_side_rails()

# -----------------------------------------------------------------------------
# 4. Green Mattress Construction
# -----------------------------------------------------------------------------
def create_mattress():
    mesh = bpy.data.meshes.new("Mattress")
    obj = bpy.data.objects.new("Mattress", mesh)
    scene.collection.objects.link(obj)
    bm = bmesh.new()
    
    bmesh.ops.create_cube(bm, size=1.0)
    for v in bm.verts:
        v.co.x *= 1.48
        v.co.y *= 1.96
        v.co.z *= 0.22
        
    bm.to_mesh(mesh)
    bm.free()
    
    obj.location = (0, 0, 0.41)
    obj.data.materials.append(mat_mattress)
    for poly in mesh.polygons:
        poly.use_smooth = True
        
    bev = obj.modifiers.new("Bevel", "BEVEL")
    bev.width = 0.04
    bev.segments = 4
    
    sub = obj.modifiers.new("Subsurf", "SUBSURF")
    sub.levels = 1
    sub.render_levels = 2
    return obj

create_mattress()

# -----------------------------------------------------------------------------
# 5. Layered Bedding Construction (Blanket, Comforter, Pillows)
# -----------------------------------------------------------------------------
def create_blanket():
    mesh = bpy.data.meshes.new("Blanket")
    obj = bpy.data.objects.new("Blanket", mesh)
    scene.collection.objects.link(obj)
    
    bm = bmesh.new()
    nx, ny = 40, 50
    x_min, x_max = -0.80, 0.80
    y_min, y_max = -1.03, 0.28
    
    grid = []
    for j in range(ny):
        row = []
        v_y = y_min + (y_max - y_min) * (j / (ny - 1))
        for i in range(nx):
            v_x = x_min + (x_max - x_min) * (i / (nx - 1))
            
            drop_x = 0.0
            if abs(v_x) > 0.72:
                d = (abs(v_x) - 0.72) / (0.80 - 0.72)
                drop_x = (d**1.5) * 0.22
                
            drop_y = 0.0
            if v_y < -0.96:
                d = (-0.96 - v_y) / (-0.96 - (-1.03))
                drop_y = (d**1.5) * 0.22
                
            v_z = 0.525 - max(drop_x, drop_y)
            
            if v_z > 0.35:
                wave = (math.sin(v_x * 12.0) * 0.008 + 
                        math.cos(v_y * 14.0) * 0.008 + 
                        math.sin((v_x + v_y) * 18.0) * 0.005)
                v_z += wave
                
            v = bm.verts.new((v_x, v_y, v_z))
            row.append(v)
        grid.append(row)
        
    for j in range(ny - 1):
        for i in range(nx - 1):
            bm.faces.new([grid[j][i], grid[j][i+1], grid[j+1][i+1], grid[j+1][i]])
            
    bm.to_mesh(mesh)
    bm.free()
    
    obj.data.materials.append(mat_blanket)
    for poly in mesh.polygons:
        poly.use_smooth = True
        
    sol = obj.modifiers.new("Solidify", "SOLIDIFY")
    sol.thickness = 0.012
    sol.offset = -1.0
    
    sub = obj.modifiers.new("Subsurf", "SUBSURF")
    sub.levels = 2
    sub.render_levels = 2
    return obj

def create_comforter():
    mesh = bpy.data.meshes.new("Comforter")
    obj = bpy.data.objects.new("Comforter", mesh)
    scene.collection.objects.link(obj)
    
    bm = bmesh.new()
    nu, nv = 35, 45
    u_min, u_max = -0.77, 0.77
    
    grid = []
    for j in range(nv):
        row = []
        t = j / (nv - 1)
        
        if t <= 0.5:
            t_sub = t / 0.5
            cy = 0.18 + t_sub * (0.63 - 0.18)
            cz = 0.535 + math.sin(t_sub * math.pi * 0.5) * 0.03
        else:
            t_sub = (t - 0.5) / 0.5
            cy = 0.63 - t_sub * (0.63 - 0.32)
            cz = 0.565 + math.sin((1.0 - t_sub) * math.pi * 0.5) * 0.075 + t_sub * 0.02
            
        for i in range(nu):
            cx = u_min + (u_max - u_min) * (i / (nu - 1))
            drop_x = 0.0
            if abs(cx) > 0.71:
                d = (abs(cx) - 0.71) / (0.77 - 0.71)
                drop_x = (d**1.8) * 0.18
                
            fz = cz - drop_x
            puff = (math.sin(cx * 10.0) * math.cos(cy * 12.0)) * 0.012 + math.sin(cy * 25.0) * 0.005
            v = bm.verts.new((cx, cy, fz + puff))
            row.append(v)
        grid.append(row)
        
    for j in range(nv - 1):
        for i in range(nu - 1):
            bm.faces.new([grid[j][i], grid[j][i+1], grid[j+1][i+1], grid[j+1][i]])
            
    bm.to_mesh(mesh)
    bm.free()
    
    obj.data.materials.append(mat_comforter)
    for poly in mesh.polygons:
        poly.use_smooth = True
        
    sol = obj.modifiers.new("Solidify", "SOLIDIFY")
    sol.thickness = 0.028
    
    sub = obj.modifiers.new("Subsurf", "SUBSURF")
    sub.levels = 2
    sub.render_levels = 2
    return obj

def create_pillow(name, location, rotation, size=(0.62, 0.40, 0.16)):
    mesh = bpy.data.meshes.new(name)
    obj = bpy.data.objects.new(name, mesh)
    scene.collection.objects.link(obj)
    
    bm = bmesh.new()
    wx, wy, wz = size[0]/2, size[1]/2, size[2]/2
    
    bmesh.ops.create_cube(bm, size=1.0)
    for v in bm.verts:
        px, py, pz = v.co.x * 2.0, v.co.y * 2.0, v.co.z * 2.0
        bulge = (1.0 - 0.3 * (px**4)) * (1.0 - 0.3 * (py**4))
        v.co.x = px * wx
        v.co.y = py * wy
        v.co.z = pz * wz * bulge
        if abs(pz) < 0.1:
            v.co.x *= 1.04
            v.co.y *= 1.04

    bm.to_mesh(mesh)
    bm.free()
    
    obj.location = location
    obj.rotation_euler = rotation
    obj.data.materials.append(mat_pillow)
    
    for poly in mesh.polygons:
        poly.use_smooth = True
        
    sub = obj.modifiers.new("Subsurf", "SUBSURF")
    sub.levels = 2
    sub.render_levels = 2
    
    bev = obj.modifiers.new("Bevel", "BEVEL")
    bev.width = 0.02
    bev.segments = 3
    return obj

create_blanket()
create_comforter()

# Pillows arranged at the headboard
create_pillow("Pillow_Back_L", (-0.35, 0.74, 0.62), (math.radians(65), 0, math.radians(-5)))
create_pillow("Pillow_Back_R", (0.35, 0.74, 0.62), (math.radians(65), 0, math.radians(5)))
create_pillow("Pillow_Front_L", (-0.32, 0.54, 0.56), (math.radians(45), 0, math.radians(-3)), size=(0.55, 0.36, 0.14))
create_pillow("Pillow_Front_R", (0.32, 0.54, 0.56), (math.radians(45), 0, math.radians(3)), size=(0.55, 0.36, 0.14))

# -----------------------------------------------------------------------------
# 6. Camera & Studio Lighting (Elevated Three-Quarter View)
# -----------------------------------------------------------------------------
cam_data = bpy.data.cameras.new("Camera")
cam_data.lens = 48
cam_obj = bpy.data.objects.new("Camera", cam_data)
scene.collection.objects.link(cam_obj)
scene.camera = cam_obj

cam_pos = Vector((2.8, -3.3, 2.3))
target = Vector((0.0, -0.1, 0.55))
cam_obj.location = cam_pos
direction = target - cam_pos
cam_obj.rotation_euler = direction.to_track_quat('-Z', 'Y').to_euler()

# Key Light
key_data = bpy.data.lights.new(name="KeyLight", type='AREA')
key_data.energy = 250
key_data.size = 2.5
key_data.color = (1.0, 0.96, 0.90)
key_obj = bpy.data.objects.new("KeyLight", key_data)
key_obj.location = (2.5, -2.0, 3.5)
key_obj.rotation_euler = (math.radians(45), math.radians(15), math.radians(30))
scene.collection.objects.link(key_obj)

# Fill Light
fill_data = bpy.data.lights.new(name="FillLight", type='AREA')
fill_data.energy = 100
fill_data.size = 3.0
fill_data.color = (0.90, 0.95, 1.0)
fill_obj = bpy.data.objects.new("FillLight", fill_data)
fill_obj.location = (-2.5, 1.0, 2.5)
fill_obj.rotation_euler = (math.radians(50), math.radians(-20), math.radians(-60))
scene.collection.objects.link(fill_obj)

# Rim Light
rim_data = bpy.data.lights.new(name="RimLight", type='SPOT')
rim_data.energy = 150
rim_data.spot_size = math.radians(60)
rim_obj = bpy.data.objects.new("RimLight", rim_data)
rim_obj.location = (0.0, 2.8, 3.0)
direction_rim = Vector((0.0, 0.0, 0.5)) - rim_obj.location
rim_obj.rotation_euler = direction_rim.to_track_quat('-Z', 'Y').to_euler()
scene.collection.objects.link(rim_obj)