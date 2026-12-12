import bpy
import bmesh
import math
from mathutils import Vector, Matrix, Euler

# ---------------------------------------------------------
# Scene Cleanup
# ---------------------------------------------------------
if bpy.context.object and bpy.context.object.mode != 'OBJECT':
    bpy.ops.object.mode_set(mode='OBJECT')

bpy.ops.object.select_all(action='SELECT')
bpy.ops.object.delete(use_global=False)

# ---------------------------------------------------------
# Helper Functions
# ---------------------------------------------------------
def create_deck_plate():
    """Flat rectangular base plate (escutcheon) with rounded corners and bevels."""
    bm = bmesh.new()
    w, d, h = 0.24, 0.064, 0.007
    
    bmesh.ops.create_cube(bm, size=1.0)
    scale_mat = Matrix.Scale(w, 4, (1, 0, 0)) @ Matrix.Scale(d, 4, (0, 1, 0)) @ Matrix.Scale(h, 4, (0, 0, 1))
    bm.transform(scale_mat)
    bm.transform(Matrix.Translation((0, 0, 0.002 + h / 2)))
    
    # Bevel vertical corner edges
    vert_edges = [e for e in bm.edges if abs(e.verts[0].co.z - e.verts[1].co.z) > 0.001]
    bmesh.ops.bevel(bm, geom=vert_edges, offset=0.018, segments=6, profile=0.5)
    
    # Bevel top perimeter edge
    top_z = 0.002 + h
    top_edges = [e for e in bm.edges if abs(e.verts[0].co.z - top_z) < 0.0001 and abs(e.verts[1].co.z - top_z) < 0.0001]
    bmesh.ops.bevel(bm, geom=top_edges, offset=0.0012, segments=3, profile=0.5)
    
    mesh = bpy.data.meshes.new("DeckPlateMesh")
    bm.to_mesh(mesh)
    bm.free()
    
    obj = bpy.data.objects.new("DeckPlate", mesh)
    return obj

def create_gasket():
    """Thin rubber base gasket under the mounting plate."""
    bm = bmesh.new()
    w, d, h = 0.244, 0.068, 0.002
    
    bmesh.ops.create_cube(bm, size=1.0)
    scale_mat = Matrix.Scale(w, 4, (1, 0, 0)) @ Matrix.Scale(d, 4, (0, 1, 0)) @ Matrix.Scale(h, 4, (0, 0, 1))
    bm.transform(scale_mat)
    bm.transform(Matrix.Translation((0, 0, h / 2)))
    
    vert_edges = [e for e in bm.edges if abs(e.verts[0].co.z - e.verts[1].co.z) > 0.0005]
    bmesh.ops.bevel(bm, geom=vert_edges, offset=0.020, segments=6, profile=0.5)
    
    mesh = bpy.data.meshes.new("GasketMesh")
    bm.to_mesh(mesh)
    bm.free()
    
    obj = bpy.data.objects.new("Gasket", mesh)
    return obj

def create_main_body():
    """Central cylindrical base housing and swivel column."""
    bm = bmesh.new()
    
    # Base Flange
    bmesh.ops.create_cone(bm, cap_ends=True, cap_trig=False, radius1=0.027, radius2=0.024, depth=0.008, segments=32)
    bm.transform(Matrix.Translation((0, 0, 0.009 + 0.004)))
    
    # Main Lower Pillar
    pillar_bm = bmesh.new()
    bmesh.ops.create_cone(pillar_bm, cap_ends=True, cap_trig=False, radius1=0.022, radius2=0.021, depth=0.10, segments=32)
    pillar_bm.transform(Matrix.Translation((0, 0, 0.017 + 0.05)))
    bm.from_mesh(pillar_bm.to_mesh(bpy.data.meshes.new("tmp")))
    pillar_bm.free()
    
    # Accent Ring Groove
    ring_bm = bmesh.new()
    bmesh.ops.create_cone(ring_bm, cap_ends=True, cap_trig=False, radius1=0.0228, radius2=0.0228, depth=0.004, segments=32)
    ring_bm.transform(Matrix.Translation((0, 0, 0.065)))
    bm.from_mesh(ring_bm.to_mesh(bpy.data.meshes.new("tmp")))
    ring_bm.free()

    # Upper Transition Neck
    neck_bm = bmesh.new()
    bmesh.ops.create_cone(neck_bm, cap_ends=True, cap_trig=False, radius1=0.0215, radius2=0.0195, depth=0.015, segments=32)
    neck_bm.transform(Matrix.Translation((0, 0, 0.117 + 0.0075)))
    bm.from_mesh(neck_bm.to_mesh(bpy.data.meshes.new("tmp")))
    neck_bm.free()

    # Swivel Collar
    collar_bm = bmesh.new()
    bmesh.ops.create_cone(collar_bm, cap_ends=True, cap_trig=False, radius1=0.020, radius2=0.0185, depth=0.010, segments=32)
    collar_bm.transform(Matrix.Translation((0, 0, 0.132 + 0.005)))
    bm.from_mesh(collar_bm.to_mesh(bpy.data.meshes.new("tmp")))
    collar_bm.free()

    mesh = bpy.data.meshes.new("MainBodyMesh")
    bm.to_mesh(mesh)
    bm.free()
    
    obj = bpy.data.objects.new("MainBody", mesh)
    return obj

def create_handle_assembly():
    """Side-mounted single lever control handle and valve cartridge hub."""
    bm = bmesh.new()
    
    center_pos = Vector((0.010, -0.010, 0.065))
    rot_matrix = Euler((math.radians(15), 0, math.radians(-35)), 'XYZ').to_matrix().to_4x4()
    cyl_rot = Euler((0, math.radians(90), 0), 'XYZ').to_matrix().to_4x4()

    # Valve Housing Boss
    boss_mat = Matrix.Translation(center_pos) @ rot_matrix @ Matrix.Translation((0.010, 0, 0)) @ cyl_rot
    boss_bm = bmesh.new()
    bmesh.ops.create_cone(boss_bm, cap_ends=True, cap_trig=False, radius1=0.0135, radius2=0.013, depth=0.020, segments=24)
    boss_bm.transform(boss_mat)
    bm.from_mesh(boss_bm.to_mesh(bpy.data.meshes.new("tmp")))
    boss_bm.free()

    # Spherical Dome Cap
    dome_mat = Matrix.Translation(center_pos) @ rot_matrix @ Matrix.Translation((0.021, 0, 0)) @ cyl_rot
    dome_bm = bmesh.new()
    bmesh.ops.create_cone(dome_bm, cap_ends=True, cap_trig=False, radius1=0.013, radius2=0.010, depth=0.010, segments=24)
    dome_bm.transform(dome_mat)
    bm.from_mesh(dome_bm.to_mesh(bpy.data.meshes.new("tmp")))
    dome_bm.free()

    # Handle Stem Pin
    stem_mat = Matrix.Translation(center_pos) @ rot_matrix @ Matrix.Translation((0.028, 0, 0)) @ cyl_rot
    stem_bm = bmesh.new()
    bmesh.ops.create_cone(stem_bm, cap_ends=True, cap_trig=False, radius1=0.0055, radius2=0.0045, depth=0.010, segments=16)
    stem_bm.transform(stem_mat)
    bm.from_mesh(stem_bm.to_mesh(bpy.data.meshes.new("tmp")))
    stem_bm.free()

    # Flat Lever Arm
    lever_bm = bmesh.new()
    bmesh.ops.create_cube(lever_bm, size=1.0)
    lever_bm.transform(Matrix.Scale(0.095, 4, (1, 0, 0)) @ Matrix.Scale(0.013, 4, (0, 1, 0)) @ Matrix.Scale(0.006, 4, (0, 0, 1)))
    bmesh.ops.bevel(lever_bm, geom=lever_bm.edges, offset=0.002, segments=3, profile=0.5)
    
    lever_rot = rot_matrix @ Euler((0, math.radians(-22), 0), 'XYZ').to_matrix().to_4x4()
    lever_mat = Matrix.Translation(center_pos) @ lever_rot @ Matrix.Translation((0.068, 0, 0.006))
    lever_bm.transform(lever_mat)
    bm.from_mesh(lever_bm.to_mesh(bpy.data.meshes.new("tmp")))
    lever_bm.free()

    # Temperature Indicator Dot
    dot_mat = Matrix.Translation(center_pos) @ rot_matrix @ Matrix.Translation((0.017, 0, 0.013))
    dot_bm = bmesh.new()
    bmesh.ops.create_cone(dot_bm, cap_ends=True, cap_trig=False, radius1=0.002, radius2=0.002, depth=0.003, segments=12)
    dot_bm.transform(dot_mat)
    bm.from_mesh(dot_bm.to_mesh(bpy.data.meshes.new("tmp")))
    dot_bm.free()

    mesh = bpy.data.meshes.new("HandleAssemblyMesh")
    bm.to_mesh(mesh)
    bm.free()
    
    obj = bpy.data.objects.new("HandleAssembly", mesh)
    return obj

def create_gooseneck_spout():
    """Curved cylindrical gooseneck tube using Bezier curve conversion."""
    curve_data = bpy.data.curves.new(name="GooseneckCurve", type='CURVE')
    curve_data.dimensions = '3D'
    curve_data.bevel_depth = 0.0105
    curve_data.bevel_resolution = 12

    spline = curve_data.splines.new('BEZIER')
    spline.bezier_points.add(2)

    # Base connection
    p0 = spline.bezier_points[0]
    p0.co = Vector((0.0, 0.0, 0.137))
    p0.handle_left = Vector((0.0, 0.0, 0.10))
    p0.handle_right = Vector((0.0, 0.0, 0.27))

    # Top apex arc
    p1 = spline.bezier_points[1]
    p1.co = Vector((0.0, 0.075, 0.375))
    p1.handle_left = Vector((0.0, 0.015, 0.375))
    p1.handle_right = Vector((0.0, 0.135, 0.375))

    # Downward outflow tip
    p2 = spline.bezier_points[2]
    p2.co = Vector((0.0, 0.185, 0.240))
    p2.handle_left = Vector((0.0, 0.185, 0.295))
    p2.handle_right = Vector((0.0, 0.185, 0.200))

    curve_obj = bpy.data.objects.new("GooseneckSpoutCurve", curve_data)
    bpy.context.collection.objects.link(curve_obj)

    bpy.context.view_layer.objects.active = curve_obj
    curve_obj.select_set(True)
    bpy.ops.object.convert(target='MESH')

    spout_obj = bpy.context.active_object
    spout_obj.name = "GooseneckSpout"
    return spout_obj

def create_aerator_head():
    """Aerator / pull-down spray nozzle tip attached at the spout end."""
    bm = bmesh.new()
    head_top = Vector((0, 0.185, 0.237))
    tilt_mat = Euler((math.radians(4), 0, 0), 'XYZ').to_matrix().to_4x4()

    # Transition Collar Ring
    c_bm = bmesh.new()
    bmesh.ops.create_cone(c_bm, cap_ends=True, cap_trig=False, radius1=0.0118, radius2=0.0125, depth=0.008, segments=32)
    c_bm.transform(Matrix.Translation((0, 0, -0.004)))
    bm.from_mesh(c_bm.to_mesh(bpy.data.meshes.new("tmp")))
    c_bm.free()

    # Flared Spray Head Housing
    h_bm = bmesh.new()
    bmesh.ops.create_cone(h_bm, cap_ends=True, cap_trig=False, radius1=0.0125, radius2=0.0152, depth=0.034, segments=32)
    h_bm.transform(Matrix.Translation((0, 0, -0.008 - 0.017)))
    bm.from_mesh(h_bm.to_mesh(bpy.data.meshes.new("tmp")))
    h_bm.free()

    # Body Grip Ring Accent
    r_bm = bmesh.new()
    bmesh.ops.create_cone(r_bm, cap_ends=True, cap_trig=False, radius1=0.0140, radius2=0.0140, depth=0.004, segments=32)
    r_bm.transform(Matrix.Translation((0, 0, -0.020)))
    bm.from_mesh(r_bm.to_mesh(bpy.data.meshes.new("tmp")))
    r_bm.free()

    # Bottom Aerator Rim
    f_bm = bmesh.new()
    bmesh.ops.create_cone(f_bm, cap_ends=True, cap_trig=False, radius1=0.0155, radius2=0.0142, depth=0.005, segments=32)
    f_bm.transform(Matrix.Translation((0, 0, -0.042)))
    bm.from_mesh(f_bm.to_mesh(bpy.data.meshes.new("tmp")))
    f_bm.free()

    # Recessed Aerator Nozzle Plate
    ins_bm = bmesh.new()
    bmesh.ops.create_cone(ins_bm, cap_ends=True, cap_trig=False, radius1=0.0132, radius2=0.0132, depth=0.003, segments=32)
    ins_bm.transform(Matrix.Translation((0, 0, -0.0435)))
    bm.from_mesh(ins_bm.to_mesh(bpy.data.meshes.new("tmp")))
    ins_bm.free()

    # Nozzle Micro-holes Array
    num_nozzles = 12
    for i in range(num_nozzles):
        angle = (2 * math.pi / num_nozzles) * i
        nx = 0.0098 * math.cos(angle)
        ny = 0.0098 * math.sin(angle)
        
        n_bm = bmesh.new()
        bmesh.ops.create_cone(n_bm, cap_ends=True, cap_trig=False, radius1=0.001, radius2=0.0007, depth=0.002, segments=8)
        n_bm.transform(Matrix.Translation((nx, ny, -0.045)))
        bm.from_mesh(n_bm.to_mesh(bpy.data.meshes.new("tmp")))
        n_bm.free()

    # Dual-spray Mode Toggle Button on Back of Spray Head
    btn_bm = bmesh.new()
    bmesh.ops.create_cube(btn_bm, size=1.0)
    btn_bm.transform(Matrix.Scale(0.008, 4, (1, 0, 0)) @ Matrix.Scale(0.005, 4, (0, 1, 0)) @ Matrix.Scale(0.018, 4, (0, 0, 1)))
    btn_bm.transform(Matrix.Translation((0, -0.0148, -0.024)))
    bmesh.ops.bevel(btn_bm, geom=btn_bm.edges, offset=0.001, segments=2, profile=0.5)
    bm.from_mesh(btn_bm.to_mesh(bpy.data.meshes.new("tmp")))
    btn_bm.free()

    # Apply tilt and final placement
    bm.transform(Matrix.Translation(head_top) @ tilt_mat)

    mesh = bpy.data.meshes.new("AeratorHeadMesh")
    bm.to_mesh(mesh)
    bm.free()
    
    obj = bpy.data.objects.new("AeratorHead", mesh)
    return obj

# ---------------------------------------------------------
# Assemble Faucet Components
# ---------------------------------------------------------
deck_plate = create_deck_plate()
gasket = create_gasket()
main_body = create_main_body()
handle_asm = create_handle_assembly()
spout_obj = create_gooseneck_spout()
aerator_obj = create_aerator_head()

component_objects = [deck_plate, gasket, main_body, handle_asm, spout_obj, aerator_obj]

for obj in component_objects:
    if obj.name not in bpy.context.collection.objects:
        bpy.context.collection.objects.link(obj)

# Select all components and join into a single final mesh object
bpy.ops.object.select_all(action='DESELECT')
for obj in component_objects:
    obj.select_set(True)

bpy.context.view_layer.objects.active = component_objects[0]
bpy.ops.object.join()

faucet_object = bpy.context.active_object
faucet_object.name = "Kitchen_Faucet"

# Smooth shading setup
bpy.ops.object.shade_smooth()

# ---------------------------------------------------------
# Camera & Lighting Setup (Elevated Three-Quarter View)
# ---------------------------------------------------------
cam_data = bpy.data.cameras.new("ThreeQuarterCamera")
cam_obj = bpy.data.objects.new("ThreeQuarterCamera", cam_data)
bpy.context.collection.objects.link(cam_obj)

cam_location = Vector((0.36, -0.42, 0.32))
target_location = Vector((0.0, 0.08, 0.18))
direction = target_location - cam_location
rot_quat = direction.to_track_quat('-Z', 'Y')

cam_obj.location = cam_location
cam_obj.rotation_euler = rot_quat.to_euler()
cam_data.lens = 60

bpy.context.scene.camera = cam_obj

# Key Light
key_light_data = bpy.data.lights.new(name="KeyLight", type='AREA')
key_light_data.energy = 300
key_light_data.size = 0.6
