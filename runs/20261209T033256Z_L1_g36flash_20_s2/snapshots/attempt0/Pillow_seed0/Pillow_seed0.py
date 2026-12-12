import bpy
import bmesh
import math
from mathutils import Vector, Matrix
import random

def clear_scene():
    """Clear all existing objects from the scene."""
    bpy.ops.wm.read_factory_settings(use_empty=True)

def build_pillow_base_mesh(width=0.65, depth=0.45, height=0.08, subdivisions=5):
    """
    Builds a high-detail base mesh for a rectangular pillow with pinched edge seams.
    """
    # Create initial cube mesh
    mesh = bpy.data.meshes.new("PillowMesh")
    pillow_obj = bpy.data.objects.new("Pillow", mesh)
    bpy.context.scene.collection.objects.link(pillow_obj)
    
    bm = bmesh.new()
    # Create cube base
    bmesh.ops.create_cube(bm, size=1.0)
    
    # Scale cube to pillow dimensions
    scale_matrix = Matrix.Scale(width, 4, (1, 0, 0)) @ \
                   Matrix.Scale(depth, 4, (0, 1, 0)) @ \
                   Matrix.Scale(height, 4, (0, 0, 1))
    bm.transform(scale_matrix)
    
    # Select horizontal middle edges to create a pinched seam piping
    bm.verts.ensure_lookup_table()
    bm.edges.ensure_lookup_table()
    
    # Identify middle vertical edges vs top/bottom loops
    # Extrude small seam ridge along the middle perimeter
    seam_edges = []
    for edge in bm.edges:
        z0 = edge.verts[0].co.z
        z1 = edge.verts[1].co.z
        if abs(z0) < 0.001 and abs(z1) < 0.001:
            seam_edges.append(edge)
            
    if seam_edges:
        # Bevel middle edges slightly to create seam loop
        res = bmesh.ops.bevel(bm, geom=seam_edges, offset=0.006, segments=2, profile=0.5)
        
    # Subdivide mesh to give enough resolution for cloth simulation & pressure inflation
    for _ in range(subdivisions):
        bmesh.ops.subdivide_edges(bm, edges=bm.edges, cuts=1, use_grid_fill=True)
        
    # Add subtle organic noise to initial vertices so simulation breaks perfect symmetry
    random.seed(42)
    for vert in bm.verts:
        # Slight variation near corners
        dist_from_center = (vert.co.x**2 + vert.co.y**2)**0.5
        noise = Vector((
            random.uniform(-0.002, 0.002),
            random.uniform(-0.002, 0.002),
            random.uniform(-0.001, 0.001)
        )) * (1.0 + dist_from_center)
        vert.co += noise

    bm.to_mesh(mesh)
    bm.free()
    
    # Smooth shading
    for poly in mesh.polygons:
        poly.use_smooth = True
        
    return pillow_obj

def apply_cloth_simulation(pillow_obj, frames=40):
    """
    Applies pressure cloth simulation to inflate the pillow into a realistic plump shape
    resting on a floor plane.
    """
    bpy.context.view_layer.objects.active = pillow_obj
    pillow_obj.select_set(True)
    
    # Create temporary ground collision object so pillow rests realistically
    bpy.ops.mesh.primitive_plane_add(size=4.0, location=(0, 0, -0.04))
    ground_obj = bpy.context.active_object
    ground_obj.name = "TempGround"
    
    collision_mod = ground_obj.modifiers.new(name="Collision", type='COLLISION')
    ground_obj.display_type = 'WIRE'
    
    # Configure pillow cloth modifier
    bpy.context.view_layer.objects.active = pillow_obj
    cloth_mod = pillow_obj.modifiers.new(name="Cloth", type='CLOTH')
    
    cs = cloth_mod.settings
    cs.mass = 0.4
    cs.air_resistance = 1.0
    cs.tension_stiffness = 15.0
    cs.compression_stiffness = 15.0
    cs.shear_stiffness = 10.0
    cs.bending_stiffness = 0.3
    cs.tension_damping = 2.0
    cs.compression_damping = 2.0

    # Pressure settings for soft plump inflation
    cs.use_pressure = True
    cs.uniform_pressure_force = 7.5
    cs.use_target_volume = True
    cs.target_volume = 1.25
    cs.pressure_factor = 1.5
    cs.shrink_factor = -0.04  # Slight expansion creates edge tension folds

    # Collisions
    cloth_mod.collision_settings.use_collision = True
    cloth_mod.collision_settings.use_self_collision = True
    cloth_mod.collision_settings.self_distance_min = 0.005
    cloth_mod.collision_settings.distance_min = 0.005

    # Run physics simulation frames to let pillow inflate and settle under gravity
    scene = bpy.context.scene
    scene.gravity = (0, 0, -4.0)
    
    for f in range(1, frames + 1):
        scene.frame_set(f)
        
    # Bake simulation result into static mesh geometry
    depsgraph = bpy.context.evaluated_depsgraph_get()
    pillow_eval = pillow_obj.evaluated_get(depsgraph)
    baked_mesh = bpy.data.meshes.new_from_object(pillow_eval)
    
    # Clear modifiers and assign baked mesh
    pillow_obj.modifiers.clear()
    old_mesh = pillow_obj.data
    pillow_obj.data = baked_mesh
    bpy.data.meshes.remove(old_mesh)
    
    # Remove temporary ground plane
    bpy.data.objects.remove(ground_obj, do_unlink=True)
    
    # Reset frame and gravity
    scene.frame_set(1)
    scene.gravity = (0, 0, -9.81)

def add_procedural_wrinkles_and_modifiers(pillow_obj):
    """
    Adds displacement micro-wrinkles and subdivision smoothing for photorealistic cloth texture.
    """
    bpy.context.view_layer.objects.active = pillow_obj
    
    # Create texture for cloth wrinkles
    tex = bpy.data.textures.new(name="ClothWrinklesTex", type='CLOUDS')
    tex.noise_scale = 0.12
    tex.noise_depth = 4
    tex.noise_type = 'SOFT'
    
    # Add Displacement Modifier for subtle organic cloth creases
    disp_mod = pillow_obj.modifiers.new(name="MicroWrinkles", type='DISPLACE')
    disp_mod.texture = tex
    disp_mod.strength = 0.004
    disp_mod.mid_level = 0.5
    
    # Add second texture for larger diagonal tension creases along corners
    tex_large = bpy.data.textures.new(name="LargeWrinklesTex", type='VORONOI')
    tex_large.noise_scale = 0.35
    tex_large.distance_metric = 'DISTANCE'
    
    disp_mod_large = pillow_obj.modifiers.new(name="SeamWrinkles", type='DISPLACE')
    disp_mod_large.texture = tex_large
    disp_mod_large.strength = 0.003
    disp_mod_large.mid_level = 0.5

    # Add Subdivision Surface for final smooth shape
    subsurf = pillow_obj.modifiers.new(name="Subdivision", type='SUBSURF')
    subsurf.render_levels = 2
    subsurf.levels = 1

def create_lavender_fabric_material():
    """
    Creates a soft light lavender fabric material using Principled BSDF with sheen.
    """
    mat = bpy.data.materials.new(name="LightLavenderFabric")
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    links = mat.node_tree.links
    
    # Clear default nodes
    nodes.clear()
    
    output_node = nodes.new(type='ShaderNodeOutputMaterial')
    bsdf = nodes.new(type='ShaderNodeBsdfPrincipled')
    
    # Light lavender soft color parameters
    # Soft pastel lavender hex #D4CAF0 -> RGB
    lavender_color = (0.647, 0.592, 0.855, 1.0)
    lavender_subsurface = (0.720, 0.660, 0.900, 1.0)
    
    # Base Principled BSDF inputs for soft cloth
    bsdf.inputs['Base Color'].default_value = lavender_color
    bsdf.inputs['Roughness'].default_value = 0.85
    bsdf.inputs['Metallic'].default_value = 0.0
    
    # Fabric Sheen for cloth velvet soft edges
    if 'Sheen Weight' in bsdf.inputs:
        bsdf.inputs['Sheen Weight'].default_value = 0.75
    if 'Sheen Tint' in bsdf.inputs:
        bsdf.inputs['Sheen Tint'].default_value = (0.9, 0.85, 1.0, 1.0)
        
    # Subsurface scattering for realistic fabric depth
    if 'Subsurface Weight' in bsdf.inputs:
        bsdf.inputs['Subsurface Weight'].default_value = 0.12
    if 'Subsurface Color' in bsdf.inputs:
        bsdf.inputs['Subsurface Color'].default_value = lavender_subsurface
        
    # Procedural subtle noise bump for woven fabric detail
    tex_noise = nodes.new(type='ShaderNodeTexNoise')
    tex_noise.inputs['Scale'].default_value = 180.0
    tex_noise.inputs['Detail'].default_value = 4.0
    tex_noise.inputs['Roughness'].default_value = 0.7
    
    bump = nodes.new(type='ShaderNodeBump')
    bump.inputs['Strength'].default_value = 0.025
    bump.inputs['Distance'].default_value = 0.001
    
    links.new(tex_noise.outputs['Factor'], bump.inputs['Height'])
    links.new(bump.outputs['Normal'], bsdf.inputs['Normal'])
    links.new(bsdf.outputs['BSDF'], output_node.inputs['Surface'])
    
    return mat

def setup_camera_and_lighting(target_obj):
    """
    Sets up camera pointing at the pillow from an elevated three-quarter perspective
    and adds balanced studio lighting.
    """
    # Camera setup
    cam_data = bpy.data.cameras.new(name="Camera")
    cam_data.lens = 65  # Slightly telephoto to reduce distortion
    cam_obj = bpy.data.objects.new("Camera", cam_data)
    bpy.context.scene.collection.objects.link(cam_obj)
    
    # Position camera in elevated 3/4 view
    cam_obj.location = (1.15, -1.15, 0.85)
    
    # Point camera at target pillow center
    target_loc = target_obj.location + Vector((0, 0, 0.02))
    direction = target_loc - cam_obj.location
    rot_quat = direction.to_track_quat('-Z', 'Y')
    cam_obj.rotation_euler = rot_quat.to_euler()
    
    bpy.context.scene.camera = cam_obj
    
    # Key Light (Main soft light source)
    key_light_data = bpy.data.lights.new(name="KeyLight", type='AREA')
    key_light_data.energy = 140.0
    key_light_data.size = 1.2
    key_light_data.color = (1.0, 0.96, 0.94)  # Warm soft white
    key_light_obj = bpy.data.objects.new("KeyLight", key_light_data)
    key_light_obj.location = (1.4, -1.0, 1.6)
    key_light_obj.rotation_euler = (math.radians(48), math.radians(12), math.radians(45))
    bpy.context.scene.collection.objects.link(key_light_obj)
    
    # Fill Light (Cool shadow fill)
    fill_light_data = bpy.data.lights.new(name="FillLight", type='AREA')
    fill_light_data.energy = 50.0
    fill_light_data.size = 1.5
    fill_light_data.color = (0.85, 0.88, 1.0)  # Cool fill
    fill_light_obj = bpy.data.objects.new("FillLight", fill_light_data)
    fill_light_obj.location = (-1.2, -0.9, 1.1)
    fill_light_obj.rotation_euler = (math.radians(50), math.radians(-20), math.radians(-40))
    bpy.context.scene.collection.objects.link(fill_light_obj)
    
    # Rim / Accent Light (Highlights soft top/back curves)
    rim_light_data = bpy.data.lights.new(name="RimLight", type='AREA')
    rim_light_data.energy = 45.0
    rim_light_data.size = 0.8
    rim_light_data.color = (0.95, 0.92, 1.0)
    rim_light_obj = bpy.data.objects.new("RimLight", rim_light_data)
    rim_light_obj.location = (-0.3, 1.4, 1.3)
    rim_light_obj.rotation_euler = (math.radians(120), math.radians(0), math.radians(170))
    bpy.context.scene.collection.objects.link(rim_light_obj)

def main():
    # Clear default scene
    clear_scene()
    
    # 1. Create base subdivided pillow geometry with edge seams
    pillow = build_pillow_base_mesh(width=0.62, depth=0.44, height=0.07, subdivisions=4)
    
    # 2. Run cloth pressure simulation to get natural plumpness & realistic folds
    apply_cloth_simulation(pillow, frames=35)
    
    # 3. Add surface micro-wrinkles and subsurf refinement
    add_procedural_wrinkles_and_modifiers(pillow)
    
    # 4. Create and assign Light Lavender material
    lavender_mat = create_lavender_fabric_material()
    pillow.data.materials.append(lavender_mat)
    
    # 5. Set up camera & elevated 3/4 lighting
    setup_camera_and_lighting(pillow)

if __name__ == "__main__":
    main()
