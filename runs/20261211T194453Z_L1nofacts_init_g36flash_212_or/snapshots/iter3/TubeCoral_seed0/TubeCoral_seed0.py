import bpy
import bmesh
import math
import random
from mathutils import Vector

def clear_scene():
    """Clear all existing objects and data from the scene."""
    bpy.ops.wm.read_factory_settings(use_empty=True)

def get_tube_centerline(t, height, tilt_deg, azim_deg, offset_dist, curve_dir_factor=1.0):
    """Calculates organic 3D curved centerline position for a tube finger."""
    tilt_rad = math.radians(tilt_deg)
    azim_rad = math.radians(azim_deg)
    
    dir_xy = Vector((math.cos(azim_rad), math.sin(azim_rad), 0.0))
    ortho_xy = Vector((-math.sin(azim_rad), math.cos(azim_rad), 0.0))
    
    base_pos = dir_xy * offset_dist
    
    sin_tilt = math.sin(tilt_rad)
    cos_tilt = math.cos(tilt_rad)
    
    linear_vec = Vector((dir_xy.x * sin_tilt, dir_xy.y * sin_tilt, cos_tilt)) * (t * height)
    
    # Organic outward arching + gentle lateral S-curve sway
    bow_mag = (math.sin(t * math.pi * 0.85) ** 1.3) * height * 0.14 * (tilt_deg / 30.0 + 0.2)
    bow_vec = dir_xy * bow_mag
    
    sway_mag = math.sin(t * math.pi * 1.5) * height * 0.035 * curve_dir_factor
    sway_vec = ortho_xy * sway_mag
    
    return base_pos + linear_vec + bow_vec + sway_vec

def get_centerline_frame(t, height, tilt_deg, azim_deg, offset_dist, curve_dir_factor=1.0):
    """Computes local position and tangent vector at parameter t."""
    eps = 0.001
    t0 = max(0.0, t - eps)
    t1 = min(1.0, t + eps)
    p0 = get_tube_centerline(t0, height, tilt_deg, azim_deg, offset_dist, curve_dir_factor)
    p1 = get_tube_centerline(t1, height, tilt_deg, azim_deg, offset_dist, curve_dir_factor)
    pos = get_tube_centerline(t, height, tilt_deg, azim_deg, offset_dist, curve_dir_factor)
    tangent = (p1 - p0).normalized()
    return pos, tangent

def generate_tube_bmesh(height, r_base, r_mid, r_top, tilt_deg, azim_deg, offset_dist, curve_dir_factor, seed_val):
    """Generates a single curved tube finger with granular polyp bumps and an open hollow osculum aperture."""
    tube_bm = bmesh.new()
    rng = random.Random(seed_val)
    
    segments_r = 24
    segments_h = 32
    
    # Precompute frames along the tube curve using parallel transport
    frames = []
    pos_0, T_0 = get_centerline_frame(0.0, height, tilt_deg, azim_deg, offset_dist, curve_dir_factor)
    ref = Vector((0, 0, 1)) if abs(T_0.z) < 0.85 else Vector((1, 0, 0))
    N_prev = T_0.cross(ref).normalized()
    
    for j in range(segments_h + 1):
        t = j / segments_h
        pos, T = get_centerline_frame(t, height, tilt_deg, azim_deg, offset_dist, curve_dir_factor)
        
        proj = N_prev - T * T.dot(N_prev)
        if proj.length > 1e-5:
            N = proj.normalized()
        else:
            N = N_prev
        B = T.cross(N).normalized()
        N_prev = N
        
        frames.append((t, pos, T, N, B))
        
    # Build outer cylinder wall with organic tapering and polyp bumps
    outer_rings = []
    for j, (t, pos, T, N, B) in enumerate(frames):
        if t < 0.5:
            r_main = r_base + (r_mid - r_base) * (t / 0.5)
        else:
            r_main = r_mid + (r_top - r_mid) * ((t - 0.5) / 0.5)
            
        # Soft rim roll-in near tip
        if t > 0.94:
            t_lip = (t - 0.94) / 0.06
            r_main = r_main * (1.0 - 0.06 * math.sin(t_lip * math.pi * 0.5))
            
        bump_fade = 1.0 if t < 0.88 else max(0.0, (0.98 - t) / 0.10)
        
        ring_verts = []
        for i in range(segments_r):
            angle = 2.0 * math.pi * i / segments_r
            
            bump = (math.sin(angle * 10.0 + t * 40.0) * 0.35 + 
                    math.cos(angle * 7.0 - t * 25.0) * 0.40 +
                    rng.uniform(-0.12, 0.12)) * 0.075 * r_main * bump_fade
                    
            r_eff = r_main + bump
            
            v_pos = pos + (N * math.cos(angle) + B * math.sin(angle)) * r_eff
            v = tube_bm.verts.new(v_pos)
            ring_verts.append(v)
            
        outer_rings.append(ring_verts)
        
    # Build outer faces
    for j in range(segments_h):
        r1 = outer_rings[j]
        r2 = outer_rings[j + 1]
        for i in range(segments_r):
            i_next = (i + 1) % segments_r
            tube_bm.faces.new([r1[i], r1[i_next], r2[i_next], r2[i]])
            
    # Rounded rim lip and hollow inner osculum cavity
    _, pos_top, T_top, N_top, B_top = frames[-1]
    
    r_rim = r_top * 0.84
    lip_pos = pos_top + T_top * (0.002 * height)
    lip_ring = []
    for i in range(segments_r):
        angle = 2.0 * math.pi * i / segments_r
        v_pos = lip_pos + (N_top * math.cos(angle) + B_top * math.sin(angle)) * r_rim
        v = tube_bm.verts.new(v_pos)
        lip_ring.append(v)
        
    for i in range(segments_r):
        i_next = (i + 1) % segments_r
        tube_bm.faces.new([outer_rings[-1][i], outer_rings[-1][i_next], lip_ring[i_next], lip_ring[i]])
        
    # Deep hollow cup cavity extending downwards into tube center
    cavity_depth = height * 0.42
    cavity_segments = 10
    prev_ring = lip_ring
    
    for k in range(1, cavity_segments + 1):
        t_cav = k / cavity_segments
        t_centerline = max(0.0, 1.0 - (t_cav * cavity_depth / height))
        frame_idx = int(round(t_centerline * segments_h))
        _, _, T_c, N_c, B_c = frames[frame_idx]
        
        r_cav = r_top * (0.84 - 0.58 * (t_cav ** 0.85))
        cav_pos = pos_top - T_c * (t_cav * cavity_depth)
        
        cav_ring = []
        for i in range(segments_r):
            angle = 2.0 * math.pi * i / segments_r
            v_pos = cav_pos + (N_c * math.cos(angle) + B_c * math.sin(angle)) * r_cav
            v = tube_bm.verts.new(v_pos)
            cav_ring.append(v)
            
        for i in range(segments_r):
            i_next = (i + 1) % segments_r
            tube_bm.faces.new([prev_ring[i], prev_ring[i_next], cav_ring[i_next], cav_ring[i]])
            
        prev_ring = cav_ring
        
    tube_bm.faces.new(list(reversed(prev_ring)))
    
    return tube_bm

def build_tube_coral():
    """Generates full tube coral mesh with shared base mound and hollow curved tube fingers."""
    mesh = bpy.data.meshes.new("TubeCoralMesh")
    obj = bpy.data.objects.new("TubeCoral", mesh)
    bpy.context.scene.collection.objects.link(obj)

    main_bm = bmesh.new()

    # Shared base mound
    base_bm = bmesh.new()
    bmesh.ops.create_icosphere(base_bm, subdivisions=4, radius=0.11)
    for v in base_bm.verts:
        v.co.x *= 1.30
        v.co.y *= 1.15
        v.co.z *= 0.35
        v.co.z += 0.02
        noise_val = (math.sin(v.co.x * 22.0) * math.cos(v.co.y * 22.0) + 
                     math.sin(v.co.z * 30.0 + v.co.x * 15.0)) * 0.008
        v.co += Vector((noise_val, noise_val, noise_val * 0.5))
    
    base_bm.to_mesh(mesh)
    base_bm.free()
    main_bm.from_mesh(mesh)

    # Parametric tubes layout (hand-like splayed arrangement)
    # (height, radius_base, radius_mid, radius_top, tilt_deg, azim_deg, offset_dist, curve_dir_factor)
    tubes_data = [
        # Upright center cluster
        (0.34, 0.026, 0.030, 0.024,  7,   35, 0.012,  1.0),
        (0.31, 0.024, 0.028, 0.022, 10,  190, 0.015, -0.8),
        (0.36, 0.027, 0.032, 0.025, 12,  125, 0.018,  0.7),

        # Middle ring (leaning outward moderately)
        (0.38, 0.029, 0.034, 0.027, 21,    8, 0.042,  1.2),
        (0.40, 0.031, 0.036, 0.028, 25,   72, 0.048, -1.0),
        (0.33, 0.026, 0.030, 0.024, 22,  140, 0.040,  0.9),
        (0.37, 0.028, 0.033, 0.026, 26,  220, 0.046, -1.1),
        (0.39, 0.030, 0.035, 0.027, 24,  285, 0.050,  0.8),

        # Outer ring (strongly splayed, creating distinct fan-like silhouette)
        (0.28, 0.023, 0.026, 0.020, 38,   30, 0.072,  1.3),
        (0.30, 0.025, 0.028, 0.022, 42,   98, 0.080, -1.2),
        (0.25, 0.022, 0.025, 0.019, 36,  162, 0.068,  1.0),
        (0.29, 0.024, 0.027, 0.021, 44,  238, 0.078, -0.9),
        (0.27, 0.023, 0.026, 0.020, 45,  312, 0.075,  1.1),
        (0.24, 0.021, 0.024, 0.018, 48,  350, 0.082, -1.3),
    ]

    for idx, (height, r_base, r_mid, r_top, tilt_deg, azim_deg, offset_dist, curve_dir) in enumerate(tubes_data):
        tube_bm = generate_tube_bmesh(
            height, r_base, r_mid, r_top, tilt_deg, azim_deg, offset_dist, curve_dir, seed_val=42 + idx
        )
        
        temp_mesh = bpy.data.meshes.new(f"TempTube_{idx}")
        tube_bm.to_mesh(temp_mesh)
        main_bm.from_mesh(temp_mesh)
        bpy.data.meshes.remove(temp_mesh)
        tube_bm.free()

    bmesh.ops.recalc_face_normals(main_bm, faces=main_bm.faces)
    main_bm.to_mesh(mesh)
    main_bm.free()

    for poly in mesh.polygons:
        poly.use_smooth = True

    # Subdivision surface modifier for smooth organic curvature
    subsurf = obj.modifiers.new(name="Subsurf", type='SUBSURF')
    subsurf.levels = 2
    subsurf.render_levels = 2

    # Polyp bump displacement modifier
    disp_polyps = obj.modifiers.new(name="PolypBumps", type='DISPLACE')
    tex_polyps = bpy.data.textures.new("PolypVoronoiTex", type='VORONOI')
    tex_polyps.noise_scale = 0.014
    tex_polyps.intensity = 0.9
    disp_polyps.texture = tex_polyps
    disp_polyps.strength = 0.004
    disp_polyps.mid_level = 0.5

    # Secondary micro-roughness displacement modifier
    disp_grain = obj.modifiers.new(name="GranularTexture", type='DISPLACE')
    tex_grain = bpy.data.textures.new("GranularNoiseTex", type='CLOUDS')
    tex_grain.noise_scale = 0.005
    disp_grain.texture = tex_grain
    disp_grain.strength = 0.002
    disp_grain.mid_level = 0.5

    return obj

def create_coral_material():
    """Creates material with sandy beige, olive-green base tones, and blush pink tip highlights."""
    mat = bpy.data.materials.new(name="TubeCoralMaterial")
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    links = mat.node_tree.links

    nodes.clear()

    out_node = nodes.new(type='ShaderNodeOutputMaterial')
    out_node.location = (800, 0)

    bsdf = nodes.new(type='ShaderNodeBsdfPrincipled')
    bsdf.location = (400, 0)
    links.new(bsdf.outputs['BSDF'], out_node.inputs['Surface'])

    if 'Subsurface Weight' in bsdf.inputs:
        bsdf.inputs['Subsurface Weight'].default_value = 0.20
    elif 'Subsurface' in bsdf.inputs:
        bsdf.inputs['Subsurface'].default_value = 0.20

    if 'Subsurface Color' in bsdf.inputs:
        bsdf.inputs['Subsurface Color'].default_value = (0.88, 0.62, 0.52, 1.0)

    bsdf.inputs['Roughness'].default_value = 0.82

    tex_coord = nodes.new(type='ShaderNodeTexCoord')
    tex_coord.location = (-1000, 0)

    sep_xyz = nodes.new(type='ShaderNodeSeparateXYZ')
    sep_xyz.location = (-780, -150)
    links.new(tex_coord.outputs['Object'], sep_xyz.inputs['Vector'])

    voronoi_tex = nodes.new(type='ShaderNodeTexVoronoi')
    voronoi_tex.location = (-780, -400)
    voronoi_tex.inputs['Scale'].default_value = 55.0

    map_green = nodes.new(type='ShaderNodeMapRange')
    map_green.location = (-540, 0)
    map_green.inputs['From Min'].default_value = 0.0
    map_green.inputs['From Max'].default_value = 0.30
    map_green.inputs['To Min'].default_value = 0.65
    map_green.inputs['To Max'].default_value = 0.10
    links.new(sep_xyz.outputs['Z'], map_green.inputs['Value'])

    mix_olive = nodes.new(type='ShaderNodeMix')
    mix_olive.data_type = 'RGBA'
    mix_olive.blend_type = 'MIX'
    mix_olive.location = (-300, 150)
    mix_olive.inputs['Factor'].default_value = 0.5
    mix_olive.inputs[6].default_value = (0.83, 0.72, 0.58, 1.0)  # Sandy Beige
    mix_olive.inputs[7].default_value = (0.35, 0.40, 0.24, 1.0)  # Muted Olive Green
    links.new(map_green.outputs['Result'], mix_olive.inputs['Factor'])

    map_pink = nodes.new(type='ShaderNodeMapRange')
    map_pink.location = (-540, -250)
    map_pink.inputs['From Min'].default_value = 0.10
    map_pink.inputs['From Max'].default_value = 0.38
    map_pink.inputs['To Min'].default_value = 0.05
    map_pink.inputs['To Max'].default_value = 0.70
    links.new(sep_xyz.outputs['Z'], map_pink.inputs['Value'])

    mix_pink = nodes.new(type='ShaderNodeMix')
    mix_pink.data_type = 'RGBA'
    mix_pink.blend_type = 'MIX'
    mix_pink.location = (-60, 100)
    links.new(mix_olive.outputs[2], mix_pink.inputs[6])
    mix_pink.inputs[7].default_value = (0.85, 0.53, 0.56, 1.0)  # Pink Blush
    links.new(map_pink.outputs['Result'], mix_pink.inputs['Factor'])

    links.new(mix_pink.outputs[2], bsdf.inputs['Base Color'])

    bump_node = nodes.new(type='ShaderNodeBump')
    bump_node.location = (120, -250)
    bump_node.inputs['Strength'].default_value = 0.40
    bump_node.inputs['Distance'].default_value = 0.003
    links.new(voronoi_tex.outputs['Distance'], bump_node.inputs['Height'])
    links.new(bump_node.outputs['Normal'], bsdf.inputs['Normal'])

    return mat

def main():
    clear_scene()
    coral_obj = build_tube_coral()
    coral_mat = create_coral_material()
    
    if coral_obj.data.materials:
        coral_obj.data.materials[0] = coral_mat
    else:
        coral_obj.data.materials.append(coral_mat)

if __name__ == "__main__":
    main()
