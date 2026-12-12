import bpy
import bmesh
import math

def clear_scene():
    if bpy.context.object and bpy.context.object.mode != 'OBJECT':
        bpy.ops.object.mode_set(mode='OBJECT')
    bpy.ops.object.select_all(action='SELECT')
    bpy.ops.object.delete(use_global=False)
    for block in list(bpy.data.meshes):
        bpy.data.meshes.remove(block)
    for block in list(bpy.data.materials):
        bpy.data.materials.remove(block)

def build_x_coords():
    pos_x = [
        0.0000, 0.0150, 0.0300, 0.0450, 
        0.0570, 0.0600, 0.0630, # V-groove 1
        0.0750, 0.0900, 0.1050,
        0.1170, 0.1200, 0.1230, # V-groove 2
        0.1325, 0.1400, 0.1475, 0.1540, # Hinge region & inner panel shoulder
        0.1580, 0.1600, 0.1620, 0.1640, 0.1660, # Bead profile & quirks
        0.1740, 0.1820, 0.1870, 0.1900  # Stile margin & outer chamfer
    ]
    neg_x = [-x for x in reversed(pos_x[1:])]
    return neg_x + pos_x

def build_z_coords():
    return [
        -0.6750, -0.6720, -0.6200, -0.5700,
        -0.5230, -0.5200, -0.5170, # Bottom rail reveal line
        -0.4750, -0.4650, -0.4575, -0.4500, -0.4425, -0.4350, -0.4250, # Lower hinge cup
        -0.3000, -0.1500, 0.0000, 0.1500, 0.3000, # Mid section
        0.4250, 0.4350, 0.4425, 0.4500, 0.4575, 0.4650, 0.4750, # Upper hinge cup
        0.5170, 0.5200, 0.5230, # Top rail reveal line
        0.5700, 0.6200, 0.6720, 0.6750 # Top edge & end cap
    ]

def get_front_y(x, z):
    abs_x = abs(x)
    abs_z = abs(z)
    
    scale_y = 1.0
    if abs_z >= 0.672:
        z_t = (abs_z - 0.672) / 0.003
        scale_y = 1.0 - 0.15 * z_t
        
    y = 0.011 # Base depth (11mm)
    
    # Outer edge chamfer
    if abs_x >= 0.190:
        y = 0.0040
    elif abs_x >= 0.187:
        t = (abs_x - 0.187) / 0.003
        y = 0.0085 - 0.0045 * t
    elif abs_x >= 0.182:
        t = (abs_x - 0.182) / 0.005
        y = 0.011 - 0.0025 * t
    # Architectural bead profile
    elif abs_x == 0.158 or abs_x == 0.166:
        y = 0.0088 # Inner & outer quirks
    elif 0.158 < abs_x < 0.166:
        dx = abs_x - 0.162
        y = 0.0088 + math.sqrt(max(0.0, 0.0035**2 - dx**2))
    else:
        # Vertical V-grooves on inner panel
        if abs_z <= 0.517:
            if abs(abs_x - 0.060) <= 0.003:
                t = 1.0 - (abs(abs_x - 0.060) / 0.003)
                y = 0.011 - 0.0015 * t
            elif abs(abs_x - 0.120) <= 0.003:
                t = 1.0 - (abs(abs_x - 0.120) / 0.003)
                y = 0.011 - 0.0015 * t
                
        # Horizontal rail reveal joinery lines
        if abs_x < 0.154:
            if abs(abs_z - 0.520) <= 0.003:
                t = 1.0 - (abs(abs_z - 0.520) / 0.003)
                y = min(y, 0.011 - 0.0015 * t)
                
    return y * scale_y

def get_back_y(x, z):
    abs_x = abs(x)
    
    y = -0.011 # Base back depth (-11mm)
    
    # Outer edge back chamfer
    if abs_x >= 0.190:
        y = -0.0050
    elif abs_x >= 0.187:
        t = (abs_x - 0.187) / 0.003
        y = -0.0090 - 0.0040 * t
        
    # Standard 35mm hinge cup recesses on back face
    d_top = math.sqrt((x - (-0.140))**2 + (z - 0.450)**2)
    d_bot = math.sqrt((x - (-0.140))**2 + (z - (-0.450))**2)
    d = min(d_top, d_bot)
    
    if d <= 0.016:
        y = -0.011 + 0.0125 # Recessed cup bottom (+0.0015m)
    elif 0.016 < d <= 0.022:
        t = (d - 0.016) / 0.006
        y = (-0.011 + 0.0125) * (1.0 - t) + (-0.011) * t
        
    return y

def build_cabinet_door():
    clear_scene()
    
    x_coords = build_x_coords()
    z_coords = build_z_coords()
    
    num_x = len(x_coords)
    num_z = len(z_coords)
    
    bm = bmesh.new()
    
    # Generate vertex grid matrix: grid_verts[r][i][0=front, 1=back]
    grid_verts = []
    for r, z in enumerate(z_coords):
        row_verts = []
        for i, x in enumerate(x_coords):
            yf = get_front_y(x, z)
            yb = get_back_y(x, z)
            
            vf = bm.verts.new((x, yf, z))
            vb = bm.verts.new((x, yb, z))
            row_verts.append((vf, vb))
        grid_verts.append(row_verts)
        
    bm.verts.ensure_lookup_table()
    
    # 1. Front quad faces
    for r in range(num_z - 1):
        for i in range(num_x - 1):
            v0 = grid_verts[r][i][0]
            v1 = grid_verts[r][i + 1][0]
            v2 = grid_verts[r + 1][i + 1][0]
            v3 = grid_verts[r + 1][i][0]
            bm.faces.new([v0, v1, v2, v3])
            
    # 2. Right side quad faces (at max X)
    for r in range(num_z - 1):
        v0 = grid_verts[r][num_x - 1][0]
        v1 = grid_verts[r][num_x - 1][1]
        v2 = grid_verts[r + 1][num_x - 1][1]
        v3 = grid_verts[r + 1][num_x - 1][0]
        bm.faces.new([v0, v1, v2, v3])
        
    # 3. Back quad faces
    for r in range(num_z - 1):
        for i in range(num_x - 1):
            v0 = grid_verts[r][i + 1][1]
            v1 = grid_verts[r][i][1]
            v2 = grid_verts[r + 1][i][1]
            v3 = grid_verts[r + 1][i + 1][1]
            bm.faces.new([v0, v1, v2, v3])
            
    # 4. Left side quad faces (at min X)
    for r in range(num_z - 1):
        v0 = grid_verts[r][0][1]
        v1 = grid_verts[r][0][0]
        v2 = grid_verts[r + 1][0][0]
        v3 = grid_verts[r + 1][0][1]
        bm.faces.new([v0, v1, v2, v3])
        
    # 5. Bottom cap quad faces (at min Z)
    for i in range(num_x - 1):
        v0 = grid_verts[0][i][1]
        v1 = grid_verts[0][i + 1][1]
        v2 = grid_verts[0][i + 1][0]
        v3 = grid_verts[0][i][0]
        bm.faces.new([v0, v1, v2, v3])
        
    # 6. Top cap quad faces (at max Z)
    for i in range(num_x - 1):
        v0 = grid_verts[num_z - 1][i][0]
        v1 = grid_verts[num_z - 1][i + 1][0]
        v2 = grid_verts[num_z - 1][i + 1][1]
        v3 = grid_verts[num_z - 1][i][1]
        bm.faces.new([v0, v1, v2, v3])

    # Clean up normals
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    
    # Create Object
    mesh = bpy.data.meshes.new("CabinetDoorMesh")
    bm.to_mesh(mesh)
    bm.free()
    
    door_obj = bpy.data.objects.new("Cabinet_Door_Panel", mesh)
    bpy.context.collection.objects.link(door_obj)
    bpy.context.view_layer.objects.active = door_obj
    door_obj.select_set(True)
    
    # Enable smooth shading
    for poly in mesh.polygons:
        poly.use_smooth = True
        
    # Bevel Modifier for sharp edge highlights
    bevel_mod = door_obj.modifiers.new(name="Bevel", type='BEVEL')
    bevel_mod.width = 0.0006
    bevel_mod.segments = 2
    bevel_mod.limit_method = 'ANGLE'
    bevel_mod.angle_limit = math.radians(35.0)
    
    # Weighted Normal Modifier to preserve flat surfaces
    wn_mod = door_obj.modifiers.new(name="WeightedNormal", type='WEIGHTED_NORMAL')
    wn_mod.keep_sharp = True

build_cabinet_door()
