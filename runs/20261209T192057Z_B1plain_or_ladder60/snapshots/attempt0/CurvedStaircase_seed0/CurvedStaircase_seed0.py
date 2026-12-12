import bpy
import bmesh
import math
from mathutils import Vector, Matrix, Quaternion

def clear_scene():
    bpy.ops.object.select_all(action='SELECT')
    bpy.ops.object.delete(use_global=False)
    for block in bpy.data.meshes:
        bpy.data.meshes.remove(block)
    for block in bpy.data.curves:
        bpy.data.curves.remove(block)

# ==========================================
# PARAMETERS & CURVE MATHEMATICS
# ==========================================
NUM_STEPS = 26
TOTAL_HEIGHT = 4.2
TOTAL_ANGLE = math.radians(200.0)  # 200 degree sweep

# Sweeping Radius Parameters
R_OUTER_TOP = 2.0
R_OUTER_BOTTOM = 4.8  # Dramatic outward flare at base

R_INNER_TOP = 0.8
R_INNER_BOTTOM = 2.2

# Helper parametric functions
def evaluate_stair_curve(t, radial_extra=0.0):
    """
    Returns (outer_pos, inner_pos) at parametric factor t in [0, 1].
    t=0 is bottom (flared), t=1 is top.
    Includes sideways displacement for a dramatic sweeping curve.
    """
    t = max(0.0, min(1.0, t))
    angle = TOTAL_ANGLE * t
    
    # Non-linear easing for flare (dramatic bow out near bottom)
    flare_factor = (1.0 - t) ** 2.2
    
    r_out = R_OUTER_TOP + (R_OUTER_BOTTOM - R_OUTER_TOP) * flare_factor + radial_extra
    r_in = R_INNER_TOP + (R_INNER_BOTTOM - R_INNER_TOP) * (1.0 - t) ** 1.8
    
    # Sideways sweep offset
    sweep_x = 1.4 * flare_factor
    sweep_y = -0.8 * (1.0 - t) ** 1.5
    
    # Coordinates
    x_out = r_out * math.cos(angle) + sweep_x
    y_out = r_out * math.sin(angle) + sweep_y
    
    x_in = r_in * math.cos(angle) + sweep_x * 0.4
    y_in = r_in * math.sin(angle) + sweep_y * 0.4
    
    z = TOTAL_HEIGHT * t
    
    return Vector((x_out, y_out, z)), Vector((x_in, y_in, z))

def get_base_floor_point(t):
    """
    Returns ground-level outer flared base point (Z=0) with extra outward bow.
    """
    flare_factor = (1.0 - t) ** 1.8
    angle = TOTAL_ANGLE * t
    r_out = R_OUTER_BOTTOM * 1.1 + 0.8 * flare_factor
    sweep_x = 1.8 * flare_factor
    sweep_y = -1.0 * (1.0 - t)
    
    x = r_out * math.cos(angle) + sweep_x
    y = r_out * math.sin(angle) + sweep_y
    return Vector((x, y, 0.0))

# ==========================================
# MESH GENERATORS
# ==========================================

def build_swept_base():
    """Generates the dramatic solid outward-bowing staircase base / apron."""
    mesh = bpy.data.meshes.new("Staircase_Base_Mesh")
    obj = bpy.data.objects.new("Staircase_Base", mesh)
    bpy.context.collection.objects.link(obj)
    
    bm = bmesh.new()
    
    SAMPLES = 80
    slices = []
    
    for i in range(SAMPLES + 1):
        t = i / SAMPLES
        out_top, in_top = evaluate_stair_curve(t)
        out_bot = get_base_floor_point(t)
        in_bot = Vector((in_top.x, in_top.y, 0.0)) # Drop straight to floor on inside
        
        # Add 4 ring vertices for this slice
        v_in_bot = bm.verts.new(in_bot)
        v_out_bot = bm.verts.new(out_bot)
        v_out_top = bm.verts.new(out_top)
        v_in_top = bm.verts.new(in_top)
        
        slices.append([v_in_bot, v_out_bot, v_out_top, v_in_top])
        
    bm.verts.ensure_lookup_table()
    
    # Connect slices with quad faces
    for i in range(SAMPLES):
        s0 = slices[i]
        s1 = slices[i + 1]
        
        # Floor face
        bm.faces.new([s0[0], s1[0], s1[1], s0[1]])
        # Outer flared wall face
        bm.faces.new([s0[1], s1[1], s1[2], s0[2]])
        # Top step interface face
        bm.faces.new([s0[2], s1[2], s1[3], s0[3]])
        # Inner wall face
        bm.faces.new([s0[3], s1[3], s1[0], s0[0]])

    # End caps (bottom start and top end)
    bm.faces.new([slices[0][0], slices[0][1], slices[0][2], slices[0][3]])
    bm.faces.new([slices[-1][3], slices[-1][2], slices[-1][1], slices[-1][0]])

    bm.to_mesh(mesh)
    bm.free()
    
    # Smooth shading
    for poly in mesh.polygons:
        poly.use_smooth = True
        
    return obj

def build_treads():
    """Builds individual overhanging steps (treads and risers)."""
    mesh = bpy.data.meshes.new("Treads_Mesh")
    obj = bpy.data.objects.new("Staircase_Treads", mesh)
    bpy.context.collection.objects.link(obj)
    
    bm = bmesh.new()
    
    TREAD_THICKNESS = 0.05
    NOSING_OVERHANG = 0.04
    
    for i in range(NUM_STEPS):
        t0 = i / NUM_STEPS
        t1 = (i + 1) / NUM_STEPS
        
        z_tread = (i + 1) * (TOTAL_HEIGHT / NUM_STEPS)
        
        # Sample positions for step edges
        out0, in0 = evaluate_stair_curve(t0)
        out1, in1 = evaluate_stair_curve(t1)
        
        # Overhang extension direction (tangential)
        tangent0 = (out1 - out0).normalized()
        tangent0.z = 0
        
        # Extend front edge slightly for nosing overhang
        out0_nos = out0 - tangent0 * NOSING_OVERHANG + (out0 - in0).normalized() * 0.02
        in0_nos = in0 - tangent0 * NOSING_OVERHANG - (out0 - in0).normalized() * 0.02
        
        # Upper points of tread
        v_in0_top = bm.verts.new(Vector((in0_nos.x, in0_nos.y, z_tread)))
        v_out0_top = bm.verts.new(Vector((out0_nos.x, out0_nos.y, z_tread)))
        v_out1_top = bm.verts.new(Vector((out1.x, out1.y, z_tread)))
        v_in1_top = bm.verts.new(Vector((in1.x, in1.y, z_tread)))
        
        # Lower points of tread
        z_bot = z_tread - TREAD_THICKNESS
        v_in0_bot = bm.verts.new(Vector((in0_nos.x, in0_nos.y, z_bot)))
        v_out0_bot = bm.verts.new(Vector((out0_nos.x, out0_nos.y, z_bot)))
        v_out1_bot = bm.verts.new(Vector((out1.x, out1.y, z_bot)))
        v_in1_bot = bm.verts.new(Vector((in1.x, in1.y, z_bot)))
        
        # Quad faces for 3D tread block
        # Top
        bm.faces.new([v_in0_top, v_out0_top, v_out1_top, v_in1_top])
        # Bottom
        bm.faces.new([v_in1_bot, v_out1_bot, v_out0_bot, v_in0_bot])
        # Front nosing
        bm.faces.new([v_in0_bot, v_out0_bot, v_out0_top, v_in0_top])
        # Back
        bm.faces.new([v_out1_bot, v_in1_bot, v_in1_top, v_out1_top])
        # Outer side
        bm.faces.new([v_out0_bot, v_out1_bot, v_out1_top, v_out0_top])
        # Inner side
        bm.faces.new([v_in1_bot, v_in0_bot, v_in0_top, v_in1_top])
        
        # Vertical Riser Panel under tread
        z_riser_bottom = i * (TOTAL_HEIGHT / NUM_STEPS)
        v_r_in_top = bm.verts.new(Vector((in0.x, in0.y, z_bot)))
        v_r_out_top = bm.verts.new(Vector((out0.x, out0.y, z_bot)))
        v_r_out_bot = bm.verts.new(Vector((out0.x, out0.y, z_riser_bottom)))
        v_r_in_bot = bm.verts.new(Vector((in0.x, in0.y, z_riser_bottom)))
        
        bm.faces.new([v_r_in_bot, v_r_out_bot, v_r_out_top, v_r_in_top])

    bm.to_mesh(mesh)
    bm.free()
    
    # Add Bevel Modifier for elegant rounded nosing
    bevel_mod = obj.modifiers.new(name="Tread_Bevel", type='BEVEL')
    bevel_mod.width = 0.008
    bevel_mod.segments = 3
    
    return obj

def build_turned_baluster_mesh():
    """Generates a detailed lathed spindle geometry for balusters."""
    mesh = bpy.data.meshes.new("Baluster_Template_Mesh")
    bm = bmesh.new()
    
    # Radial profile definition (z, radius)
    profile = [
        (0.00, 0.022),
        (0.12, 0.022),
        (0.14, 0.015),
        (0.17, 0.024),
        (0.25, 0.014),
        (0.40, 0.026),  # Central decorative urn bulge
        (0.55, 0.014),
        (0.68, 0.022),
        (0.72, 0.015),
        (0.85, 0.018),
        (0.95, 0.022),
    ]
    
    RADIAL_SEGS = 12
    rings = []
    
    for z, r in profile:
        ring = []
        for i in range(RADIAL_SEGS):
            angle = i * (2.0 * math.pi / RADIAL_SEGS)
            x = r * math.cos(angle)
            y = r * math.sin(angle)
            ring.append(bm.verts.new(Vector((x, y, z))))
        rings.append(ring)
        
    for i in range(len(rings) - 1):
        r0 = rings[i]
        r1 = rings[i + 1]
        for j in range(RADIAL_SEGS):
            j_next = (j + 1) % RADIAL_SEGS
            bm.faces.new([r0[j], r0[j_next], r1[j_next], r1[j]])
            
    # Bottom & top caps
    bm.faces.new(rings[0])
    bm.faces.new(list(reversed(rings[-1])))
    
    bm.to_mesh(mesh)
    bm.free()
    
    for poly in mesh.polygons:
        poly.use_smooth = True
        
    return mesh

def build_balustrade_and_handrails():
    """Generates the handrails, balusters, and newel posts."""
    RAIL_HEIGHT = 0.92
    
    # Create curve data for inner and outer handrails
    outer_points = []
    inner_points = []
    
    SAMPLES = 60
    for i in range(SAMPLES + 1):
        t = i / SAMPLES
        out_p, in_p = evaluate_stair_curve(t)
        outer_points.append(out_p + Vector((0, 0, RAIL_HEIGHT)))
        inner_points.append(in_p + Vector((0, 0, RAIL_HEIGHT)))
        
    # Helper to construct sweeping tube mesh from points
    def create_swept_rail(name, points, radius):
        curve_data = bpy.data.curves.new(name, type='CURVE')
        curve_data.dimensions = '3D'
        curve_data.bevel_depth = radius
        curve_data.bevel_resolution = 6
        curve_data.use_fill_caps = True

        polyline = curve_data.splines.new('BEZIER')
        polyline.bezier_points.add(len(points) - 1)
        for i, p in enumerate(points):
            bp = polyline.bezier_points[i]
            bp.co = p
            bp.handle_left_type = 'AUTO'
            bp.handle_right_type = 'AUTO'

        obj = bpy.data.objects.new(name, curve_data)
        bpy.context.collection.objects.link(obj)
        return obj

    # Outer and Inner Handrails
    create_swept_rail("Outer_Handrail", outer_points, 0.038)
    create_swept_rail("Inner_Handrail", inner_points, 0.032)
    
    # Build Balusters along the steps
    baluster_mesh = build_turned_baluster_mesh()
    
    baluster_container = bpy.data.objects.new("Balusters_Group", None)
    bpy.context.collection.objects.link(baluster_container)

    for i in range(NUM_STEPS):
        # 2 balusters per step on outer edge, 1 on inner edge
        t_samples_outer = [ (i + 0.3) / NUM_STEPS, (i + 0.7) / NUM_STEPS ]
        t_samples_inner = [ (i + 0.5) / NUM_STEPS ]
        
        # Outer balusters
        for t_val in t_samples_outer:
            out_p, _ = evaluate_stair_curve(t_val)
            z_tread = (i + 1) * (TOTAL_HEIGHT / NUM_STEPS)
            base_pos = Vector((out_p.x, out_p.y, z_tread))
            
            # Slightly inset from outer edge
            dir_in = (evaluate_stair_curve(t_val)[1] - out_p).normalized()
            base_pos += dir_in * 0.08
            
            inst = bpy.data.objects.new(f"Baluster_Out_{i}", baluster_mesh)
            inst.location = base_pos
            inst.scale = Vector((1.0, 1.0, (RAIL_HEIGHT - 0.05) / 0.95))
            inst.parent = baluster_container
            bpy.context.collection.objects.link(inst)

        # Inner balusters
        for t_val in t_samples_inner:
            _, in_p = evaluate_stair_curve(t_val)
            z_tread = (i + 1) * (TOTAL_HEIGHT / NUM_STEPS)
            base_pos = Vector((in_p.x, in_p.y, z_tread))
            
            dir_out = (evaluate_stair_curve(t_val)[0] - in_p).normalized()
            base_pos += dir_out * 0.06
            
            inst = bpy.data.objects.new(f"Baluster_In_{i}", baluster_mesh)
            inst.location = base_pos
            inst.scale = Vector((0.85, 0.85, (RAIL_HEIGHT - 0.05) / 0.95))
            inst.parent = baluster_container
            bpy.context.collection.objects.link(inst)

def build_grand_newel_posts():
    """Generates impressive start posts (newels) at the base of the staircase."""
    mesh = bpy.data.meshes.new("Newel_Post_Mesh")
    obj = bpy.data.objects.new("Grand_Newel_Post", mesh)
    bpy.context.collection.objects.link(obj)
    
    bm = bmesh.new()
    
    # Lathed octagonal newel post with sphere top cap
    RADIAL_SEGS = 16
    HEIGHT = 1.15
    
    profile = [
        (0.00, 0.09),
        (0.20, 0.09),
        (0.23, 0.07),
        (0.40, 0.065),
        (0.75, 0.055),
        (0.85, 0.075),
        (0.95, 0.050),
        (1.00, 0.070),
    ]
    
    rings = []
    for z, r in profile:
        ring = []
        for i in range(RADIAL_SEGS):
            ang = i * (2.0 * math.pi / RADIAL_SEGS)
            ring.append(bm.verts.new(Vector((r * math.cos(ang), r * math.sin(ang), z))))
        rings.append(ring)
        
    for i in range(len(rings) - 1):
        r0 = rings[i]
        r1 = rings[i + 1]
        for j in range(RADIAL_SEGS):
            jn = (j + 1) % RADIAL_SEGS
            bm.faces.new([r0[j], r0[jn], r1[jn], r1[j]])
            
    bm.faces.new(rings[0])
    
    # Add sphere cap at top
    sphere_center = Vector((0, 0, HEIGHT))
    sphere_r = 0.08
    cap_rings = []
    SPHERE_RINGS = 8
    for i in range(1, SPHERE_RINGS):
        phi = (i / SPHERE_RINGS) * (math.pi / 2.0)
        z = HEIGHT + sphere_r * math.sin(phi)
        r = sphere_r * math.cos(phi)
        ring = []
        for j in range(RADIAL_SEGS):
            ang = j * (2.0 * math.pi / RADIAL_SEGS)
            ring.append(bm.verts.new(Vector((r * math.cos(ang), r * math.sin(ang), z))))
        cap_rings.append(ring)
        
    # Connect last profile ring to first cap ring
    r0 = rings[-1]
    r1 = cap_rings[0]
    for j in range(RADIAL_SEGS):
        jn = (j + 1) % RADIAL_SEGS
        bm.faces.new([r0[j], r0[jn], r1[jn], r1[j]])
        
    for i in range(len(cap_rings) - 1):
        r0 = cap_rings[i]
        r1 = cap_rings[i + 1]
        for j in range(RADIAL_SEGS):
            jn = (j + 1) % RADIAL_SEGS
            bm.faces.new([r0[j], r0[jn], r1[jn], r1[j]])
            
    top_v = bm.verts.new(Vector((0, 0, HEIGHT + sphere_r)))
    last_ring = cap_rings[-1]
    for j in range(RADIAL_SEGS):
        jn = (j + 1) % RADIAL_SEGS
        bm.faces.new([last_ring[j], last_ring[jn], top_v])

    bm.to_mesh(mesh)
    bm.free()
    
    for poly in mesh.polygons:
        poly.use_smooth = True
        
    # Position newel post at outer start curve (bottom floor)
    out_start, in_start = evaluate_stair_curve(0.0)
    obj.location = Vector((out_start.x + 0.05, out_start.y - 0.1, 0.0))
    
    return obj

# ==========================================
# MAIN EXECUTION
# ==========================================
def main():
    clear_scene()
    
    # Build staircase assembly
    base_obj = build_swept_base()
    treads_obj = build_treads()
    build_balustrade_and_handrails()
    newel_obj = build_grand_newel_posts()

    # Deselect all and focus origin
    bpy.ops.object.select_all(action='DESELECT')

main()
