import bpy
import bmesh
import math
import random
from mathutils import Vector, Matrix

def clear_scene():
    """Clear default objects from the scene."""
    if bpy.context.active_object and bpy.context.active_object.mode != 'OBJECT':
        bpy.ops.object.mode_set(mode='OBJECT')
    bpy.ops.object.select_all(action='SELECT')
    bpy.ops.object.delete(confirm=False)
    
    # Clear unused data
    for block in bpy.data.meshes:
        bpy.data.meshes.remove(block)
    for block in bpy.data.materials:
        bpy.data.materials.remove(block)
    for block in bpy.data.textures:
        bpy.data.textures.remove(block)

def create_pillow_base(name="Pillow", width=0.6, length=0.4, height=0.12, res_x=48, res_y=36, res_z=12):
    """Generates a high-detail parametric pillow base mesh with pinched corners and initial folds."""
    mesh = bpy.data.meshes.new(name)
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    
    bm = bmesh.new()
    
    # Create base box grid in bmesh
    bmesh.ops.create_cube(bm, size=1.0)
    
    # Scale base cube to pillow dimensions
    bmesh.ops.scale(bm, vec=(width / 2.0, length / 2.0, height / 2.0), verts=bm.verts)
    
    # Subdivide mesh evenly for cloth physics & detail
    edges_to_subdivide = list(bm.edges)
    bmesh.ops.subdivide_edges(bm, edges=edges_to_subdivide, cuts=6, use_grid_fill=True)
    
    # Modify vertex coordinates to create natural pillow shape (puffed belly, pinched corners & seams)
    half_w = width / 2.0
    half_l = length / 2.0
    half_h = height / 2.0
    
    for v in bm.verts:
        x, y, z = v.co.x, v.co.y, v.co.z
        
        # Normalized coordinates [-1, 1]
        nx = x / half_w
        ny = y / half_l
        nz = z / half_h if half_h != 0 else 0
        
        # Corner distance factor (0 at center, 1 at extreme corners)
        corner_dist = (nx**4 + ny**4)**0.25
        
        # Puffiness profile: maximum in center, tapering towards edges
        puff_x = math.cos(nx * math.pi * 0.45)
        puff_y = math.cos(ny * math.pi * 0.45)
        puff_factor = puff_x * puff_y
        
        # Pinch corners inwards along diagonal
        pinch = 1.0 - 0.12 * (abs(nx) * abs(ny))**2
        v.co.x *= pinch
        v.co.y *= pinch
        
        # Z profile (puff top and bottom outwards)
        if abs(z) > 0.001:
            z_sign = 1.0 if z > 0 else -1.0
            # Height profile curves smoothly to rim
            height_scale = (1.0 - (abs(nx)**3.2)) * (1.0 - (abs(ny)**3.2))
            v.co.z = z_sign * (half_h * 0.3 + half_h * 1.4 * height_scale)
            
        # Add tension stress wrinkle displacements fanning out from the 4 corners
        corners = [(half_w, half_l), (-half_w, half_l), (half_w, -half_l), (-half_w, -half_l)]
        wrinkle_offset = 0.0
        for cx, cy in corners:
            dx = x - cx
            dy = y - cy
            dist = math.sqrt(dx*dx + dy*dy) + 1e-5
            angle = math.atan2(dy, dx)
            
            # Radiating wave pattern decay with distance
            wave = math.sin(angle * 5.0 + dist * 35.0) * math.exp(-dist * 8.0)
            wrinkle_offset += wave * 0.0045
            
        # Transverse gentle belly folds
        belly_fold = math.sin(x * 18.0 + y * 12.0) * math.cos(x * 10.0 - y * 15.0) * 0.003
        
        v.co.z += (wrinkle_offset + belly_fold) * (1.0 if z >= 0 else -1.0)
        
        # Slight organic irregularity along edge rim
        edge_proximity = max(abs(nx), abs(ny))
        if edge_proximity > 0.7:
            noise_val = (math.sin(x * 40.0) * math.cos(y * 40.0)) * 0.002
            v.co.x += noise_val * nx
            v.co.y += noise_val * ny

    bm.to_mesh(mesh)
    bm.free()
    
    return obj

def apply_cloth_simulation(pillow_obj):
    """Applies cloth pressure simulation to generate soft natural creases and resting sag."""
    bpy.context.view_layer.objects.active = pillow_obj
    pillow_obj.select_set(True)
    
    # Add temporary floor collision object
    bpy.ops.mesh.primitive_plane_add(size=3.0, location=(0, 0, -0.11))
    floor = bpy.context.active_object
    floor.name = "TempFloor"
    floor_mod = floor.modifiers.new(name="Collision", type='COLLISION')
    floor_mod.settings.thickness_outer = 0.005
    
    # Subdivide pillow further before simulation
    subsurf = pillow_obj.modifiers.new(name="Subdiv_PreSim", type='SUBSURF')
    subsurf.levels = 2
    subsurf.render_levels = 2
    bpy.ops.object.modifier_apply(modifier="Subdiv_PreSim")
    
    # Add Cloth modifier
    cloth = pillow_obj.modifiers.new(name="ClothSim", type='CLOTH')
    c_set = cloth.settings
    c_set.quality = 8
    c_set.mass = 0.25
    c_set.air_damping = 1.2
    c_set.tension_stiffness = 15.0
    c_set.compression_stiffness = 15.0
    c_set.shear_stiffness = 12.0
    c_set.bending_stiffness = 0.5 # Low bending stiffness yields rich soft wrinkles
    
    # Internal Pressure settings to make it plump
    c_set.use_pressure = True
    c_set.uniform_pressure_force = 2.8
    c_set.use_pressure_volume = True
    c_set.target_density = 0.0
    
    # Self collisions
    cloth.collision_settings.use_self_collision = True
    cloth.collision_settings.self_distance = 0.004
    
    # Run simulation steps in background
    scene = bpy.context.scene
    scene.frame_start = 1
    scene.frame_end = 25
    
    for f in range(1, 22):
        scene.frame_set(f)
        
    # Bake evaluated deformation into mesh
    depsgraph = bpy.context.evaluated_depsgraph_get()
    pillow_eval = pillow_obj.evaluated_get(depsgraph)
    mesh_simmed = bpy.data.meshes.new_from_object(pillow_eval)
    
    # Remove modifiers and assign new mesh
    pillow_obj.modifiers.clear()
    pillow_obj.data = mesh_simmed
    
    # Clean up temporary floor object (Ensuring ONLY the pillow remains)
    bpy.ops.object.select_all(action='DESELECT')
    floor.select_set(True)
    bpy.ops.object.delete(confirm=False)
    
    # Re-select pillow
    pillow_obj.select_set(True)
    bpy.context.view_layer.objects.active = pillow_obj

def add_seam_piping(pillow_obj, width=0.6, length=0.4):
    """Adds realistic stitched piping edge border around the pillow perimeter."""
    # Create curve path around rim
    curve_data = bpy.data.curves.new(name="PipingCurve", type='CURVE')
    curve_data.dimensions = '3D'
    curve_data.bevel_depth = 0.004
    curve_data.bevel_resolution = 4
    
    spline = curve_data.splines.new('BEZIER')
    
    # 4 corner control points matching pillow outline
    hw, hl = width * 0.47, length * 0.47
    points_coords = [
        (hw, hl, 0.0),
        (-hw, hl, 0.0),
        (-hw, -hl, 0.0),
        (hw, -hl, 0.0)
    ]
    
    spline.target_u = 32
    spline.use_cyclic_u = True
    spline.bezier_points.add(len(points_coords) - 1)
    
    r = 0.08 # Handle radius for smooth rounded rectangular corners
    handles_in = [(hw - r, hl, 0), (-hw, hl - r, 0), (-hw + r, -hl, 0), (hw, -hl + r, 0)]
    handles_out = [(hw, hl - r, 0), (-hw + r, hl, 0), (hw, -hl + r, 0), (hw - r, -hl, 0)]
    
    for i, p in enumerate(spline.bezier_points):
        p.co = points_coords[i]
        p.handle_left = handles_in[i]
        p.handle_right = handles_out[i]
        p.handle_left_type = 'ALIGNED'
        p.handle_right_type = 'ALIGNED'
        
    piping_obj = bpy.data.objects.new("PipingSeam", curve_data)
    bpy.context.collection.objects.link(piping_obj)
    
    # Convert curve to mesh and add slight noise irregularity
    bpy.context.view_layer.objects.active = piping_obj
    piping_obj.select_set(True)
    bpy.ops.object.convert(target='MESH')
    
    # Join piping to main pillow object
    pillow_obj.select_set(True)
    bpy.context.view_layer.objects.active = pillow_obj
    bpy.ops.object.join()

def add_surface_wrinkle_displacement(pillow_obj):
    """Applies fine procedural micro-wrinkles texture displacement."""
    # Create procedural displacement texture
    disp_tex = bpy.data.textures.new("ClothWrinklesTex", type='CLOUDS')
    disp_tex.noise_scale = 0.08
    disp_tex.noise_depth = 4
    disp_tex.distortion = 1.2

    disp_mod = pillow_obj.modifiers.new(name="SurfaceWrinkles", type='DISPLACE')
    disp_mod.texture = disp_tex
    disp_mod.strength = 0.003
    disp_mod.mid_level = 0.5
    
    # Second procedural noise for broader structural organic unevenness
    disp_tex_macro = bpy.data.textures.new("MacroWrinklesTex", type='VORONOI')
    disp_tex_macro.noise_scale = 0.35
    disp_tex_macro.distortion = 0.8
    disp_tex_macro.distance_metric = 'DISTANCE'

    disp_mod_macro = pillow_obj.modifiers.new(name="MacroFolds", type='DISPLACE')
    disp_mod_macro.texture = disp_tex_macro
    disp_mod_macro.strength = 0.004
    disp_mod_macro.mid_level = 0.5

    # Final smooth subdivision
    subsurf = pillow_obj.modifiers.new(name="FinalSubdiv", type='SUBSURF')
    subsurf.levels = 2
    subsurf.render_levels = 2

def apply_lavender_material(obj):
    """Creates a realistic soft lavender fabric shader material."""
    mat = bpy.data.materials.new(name="LightLavenderFabric")
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    links = mat.node_tree.links
    
    # Get standard Principled BSDF
    bsdf = nodes.get("Principled BSDF")
    
    if bsdf:
        # Light lavender color (Soft pastel violet-blue tint)
        lavender_rgb = (0.72, 0.67, 0.84, 1.0)
        
        # Helper to set socket safely across Blender API variants
        def set_val(socket_name, value):
            if socket_name in bsdf.inputs:
                bsdf.inputs[socket_name].default_value = value

        set_val('Base Color', lavender_rgb)
        set_val('Roughness', 0.85) # Soft matte fabric look
        
        # Subsurface scattering for realistic cloth translucency / softness
        set_val('Subsurface Weight', 0.12)
        set_val('Subsurface Radius', (0.8, 0.7, 0.9))
        set_val('Subsurface Color', (0.78, 0.73, 0.90, 1.0))
        
        # Sheen for fabric micro-fuzz highlights
        set_val('Sheen Weight', 0.65)
        set_val('Sheen Tint', (0.9, 0.85, 1.0, 1.0))

    if len(obj.data.materials) == 0:
        obj.data.materials.append(mat)
    else:
        obj.data.materials[0] = mat

def setup_elevated_three_quarter_view(target_obj):
    """Sets up camera at an elevated three-quarter perspective and soft studio lighting."""
    # Camera setup
    cam_data = bpy.data.cameras.new("ThreeQuarterCamera")
    cam_data.lens = 75 # Medium telephoto to minimize distortion
    cam_obj = bpy.data.objects.new("Camera", cam_data)
    bpy.context.collection.objects.link(cam_obj)
    bpy.context.scene.camera = cam_obj
    
    # Position camera elevated at 3/4 angle
    cam_location = Vector((0.75, -0.9, 0.65))
    cam_obj.location = cam_location
    
    # Track target (center of pillow)
    target_loc = target_obj.location + Vector((0, 0, 0.02))
    direction = target_loc - cam_location
    rot_quat = direction.to_track_quat('-Z', 'Y')
    cam_obj.rotation_euler = rot_quat.to_euler()
    
    # Lighting setup: Soft 3-Point Studio Lights
    # Key Light (Elevated Three-Quarter Front Soft Light)
    key_light_data = bpy.data.lights.new(name="KeyLight", type='AREA')
    key_light_data.energy = 140.0
    key_light_data.size = 1.2
    key_light_data.color = (0.98, 0.96, 1.0)
    key_light = bpy.data.objects.new("KeyLight", key_light_data)
    key_light.location = (0.9, -0.8, 1.2)
    key_light.rotation_euler = (math.radians(45), math.radians(15), math.radians(40))
    bpy.context.collection.objects.link(key_light)
    
    # Fill Light (Soft side light with cool lavender tint)
    fill_light_data = bpy.data.lights.new(name="FillLight", type='AREA')
    fill_light_data.energy = 50.0
    fill_light_data.size = 1.8
    fill_light_data.color = (0.85, 0.82, 0.95)
    fill_light = bpy.data.objects.new("FillLight", fill_light_data)
    fill_light.location = (-1.0, -0.5, 0.8)
    fill_light.rotation_euler = (math.radians(50), math.radians(-20), math.radians(-60))
    bpy.context.collection.objects.link(fill_light)
    
    # Rim / Top Light (Accentuates pillow creases and edges)
    rim_light_data = bpy.data.lights.new(name="RimLight", type='AREA')
    rim_light_data.energy = 75.0
    rim_light_data.size = 1.0
    rim_light_data.color = (1.0, 0.98, 0.95)
    rim_light = bpy.data.objects.new("RimLight", rim_light_data)
    rim_light.location = (-0.3, 1.0, 1.1)
    rim_light.rotation_euler = (math.radians(-40), math.radians(20), math.radians(-160))
    bpy.context.collection.objects.link(rim_light)

def main():
    clear_scene()
    
    # 1. Generate base pillow shape
    width, length, height = 0.62, 0.42, 0.14
    pillow = create_pillow_base(name="LavenderPillow", width=width, length=length, height=height)
    
    # 2. Add realistic piping seam around perimeter
    add_seam_piping(pillow, width=width, length=length)
    
    # 3. Apply cloth simulation for natural pressure inflation & sag
    apply_cloth_simulation(pillow)
    
    # 4. Apply smooth shading
    bpy.context.view_layer.objects.active = pillow
    pillow.select_set(True)
    bpy.ops.object.shade_smooth()
    
    # 5. Add fine surface wrinkle displacements
    add_surface_wrinkle_displacement(pillow)
    
    # 6. Apply light lavender fabric material
    apply_lavender_material(pillow)
    
    # 7. Adjust final transform position so resting pillow sits nicely on plane Z=0
    pillow.location.z = 0.0
    
    # 8. Set up camera framing at elevated 3/4 perspective & soft lights
    setup_elevated_three_quarter_view(pillow)

if __name__ == "__main__":
    main()