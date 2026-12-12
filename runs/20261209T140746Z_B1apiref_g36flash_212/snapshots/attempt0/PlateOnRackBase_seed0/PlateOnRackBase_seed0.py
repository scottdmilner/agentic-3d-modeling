import bpy
import bmesh
import math
from mathutils import Vector, Matrix

def clear_scene():
    """Clear all existing mesh objects and materials from the scene."""
    if bpy.context.object and bpy.context.object.mode != 'OBJECT':
        bpy.ops.object.mode_set(mode='OBJECT')
    for obj in list(bpy.data.objects):
        bpy.data.objects.remove(obj, do_unlink=True)
    for mesh in list(bpy.data.meshes):
        bpy.data.meshes.remove(mesh)
    for mat in list(bpy.data.materials):
        bpy.data.materials.remove(mat)
    bpy.context.scene.cursor.location = (0, 0, 0)

def create_simple_material(name, color, roughness=0.3):
    """Create a basic material with standard PBR properties."""
    mat = bpy.data.materials.new(name=name)
    nodes = mat.node_tree.nodes
    bsdf = nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs['Base Color'].default_value = color
        bsdf.inputs['Roughness'].default_value = roughness
    return mat

def generate_plate_profile():
    """Generate 2D profile points (r, z) for a detailed dinner plate."""
    profile = []
    
    # 1. Center to well edge (shallow dish curve)
    profile.append((0.0, 0.003))
    num_well = 10
    r_well_edge = 0.090
    depth_well = 0.010
    for i in range(1, num_well):
        t = i / (num_well - 1)
        r = r_well_edge * t
        z = 0.003 + depth_well * (0.2 * t + 0.8 * (t**2))
        profile.append((r, z))
        
    # 2. Rim upward flare
    num_rim = 10
    r_outer = 0.140
    z_outer = 0.026
    for i in range(1, num_rim):
        t = i / (num_rim - 1)
        r = r_well_edge + (r_outer - r_well_edge) * t
        z = profile[-1][1] + (z_outer - profile[-1][1]) * (0.7 * t + 0.3 * (t**1.5))
        profile.append((r, z))
        
    # 3. Outer lip rounded edge
    num_lip = 8
    lip_r = 0.002
    c_r = r_outer
    c_z = z_outer - lip_r
    for i in range(num_lip):
        ang = (math.pi / 2.0) - (i / (num_lip - 1.0)) * math.pi
        r = c_r + lip_r * math.cos(ang)
        z = c_z + lip_r * math.sin(ang)
        profile.append((r, z))
        
    # 4. Underside rim flare down towards foot ring
    r_foot_outer = 0.076
    z_foot_top = 0.005
    num_under = 10
    start_r = profile[-1][0]
    start_z = profile[-1][1]
    for i in range(1, num_under):
        t = i / (num_under - 1)
        r = start_r + (r_foot_outer - start_r) * t
        z = start_z + (z_foot_top - start_z) * (t**0.8)
        profile.append((r, z))
        
    # 5. Foot ring protrusion
    foot_h = 0.0045
    profile.append((0.076, z_foot_top - foot_h)) # Outer bottom of foot ring
    profile.append((0.070, z_foot_top - foot_h)) # Inner bottom of foot ring
    profile.append((0.070, z_foot_top))          # Inner top of foot ring
    
    # 6. Bottom well center
    profile.append((0.0, z_foot_top + 0.001))
    
    return profile

def create_revolved_mesh(profile, segments=64, name="Circular_Plate"):
    """Revolve a 2D profile around Z-axis to build a high-fidelity 3D mesh."""
    mesh = bpy.data.meshes.new(name)
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    
    bm = bmesh.new()
    ring_verts = []
    
    for r, z in profile:
        if abs(r) < 1e-5:
            v = bm.verts.new((0, 0, z))
            ring_verts.append([v])
        else:
            ring = []
            for s in range(segments):
                angle = 2.0 * math.pi * s / segments
                x = r * math.cos(angle)
                y = r * math.sin(angle)
                v = bm.verts.new((x, y, z))
                ring.append(v)
            ring_verts.append(ring)
            
    for i in range(len(profile) - 1):
        r1, r2 = ring_verts[i], ring_verts[i+1]
        if len(r1) == 1 and len(r2) > 1:
            v_center = r1[0]
            for s in range(segments):
                v_curr = r2[s]
                v_next = r2[(s + 1) % segments]
                bm.faces.new([v_center, v_curr, v_next])
        elif len(r1) > 1 and len(r2) == 1:
            v_center = r2[0]
            for s in range(segments):
                v_curr = r1[s]
                v_next = r1[(s + 1) % segments]
                bm.faces.new([v_center, v_next, v_curr])
        elif len(r1) > 1 and len(r2) > 1:
            for s in range(segments):
                v1_curr = r1[s]
                v1_next = r1[(s + 1) % segments]
                v2_curr = r2[s]
                v2_next = r2[(s + 1) % segments]
                bm.faces.new([v1_curr, v1_next, v2_next, v2_curr])
                
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    for f in bm.faces:
        f.smooth = True
        
    bm.to_mesh(mesh)
    bm.free()
    return obj

def create_rail_bmesh(length=0.32):
    """Build a wooden side rail with chamfers and a longitudinal plate groove."""
    profile = [
        (-0.011, 0.0),
        (0.011, 0.0),
        (0.012, 0.001),
        (0.012, 0.020),
        (0.010, 0.022),
        (0.004, 0.022),
        (0.0, 0.0175),      # V-groove center for plate rest
        (-0.004, 0.022),
        (-0.010, 0.022),
        (-0.012, 0.020),
        (-0.012, 0.001)
    ]
    
    bm = bmesh.new()
    half_l = length / 2.0
    y_start = -half_l
    y_end = half_l
    
    v_front = [bm.verts.new((px, y_start, pz)) for px, pz in profile]
    v_back = [bm.verts.new((px, y_end, pz)) for px, pz in profile]
    
    N = len(profile)
    for i in range(N):
        i_next = (i + 1) % N
        bm.faces.new([v_front[i], v_front[i_next], v_back[i_next], v_back[i]])
        
    bm.faces.new(v_front[::-1])
    bm.faces.new(v_back)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return bm

def create_peg_bmesh(radius=0.0055, height=0.105, segments=16):
    """Build a vertical wooden peg with domed cap and base collar ring."""
    bm = bmesh.new()
    layers = [
        (0.0, radius),
        (0.012, radius),
        (0.013, radius * 1.15),
        (0.015, radius * 1.15),
        (0.016, radius),
        (height - 0.006, radius),
        (height - 0.003, radius * 0.85),
        (height, radius * 0.4),
    ]
    
    vert_rings = []
    for z, r in layers:
        ring = []
        for s in range(segments):
            ang = 2.0 * math.pi * s / segments
            x = r * math.cos(ang)
            y = r * math.sin(ang)
            v = bm.verts.new((x, y, z))
            ring.append(v)
        vert_rings.append(ring)
        
    v_top = bm.verts.new((0, 0, height + 0.001))
    v_bot = bm.verts.new((0, 0, 0))
    
    for s in range(segments):
        bm.faces.new([v_bot, vert_rings[0][(s + 1) % segments], vert_rings[0][s]])
        
    for i in range(len(layers) - 1):
        r1, r2 = vert_rings[i], vert_rings[i+1]
        for s in range(segments):
            bm.faces.new([r1[s], r1[(s + 1) % segments], r2[(s + 1) % segments], r2[s]])
            
    last_ring = vert_rings[-1]
    for s in range(segments):
        bm.faces.new([v_top, last_ring[s], last_ring[(s + 1) % segments]])
        
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    for f in bm.faces:
        f.smooth = True
    return bm

def create_dowel_bmesh(radius=0.0065, length=0.18, segments=16):
    """Build a cylindrical crossbar dowel running along X axis."""
    bm = bmesh.new()
    half_l = length / 2.0
    rings = []
    
    for x in [-half_l, half_l]:
        ring = []
        for s in range(segments):
            ang = 2.0 * math.pi * s / segments
            y = radius * math.cos(ang)
            z = radius * math.sin(ang)
            v = bm.verts.new((x, y, z))
            ring.append(v)
        rings.append(ring)
        
    v_left = bm.verts.new((-half_l, 0, 0))
    v_right = bm.verts.new((half_l, 0, 0))
    
    for s in range(segments):
        bm.faces.new([v_left, rings[0][s], rings[0][(s + 1) % segments]])
    for s in range(segments):
        bm.faces.new([v_right, rings[1][(s + 1) % segments], rings[1][s]])
    for s in range(segments):
        bm.faces.new([rings[0][s], rings[0][(s + 1) % segments], rings[1][(s + 1) % segments], rings[1][s]])
        
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    for f in bm.faces:
        f.smooth = True
    return bm

def merge_bmesh(dest_bm, src_bm, transform_matrix):
    """Helper to merge one bmesh into another with a matrix transformation."""
    vert_map = {}
    for v in src_bm.verts:
        new_co = transform_matrix @ v.co
        vert_map[v] = dest_bm.verts.new(new_co)
        
    for f in src_bm.faces:
        new_verts = [vert_map[v] for v in f.verts]
        new_f = dest_bm.faces.new(new_verts)
        new_f.smooth = f.smooth

def assemble_plate_rack():
    """Assemble all rails, cross dowels, and vertical pegs into a single rack object."""
    bm_combined = bmesh.new()
    
    # 1. Base Rails
    rail_bm = create_rail_bmesh(length=0.32)
    merge_bmesh(bm_combined, rail_bm, Matrix.Translation((-0.09, 0, 0)))
    merge_bmesh(bm_combined, rail_bm, Matrix.Translation((0.09, 0, 0)))
    rail_bm.free()
    
    # 2. Cross Dowels
    dowel_bm = create_dowel_bmesh(radius=0.0065, length=0.18, segments=16)
    for y_pos in [-0.12, 0.0, 0.12]:
        merge_bmesh(bm_combined, dowel_bm, Matrix.Translation((0.0, y_pos, 0.011)))
    dowel_bm.free()
    
    # 3. Vertical Wooden Pegs
    peg_bm = create_peg_bmesh(radius=0.0055, height=0.105, segments=16)
    peg_y_positions = [-0.125, -0.075, -0.025, 0.025, 0.075, 0.125]
    for y_pos in peg_y_positions:
        for x_pos in [-0.09, 0.09]:
            merge_bmesh(bm_combined, peg_bm, Matrix.Translation((x_pos, y_pos, 0.010)))
    peg_bm.free()
    
    rack_mesh = bpy.data.meshes.new("Wooden_Plate_Rack")
    bm_combined.to_mesh(rack_mesh)
    bm_combined.free()
    
    rack_obj = bpy.data.objects.new("Wooden_Plate_Rack", rack_mesh)
    bpy.context.collection.objects.link(rack_obj)
    return rack_obj

def build_scene():
    clear_scene()
    
    # 1. Generate Circular Plate
    plate_profile = generate_plate_profile()
    plate_obj = create_revolved_mesh(plate_profile, segments=64, name="Dark_Purple_Plate")
    
    # Lean the plate upright (~76 degrees from horizontal, leaning back against pegs)
    plate_rot = Matrix.Rotation(math.radians(76), 4, 'X')
    plate_loc = Matrix.Translation((0.0, 0.032, 0.140))
    plate_obj.matrix_world = plate_loc @ plate_rot
    
    # 2. Generate Wooden Rack
    rack_obj = assemble_plate_rack()
    
    # 3. Apply Simple Materials
    mat_purple = create_simple_material("DarkPurple_Porcelain", (0.10, 0.02, 0.18, 1.0), roughness=0.12)
    mat_wood = create_simple_material("Natural_Wood", (0.42, 0.26, 0.14, 1.0), roughness=0.40)
    
    plate_obj.data.materials.append(mat_purple)
    rack_obj.data.materials.append(mat_wood)
    
    # Set active object
    bpy.context.view_layer.objects.active = plate_obj
    plate_obj.select_set(True)
    rack_obj.select_set(True)

build_scene()
