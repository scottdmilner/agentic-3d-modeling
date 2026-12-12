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
    
    # 1. Front center
    right_pts.append((0.0, 0.011))
    
    # 2. Subtle vertical plank V-grooves for wood slab structure
    right_pts.append((0.064, 0.011))
    right_pts.append((0.065, 0.0102))
    right_pts.append((0.066, 0.011))
    
    right_pts.append((0.129, 0.011))
    right_pts.append((0.130, 0.0102))
    right_pts.append((0.131, 0.011))
    
    # 3. Flat inner panel boundary
    right_pts.append((0.154, 0.011))
    
    # 4. Vertical edge detailing: Inner quirk (recessed groove)
    right_pts.append((0.156, 0.0090))
    right_pts.append((0.158, 0.0090))
    
    # 5. Vertical edge detailing: Raised architectural bead profile
    bead_cx = 0.163
    bead_cy = 0.0090
    bead_r = 0.0025
    steps = 7
    for i in range(steps + 1):
        angle = math.pi - (i / float(steps)) * math.pi
        px = bead_cx + bead_r * math.cos(angle)
        py = bead_cy + bead_r * math.sin(angle)
        right_pts.append((px, py))
        
    # 6. Outer quirk and step back to front margin
    right_pts.append((0.168, 0.0090))
    right_pts.append((0.170, 0.011))
    
    # 7. Outer stile margin face
    right_pts.append((0.184, 0.011))
    
    # 8. Front corner roundover / chamfer
    right_pts.append((0.188, 0.0085))
    right_pts.append((0.190, 0.0040))
    
    # 9. Outer side face
    right_pts.append((0.190, -0.0050))
    
    # 10. Back corner chamfer
    right_pts.append((0.187, -0.011))
    
    # 11. Back face center
    right_pts.append((0.0, -0.011))
    
    # Mirror points to complete loop around perimeter (counter-clockwise)
    full_profile = list(right_pts)
    
    # Left side (excluding center points at index 0 and -1)
    for x, y in reversed(right_pts[1:-1]):
        full_profile.append((-x, y))
        
    return full_profile

def build_cabinet_door():
    clear_scene()
    
    profile_2d = generate_profile_2d()
    num_pts = len(profile_2d)
    
    # Z-slices along door height (1.35m tall, Z from -0.675 to +0.675)
    # Includes rail reveal lines top and bottom
    z_layers = [
        (-0.675, 0.985),  # Bottom edge (slightly chamfered scaling)
        (-0.672, 1.000),  # Bottom main profile
        (-0.522, 1.000),  # Below bottom rail reveal
        (-0.520, 0.996),  # Bottom rail joinery reveal line
        (-0.518, 1.000),  # Above bottom rail reveal
        ( 0.518, 1.000),  # Below top rail reveal
        ( 0.520, 0.996),  # Top rail joinery reveal line
        ( 0.522, 1.000),  # Above top rail reveal
        ( 0.672, 1.000),  # Top main profile
        ( 0.675, 0.985),  # Top edge (slightly chamfered scaling)
    ]
    
    bm = bmesh.new()
    
    ring_verts = []
    for z, scale in z_layers:
        layer_verts = []
        for x, y in profile_2d:
            # Apply slight scale to front detail points near end caps for smooth end bevels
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
    
    # Clean up mesh topological normals
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    
    # Create object
    mesh = bpy.data.meshes.new("CabinetDoorMesh")
    bm.to_mesh(mesh)
    bm.free()
    
    door_obj = bpy.data.objects.new("Cabinet_Door_Panel", mesh)
    bpy.context.collection.objects.link(door_obj)
    bpy.context.view_layer.objects.active = door_obj
    door_obj.select_set(True)
    
    # Set smooth shading for curved faces
    for poly in mesh.polygons:
        poly.use_smooth = True

    # Add European Hinge Cup Recesses on the back face
    add_hinge_recesses(door_obj)
    
    # Add Bevel Modifier for crisp edge highlights
    bevel_mod = door_obj.modifiers.new(name="Bevel", type='BEVEL')
    bevel_mod.width = 0.0006
    bevel_mod.segments = 2
    bevel_mod.limit_method = 'ANGLE'
    bevel_mod.angle_limit = math.radians(35.0)
    
    # Add Weighted Normal Modifier to keep flat faces sharp
    wn_mod = door_obj.modifiers.new(name="WeightedNormal", type='WEIGHTED_NORMAL')
    wn_mod.keep_sharp = True

def add_hinge_recesses(door_obj):
    # Standard 35mm hinge cups cut into back face at top and bottom
    hinge_z_positions = [-0.42, 0.42]
    cutters = []
    
    for z in hinge_z_positions:
        # Create hinge cup cylinder
        bpy.ops.mesh.primitive_cylinder_add(
            radius=0.0175, 
            depth=0.013, 
            vertices=32, 
            location=(-0.135, -0.011 + 0.0055, z)
        )
        cup = bpy.context.active_object
        cup.rotation_euler = (math.radians(90), 0, 0)
        cutters.append(cup)
        
        # Screw pilot holes (2 per hinge)
        for dz in [-0.024, 0.024]:
            bpy.ops.mesh.primitive_cylinder_add(
                radius=0.002, 
                depth=0.010, 
                vertices=12, 
                location=(-0.140, -0.011 + 0.004, z + dz)
            )
            hole = bpy.context.active_object
            hole.rotation_euler = (math.radians(90), 0, 0)
            cutters.append(hole)

    # Join cutters into single boolean object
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
    
    # Reselect door
    door_obj.select_set(True)
    bpy.context.view_layer.objects.active = door_obj

build_cabinet_door()
