import bpy
import bmesh
import math
from mathutils import Vector, Euler

def clear_scene():
    """Clear default scene objects and reset 3D cursor."""
    if bpy.context.object and bpy.context.object.mode != 'OBJECT':
        bpy.ops.object.mode_set(mode='OBJECT')
    bpy.ops.object.select_all(action='SELECT')
    bpy.ops.object.delete(use_global=False)
    
    # Reset 3D cursor
    bpy.context.scene.cursor.location = (0, 0, 0)

def create_leg(name, location, r_top=0.032, r_bot=0.018, height=0.12, tilt_angle=0.08):
    """Create a sleek tapered leg angled slightly outward."""
    mesh = bpy.data.meshes.new(name)
    bm = bmesh.new()
    
    bmesh.ops.create_cone(
        bm,
        cap_ends=True,
        cap_tris=False,
        segments=16,
        radius1=r_bot,
        radius2=r_top,
        depth=height
    )
    
    # Offset so top center of leg is at (0, 0, 0)
    for v in bm.verts:
        v.co.z -= height / 2.0
        
    bm.to_mesh(mesh)
    bm.free()
    
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    
    # Tilt leg outward based on position sign
    tilt_x = tilt_angle if location[0] > 0 else (-tilt_angle if location[0] < 0 else 0.0)
    tilt_y = tilt_angle if location[1] > 0 else (-tilt_angle if location[1] < 0 else 0.0)
    
    obj.location = location
    obj.rotation_euler = Euler((tilt_y, -tilt_x, 0.0))
    
    bev = obj.modifiers.new(name="Bevel", type='BEVEL')
    bev.width = 0.003
    bev.segments = 2
    
    return obj

def create_base_box(name, location, size, bevel_width=0.03):
    """Create a plush base frame block."""
    mesh = bpy.data.meshes.new(name)
    bm = bmesh.new()
    
    dx, dy, dz = size
    bmesh.ops.create_cube(bm, size=1.0)
    
    for v in bm.verts:
        v.co.x *= dx
        v.co.y *= dy
        v.co.z *= dz
        
    bmesh.ops.subdivide_edges(bm, edges=bm.edges[:], cuts=2, use_grid_fill=True)
    
    # Subtle crown expansion in center
    hx, hy, hz = dx / 2.0, dy / 2.0, dz / 2.0
    for v in bm.verts:
        nx = v.co.x / hx
        ny = v.co.y / hy
        nz = v.co.z / hz
        factor = (1.0 - nx**4) * (1.0 - ny**4) * (1.0 - nz**4)
        v.co += v.normal * (factor * 0.012)
        
    bm.to_mesh(mesh)
    bm.free()
    
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    obj.location = location
    
    bev = obj.modifiers.new(name="Bevel", type='BEVEL')
    bev.width = bevel_width
    bev.segments = 3
    
    sub = obj.modifiers.new(name="Subsurf", type='SUBSURF')
    sub.levels = 1
    sub.render_levels = 1
    
    return obj

def create_seat_cushion(name, location, size, puff=0.035):
    """Create a deep plush seat cushion with crown puffing."""
    mesh = bpy.data.meshes.new(name)
    bm = bmesh.new()
    
    dx, dy, dz = size
    bmesh.ops.create_cube(bm, size=1.0)
    
    for v in bm.verts:
        v.co.x *= dx
        v.co.y *= dy
        v.co.z *= dz
        
    bmesh.ops.subdivide_edges(bm, edges=bm.edges[:], cuts=4, use_grid_fill=True)
    
    hx, hy, hz = dx / 2.0, dy / 2.0, dz / 2.0
    for v in bm.verts:
        nx = v.co.x / hx
        ny = v.co.y / hy
        nz = v.co.z / hz
        
        # General cushion bulge
        factor = (1.0 - nx**4) * (1.0 - ny**4) * (1.0 - nz**4)
        v.co += v.normal * (factor * puff)
        
        # Extra upper crown swelling for realistic seat contour
        if nz > 0:
            v.co.z += (1.0 - nx**2) * (1.0 - ny**2) * (puff * 0.9)
            
    bm.to_mesh(mesh)
    bm.free()
    
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    obj.location = location
    
    bev = obj.modifiers.new(name="Bevel", type='BEVEL')
    bev.width = 0.04
    bev.segments = 3
    
    sub = obj.modifiers.new(name="Subsurf", type='SUBSURF')
    sub.levels = 2
    sub.render_levels = 2
    
    return obj

def create_backrest_segment(name, location, size, tilt_angle=-0.1, puff=0.03, seam_z=0.05):
    """Create a padded backrest segment with tufting seam fold and custom height."""
    mesh = bpy.data.meshes.new(name)
    bm = bmesh.new()
    
    dx, dy, dz = size
    bmesh.ops.create_cube(bm, size=1.0)
    
    for v in bm.verts:
        v.co.x *= dx
        v.co.y *= dy
        v.co.z *= dz
        
    bmesh.ops.subdivide_edges(bm, edges=bm.edges[:], cuts=4, use_grid_fill=True)
    
    hx, hy, hz = dx / 2.0, dy / 2.0, dz / 2.0
    for v in bm.verts:
        nx = v.co.x / hx
        ny = v.co.y / hy
        nz = v.co.z / hz
        
        # Bulge
        factor = (1.0 - nx**4) * (1.0 - ny**4) * (1.0 - nz**4)
        v.co += v.normal * (factor * puff)
        
        # Horizontal upholstered seam line indentation across front face
        if ny > 0.1:
            z_dist = abs(nz - seam_z)
            if z_dist < 0.4:
                indent = (1.0 - (z_dist / 0.4)**2) * 0.016 * (1.0 - nx**2)
                v.co.y -= indent
                
    bm.to_mesh(mesh)
    bm.free()
    
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    obj.location = location
    obj.rotation_euler = Euler((tilt_angle, 0.0, 0.0))
    
    bev = obj.modifiers.new(name="Bevel", type='BEVEL')
    bev.width = 0.038
    bev.segments = 3
    
    sub = obj.modifiers.new(name="Subsurf", type='SUBSURF')
    sub.levels = 2
    sub.render_levels = 2
    
    return obj

def create_armrest(name, location, size):
    """Create a solid padded armrest block."""
    mesh = bpy.data.meshes.new(name)
    bm = bmesh.new()
    
    dx, dy, dz = size
    bmesh.ops.create_cube(bm, size=1.0)
    
    for v in bm.verts:
        v.co.x *= dx
        v.co.y *= dy
        v.co.z *= dz
        
    bmesh.ops.subdivide_edges(bm, edges=bm.edges[:], cuts=3, use_grid_fill=True)
    
    hx, hy, hz = dx / 2.0, dy / 2.0, dz / 2.0
    for v in bm.verts:
        nx = v.co.x / hx
        ny = v.co.y / hy
        nz = v.co.z / hz
        
        # Plump top inner/outer edges
        factor = (1.0 - nx**4) * (1.0 - ny**4) * (1.0 - nz**4)
        v.co += v.normal * (factor * 0.02)
        if nz > 0:
            v.co.z += (1.0 - ny**2) * 0.015
            
    bm.to_mesh(mesh)
    bm.free()
    
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    obj.location = location
    
    bev = obj.modifiers.new(name="Bevel", type='BEVEL')
    bev.width = 0.045
    bev.segments = 3
    
    sub = obj.modifiers.new(name="Subsurf", type='SUBSURF')
    sub.levels = 2
    sub.render_levels = 2
    
    return obj

def create_pillow(name, location, rotation, size=(0.42, 0.42, 0.15)):
    """Create an accent throw pillow."""
    mesh = bpy.data.meshes.new(name)
    bm = bmesh.new()
    
    dx, dy, dz = size
    bmesh.ops.create_cube(bm, size=1.0)
    
    for v in bm.verts:
        v.co.x *= dx
        v.co.y *= dy
        v.co.z *= dz
        
    bmesh.ops.subdivide_edges(bm, edges=bm.edges[:], cuts=4, use_grid_fill=True)
    
    hx, hy, hz = dx / 2.0, dy / 2.0, dz / 2.0
    for v in bm.verts:
        nx = v.co.x / hx
        ny = v.co.y / hy
        nz = v.co.z / hz
        
        # Center swell
        dist_sq = nx**2 + ny**2
        swell = max(0.0, 1.0 - dist_sq * 0.6)
        if abs(nz) > 0.2:
            v.co.z += (1.0 if nz > 0 else -1.0) * swell * 0.035
            
        # Pinch corners
        corner = (abs(nx) * abs(ny))**2
        v.co.z *= (1.0 - corner * 0.45)
        
    bm.to_mesh(mesh)
    bm.free()
    
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    obj.location = location
    obj.rotation_euler = Euler((math.radians(rotation[0]), math.radians(rotation[1]), math.radians(rotation[2])))
    
    bev = obj.modifiers.new(name="Bevel", type='BEVEL')
    bev.width = 0.02
    bev.segments = 3
    
    sub = obj.modifiers.new(name="Subsurf", type='SUBSURF')
    sub.levels = 2
    sub.render_levels = 2
    
    return obj

def generate_sectional_sofa():
    """Build complete L-shaped sectional sofa with varying backrest heights."""
    clear_scene()
    
    objects_list = []
    
    # -------------------------------------------------------------------------
    # 1. LEGS (Z: 0.0 to 0.12)
    # -------------------------------------------------------------------------
    leg_coords = [
        (-1.42, 1.25),   # Chaise front left
        (-0.52, 1.25),   # Chaise front right
        (-1.42, 0.40),   # Chaise mid left
        (-1.42, -0.42),  # Main back left
        (-0.52, -0.42),  # Chaise inner corner back
        (0.45, -0.42),   # Main back center
        (1.42, -0.42),   # Main back right
        (0.45, 0.40),    # Main front center
        (1.42, 0.40),    # Main front right
    ]
    
    for i, (lx, ly) in enumerate(leg_coords):
        leg = create_leg(f"Leg_{i+1}", location=(lx, ly, 0.12), r_top=0.03, r_bot=0.018, height=0.12)
        objects_list.append(leg)
        
    # -------------------------------------------------------------------------
    # 2. BASE FRAMES (Z: 0.12 to 0.28)
    # -------------------------------------------------------------------------
    # Main section base (X: -0.5 to 1.45, Y: -0.45 to 0.45)
    base_main = create_base_box("Base_Main", location=(0.475, 0.0, 0.20), size=(1.95, 0.90, 0.16))
    objects_list.append(base_main)
    
    # Chaise lounge base (X: -1.45 to -0.5, Y: -0.45 to 1.30)
    base_chaise = create_base_box("Base_Chaise", location=(-0.975, 0.425, 0.20), size=(0.95, 1.75, 0.16))
    objects_list.append(base_chaise)

    # -------------------------------------------------------------------------
    # 3. SEAT CUSHIONS (Z: 0.28 to 0.46)
    # -------------------------------------------------------------------------
    # Chaise Lounge seat cushion (Extended long cushion on left side)
    cushion_chaise = create_seat_cushion(
        "Cushion_Chaise",
        location=(-0.975, 0.35, 0.37),
        size=(0.90, 1.60, 0.18),
        puff=0.038
    )
    objects_list.append(cushion_chaise)
    
    # Main Section seat cushions (3 deep cushions)
    cushion_m1 = create_seat_cushion("Cushion_Main_1", location=(-0.20, -0.02, 0.37), size=(0.60, 0.82, 0.18))
    cushion_m2 = create_seat_cushion("Cushion_Main_2", location=(0.42, -0.02, 0.37), size=(0.60, 0.82, 0.18))
    cushion_m3 = create_seat_cushion("Cushion_Main_3", location=(1.04, -0.02, 0.37), size=(0.60, 0.82, 0.18))
    objects_list.extend([cushion_m1, cushion_m2, cushion_m3])

    # -------------------------------------------------------------------------
    # 4. SOLID ARMRESTS (On outer ends)
    # -------------------------------------------------------------------------
    # Left Armrest (Outer side of chaise lounge)
    arm_left = create_armrest("Armrest_Left", location=(-1.48, 0.425, 0.47), size=(0.18, 1.75, 0.38))
    # Right Armrest (Outer side of main section)
    arm_right = create_armrest("Armrest_Right", location=(1.43, -0.02, 0.47), size=(0.18, 0.86, 0.38))
    objects_list.extend([arm_left, arm_right])

    # -------------------------------------------------------------------------
    # 5. PADDED BACKREST SEGMENTS OF VARYING HEIGHTS
    # -------------------------------------------------------------------------
    # Backrest 1 (Chaise back left): High height (Top Z ~ 0.89m)
    back_1 = create_backrest_segment(
        "Backrest_Segment_1",
        location=(-0.975, -0.36, 0.63),
        size=(0.90, 0.22, 0.52),
        tilt_angle=-0.11,
        puff=0.032,
        seam_z=0.05
    )
    
    # Backrest 2 (Main left): Lower medium height (Top Z ~ 0.79m)
    back_2 = create_backrest_segment(
        "Backrest_Segment_2",
        location=(-0.20, -0.36, 0.58),
        size=(0.60, 0.22, 0.42),
        tilt_angle=-0.10,
        puff=0.028,
        seam_z=0.0
    )
    
    # Backrest 3 (Main middle): Extra tall plush height (Top Z ~ 0.94m)
    back_3 = create_backrest_segment(
        "Backrest_Segment_3",
        location=(0.42, -0.36, 0.655),
        size=(0.60, 0.22, 0.57),
        tilt_angle=-0.09,
        puff=0.035,
        seam_z=0.10
    )
    
    # Backrest 4 (Main right): Medium height (Top Z ~ 0.84m)
    back_4 = create_backrest_segment(
        "Backrest_Segment_4",
        location=(1.04, -0.36, 0.605),
        size=(0.60, 0.22, 0.47),
        tilt_angle=-0.10,
        puff=0.030,
        seam_z=0.02
    )
    
    objects_list.extend([back_1, back_2, back_3, back_4])

    # -------------------------------------------------------------------------
    # 6. ACCENT THROW PILLOWS
    # -------------------------------------------------------------------------
    pillow_1 = create_pillow("Pillow_Chaise_Corner", location=(-1.25, 0.15, 0.54), rotation=(18, 15, -25))
    pillow_2 = create_pillow("Pillow_Main_Right", location=(1.20, -0.12, 0.53), rotation=(14, -18, 20))
    pillow_3 = create_pillow("Pillow_Main_Mid", location=(0.10, -0.22, 0.53), rotation=(12, 5, -8))
    objects_list.extend([pillow_1, pillow_2, pillow_3])

    # -------------------------------------------------------------------------
    # 7. EVALUATE & MERGE INTO A SINGLE UNIFIED OBJECT AT ORIGIN
    # -------------------------------------------------------------------------
    bpy.context.view_layer.update()
    dg = bpy.context.evaluated_depsgraph_get()
    
    final_bm = bmesh.new()
    
    for obj in objects_list:
        eval_obj = obj.evaluated_get(dg)
        temp_mesh = bpy.data.meshes.new_from_object(eval_obj)
        temp_mesh.transform(obj.matrix_world)
        final_bm.from_mesh(temp_mesh)
        bpy.data.meshes.remove(temp_mesh)
        
    # Unlink individual procedural sub-objects
    for obj in objects_list:
        bpy.data.objects.remove(obj, do_unlink=True)
        
    # Create final unified mesh object
    sectional_mesh = bpy.data.meshes.new("Sectional_Sofa_Mesh")
    final_bm.to_mesh(sectional_mesh)
    final_bm.free()
    
    sectional_obj = bpy.data.objects.new("Sectional_Sofa", sectional_mesh)
    bpy.context.collection.objects.link(sectional_obj)
    
    # Active object selection
    bpy.context.view_layer.objects.active = sectional_obj
    sectional_obj.select_set(True)
    
    # Apply smooth shading and ensure normals update
    bpy.ops.object.shade_smooth()
    sectional_mesh.update()

if __name__ == "__main__":
    generate_sectional_sofa()
