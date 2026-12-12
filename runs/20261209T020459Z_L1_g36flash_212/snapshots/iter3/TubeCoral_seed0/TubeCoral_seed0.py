import bpy
import bmesh
import math
import random
from mathutils import Vector

def clear_scene():
    """Clear all existing objects and data from the scene."""
    bpy.ops.wm.read_factory_settings(use_empty=True)

def build_tube_coral():
    """Generates a detailed 3D tube coral mesh with organic splayed fingers."""
    
    mesh = bpy.data.meshes.new("TubeCoralMesh")
    obj = bpy.data.objects.new("TubeCoral", mesh)
    bpy.context.scene.collection.objects.link(obj)

    main_bm = bmesh.new()

    # Shared base mound
    base_bm = bmesh.new()
    bmesh.ops.create_icosphere(base_bm, subdivisions=4, radius=0.10)
    for v in base_bm.verts:
        v.co.x *= 1.25
        v.co.y *= 1.10
        v.co.z *= 0.35
        v.co.z += 0.02
        # Organic surface perturbation for base
        noise_val = (math.sin(v.co.x * 25.0) * math.cos(v.co.y * 25.0)) * 0.006
        v.co += Vector((noise_val, noise_val, noise_val * 0.5))
    
    base_bm.to_mesh(mesh)
    base_bm.free()
    main_bm.from_mesh(mesh)

    # Parametric layout for splayed tubes (hand-like arrangement)
    # Tuple format: (height, radius_base, radius_mid, radius_top, tilt_deg, azim_deg, offset_dist)
    tubes_data = [
        # Center core tubes (standing mostly upright)
        (0.30, 0.026, 0.029, 0.023,  6,   40, 0.015),
        (0.27, 0.024, 0.027, 0.021,  9,  220, 0.018),
        (0.32, 0.027, 0.030, 0.024, 11,  130, 0.020),

        # Middle ring (leaning outward moderately)
        (0.35, 0.029, 0.033, 0.026, 20,    5, 0.045),
        (0.37, 0.031, 0.035, 0.027, 24,   75, 0.050),
        (0.29, 0.026, 0.029, 0.023, 19,  145, 0.042),
        (0.33, 0.028, 0.032, 0.025, 25,  215, 0.048),
        (0.36, 0.030, 0.034, 0.026, 23,  290, 0.052),

        # Outer splayed ring (leaning outward significantly, forming the hand-like fan)
        (0.24, 0.022, 0.025, 0.019, 36,   32, 0.075),
        (0.27, 0.024, 0.027, 0.021, 40,   102, 0.082),
        (0.22, 0.021, 0.023, 0.018, 35,  168, 0.072),
        (0.25, 0.023, 0.026, 0.020, 42,  242, 0.080),
        (0.23, 0.022, 0.024, 0.019, 44,  318, 0.076),
    ]

    segments_r = 24  # Radial resolution
    segments_h = 28  # Vertical resolution

    random.seed(42)  # Deterministic procedural generation

    for height, r_base, r_mid, r_top, tilt_deg, azim_deg, offset_dist in tubes_data:
        tube_bm = bmesh.new()
        
        tilt_rad = math.radians(tilt_deg)
        azim_rad = math.radians(azim_deg)
        dir_vec = Vector((math.cos(azim_rad), math.sin(azim_rad), 0.0))

        rings = []

        # Outer cylinder wall with organic ribbing and granular polyp bumps
        for j in range(segments_h + 1):
            t = j / segments_h
            z = t * height

            # Radius profile curve (slightly bulbous mid-section, tapering near rim)
            if t < 0.5:
                r = r_base + (r_mid - r_base) * (t / 0.5)
            else:
                r = r_mid + (r_top - r_mid) * ((t - 0.5) / 0.5)

            ring_verts = []
            for i in range(segments_r):
                angle = 2.0 * math.pi * i / segments_r
                
                # Granular polyp bumps integrated directly into vertex offsets
                bump = (math.sin(angle * 10.0 + t * 40.0) * 0.35 + 
                        math.cos(angle * 6.0 - t * 20.0) * 0.45 +
                        random.uniform(-0.1, 0.1)) * 0.07 * r
                
                r_eff = r + bump
                x = r_eff * math.cos(angle)
                y = r_eff * math.sin(angle)

                v = tube_bm.verts.new((x, y, z))
                ring_verts.append(v)
            rings.append(ring_verts)

        # Build outer faces
        for j in range(segments_h):
            r1 = rings[j]
            r2 = rings[j + 1]
            for i in range(segments_r):
                i_next = (i + 1) % segments_r
                tube_bm.faces.new([r1[i], r1[i_next], r2[i_next], r2[i]])

        # Top aperture / hollow cup cavity inside the tube tip
        cavity_depth = height * 0.32
        cavity_segments = 6
        r_inner = r_top * 0.72

        prev_ring = rings[-1]

        for j in range(1, cavity_segments + 1):
            t_in = j / cavity_segments
            z = height - (t_in * cavity_depth)
            r_in = r_inner * (1.0 - 0.22 * t_in)

            ring_verts = []
            for i in range(segments_r):
                angle = 2.0 * math.pi * i / segments_r
                x = r_in * math.cos(angle)
                y = r_in * math.sin(angle)
                v = tube_bm.verts.new((x, y, z))
                ring_verts.append(v)

            for i in range(segments_r):
                i_next = (i + 1) % segments_r
                tube_bm.faces.new([prev_ring[i], prev_ring[i_next], ring_verts[i_next], ring_verts[i]])
            prev_ring = ring_verts

        # Bottom face of inner cavity
        tube_bm.faces.new(prev_ring)

        # Deform tube along curved path to splay outward
        base_pos = dir_vec * offset_dist

        for v in tube_bm.verts:
            z = v.co.z
            t = z / height

            # Quadratic bending outward vector
            bend_mag = (t ** 1.25) * height * math.sin(tilt_rad)
            
            # Subtle organic curvature wave
            wave_x = math.sin(t * math.pi * 1.5 + azim_rad) * 0.012 * height
            wave_y = math.cos(t * math.pi * 1.5 + azim_rad) * 0.012 * height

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

    # Recalculate normals and finalize mesh data
    bmesh.ops.recalc_face_normals(main_bm, faces=main_bm.faces)
    main_bm.to_mesh(mesh)
    main_bm.free()

    # Set shade smooth
    for poly in mesh.polygons:
        poly.use_smooth = True

    # Modifiers: Subdivision + Dual Procedural Displacement for dense polyp texture
    subsurf = obj.modifiers.new(name="Subsurf", type='SUBSURF')
    subsurf.levels = 2
    subsurf.render_levels = 2

    # Primary polyp displacement (Voronoi bumps)
    disp_polyps = obj.modifiers.new(name="PolypBumps", type='DISPLACE')
    tex_polyps = bpy.data.textures.new("PolypVoronoiTex", type='VORONOI')
    tex_polyps.noise_scale = 0.014
    tex_polyps.intensity = 0.9
    disp_polyps.texture = tex_polyps
    disp_polyps.strength = 0.0045
    disp_polyps.mid_level = 0.5

    # Secondary granular surface micro-roughness (Clouds noise)
    disp_grain = obj.modifiers.new(name="GranularTexture", type='DISPLACE')
    tex_grain = bpy.data.textures.new("GranularNoiseTex", type='CLOUDS')
    tex_grain.noise_scale = 0.005
    disp_grain.texture = tex_grain
    disp_grain.strength = 0.002
    disp_grain.mid_level = 0.5

    return obj

def create_coral_material():
    """Creates procedural material with sandy beige, olive-green crevices, and pink blush highlights."""
    mat = bpy.data.materials.new(name="TubeCoralMaterial")
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    links = mat.node_tree.links

    nodes.clear()

    # Material Output
    out_node = nodes.new(type='ShaderNodeOutputMaterial')
    out_node.location = (800, 0)

    # Principled BSDF
    bsdf = nodes.new(type='ShaderNodeBsdfPrincipled')
    bsdf.location = (400, 0)
    links.new(bsdf.outputs['BSDF'], out_node.inputs['Surface'])

    # Set BSDF defaults
    if 'Subsurface Weight' in bsdf.inputs:
        bsdf.inputs['Subsurface Weight'].default_value = 0.20
    elif 'Subsurface' in bsdf.inputs:
        bsdf.inputs['Subsurface'].default_value = 0.20

    if 'Subsurface Color' in bsdf.inputs:
        bsdf.inputs['Subsurface Color'].default_value = (0.88, 0.62, 0.52, 1.0)

    bsdf.inputs['Roughness'].default_value = 0.82

    # Texture Coordinate & Mapping
    tex_coord = nodes.new(type='ShaderNodeTexCoord')
    tex_coord.location = (-1000, 0)

    sep_xyz = nodes.new(type='ShaderNodeSeparateXYZ')
    sep_xyz.location = (-780, -150)
    links.new(tex_coord.outputs['Object'], sep_xyz.inputs['Vector'])

    # Noise texture for organic color patchiness
    noise_tex = nodes.new(type='ShaderNodeTexNoise')
    noise_tex.location = (-780, 200)
    noise_tex.inputs['Scale'].default_value = 14.0
    noise_tex.inputs['Detail'].default_value = 4.0
    noise_tex.inputs['Roughness'].default_value = 0.65

    # Voronoi texture for granular polyp pattern bump
    voronoi_tex = nodes.new(type='ShaderNodeTexVoronoi')
    voronoi_tex.location = (-780, -400)
    voronoi_tex.inputs['Scale'].default_value = 55.0

    # Color Palette:
    # Warm Sandy Beige: (0.83, 0.72, 0.58, 1.0)
    # Muted Olive Green: (0.35, 0.40, 0.24, 1.0)
    # Subtle Pink Blush: (0.85, 0.53, 0.56, 1.0)

    # Mix Beige with Olive-Green (more green near base / lower Z and in noise patches)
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

    # Mix in Pink Blush (highlights on upper tips and exposed tube curves)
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

    # High-frequency Bump Map for coarse, rough granular texture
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