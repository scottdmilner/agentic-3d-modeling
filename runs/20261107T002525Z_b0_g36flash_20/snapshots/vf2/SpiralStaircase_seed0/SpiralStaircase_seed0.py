import bpy
import bmesh
import math
from mathutils import Vector, Matrix

def clear_scene():
    """Remove default objects from the scene."""
    bpy.ops.wm.read_factory_settings(use_empty=True)

def create_tread_mesh(r_in, r_out, angle_rad, thickness, collar_height):
    """
    Build a single detailed tread with an attached pole collar and lower support bracket.
    """
    bm = bmesh.new()

    arc_segments = 8
    
    # 1. Top profile vertices
    top_verts_inner = []
    top_verts_outer = []
    
    for i in range(arc_segments + 1):
        t = i / arc_segments
        a = t * angle_rad
        cos_a, sin_a = math.cos(a), math.sin(a)
        
        v_in = bm.verts.new((r_in * cos_a, r_in * sin_a, 0.0))
        v_out = bm.verts.new((r_out * cos_a, r_out * sin_a, 0.0))
        top_verts_inner.append(v_in)
        top_verts_outer.append(v_out)
        
    # Build top face grid/quads
    for i in range(arc_segments):
        bm.faces.new([
            top_verts_inner[i],
            top_verts_outer[i],
            top_verts_outer[i+1],
            top_verts_inner[i+1]
        ])
        
    # Extrude down for tread thickness
    top_faces = list(bm.faces)
    extruded = bmesh.ops.extrude_face_region(bm, geom=top_faces)
    translate_verts = [v for v in extruded['geom'] if isinstance(v, bmesh.types.BMVert)]
    bmesh.ops.translate(bm, vec=(0, 0, -thickness), verts=translate_verts)
    
    # 2. Add structural support collar wrapping around central post
    collar_r_out = r_in + 0.025
    collar_segments = 16
    c_verts_top = []
    c_verts_bot = []
    
    for i in range(collar_segments):
        a = (i / collar_segments) * (2.0 * math.pi)
        ca, sa = math.cos(a), math.sin(a)
        c_verts_top.append(bm.verts.new((collar_r_out * ca, collar_r_out * sa, -thickness)))
        c_verts_bot.append(bm.verts.new((collar_r_out * ca, collar_r_out * sa, -collar_height)))
        
    for i in range(collar_segments):
        ni = (i + 1) % collar_segments
        bm.faces.new([c_verts_top[i], c_verts_top[ni], c_verts_bot[ni], c_verts_bot[i]])
        
    # 3. Add decorative diagonal bracket under tread
    mid_angle = angle_rad * 0.5
    cos_m, sin_m = math.cos(mid_angle), math.sin(mid_angle)
    bracket_w = 0.02
    
    # Bracket vertices
    p1 = Vector((r_in * cos_m, r_in * sin_m, -thickness))
    p2 = Vector(((r_out * 0.65) * cos_m, (r_out * 0.65) * sin_m, -thickness))
    p3 = Vector((r_in * cos_m, r_in * sin_m, -collar_height * 0.85))
    
    perp = Vector((-sin_m, cos_m, 0.0)) * bracket_w
    
    bv0 = bm.verts.new(p1 - perp)
    bv1 = bm.verts.new(p1 + perp)
    bv2 = bm.verts.new(p2 + perp)
    bv3 = bm.verts.new(p2 - perp)
    
    bv4 = bm.verts.new(p3 - perp)
    bv5 = bm.verts.new(p3 + perp)
    
    # Bracket faces
    bm.faces.new([bv0, bv1, bv2, bv3]) # top
    bm.faces.new([bv0, bv3, bv4])       # side 1
    bm.faces.new([bv1, bv5, bv2])       # side 2
    bm.faces.new([bv3, bv2, bv5, bv4]) # hypotenuse
    bm.faces.new([bv0, bv4, bv5, bv1]) # back
    
    # Recalculate normals and cleanup
    bm.verts.ensure_lookup_table()
    bm.edges.ensure_lookup_table()
    bm.faces.ensure_lookup_table()
    bmesh.ops.reorient_faces(bm, faces=bm.faces)
    
    mesh = bpy.data.meshes.new("TreadMesh")
    bm.to_mesh(mesh)
    bm.free()
    return mesh

def create_baluster_mesh(height, radius=0.015):
    """Build a turned decorative vertical baluster."""
    bm = bmesh.new()
    segments = 12
    rings = 8
    
    # Profile height factors and radius multipliers
    profile = [
        (0.00, 1.3),
        (0.05, 1.4),
        (0.08, 1.0),
        (0.15, 0.7),
        (0.50, 0.6),
        (0.85, 0.7),
        (0.92, 1.0),
        (0.95, 1.4),
        (1.00, 1.2),
    ]
    
    ring_verts = []
    for h_factor, r_factor in profile:
        z = h_factor * height
        r = radius * r_factor
        current_ring = []
        for i in range(segments):
            a = (i / segments) * (2.0 * math.pi)
            v = bm.verts.new((r * math.cos(a), r * math.sin(a), z))
            current_ring.append(v)
        ring_verts.append(current_ring)
        
    for r in range(len(profile) - 1):
        for i in range(segments):
            ni = (i + 1) % segments
            v1 = ring_verts[r][i]
            v2 = ring_verts[r][ni]
            v3 = ring_verts[r+1][ni]
            v4 = ring_verts[r+1][i]
            bm.faces.new([v1, v2, v3, v4])
            
    bmesh.ops.reorient_faces(bm, faces=bm.faces)
    mesh = bpy.data.meshes.new("BalusterMesh")
    bm.to_mesh(mesh)
    bm.free()
    return mesh

def build_spiral_staircase():
    clear_scene()
    
    # --- Parameters ---
    num_steps = 32
    step_height = 0.18        # Height per step (m)
    step_angle_deg = 16.5     # Rotation per step (degrees)
    tread_angle_deg = 22.0    # Angular coverage of each tread (allows overlap)
    
    r_pole = 0.14             # Central pole radius
    r_outer = 1.35            # Outer radius of treads
    tread_thickness = 0.045   # Tread wood thickness
    handrail_height = 0.95    # Height of handrail above tread
    
    step_angle_rad = math.radians(step_angle_deg)
    tread_angle_rad = math.radians(tread_angle_deg)
    total_height = num_steps * step_height
    
    # Master collection of created objects to join at the end
    all_objects = []
    
    # 1. Central Pole
    bpy.ops.mesh.primitive_cylinder_add(
        radius=r_pole,
        depth=total_height + 0.6,
        location=(0, 0, (total_height + 0.6) / 2.0 - 0.2),
        vertices=32
    )
    pole_obj = bpy.context.active_object
    pole_obj.name = "CentralPole"
    all_objects.append(pole_obj)
    
    # Central Pole Base Cap (Decorative moulding)
    bpy.ops.mesh.primitive_cylinder_add(
        radius=r_pole + 0.08,
        depth=0.12,
        location=(0, 0, -0.14),
        vertices=32
    )
    all_objects.append(bpy.context.active_object)
    
    # Central Pole Top Finial Cap
    finial_z = total_height + 0.4
    bpy.ops.mesh.primitive_uv_sphere_add(
        radius=r_pole + 0.04,
        location=(0, 0, finial_z),
        segments=32,
        ring_count=16
    )
    all_objects.append(bpy.context.active_object)
    
    # 2. Master Tread and Baluster Meshes
    tread_mesh = create_tread_mesh(r_pole, r_outer, tread_angle_rad, tread_thickness, step_height)
    baluster_mesh = create_baluster_mesh(handrail_height, radius=0.016)
    
    # Handrail curve points
    handrail_pts = []
    
    # 3. Instantiate Treads and Balusters along helical path
    r_baluster = r_outer - 0.08
    
    for i in range(num_steps):
        angle = i * step_angle_rad
        z_pos = i * step_height
        
        rot_matrix = Matrix.Rotation(angle, 4, 'Z')
        trans_matrix = Matrix.Translation((0, 0, z_pos))
        transform_matrix = trans_matrix @ rot_matrix
        
        # Instantiate Tread
        tread_obj = bpy.data.objects.new(f"Tread_{i}", tread_mesh)
        tread_obj.matrix_world = transform_matrix
        bpy.context.collection.objects.link(tread_obj)
        all_objects.append(tread_obj)
        
        # Add 2 Balusters per tread for richness
        baluster_sub_angles = [0.25 * tread_angle_rad, 0.75 * tread_angle_rad]
        for b_idx, sub_a in enumerate(baluster_sub_angles):
            b_angle = angle + sub_a
            bx = r_baluster * math.cos(b_angle)
            by = r_baluster * math.sin(b_angle)
            bz = z_pos
            
            bal_obj = bpy.data.objects.new(f"Baluster_{i}_{b_idx}", baluster_mesh)
            bal_obj.location = (bx, by, bz)
            bpy.context.collection.objects.link(bal_obj)
            all_objects.append(bal_obj)
            
            # Record points for smooth continuous handrail
            handrail_pts.append((bx, by, bz + handrail_height, b_angle))

    # 4. Create Helical Handrail Curve
    curve_data = bpy.data.curves.new(name="HandrailCurve", type='CURVE')
    curve_data.dimensions = '3D'
    curve_data.fill_mode = 'FULL'
    curve_data.bevel_depth = 0.038
    curve_data.bevel_resolution = 6
    
    spline = curve_data.splines.new('BEZIER')
    spline.use_smooth = True
    spline.bezier_points.add(len(handrail_pts) - 1)
    
    # Total helical angle span and step vector
    total_rot = (num_steps - 1) * step_angle_rad
    helix_pitch = total_height / total_rot if total_rot > 0 else 1.0
    
    for i, (x, y, z, angle) in enumerate(handrail_pts):
        bp = spline.bezier_points[i]
        bp.co = Vector((x, y, z))
        
        # Tangent vector to helix: (-R*sin(a), R*cos(a), pitch)
        tangent = Vector((-r_baluster * math.sin(angle), r_baluster * math.cos(angle), helix_pitch * step_angle_rad * 0.5))
        tangent.normalize()
        
        # Scale handle length based on point spacing
        handle_len = (r_baluster * step_angle_rad * 0.5) / 3.0
        
        bp.handle_left = bp.co - tangent * handle_len
        bp.handle_right = bp.co + tangent * handle_len
        bp.handle_left_type = 'ALIGNED'
        bp.handle_right_type = 'ALIGNED'
        
    handrail_obj = bpy.data.objects.new("Handrail", curve_data)
    bpy.context.collection.objects.link(handrail_obj)
    
    # Convert Handrail curve to mesh so it can be combined
    bpy.context.view_layer.objects.active = handrail_obj
    handrail_obj.select_set(True)
    bpy.ops.object.convert(target='MESH')
    all_objects.append(handrail_obj)
    
    # 5. Join all components into a single elegant structure
    for obj in all_objects:
        obj.select_set(True)
    
    bpy.context.view_layer.objects.active = pole_obj
    bpy.ops.object.join()
    
    # Rename final joined object
    staircase = bpy.context.active_object
    staircase.name = "SpiralStaircase"
    
    # Smooth shading for organic/curved surfaces
    for poly in staircase.data.polygons:
        poly.use_smooth = True
        
    # Add a subtle Bevel Modifier for crisp architectural edges
    bevel_mod = staircase.modifiers.new(name="Bevel", type='BEVEL')
    bevel_mod.width = 0.003
    bevel_mod.segments = 2
    bevel_mod.limit_method = 'ANGLE'
    bevel_mod.angle_limit = math.radians(40)

    # Deselect all and leave only staircase selected
    bpy.ops.object.select_all(action='DESELECT')
    staircase.select_set(True)

if __name__ == "__main__":
    build_spiral_staircase()
