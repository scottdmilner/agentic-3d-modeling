import bpy
import bmesh
import math

def clear_scene():
    if bpy.context.object and bpy.context.object.mode != 'OBJECT':
        bpy.ops.object.mode_set(mode='OBJECT')
    bpy.ops.object.select_all(action='SELECT')
    bpy.ops.object.delete(use_global=False)
    for block in bpy.data.meshes:
        bpy.data.meshes.remove(block)
    for block in bpy.data.materials:
        bpy.data.materials.remove(block)

def get_right_profile():
    # Right-half cross-section points (X > 0) from Front-Center to Back-Center
    # Overall door dimensions: Width = 0.38m, Depth = 0.022m
    # Front face at Y = +0.011, Back face at Y = -0.011
    pts = [
        # Front center margin
        (0.010, 0.0110),
        
        # Vertical plank V-grooves for natural slab texture
        (0.058, 0.0110),
        (0.060, 0.0110),
        (0.062, 0.0092),
        (0.064, 0.0110),
        
        (0.118, 0.0110),
        (0.120, 0.0110),
        (0.122, 0.0092),
        (0.124, 0.0110),
        
        # Inner panel flat face
        (0.145, 0.0110),
        
        # Prominent vertical edge detailing: Inner quirk channel & raised bead moulding
        (0.148, 0.0075),  # Inner channel drop
        (0.154, 0.0075),  # Channel bottom
        (0.157, 0.0085),  # Bead rise
        (0.161, 0.0108),  # Bead apex
        (0.165, 0.0075),  # Outer channel bottom
        (0.169, 0.0075),  # Outer channel step
        (0.172, 0.0110),  # Stile margin step up
        
        # Outer stile margin face
        (0.183, 0.0110),
        
        # Front corner chamfer and side face
        (0.188, 0.0070),  # Front corner chamfer
        (0.190, 0.0000),  # Side apex
        (0.188, -0.0110), # Back corner chamfer
        
        # Back face margin
        (0.010, -0.0110)
    ]
    return pts

def build_cabinet_door():
    clear_scene()
    
    right_pts = get_right_profile()
    m = len(right_pts)
    
    # Z layers along door height (1.35m tall, Z from -0.675 to +0.675)
    z_layers = [
        (-0.6750, 0.985),  # Bottom chamfer edge
        (-0.6720, 1.000),  # Bottom main profile
        (-0.5500, 1.000),  # Lower rail region
        (-0.5480, 0.996),  # Bottom rail reveal line
        (-0.5460, 1.000),  # Above reveal
        (-0.2000, 1.000),  # Lower panel section
        ( 0.0000, 1.000),  # Mid panel section
        ( 0.2000, 1.000),  # Upper panel section
        ( 0.5460, 1.000),  # Below top reveal
        ( 0.5480, 0.996),  # Top rail reveal line
        ( 0.5500, 1.000),  # Upper rail region
        ( 0.6720, 1.000),  # Top main profile
        ( 0.6750, 0.985)   # Top chamfer edge
    ]
    
    bm = bmesh.new()
    
    layer_rings = []
    
    # Build vertex rings for each height slice with complete left/right symmetry
    for z, scale in z_layers:
        right_v = []
        for x, y in right_pts:
            vx = x * scale
            vy = y * scale if y > 0 else y
            v = bm.verts.new((vx, vy, z))
            right_v.append(v)
            
        left_v = []
        for x, y in reversed(right_pts):
            vx = -x * scale
            vy = y * scale if y > 0 else y
            v = bm.verts.new((vx, vy, z))
            left_v.append(v)
            
        ring = right_v + left_v
        layer_rings.append((right_v, left_v, ring))
        
    num_rings = len(z_layers)
    
    # Loft quad faces between adjacent rings
    for r in range(num_rings - 1):
        ring1 = layer_rings[r][2]
        ring2 = layer_rings[r + 1][2]
        num_v = len(ring1)
        for i in range(num_v):
            ni = (i + 1) % num_v
            bm.faces.new([ring1[i], ring1[ni], ring2[ni], ring2[i]])
            
    # Pure quad cap for bottom end
    r0_right, r0_left, _ = layer_rings[0]
    for i in range(m - 1):
        R_i = r0_right[i]
        R_i1 = r0_right[i + 1]
        L_i = r0_left[m - 1 - i]
        L_i1 = r0_left[m - 1 - (i + 1)]
        bm.faces.new([R_i, L_i, L_i1, R_i1])
        
    # Pure quad cap for top end
    rTop_right, rTop_left, _ = layer_rings[-1]
    for i in range(m - 1):
        R_i = rTop_right[i]
        R_i1 = rTop_right[i + 1]
        L_i = rTop_left[m - 1 - i]
        L_i1 = rTop_left[m - 1 - (i + 1)]
        bm.faces.new([R_i, R_i1, L_i1, L_i])
        
    bm.verts.ensure_lookup_table()
    bm.faces.ensure_lookup_table()
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    
    # Output to Blender object
    mesh = bpy.data.meshes.new("CabinetDoorMesh")
    bm.to_mesh(mesh)
    bm.free()
    
    door_obj = bpy.data.objects.new("Cabinet_Door_Panel", mesh)
    bpy.context.collection.objects.link(door_obj)
    bpy.context.view_layer.objects.active = door_obj
    door_obj.select_set(True)
    
    # Smooth shading
    for poly in mesh.polygons:
        poly.use_smooth = True
        
    # Bevel modifier for crisp architectural highlights
    bevel_mod = door_obj.modifiers.new(name="Bevel", type='BEVEL')
    bevel_mod.width = 0.0008
    bevel_mod.segments = 2
    bevel_mod.limit_method = 'ANGLE'
    bevel_mod.angle_limit = math.radians(35.0)
    
    # Weighted Normal modifier to maintain clean flat plane shading
    wn_mod = door_obj.modifiers.new(name="WeightedNormal", type='WEIGHTED_NORMAL')
    wn_mod.keep_sharp = True

build_cabinet_door()