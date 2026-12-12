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
    """Generates a soft, plump rectangular pillow as a single contiguous manifold mesh
    with an integrated continuous piping seam and natural organic cloth folds."""
    mesh = bpy.data.meshes.new("PillowMesh")
    pillow_obj = bpy.data.objects.new("LavenderPillow", mesh)
    bpy.context.collection.objects.link(pillow_obj)
    
    bm = bmesh.new()
    
    # Base cube topology
    bmesh.ops.create_cube(bm, size=2.0)
    
    # Subdivide edges for high resolution smooth organic deformation
    bmesh.ops.subdivide_edges(bm, edges=list(bm.edges), cuts=36, use_grid_fill=True)
    
    half_w = width / 2.0
    half_l = length / 2.0
    half_h = height / 2.0
    
    corners = [(1.0, 1.0), (-1.0, 1.0), (1.0, -1.0), (-1.0, -1.0)]
    
    for v in bm.verts:
        u = v.co.x   # in [-1, 1]
        v_y = v.co.y # in [-1, 1]
        w = v.co.z   # in [-1, 1]
        
        u_abs = abs(u)
        v_abs = abs(v_y)
        edge_dist = max(u_abs, v_abs)
        
        # 1. Smooth plumpness envelope profile (cosine dome)
        puff_x = math.cos(u * math.pi * 0.47)
        puff_y = math.cos(v_y * math.pi * 0.47)
        dome = max(0.0, puff_x * puff_y)
        thickness_factor = dome ** 0.65
        
        # 2. Pinched corner deformation (thinner Z and pulled slightly inward in XY)
        corner_intensity = (u_abs * v_abs) ** 1.3
        corner_pinch_z = 1.0 - 0.28 * corner_intensity
        corner_pinch_xy = 1.0 - 0.05 * corner_intensity
        
        # 3. Equator bulge outward in XY near middle Z (eliminates flat boxy side walls)
        w_factor = 1.0 - w * w
        equator_bulge = 1.0 + 0.045 * w_factor * (1.0 - 0.4 * (u_abs**2 + v_abs**2))
        
        x = u * half_w * corner_pinch_xy * equator_bulge
        y = v_y * half_l * corner_pinch_xy * equator_bulge
        
        # 4. Vertical Z thickness profile with smooth S-curve transition
        seam_min_thickness = 0.05
        max_h = half_h * (seam_min_thickness + (1.0 - seam_min_thickness) * thickness_factor * corner_pinch_z)
        
        z_smooth = math.sin(w * math.pi * 0.5)
        z_base = z_smooth * max_h
        
        # Flatten bottom slightly for realistic weight resting appearance
        if w < 0:
            z_base *= 0.82
            x *= (1.0 + 0.018 * (1.0 + w))
            y *= (1.0 + 0.018 * (1.0 + w))
            
        # 5. Integrated continuous piping seam ridge along the middle equator perimeter
        seam_ridge = math.exp(-((1.0 - edge_dist) / 0.05)**2) * math.exp(-(w / 0.20)**2)
        piping_offset = 0.0055 * seam_ridge
        x += math.copysign(piping_offset * (0.3 + 0.7 * u_abs), u if u != 0 else 1.0)
        y += math.copysign(piping_offset * (0.3 + 0.7 * v_abs), v_y if v_y != 0 else 1.0)
        
        # 6. Broad, organic fabric tension folds radiating from corners
        corner_folds = 0.0
        for cx, cy in corners:
            du = u - cx
            dv = v_y - cy
            dist_c = math.sqrt(du * du + dv * dv) + 1e-5
            angle_c = math.atan2(dv, du)
            
            wave = math.sin(angle_c * 3.0 + dist_c * 5.5) * math.exp(-dist_c * 1.6)
            corner_folds += wave * 0.0042 * (1.0 - 0.4 * abs(w))
            
        # Broad central surface sag and soft diagonal creases
        central_crease = (
            math.sin(u * 3.8 + v_y * 2.6) * 0.0032 +
            math.cos(u * 2.5 - v_y * 4.2) * 0.0025
        ) * dome
        
        z = z_base + (corner_folds + central_crease) * (1.0 if w >= 0 else -1.0)
        
        v.co.x = x
        v.co.y = y
        v.co.z = z
        
    bm.to_mesh(mesh)
    bm.free()
    
    return pillow_obj

def add_wrinkle_modifiers(pillow_obj):
    """Applies displacement modifiers for broad, natural organic cloth folds and subdivision."""
    # Broad structural fabric folds (broader scale for natural cloth behavior)
    texture_folds = bpy.data.textures.new("BroadClothFolds", type='CLOUDS')
    texture_folds.noise_scale = 0.28
    texture_folds.noise_depth = 2
    
    mod_folds = pillow_obj.modifiers.new(name="BroadFolds", type='DISPLACE')
    mod_folds.texture = texture_folds
    mod_folds.strength = 0.0045
    mod_folds.mid_level = 0.5
    
    # Soft organic micro surface wrinkles
    texture_micro = bpy.data.textures.new("SoftMicroWrinkles", type='CLOUDS')
    texture_micro.noise_scale = 0.09
    texture_micro.noise_depth = 3
    
    mod_micro = pillow_obj.modifiers.new(name="SoftWrinkles", type='DISPLACE')
    mod_micro.texture = texture_micro
    mod_micro.strength = 0.0016
    mod_micro.mid_level = 0.5
    
    # Subdivision surface for smooth final geometry
    subsurf = pillow_obj.modifiers.new(name="Subdivision", type='SUBSURF')
    subsurf.levels = 2
    subsurf.render_levels = 2

def main():
    clear_scene()
    
    width, length, height = 0.62, 0.42, 0.17
    
    # 1. Generate plump cushion mesh with integrated piping seam
    pillow = create_pillow_mesh(width=width, length=length, height=height)
    
    # 2. Apply smooth shading
    bpy.context.view_layer.objects.active = pillow
    pillow.select_set(True)
    bpy.ops.object.shade_smooth()
    
    # 3. Add organic wrinkle displacement and subdivision modifiers
    add_wrinkle_modifiers(pillow)
    
    # 4. Position pillow flat resting at Z = 0
    pillow.location = (0, 0, 0)
    bpy.context.view_layer.update()
    
    bbox = pillow.bound_box
    min_z = min(corner[2] for corner in bbox)
    pillow.location.z -= min_z

if __name__ == "__main__":
    main()
