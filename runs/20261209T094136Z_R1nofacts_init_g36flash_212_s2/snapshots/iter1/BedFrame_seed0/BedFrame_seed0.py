import bpy
import bmesh
import math
from mathutils import Vector, Matrix

# Clear existing objects from the scene
if bpy.context.object and bpy.context.object.mode != 'OBJECT':
    bpy.ops.object.mode_set(mode='OBJECT')
bpy.ops.object.select_all(action='SELECT')
bpy.ops.object.delete(confirm=False)

created_objects = []

def make_mesh_obj(name, bm):
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    created_objects.append(obj)
    return obj

def add_cube(bm, center, size):
    res = bmesh.ops.create_cube(bm, size=1.0)
    verts = res['verts']
    bmesh.ops.scale(bm, vec=size, verts=verts)
    bmesh.ops.translate(bm, vec=center, verts=verts)
    return verts

def add_rotated_cube(bm, center, size, rot_deg, rot_axis='Y'):
    res = bmesh.ops.create_cube(bm, size=1.0)
    verts = res['verts']
    bmesh.ops.scale(bm, vec=size, verts=verts)
    rad = math.radians(rot_deg)
    rot_mat = Matrix.Rotation(rad, 4, rot_axis)
    bmesh.ops.transform(bm, matrix=rot_mat, verts=verts)
    bmesh.ops.translate(bm, vec=center, verts=verts)
    return verts

# -----------------------------------------------------------------------------
# 1. TAPERED LEGS WITH METALLIC ACCENTS (FERRULES)
# -----------------------------------------------------------------------------
def create_tapered_leg(name, x, y, height=0.35, r_top=0.036, r_bot=0.022, cap_h=0.08, segments=24):
    bm = bmesh.new()
    
    r_cap_top = r_bot + (r_top - r_bot) * (cap_h / height)
    r_ring_out = r_cap_top + 0.004
    ring_h = 0.008
    z_ring_bot = cap_h - ring_h
    
    # Vertices along height
    v_bot = [bm.verts.new((x + r_bot * math.cos(2*math.pi*i/segments), y + r_bot * math.sin(2*math.pi*i/segments), 0)) for i in range(segments)]
    v_cap_b = [bm.verts.new((x + r_cap_top * math.cos(2*math.pi*i/segments), y + r_cap_top * math.sin(2*math.pi*i/segments), z_ring_bot)) for i in range(segments)]
    v_ring = [bm.verts.new((x + r_ring_out * math.cos(2*math.pi*i/segments), y + r_ring_out * math.sin(2*math.pi*i/segments), cap_h)) for i in range(segments)]
    v_top = [bm.verts.new((x + r_top * math.cos(2*math.pi*i/segments), y + r_top * math.sin(2*math.pi*i/segments), height)) for i in range(segments)]
    
    # Bottom face
    bm.faces.new(v_bot[::-1])
    
    # Side faces
    for i in range(segments):
        n = (i + 1) % segments
        # Metal cap sleeve
        bm.faces.new((v_bot[i], v_bot[n], v_cap_b[n], v_cap_b[i]))
        # Metallic accent ring flange
        bm.faces.new((v_cap_b[i], v_cap_b[n], v_ring[n], v_ring[i]))
        # Upper ring lip transition to wood shaft
        bm.faces.new((v_ring[i], v_ring[n], v_top[n], v_top[i]))
        
    # Top face
    bm.faces.new(v_top)
    
    obj = make_mesh_obj(name, bm)
    
    # Enable smooth shading for leg curvature
    for poly in obj.data.polygons:
        poly.use_smooth = True
        
    return obj

# Create 4 corner legs
corner_legs = [
    ("Leg_FL", -0.74, -0.98),
    ("Leg_FR",  0.74, -0.98),
    ("Leg_BL", -0.74,  0.98),
    ("Leg_BR",  0.74,  0.98),
]
for name, lx, ly in corner_legs:
    create_tapered_leg(name, lx, ly, height=0.35, r_top=0.036, r_bot=0.022, cap_h=0.08)

# Center support legs (under central beam)
create_tapered_leg("CenterLeg_1", 0.0, -0.4, height=0.26, r_top=0.024, r_bot=0.016, cap_h=0.04)
create_tapered_leg("CenterLeg_2", 0.0,  0.4, height=0.26, r_top=0.024, r_bot=0.016, cap_h=0.04)

# -----------------------------------------------------------------------------
# 2. FRAME RAILS & SLATTED SUPPORT STRUCTURE
# -----------------------------------------------------------------------------
def create_rail_box(name, min_pt, max_pt, bevel_rad=0.0):
    bm = bmesh.new()
    x0, y0, z0 = min_pt
    x1, y1, z1 = max_pt
    size = (x1 - x0, y1 - y0, z1 - z0)
    center = ((x0 + x1)/2.0, (y0 + y1)/2.0, (z0 + z1)/2.0)
    add_cube(bm, center, size)
    
    if bevel_rad > 0.0:
        edges = [e for e in bm.edges]
        bmesh.ops.bevel(bm, geom=edges, offset=bevel_rad, segments=2, profile=0.5)
        
    return make_mesh_obj(name, bm)

# Left and Right Side Rails
create_rail_box("SideRail_L", (-0.77, -0.94, 0.25), (-0.71, 0.94, 0.42), bevel_rad=0.005)
create_rail_box("SideRail_R", ( 0.71, -0.94, 0.25), ( 0.77, 0.94, 0.42), bevel_rad=0.005)

# Cleats inside side rails for supporting slats
create_rail_box("Cleat_L", (-0.71, -0.92, 0.27), (-0.67, 0.92, 0.30))
create_rail_box("Cleat_R", ( 0.67, -0.92, 0.27), ( 0.71, 0.92, 0.30))

# Longitudinal Center Support Beam
create_rail_box("CenterBeam", (-0.03, -0.94, 0.26), (0.03, 0.94, 0.30))

# Open Slatted Structure (13 transverse wooden slats)
num_slats = 13
y_start, y_end = -0.88, 0.88
slat_w = 1.38
for i in range(num_slats):
    sy = y_start + (y_end - y_start) * i / (num_slats - 1)
    create_rail_box(f"Slat_{i}", (-slat_w/2, sy - 0.035, 0.30), (slat_w/2, sy + 0.035, 0.318), bevel_rad=0.003)

# -----------------------------------------------------------------------------
# 3. TALL DECORATIVE HEADBOARD WITH CARVED/MOLDED PANELS
# -----------------------------------------------------------------------------
def create_headboard():
    bm = bmesh.new()
    
    # Left and Right Headboard Side Posts
    for x_sign in [-1, 1]:
        px = x_sign * 0.78
        py = 0.98
        # Main post body
        add_cube(bm, (px, py, 0.865), (0.08, 0.08, 1.03))
        # Decorative post cap (stepped pyramid layers)
        add_cube(bm, (px, py, 1.395), (0.096, 0.096, 0.03))
        add_cube(bm, (px, py, 1.42), (0.076, 0.076, 0.02))

    # Headboard Main Backboard Panel
    add_cube(bm, (0.0, 0.98, 0.87), (1.48, 0.04, 0.90))

    # 3 Carved / Molded Panel Details on Front Face of Headboard (Y = 0.96)
    panel_centers_x = [-0.46, 0.0, 0.46]
    pw, ph = 0.38, 0.68
    pz_center = 0.87
    
    for cx in panel_centers_x:
        # Molded Outer Frame (raised step)
        add_cube(bm, (cx, 0.955, pz_center), (pw + 0.04, 0.015, ph + 0.04))
        # Recessed Inner Molded Groove
        add_cube(bm, (cx, 0.972, pz_center), (pw, 0.02, ph))
        # Raised Center Fielded Panel
        add_cube(bm, (cx, 0.963, pz_center), (pw - 0.06, 0.012, ph - 0.06))
        # Central Carved Diamond Motif Accent
        add_rotated_cube(bm, (cx, 0.954, pz_center), (0.09, 0.008, 0.09), rot_deg=45, rot_axis='Y')

    # Top Crown Molding Assembly across Headboard
    crown_layers = [
        (1.32, 1.34, 0.09, 1.54),
        (1.34, 1.37, 0.11, 1.58),
        (1.37, 1.40, 0.13, 1.62),
    ]
    for z0, z1, yw, xw in crown_layers:
        add_cube(bm, (0.0, 0.98, (z0 + z1)/2.0), (xw, yw, z1 - z0))

    return make_mesh_obj("Headboard", bm)

create_headboard()

# -----------------------------------------------------------------------------
# 4. SHORTER FOOTBOARD WITH MOLDED PANEL DETAILS
# -----------------------------------------------------------------------------
def create_footboard():
    bm = bmesh.new()
    
    # Left and Right Footboard Posts
    for x_sign in [-1, 1]:
        px = x_sign * 0.78
        py = -0.98
        # Main post body
        add_cube(bm, (px, py, 0.465), (0.08, 0.08, 0.23))
        # Decorative post top caps
        add_cube(bm, (px, py, 0.59), (0.096, 0.096, 0.02))
        add_cube(bm, (px, py, 0.61), (0.076, 0.076, 0.02))

    # Footboard Main Panel
    add_cube(bm, (0.0, -0.98, 0.40), (1.48, 0.04, 0.30))

    # 3 Molded Panels on Front Face of Footboard (Y = -1.00)
    panel_centers_x = [-0.46, 0.0, 0.46]
    pw, ph = 0.38, 0.20
    pz_center = 0.40
    
    for cx in panel_centers_x:
        # Molded Outer Frame
        add_cube(bm, (cx, -1.005, pz_center), (pw + 0.03, 0.012, ph + 0.03))
        # Recessed Inner Region
        add_cube(bm, (cx, -0.988, pz_center), (pw, 0.015, ph))
        # Raised Center Panel
        add_cube(bm, (cx, -0.996, pz_center), (pw - 0.05, 0.010, ph - 0.05))

    # Footboard Top Rail Cap Molding
    add_cube(bm, (0.0, -0.98, 0.565), (1.58, 0.10, 0.03))

    return make_mesh_obj("Footboard", bm)

create_footboard()

# -----------------------------------------------------------------------------
# 5. JOIN ALL COMPONENTS INTO ONE SINGLE BED FRAME MESH OBJECT
# -----------------------------------------------------------------------------
for obj in created_objects:
    obj.select_set(True)

bpy.context.view_layer.objects.active = created_objects[0]
bpy.ops.object.join()

final_bed = bpy.context.view_layer.objects.active
final_bed.name = "Wooden_Bed_Frame"
final_bed.location = (0, 0, 0)
