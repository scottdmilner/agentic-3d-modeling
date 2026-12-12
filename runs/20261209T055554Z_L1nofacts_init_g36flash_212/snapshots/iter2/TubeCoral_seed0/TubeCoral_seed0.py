import bpy
import bmesh
import math
import random
from mathutils import Vector

def clear_scene():
    """Clear all existing objects and data from the scene."""
    bpy.ops.wm.read_factory_settings(use_empty=True)

def build_tube_coral():
    """Generates a 3D tube coral mesh with organic splayed hollow fingers and sprawling base."""
    
    mesh = bpy.data.meshes.new("TubeCoralMesh")
    obj = bpy.data.objects.new("TubeCoral", mesh)
    bpy.context.scene.collection.objects.link(obj)

    main_bm = bmesh.new()
    random.seed(101)

    # -------------------------------------------------------------
    # 1. ORGANIC BASE FOOT (Irregular sprawling coral rock mound)
    # -------------------------------------------------------------
    base_bm = bmesh.new()
    bmesh.ops.create_icosphere(base_bm, subdivisions=5, radius=0.20)
    
    for v in base_bm.verts:
        x, y, z = v.co.x, v.co.y, v.co.z
        angle = math.atan2(y, x)
        dist_2d = math.hypot(x, y)
        
        # Organic lobed foot contours (starburst/root shapes extending onto substrate)
        lobe_factor = 1.0 + 0.32 * math.sin(angle * 5.0 + 0.5) + 0.20 * math.cos(angle * 3.0 - 0.8)
        
        # Flatten bottom to sit naturally on origin plane
        new_z = z * 0.38
        if new_z < 0.0:
            new_z *= 0.15
            
        # Multi-scale organic surface noise
        n1 = (math.sin(x * 30.0) * math.cos(y * 30.0) * math.sin(z * 30.0)) * 0.010
        n2 = (math.sin(angle * 12.0 + dist_2d * 35.0)) * 0.007
        
        v.co.x = x * lobe_factor + n1
        v.co.y = y * lobe_factor + n2
        v.co.z = new_z + 0.025 + n1 * 0.5

    base_bm.to_mesh(mesh)
    base_bm.free()
    main_bm.from_mesh(mesh)

    # -------------------------------------------------------------
    # 2. SPLAYED TUBE FINGERS (Hand-like fan layout with hollow tips)
    # -------------------------------------------------------------
    # Tuple format: (height, radius_base, radius_mid, radius_top, tilt_deg, azim_deg, offset_dist)
    tubes_data = [
        # Center core upright tubes
        (0.35, 0.045, 0.030, 0.026,   5,   30, 0.015),
        (0.32, 0.042, 0.028, 0.024,   8,  210, 0.020),
        (0.37, 0.048, 0.032, 0.027,  10,  120, 0.022),
        
        # Inner-middle splayed ring
        (0.39, 0.050, 0.033, 0.028,  18,   10, 0.048),
        (0.41, 0.052, 0.035, 0.029,  22,   75, 0.055),
        (0.33, 0.044, 0.030, 0.025,  17,  150, 0.045),
        (0.38, 0.048, 0.033, 0.028,  23,  225, 0.052),
        (0.40, 0.050, 0.034, 0.029,  21,  300, 0.056),

        # Outer hand-like splayed ring (leaning outward significantly)
        (0.27, 0.040, 0.026, 0.022,  36,   35, 0.080),
        (0.30, 0.043, 0.028, 0.023,  42,  100, 0.088),
        (0.25, 0.038, 0.025, 0.020,  35,  170, 0.078),
        (0.29, 0.042, 0.027, 0.022,  44,  245, 0.085),
        (0.26, 0.040, 0.026, 0.021,  45,  320, 0.082),
        
        # Outer low side shoots
        (0.20, 0.035, 0.022, 0.018,  48,   60, 0.098),
        (0.22, 0.037, 0.023, 0.019,  50,  280, 0.094),
    ]

    segments_r = 24  # Radial resolution
    segments_h = 30  # Vertical resolution

    for height, r_base, r_mid, r_top, tilt_deg, azim_deg, offset_dist in tubes_data:
        tube_bm = bmesh.new()
        
        tilt_rad = math.radians(tilt_deg)
        azim_rad = math.radians(azim_deg)
        dir_vec = Vector((math.cos(azim_rad), math.sin(azim_rad), 0.0))

        outer_rings = []

        # Outer cylinder wall with organic flared root blending and granular polyp bumps
        for j in range(segments_h + 1):
            t = j / segments_h
            z = t * height

            # Radius profile curve (smooth flare at base to blend into mound, tapered mid-shaft)
            if t < 0.18:
                f = (0.18 - t) / 0.18
                r = r_mid + (r_base - r_mid) * (f ** 1.6)
            elif t < 0.65:
                r = r_mid + (t - 0.18) / 0.47 * (r_mid * 1.06 - r_mid)
            else:
                r = r_mid * 1.06 + (t - 0.65) / 0.35 * (r_top - r_mid * 1.06)

            ring_verts = []
            for i in range(segments_r):
                angle = 2.0 * math.pi * i / segments_r
                
                # Granular polyp bumps integrated directly into vertex offsets
                b1 = math.sin(angle * 10.0 + t * 45.0) * 0.35
                b2 = math.cos(angle * 14.0 - t * 30.0) * 0.35
                b3 = random.uniform(-0.12, 0.12)
                bump = (b1 + b2 + b3) * 0.075 * r
                
                # Dampen bump right at the base root for smooth blending
                if t < 0.1:
                    bump *= (t / 0.1)

                r_eff = r + bump
                x = r_eff * math.cos(angle)
                y = r_eff * math.sin(angle)

                v = tube_bm.verts.new((x, y, z))
                ring_verts.append(v)
            outer_rings.append(ring_verts)

        # Construct outer cylinder faces
        for j in range(segments_h):
            r1 = outer_rings[j]
            r2 = outer_rings[j + 1]
            for i in range(segments_r):
                i_next = (i + 1) % segments_r
                tube_bm.faces.new([r1[i], r1[i_next], r2[i_next], r2[i]])

        # ---------------------------------------------------------
        # HOLLOW OPEN TUBE TIP (Deep internal aperture cavity)
        # ---------------------------------------------------------
        rim_outer = outer_rings[-1]
        wall_thickness = 0.22 * r_top
        r_cavity_top = r_top - wall_thickness
        
        # Flat top lip rim
        lip_ring = []
        for i in range(segments_r):
            angle = 2.0 * math.pi * i / segments_r
            x = r_cavity_top * math.cos(angle)
            y = r_cavity_top * math.sin(angle)
            v = tube_bm.verts.new((x, y, height))
            lip_ring.append(v)

        # Connect top outer rim to top lip ring
        for i in range(segments_r):
            i_next = (i + 1) % segments_r
            tube_bm.faces.new([rim_outer[i], rim_outer[i_next], lip_ring[i_next], lip_ring[i]])

        # Inner cavity going deep inside the finger tube (55% depth)
        cavity_depth = height * 0.55
        cavity_h_segs = 12
        prev_cav_ring = lip_ring

        for j in range(1, cavity_h_segs + 1):
            t_in = j / cavity_h_segs
            z_in = height - (t_in * cavity_depth)
            r_in = r_cavity_top * (1.0 - 0.25 * t_in)

            cav_ring = []
            for i in range(segments_r):
                angle = 2.0 * math.pi * i / segments_r
                in_bump = math.sin(angle * 8.0 + t_in * 20.0) * 0.03 * r_in
                x = (r_in + in_bump) * math.cos(angle)
                y = (r_in + in_bump) * math.sin(angle)
                v = tube_bm.verts.new((x, y, z_in))
                cav_ring.append(v)

            # Inner wall faces facing inward toward central tube axis
            for i in range(segments_r):
                i_next = (i + 1) % segments_r
                tube_bm.faces.new([prev_cav_ring[i_next], prev_cav_ring[i], cav_ring[i], cav_ring[i_next]])
            prev_cav_ring = cav_ring

        # Bottom cap of inner cavity (facing UP inside the cavity)
        tube_bm.faces.new(list(reversed(prev_cav_ring)))

        # Deform tube along curved path to splay outward organically
        base_pos = dir_vec * offset_dist

        for v in tube_bm.verts:
            z = v.co.z
            t = z / height

            # Quadratic outward splay bending
            bend_mag = (t ** 1.25) * height * math.sin(tilt_rad)
            
            # Subtle organic curvature wave
            wave_x = math.sin(t * math.pi * 1.4 + azim_rad) * 0.014 * height
            wave_y = math.cos(t * math.pi * 1.4 + azim_rad) * 0.014 * height

            offset = dir_vec * bend_mag + Vector((wave_x, wave_y, 0.0)) + base_pos

            v.co.x += offset.x
            v.co.y += offset.y
            v.co.z = z * math.cos(tilt_rad * 0.45)

        # Merge tube into main bmesh
        temp_mesh = bpy.data.meshes.new("TempTube")
        tube_bm.to_mesh(temp_mesh)
        main_bm.from_mesh(temp_mesh)
        bpy.data.meshes.remove(temp_mesh)
        tube_bm.free()

    # Recalculate face normals and finalize mesh
    bmesh.ops.recalc_face_normals(main_bm, faces=main_bm.faces)
    main_bm.to_mesh(mesh)
    main_bm.free()

    # Shade smooth
    for poly in mesh.polygons:
        poly.use_smooth = True

    # Subdivision surface modifier for smooth organic curves
    subsurf = obj.modifiers.new(name="Subsurf", type='SUBSURF')
    subsurf.levels = 2
    subsurf.render_levels = 2

    # Primary polyp displacement (Voronoi bumps)
    disp_polyps = obj.modifiers.new(name="PolypBumps", type='DISPLACE')
    tex_polyps = bpy.data.textures.new("PolypVoronoiTex", type='VORONOI')
    tex_polyps.noise_scale = 0.012
    tex_polyps.intensity = 1.0
    disp_polyps.texture = tex_polyps
    disp_polyps.strength = 0.005
    disp_polyps.mid_level = 0.5

    # Secondary granular surface micro-roughness (Clouds noise)
    disp_grain = obj.modifiers.new(name="GranularTexture", type='DISPLACE')
    tex_grain = bpy.data.textures.new("GranularNoiseTex", type='CLOUDS')
    tex_grain.noise_scale = 0.004
    disp_grain.texture = tex_grain
    disp_grain.strength = 0.0022
    disp_grain.mid_level = 0.5

    return obj

def create_coral_material():
    """Creates procedural material with sandy beige, olive-green crevices, and pink blush highlights."""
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
    mix_olive.inputs[6].default_value = (0.83, 0.72, 0.58, 1.0)  # Beige
    mix_olive.inputs[7].default_value = (0.35, 0.40, 0.24, 1.0)  # Olive Green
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
