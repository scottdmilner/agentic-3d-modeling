import bpy
import bmesh
import math
from mathutils import Vector, Matrix

# Clear existing default scene
bpy.ops.object.select_all(action='SELECT')
bpy.ops.object.delete(confirm=False)

def create_monitor_base():
    bm = bmesh.new()
    
    w, d, h = 0.26, 0.19, 0.012
    cx, cy = 0.0, 0.015
    
    bmesh.ops.create_cube(bm, size=1.0)
    
    for v in bm.verts:
        v.co.x = v.co.x * w + cx
        v.co.y = v.co.y * d + cy
        v.co.z = (v.co.z + 0.5) * h
        
    vertical_edges = [
        e for e in bm.edges 
        if abs(e.verts[0].co.z - e.verts[1].co.z) > 0.008
    ]
    
    bmesh.ops.bevel(bm, geom=vertical_edges, offset=0.025, segments=4, profile=0.5)
    
    top_faces = [f for f in bm.faces if f.normal.z > 0.8]
    if top_faces:
        bmesh.ops.inset_region(bm, faces=top_faces, thickness=0.008, depth=0.002)
        
    bm.normal_update()
    mesh = bpy.data.meshes.new("MonitorBase_Mesh")
    bm.to_mesh(mesh)
    bm.free()
    
    obj = bpy.data.objects.new("MonitorBase", mesh)
    bpy.context.collection.objects.link(obj)
    
    bevel = obj.modifiers.new(name="Bevel", type='BEVEL')
    bevel.width = 0.0012
    bevel.segments = 2
    bevel.limit_method = 'ANGLE'
    bevel.angle_limit = math.radians(35)
    
    return obj

def create_pedestal_column():
    bm = bmesh.new()
    
    z_steps = 14
    layers = []
    
    for i in range(z_steps + 1):
        t = i / z_steps
        z = 0.010 + t * (0.250 - 0.010)
        y = 0.035 + t * (0.075 - 0.035)
        
        w = 0.022 * (1.0 - 0.12 * t)
        d = 0.016 * (1.0 - 0.12 * t)
        
        is_hole_layer = (0.28 <= t <= 0.58)
        w_inner = w * 0.45 if is_hole_layer else 0.0
        
        v_layer = {
            'out_fl': bm.verts.new((-w, y - d, z)),
            'out_fr': bm.verts.new((w, y - d, z)),
            'out_br': bm.verts.new((w, y + d, z)),
            'out_bl': bm.verts.new((-w, y + d, z)),
            'in_fl': bm.verts.new((-w_inner, y - d, z)),
            'in_fr': bm.verts.new((w_inner, y - d, z)),
            'in_br': bm.verts.new((w_inner, y + d, z)),
            'in_bl': bm.verts.new((-w_inner, y + d, z)),
        }
        layers.append((is_hole_layer, v_layer))
        
    for i in range(z_steps):
        h1, L1 = layers[i]
        h2, L2 = layers[i+1]
        
        if not h1 and not h2:
            bm.faces.new([L1['out_fl'], L1['out_fr'], L2['out_fr'], L2['out_fl']])
            bm.faces.new([L1['out_fr'], L1['out_br'], L2['out_br'], L2['out_fr']])
            bm.faces.new([L1['out_br'], L1['out_bl'], L2['out_bl'], L2['out_br']])
            bm.faces.new([L1['out_bl'], L1['out_fl'], L2['out_fl'], L2['out_bl']])
        elif h1 and h2:
            bm.faces.new([L1['out_fl'], L1['in_fl'], L2['in_fl'], L2['out_fl']])
            bm.faces.new([L1['in_fl'], L1['in_bl'], L2['in_bl'], L2['in_fl']])
            bm.faces.new([L1['in_bl'], L1['out_bl'], L2['out_bl'], L2['in_bl']])
            bm.faces.new([L1['out_bl'], L1['out_fl'], L2['out_fl'], L2['out_bl']])
            
            bm.faces.new([L1['in_fr'], L1['out_fr'], L2['out_fr'], L2['in_fr']])
            bm.faces.new([L1['out_fr'], L1['out_br'], L2['out_br'], L2['out_fr']])
            bm.faces.new([L1['out_br'], L1['in_br'], L2['in_br'], L2['out_br']])
            bm.faces.new([L1['in_br'], L1['in_fr'], L2['in_fr'], L2['in_br']])
        elif not h1 and h2:
            bm.faces.new([L1['out_fl'], L1['out_fr'], L2['out_fr'], L2['out_fl']])
            bm.faces.new([L1['out_fr'], L1['out_br'], L2['out_br'], L2['out_fr']])
            bm.faces.new([L1['out_br'], L1['out_bl'], L2['out_bl'], L2['out_br']])
            bm.faces.new([L1['out_bl'], L1['out_fl'], L2['out_fl'], L2['out_bl']])
            bm.faces.new([L2['in_fl'], L2['in_fr'], L2['in_br'], L2['in_bl']])
        elif h1 and not h2:
            bm.faces.new([L1['out_fl'], L1['out_fr'], L2['out_fr'], L2['out_fl']])
            bm.faces.new([L1['out_fr'], L1['out_br'], L2['out_br'], L2['out_fr']])
            bm.faces.new([L1['out_br'], L1['out_bl'], L2['out_bl'], L2['out_br']])
            bm.faces.new([L1['out_bl'], L1['out_fl'], L2['out_fl'], L2['out_bl']])
            bm.faces.new([L1['in_fl'], L1['in_bl'], L1['in_br'], L1['in_fr']])
            
    L_bot = layers[0][1]
    L_top = layers[-1][1]
    bm.faces.new([L_bot['out_fl'], L_bot['out_bl'], L_bot['out_br'], L_bot['out_fr']])
    bm.faces.new([L_top['out_fl'], L_top['out_fr'], L_top['out_br'], L_top['out_bl']])
    
    bm.normal_update()
    
    mesh = bpy.data.meshes.new("PedestalColumn_Mesh")
    bm.to_mesh(mesh)
    bm.free()
    
    obj = bpy.data.objects.new("PedestalColumn", mesh)
    bpy.context.collection.objects.link(obj)
    
    bevel = obj.modifiers.new(name="Bevel", type='BEVEL')
    bevel.width = 0.0012
    bevel.segments = 2
    bevel.limit_method = 'ANGLE'
    bevel.angle_limit = math.radians(35)
    
    return obj

def create_hinge_joint():
    bm = bmesh.new()
    cx, cy, cz = 0.0, 0.065, 0.250
    
    bmesh.ops.create_cone(
        bm,
        cap_ends=True,
        cap_tris=False,
        segments=16,
        radius1=0.014,
        radius2=0.014,
        depth=0.036,
        matrix=Matrix.Translation((cx, cy, cz)) @ Matrix.Rotation(math.pi/2, 4, 'Y')
    )
    
    bmesh.ops.create_cube(
        bm,
        size=1.0,
        matrix=Matrix.Translation((cx, cy - 0.018, cz)) @ Matrix.Scale(0.045, 4, (1,0,0)) @ Matrix.Scale(0.012, 4, (0,1,0)) @ Matrix.Scale(0.045, 4, (0,0,1))
    )
    
    bm.normal_update()
    mesh = bpy.data.meshes.new("HingeJoint_Mesh")
    bm.to_mesh(mesh)
    bm.free()
    
    obj = bpy.data.objects.new("HingeJoint", mesh)
    bpy.context.collection.objects.link(obj)
    
    bevel = obj.modifiers.new(name="Bevel", type='BEVEL')
    bevel.width = 0.0008
    bevel.segments = 2
    
    return obj

def create_monitor_panel():
    bm = bmesh.new()
    
    x_coords = [-0.270, -0.258, -0.200, -0.050, 0.0, 0.050, 0.200, 0.258, 0.270]
    z_coords = [0.120, 0.138, 0.200, 0.280, 0.360, 0.422, 0.440]
    
    front_grid = {}
    for xi, x in enumerate(x_coords):
        for zi, z in enumerate(z_coords):
            front_grid[(xi, zi)] = bm.verts.new((x, 0.015, z))
            
    back_grid = {}
    for xi, x in enumerate(x_coords):
        for zi, z in enumerate(z_coords):
            y_val = 0.042
            if xi in (0, 8) or zi in (0, 6):
                y_val = 0.022
            elif xi in (1, 7) or zi in (1, 5):
                y_val = 0.034
            back_grid[(xi, zi)] = bm.verts.new((x, y_val, z))

    bm.verts.ensure_lookup_table()
    
    nx = len(x_coords) - 1
    nz = len(z_coords) - 1
    
    front_faces_dict = {}
    for xi in range(nx):
        for zi in range(nz):
            v1 = front_grid[(xi, zi)]
            v2 = front_grid[(xi + 1, zi)]
            v3 = front_grid[(xi + 1, zi + 1)]
            v4 = front_grid[(xi, zi + 1)]
            front_faces_dict[(xi, zi)] = bm.faces.new([v1, v2, v3, v4])

    back_faces_dict = {}
    for xi in range(nx):
        for zi in range(nz):
            v1 = back_grid[(xi, zi)]
            v2 = back_grid[(xi + 1, zi)]
            v3 = back_grid[(xi + 1, zi + 1)]
            v4 = back_grid[(xi, zi + 1)]
            back_faces_dict[(xi, zi)] = bm.faces.new([v1, v4, v3, v2])

    for xi in range(nx):
        bm.faces.new([front_grid[(xi, 0)], front_grid[(xi + 1, 0)], back_grid[(xi + 1, 0)], back_grid[(xi, 0)]])
        bm.faces.new([front_grid[(xi, nz)], back_grid[(xi, nz)], back_grid[(xi + 1, nz)], front_grid[(xi + 1, nz)]])

    for zi in range(nz):
        bm.faces.new([front_grid[(0, zi)], back_grid[(0, zi)], back_grid[(0, zi + 1)], front_grid[(0, zi + 1)]])
        bm.faces.new([front_grid[(nx, zi)], front_grid[(nx, zi + 1)], back_grid[(nx, zi + 1)], back_grid[(nx, zi)]])

    bm.verts.ensure_lookup_table()
    bm.faces.ensure_lookup_table()

    screen_faces = []
    for xi in range(1, nx):
        for zi in range(1, nz):
            screen_faces.append(front_faces_dict[(xi, zi)])

    screen_extrude = bmesh.ops.extrude_face_region(bm, faces=screen_faces)
    for v in [g for g in screen_extrude['geom'] if isinstance(g, bmesh.types.BMVert)]:
        v.co.y += 0.003

    vesa_faces = [back_faces_dict[(3, 2)], back_faces_dict[(4, 2)], 
                  back_faces_dict[(3, 3)], back_faces_dict[(4, 3)]]
    vesa_ext = bmesh.ops.extrude_face_region(bm, faces=vesa_faces)
    for v in [g for g in vesa_ext['geom'] if isinstance(g, bmesh.types.BMVert)]:
        v.co.y -= 0.006

    port_faces = [back_faces_dict[(2, 1)]]
    port_ext = bmesh.ops.extrude_face_region(bm, faces=port_faces)
    for v in [g for g in port_ext['geom'] if isinstance(g, bmesh.types.BMVert)]:
        v.co.y -= 0.012

    vent_faces = [back_faces_dict[(2, 4)], back_faces_dict[(3, 4)], 
                  back_faces_dict[(4, 4)], back_faces_dict[(5, 4)]]
    vent_inset = bmesh.ops.inset_region(bm, faces=vent_faces, thickness=0.003)
    vent_ext = bmesh.ops.extrude_face_region(bm, faces=[f for f in vent_inset['faces'] if f in bm.faces])
    for v in [g for g in vent_ext['geom'] if isinstance(g, bmesh.types.BMVert)]:
        v.co.y -= 0.004

    chin_face = front_faces_dict[(4, 0)]
    logo_inset = bmesh.ops.inset_region(bm, faces=[chin_face], thickness=0.004)
    logo_ext = bmesh.ops.extrude_face_region(bm, faces=[f for f in logo_inset['faces'] if f in bm.faces])
    for v in [g for g in logo_ext['geom'] if isinstance(g, bmesh.types.BMVert)]:
        v.co.y -= 0.001

    bmesh.ops.create_cone(
        bm,
        cap_ends=True,
        cap_tris=False,
        segments=12,
        radius1=0.005,
        radius2=0.004,
        depth=0.008,
        matrix=Matrix.Translation((0.21, 0.028, 0.150)) @ Matrix.Rotation(math.pi/2, 4, 'X')
    )

    bm.normal_update()
    mesh = bpy.data.meshes.new("MonitorPanel_Mesh")
    bm.to_mesh(mesh)
    bm.free()

    obj = bpy.data.objects.new("MonitorPanel", mesh)
    bpy.context.collection.objects.link(obj)

    bevel = obj.modifiers.new(name="Bevel", type='BEVEL')
    bevel.width = 0.001
    bevel.segments = 2
    bevel.limit_method = 'ANGLE'
    bevel.angle_limit = math.radians(35)

    return obj

# Construct all components
base_obj = create_monitor_base()
column_obj = create_pedestal_column()
hinge_obj = create_hinge_joint()
panel_obj = create_monitor_panel()

# Combine into a single complete monitor assembly
bpy.ops.object.select_all(action='DESELECT')
for obj in [base_obj, column_obj, hinge_obj, panel_obj]:
    obj.select_set(True)

bpy.context.view_layer.objects.active = panel_obj
bpy.ops.object.join()

final_monitor = bpy.context.active_object
final_monitor.name = "Computer_Monitor"

# Apply smooth shading
for poly in final_monitor.data.polygons:
    poly.use_smooth = True

# Rotate object slightly to showcase three-quarter perspective
final_monitor.rotation_euler = (0.0, 0.0, math.radians(-25.0))
final_monitor.location = (0.0, 0.0, 0.0)