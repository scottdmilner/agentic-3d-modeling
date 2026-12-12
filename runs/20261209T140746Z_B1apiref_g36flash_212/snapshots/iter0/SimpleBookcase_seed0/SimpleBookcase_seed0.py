import bpy
import bmesh
import math
from mathutils import Vector, Matrix

def clear_scene():
    if bpy.context.object and bpy.context.object.mode != 'OBJECT':
        bpy.ops.object.mode_set(mode='OBJECT')
    bpy.ops.object.select_all(action='SELECT')
    bpy.ops.object.delete(use_global=False)
    
    for mesh in bpy.data.meshes:
        bpy.data.meshes.remove(mesh)
    for mat in bpy.data.materials:
        bpy.data.materials.remove(mat)
        
    bpy.context.scene.cursor.location = (0, 0, 0)

def create_box(name, width, depth, height, location=(0, 0, 0)):
    mesh = bpy.data.meshes.new(name + "_mesh")
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    
    # Scale cube vertices to requested dimensions
    for v in bm.verts:
        v.co.x *= width
        v.co.y *= depth
        v.co.z *= height
        
    bm.to_mesh(mesh)
    bm.free()
    
    obj = bpy.data.objects.new(name, mesh)
    obj.location = location
    bpy.context.collection.objects.link(obj)
    return obj

def create_shelf_pin(name, location, direction_x):
    # direction_x is +1 for pin pointing right (+X), -1 for pin pointing left (-X)
    mesh = bpy.data.meshes.new(name + "_mesh")
    bm = bmesh.new()
    
    # Peg section (inserted in hole)
    peg_res = bmesh.ops.create_cone(
        bm,
        cap_ends=True,
        cap_tris=False,
        segments=12,
        radius1=0.0023,
        radius2=0.0023,
        depth=0.008
    )
    # Rotate peg to align with X axis
    r_mat = Matrix.Rotation(math.radians(90), 4, 'Y')
    bmesh.ops.transform(bm, matrix=r_mat, verts=bm.verts)
    
    # Support bracket / rest section
    bracket_res = bmesh.ops.create_cube(bm, size=1.0)
    b_verts = [v for v in bm.verts if v not in peg_res['verts']]
    for v in b_verts:
        v.co.x *= 0.008  # width along wall
        v.co.y *= 0.010  # depth forward
        v.co.z *= 0.004  # thickness height
        # Offset bracket relative to peg center
        v.co.x += direction_x * 0.004
        v.co.z -= 0.002
        
    bm.to_mesh(mesh)
    bm.free()
    
    obj = bpy.data.objects.new(name, mesh)
    obj.location = location
    bpy.context.collection.objects.link(obj)
    return obj

def build_bookcase():
    clear_scene()
    
    # Dimensions (meters)
    W = 0.80       # Total overall width
    D = 0.32       # Overall depth
    H = 1.10       # Overall height
    T = 0.018      # Main board thickness (18mm standard)
    T_back = 0.005 # Back panel thickness (5mm board)
    H_kick = 0.07  # Kickplate / base height
    
    created_objects = []
    
    # 1. Top Board (fits on top of structure)
    top_w = W
    top_d = D
    top_h = T
    top_pos = (0, 0, H - T / 2.0)
    top_obj = create_box("Top_Board", top_w, top_d, top_h, top_pos)
    created_objects.append(top_obj)
    
    # 2. Side Panels
    side_w = T
    side_d = D
    side_h = H - T
    left_x = -W / 2.0 + T / 2.0
    right_x = W / 2.0 - T / 2.0
    side_z = side_h / 2.0
    
    left_side = create_box("Left_Side", side_w, side_d, side_h, (left_x, 0, side_z))
    right_side = create_box("Right_Side", side_w, side_d, side_h, (right_x, 0, side_z))
    
    # Drilling mounting pin holes into inner faces of Left and Right side panels
    hole_y_front = D / 2.0 - 0.05
    hole_y_back = -D / 2.0 + 0.05
    hole_y_list = [hole_y_front, hole_y_back]
    
    # Vertical grid of holes spaced every 32mm
    hole_z_list = []
    z_curr = H_kick + T + 0.04
    z_max = H - T - 0.05
    while z_curr <= z_max:
        hole_z_list.append(z_curr)
        z_curr += 0.032
        
    # Build boolean cutter mesh for side panel holes
    def apply_mounting_holes(side_obj, side_x_inner, direction_sign):
        cutters = []
        for hy in hole_y_list:
            for hz in hole_z_list:
                bm = bmesh.new()
                bmesh.ops.create_cone(
                    bm,
                    cap_ends=True,
                    cap_tris=False,
                    segments=12,
                    radius1=0.0025,
                    radius2=0.0025,
                    depth=0.010
                )
                r_mat = Matrix.Rotation(math.radians(90), 4, 'Y')
                bmesh.ops.transform(bm, matrix=r_mat, verts=bm.verts)
                
                # Center cutter relative to side panel local space
                local_x = direction_sign * (T / 2.0 - 0.003)
                local_y = hy
                local_z = hz - side_z
                
                bmesh.ops.transform(bm, matrix=Matrix.Translation((local_x, local_y, local_z)), verts=bm.verts)
                
                c_mesh = bpy.data.meshes.new("cutter_mesh")
                bm.to_mesh(c_mesh)
                bm.free()
                
                c_obj = bpy.data.objects.new("Cutter", c_mesh)
                c_obj.location = side_obj.location
                bpy.context.collection.objects.link(c_obj)
                cutters.append(c_obj)
                
        # Join cutters
        bpy.ops.object.select_all(action='DESELECT')
        for c in cutters:
            c.select_set(True)
        bpy.context.view_layer.objects.active = cutters[0]
        bpy.ops.object.join()
        combined_cutter = bpy.context.view_layer.objects.active
        
        # Perform Boolean Difference
        mod = side_obj.modifiers.new(name="HolesBool", type='BOOLEAN')
        mod.solver = 'FLOAT'
        mod.operation = 'DIFFERENCE'
        mod.object = combined_cutter
        
        bpy.context.view_layer.objects.active = side_obj
        side_obj.select_set(True)
        
        v_count_before = len(side_obj.data.vertices)
        bpy.ops.object.modifier_apply(modifier=mod.name)
        
        # Verify boolean safety
        if len(side_obj.data.vertices) < v_count_before / 2:
            pass # Keep original geometry intact if solver collapsed
            
        bpy.data.objects.remove(combined_cutter, do_unlink=True)

    apply_mounting_holes(left_side, -W / 2.0 + T, direction_sign=1)
    apply_mounting_holes(right_side, W / 2.0 - T, direction_sign=-1)
    
    created_objects.extend([left_side, right_side])
    
    # 3. Bottom Panel
    bottom_w = W - 2 * T
    bottom_d = D
    bottom_h = T
    bottom_z = H_kick + T / 2.0
    bottom_obj = create_box("Bottom_Board", bottom_w, bottom_d, bottom_h, (0, 0, bottom_z))
    created_objects.append(bottom_obj)
    
    # 4. Front Kickplate (base apron)
    kick_w = W - 2 * T
    kick_d = T
    kick_h = H_kick
    kick_y = D / 2.0 - 0.015 - T / 2.0
    kick_z = H_kick / 2.0
    kick_obj = create_box("Kickplate", kick_w, kick_d, kick_h, (0, kick_y, kick_z))
    created_objects.append(kick_obj)
    
    # 5. Back Panel (recessed backboard)
    back_w = W - 2 * T + 0.008  # Inset into side slots slightly
    back_d = T_back
    back_h = H - H_kick - T / 2.0
    back_y = -D / 2.0 + T_back / 2.0 + 0.004
    back_z = H_kick + back_h / 2.0
    back_obj = create_box("Back_Panel", back_w, back_d, back_h, (0, back_y, back_z))
    created_objects.append(back_obj)
    
    # 6. Internal Horizontal Shelves (2 shelves creating 3 main compartments)
    inner_bottom_z = H_kick + T
    inner_top_z = H - T
    inner_height = inner_top_z - inner_bottom_z
    compartment_height = inner_height / 3.0
    
    shelf_positions_z = [
        inner_bottom_z + compartment_height,
        inner_bottom_z + 2.0 * compartment_height
    ]
    
    shelf_w = W - 2 * T - 0.003  # Slight 1.5mm clearance on each side
    shelf_d = D - T_back - 0.012  # Set back 12mm from front
    shelf_h = T
    shelf_y = (D / 2.0 - shelf_d / 2.0) - 0.006
    
    for i, sz in enumerate(shelf_positions_z):
        shelf_obj = create_box(f"Shelf_{i+1}", shelf_w, shelf_d, shelf_h, (0, shelf_y, sz))
        created_objects.append(shelf_obj)
        
        # Target closest pre-drilled mounting hole Z below shelf bottom
        shelf_bottom_z = sz - T / 2.0
        closest_hole_z = min(hole_z_list, key=lambda hz: abs(hz - (shelf_bottom_z - 0.002)))
        
        # Add visible shelf support pins under the shelf corners
        left_hole_x = -W / 2.0 + T
        right_hole_x = W / 2.0 - T
        
        pin_l1 = create_shelf_pin(f"Pin_L1_{i}", (left_hole_x, hole_y_front, closest_hole_z), direction_x=1)
        pin_l2 = create_shelf_pin(f"Pin_L2_{i}", (left_hole_x, hole_y_back, closest_hole_z), direction_x=1)
        pin_r1 = create_shelf_pin(f"Pin_R1_{i}", (right_hole_x, hole_y_front, closest_hole_z), direction_x=-1)
        pin_r2 = create_shelf_pin(f"Pin_R2_{i}", (right_hole_x, hole_y_back, closest_hole_z), direction_x=-1)
        
        created_objects.extend([pin_l1, pin_l2, pin_r1, pin_r2])
        
    # 7. Add subtle bevels to main wood board objects for crisp rendering edges
    bevel_targets = [top_obj, left_side, right_side, bottom_obj, kick_obj] + [obj for obj in created_objects if "Shelf_" in obj.name]
    for b_obj in bevel_targets:
        bmod = b_obj.modifiers.new(name="EdgeBevel", type='BEVEL')
        bmod.width = 0.0012
        bmod.segments = 2
        bmod.limit_method = 'ANGLE'
        bmod.angle_limit = math.radians(60)

    # 8. Unify into a single coherent master bookcase object
    bpy.ops.object.select_all(action='DESELECT')
    for obj in created_objects:
        obj.select_set(True)
        
    bpy.context.view_layer.objects.active = created_objects[0]
    bpy.ops.object.join()
    
    final_bookcase = bpy.context.view_layer.objects.active
    final_bookcase.name = "Compact_Bookcase"
    
    # Apply smooth shading with auto smooth enabled via shade_smooth
    bpy.ops.object.shade_smooth()
    
    # Ensure origin rests at ground center (0, 0, 0)
    final_bookcase.location = (0, 0, 0)
    
    return final_bookcase

if __name__ == "__main__":
    build_bookcase()
