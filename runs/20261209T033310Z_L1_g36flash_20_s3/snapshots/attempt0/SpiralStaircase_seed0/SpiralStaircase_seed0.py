import bpy
import bmesh
import math
from mathutils import Vector, Matrix

def clear_scene():
    bpy.ops.object.select_all(action='SELECT')
    bpy.ops.object.delete(confirm=False)
    for mesh in bpy.data.meshes:
        bpy.data.meshes.remove(mesh)
    for curve in bpy.data.curves:
        bpy.data.curves.remove(curve)

clear_scene()

# Staircase Parameters
NUM_STEPS = 26
STEP_HEIGHT = 0.175           # 17.5 cm rise per step
STEP_ANGLE_DEG = 16.5         # Rotation per step in degrees (~429 deg total helix)
STEP_ANGLE = math.radians(STEP_ANGLE_DEG)
OVERLAP_ANGLE = math.radians(3.5)  # Slight tread overlap for realistic fit

R_POST = 0.11                 # Central post radius
R_COLLAR = 0.145              # Sleeve collar radius around post
R_OUTER = 1.25                # Outer tread radius
R_BALUSTER = 1.18             # Handrail/baluster radius from center
TREAD_THICKNESS = 0.045       # Solid wood/metal tread thickness
HANDRAIL_HEIGHT = 0.95        # Height of handrail above tread surface

TOTAL_HEIGHT = (NUM_STEPS + 1) * STEP_HEIGHT

# ------------------------------------------------------------------------------
# 1. CENTRAL COLUMN & FINIAL
# ------------------------------------------------------------------------------
bm_post = bmesh.new()

# Main post cylinder
bmesh.ops.create_cone(
    bm_post,
    cap_ends=True,
    cap_subdiv=32,
    segments=32,
    radius1=R_POST,
    radius2=R_POST,
    depth=TOTAL_HEIGHT + 0.3,
    matrix=Matrix.Translation((0, 0, (TOTAL_HEIGHT + 0.3) / 2))
)

# Base decorative flange
bmesh.ops.create_cone(
    bm_post,
    cap_ends=True,
    cap_subdiv=32,
    segments=32,
    radius1=R_POST + 0.10,
    radius2=R_POST + 0.02,
    depth=0.08,
    matrix=Matrix.Translation((0, 0, 0.04))
)

# Top decorative cap rings & sphere
bmesh.ops.create_cone(
    bm_post,
    cap_ends=True,
    cap_subdiv=32,
    segments=32,
    radius1=R_POST + 0.06,
    radius2=R_POST + 0.03,
    depth=0.08,
    matrix=Matrix.Translation((0, 0, TOTAL_HEIGHT + 0.34))
)
bmesh.ops.create_uvsphere(
    bm_post,
    u_segments=32,
    v_segments=16,
    radius=R_POST + 0.04,
    matrix=Matrix.Translation((0, 0, TOTAL_HEIGHT + 0.44))
)

bmesh.ops.recalc_face_normals(bm_post, faces=bm_post.faces)
mesh_post = bpy.data.meshes.new("CenterPostMesh")
bm_post.to_mesh(mesh_post)
bm_post.free()
obj_post = bpy.data.objects.new("CenterPost", mesh_post)
bpy.context.collection.objects.link(obj_post)


# ------------------------------------------------------------------------------
# 2. TREADS & SUPPORT BRACKETS
# ------------------------------------------------------------------------------
bm_steps = bmesh.new()
bm_balusters = bmesh.new()

def build_step(step_idx, a_start, a_end, z_base):
    z_top = z_base + STEP_HEIGHT
    z_bot = z_top - TREAD_THICKNESS
    a_mid = (a_start + a_end) / 2.0
    
    # --- Interlocking Collar Sleeve ---
    bmesh.ops.create_cone(
        bm_steps,
        cap_ends=True,
        cap_subdiv=16,
        segments=24,
        radius1=R_COLLAR,
        radius2=R_COLLAR,
        depth=STEP_HEIGHT,
        matrix=Matrix.Translation((0, 0, z_base + STEP_HEIGHT / 2.0))
    )
    
    # --- Triangular Wedge Tread ---
    segments = 8
    top_in, top_out, bot_in, bot_out = [], [], [], []
    
    for s in range(segments + 1):
        t = s / segments
        angle = a_start + t * (a_end - a_start)
        ca, sa = math.cos(angle), math.sin(angle)
        
        v_ti = bm_steps.verts.new((R_COLLAR * ca, R_COLLAR * sa, z_top))
        v_to = bm_steps.verts.new((R_OUTER * ca, R_OUTER * sa, z_top))
        v_bi = bm_steps.verts.new((R_COLLAR * ca, R_COLLAR * sa, z_bot))
        v_bo = bm_steps.verts.new((R_OUTER * ca, R_OUTER * sa, z_bot))
        
        top_in.append(v_ti)
        top_out.append(v_to)
        bot_in.append(v_bi)
        bot_out.append(v_bo)
        
    for s in range(segments):
        bm_steps.faces.new([top_in[s], top_in[s+1], top_out[s+1], top_out[s]])
        bm_steps.faces.new([bot_in[s], bot_out[s], bot_out[s+1], bot_in[s+1]])
        bm_steps.faces.new([top_out[s], top_out[s+1], bot_out[s+1], bot_out[s]])
        bm_steps.faces.new([top_in[s], bot_in[s], bot_in[s+1], top_in[s+1]])
        
    bm_steps.faces.new([top_in[0], top_out[0], bot_out[0], bot_in[0]])
    bm_steps.faces.new([top_in[-1], bot_in[-1], bot_out[-1], top_out[-1]])
    
    # --- Underside Decorative Support Bracket ---
    r_bracket_end = R_COLLAR + (R_OUTER - R_COLLAR) * 0.65
    bracket_thick = 0.028
    ca_m, sa_m = math.cos(a_mid), math.sin(a_mid)
    nx, ny = -sa_m * bracket_thick / 2.0, ca_m * bracket_thick / 2.0
    
    p1 = Vector((R_COLLAR * ca_m + nx, R_COLLAR * sa_m + ny, z_bot))
    p2 = Vector((R_COLLAR * ca_m - nx, R_COLLAR * sa_m - ny, z_bot))
    p3 = Vector((R_COLLAR * ca_m - nx, R_COLLAR * sa_m - ny, z_base + 0.02))
    p4 = Vector((R_COLLAR * ca_m + nx, R_COLLAR * sa_m + ny, z_base + 0.02))
    p5 = Vector((r_bracket_end * ca_m + nx, r_bracket_end * sa_m + ny, z_bot))
    p6 = Vector((r_bracket_end * ca_m - nx, r_bracket_end * sa_m - ny, z_bot))
    
    v1, v2 = bm_steps.verts.new(p1), bm_steps.verts.new(p2)
    v3, v4 = bm_steps.verts.new(p3), bm_steps.verts.new(p4)
    v5, v6 = bm_steps.verts.new(p5), bm_steps.verts.new(p6)
    
    bm_steps.faces.new([v1, v4, v3, v2])
    bm_steps.faces.new([v1, v2, v6, v5])
    bm_steps.faces.new([v4, v1, v5])
    bm_steps.faces.new([v2, v3, v6])
    bm_steps.faces.new([v4, v5, v6, v3])
    
    # --- Vertical Balusters (Spindles) ---
    for t_bal in [0.25, 0.75]:
        ang_bal = a_start + t_bal * (a_end - a_start)
        ca_b, sa_b = math.cos(ang_bal), math.sin(ang_bal)
        bx, by = R_BALUSTER * ca_b, R_BALUSTER * sa_b
        bz_start = z_top
        bz_end = (ang_bal / STEP_ANGLE) * STEP_HEIGHT + HANDRAIL_HEIGHT
        bal_len = bz_end - bz_start
        
        if bal_len > 0.1:
            # Main baluster rod
            bmesh.ops.create_cone(
                bm_balusters,
                cap_ends=True,
                cap_subdiv=12,
                segments=12,
                radius1=0.012,
                radius2=0.012,
                depth=bal_len,
                matrix=Matrix.Translation((bx, by, bz_start + bal_len / 2.0))
            )
            # Decorative base socket
            bmesh.ops.create_cone(
                bm_balusters,
                cap_ends=True,
                cap_subdiv=12,
                segments=12,
                radius1=0.022,
                radius2=0.015,
                depth=0.03,
                matrix=Matrix.Translation((bx, by, bz_start + 0.015))
            )
            # Decorative top collar
            bmesh.ops.create_cone(
                bm_balusters,
                cap_ends=True,
                cap_subdiv=12,
                segments=12,
                radius1=0.015,
                radius2=0.022,
                depth=0.03,
                matrix=Matrix.Translation((bx, by, bz_end - 0.015))
            )

# Build standard steps
for i in range(NUM_STEPS):
    a_start = i * STEP_ANGLE
    a_end = a_start + STEP_ANGLE + OVERLAP_ANGLE
    z_base = i * STEP_HEIGHT
    build_step(i, a_start, a_end, z_base)

# Top Landing Platform
a_landing_start = NUM_STEPS * STEP_ANGLE
a_landing_end = a_landing_start + math.radians(60.0)
z_landing_base = NUM_STEPS * STEP_HEIGHT
z_landing_top = z_landing_base + STEP_HEIGHT
z_landing_bot = z_landing_top - TREAD_THICKNESS

bmesh.ops.create_cone(
    bm_steps, cap_ends=True, cap_subdiv=16, segments=24,
    radius1=R_COLLAR, radius2=R_COLLAR, depth=STEP_HEIGHT,
    matrix=Matrix.Translation((0, 0, z_landing_base + STEP_HEIGHT / 2.0))
)

# Landing sector mesh
top_in, top_out, bot_in, bot_out = [], [], [], []
land_segs = 12
for s in range(land_segs + 1):
    t = s / land_segs
    angle = a_landing_start + t * (a_landing_end - a_landing_start)
    ca, sa = math.cos(angle), math.sin(angle)
    top_in.append(bm_steps.verts.new((R_COLLAR * ca, R_COLLAR * sa, z_landing_top)))
    top_out.append(bm_steps.verts.new((R_OUTER * ca, R_OUTER * sa, z_landing_top)))
    bot_in.append(bm_steps.verts.new((R_COLLAR * ca, R_COLLAR * sa, z_landing_bot)))
    bot_out.append(bm_steps.verts.new((R_OUTER * ca, R_OUTER * sa, z_landing_bot)))

for s in range(land_segs):
    bm_steps.faces.new([top_in[s], top_in[s+1], top_out[s+1], top_out[s]])
    bm_steps.faces.new([bot_in[s], bot_out[s], bot_out[s+1], bot_in[s+1]])
    bm_steps.faces.new([top_out[s], top_out[s+1], bot_out[s+1], bot_out[s]])
    bm_steps.faces.new([top_in[s], bot_in[s], bot_in[s+1], top_in[s+1]])
bm_steps.faces.new([top_in[0], top_out[0], bot_out[0], bot_in[0]])
bm_steps.faces.new([top_in[-1], bot_in[-1], bot_out[-1], top_out[-1]])

bmesh.ops.recalc_face_normals(bm_steps, faces=bm_steps.faces)
mesh_steps = bpy.data.meshes.new("StepsMesh")
bm_steps.to_mesh(mesh_steps)
bm_steps.free()
obj_steps = bpy.data.objects.new("Steps", mesh_steps)
bpy.context.collection.objects.link(obj_steps)

bmesh.ops.recalc_face_normals(bm_balusters, faces=bm_balusters.faces)
mesh_balusters = bpy.data.meshes.new("BalustersMesh")
bm_balusters.to_mesh(mesh_balusters)
bm_balusters.free()
obj_balusters = bpy.data.objects.new("Balusters", mesh_balusters)
bpy.context.collection.objects.link(obj_balusters)


# ------------------------------------------------------------------------------
# 3. HELICAL HANDRAILS
# ------------------------------------------------------------------------------
def create_helix_rail(name, radius, height_offset, tube_radius):
    curve_data = bpy.data.curves.new(name + "Curve", type='CURVE')
    curve_data.dimensions = '3D'
    curve_data.bevel_depth = tube_radius
    curve_data.bevel_resolution = 6
    curve_data.use_fill_caps = True
    
    polyline = curve_data.splines.new('POLY')
    total_angle = a_landing_end
    num_samples = int(math.degrees(total_angle) / 2.0)
    polyline.points.add(num_samples - 1)
    
    for i in range(num_samples):
        t = i / (num_samples - 1)
        angle = t * total_angle
        z = (angle / STEP_ANGLE) * STEP_HEIGHT + height_offset
        x = radius * math.cos(angle)
        y = radius * math.sin(angle)
        polyline.points[i].co = (x, y, z, 1.0)
        
    obj = bpy.data.objects.new(name, curve_data)
    bpy.context.collection.objects.link(obj)
    return obj

obj_handrail = create_helix_rail("Handrail", R_BALUSTER, HANDRAIL_HEIGHT, 0.032)
obj_subrail = create_helix_rail("SubRail", R_BALUSTER, HANDRAIL_HEIGHT * 0.45, 0.014)

# Decorative starting newel post at base of handrail
bm_start_post = bmesh.new()
bmesh.ops.create_cone(
    bm_start_post, cap_ends=True, cap_subdiv=16, segments=16,
    radius1=0.035, radius2=0.03, depth=HANDRAIL_HEIGHT + 0.08,
    matrix=Matrix.Translation((R_BALUSTER, 0, (HANDRAIL_HEIGHT + 0.08)/2.0))
)
bmesh.ops.create_uvsphere(
    bm_start_post, u_segments=16, v_segments=12, radius=0.045,
    matrix=Matrix.Translation((R_BALUSTER, 0, HANDRAIL_HEIGHT + 0.08))
)
bmesh.ops.recalc_face_normals(bm_start_post, faces=bm_start_post.faces)
mesh_start_post = bpy.data.meshes.new("StartPostMesh")
bm_start_post.to_mesh(mesh_start_post)
bm_start_post.free()
obj_start_post = bpy.data.objects.new("StartPost", mesh_start_post)
bpy.context.collection.objects.link(obj_start_post)


# ------------------------------------------------------------------------------
# 4. JOIN INTO SINGLE FINAL OBJECT & SET SHADING
# ------------------------------------------------------------------------------
bpy.ops.object.select_all(action='DESELECT')

# Convert curve handrails to mesh format
for obj in [obj_handrail, obj_subrail]:
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    bpy.ops.object.convert(target='MESH')
    obj.select_set(False)

# Select all constructed components
all_components = [obj_post, obj_steps, obj_balusters, obj_handrail, obj_subrail, obj_start_post]
for obj in all_components:
    obj.select_set(True)

bpy.context.view_layer.objects.active = obj_steps
bpy.ops.object.join()

final_staircase = bpy.context.active_object
final_staircase.name = "SpiralStaircase"
final_staircase.location = (0, 0, 0)

# Smooth shading with auto-smooth sharp edges
bpy.ops.object.shade_smooth()
final_staircase.data.use_auto_smooth = True
final_staircase.data.auto_smooth_angle = math.radians(35.0)
