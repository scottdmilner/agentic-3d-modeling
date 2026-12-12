import bpy
import bmesh
import math
from mathutils import Vector, Matrix

def clear_scene():
    """Removes default objects from the scene."""
    if bpy.context.active_object and bpy.context.active_object.mode != 'OBJECT':
        bpy.ops.object.mode_set(mode='OBJECT')
    bpy.ops.object.select_all(action='SELECT')
    bpy.ops.object.delete(confirm=False)

def create_baluster_template(height, base_radius=0.018):
    """Creates a turned decorative baluster mesh template."""
    bm = bmesh.new()
    
    # Profile points along Z axis (height factor, radius factor)
    profile_spec = [
        (0.00, 1.0),
        (0.05, 1.0),
        (0.08, 1.3),
        (0.12, 0.9),
        (0.20, 0.7),
        (0.35, 1.4),
        (0.40, 1.5),
        (0.45, 1.4),
        (0.60, 0.7),
        (0.75, 1.2),
        (0.80, 1.2),
        (0.85, 0.8),
        (0.95, 0.9),
        (1.00, 0.7),
    ]
    
    segments = 10
    ring_verts = []
    
    for z_fac, r_fac in profile_spec:
        z = z_fac * height
        r = r_fac * base_radius
        ring = []
        for i in range(segments):
            angle = i * (2 * math.pi / segments)
            x = r * math.cos(angle)
            y = r * math.sin(angle)
            v = bm.verts.new((x, y, z))
            ring.append(v)
        ring_verts.append(ring)
        
    # Connect rings with quads
    for r in range(len(ring_verts) - 1):
        r1 = ring_verts[r]
        r2 = ring_verts[r+1]
        for i in range(segments):
            ni = (i + 1) % segments
            bm.faces.new([r1[i], r1[ni], r2[ni], r2[i]])
            
    # Cap bottom and top
    bm.faces.new(ring_verts[0])
    bm.faces.new(reversed(ring_verts[-1]))
    
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return bm

def build_spiral_staircase():
    clear_scene()
    
    # Structural Parameters
    NUM_STEPS = 30
    STEP_HEIGHT = 0.165         # Riser height (m)
    STEP_ANGLE_DEG = 19.0       # Angle per step (degrees)
    STEP_ANGLE = math.radians(STEP_ANGLE_DEG)
    
    POST_RADIUS = 0.12
    COLLAR_RADIUS = 0.15
    OUTER_RADIUS = 1.35
    TREAD_THICKNESS = 0.045
    
    HANDRAIL_HEIGHT = 0.92
    HANDRAIL_RADIUS = 0.035
    
    TOTAL_HEIGHT = NUM_STEPS * STEP_HEIGHT
    
    # -------------------------------------------------------------
    # 1. CENTRAL POST & DECORATIVE BASE / CAPITAL
    # -------------------------------------------------------------
    post_bm = bmesh.new()
    post_segments = 32
    
    # Central Column profile
    post_profile = [
        (-0.20, POST_RADIUS * 1.8),
        (-0.15, POST_RADIUS * 1.6),
        (-0.10, POST_RADIUS * 1.2),
        (0.00,  POST_RADIUS),
        (TOTAL_HEIGHT, POST_RADIUS),
        (TOTAL_HEIGHT + 0.10, POST_RADIUS * 1.3),
        (TOTAL_HEIGHT + 0.18, POST_RADIUS * 1.5),
        (TOTAL_HEIGHT + 0.25, POST_RADIUS * 0.4),
        (TOTAL_HEIGHT + 0.35, 0.0), # Top finial tip
    ]
    
    prev_ring = None
    for z, r in post_profile:
        if r == 0.0:
            # Tip vertex
            tip_v = post_bm.verts.new((0, 0, z))
            if prev_ring:
                for i in range(post_segments):
                    ni = (i + 1) % post_segments
                    post_bm.faces.new([prev_ring[i], prev_ring[ni], tip_v])
        else:
            ring = []
            for i in range(post_segments):
                angle = i * (2 * math.pi / post_segments)
                ring.append(post_bm.verts.new((r * math.cos(angle), r * math.sin(angle), z)))
            if prev_ring:
                for i in range(post_segments):
                    ni = (i + 1) % post_segments
                    post_bm.faces.new([prev_ring[i], prev_ring[ni], ring[ni], ring[i]])
            else:
                post_bm.faces.new(ring) # Bottom cap
            prev_ring = ring

    bmesh.ops.recalc_face_normals(post_bm, faces=post_bm.faces)
    
    post_mesh = bpy.data.meshes.new("CentralPostMesh")
    post_bm.to_mesh(post_mesh)
    post_bm.free()
    
    post_obj = bpy.data.objects.new("Central_Post", post_mesh)
    bpy.context.collection.objects.link(post_obj)

    # -------------------------------------------------------------
    # 2. TREADS & BRACKETS (COMBINED MESH)
    # -------------------------------------------------------------
    treads_bm = bmesh.new()
    
    # Arc subdivisions for tread sector
    radial_subdivs = 4
    arc_subdivs = 8
    
    # Overlap step slightly to close horizontal gap
    step_span_angle = STEP_ANGLE * 1.08
    
    for s in range(NUM_STEPS):
        z_base = s * STEP_HEIGHT
        rot_angle = s * STEP_ANGLE
        rot_mat = Matrix.Rotation(rot_angle, 4, 'Z')
        trans_mat = Matrix.Translation((0, 0, z_base))
        transform = trans_mat @ rot_mat
        
        # Build Single Tread Top/Bottom grids
        top_verts = []
        bot_verts = []
        
        for r_idx in range(radial_subdivs + 1):
            r_factor = r_idx / radial_subdivs
            r = COLLAR_RADIUS + r_factor * (OUTER_RADIUS - COLLAR_RADIUS)
            
            top_row = []
            bot_row = []
            for a_idx in range(arc_subdivs + 1):
                a_factor = a_idx / arc_subdivs
                angle = a_factor * step_span_angle
                
                x = r * math.cos(angle)
                y = r * math.sin(angle)
                
                v_top = treads_bm.verts.new(transform @ Vector((x, y, TREAD_THICKNESS)))
                v_bot = treads_bm.verts.new(transform @ Vector((x, y, 0.0)))
                
                top_row.append(v_top)
                bot_row.append(v_bot)
                
            top_verts.append(top_row)
            bot_verts.append(bot_row)
            
        # Create quads for Tread Body
        for r_idx in range(radial_subdivs):
            for a_idx in range(arc_subdivs):
                # Top Face
                treads_bm.faces.new([
                    top_verts[r_idx][a_idx],
                    top_verts[r_idx+1][a_idx],
                    top_verts[r_idx+1][a_idx+1],
                    top_verts[r_idx][a_idx+1]
                ])
                # Bottom Face
                treads_bm.faces.new([
                    bot_verts[r_idx][a_idx],
                    bot_verts[r_idx][a_idx+1],
                    bot_verts[r_idx+1][a_idx+1],
                    bot_verts[r_idx+1][a_idx]
                ])
                
        # Side Walls of Tread
        for a_idx in range(arc_subdivs):
            # Inner Arc Wall
            treads_bm.faces.new([
                top_verts[0][a_idx],
                top_verts[0][a_idx+1],
                bot_verts[0][a_idx+1],
                bot_verts[0][a_idx]
            ])
            # Outer Arc Wall (Nosing)
            treads_bm.faces.new([
                top_verts[-1][a_idx],
                bot_verts[-1][a_idx],
                bot_verts[-1][a_idx+1],
                top_verts[-1][a_idx+1]
            ])
            
        for r_idx in range(radial_subdivs):
            # Start Edge (Front)
            treads_bm.faces.new([
                top_verts[r_idx][0],
                bot_verts[r_idx][0],
                bot_verts[r_idx+1][0],
                top_verts[r_idx+1][0]
            ])
            # End Edge (Back)
            treads_bm.faces.new([
                top_verts[r_idx][-1],
                top_verts[r_idx+1][-1],
                bot_verts[r_idx+1][-1],
                bot_verts[r_idx][-1]
            ])

        # Collar Sleeve around Central Post
        collar_segments = 16
        c_top = []
        c_bot = []
        c_z_bottom = -STEP_HEIGHT + TREAD_THICKNESS
        
        for i in range(collar_segments):
            ca = i * (2 * math.pi / collar_segments)
            cx = COLLAR_RADIUS * math.cos(ca)
            cy = COLLAR_RADIUS * math.sin(ca)
            
            c_top.append(treads_bm.verts.new(transform @ Vector((cx, cy, TREAD_THICKNESS))))
            c_bot.append(treads_bm.verts.new(transform @ Vector((cx, cy, c_z_bottom))))
            
        for i in range(collar_segments):
            ni = (i + 1) % collar_segments
            treads_bm.faces.new([c_top[i], c_top[ni], c_bot[ni], c_bot[i]])
            
        # Decorative Support Bracket beneath Tread
        bracket_r_end = OUTER_RADIUS * 0.75
        bk_v0 = treads_bm.verts.new(transform @ Vector((COLLAR_RADIUS, 0.02, 0.0)))
        bk_v1 = treads_bm.verts.new(transform @ Vector((COLLAR_RADIUS, -0.02, 0.0)))
        bk_v2 = treads_bm.verts.new(transform @ Vector((bracket_r_end, 0.01, 0.0)))
        bk_v3 = treads_bm.verts.new(transform @ Vector((bracket_r_end, -0.01, 0.0)))
        
        bk_b0 = treads_bm.verts.new(transform @ Vector((COLLAR_RADIUS, 0.02, c_z_bottom + 0.03)))
        bk_b1 = treads_bm.verts.new(transform @ Vector((COLLAR_RADIUS, -0.02, c_z_bottom + 0.03)))
        
        treads_bm.faces.new([bk_v0, bk_v2, bk_v3, bk_v1]) # Top
        treads_bm.faces.new([bk_v0, bk_b0, bk_b1, bk_v1]) # Back
        treads_bm.faces.new([bk_v0, bk_v2, bk_b0])        # Side 1
        treads_bm.faces.new([bk_v1, bk_b1, bk_v3])        # Side 2
        treads_bm.faces.new([bk_v2, bk_v3, bk_b1, bk_b0]) # Bottom slope

    bmesh.ops.recalc_face_normals(treads_bm, faces=treads_bm.faces)
    
    treads_mesh = bpy.data.meshes.new("StairTreadsMesh")
    treads_bm.to_mesh(treads_mesh)
    treads_bm.free()
    
    treads_obj = bpy.data.objects.new("Stair_Treads", treads_mesh)
    bpy.context.collection.objects.link(treads_obj)

    # -------------------------------------------------------------
    # 3. BALUSTERS (VERTICAL SPINDLES)
    # -------------------------------------------------------------
    baluster_template_bm = create_baluster_template(HANDRAIL_HEIGHT)
    balusters_bm = bmesh.new()
    
    rail_offset_r = OUTER_RADIUS - 0.08
    
    for s in range(NUM_STEPS):
        # 2 balusters per tread for elegant density
        for b_idx in range(2):
            frac = (b_idx + 0.25) / 2.0
            rot_angle = (s + frac * 0.95) * STEP_ANGLE
            z_base = s * STEP_HEIGHT + TREAD_THICKNESS
            
            pos_x = rail_offset_r * math.cos(rot_angle)
            pos_y = rail_offset_r * math.sin(rot_angle)
            
            transform = Matrix.Translation((pos_x, pos_y, z_base))
            
            # Copy template vertices to main balusters mesh
            temp_verts = []
            for v in baluster_template_bm.verts:
                nv = balusters_bm.verts.new(transform @ v.co)
                temp_verts.append(nv)
                
            baluster_template_bm.verts.ensure_lookup_table()
            for f in baluster_template_bm.faces:
                fv = [temp_verts[v.index] for v in f.verts]
                balusters_bm.faces.new(fv)

    baluster_template_bm.free()
    bmesh.ops.recalc_face_normals(balusters_bm, faces=balusters_bm.faces)
    
    balusters_mesh = bpy.data.meshes.new("BalustersMesh")
    balusters_bm.to_mesh(balusters_mesh)
    balusters_bm.free()
    
    balusters_obj = bpy.data.objects.new("Balusters", balusters_mesh)
    bpy.context.collection.objects.link(balusters_obj)

    # -------------------------------------------------------------
    # 4. CONTINUOUS HELICAL HANDRAIL
    # -------------------------------------------------------------
    curve_data = bpy.data.curves.new("HandrailCurve", type='CURVE')
    curve_data.dimensions = '3D'
    curve_data.fill_mode = 'FULL'
    curve_data.bevel_depth = HANDRAIL_RADIUS
    curve_data.bevel_resolution = 6
    
    spline = curve_data.splines.new('POLY')
    
    # Generate fine path along the helix
    total_samples = NUM_STEPS * 8
    spline.points.add(total_samples - 1)
    
    for i in range(total_samples):
        t = i / (total_samples - 1)
        step_val = t * NUM_STEPS
        
        angle = step_val * STEP_ANGLE
        z = step_val * STEP_HEIGHT + TREAD_THICKNESS + HANDRAIL_HEIGHT
        
        x = rail_offset_r * math.cos(angle)
        y = rail_offset_r * math.sin(angle)
        
        spline.points[i].co = (x, y, z, 1.0)
        
    handrail_obj = bpy.data.objects.new("Handrail", curve_data)
    bpy.context.collection.objects.link(handrail_obj)
    
    # Convert Handrail curve to mesh for a unified clean visual output
    bpy.context.view_layer.objects.active = handrail_obj
    handrail_obj.select_set(True)
    bpy.ops.object.convert(target='MESH')
    handrail_obj.select_set(False)

    # -------------------------------------------------------------
    # 5. SMOOTH SHADING & CLEANUP
    # -------------------------------------------------------------
    for obj in [post_obj, treads_obj, balusters_obj, handrail_obj]:
        if obj and obj.type == 'MESH':
            mesh = obj.data
            for poly in mesh.polygons:
                poly.use_smooth = True

if __name__ == "__main__":
    build_spiral_staircase()
