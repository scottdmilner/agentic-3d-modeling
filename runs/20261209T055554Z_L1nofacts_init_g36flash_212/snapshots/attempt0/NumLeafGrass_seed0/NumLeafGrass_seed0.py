import bpy
import bmesh
import math
import random
from mathutils import Vector, Matrix, Euler

def clear_scene():
    """Clear all objects and materials from the current scene."""
    if bpy.context.active_object and bpy.context.active_object.mode != 'OBJECT':
        bpy.ops.object.mode_set(mode='OBJECT')
    
    bpy.ops.object.select_all(action='SELECT')
    bpy.ops.object.delete(use_global=False)
    
    for mat in bpy.data.materials:
        bpy.data.materials.remove(mat)
    for mesh in bpy.data.meshes:
        bpy.data.meshes.remove(mesh)

def create_dark_green_material():
    """Create a simple low-poly dark green material."""
    mat = bpy.data.materials.new(name="LowPoly_DarkGreen")
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    bsdf = nodes.get("Principled BSDF")
    
    if bsdf:
        # Dark green stylized color
        bsdf.inputs['Base Color'].default_value = (0.025, 0.14, 0.045, 1.0)
        bsdf.inputs['Roughness'].default_value = 0.55
        bsdf.inputs['Specular IOR Level'].default_value = 0.25
        
    return mat

def build_leaflet(bm, scale=1.0):
    """
    Constructs a low-poly heart-shaped clover leaflet.
    Returns the created vertices for further transformation if needed.
    """
    # 3D low-poly leaflet vertices with central fold
    raw_verts = [
        Vector((0.0, 0.0, 0.0)),        # 0: Base attachment point
        Vector((-0.16, 0.22, 0.04)),    # 1: Left lower edge
        Vector((-0.30, 0.52, 0.07)),    # 2: Left outer peak
        Vector((-0.18, 0.78, 0.05)),    # 3: Left top lobe tip
        Vector((0.0, 0.65, -0.02)),     # 4: Inner top notch (crease)
        Vector((0.18, 0.78, 0.05)),     # 5: Right top lobe tip
        Vector((0.30, 0.52, 0.07)),     # 6: Right outer peak
        Vector((0.16, 0.22, 0.04)),     # 7: Right lower edge
        Vector((0.0, 0.38, -0.03)),     # 8: Mid-rib lower crease
    ]
    
    scaled_verts = [v * scale for v in raw_verts]
    bm_verts = [bm.verts.new(v) for v in scaled_verts]
    
    # Define triangular faces for a clean faceted low-poly look
    faces_indices = [
        (0, 1, 8),
        (1, 2, 8),
        (2, 3, 8),
        (3, 4, 8),
        (0, 8, 7),
        (8, 7, 6),
        (8, 6, 5),
        (8, 5, 4),
    ]
    
    leaflet_faces = []
    for f_idx in faces_indices:
        face_v = [bm_verts[i] for i in f_idx]
        face = bm.faces.new(face_v)
        leaflet_faces.append(face)
        
    return bm_verts, leaflet_faces

def build_clover_head(bm, num_leaflets=3, head_scale=1.0, tilt_angle=0.15):
    """
    Generates a cluster of 3 or 4 leaflets arranged radially around a center point.
    """
    angle_step = (2.0 * math.pi) / num_leaflets
    
    for i in range(num_leaflets):
        base_angle = i * angle_step + random.uniform(-0.08, 0.08)
        
        # Slight natural variations per leaflet
        leaf_scale = head_scale * random.uniform(0.9, 1.1)
        droop = tilt_angle + random.uniform(-0.05, 0.05)
        roll = random.uniform(-0.08, 0.08)
        
        # Transform matrix: Rotate around Z (radial placement), tilt down X, minor roll Y
        rot_mat = Matrix.Rotation(base_angle, 4, 'Z') @ \
                  Matrix.Rotation(droop, 4, 'X') @ \
                  Matrix.Rotation(roll, 4, 'Y')
        
        # Create leaflet mesh
        v_group, f_group = build_leaflet(bm, scale=leaf_scale)
        
        # Apply transformation to the newly created leaflet vertices
        for v in v_group:
            v.co = rot_mat @ v.co

def build_curved_stem(bm, start_pos, end_pos, segments=8, radius_bottom=0.035, radius_top=0.02, curve_bend=None):
    """
    Generates a low-poly cylindrical stem along a smooth curve from start_pos to end_pos.
    """
    if curve_bend is None:
        curve_bend = Vector((random.uniform(-0.1, 0.1), random.uniform(-0.1, 0.1), 0.0))
        
    mid_pos = (start_pos + end_pos) * 0.5 + curve_bend
    
    # Quadratic Bezier curve points generator
    def get_point(t):
        return (1-t)**2 * start_pos + 2*(1-t)*t * mid_pos + t**2 * end_pos

    def get_tangent(t):
        return (2*(1-t)*(mid_pos - start_pos) + 2*t*(end_pos - mid_pos)).normalized()

    sides = 6  # Hexagonal low-poly stem cross-section
    ring_verts_all = []
    
    for i in range(segments + 1):
        t = i / float(segments)
        p = get_point(t)
        tangent = get_tangent(t)
        radius = radius_bottom * (1.0 - t) + radius_top * t
        
        # Orientation matrix aligned to tangent vector
        up = Vector((0, 0, 1))
        if abs(tangent.dot(up)) > 0.99:
            up = Vector((0, 1, 0))
        right = tangent.cross(up).normalized()
        normal = right.cross(tangent).normalized()
        
        rot_frame = Matrix([
            [right.x, normal.x, tangent.x],
            [right.y, normal.y, tangent.y],
            [right.z, normal.z, tangent.z]
        ])
        
        ring = []
        for s in range(sides):
            angle = (2.0 * math.pi * s) / sides
            local_p = Vector((math.cos(angle) * radius, math.sin(angle) * radius, 0.0))
            world_p = p + rot_frame @ local_p
            v = bm.verts.new(world_p)
            ring.append(v)
            
        ring_verts_all.append(ring)
        
    # Connect rings with low-poly quad faces
    for i in range(segments):
        r1 = ring_verts_all[i]
        r2 = ring_verts_all[i+1]
        for s in range(sides):
            s_next = (s + 1) % sides
            bm.faces.new([r1[s], r1[s_next], r2[s_next], r2[s]])

def generate_clover_plant():
    clear_scene()
    
    bm = bmesh.new()
    random.seed(42)  # Deterministic seed for reproducible crisp layout
    
    # Define main stem structures forming the plant cluster
    stem_configs = [
        # (end_position, leaf_count, scale, curve_offset)
        (Vector((0.0, 0.0, 1.60)), 3, 1.0, Vector((0.08, -0.05, 0.0))),
        (Vector((-0.45, 0.20, 1.35)), 3, 0.9, Vector((-0.15, 0.08, 0.0))),
        (Vector((0.40, 0.30, 1.45)), 4, 0.95, Vector((0.12, 0.10, 0.0))),  # 4-leaf clover!
        (Vector((-0.20, -0.45, 1.10)), 3, 0.8, Vector((-0.08, -0.15, 0.0))),
        (Vector((0.35, -0.35, 1.20)), 3, 0.85, Vector((0.15, -0.12, 0.0))),
        (Vector((0.05, 0.45, 0.95)), 3, 0.75, Vector((0.02, 0.18, 0.0))),
        (Vector((-0.35, -0.20, 0.70)), 3, 0.6, Vector((-0.10, -0.05, 0.0))),
    ]
    
    root_origin = Vector((0.0, 0.0, 0.0))
    
    for end_pos, leaf_count, scale, curve_bend in stem_configs:
        # Build curved low-poly stem
        build_curved_stem(
            bm, 
            start_pos=root_origin, 
            end_pos=end_pos, 
            segments=7, 
            radius_bottom=0.03 * scale, 
            radius_top=0.016 * scale, 
            curve_bend=curve_bend
        )
        
        # Create a temporary sub-bmesh for clover head to rotate & position it
        head_bm = bmesh.new()
        build_clover_head(head_bm, num_leaflets=leaf_count, head_scale=scale, tilt_angle=0.25)
        
        # Tilt head slightly outward based on position from center
        outward_dir = Vector((end_pos.x, end_pos.y, 0.0)).normalized()
        if outward_dir.length < 0.01:
            outward_dir = Vector((0, 1, 0))
            
        tilt_axis = Vector((-outward_dir.y, outward_dir.x, 0.0))
        tilt_amount = 0.2 + 0.15 * (end_pos.xy.length)
        
        rot_mat = Matrix.Rotation(tilt_amount, 4, tilt_axis) @ Matrix.Rotation(random.uniform(0, 6.28), 4, 'Z')
        
        for v in head_bm.verts:
            v.co = rot_mat @ v.co + end_pos
            
        # Merge head sub-mesh into main bmesh
        head_bm.to_mesh(bpy.data.meshes.new("temp"))
        bm.from_mesh(bpy.data.meshes.get("temp"))
        bpy.data.meshes.remove(bpy.data.meshes.get("temp"))
        head_bm.free()

    # Small base connection node (roots junction)
    bmesh.ops.create_icosphere(bm, subdivisions=1, radius=0.05, matrix=Matrix.Translation(root_origin))
    
    # Finalize Mesh Creation
    mesh = bpy.data.meshes.new("CloverPlant_Mesh")
    bm.to_mesh(mesh)
    bm.free()
    
    # Ensure strict low-poly flat shading across all faces
    for poly in mesh.polygons:
        poly.use_smooth = False
        
    plant_obj = bpy.data.objects.new("CloverPlant", mesh)
    bpy.context.collection.objects.link(plant_obj)
    
    # Assign material
    dark_green_mat = create_dark_green_material()
    plant_obj.data.materials.append(dark_green_mat)
    
    # Select and make active
    bpy.ops.object.select_all(action='DESELECT')
    plant_obj.select_set(True)
    bpy.context.view_layer.objects.active = plant_obj

generate_clover_plant()
