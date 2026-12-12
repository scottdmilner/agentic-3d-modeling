import bpy
import bmesh
import math
from mathutils import Vector, noise
import random

def clear_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)

def create_pillow():
    # Pillow dimensions
    width = 0.68   # X extent
    depth = 0.48   # Y extent
    height = 0.22  # Z thickness at center
    
    # Grid resolution for base mesh
    res_x = 48
    res_y = 36
    
    bm = bmesh.new()
    
    half_w = width / 2.0
    half_d = depth / 2.0
    
    grid_top = {}
    grid_bot = {}
    
    # Create top and bottom vertex grids with initial slight offset
    for iy in range(res_y + 1):
        fy = iy / res_y
        y = -half_d + fy * depth
        for ix in range(res_x + 1):
            fx = ix / res_x
            x = -half_w + fx * width
            
            v_top = bm.verts.new((x, y, 0.003))
            v_bot = bm.verts.new((x, y, -0.003))
            
            grid_top[(ix, iy)] = v_top
            grid_bot[(ix, iy)] = v_bot

    # Create top and bottom faces
    for iy in range(res_y):
        for ix in range(res_x):
            v0_t = grid_top[(ix, iy)]
            v1_t = grid_top[(ix + 1, iy)]
            v2_t = grid_top[(ix + 1, iy + 1)]
            v3_t = grid_top[(ix, iy + 1)]
            bm.faces.new((v0_t, v1_t, v2_t, v3_t))
            
            v0_b = grid_bot[(ix, iy)]
            v1_b = grid_bot[(ix + 1, iy)]
            v2_b = grid_bot[(ix + 1, iy + 1)]
            v3_b = grid_bot[(ix, iy + 1)]
            bm.faces.new((v3_b, v2_b, v1_b, v0_b))

    # Identify boundary loop along perimeter
    boundary_indices = []
    for ix in range(res_x):
        boundary_indices.append((ix, 0))
    for iy in range(res_y):
        boundary_indices.append((res_x, iy))
    for ix in range(res_x, 0, -1):
        boundary_indices.append((ix, res_y))
    for iy in range(res_y, 0, -1):
        boundary_indices.append((0, iy))

    # Connect top and bottom edges with side quad strip (piping edge)
    seam_faces = []
    for k in range(len(boundary_indices)):
        k_next = (k + 1) % len(boundary_indices)
        idx1 = boundary_indices[k]
        idx2 = boundary_indices[k_next]
        
        vt1 = grid_top[idx1]
        vt2 = grid_top[idx2]
        vb1 = grid_bot[idx1]
        vb2 = grid_bot[idx2]
        
        f = bm.faces.new((vt1, vt2, vb2, vb1))
        seam_faces.append(f)

    bm.verts.ensure_lookup_table()
    bm.faces.ensure_lookup_table()

    # Apply realistic parametric pillow inflation and tension wrinkles
    random.seed(42)
    
    for v in bm.verts:
        x, y, z = v.co.x, v.co.y, v.co.z
        
        u = max(-1.0, min(1.0, x / half_w))
        v_norm = max(-1.0, min(1.0, y / half_d))
        
        # Swelling dome inflation profile towards center
        bulge_x = max(0.0, 1.0 - u * u)
        bulge_y = max(0.0, 1.0 - v_norm * v_norm)
        bulge = (bulge_x ** 0.52) * (bulge_y ** 0.52)
        
        # Outward expansion of pillow sides due to internal pressure
        expand_factor = 1.0 + 0.08 * bulge
        x_new = x * expand_factor
        y_new = y * expand_factor
        
        # Vertical plump shape
        if z >= 0:
            z_new = z + (height * 0.5) * bulge
        else:
            # Slightly flattened on bottom surface for natural resting appearance
            z_new = z - (height * 0.42) * bulge

        # Corner diagonal tension creases
        u_c = 1.0 if u >= 0 else -1.0
        v_c = 1.0 if v_norm >= 0 else -1.0
        
        du = u - u_c
        dv = v_norm - v_c
        
        diag_u = -u_c / 1.4142
        diag_v = -v_c / 1.4142
        
        t = du * diag_u + dv * diag_v
        p = abs(du * (-diag_v) + dv * diag_u)
        
        corner_crease = 0.0
        if 0.03 < t < 0.88:
            corner_crease = math.sin(t * 22.0) * math.exp(-p * 9.0) * math.exp(-t * 1.6) * 0.008
            
        # Subtle organic surface noise and creases
        perlin = noise.noise(Vector((x * 8.0, y * 8.0, z * 8.0))) * 0.003
        
        if z >= 0:
            z_new += corner_crease + perlin
        else:
            z_new -= corner_crease - perlin

        v.co = Vector((x_new, y_new, z_new))

    mesh = bpy.data.meshes.new("PillowMesh")
    bm.to_mesh(mesh)
    bm.free()
    
    pillow_obj = bpy.data.objects.new("Pillow", mesh)
    bpy.context.scene.collection.objects.link(pillow_obj)
    
    for poly in mesh.polygons:
        poly.use_smooth = True
        
    return pillow_obj

def add_wrinkle_modifiers(pillow_obj):
    # Large soft cloth folds displacement
    tex_large = bpy.data.textures.new(name="PillowFoldsTex", type='CLOUDS')
    tex_large.noise_scale = 0.22
    tex_large.noise_depth = 3
    tex_large.noise_type = 'SOFT_NOISE'
    
    disp1 = pillow_obj.modifiers.new(name="LargeFolds", type='DISPLACE')
    disp1.texture = tex_large
    disp1.strength = 0.006
    disp1.mid_level = 0.5
    
    # Micro surface cloth wrinkles displacement
    tex_micro = bpy.data.textures.new(name="PillowMicroTex", type='CLOUDS')
    tex_micro.noise_scale = 0.06
    tex_micro.noise_depth = 4
    tex_micro.noise_type = 'HARD_NOISE'
    
    disp2 = pillow_obj.modifiers.new(name="MicroWrinkles", type='DISPLACE')
    disp2.texture = tex_micro
    disp2.strength = 0.0025
    disp2.mid_level = 0.5
    
    # Smooth surface subdivision
    subsurf = pillow_obj.modifiers.new(name="Subdivision", type='SUBSURF')
    subsurf.render_levels = 2
    subsurf.levels = 2

def create_lavender_material():
    mat = bpy.data.materials.new(name="LightLavenderFabric")
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    links = mat.node_tree.links
    nodes.clear()
    
    output = nodes.new(type='ShaderNodeOutputMaterial')
    bsdf = nodes.new(type='ShaderNodeBsdfPrincipled')
    
    # Soft light lavender color
    lavender_base = (0.73, 0.66, 0.87, 1.0)
    
    if 'Base Color' in bsdf.inputs:
        bsdf.inputs['Base Color'].default_value = lavender_base
    if 'Roughness' in bsdf.inputs:
        bsdf.inputs['Roughness'].default_value = 0.85
    if 'Metallic' in bsdf.inputs:
        bsdf.inputs['Metallic'].default_value = 0.0
        
    # Fabric sheen
    if 'Sheen Weight' in bsdf.inputs:
        bsdf.inputs['Sheen Weight'].default_value = 0.7
    elif 'Sheen' in bsdf.inputs:
        bsdf.inputs['Sheen'].default_value = 0.7
        
    # Procedural woven texture bump detail
    noise_node = nodes.new(type='ShaderNodeTexNoise')
    noise_node.inputs['Scale'].default_value = 180.0
    noise_node.inputs['Detail'].default_value = 4.0
    
    bump_node = nodes.new(type='ShaderNodeBump')
    bump_node.inputs['Strength'].default_value = 0.012
    bump_node.inputs['Distance'].default_value = 0.001
    
    links.new(noise_node.outputs['Factor'], bump_node.inputs['Height'])
    links.new(bump_node.outputs['Normal'], bsdf.inputs['Normal'])
    links.new(bsdf.outputs['BSDF'], output.inputs['Surface'])
    
    return mat

def setup_camera_and_lighting(target_obj):
    # Elevated 3/4 perspective camera
    cam_data = bpy.data.cameras.new(name="Camera")
    cam_data.lens = 50
    cam_obj = bpy.data.objects.new("Camera", cam_data)
    bpy.context.scene.collection.objects.link(cam_obj)
    
    cam_obj.location = (0.85, -0.95, 0.65)
    target_loc = target_obj.location + Vector((0, 0, 0.02))
    direction = target_loc - cam_obj.location
    rot_quat = direction.to_track_quat('-Z', 'Y')
    cam_obj.rotation_euler = rot_quat.to_euler()
    
    bpy.context.scene.camera = cam_obj
    
    # Soft studio lighting setup
    key_data = bpy.data.lights.new(name="KeyLight", type='AREA')
    key_data.energy = 120.0
    key_data.size = 1.2
    key_data.color = (1.0, 0.97, 0.94)
    key_obj = bpy.data.objects.new("KeyLight", key_data)
    key_obj.location = (1.2, -0.8, 1.4)
    key_obj.rotation_euler = (math.radians(45), math.radians(10), math.radians(40))
    bpy.context.scene.collection.objects.link(key_obj)
    
    fill_data = bpy.data.lights.new(name="FillLight", type='AREA')
    fill_data.energy = 40.0
    fill_data.size = 1.5
    fill_data.color = (0.88, 0.91, 1.0)
    fill_obj = bpy.data.objects.new("FillLight", fill_data)
    fill_obj.location = (-1.0, -0.7, 0.9)
    fill_obj.rotation_euler = (math.radians(50), math.radians(-15), math.radians(-35))
    bpy.context.scene.collection.objects.link(fill_obj)
    
    rim_data = bpy.data.lights.new(name="RimLight", type='AREA')
    rim_data.energy = 35.0
    rim_data.size = 0.9
    rim_data.color = (0.95, 0.93, 1.0)
    rim_obj = bpy.data.objects.new("RimLight", rim_data)
    rim_obj.location = (-0.2, 1.2, 1.1)
    rim_obj.rotation_euler = (math.radians(110), math.radians(0), math.radians(165))
    bpy.context.scene.collection.objects.link(rim_obj)

def main():
    clear_scene()
    pillow = create_pillow()
    add_wrinkle_modifiers(pillow)
    
    mat = create_lavender_material()
    pillow.data.materials.append(mat)
    
    setup_camera_and_lighting(pillow)

if __name__ == "__main__":
    main()
