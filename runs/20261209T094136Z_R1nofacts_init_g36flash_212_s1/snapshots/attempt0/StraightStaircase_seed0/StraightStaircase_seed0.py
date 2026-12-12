import bpy
import bmesh
import math
from mathutils import Vector, Matrix

def clear_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)

def create_materials():
    # Compact Dark Maroon / Purple Frame Material
    mat_frame = bpy.data.materials.new(name="Mat_DarkMaroonFrame")
    mat_frame.use_nodes = True
    nodes_f = mat_frame.node_tree.nodes
    bsdf_f = nodes_f.get("Principled BSDF")
    # Deep maroon/purple color
    bsdf_f.inputs["Base Color"].default_value = (0.15, 0.02, 0.05, 1.0)
    bsdf_f.inputs["Metallic"].default_value = 0.85
    bsdf_f.inputs["Roughness"].default_value = 0.22

    # Brownish-Grey Glass Railing Material
    mat_glass = bpy.data.materials.new(name="Mat_BrownishGreyGlass")
    mat_glass.use_nodes = True
    nodes_g = mat_glass.node_tree.nodes
    bsdf_g = nodes_g.get("Principled BSDF")
    # Tinted brownish-grey
    bsdf_g.inputs["Base Color"].default_value = (0.32, 0.28, 0.25, 1.0)
    bsdf_g.inputs["Roughness"].default_value = 0.05
    bsdf_g.inputs["IOR"].default_value = 1.52
    
    # Blender 5.0 / 4.x Principled BSDF Transmission
    if "Transmission Weight" in bsdf_g.inputs:
        bsdf_g.inputs["Transmission Weight"].default_value = 0.82
    elif "Transmission" in bsdf_g.inputs:
        bsdf_g.inputs["Transmission"].default_value = 0.82

    if "Alpha" in bsdf_g.inputs:
        bsdf_g.inputs["Alpha"].default_value = 0.55
        
    mat_glass.blend_method = 'BLEND'
    mat_glass.shadow_method = 'HASHED'

    # Dark Tread Material (Matching dark wood/slate tone)
    mat_tread = bpy.data.materials.new(name="Mat_DarkTread")
    mat_tread.use_nodes = True
    nodes_t = mat_tread.node_tree.nodes
    bsdf_t = nodes_t.get("Principled BSDF")
    bsdf_t.inputs["Base Color"].default_value = (0.07, 0.03, 0.04, 1.0)
    bsdf_t.inputs["Metallic"].default_value = 0.1
    bsdf_t.inputs["Roughness"].default_value = 0.4

    # Metallic Hardware / Clamps (Metallic Accent)
    mat_hardware = bpy.data.materials.new(name="Mat_Hardware")
    mat_hardware.use_nodes = True
    nodes_h = mat_hardware.node_tree.nodes
    bsdf_h = nodes_h.get("Principled BSDF")
    bsdf_h.inputs["Base Color"].default_value = (0.22, 0.05, 0.08, 1.0)
    bsdf_h.inputs["Metallic"].default_value = 0.9
    bsdf_h.inputs["Roughness"].default_value = 0.2

    return mat_frame, mat_glass, mat_tread, mat_hardware

def build_staircase():
    clear_scene()
    mat_frame, mat_glass, mat_tread, mat_hardware = create_materials()

    # Parametric Dimensions
    num_steps = 14
    step_width = 1.1       # Y dimension span
    step_depth = 0.28      # X dimension per tread
    step_height = 0.175    # Z dimension per riser
    tread_thickness = 0.04
    
    stringer_width = 0.05
    stringer_depth = 0.22
    
    total_run = num_steps * step_depth
    total_rise = num_steps * step_height
    slope_angle = math.atan2(total_rise, total_run)

    # Main Collection
    stair_collection = bpy.data.collections.new("Staircase_Assembly")
    bpy.context.scene.collection.children.link(stair_collection)

    # Helper function for adding bevel modifier
    def add_bevel(obj, width=0.003, segments=2):
        mod = obj.modifiers.new(name="Bevel", type='BEVEL')
        mod.width = width
        mod.segments = segments
        mod.limit_method = 'ANGLE'

    # 1. CREATE TREADS AND STEP SUPPORTS
    for i in range(num_steps):
        x_pos = i * step_depth + (step_depth / 2.0)
        z_pos = i * step_height + step_height - (tread_thickness / 2.0)
        
        # Tread Block
        bpy.ops.mesh.primitive_cube_add(
            size=1.0,
            location=(x_pos, 0, z_pos)
        )
        tread = bpy.context.active_object
        tread.name = f"Tread_{i+1:02d}"
        tread.scale = (step_depth + 0.01, step_width, tread_thickness)
        bpy.ops.object.transform_apply(scale=True)
        tread.data.materials.append(mat_tread)
        add_bevel(tread, width=0.004)
        
        # Steel Support Plate under tread
        bpy.ops.mesh.primitive_cube_add(
            size=1.0,
            location=(x_pos, 0, z_pos - (tread_thickness / 2.0) - 0.01)
        )
        plate = bpy.context.active_object
        plate.name = f"TreadSupport_{i+1:02d}"
        plate.scale = (step_depth * 0.75, step_width - 0.06, 0.015)
        bpy.ops.object.transform_apply(scale=True)
        plate.data.materials.append(mat_frame)
        add_bevel(plate, width=0.002)

    # 2. CREATE SIDE STRINGERS (DARK MAROON FRAME)
    stringer_length = math.sqrt(total_run**2 + total_rise**2) + step_depth
    
    for side in [-1, 1]:
        y_pos = side * (step_width / 2.0 + stringer_width / 2.0)
        
        # Create slanted stringer beam
        bpy.ops.mesh.primitive_cube_add(size=1.0)
        stringer = bpy.context.active_object
        stringer.name = f"Stringer_{'L' if side < 0 else 'R'}"
        stringer.scale = (stringer_length, stringer_width, stringer_depth)
        bpy.ops.object.transform_apply(scale=True)
        
        # Positioning and alignment along incline
        center_x = total_run / 2.0
        center_z = total_rise / 2.0 - 0.08
        stringer.location = (center_x, y_pos, center_z)
        stringer.rotation_euler = (0, -slope_angle, 0)
        
        stringer.data.materials.append(mat_frame)
        add_bevel(stringer, width=0.005)

    # 3. GLASS RAILINGS (BOTH SIDES)
    glass_height = 0.98
    glass_thickness = 0.012
    glass_offset_y = (step_width / 2.0) + stringer_width + 0.025

    for side in [-1, 1]:
        y_pos = side * glass_offset_y
        
        # Build custom parallelogram geometry for full flight glass panel
        mesh = bpy.data.meshes.new(f"GlassRailingMesh_{'L' if side < 0 else 'R'}")
        glass_obj = bpy.data.objects.new(f"GlassRailing_{'L' if side < 0 else 'R'}", mesh)
        stair_collection.objects.link(glass_obj)
        
        bm = bmesh.new()
        
        # 2D profile coordinates (X, Z) extended slightly past flight ends
        start_x = -0.05
        end_x = total_run + 0.05
        
        v1 = bm.verts.new((start_x, 0, 0.1))
        v2 = bm.verts.new((end_x, 0, total_rise + 0.1))
        v3 = bm.verts.new((end_x, 0, total_rise + glass_height))
        v4 = bm.verts.new((start_x, 0, glass_height))
        
        face = bm.faces.new((v1, v2, v3, v4))
        
        # Extrude to give glass thickness
        extrusion = bmesh.ops.extrude_face_region(bm, faces=[face])
        travel_vec = Vector((0, glass_thickness * side, 0))
        for v in [elem for elem in extrusion['geom'] if isinstance(elem, bmesh.types.BMVert)]:
            v.co += travel_vec
            
        bm.to_mesh(mesh)
        bm.free()
        
        glass_obj.location = (0, y_pos, 0)
        glass_obj.data.materials.append(mat_glass)
        add_bevel(glass_obj, width=0.002, segments=1)

    # 4. GLASS MOUNTING HARDWARE (STANDOFF CLAMPS)
    # Cylindrical metal pins connecting stringers to glass panels
    clamp_spacing = 3  # every N steps
    for i in range(1, num_steps, clamp_spacing):
        cx = i * step_depth
        cz = i * step_height - 0.05
        
        for side in [-1, 1]:
            y_inner = side * (step_width / 2.0 + stringer_width / 2.0)
            y_outer = side * (glass_offset_y + (glass_thickness * 1.2))
            y_center = (y_inner + y_outer) / 2.0
            length = abs(y_outer - y_inner)
            
            # Standoff Barrel
            bpy.ops.mesh.primitive_cylinder_add(
                radius=0.02,
                depth=length,
                location=(cx, y_center, cz)
            )
            barrel = bpy.context.active_object
            barrel.name = f"Standoff_Barrel_{i}_{'L' if side < 0 else 'R'}"
            barrel.rotation_euler = (math.pi / 2.0, 0, 0)
            barrel.data.materials.append(mat_hardware)
            add_bevel(barrel, width=0.001)
            
            # Standoff Outer Cap Disk
            bpy.ops.mesh.primitive_cylinder_add(
                radius=0.026,
                depth=0.008,
                location=(cx, side * (glass_offset_y + glass_thickness + 0.004), cz)
            )
            cap = bpy.context.active_object
            cap.name = f"Standoff_Cap_{i}_{'L' if side < 0 else 'R'}"
            cap.rotation_euler = (math.pi / 2.0, 0, 0)
            cap.data.materials.append(mat_frame)
            add_bevel(cap, width=0.001)

    # 5. HANDRAIL CAPS (DARK MAROON FRAME AT TOP OF GLASS)
    handrail_width = 0.035
    handrail_height = 0.04
    
    rail_len = math.sqrt((total_run + 0.1)**2 + total_rise**2)
    
    for side in [-1, 1]:
        y_pos = side * (glass_offset_y + (glass_thickness / 2.0))
        
        bpy.ops.mesh.primitive_cube_add(size=1.0)
        rail = bpy.context.active_object
        rail.name = f"Handrail_{'L' if side < 0 else 'R'}"
        rail.scale = (rail_len, handrail_width, handrail_height)
        bpy.ops.object.transform_apply(scale=True)
        
        center_x = total_run / 2.0
        center_z = (total_rise / 2.0) + glass_height + 0.01
        rail.location = (center_x, y_pos, center_z)
        rail.rotation_euler = (0, -slope_angle, 0)
        
        rail.data.materials.append(mat_frame)
        add_bevel(rail, width=0.003)

    # Smooth shading setup for all created meshes
    for obj in bpy.data.objects:
        if obj.type == 'MESH':
            for poly in obj.data.polygons:
                poly.use_smooth = True
            obj.data.use_auto_smooth = True if hasattr(obj.data, "use_auto_smooth") else None

build_staircase()
