import bpy
import bmesh
import math
import random
from mathutils import Vector

def clear_scene():
    """Clear default objects."""
    bpy.ops.wm.read_factory_settings(use_empty=True)

def build_tube_coral():
    """Builds a multi-tube finger coral cluster with splayed arrangement and polyp bumps."""
    mesh = bpy.data.meshes.new("TubeCoralMesh")
    obj = bpy.data.objects.new("TubeCoral", mesh)
    bpy.context.scene.collection.objects.link(obj)

    main_bm = bmesh.new()

    # Create shared base mound
    base_bm = bmesh.new()
    bmesh.ops.create_icosphere(base_bm, subdivisions=4, radius=0.18)
    for v in base_bm.verts:
        v.co.x *= 1.4
        v.co.y *= 1.2
        v.co.z *= 0.4
        if v.co.z < 0:
            v.co.z *= 0.2
        # Organic surface noise
        n = math.sin(v.co.x * 15.0) * math.cos(v.co.y * 15.0) * 0.015
        v.co += Vector((n, n, n))
    base_bm.to_mesh(mesh)
    base_bm.free()
    main_bm.from_mesh(mesh)

    # Tube parameters: (height, radius_bottom, radius_mid, radius_top, tilt_deg, azim_deg, offset_r)
    tubes_data = [
        # Center core tubes (upright, taller, thick)
        (0.48, 0.045, 0.048, 0.042,  5,   30, 0.025),
        (0.44, 0.042, 0.046, 0.040,  8,  160, 0.030),
        (0.50, 0.046, 0.050, 0.043, 10,  270, 0.028),

        # Inner ring (modest tilt)
        (0.42, 0.040, 0.045, 0.038, 18,   10, 0.065),
        (0.45, 0.043, 0.047, 0.041, 22,   85, 0.070),
        (0.39, 0.039, 0.043, 0.037, 20,  140, 0.060),
        (0.43, 0.041, 0.046, 0.039, 24,  215, 0.068),
        (0.46, 0.044, 0.048, 0.040, 21,  305, 0.072),

        # Outer splayed ring (hand-like fanning outward)
        (0.34, 0.036, 0.040, 0.034, 35,   35, 0.110),
        (0.37, 0.038, 0.042, 0.035, 38,   105, 0.115),
        (0.32, 0.035, 0.038, 0.033, 36,  175, 0.105),
        (0.36, 0.037, 0.041, 0.035, 42,  245, 0.120),
        (0.33, 0.036, 0.039, 0.034, 40,  320, 0.112),
    ]

    segments_r = 20
    segments_h = 24

    random.seed(101)

    for height, r_base, r_mid, r_top, tilt_deg, azim_deg, offset_dist in tubes_data:
        tube_bm = bmesh.new()
        tilt_rad = math.radians(tilt_deg)
        azim_rad = math.radians(azim_deg)
        dir_vec = Vector((math.cos(azim_rad), math.sin(azim_rad), 0.0))

        rings = []

        # Outer wall with procedural polyp bump displacement on vertices
        for j in range(segments_h + 1):
            t = j / segments_h
            z = t * height

            # Radius profile
            if t < 0.5:
                r = r_base + (r_mid - r_base) * (t / 0.5)
            else:
                r = r_mid + (r_top - r_mid) * ((t - 0.5) / 0.5)

            ring_verts = []
            for i in range(segments_r):
                angle = 2.0 * math.pi * i / segments_r
                
                # Granular polyp bumps
                bump = (math.sin(angle * 8.0 + t * 35.0) * 0.4 +
                        math.cos(angle * 12.0 - t * 25.0) * 0.3 +
                        random.uniform(-0.15, 0.15)) * 0.12 * r
                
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

        # Hollow cavity inside the tube tip (aperture)
        cavity_depth = height * 0.30
        cavity_segments = 5
        r_inner = r_top * 0.70
        prev_ring = rings[-1]

        for j in range(1, cavity_segments + 1):
            t_in = j / cavity_segments
            z = height - (t_in * cavity_depth)
            r_in = r_inner * (1.0 - 0.25 * t_in)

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

        # Bottom face of inner cavity cup
        tube_bm.faces.new(prev_ring)

        # Curve and splay tube outward
        base_pos = dir_vec * offset_dist
        for v in tube_bm.verts:
            z = v.co.z
            t = z / height
            bend_mag = (t ** 1.3) * height * math.sin(tilt_rad)
            offset = dir_vec * bend_mag + base_pos
            v.co.x += offset.x
            v.co.y += offset.y
            v.co.z = z * math.cos(tilt_rad * 0.5)

        # Merge into main bmesh
        temp_mesh = bpy.data.meshes.new("TempTube")
        tube_bm.to_mesh(temp_mesh)
        main_bm.from_mesh(temp_mesh)
        bpy.data.meshes.remove(temp_mesh)
        tube_bm.free()

    bmesh.ops.recalc_face_normals(main_bm, faces=main_bm.faces)
    main_bm.to_mesh(mesh)
    main_bm.free()

    # Shade smooth
    for poly in mesh.polygons:
        poly.use_smooth = True

    # Subdivision modifier
    subsurf = obj.modifiers.new(name="Subsurf", type='SUBSURF')
    subsurf.levels = 2
    subsurf.render_levels = 2

    return obj

def create_coral_material():
    """Creates material with sandy beige, muted olive-green, and pink blush via ColorRamp."""
    mat = bpy.data.materials.new(name="TubeCoralMaterial")
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    links = mat.node_tree.links
    nodes.clear()

    # Output & BSDF
    out_node = nodes.new('ShaderNodeOutputMaterial')
    out_node.location = (700, 0)

    bsdf = nodes.new('ShaderNodeBsdfPrincipled')
    bsdf.location = (350, 0)
    links.new(bsdf.outputs['BSDF'], out_node.inputs['Surface'])

    # BSDF Settings
    bsdf.inputs['Roughness'].default_value = 0.85
    if 'Subsurface Weight' in bsdf.inputs:
        bsdf.inputs['Subsurface Weight'].default_value = 0.15
    elif 'Subsurface' in bsdf.inputs:
        bsdf.inputs['Subsurface'].default_value = 0.15

    if 'Subsurface Color' in bsdf.inputs:
        bsdf.inputs['Subsurface Color'].default_value = (0.85, 0.55, 0.45, 1.0)

    # Texture Coordinates
    tex_coord = nodes.new('ShaderNodeTexCoord')
    tex_coord.location = (-900, 0)

    # Noise for organic color variation
    noise_tex = nodes.new('ShaderNodeTexNoise')
    noise_tex.location = (-700, 150)
    noise_tex.inputs['Scale'].default_value = 12.0
    noise_tex.inputs['Detail'].default_value = 5.0
    noise_tex.inputs['Roughness'].default_value = 0.60
    links.new(tex_coord.outputs['Object'], noise_tex.inputs['Vector'])

    # Map Z height for color distribution
    sep_xyz = nodes.new('ShaderNodeSeparateXYZ')
    sep_xyz.location = (-700, -150)
    links.new(tex_coord.outputs['Object'], sep_xyz.inputs['Vector'])

    # Combine Z gradient and noise factor
    add_math = nodes.new('ShaderNodeMath')
    add_math.operation = 'ADD'
    add_math.location = (-480, 0)
    links.new(sep_xyz.outputs['Z'], add_math.inputs[0])
    links.new(noise_tex.outputs['Factor'], add_math.inputs[1])

    # ColorRamp for Sandy Beige, Olive Green, and Pink Blush
    ramp = nodes.new('ShaderNodeValToRGB')
    ramp.location = (-260, 0)
    
    # Configure gradient stops
    ramp.color_ramp.elements[0].position = 0.05
    ramp.color_ramp.elements[0].color = (0.32, 0.38, 0.22, 1.0)  # Muted Olive Green (base/crevices)
    
    e1 = ramp.color_ramp.elements.new(0.35)
    e1.color = (0.82, 0.72, 0.58, 1.0)  # Warm Sandy Beige (main body)

    e2 = ramp.color_ramp.elements.new(0.70)
    e2.color = (0.85, 0.54, 0.58, 1.0)  # Subtle Pink Blush (upper mid)

    ramp.color_ramp.elements[-1].position = 0.95
    ramp.color_ramp.elements[-1].color = (0.88, 0.75, 0.65, 1.0)  # Light Beige Tip

    links.new(add_math.outputs['Value'], ramp.inputs['Facing'] if 'Facing' in ramp.inputs else ramp.inputs[0])
    links.new(ramp.outputs['Color'], bsdf.inputs['Base Color'])

    # Dense Voronoi polyp bump map
    voronoi_tex = nodes.new('ShaderNodeTexVoronoi')
    voronoi_tex.location = (-480, -300)
    voronoi_tex.inputs['Scale'].default_value = 65.0
    links.new(tex_coord.outputs['Object'], voronoi_tex.inputs['Vector'])

    bump = nodes.new('ShaderNodeBump')
    bump.location = (100, -250)
    bump.inputs['Strength'].default_value = 0.55
    bump.inputs['Distance'].default_value = 0.005
    links.new(voronoi_tex.outputs['Distance'], bump.inputs['Height'])
    links.new(bump.outputs['Normal'], bsdf.inputs['Normal'])

    return mat

def main():
    clear_scene()
    coral_obj = build_tube_coral()
    coral_mat = create_coral_material()
    coral_obj.data.materials.append(coral_mat)

if __name__ == "__main__":
    main()