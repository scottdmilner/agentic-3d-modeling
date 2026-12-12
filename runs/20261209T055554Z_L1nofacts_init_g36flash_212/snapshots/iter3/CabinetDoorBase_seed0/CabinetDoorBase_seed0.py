import bpy
import bmesh
import math
from mathutils import Vector, Matrix

def clear_scene():
    if bpy.context.object and bpy.context.object.mode != 'OBJECT':
        bpy.ops.object.mode_set(mode='OBJECT')
    bpy.ops.object.select_all(action='SELECT')
    bpy.ops.object.delete(use_global=False)
    for block in bpy.data.meshes:
        bpy.data.meshes.remove(block)
    for block in bpy.data.materials:
        bpy.data.materials.remove(block)

def generate_profile_2d():
    # Builds right-half cross-section (X >= 0) and mirrors for left-half
    # Door dimensions: Width = 0.38m (X from -0.19 to +0.19), Depth = 0.022m (Y from -0.011 to +0.011)
    right_pts = []
    
    # 1. Front center face
    right_pts.append((0.0, 0.011))
    
    # 2. Vertical plank V-grooves across slab face (distinct 2.2mm deep grooves)
    right_pts.append((0.043, 0.011))
    right_pts.append((0.045, 0.0088))
    right_pts.append((0.047, 0.011))
    
    right_pts.append((0.088, 0.011))
    right_pts.append((0.090, 0.0088))
    right_pts.append((0.092, 0.011))
    
    # 3. Inner panel face boundary
    right_pts.append((0.138, 0.011))
    
    # 4. Vertical Edge Detailing: Deep inner quirk (4.0mm recessed groove)
    right_pts.append((0.140, 0.0070))
    right_pts.append((0.144, 0.0070))
    right_pts.append((0.146, 0.0110))
    
    # 5. Vertical Edge Detailing: Architectural raised half-round bead (3.0mm radius)
    bead_cx = 0.152
    bead_cy = 0.0110
    bead_r = 0.0030
    steps = 8
    for i in range(steps + 1):
        angle = math.pi - (i / float(steps)) * math.pi
        px = bead_cx + bead_r * math.cos(angle)
        py = bead_cy + bead_r * math.sin(angle)
        right_pts.append((px, py))
        
    # 6. Vertical Edge Detailing: Outer quirk step down & transition
    right_pts.append((0.158, 0.0080))
    right_pts.append((0.162, 0.0080))
    right_pts.append((0.164, 0.0110))
    
    # 7. Outer stile margin face
    right_pts.append((0.183, 0.0110))
    
    # 8. Front corner outer chamfer
    right_pts.append((0.187, 0.0075))
    right_pts.append((0.190, 0.0035))
    
    # 9. Outer side face
    right_pts.append((0.190, -0.0050))
    
    # 10. Back corner chamfer
    right_pts.append((0.186, -0.0110))
    
    # 11. Back face center
    right_pts.append((0.0, -0.0110))
    
    # Mirror points to complete closed polygon loop around perimeter
    full_profile = list(right_pts)
    for x, y in reversed(right_pts[1:-1]):
        full_profile.append((-x, y))
        
    return full_profile

def build_cabinet_door():
    clear_scene()
    
    profile_2d = generate_profile_2d()
    num_pts = len(profile_2d)
    
    # Z-slices along door height (1.35m tall, Z from -0.675 to +0.675)
    # Includes subtle top and bottom rail joinery reveal cuts
    z_layers = [
        (-0.675, 0.985),  # Bottom chamfered cap layer
        (-0.672, 1.000),  # Bottom edge main profile
        (-0.552, 1.000),  # Below bottom rail reveal
        (-0.550, 0.995),  # Bottom rail joinery reveal line
        (-0.548, 1.000),  # Above bottom rail reveal
        ( 0.548, 1.000),  # Below top rail reveal
        ( 0.550, 0.995),  # Top rail joinery reveal line
        ( 0.552, 1.000),  # Above top rail reveal
        ( 0.672, 1.000),  # Top edge main profile
        ( 0.675, 0.985),  # Top chamfered cap layer
    ]
    
    bm = bmesh.new()
    
    ring_verts = []
    for z, scale in z_layers:
        layer_verts = []
        for x, y in profile_2d:
            vx = x * scale
            vy = y * scale if y > 0 else y
            v = bm.verts.new((vx, vy, z))
            layer_verts.append(v)
        ring_verts.append(layer_verts)
        
    bm.verts.ensure_lookup_table()
    
    # Loft quad faces between adjacent rings
    num_rings = len(z_layers)
    for r in range(num_rings - 1):
        r1 = ring_verts[r]
        r2 = ring_verts[r + 1]
        for i in range(num_pts):
            ni = (i + 1) % num_pts
            bm.faces.new([r1[i], r1[ni], r2[ni], r2[i]])
            
    # Cap bottom face
    bottom_verts = list(reversed(ring_verts[0]))
    bm.faces.new(bottom_verts)
    
    # Cap top face
    top_verts = list(ring_verts[-1])
    bm.faces.new(top_verts)
    
    # Recalculate face normals
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    
    # Create mesh object
    mesh = bpy.data.meshes.new("CabinetDoorMesh")
    bm.to_mesh(mesh)
    bm.free()
    
    door_obj = bpy.data.objects.new("Cabinet_Door_Panel", mesh)
    bpy.context.collection.objects.link(door_obj)
    bpy.context.view_layer.objects.active = door_obj
    door_obj.select_set(True)
    
    # Set face smoothing
    for poly in mesh.polygons:
        poly.use_smooth = True

    # Add standard European Hinge Cup recesses on the rear face
    add_hinge_recesses(door_obj)
    
    # Add Bevel Modifier for crisp edge highlights along vertical moulding
    bevel_mod = door_obj.modifiers.new(name="Bevel", type='BEVEL')
    bevel_mod.width = 0.001
    bevel_mod.segments = 2
    bevel_mod.limit_method = 'ANGLE'
    bevel_mod.angle_limit = math.radians(30.0)
    bevel_mod.harden_normals = True
    
    # Add Weighted Normal Modifier to preserve crisp planar shading
    wn_mod = door_obj.modifiers.new(name="WeightedNormal", type='WEIGHTED_NORMAL')
    wn_mod.keep_sharp = True

def add_hinge_recesses(door_obj):
    # Standard 35mm hinge cups cut into back face at top and bottom
    hinge_z_positions = [-0.45, 0.45]
    cutters = []
    
    for z in hinge_z_positions:
        # Create hinge cup cylinder
        bpy.ops.mesh.primitive_cylinder_add(
            radius=0.0175, 
            depth=0.014, 
            vertices=32, 
            location=(-0.130, -0.011 + 0.006, z)
        )
        cup = bpy.context.active_object
        cup.rotation_euler = (math.radians(90), 0, 0)
        cutters.append(cup)
        
        # Screw pilot holes
        for dz in [-0.022, 0.022]:
            bpy.ops.mesh.primitive_cylinder_add(
                radius=0.002, 
                depth=0.010, 
                vertices=12, 
                location=(-0.130, -0.011 + 0.004, z + dz)
            )
            hole = bpy.context.active_object
            hole.rotation_euler = (math.radians(90), 0, 0)
            cutters.append(hole)

    # Join cutters into single boolean operand object
    bpy.ops.object.select_all(action='DESELECT')
    for c in cutters:
        c.select_set(True)
    bpy.context.view_layer.objects.active = cutters[0]
    bpy.ops.object.join()
    cutter_obj = bpy.context.active_object

    # Boolean Difference on main door
    bpy.context.view_layer.objects.active = door_obj
    bool_mod = door_obj.modifiers.new(name="HingeCutouts", type='BOOLEAN')
    bool_mod.operand_type = 'OBJECT'
    bool_mod.object = cutter_obj
    bool_mod.operation = 'DIFFERENCE'
    bool_mod.solver = 'EXACT'
    
    bpy.ops.object.modifier_apply(modifier="HingeCutouts")
    
    # Delete cutter geometry object
    bpy.ops.object.select_all(action='DESELECT')
    cutter_obj.select_set(True)
    bpy.ops.object.delete(use_global=False)
    
    # Reselect door object
    door_obj.select_set(True)
    bpy.context.view_layer.objects.active = door_obj

build_cabinet_door()
