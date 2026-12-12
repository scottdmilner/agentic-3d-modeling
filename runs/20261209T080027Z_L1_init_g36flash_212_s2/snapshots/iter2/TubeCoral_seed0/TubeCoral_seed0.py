import bpy
import bmesh
import math
import random
from mathutils import Vector

def clear_scene():
    """Clear all existing objects and data from the scene."""
    bpy.ops.wm.read_factory_settings(use_empty=True)

def get_path_point(t, height, tilt_rad, azim_rad, offset_dist, curve_factor):
    """Calculates 3D position along a curved organic tube spine path."""
    dir_xy = Vector((math.cos(azim_rad), math.sin(azim_rad), 0.0))
    perp_xy = Vector((-math.sin(azim_rad), math.cos(azim_rad), 0.0))

    # Quadratic outward bending
    bend = (t ** 1.35) * height * math.sin(tilt_rad) * curve_factor
    
    # Organic multi-frequency wave distortion along height
    wobble1 = math.sin(t * math.pi * 2.2 + azim_rad) * 0.014 * height
    wobble2 = math.cos(t * math.pi * 1.8 + azim_rad) * 0.010 * height

    pos = dir_xy * (offset_dist + bend) + perp_xy * wobble1
    pos.z = 0.02 + t * height * math.cos(tilt_rad) + wobble2
    return pos

def get_path_frame(t, height, tilt_rad, azim_rad, offset_dist, curve_factor):
    """Computes local orthonormal coordinate frame (U, V, Tangent) along spine."""
    dt = 0.005
    p_prev = get_path_point(max(0.0, t - dt), height, tilt_rad, azim_rad, offset_dist, curve_factor)
    p_next = get_path_point(min(1.0, t + dt), height, tilt_rad, azim_rad, offset_dist, curve_factor)
    tangent = (p_next - p_prev).normalized()

    # Reference vector for frame construction
    ref = Vector((0.0, 0.0, 1.0))
    if abs(tangent.dot(ref)) > 0.85:
        ref = Vector((1.0, 0.0, 0.0))
    
    u_axis = tangent.cross(ref).normalized()
    v_axis = tangent.cross(u_axis).normalized()
    return u_axis, v_axis, tangent

def build_tube_coral():
    """Generates a detailed 3D tube coral mesh with open hollow apertures and organic splay."""
    
    mesh = bpy.data.meshes.new("TubeCoralMesh")
    obj = bpy.data.objects.new("TubeCoral", mesh)
    bpy.context.scene.collection.objects.link(obj)

    main_bm = bmesh.new()

    # 1. Base Coral Mound (Irregular organic tissue/rock fusion base)
    base_bm = bmesh.new()
    bmesh.ops.create_icosphere(base_bm, subdivisions=5, radius=0.13)
    
    for v in base_bm.verts:
        # Scale to flattened organic mound shape
        v.co.x *= 1.45
        v.co.y *= 1.25
        v.co.z *= 0.35
        v.co.z += 0.02
        
        # Multi-frequency noise deformation for irregular rock contour
        r_xy = math.hypot(v.co.x, v.co.y)
        ang = math.atan2(v.co.y, v.co.x)
        
        n1 = math.sin(ang * 5.0 + v.co.z * 12.0) * 0.016
        n2 = math.cos(ang * 7.0 - r_xy * 18.0) * 0.012
        n3 = math.sin(v.co.x * 32.0) * math.cos(v.co.y * 32.0) * 0.007
        
        v.co += Vector((n1 * math.cos(ang), n1 * math.sin(ang), n2 + n3))
        
        # Flatten bottom slightly to rest naturally
        if v.co.z < 0.0:
            v.co.z *= 0.2

    temp_mesh = bpy.data.meshes.new("TempBase")
    base_bm.to_mesh(temp_mesh)
    main_bm.from_mesh(temp_mesh)
    bpy.data.meshes.remove(temp_mesh)
    base_bm.free()

    # 2. Parametric layout for splayed hand-like tubes
    # Format: (height, radius_base, radius_mid, radius_top, tilt_deg, azim_deg, offset_dist, curve_factor)
    tubes_data = [
        # Center core tubes (tallest, upright)
        (0.38, 0.028, 0.032, 0.024,  7,  45, 0.015, 0.85),
        (0.35, 0.026, 0.030, 0.022, 10, 190, 0.018, 0.90),
        (0.40, 0.030, 0.035, 0.025, 12, 120, 0.020, 0.75),
        (0.36, 0.027, 0.031, 0.023, 14, 300, 0.022, 1.00),

        # Middle ring (leaning outward moderately)
        (0.42, 0.031, 0.036, 0.026, 22,  10, 0.045, 1.10),
        (0.44, 0.032, 0.037, 0.027, 26,  70, 0.052, 1.20),
        (0.37, 0.028, 0.033, 0.024, 21, 150, 0.042, 1.05),
        (0.41, 0.030, 0.035, 0.025, 27, 225, 0.050, 1.30),
        (0.43, 0.031, 0.036, 0.026, 25, 285, 0.054, 1.15),
        (0.39, 0.029, 0.034, 0.025, 24, 340, 0.048, 1.00),

        # Outer splayed fan ring (leaning outward strongly, hand-like fan)
        (0.31, 0.025, 0.029, 0.021, 38,  35, 0.078, 1.40),
        (0.33, 0.026, 0.030, 0.022, 44,  95, 0.085, 1.50),
        (0.28, 0.023, 0.027, 0.019, 36, 160, 0.072, 1.30),
        (0.32, 0.025, 0.029, 0.021, 46, 235, 0.088, 1.60),
        (0.30, 0.024, 0.028, 0.020, 48, 310, 0.082, 1.50),
        (0.27, 0.022, 0.026, 0.018, 42, 270, 0.076, 1.40),
    ]

    segments_r = 32  # High radial resolution
    segments_h = 32  # High vertical resolution
    cavity_steps = 10 # Resolution for interior cavity depth

    random.seed(101)

    for height, r_base, r_mid, r_top, tilt_deg, azim_deg, offset_dist, curve_factor in tubes_data:
        tube_bm = bmesh.new()
        
        tilt_rad = math.radians(tilt_deg)
        azim_rad = math.radians(azim_deg)

        rings = []

        # Build outer cylinder wall with organic tapering and granular polyp bumps
        for j in range(segments_h + 1):
            t = j / segments_h
            p_center = get_path_point(t, height, tilt_rad, azim_rad, offset_dist, curve_factor)
            u, v, _ = get_path_frame(t, height, tilt_rad, azim_rad, offset_dist, curve_factor)

            # Radius envelope: flared base merging into mound, bulbous mid, tapered neck
            if t < 0.15:
                # Flared root merging with base
                flare = ((0.15 - t) / 0.15) ** 2
                r = r_base * (1.0 + 0.65 * flare)
            elif t < 0.60:
                t_mid = (t - 0.15) / 0.45
                r = r_base + (r_mid - r_base) * math.sin(t_mid * math.pi * 0.5)
            else:
                t_top = (t - 0.60) / 0.40
                r = r_mid + (r_top - r_mid) * t_top

            ring_verts = []
            for i in range(segments_r):
                ang = 2.0 * math.pi * i / segments_r
                
                # Granular polyp bump displacement integrated directly on mesh
                polyp_bump = (
                    math.sin(ang * 14.0 + t * 45.0) * 0.35 +
                    math.cos(ang * 9.0 - t * 30.0) * 0.35 +
                    math.sin(ang * 22.0 + t * 75.0) * 0.20
                ) * 0.08 * r

                r_eff = r + polyp_bump
                v_pos = p_center + (r_eff * math.cos(ang)) * u + (r_eff * math.sin(ang)) * v
                ring_verts.append(tube_bm.verts.new(v_pos))

            rings.append(ring_verts)

        # Connect outer wall faces
        for j in range(segments_h):
            r1 = rings[j]
            r2 = rings[j + 1]
            for i in range(segments_r):
                i_next = (i + 1) % segments_r
                tube_bm.faces.new([r1[i], r1[i_next], r2[i_next], r2[i]])

        # Create open top aperture (rim lip + deep hollow inner cavity)
        outer_top_ring = rings[-1]
        p_top = get_path_point(1.0, height, tilt_rad, azim_rad, offset_dist, curve_factor)
        u_top, v_top, _ = get_path_frame(1.0, height, tilt_rad, azim_rad, offset_dist, curve_factor)

        # Top lip rim inner boundary
        r_rim_in = r_top * 0.68
        rim_ring = []
        for i in range(segments_r):
            ang = 2.0 * math.pi * i / segments_r
            v_pos = p_top + (r_rim_in * math.cos(ang)) * u_top + (r_rim_in * math.sin(ang)) * v_top
            rim_ring.append(tube_bm.verts.new(v_pos))

        # Top rim lip face ring
        for i in range(segments_r):
            i_next = (i + 1) % segments_r
            tube_bm.faces.new([outer_top_ring[i], outer_top_ring[i_next], rim_ring[i_next], rim_ring[i]])

        # Descending inner cavity wall (hollow pipe interior)
        cavity_depth = 0.45  # Cavity extends down 45% of tube height
        prev_cav_ring = rim_ring

        for k in range(1, cavity_steps + 1):
            t_cav = k / cavity_steps
            t_path = 1.0 - (t_cav * cavity_depth)
            
            p_cav = get_path_point(t_path, height, tilt_rad, azim_rad, offset_dist, curve_factor)
            u_c, v_c, _ = get_path_frame(t_path, height, tilt_rad, azim_rad, offset_dist, curve_factor)

            # Slight inner taper downward
            r_cav = r_rim_in * (1.0 - 0.25 * t_cav)
            
            curr_cav_ring = []
            for i in range(segments_r):
                ang = 2.0 * math.pi * i / segments_r
                inner_noise = math.sin(ang * 8.0 + k * 2.0) * 0.03 * r_cav
                r_eff_in = r_cav + inner_noise
                v_pos = p_cav + (r_eff_in * math.cos(ang)) * u_c + (r_eff_in * math.sin(ang)) * v_c
                curr_cav_ring.append(tube_bm.verts.new(v_pos))

            # Cavity wall faces (pointing inwards)
            for i in range(segments_r):
                i_next = (i + 1) % segments_r
                tube_bm.faces.new([prev_cav_ring[i], prev_cav_ring[i_next], curr_cav_ring[i_next], curr_cav_ring[i]])
            
            prev_cav_ring = curr_cav_ring

        # Close bottom floor of the hollow inner cavity
        tube_bm.faces.new(list(reversed(prev_cav_ring)))

        # Merge tube into main bmesh
        temp_mesh = bpy.data.meshes.new("TempTube")
        tube_bm.to_mesh(temp_mesh)
        main_bm.from_mesh(temp_mesh)
        bpy.data.meshes.remove(temp_mesh)
        tube_bm.free()

    # Recalculate face normals for consistent outward orientation
    bmesh.ops.recalc_face_normals(main_bm, faces=main_bm.faces)
    main_bm.to_mesh(mesh)
    main_bm.free()

    # Smooth shading
    for poly in mesh.polygons:
        poly.use_smooth = True

    # Subdivision surface modifier for smooth organic curvature
    subsurf = obj.modifiers.new(name="Subsurf", type='SUBSURF')
    subsurf.levels = 2
    subsurf.render_levels = 2

    # Procedural Voronoi displacement for dense granular polyp bumps
    disp_polyps = obj.modifiers.new(name="PolypBumps", type='DISPLACE')
    tex_polyps = bpy.data.textures.new("PolypVoronoiTex", type='VORONOI')
    tex_polyps.noise_scale = 0.012
    tex_polyps.intensity = 1.0
    disp_polyps.texture = tex_polyps
    disp_polyps.strength = 0.005
    disp_polyps.mid_level = 0.5

    return obj

def main():
    clear_scene()
    build_tube_coral()

if __name__ == "__main__":
    main()
