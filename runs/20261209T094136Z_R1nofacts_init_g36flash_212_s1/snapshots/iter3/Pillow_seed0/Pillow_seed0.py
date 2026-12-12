import bpy
import bmesh
import math

def clear_scene():
    """Clear all objects and existing data blocks from the scene."""
    if bpy.context.active_object and bpy.context.active_object.mode != 'OBJECT':
        bpy.ops.object.mode_set(mode='OBJECT')
    bpy.ops.object.select_all(action='SELECT')
    bpy.ops.object.delete(confirm=False)
    
    for collection in [bpy.data.meshes, bpy.data.materials, bpy.data.textures, bpy.data.curves]:
        for item in list(collection):
            collection.remove(item)

def create_pillow_mesh(width=0.62, length=0.42, height=0.17):
    """Generates a soft, plump rectangular pillow with realistic cloth folds,
    corner tension creases, edge gathers/puckering, and an integrated piping seam."""
    mesh = bpy.data.meshes.new("PillowMesh")
    pillow_obj = bpy.data.objects.new("LavenderPillow", mesh)
    bpy.context.collection.objects.link(pillow_obj)
    
    bm = bmesh.new()
    
    # Base topology with fine grid division
    bmesh.ops.create_cube(bm, size=2.0)
    bmesh.ops.subdivide_edges(bm, edges=list(bm.edges), cuts=40, use_grid_fill=True)
    
    half_w = width / 2.0
    half_l = length / 2.0
    half_h = height / 2.0
    
    corners = [(1.0, 1.0), (-1.0, 1.0), (1.0, -1.0), (-1.0, -1.0)]
    
    for v in bm.verts:
        u = v.co.x   # [-1, 1]
        v_y = v.co.y # [-1, 1]
        w = v.co.z   # [-1, 1]
        
        u_abs = abs(u)
        v_abs = abs(v_y)
        edge_dist = max(u_abs, v_abs)
        
        # 1. Dome envelope profile for main plump cushion body
        puff_x = math.cos(u * math.pi * 0.47)
        puff_y = math.cos(v_y * math.pi * 0.47)
        dome = max(0.0, puff_x * puff_y)
        thickness_factor = dome ** 0.62
        
        # 2. Pinched corner deformation
        corner_intensity = (u_abs * v_abs) ** 1.3
        corner_pinch_z = 1.0 - 0.32 * corner_intensity
        corner_pinch_xy = 1.0 - 0.06 * corner_intensity
        
        # 3. Equator bulge outward in XY near middle Z
        w_factor = 1.0 - w * w
        equator_bulge = 1.0 + 0.05 * w_factor * (1.0 - 0.35 * (u_abs**2 + v_abs**2))
        
        x = u * half_w * corner_pinch_xy * equator_bulge
        y = v_y * half_l * corner_pinch_xy * equator_bulge
        
        # 4. Vertical Z thickness profile
        seam_min_thickness = 0.04
        max_h = half_h * (seam_min_thickness + (1.0 - seam_min_thickness) * thickness_factor * corner_pinch_z)
        
        z_smooth = math.sin(w * math.pi * 0.5)
        z_base = z_smooth * max_h
        
        # Flatten bottom slightly for resting weight
        if w < 0:
            z_base *= 0.84
            x *= (1.0 + 0.015 * (1.0 + w))
            y *= (1.0 + 0.015 * (1.0 + w))
            
        # 5. Continuous piping seam ridge along perimeter
        seam_ridge = math.exp(-((1.0 - edge_dist) / 0.04)**2) * math.exp(-(w / 0.18)**2)
        piping_offset = 0.006 * seam_ridge
        x += math.copysign(piping_offset * (0.3 + 0.7 * u_abs), u if u != 0 else 1.0)
        y += math.copysign(piping_offset * (0.3 + 0.7 * v_abs), v_y if v_y != 0 else 1.0)
        
        # 6. Radiating corner tension folds & creases
        corner_folds = 0.0
        for cx, cy in corners:
            du = u - cx
            dv = v_y - cy
            dist_c = math.sqrt(du * du + dv * dv) + 1e-5
            angle_c = math.atan2(dv, du)
            
            # Radial tension waves stretching from corner toward center
            wave = (
                math.sin(angle_c * 4.0 + dist_c * 9.0) * 0.6 +
                math.sin(angle_c * 2.0 - dist_c * 14.0) * 0.4
            ) * math.exp(-dist_c * 1.8)
            corner_folds += wave * 0.008 * (1.0 - 0.3 * abs(w))
            
        # 7. Structural main surface folds & diagonal cloth sags across top/bottom cushion faces
        main_folds = (
            math.sin(u * 6.5 + v_y * 4.2) * 0.007 +
            math.cos(u * 3.2 - v_y * 8.5) * 0.006 +
            math.sin(u * 11.0 - v_y * 3.0) * 0.0035
        ) * dome
        
        # 8. Edge puckering / gathering along the sewn piping seam
        seam_pucker_zone = math.exp(-((1.0 - edge_dist) / 0.12)**2)
        edge_pucker = math.sin((u + v_y) * 38.0) * 0.003 * seam_pucker_zone
        
        # Combine vertical Z displacements for cloth creasing
        z_disp = (corner_folds + main_folds + edge_pucker) * (1.0 if w >= 0 else -0.85)
        
        v.co.x = x
        v.co.y = y
        v.co.z = z_base + z_disp

    bm.to_mesh(mesh)
    bm.free()
    
    return pillow_obj

def add_wrinkle_modifiers(pillow_obj):
    """Applies multi-scale displacement modifiers for pronounced fabric wrinkles,
    sharp structural cloth creases, and micro surface texture."""
    
    # 1. Base Subdivision Surface to ensure dense geometry before displacement
    subsurf_base = pillow_obj.modifiers.new(name="Subsurf_Base", type='SUBSURF')
    subsurf_base.levels = 2
    subsurf_base.render_levels = 2
    
    # 2. Broad structural fabric folds (large undulating cloth waves)
    tex_folds = bpy.data.textures.new("BroadFoldsTexture", type='CLOUDS')
    tex_folds.noise_scale = 0.22
    tex_folds.noise_depth = 3
    
    mod_folds = pillow_obj.modifiers.new(name="Displace_BroadFolds", type='DISPLACE')
    mod_folds.texture = tex_folds
    mod_folds.strength = 0.014
    mod_folds.mid_level = 0.5
    mod_folds.texture_coords = 'LOCAL'
    
    # 3. Medium sharp fabric creases and tension wrinkle lines (Hard Noise)
    tex_creases = bpy.data.textures.new("CreasesTexture", type='CLOUDS')
    tex_creases.noise_type = 'HARD_NOISE'
    tex_creases.noise_scale = 0.09
    tex_creases.noise_depth = 4
    
    mod_creases = pillow_obj.modifiers.new(name="Displace_Creases", type='DISPLACE')
    mod_creases.texture = tex_creases
    mod_creases.strength = 0.007
    mod_creases.mid_level = 0.5
    mod_creases.texture_coords = 'LOCAL'
    
    # 4. Fine micro fabric wrinkles and cloth surface grain
    tex_micro = bpy.data.textures.new("MicroWrinklesTexture", type='CLOUDS')
    tex_micro.noise_scale = 0.035
    tex_micro.noise_depth = 4
    
    mod_micro = pillow_obj.modifiers.new(name="Displace_MicroWrinkles", type='DISPLACE')
    mod_micro.texture = tex_micro
    mod_micro.strength = 0.0025
    mod_micro.mid_level = 0.5
    mod_micro.texture_coords = 'LOCAL'
    
    # 5. Final Subdivision Surface for smooth high-fidelity geometry
    subsurf_final = pillow_obj.modifiers.new(name="Subsurf_Final", type='SUBSURF')
    subsurf_final.levels = 1
    subsurf_final.render_levels = 1

def main():
    clear_scene()
    
    width, length, height = 0.62, 0.42, 0.17
    
    # 1. Generate plump cushion mesh with organic folds and seam puckering
    pillow = create_pillow_mesh(width=width, length=length, height=height)
    
    # 2. Apply smooth shading
    bpy.context.view_layer.objects.active = pillow
    pillow.select_set(True)
    bpy.ops.object.shade_smooth()
    
    # 3. Add organic wrinkle displacement and subdivision modifier stack
    add_wrinkle_modifiers(pillow)
    
    # 4. Position pillow flat resting at Z = 0
    pillow.location = (0, 0, 0)
    bpy.context.view_layer.update()
    
    bbox = pillow.bound_box
    min_z = min(corner[2] for corner in bbox)
    pillow.location.z -= min_z

if __name__ == "__main__":
    main()
