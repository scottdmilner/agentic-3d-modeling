import bpy
import bmesh
import math
from mathutils import Vector

# Ensure Object mode and clear existing scene
if bpy.context.object and bpy.context.object.mode != 'OBJECT':
    bpy.ops.object.mode_set(mode='OBJECT')

for obj in list(bpy.data.objects):
    bpy.data.objects.remove(obj, do_unlink=True)


def create_rounded_rectangle_mesh(name, length, width, thickness, corner_radius, z_center, segments_per_corner=12):
    bm = bmesh.new()
    
    cx = length / 2.0 - corner_radius
    cy = width / 2.0 - corner_radius
    
    centers = [
        (cx, cy),
        (-cx, cy),
        (-cx, -cy),
        (cx, -cy)
    ]
    
    start_angles = [0.0, math.pi / 2.0, math.pi, 1.5 * math.pi]
    
    verts_2d = []
    for i in range(4):
        center_x, center_y = centers[i]
        sa = start_angles[i]
        for s in range(segments_per_corner):
            angle = sa + (math.pi / 2.0) * (s / float(segments_per_corner))
            vx = center_x + corner_radius * math.cos(angle)
            vy = center_y + corner_radius * math.sin(angle)
            verts_2d.append(Vector((vx, vy)))

    half_t = thickness / 2.0
    
    bottom_verts = [bm.verts.new((v.x, v.y, z_center - half_t)) for v in verts_2d]
    top_verts = [bm.verts.new((v.x, v.y, z_center + half_t)) for v in verts_2d]
    
    N = len(verts_2d)
    for i in range(N):
        ni = (i + 1) % N
        bm.faces.new([bottom_verts[i], bottom_verts[ni], top_verts[ni], top_verts[i]])
        
    bm.faces.new(top_verts)
    bm.faces.new(list(reversed(bottom_verts)))
    
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    
    for p in mesh.polygons:
        p.use_smooth = True
        
    return obj


def add_bevel_modifier(obj, width=0.003, segments=3, angle_limit=30.0):
    mod = obj.modifiers.new(name="Bevel", type='BEVEL')
    mod.width = width
    mod.segments = segments
    mod.limit_method = 'ANGLE'
    mod.angle_limit = math.radians(angle_limit)


def create_pedestal_leg_mesh(name, x_pos, y_pos, total_height=0.348, segments_rev=48):
    bm = bmesh.new()
    
    base_r = 0.175
    shaft_r = 0.042
    collar_r = 0.049
    top_r = 0.072
    
    profile = []
    
    # Base rim at floor level
    profile.append((base_r, 0.0))
    profile.append((base_r, 0.008))
    profile.append((base_r - 0.005, 0.012))
    
    # Flared bell curve transitioning up to central shaft
    flare_h_start = 0.012
    flare_h_end = 0.088
    num_flare_pts = 16
    for i in range(1, num_flare_pts + 1):
        t = i / float(num_flare_pts)
        z = flare_h_start + t * (flare_h_end - flare_h_start)
        factor = (1.0 - t) ** 3
        r = shaft_r + (base_r - 0.005 - shaft_r) * factor
        profile.append((r, z))
        
    # Lower shelf mounting collar
    profile.append((shaft_r, 0.096))
    profile.append((collar_r, 0.098))
    profile.append((collar_r, 0.103))
    profile.append((shaft_r, 0.104))
    
    # Shaft through shelf zone
    profile.append((shaft_r, 0.126))
    
    # Upper shelf mounting collar
    profile.append((collar_r, 0.127))
    profile.append((collar_r, 0.132))
    profile.append((shaft_r, 0.134))
    
    # Main column shaft
    profile.append((shaft_r * 0.96, 0.295))
    
    # Upper capital flare supporting tabletop
    top_flare_start = 0.295
    top_flare_end = total_height - 0.004
    num_top_pts = 8
    for i in range(1, num_top_pts + 1):
        t = i / float(num_top_pts)
        z = top_flare_start + t * (top_flare_end - top_flare_start)
        r = shaft_r * 0.96 + (top_r - shaft_r * 0.96) * (t ** 2)
        profile.append((r, z))
        
    profile.append((top_r, total_height))
    
    profile_with_caps = [(0.0, 0.0)] + profile + [(0.0, total_height)]
    
    rings = []
    for r, z in profile_with_caps:
        if r == 0.0:
            v = bm.verts.new((x_pos, y_pos, z))
            rings.append([v])
        else:
            ring = []
            for s in range(segments_rev):
                angle = 2.0 * math.pi * s / float(segments_rev)
                vx = x_pos + r * math.cos(angle)
                vy = y_pos + r * math.sin(angle)
                ring.append(bm.verts.new((vx, vy, z)))
            rings.append(ring)
            
    for i in range(len(rings) - 1):
        r1 = rings[i]
        r2 = rings[i+1]
        
        if len(r1) == 1:
            center_v = r1[0]
            N = len(r2)
            for s in range(N):
                ns = (s + 1) % N
                bm.faces.new([center_v, r2[s], r2[ns]])
        elif len(r2) == 1:
            center_v = r2[0]
            N = len(r1)
            for s in range(N):
                ns = (s + 1) % N
                bm.faces.new([center_v, r1[ns], r1[s]])
        else:
            N = len(r1)
            for s in range(N):
                ns = (s + 1) % N
                bm.faces.new([r1[s], r1[ns], r2[ns], r2[s]])
                
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    
    for p in mesh.polygons:
        p.use_smooth = True
        
    return obj


def create_mounting_plate_and_bolts(name, x_pos, y_pos, z_pos, radius=0.082, thickness=0.004, num_bolts=6):
    bm = bmesh.new()
    segments = 32
    
    bot_ring = []
    top_ring = []
    for s in range(segments):
        angle = 2.0 * math.pi * s / float(segments)
        vx = x_pos + radius * math.cos(angle)
        vy = y_pos + radius * math.sin(angle)
        bot_ring.append(bm.verts.new((vx, vy, z_pos)))
        top_ring.append(bm.verts.new((vx, vy, z_pos + thickness)))
        
    for s in range(segments):
        ns = (s + 1) % segments
        bm.faces.new([bot_ring[s], bot_ring[ns], top_ring[ns], top_ring[s]])
        
    bm.faces.new(top_ring)
    bm.faces.new(list(reversed(bot_ring)))
    
    bolt_circle_r = radius * 0.82
    bolt_r = 0.0045
    bolt_h = 0.003
    bolt_segs = 6
    
    for b in range(num_bolts):
        b_angle = 2.0 * math.pi * b / float(num_bolts)
        bx = x_pos + bolt_circle_r * math.cos(b_angle)
        by = y_pos + bolt_circle_r * math.sin(b_angle)
        bz = z_pos - bolt_h
        
        b_bot = []
        b_top = []
        for bs in range(bolt_segs):
            angle = 2.0 * math.pi * bs / float(bolt_segs)
            vx = bx + bolt_r * math.cos(angle)
            vy = by + bolt_r * math.sin(angle)
            b_bot.append(bm.verts.new((vx, vy, bz)))
            b_top.append(bm.verts.new((vx, vy, z_pos)))
            
        for bs in range(bolt_segs):
            nbs = (bs + 1) % bolt_segs
            bm.faces.new([b_bot[bs], b_bot[nbs], b_top[nbs], b_top[bs]])
        bm.faces.new(list(reversed(b_bot)))
        
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    
    for p in mesh.polygons:
        p.use_smooth = True
        
    return obj


def create_floor_pads(name, leg_positions, pad_radius=0.014, pad_height=0.004, num_pads=4):
    bm = bmesh.new()
    segments = 16
    
    for lx, ly in leg_positions:
        for p in range(num_pads):
            p_angle = (2.0 * math.pi * p / float(num_pads)) + (math.pi / 4.0)
            px = lx + 0.135 * math.cos(p_angle)
            py = ly + 0.135 * math.sin(p_angle)
            
            bot_ring = []
            top_ring = []
            for s in range(segments):
                angle = 2.0 * math.pi * s / float(segments)
                vx = px + pad_radius * math.cos(angle)
                vy = py + pad_radius * math.sin(angle)
                bot_ring.append(bm.verts.new((vx, vy, -pad_height)))
                top_ring.append(bm.verts.new((vx, vy, 0.0)))
                
            for s in range(segments):
                ns = (s + 1) % segments
                bm.faces.new([bot_ring[s], bot_ring[ns], top_ring[ns], top_ring[s]])
            bm.faces.new(list(reversed(bot_ring)))
            
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    
    for poly in mesh.polygons:
        poly.use_smooth = True
        
    return obj


# Generate components of the low-profile coffee table
table_top = create_rounded_rectangle_mesh("Table_Top", length=1.30, width=0.68, thickness=0.032, corner_radius=0.14, z_center=0.364)
bottom_shelf = create_rounded_rectangle_mesh("Bottom_Shelf", length=1.18, width=0.58, thickness=0.022, corner_radius=0.12, z_center=0.115)

# Add bevel modifiers for edge smoothness on top and shelf
for obj in [table_top, bottom_shelf]:
    add_bevel_modifier(obj, width=0.003, segments=3)
    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)
    for mod in list(obj.modifiers):
        bpy.ops.object.modifier_apply(modifier=mod.name)
    obj.select_set(False)

# Create two flared pedestal legs
leg_left = create_pedestal_leg_mesh("Leg_Left", x_pos=-0.36, y_pos=0.0, total_height=0.348)
leg_right = create_pedestal_leg_mesh("Leg_Right", x_pos=0.36, y_pos=0.0, total_height=0.348)

# Hardware mounting plates under table top
plate_left = create_mounting_plate_and_bolts("Mount_Left", x_pos=-0.36, y_pos=0.0, z_pos=0.344)
plate_right = create_mounting_plate_and_bolts("Mount_Right", x_pos=0.36, y_pos=0.0, z_pos=0.344)

# Protective floor pads beneath flared bases
floor_pads = create_floor_pads("Floor_Pads", leg_positions=[(-0.36, 0.0), (0.36, 0.0)])

# Combine all components into a single coherent coffee table object
all_objects = [table_top, bottom_shelf, leg_left, leg_right, plate_left, plate_right, floor_pads]

bpy.ops.object.select_all(action='DESELECT')
for obj in all_objects:
    obj.select_set(True)

bpy.context.view_layer.objects.active = table_top
bpy.ops.object.join()
table_top.name = "Low_Profile_Coffee_Table"

# Adjust origin to base level at origin
table_top.location = (0, 0, 0)