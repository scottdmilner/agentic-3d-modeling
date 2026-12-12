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
    # Symmetric X coordinates defining the cross-section of the cabinet door:
    # Inner panel, vertical V-groove accents, stile face, architectural bead/quirk, and outer chamfer.
    pos_x = [
        0.0000, 0.0150, 0.0300, 0.0450, 0.0600, 0.0750, 0.0900,
        0.0980, 0.1010, 0.1030, 0.1050, 0.1080, # Vertical V-groove detail
        0.1200, 0.1350, 0.1480,               # Stile face
        0.1520, 0.1540, 0.1570, 0.1600, 0.1630, 0.1660, 0.1680, # Bead profile & quirks
        0.1740, 0.1800,                       # Stile outer margin
        0.1840, 0.1870, 0.1890, 0.1900        # Outer edge chamfer
    ]
    neg_x = [-x for x in reversed(pos_x[1:])]
    return neg_x + pos_x

def build_z_coords():
    # Z coordinates defining the height profile:
    # Bottom chamfer, bottom rail reveal line, main body, top rail reveal line, and top chamfer.
    return [
        -0.6750, -0.6738, -0.6710, -0.6660, # Bottom end chamfer
        -0.6200, -0.5600,
        -0.5230, -0.5210, -0.5190,          # Bottom rail reveal line
        -0.4600, -0.3500, -0.2400, -0.1200, 0.0000,
        0.1200, 0.2400, 0.3500, 0.4600,
        0.5190, 0.5210, 0.5230,             # Top rail reveal line
        0.5600, 0.6200,
        0.6660, 0.6710, 0.6738, 0.6750      # Top end chamfer
    ]

def get_front_y(x, z):
    abs_x = abs(x)
    abs_z = abs(z)
    
    y = 0.0110 # Base front surface depth (11mm from center plane)
    
    # Outer edge chamfer
    if abs_x >= 0.1840:
        t = (abs_x - 0.1840) / 0.0060
        y = 0.0110 - 0.0090 * t
    # Bead profile and quirk detailing along stiles
    elif 0.1520 <= abs_x <= 0.1680:
        if 0.1520 <= abs_x < 0.1570:
            # Outer quirk step
            t = (abs_x - 0.1520) / 0.0050
            y = 0.0110 - 0.0030 * math.sin(t * math.pi)
        elif 0.1570 <= abs_x <= 0.1630:
            # Raised rounded bead crest
            dx = abs_x - 0.1600
            y = 0.0100 + math.sqrt(max(0.0, 0.0025**2 - dx**2))
        else:
            # Inner quirk step
            t = (abs_x - 0.1630) / 0.0050
            y = 0.0110 - 0.0030 * math.sin(t * math.pi)
    # Vertical V-groove detail on inner panel
    elif 0.0980 <= abs_x <= 0.1080:
        t = 1.0 - (abs(abs_x - 0.1030) / 0.0050)
        y = 0.0110 - 0.0030 * max(0.0, t)
        
    # Horizontal rail reveal joinery lines
    if abs_x < 0.1520:
        if abs(abs_z - 0.5210) <= 0.0020:
            t = 1.0 - (abs(abs_z - 0.5210) / 0.0020)
            y = min(y, 0.0110 - 0.0018 * t)
            
    # Top and bottom end cap chamfers
    if abs_z >= 0.6660:
        tz = (abs_z - 0.6660) / 0.0090
        y = max(0.0020, y * (1.0 - 0.818 * tz))
        
    return y

def get_back_y(x, z):
    abs_x = abs(x)
    abs_z = abs(z)
    
    y = -0.0110 # Base back surface depth (-11mm)
    
    # Outer edge back chamfer
    if abs_x >= 0.1840:
        t = (abs_x - 0.1840) / 0.0060
        y = -0.0110 + 0.0090 * t
        
    # Top and bottom end cap chamfers
    if abs_z >= 0.6660:
        tz = (abs_z - 0.6660) / 0.0090
        y = min(-0.0020, y * (1.0 - 0.818 * tz))
        
    return y

def build_cabinet_door():
    clear_scene()
    
    x_coords = build_x_coords()
    z_coords = build_z_coords()
    
    num_x = len(x_coords)
    num_z = len(z_coords)
    
    bm = bmesh.new()
    
    # Generate structured 3D grid matrix: grid_verts[r][i][0=front, 1=back]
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
    
    # 1. Front quad faces (uniform quad grid)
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
        v1 = grid_verts[r + 1][num_x - 1][0]
        v2 = grid_verts[r + 1][num_x - 1][1]
        v3 = grid_verts[r][num_x - 1][1]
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
        v0 = grid_verts[r][0][0]
        v1 = grid_verts[r][0][1]
        v2 = grid_verts[r + 1][0][1]
        v3 = grid_verts[r + 1][0][0]
        bm.faces.new([v0, v1, v2, v3])
        
    # 5. Bottom side quad faces (at min Z)
    for i in range(num_x - 1):
        v0 = grid_verts[0][i][0]
        v1 = grid_verts[0][i][1]
        v2 = grid_verts[0][i + 1][1]
        v3 = grid_verts[0][i + 1][0]
        bm.faces.new([v0, v1, v2, v3])
        
    # 6. Top side quad faces (at max Z)
    for i in range(num_x - 1):
        v0 = grid_verts[num_z - 1][i][0]
        v1 = grid_verts[num_z - 1][i + 1][0]
        v2 = grid_verts[num_z - 1][i + 1][1]
        v3 = grid_verts[num_z - 1][i][1]
        bm.faces.new([v0, v1, v2, v3])

    # Ensure outward face normals across the entire closed quad mesh
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    
    # Create Object
    mesh = bpy.data.meshes.new("CabinetDoorMesh")
    bm.to_mesh(mesh)
    bm.free()
    
    door_obj = bpy.data.objects.new("Cabinet_Door_Panel", mesh)
    bpy.context.collection.objects.link(door_obj)
    bpy.context.view_layer.objects.active = door_obj
    door_obj.select_set(True)
    
    # Apply smooth shading across all polygons
    for poly in mesh.polygons:
        poly.use_smooth = True

build_cabinet_door()