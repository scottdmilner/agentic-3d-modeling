import bpy
import bmesh
import math
from mathutils import Vector, Euler, Matrix

def clear_scene():
    """Clear default scene objects and reset 3D cursor."""
    if bpy.context.object and bpy.context.object.mode != 'OBJECT':
        bpy.ops.object.mode_set(mode='OBJECT')
    bpy.ops.object.select_all(action='SELECT')
    bpy.ops.object.delete(use_global=False)
    bpy.context.scene.cursor.location = (0, 0, 0)

def create_material(name, base_color, metallic=0.0, roughness=0.5, transmission=0.0, emission_color=(0,0,0,1), emission_strength=0.0):
    """Create a standard PBR material for Blender 5.0."""
    mat = bpy.data.materials.new(name=name)
    nodes = mat.node_tree.nodes
    bsdf = None
    for n in nodes:
        if n.type == 'BSDF_PRINCIPLED':
            bsdf = n
            break
            
    if bsdf:
        bsdf.inputs['Base Color'].default_value = base_color
        bsdf.inputs['Metallic'].default_value = metallic
        bsdf.inputs['Roughness'].default_value = roughness
        
        # Transmission handling
        if 'Transmission Weight' in bsdf.inputs:
            bsdf.inputs['Transmission Weight'].default_value = transmission
        elif 'Transmission' in bsdf.inputs:
            bsdf.inputs['Transmission'].default_value = transmission
            
        # Emission handling
        if emission_strength > 0.0:
            if 'Emission Color' in bsdf.inputs:
                bsdf.inputs['Emission Color'].default_value = emission_color
            if 'Emission Strength' in bsdf.inputs:
                bsdf.inputs['Emission Strength'].default_value = emission_strength
                
    return mat

def create_tread_mesh(width, depth, height, led_channel_depth=0.02, led_channel_width=0.04):
    """Create a single high-detail cantilever stair tread mesh with bottom LED channel."""
    bm = bmesh.new()
    
    # Base block dimensions
    half_w = width / 2.0
    half_d = depth / 2.0
    
    # Vertices for main block (centered in X and Y, top surface at Z=0)
    # Z goes from -height to 0
    v0 = bm.verts.new((-half_w, -half_d, -height))
    v1 = bm.verts.new(( half_w, -half_d, -height))
    v2 = bm.verts.new(( half_w,  half_d, -height))
    v3 = bm.verts.new((-half_w,  half_d, -height))
    
    v4 = bm.verts.new((-half_w, -half_d, 0.0))
    v5 = bm.verts.new(( half_w, -half_d, 0.0))
    v6 = bm.verts.new(( half_w,  half_d, 0.0))
    v7 = bm.verts.new((-half_w,  half_d, 0.0))
    
    # Create top and side faces
    bm.faces.new((v4, v5, v6, v7)) # Top
    bm.faces.new((v0, v4, v7, v3)) # Left wall side
    bm.faces.new((v1, v2, v6, v5)) # Right floating side
    bm.faces.new((v0, v1, v5, v4)) # Front
    bm.faces.new((v3, v7, v6, v2)) # Back
    
    # Create bottom face with LED slot cut-out
    # LED slot runs underneath near the front edge
    slot_y_min = -half_d + 0.04
    slot_y_max = slot_y_min + led_channel_width
    slot_x_min = -half_w + 0.05
    slot_x_max =  half_w - 0.05
    slot_z = -height + led_channel_depth
    
    # Bottom outer region verts
    bv0 = bm.verts.new((-half_w, slot_y_min, -height))
    bv1 = bm.verts.new(( half_w, slot_y_min, -height))
    bv2 = bm.verts.new(( half_w, slot_y_max, -height))
    bv3 = bm.verts.new((-half_w, slot_y_max, -height))
    
    # Slot inner top verts
    iv0 = bm.verts.new((slot_x_min, slot_y_min, slot_z))
    iv1 = bm.verts.new((slot_x_max, slot_y_min, slot_z))
    iv2 = bm.verts.new((slot_x_max, slot_y_max, slot_z))
    iv3 = bm.verts.new((slot_x_min, slot_y_max, slot_z))
    
    # Slot inner bottom rim verts
    ir0 = bm.verts.new((slot_x_min, slot_y_min, -height))
    ir1 = bm.verts.new((slot_x_max, slot_y_min, -height))
    ir2 = bm.verts.new((slot_x_max, slot_y_max, -height))
    ir3 = bm.verts.new((slot_x_min, slot_y_max, -height))
    
    # Bottom outer faces
    bm.faces.new((v0, v1, bv1, bv0))
    bm.faces.new((bv0, ir0, ir3, bv3))
    bm.faces.new((ir1, bv1, bv2, ir2))
    bm.faces.new((bv3, bv2, v2, v3))
    
    # Slot internal faces
    bm.faces.new((ir0, ir1, iv1, iv0)) # Slot front inner
    bm.faces.new((ir3, iv3, iv2, ir2)) # Slot back inner
    bm.faces.new((ir0, iv0, iv3, ir3)) # Slot left inner
    bm.faces.new((ir1, ir2, iv2, iv1)) # Slot right inner
    bm.faces.new((iv0, iv1, iv2, iv3)) # Slot top ceiling
    
    bm.verts.ensure_lookup_table()
    bm.edges.ensure_lookup_table()
    bm.faces.ensure_lookup_table()
    
    # Recalculate normals
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    
    mesh = bpy.data.meshes.new("Tread_Mesh")
    bm.to_mesh(mesh)
    bm.free()
    return mesh

def build_cantilever_staircase():
    clear_scene()
    
    # Structural parameters
    num_steps = 14
    tread_width = 1.15       # Width of step (X-axis)
    tread_depth = 0.30       # Depth of step (Y-axis)
    tread_height = 0.09      # Thickness of dark navy floating step
    step_rise = 0.18         # Vertical rise per step (Z-axis)
    
    # Glass railing parameters
    glass_thickness = 0.012
    glass_height = 1.05
    standoff_radius = 0.022
    standoff_length = 0.05
    
    # --- Materials ---
    # Deep Dark Navy Blue (Satin finish)
    mat_navy = create_material(
        name="Navy_Blue_Tread",
        base_color=(0.02, 0.04, 0.09, 1.0),
        metallic=0.1,
        roughness=0.25
    )
    
    # Stainless Steel Hardware / Wall Plates
    mat_steel = create_material(
        name="Stainless_Steel",
        base_color=(0.7, 0.72, 0.75, 1.0),
        metallic=0.95,
        roughness=0.18
    )
    
    # Clear Architectural Glass Railing
    mat_glass = create_material(
        name="Railing_Glass",
        base_color=(0.95, 0.98, 1.0, 1.0),
        metallic=0.0,
        roughness=0.03,
        transmission=0.95
    )
    
    # Warm White LED Strip
    mat_led = create_material(
        name="LED_Warm_Light",
        base_color=(1.0, 0.9, 0.7, 1.0),
        emission_color=(1.0, 0.88, 0.7, 1.0),
        emission_strength=8.0
    )
    
    # Minimalist Dark Metal Handrail
    mat_dark_metal = create_material(
        name="Dark_Metal_Cap",
        base_color=(0.08, 0.09, 0.1, 1.0),
        metallic=0.85,
        roughness=0.3
    )

    # Master collection objects list for final grouping
    created_objects = []

    # --- Step Geometry Template ---
    tread_mesh = create_tread_mesh(tread_width, tread_depth, tread_height)
    
    # Create LED strip geometry mesh template
    bm_led = bmesh.new()
    bmesh.ops.create_cube(bm_led, size=1.0)
    # Scale cube to fit inside slot
    for v in bm_led.verts:
        v.co.x *= (tread_width - 0.12)
        v.co.y *= 0.025
        v.co.z *= 0.008
        v.co.y += (-tread_depth/2.0 + 0.06)
        v.co.z += (-tread_height + 0.016)
    led_mesh = bpy.data.meshes.new("LED_Mesh")
    bm_led.to_mesh(led_mesh)
    bm_led.free()

    # Create Wall Mounting Bracket Mesh Template
    bm_bracket = bmesh.new()
    bmesh.ops.create_cube(bm_bracket, size=1.0)
    for v in bm_bracket.verts:
        v.co.x *= 0.025
        v.co.y *= (tread_depth * 0.75)
        v.co.z *= (tread_height * 1.6)
        v.co.x += (-tread_width/2.0 - 0.0125)
        v.co.z += (-tread_height * 0.4)
    bracket_mesh = bpy.data.meshes.new("Bracket_Mesh")
    bm_bracket.to_mesh(bracket_mesh)
    bm_bracket.free()

    # Build individual staircase steps
    for i in range(num_steps):
        step_pos = Vector((0.0, i * tread_depth, i * step_rise))
        
        # 1. Main Tread Object
        tread_obj = bpy.data.objects.new(f"Tread_{i:02d}", tread_mesh)
        tread_obj.location = step_pos
        tread_obj.data.materials.append(mat_navy)
        
        # Add slight bevel modifier to tread for architectural crispness
        bevel_mod = tread_obj.modifiers.new(name="Bevel", type='BEVEL')
        bevel_mod.width = 0.004
        bevel_mod.segments = 3
        
        bpy.context.collection.objects.link(tread_obj)
        created_objects.append(tread_obj)
        
        # 2. LED Light Strip underneath step
        led_obj = bpy.data.objects.new(f"Tread_LED_{i:02d}", led_mesh)
        led_obj.location = step_pos
        led_obj.data.materials.append(mat_led)
        bpy.context.collection.objects.link(led_obj)
        created_objects.append(led_obj)
        
        # 3. Hidden Wall Structural Plate (creates realistic cantilever attachment on left wall side)
        bracket_obj = bpy.data.objects.new(f"Wall_Bracket_{i:02d}", bracket_mesh)
        bracket_obj.location = step_pos
        bracket_obj.data.materials.append(mat_steel)
        bpy.context.collection.objects.link(bracket_obj)
        created_objects.append(bracket_obj)
        
        # 4. Floating-Side Glass Standoff Pins (Right side of steps)
        pin_x = tread_width / 2.0 + standoff_length / 2.0
        pin_y_offsets = [-tread_depth * 0.28, tread_depth * 0.28]
        pin_z = -tread_height / 2.0
        
        for p_idx, y_off in enumerate(pin_y_offsets):
            bm_pin = bmesh.new()
            bmesh.ops.create_cone(
                bm_pin,
                cap_ends=True,
                radius1=standoff_radius,
                radius2=standoff_radius,
                depth=standoff_length,
                segments=24
            )
            # Rotate pin to point along X axis
            bmesh.ops.transform(bm_pin, matrix=Matrix.Rotation(math.radians(90), 4, 'Y'), verts=bm_pin.verts)
            
            pin_mesh = bpy.data.meshes.new(f"Pin_Mesh_{i}_{p_idx}")
            bm_pin.to_mesh(pin_mesh)
            bm_pin.free()
            
            pin_obj = bpy.data.objects.new(f"Standoff_Pin_{i:02d}_{p_idx}", pin_mesh)
            pin_obj.location = step_pos + Vector((pin_x, y_off, pin_z))
            pin_obj.data.materials.append(mat_steel)
            bpy.context.collection.objects.link(pin_obj)
            created_objects.append(pin_obj)

            # Outer Cap Bolt Head (outside glass pane)
            bm_cap = bmesh.new()
            bmesh.ops.create_cone(
                bm_cap,
                cap_ends=True,
                radius1=standoff_radius * 1.15,
                radius2=standoff_radius * 1.15,
                depth=0.01,
                segments=24
            )
            bmesh.ops.transform(bm_cap, matrix=Matrix.Rotation(math.radians(90), 4, 'Y'), verts=bm_cap.verts)
            cap_mesh = bpy.data.meshes.new(f"Cap_Mesh_{i}_{p_idx}")
            bm_cap.to_mesh(cap_mesh)
            bm_cap.free()
            
            cap_obj = bpy.data.objects.new(f"Standoff_Cap_{i:02d}_{p_idx}", cap_mesh)
            cap_x = tread_width / 2.0 + standoff_length + glass_thickness + 0.005
            cap_obj.location = step_pos + Vector((cap_x, y_off, pin_z))
            cap_obj.data.materials.append(mat_steel)
            bpy.context.collection.objects.link(cap_obj)
            created_objects.append(cap_obj)

    # --- Glass Railing Panel ---
    # Construct seamless glass panel running along the floating outer edge
    glass_x_center = tread_width / 2.0 + standoff_length + glass_thickness / 2.0
    
    # Calculate glass vertices bounding the stair slope
    start_y = -tread_depth * 0.5
    end_y = (num_steps - 1) * tread_depth + tread_depth * 0.5
    
    start_z_bot = -tread_height * 1.2
    end_z_bot = (num_steps - 1) * step_rise - tread_height * 1.2
    
    start_z_top = start_z_bot + glass_height
    end_z_top = end_z_bot + glass_height
    
    bm_glass = bmesh.new()
    
    # 2D profile of glass sheet in YZ plane
    gv0 = bm_glass.verts.new((0, start_y, start_z_bot))
    gv1 = bm_glass.verts.new((0, end_y, end_z_bot))
    gv2 = bm_glass.verts.new((0, end_y, end_z_top))
    gv3 = bm_glass.verts.new((0, start_y, start_z_top))
    
    face_g = bm_glass.faces.new((gv0, gv1, gv2, gv3))
    
    # Extrude sheet along X to give glass real thickness
    res = bmesh.ops.extrude_face_region(bm_glass, faces=[face_g])
    extruded_verts = [elem for elem in res['geom'] if isinstance(elem, bmesh.types.BMVert)]
    bmesh.ops.translate(bm_glass, vec=Vector((glass_thickness, 0, 0)), verts=extruded_verts)
    
    bmesh.ops.recalc_face_normals(bm_glass, faces=bm_glass.faces)
    
    glass_mesh = bpy.data.meshes.new("Glass_Railing_Mesh")
    bm_glass.to_mesh(glass_mesh)
    bm_glass.free()
    
    glass_obj = bpy.data.objects.new("Glass_Railing", glass_mesh)
    glass_obj.location = Vector((glass_x_center - glass_thickness / 2.0, 0, 0))
    glass_obj.data.materials.append(mat_glass)
    bpy.context.collection.objects.link(glass_obj)
    created_objects.append(glass_obj)

    # --- Minimalist Top Handrail ---
    # Slotted dark metal cap fitted on top edge of glass
    rail_start = Vector((glass_x_center, start_y, start_z_top))
    rail_end = Vector((glass_x_center, end_y, end_z_top))
    rail_dir = (rail_end - rail_start)
    rail_length = rail_dir.length
    rail_dir.normalize()
    
    # Calculate pitch angle
    pitch_angle = math.atan2(rail_end.z - rail_start.z, rail_end.y - rail_start.y)
    
    bm_rail = bmesh.new()
    bmesh.ops.create_cube(bm_rail, size=1.0)
    # Profile dimensions: width 0.035m, height 0.04m, length = rail_length
    for v in bm_rail.verts:
        v.co.x *= 0.038
        v.co.y *= rail_length
        v.co.z *= 0.045
        # Center alignment
        v.co.y += rail_length / 2.0
        v.co.z += 0.015
        
    bmesh.ops.transform(bm_rail, matrix=Matrix.Rotation(pitch_angle, 4, 'X'), verts=bm_rail.verts)
    
    rail_mesh = bpy.data.meshes.new("Handrail_Mesh")
    bm_rail.to_mesh(rail_mesh)
    bm_rail.free()
    
    rail_obj = bpy.data.objects.new("Top_Handrail", rail_mesh)
    rail_obj.location = rail_start
    rail_obj.data.materials.append(mat_dark_metal)
    
    bevel_rail = rail_obj.modifiers.new(name="Bevel", type='BEVEL')
    bevel_rail.width = 0.003
    bevel_rail.segments = 2
    
    bpy.context.collection.objects.link(rail_obj)
    created_objects.append(rail_obj)

    # --- Structural Mounting Wall Anchor Spine ---
    # Metal mounting plate strip running along hidden wall side (X = -tread_width/2)
    bm_spine = bmesh.new()
    bmesh.ops.create_cube(bm_spine, size=1.0)
    spine_x = -tread_width / 2.0 - 0.02
    spine_start_z = -tread_height * 1.5
    spine_end_z = (num_steps - 1) * step_rise + tread_height * 0.5
    spine_dz = spine_end_z - spine_start_z
    
    for v in bm_spine.verts:
        v.co.x *= 0.015
        v.co.y *= (end_y - start_y + tread_depth)
        v.co.z *= spine_dz
        v.co.y += (start_y + end_y) / 2.0
        v.co.z += (spine_start_z + spine_end_z) / 2.0
        
    spine_mesh = bpy.data.meshes.new("Wall_Spine_Mesh")
    bm_spine.to_mesh(spine_mesh)
    bm_spine.free()
    
    spine_obj = bpy.data.objects.new("Wall_Mounting_Spine", spine_mesh)
    spine_obj.location = Vector((spine_x, 0, 0))
    spine_obj.data.materials.append(mat_dark_metal)
    bpy.context.collection.objects.link(spine_obj)
    created_objects.append(spine_obj)

    # --- Group Assembly under a Parent Empty & Center Origin ---
    stair_parent = bpy.data.objects.new("Cantilever_Staircase_Assembly", None)
    bpy.context.collection.objects.link(stair_parent)
    
    for obj in created_objects:
        obj.parent = stair_parent

    # Center the entire assembly at ground origin
    # Bounding center in Y: middle step run. Bounding center in Z: middle height.
    center_y = (num_steps - 1) * tread_depth / 2.0
    center_z = (num_steps - 1) * step_rise / 2.0
    stair_parent.location = Vector((0.0, -center_y, -center_z))

    # Select master parent object and set active
    bpy.context.view_layer.objects.active = stair_parent
    stair_parent.select_set(True)

if __name__ == "__main__":
    build_cantilever_staircase()
