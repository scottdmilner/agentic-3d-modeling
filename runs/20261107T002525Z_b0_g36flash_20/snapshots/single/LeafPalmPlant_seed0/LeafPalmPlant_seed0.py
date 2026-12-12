import bpy
import bmesh
import math
from mathutils import Vector, Matrix, Quaternion

def clear_scene():
    """Clear all existing objects from the scene."""
    if bpy.context.object and bpy.context.object.mode != 'OBJECT':
        bpy.ops.object.mode_set(mode='OBJECT')
    bpy.ops.object.select_all(action='SELECT')
    bpy.ops.object.delete(confirm=False)

def create_fan_blade_mesh(
    num_segments=30,
    max_angle_deg=115.0,
    inner_radius=0.06,
    center_length=1.0,
    split_ratio=0.35,
    fold_amplitude=0.038,
    radial_steps=16
):
    """Creates the palmate leaf blade with accordion folding and split outer segments."""
    bm = bmesh.new()
    max_angle = math.radians(max_angle_deg)
    
    # Store vertex grids per segment
    # Each segment has 3 longitudinal lines: Left, Center (Ridge), Right
    for k in range(num_segments):
        # Segment central angle
        t_seg = (k + 0.5) / num_segments
        angle_center = -max_angle + (k + 0.5) * (2.0 * max_angle / num_segments)
        
        # Outer length tapers towards the side edges of the fan
        angle_norm = (angle_center / max_angle)
        seg_length = center_length * (0.62 + 0.38 * math.cos(angle_norm * math.pi * 0.48))
        
        grid = [] # Stores (v_left, v_center, v_right) per radial step
        
        for m in range(radial_steps + 1):
            t_rad = m / radial_steps
            r = inner_radius + t_rad * (seg_length - inner_radius)
            
            # Segment width angle factor
            if t_rad <= split_ratio:
                w_factor = 1.0
            else:
                # Tapering to a sharp tip beyond split point
                t_split = (t_rad - split_ratio) / (1.0 - split_ratio)
                w_factor = math.pow(1.0 - t_split, 0.75)
            
            half_width_angle = (max_angle / num_segments) * w_factor
            
            angle_left = angle_center - half_width_angle
            angle_right = angle_center + half_width_angle
            
            # Base spatial position & leaf droop/cupping
            # Arching downwards towards tip and curving along fan width
            r_norm = r / center_length
            z_arch = -0.22 * math.pow(r_norm, 1.8) - 0.08 * (angle_norm ** 2) * r_norm
            
            # Fold height profile (zero at base, maximum in middle, tapering at tip)
            fold_h = fold_amplitude * math.sin(math.pi * math.pow(t_rad, 0.6))
            
            # Left point
            x_l = r * math.sin(angle_left)
            y_l = r * math.cos(angle_left)
            z_l = z_arch - fold_h * 0.45
            
            # Center ridge point (elevated crease)
            x_c = r * math.sin(angle_center)
            y_c = r * math.cos(angle_center)
            z_c = z_arch + fold_h * 0.65
            
            # Right point
            x_r = r * math.sin(angle_right)
            y_r = r * math.cos(angle_right)
            z_r = z_arch - fold_h * 0.45
            
            if m == radial_steps:
                # Collapse tip into a single point vertex
                v_tip = bm.verts.new((x_c, y_c, z_c))
                grid.append((v_tip, v_tip, v_tip))
            else:
                v_l = bm.verts.new((x_l, y_l, z_l))
                v_c = bm.verts.new((x_c, y_c, z_c))
                v_r = bm.verts.new((x_r, y_r, z_r))
                grid.append((v_l, v_c, v_r))
                
        # Create faces for segment k
        for m in range(radial_steps):
            v_l0, v_c0, v_r0 = grid[m]
            v_l1, v_c1, v_r1 = grid[m+1]
            
            if m == radial_steps - 1:
                # Triangular faces at the tip
                bm.faces.new((v_l0, v_c0, v_c1))
                bm.faces.new((v_c0, v_r0, v_c1))
            else:
                # Quad faces along segment body
                bm.faces.new((v_l0, v_c0, v_c1, v_l1))
                bm.faces.new((v_c0, v_r0, v_r1, v_c1))

    # Merge vertices in the fused region (where adjacent segment edges overlap)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=0.001)
    
    mesh = bpy.data.meshes.new("FanBladeMesh")
    bm.to_mesh(mesh)
    bm.free()
    return mesh

def create_hastula_mesh(inner_radius=0.06, height=0.045):
    """Creates the triangular hastula collar at the petiole-blade junction."""
    bm = bmesh.new()
    
    steps = 24
    verts_bottom = []
    verts_top = []
    
    # Collar ring base and hastula peak
    for i in range(steps):
        angle = -math.pi * 0.7 + (i / (steps - 1)) * (math.pi * 1.4)
        r = inner_radius * 0.95
        x = r * math.sin(angle)
        y = r * math.cos(angle)
        z = -0.015
        
        # Hastula crest raises to a central peak on top of the leaf
        peak_factor = math.pow(max(0.0, math.cos(angle * 1.2)), 2.5)
        z_top = z + 0.01 + peak_factor * height
        r_top = r * (1.0 - 0.2 * peak_factor)
        
        x_top = r_top * math.sin(angle)
        y_top = r_top * math.cos(angle)
        
        vb = bm.verts.new((x, y, z))
        vt = bm.verts.new((x_top, y_top, z_top))
        verts_bottom.append(vb)
        verts_top.append(vt)
        
    for i in range(steps - 1):
        bm.faces.new((verts_bottom[i], verts_bottom[i+1], verts_top[i+1], verts_top[i]))
        
    # Cap the top crest structure
    center_top = bm.verts.new((0, inner_radius * 0.3, height * 0.6))
    for i in range(steps - 1):
        bm.faces.new((verts_top[i], verts_top[i+1], center_top))

    mesh = bpy.data.meshes.new("HastulaMesh")
    bm.to_mesh(mesh)
    bm.free()
    return mesh

def create_petiole_mesh(length=1.1, radius=0.018, steps=32):
    """Creates the long, upright petiole stem with flattened top and lateral spines."""
    bm = bmesh.new()
    
    # Path coordinates along a natural curved stem arc
    path_points = []
    for i in range(steps + 1):
        t = i / steps
        # Graceful arc from bottom ground position up to origin (hastula junction)
        y = -length * (1.0 - t)
        z = -0.45 * math.pow(1.0 - t, 1.4) + 0.05 * math.sin(t * math.pi)
        x = 0.02 * math.sin(t * math.pi * 0.5)
        path_points.append(Vector((x, y, z)))
        
    # Generate cross-sections along path
    cross_sections = []
    cs_segments = 12
    
    for i, p in enumerate(path_points):
        # Determine local frame (tangent, normal, binormal)
        if i < steps:
            tangent = (path_points[i+1] - p).normalized()
        else:
            tangent = (p - path_points[i-1]).normalized()
            
        normal = Vector((0, 0, 1))
        binormal = tangent.cross(normal).normalized()
        up = binormal.cross(tangent).normalized()
        
        # Stem slightly tapers toward the top
        t = i / steps
        r_curr = radius * (1.15 - 0.3 * t)
        
        cs_verts = []
        for j in range(cs_segments):
            angle = j * (2.0 * math.pi / cs_segments)
            # D-shaped cross section: flattened top (up), convex bottom
            cos_a = math.cos(angle)
            sin_a = math.sin(angle)
            
            # Flatten upper side
            if sin_a > 0:
                sin_a *= 0.55
                
            offset = binormal * (cos_a * r_curr * 1.2) + up * (sin_a * r_curr * 0.9)
            v = bm.verts.new(p + offset)
            cs_verts.append(v)
            
        cross_sections.append((cs_verts, p, binormal, up, tangent, r_curr))
        
    # Connect cross-sections with quad faces
    for i in range(steps):
        ring1 = cross_sections[i][0]
        ring2 = cross_sections[i+1][0]
        for j in range(cs_segments):
            j_next = (j + 1) % cs_segments
            bm.faces.new((ring1[j], ring1[j_next], ring2[j_next], ring2[j]))

    # Add small triangular spines along the lateral edges of lower petiole
    for i in range(2, int(steps * 0.75), 2):
        cs_verts, p, binormal, up, tangent, r_curr = cross_sections[i]
        
        # Left and Right spine direction
        for side in [-1, 1]:
            spine_base = p + binormal * (side * r_curr * 1.15)
            spine_tip = spine_base + binormal * (side * 0.012) + tangent * 0.008 + up * 0.002
            spine_back = spine_base - tangent * 0.01
            
            v_b = bm.verts.new(spine_base)
            v_t = bm.verts.new(spine_tip)
            v_bk = bm.verts.new(spine_back)
            
            bm.faces.new((v_b, v_t, v_bk))

    mesh = bpy.data.meshes.new("PetioleMesh")
    bm.to_mesh(mesh)
    bm.free()
    return mesh

def build_fan_palm_leaf():
    clear_scene()
    
    # 1. Create component meshes
    blade_mesh = create_fan_blade_mesh()
    hastula_mesh = create_hastula_mesh()
    petiole_mesh = create_petiole_mesh()
    
    # 2. Instantiate objects
    blade_obj = bpy.data.objects.new("Blade", blade_mesh)
    hastula_obj = bpy.data.objects.new("Hastula", hastula_mesh)
    petiole_obj = bpy.data.objects.new("Petiole", petiole_mesh)
    
    # Link objects to collection
    col = bpy.context.collection
    col.objects.link(blade_obj)
    col.objects.link(hastula_obj)
    col.objects.link(petiole_obj)
    
    # 3. Join components into single unified Palm Leaf object
    bpy.ops.object.select_all(action='DESELECT')
    blade_obj.select_set(True)
    hastula_obj.select_set(True)
    petiole_obj.select_set(True)
    bpy.context.view_layer.objects.active = blade_obj
    bpy.ops.object.join()
    
    palm_leaf = bpy.context.active_object
    palm_leaf.name = "Fan_Palm_Leaf"
    
    # 4. Modifiers for realism
    # Thin solidify modifier to give leaf blade physical depth
    solidify = palm_leaf.modifiers.new(name="Solidify", type='SOLIDIFY')
    solidify.thickness = 0.0018
    solidify.offset = 0.0
    
    # Subdivision surface for organic smoothness
    subsurf = palm_leaf.modifiers.new(name="Subdivision", type='SUBSURF')
    subsurf.levels = 1
    subsurf.render_levels = 2
    
    # Smooth shading
    for poly in palm_leaf.data.polygons:
        poly.use_smooth = True
        
    # 5. Position and angle leaf gracefully at origin
    palm_leaf.rotation_euler = (math.radians(12), math.radians(0), math.radians(15))
    palm_leaf.location = Vector((0.0, 0.1, 0.1))
    
    # Apply transform so origin is clean
    bpy.ops.object.transform_apply(location=False, rotation=True, scale=True)

build_fan_palm_leaf()