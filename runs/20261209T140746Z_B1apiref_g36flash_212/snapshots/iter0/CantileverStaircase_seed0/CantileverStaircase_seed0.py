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
        
        if 'Transmission Weight' in bsdf.inputs:
            bsdf.inputs['Transmission Weight'].default_value = transmission
        elif 'Transmission' in bsdf.inputs:
            bsdf.inputs['Transmission'].default_value = transmission
            
        if emission_strength > 0.0:
            if 'Emission Color' in bsdf.inputs:
                bsdf.inputs['Emission Color'].default_value = emission_color
            if 'Emission Strength' in bsdf.inputs:
                bsdf.inputs['Emission Strength'].default_value = emission_strength
                
    return mat

def create_cylinder_mesh(name, radius, length, segments=24):
    """Parametric cylinder builder along local Z axis."""
    bm = bmesh.new()
    bot_verts = []
    top_verts = []
    for i in range(segments):
        angle = 2.0 * math.pi * i / segments
        x = radius * math.cos(angle)
        y = radius * math.sin(angle)
        bot_verts.append(bm.verts.new((x, y, 0.0)))
        top_verts.append(bm.verts.new((x, y, length)))
        
    for i in range(segments):
        ni = (i + 1) % segments
        bm.faces.new((bot_verts[i], bot_verts[ni], top_verts[ni], top_verts[i]))
        
    bm.faces.new(bot_verts)
    bm.faces.new(list(reversed(top_verts)))
    
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    return mesh

def create_tread_mesh(width, depth, height, led_channel_depth=0.02, led_channel_width=0.04):
    """Create a high-detail floating tread mesh with a recessed bottom LED channel."""
    bm = bmesh.new()
    
    half_w = width / 2.0
    half_d = depth / 2.0
    
    # Top face vertices (Z = 0)
    v4 = bm.verts.new((-half_w, -half_d, 0.0))
    v5 = bm.verts.new(( half_w, -half_d, 0.0))
    v6 = bm.verts.new(( half_w,  half_d, 0.0))
    v7 = bm.verts.new((-half_w,  half_d, 0.0))
    bm.faces.new((v4, v5, v6, v7))
    
    # Outer side walls
    v0 = bm.verts.new((-half_w, -half_d, -height))
    v1 = bm.verts.new(( half_w, -half_d, -height))
    v2 = bm.verts.new(( half_w,  half_d, -height))
    v3 = bm.verts.new((-half_w,  half_d, -height))
    
    bm.faces.new((v0, v4, v7, v3)) # Wall side (-X)
    bm.faces.new((v1, v2, v6, v5)) # Floating side (+X)
    bm.faces.new((v0, v1, v5, v4)) # Front side (-Y)
    bm.faces.new((v3, v7, v6, v2)) # Back side (+Y)
    
    # LED channel geometry on bottom face
    slot_y_min = -half_d + 0.04
    slot_y_max = slot_y_min + led_channel_width
    slot_x_min = -half_w + 0.06
    slot_x_max =  half_w - 0.06
    slot_z = -height + led_channel_depth
    
    bv0 = bm.verts.new((-half_w, slot_y_min, -height))
    bv1 = bm.verts.new(( half_w, slot_y_min, -height))
    bv2 = bm.verts.new(( half_w, slot_y_max, -height))
    bv3 = bm.verts.new((-half_w, slot_y_max, -height))
    
    ir0 = bm.verts.new((slot_x_min, slot_y_min, -height))
    ir1 = bm.verts.new((slot_x_max, slot_y_min, -height))
    ir2 = bm.verts.new((slot_x_max, slot_y_max, -height))
    ir3 = bm.verts.new((slot_x_min, slot_y_max, -height))
    
    iv0 = bm.verts.new((slot_x_min, slot_y_min, slot_z))
    iv1 = bm.verts.new((slot_x_max, slot_y_min, slot_z))
    iv2 = bm.verts.new((slot_x_max, slot_y_max, slot_z))
    iv3 = bm.verts.new((slot_x_min, slot_y_max, slot_z))
    
    # Bottom plane surrounding faces
    bm.faces.new((v0, v1, bv1, bv0))
    bm.faces.new((bv0, ir0, ir3, bv3))
    bm.faces.new((ir1, bv1, bv2, ir2))
    bm.faces.new((bv3, bv2, v2, v3))
    
    # Internal channel recess faces
    bm.faces.new((ir0, ir1, iv1, iv0))
    bm.faces.new((ir3, iv3, iv2, ir2))
    bm.faces.new((ir0, iv0, iv3, ir3))
    bm.faces.new((ir1, ir2, iv2, iv1))
    bm.faces.new((iv0, iv1, iv2, iv3))
    
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    
    mesh = bpy.data.meshes.new("Tread_Mesh")
    bm.to_mesh(mesh)
    bm.free()
    return mesh

def create_glass_panel_mesh(start_y, end_y, start_z_bot, end_z_bot, start_z_top, end_z_top, thickness):
    """Construct solid 3D glass pane aligned with stair pitch."""
    bm = bmesh.new()
    
    # Left surface (X = 0)
    v0 = bm.verts.new((0.0,       start_y, start_z_bot))
    v1 = bm.verts.new((0.0,       end_y,   end_z_bot))
    v2 = bm.verts.new((0.0,       end_y,   end_z_top))
    v3 = bm.verts.new((0.0,       start_y, start_z_top))
    
    # Right surface (X = thickness)
    v4 = bm.verts.new((thickness, start_y, start_z_bot))
    v5 = bm.verts.new((thickness, end_y,   end_z_bot))
    v6 = bm.verts.new((thickness, end_y,   end_z_top))
    v7 = bm.verts.new((thickness, start_y, start_z_top))
    
    # 6 Quad faces of pane slab
    bm.faces.new((v0, v3, v2, v1))
    bm.faces.new((v4, v5, v6, v7))
    bm.faces.new((v0, v1, v5, v4))
    bm.faces.new((v3, v7, v6, v2))
    bm.faces.new((v0, v4, v7, v3))
    bm.faces.new((v1, v2, v6, v5))
    
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    mesh = bpy.data.meshes.new("Glass_Railing_Mesh")
    bm.to_mesh(mesh)
    bm.free()
    return mesh

def build_cantilever_staircase():
    clear_scene()
    
    # Primary Staircase Dimensions
    num_steps = 14
    tread_width = 1.15       # Span from wall to floating end (X)
    tread_depth = 0.30       # Step depth (Y)
    tread_height = 0.09      # Dark floating step thickness (Z)
    step_rise = 0.18         # Vertical rise per step (Z)
    
    # Glass & Hardware Dimensions
    glass_thickness = 0.012
    glass_height = 1.05
    standoff_radius = 0.022
    standoff_length = 0.05
    
    # Center offsets so the model is centered cleanly around origin (0, 0, 0)
    center_offset_y = (num_steps - 1) * tread_depth / 2.0
    center_offset_z = (num_steps - 1) * step_rise / 2.0
    
    # --- PBR Materials ---
    # Dark Navy Blue Satin Finish for Floating Treads
    mat_navy = create_material(
        name="Navy_Blue_Tread",
        base_color=(0.015, 0.035, 0.085, 1.0),
        metallic=0.08,
        roughness=0.22
    )
    
    # Brushed Stainless Steel for Standoff Pins and Brackets
    mat_steel = create_material(
        name="Stainless_Steel",
        base_color=(0.75, 0.77, 0.80, 1.0),
        metallic=0.95,
        roughness=0.18
    )
    
    # Architectural Railing Glass
    mat_glass = create_material(
        name="Railing_Glass",
        base_color=(0.95, 0.98, 1.0, 1.0),
        metallic=0.0,
        roughness=0.02,
        transmission=0.95
    )
    
    # Warm LED Architectural Under-lighting
    mat_led = create_material(
        name="LED_Warm_Light",
        base_color=(1.0, 0.9, 0.7, 1.0),
        emission_color=(1.0, 0.88, 0.65, 1.0),
        emission_strength=9.0
    )
    
    # Dark Anodized Metal Handrail Cap
    mat_dark_metal = create_material(
        name="Dark_Metal_Cap",
        base_color=(0.06, 0.07, 0.08, 1.0),
        metallic=0.88,
        roughness=0.28
    )

    created_objects = []

    # --- Reusable Mesh Templates ---
    tread_mesh = create_tread_mesh(tread_width, tread_depth, tread_height)
    
    # LED Strip mesh
    bm_led = bmesh.new()
    bmesh.ops.create_cube(bm_led, size=1.0)
    for v in bm_led.verts:
        v.co.x *= (tread_width - 0.14)
        v.co.y *= 0.025
        v.co.z *= 0.008
        v.co.y += (-tread_depth/2.0 + 0.06)
        v.co.z += (-tread_height + 0.016)
    led_mesh = bpy.data.meshes.new("LED_Strip_Mesh")
    bm_led.to_mesh(led_mesh)
    bm_led.free()

    # Heavy Wall Mounting Bracket mesh (embedded into wall side)
    bm_bracket = bmesh.new()
    bmesh.ops.create_cube(bm_bracket, size=1.0)
    for v in bm_bracket.verts:
        v.co.x *= 0.03
        v.co.y *= (tread_depth * 0.72)
        v.co.z *= (tread_height * 1.5)
        v.co.x += (-tread_width/2.0 - 0.015)
        v.co.z += (-tread_height * 0.4)
    bracket_mesh = bpy.data.meshes.new("Bracket_Mesh")
    bm_bracket.to_mesh(bracket_mesh)
    bm_bracket.free()

    # Hardware Pin & Cap Meshes
    pin_mesh = create_cylinder_mesh("Standoff_Pin_Mesh", standoff_radius, standoff_length)
    cap_mesh = create_cylinder_mesh("Standoff_Cap_Mesh", standoff_radius * 1.18, 0.01)

    # --- Step Assembly Loop ---
    for i in range(num_steps):
        raw_pos = Vector((0.0, i * tread_depth, i * step_rise))
        step_pos = raw_pos + Vector((0.0, -center_offset_y, -center_offset_z))
        
        # 1. Main Dark Navy Floating Tread
        tread_obj = bpy.data.objects.new(f"Tread_{i:02d}", tread_mesh)
        tread_obj.location = step_pos
        tread_obj.data.materials.append(mat_navy)
        
        bevel_mod = tread_obj.modifiers.new(name="Bevel", type='BEVEL')
        bevel_mod.width = 0.003
        bevel_mod.segments = 3
        
        bpy.context.collection.objects.link(tread_obj)
        created_objects.append(tread_obj)
        
        # 2. Recessed Warm LED Strip
        led_obj = bpy.data.objects.new(f"Tread_LED_{i:02d}", led_mesh)
        led_obj.location = step_pos
        led_obj.data.materials.append(mat_led)
        bpy.context.collection.objects.link(led_obj)
        created_objects.append(led_obj)
        
        # 3. Hidden Wall Bracket Plate
        bracket_obj = bpy.data.objects.new(f"Wall_Bracket_{i:02d}", bracket_mesh)
        bracket_obj.location = step_pos
        bracket_obj.data.materials.append(mat_steel)
        bpy.context.collection.objects.link(bracket_obj)
        created_objects.append(bracket_obj)
        
        # 4. Stainless Steel Standoff Pins (Right floating edge holding glass)
        pin_x = tread_width / 2.0
        pin_y_offsets = [-tread_depth * 0.28, tread_depth * 0.28]
        pin_z = -tread_height / 2.0
        
        for p_idx, y_off in enumerate(pin_y_offsets):
            # Pin body connecting tread to glass
            pin_obj = bpy.data.objects.new(f"Standoff_Pin_{i:02d}_{p_idx}", pin_mesh)
            pin_obj.location = step_pos + Vector((pin_x, y_off, pin_z))
            pin_obj.rotation_euler = Euler((0.0, math.radians(90), 0.0))
            pin_obj.data.materials.append(mat_steel)
            bpy.context.collection.objects.link(pin_obj)
            created_objects.append(pin_obj)

            # Outer Cap Bolt Head (clamping outer glass surface)
            cap_x = tread_width / 2.0 + standoff_length + glass_thickness
            cap_obj = bpy.data.objects.new(f"Standoff_Cap_{i:02d}_{p_idx}", cap_mesh)
            cap_obj.location = step_pos + Vector((cap_x, y_off, pin_z))
            cap_obj.rotation_euler = Euler((0.0, math.radians(90), 0.0))
            cap_obj.data.materials.append(mat_steel)
            bpy.context.collection.objects.link(cap_obj)
            created_objects.append(cap_obj)

    # --- Glass Railing Panel ---
    glass_x_start = tread_width / 2.0 + standoff_length
    
    start_y = -tread_depth * 0.5 - center_offset_y
    end_y = (num_steps - 1) * tread_depth + tread_depth * 0.5 - center_offset_y
    
    start_z_bot = -tread_height * 1.2 - center_offset_z
    end_z_bot = (num_steps - 1) * step_rise - tread_height * 1.2 - center_offset_z
    
    start_z_top = start_z_bot + glass_height
    end_z_top = end_z_bot + glass_height
    
    glass_mesh = create_glass_panel_mesh(
        start_y, end_y,
        start_z_bot, end_z_bot,
        start_z_top, end_z_top,
        glass_thickness
    )
    
    glass_obj = bpy.data.objects.new("Glass_Railing", glass_mesh)
    glass_obj.location = Vector((glass_x_start, 0.0, 0.0))
    glass_obj.data.materials.append(mat_glass)
    bpy.context.collection.objects.link(glass_obj)
    created_objects.append(glass_obj)

    # --- Minimalist Top Handrail Cap ---
    rail_x_center = glass_x_start + glass_thickness / 2.0
    rail_start = Vector((rail_x_center, start_y, start_z_top))
    rail_end = Vector((rail_x_center, end_y, end_z_top))
    
    length_y = end_y - start_y
    length_z = end_z_top - start_z_top
    rail_length = math.hypot(length_y, length_z)
    pitch_angle = math.atan2(length_z, length_y)
    
    bm_rail = bmesh.new()
    bmesh.ops.create_cube(bm_rail, size=1.0)
    for v in bm_rail.verts:
        v.co.x *= 0.036
        v.co.y *= rail_length
        v.co.z *= 0.04
        v.co.y += rail_length / 2.0
        v.co.z += 0.012
        
    rail_mesh = bpy.data.meshes.new("Handrail_Mesh")
    bm_rail.to_mesh(rail_mesh)
    bm_rail.free()
    
    rail_obj = bpy.data.objects.new("Top_Handrail", rail_mesh)
    rail_obj.location = rail_start
    rail_obj.rotation_euler = Euler((pitch_angle, 0.0, 0.0))
    rail_obj.data.materials.append(mat_dark_metal)
    
    bevel_rail = rail_obj.modifiers.new(name="Bevel", type='BEVEL')
    bevel_rail.width = 0.003
    bevel_rail.segments = 2
    
    bpy.context.collection.objects.link(rail_obj)
    created_objects.append(rail_obj)

    # --- Hidden Wall Anchor Spine ---
    spine_x = -tread_width / 2.0 - 0.02
    spine_y_center = (start_y + end_y) / 2.0
    spine_y_length = (end_y - start_y) + tread_depth
    spine_z_center = (start_z_bot + end_z_bot) / 2.0 + 0.1
    spine_z_length = (end_z_bot - start_z_bot) + tread_height * 3.0
    
    bm_spine = bmesh.new()
    bmesh.ops.create_cube(bm_spine, size=1.0)
    for v in bm_spine.verts:
        v.co.x *= 0.02
        v.co.y *= spine_y_length
        v.co.z *= spine_z_length
        
    spine_mesh = bpy.data.meshes.new("Wall_Spine_Mesh")
    bm_spine.to_mesh(spine_mesh)
    bm_spine.free()
    
    spine_obj = bpy.data.objects.new("Wall_Mounting_Spine", spine_mesh)
    spine_obj.location = Vector((spine_x, spine_y_center, spine_z_center))
    spine_obj.data.materials.append(mat_dark_metal)
    bpy.context.collection.objects.link(spine_obj)
    created_objects.append(spine_obj)

    # --- Assembly Parent ---
    stair_parent = bpy.data.objects.new("Cantilever_Staircase", None)
    bpy.context.collection.objects.link(stair_parent)
    
    for obj in created_objects:
        obj.parent = stair_parent

    # Select master object and set active
    bpy.context.view_layer.objects.active = stair_parent
    stair_parent.select_set(True)

if __name__ == "__main__":
    build_cantilever_staircase()
