import bpy
import bmesh
import math
import random
from mathutils import Vector, Matrix, Quaternion, noise

def clear_scene():
    bpy.ops.object.select_all(action='SELECT')
    bpy.ops.object.delete(confirm=False)
    
    # Remove unused data blocks
    for mesh in bpy.data.meshes:
        bpy.data.meshes.remove(mesh)
    for curve in bpy.data.curves:
        bpy.data.curves.remove(curve)

def get_stem_point_and_frame(t):
    """
    Returns position, tangent, normal, and binormal at parameter t in [0, 1].
    The stem curves upward gracefully from a tilted base.
    """
    # Spine curve definition
    z = 2.4 * t
    x = -0.4 * math.sin(math.pi * (t ** 0.85)) + 0.15 * (1.0 - t)
    y = 0.12 * math.sin(1.2 * math.pi * t)
    pos = Vector((x, y, z))

    # Analytical tangent calculation
    dz = 2.4
    dx = -0.4 * math.pi * 0.85 * (t ** -0.15 if t > 0.001 else 1.0) * math.cos(math.pi * (t ** 0.85)) - 0.15
    dy = 0.12 * 1.2 * math.pi * math.cos(1.2 * math.pi * t)
    tangent = Vector((dx, dy, dz)).normalized()

    # Initial frame vectors at t=0 angled for tilted base
    base_up = Vector((0.35, -0.1, 1.0)).normalized()
    if abs(tangent.dot(base_up)) > 0.95:
        ref = Vector((1.0, 0.0, 0.0))
    else:
        ref = base_up

    normal = tangent.cross(ref).cross(tangent).normalized()
    binormal = tangent.cross(normal).normalized()

    return pos, tangent, normal, binormal

def build_mushroom_mesh():
    bm = bmesh.new()

    # ==========================================
    # 1. STEM GEOMETRY
    # ==========================================
    num_stem_rings = 65
    num_stem_segs = 36
    stem_ring_verts = []

    for i in range(num_stem_rings):
        t = i / (num_stem_rings - 1)
        pos, tangent, normal, binormal = get_stem_point_and_frame(t)

        # Radial profile along stem length
        # Base flare (tilted root base) -> mid taper -> upper flare
        if t < 0.15:
            base_factor = (1.0 - (t / 0.15)) ** 2
            r = 0.22 * (1.0 + 1.35 * base_factor)
        elif t > 0.8:
            top_factor = (t - 0.8) / 0.2
            r = 0.16 + 0.10 * (top_factor ** 1.5)
        else:
            r = 0.16 + 0.02 * math.sin(t * math.pi * 2.0)

        ring = []
        for j in range(num_stem_segs):
            angle = (j / num_stem_segs) * math.pi * 2.0
            cos_a = math.cos(angle)
            sin_a = math.sin(angle)

            # Organic surface bumps & vertical fiber striations
            bump_p = Vector((cos_a * 2.5, sin_a * 2.5, t * 10.0))
            n_val = noise.fractal(bump_p, 2.0, 3, 0.5)
            
            # Vertical striae / shredding typical of wild stems
            striae = math.sin(angle * 18.0 + t * 4.0) * 0.008
            r_disp = r + n_val * 0.022 + striae

            # Base asymmetry for natural tilted root attachment
            if t < 0.1:
                r_disp *= (1.0 + 0.2 * cos_a * (1.0 - t / 0.1))

            offset = (normal * cos_a + binormal * sin_a) * r_disp
            v = bm.verts.new(pos + offset)
            ring.append(v)
        
        stem_ring_verts.append(ring)

    # Stem quad faces
    for i in range(num_stem_rings - 1):
        r1 = stem_ring_verts[i]
        r2 = stem_ring_verts[i + 1]
        for j in range(num_stem_segs):
            j_next = (j + 1) % num_stem_segs
            bm.faces.new([r1[j], r1[j_next], r2[j_next], r2[j]])

    # Bottom cap of the stem (tilted root base)
    bottom_ring = stem_ring_verts[0]
    b_center_pos = get_stem_point_and_frame(0.0)[0] - Vector((0.02, 0.01, 0.08))
    b_center = bm.verts.new(b_center_pos)
    for j in range(num_stem_segs):
        j_next = (j + 1) % num_stem_segs
        bm.faces.new([b_center, bottom_ring[j_next], bottom_ring[j]])

    # Mycelium / Dirt Clods around tilted base
    num_clods = 14
    for k in range(num_clods):
        c_angle = (k / num_clods) * math.pi * 2.0 + random.uniform(-0.2, 0.2)
        c_dist = random.uniform(0.25, 0.48)
        c_center = b_center_pos + Vector((math.cos(c_angle) * c_dist, math.sin(c_angle) * c_dist, random.uniform(-0.05, 0.08)))
        
        # Small organic blob mesh
        clod_verts = []
        c_sub = 8
        c_rad = random.uniform(0.04, 0.11)
        for ci in range(c_sub):
            ca = (ci / c_sub) * math.pi * 2.0
            cp = c_center + Vector((math.cos(ca) * c_rad, math.sin(ca) * c_rad, random.uniform(-0.02, 0.06)))
            clod_verts.append(bm.verts.new(cp))
        c_top = bm.verts.new(c_center + Vector((0, 0, c_rad * 1.2)))
        c_bot = bm.verts.new(c_center - Vector((0, 0, c_rad * 0.5)))
        for ci in range(c_sub):
            ci_next = (ci + 1) % c_sub
            bm.faces.new([c_top, clod_verts[ci], clod_verts[ci_next]])
            bm.faces.new([c_bot, clod_verts[ci_next], clod_verts[ci]])

    # ==========================================
    # 2. ANNULUS (RING / SKIRT ON STEM)
    # ==========================================
    skirt_t_idx = int(num_stem_rings * 0.78)
    skirt_ring = stem_ring_verts[skirt_t_idx]
    skirt_pos, _, skirt_norm, skirt_bin = get_stem_point_and_frame(0.78)
    
    skirt_outer_verts = []
    for j in range(num_stem_segs):
        angle = (j / num_stem_segs) * math.pi * 2.0
        cos_a = math.cos(angle)
        sin_a = math.sin(angle)
        
        # Pleated skirt flaring down and out
        pleat = math.sin(angle * 24.0) * 0.015
        skirt_r = 0.38 + pleat
        skirt_z_drop = -0.15 + math.cos(angle * 12.0) * 0.02
        
        offset = (skirt_norm * cos_a + skirt_bin * sin_a) * skirt_r + Vector((0, 0, skirt_z_drop))
        v = bm.verts.new(skirt_pos + offset)
        skirt_outer_verts.append(v)
        
    for j in range(num_stem_segs):
        j_next = (j + 1) % num_stem_segs
        bm.faces.new([skirt_ring[j], skirt_ring[j_next], skirt_outer_verts[j_next], skirt_outer_verts[j]])

    # ==========================================
    # 3. MUSHROOM CAP & GILLS
    # ==========================================
    cap_top_pos, cap_tangent, cap_norm, cap_bin = get_stem_point_and_frame(1.0)
    
    # Cap transformation matrix (aligned with top of stem)
    cap_rot = Matrix((cap_norm, cap_bin, cap_tangent)).transposed().to_4x4()
    cap_trans = Matrix.Translation(cap_top_pos)
    cap_mat = cap_trans @ cap_rot

    num_cap_rings = 32
    num_cap_segs = 128
    cap_radius = 1.45

    top_grid = []
    bot_grid = []

    for i in range(num_cap_rings):
        # Normalized radial coordinate (0 at apex, 1 at outer margin)
        v_rad = i / (num_cap_rings - 1)
        
        top_ring = []
        bot_ring = []

        for j in range(num_cap_segs):
            theta = (j / num_cap_segs) * math.pi * 2.0
            cos_t = math.cos(theta)
            sin_t = math.sin(theta)

            # Wavy organic rim margin
            rim_wobble = 1.0 + 0.04 * math.sin(5.0 * theta + 0.5) + 0.02 * math.sin(11.0 * theta) + 0.015 * math.cos(17.0 * theta)
            r_curr = v_rad * cap_radius * rim_wobble

            # Dome height profile (broad, slightly flattened cap with center umbo)
            z_dome = 0.42 * (1.0 - (v_rad ** 2.1))
            z_umbo = 0.06 * math.exp(-((v_rad / 0.25) ** 2))
            
            # Surface micro detail: radial wrinkles & fractal roughness
            radial_wrinkles = 0.012 * (v_rad ** 1.3) * math.sin(32.0 * theta + 3.0 * math.sin(6.0 * theta))
            cap_p_noise = Vector((cos_t * r_curr * 2.0, sin_t * r_curr * 2.0, z_dome * 3.0))
            z_noise = noise.fractal(cap_p_noise, 2.0, 4, 0.5) * 0.025

            z_top = z_dome + z_umbo + radial_wrinkles + z_noise

            # Thickness profile of cap (thickest near stem junction, thin at rim)
            thickness = 0.08 * (1.0 - (v_rad ** 1.5)) + 0.015
            z_bot = z_top - thickness

            # Local cap vectors
            pt_top_local = Vector((cos_t * r_curr, sin_t * r_curr, z_top))
            pt_bot_local = Vector((cos_t * r_curr, sin_t * r_curr, z_bot))

            # Transform to world space
            v_t = bm.verts.new(cap_mat @ pt_top_local)
            v_b = bm.verts.new(cap_mat @ pt_bot_local)

            top_ring.append(v_t)
            bot_ring.append(v_b)

        top_grid.append(top_ring)
        bot_grid.append(bot_ring)

    # Cap Top Surface Faces
    for i in range(num_cap_rings - 1):
        for j in range(num_cap_segs):
            j_next = (j + 1) % num_cap_segs
            bm.faces.new([
                top_grid[i][j],
                top_grid[i + 1][j],
                top_grid[i + 1][j_next],
                top_grid[i][j_next]
            ])

    # Cap Rim (closing top shell to bottom shell at outermost ring)
    outer_i = num_cap_rings - 1
    for j in range(num_cap_segs):
        j_next = (j + 1) % num_cap_segs
        bm.faces.new([
            top_grid[outer_i][j],
            top_grid[outer_i][j_next],
            bot_grid[outer_i][j_next],
            bot_grid[outer_i][j]
        ])

    # Cap Underside Surface Faces (Inner cavity skin where gills attach)
    # Stop before center hole where stem merges
    stem_attach_i = 4
    for i in range(stem_attach_i, num_cap_rings - 1):
        for j in range(num_cap_segs):
            j_next = (j + 1) % num_cap_segs
            bm.faces.new([
                bot_grid[i][j],
                bot_grid[i][j_next],
                bot_grid[i + 1][j_next],
                bot_grid[i + 1][i_next if (i_next := j_next) else j_next]
            ])

    # Connect cap underside cavity to stem top
    stem_top_ring = stem_ring_verts[-1]
    bot_attach_ring = bot_grid[stem_attach_i]
    for j in range(num_stem_segs):
        j_next = (j + 1) % num_stem_segs
        cap_j = int((j / num_stem_segs) * num_cap_segs)
        cap_j_next = int(((j + 1) / num_stem_segs) * num_cap_segs)
        
        bm.faces.new([
            stem_top_ring[j],
            stem_top_ring[j_next],
            bot_attach_ring[cap_j_next],
            bot_attach_ring[cap_j]
        ])

    # ==========================================
    # 4. HIGH-DETAIL PROCEDURAL GILLS
    # ==========================================
    # Generate tiered radial gills (Primary, Secondary, Tertiary)
    num_primary_gills = 64
    total_gill_slots = 256
    step_primary = total_gill_slots // num_primary_gills

    gill_angles = []

    for s in range(total_gill_slots):
        angle = (s / total_gill_slots) * math.pi * 2.0
        if s % step_primary == 0:
            # Primary gill: runs from near stem all the way to cap margin
            gill_angles.append((angle, 0.18, 0.96, 0.22))
        elif s % (step_primary // 2) == 0:
            # Secondary gill: runs from mid-cap to cap margin
            gill_angles.append((angle, 0.42, 0.96, 0.16))
        elif s % (step_primary // 4) == 0:
            # Tertiary gill: short outer blade near margin
            gill_angles.append((angle, 0.68, 0.96, 0.10))

    # Construct thin 3D geometry for each gill blade
    gill_segments = 14
    gill_half_thick = 0.0055

    for angle, r_start, r_end, max_depth in gill_angles:
        cos_g = math.cos(angle)
        sin_g = math.sin(angle)
        
        # Perpendicular vector for blade thickness
        perp_x = -sin_g * gill_half_thick
        perp_y = cos_g * gill_half_thick

        blade_left_top = []
        blade_right_top = []
        blade_left_bot = []
        blade_right_bot = []

        for k in range(gill_segments):
            frac = k / (gill_segments - 1)
            r_g = r_start + (r_end - r_start) * frac

            # Map r_g back to cap height profile
            v_rad = r_g / cap_radius
            v_rad = max(0.0, min(0.99, v_rad))

            rim_wobble = 1.0 + 0.04 * math.sin(5.0 * angle + 0.5) + 0.02 * math.sin(11.0 * angle)
            r_curr = r_g * rim_wobble

            z_dome = 0.42 * (1.0 - (v_rad ** 2.1))
            z_umbo = 0.06 * math.exp(-((v_rad / 0.25) ** 2))
            thickness = 0.08 * (1.0 - (v_rad ** 1.5)) + 0.015
            z_attach = z_dome + z_umbo - thickness

            # Gill depth profile along its length (tapers at both ends)
            depth_factor = math.sin(frac * math.pi) ** 0.85
            # Wavy edge profile along bottom of blade
            wavy_edge = 0.015 * math.sin(frac * math.pi * 6.0 + angle * 10.0)
            g_depth = max_depth * depth_factor + wavy_edge
            z_free = z_attach - g_depth

            pos_attach = Vector((cos_g * r_curr, sin_g * r_curr, z_attach))
            pos_free = Vector((cos_g * r_curr, sin_g * r_curr, z_free))

            # Left/Right offset vectors
            off = Vector((perp_x, perp_y, 0))

            v_lt = bm.verts.new(cap_mat @ (pos_attach + off))
            v_rt = bm.verts.new(cap_mat @ (pos_attach - off))
            v_lb = bm.verts.new(cap_mat @ (pos_free + off))
            v_rb = bm.verts.new(cap_mat @ (pos_free - off))

            blade_left_top.append(v_lt)
            blade_right_top.append(v_rt)
            blade_left_bot.append(v_lb)
            blade_right_bot.append(v_rb)

        # Build quad faces for the gill blade sides & bottom edge
        for k in range(gill_segments - 1):
            # Left side face
            bm.faces.new([
                blade_left_top[k],
                blade_left_top[k + 1],
                blade_left_bot[k + 1],
                blade_left_bot[k]
            ])
            # Right side face
            bm.faces.new([
                blade_right_top[k + 1],
                blade_right_top[k],
                blade_right_bot[k],
                blade_right_bot[k + 1]
            ])
            # Bottom exposed edge face
            bm.faces.new([
                blade_left_bot[k],
                blade_left_bot[k + 1],
                blade_right_bot[k + 1],
                blade_right_bot[k]
            ])

        # Inner and outer end cap faces for the blade
        bm.faces.new([blade_left_top[0], blade_left_bot[0], blade_right_bot[0], blade_right_top[0]])
        bm.faces.new([blade_left_top[-1], blade_right_top[-1], blade_right_bot[-1], blade_left_bot[-1]])

    # Cleanup and normal recalculation
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)

    # Convert BMesh to Mesh Object
    mesh_data = bpy.data.meshes.new("MushroomMesh")
    bm.to_mesh(mesh_data)
    bm.free()

    mushroom_obj = bpy.data.objects.new("Mushroom", mesh_data)
    bpy.context.collection.objects.link(mushroom_obj)
    bpy.context.view_layer.objects.active = mushroom_obj
    mushroom_obj.select_set(True)

    # Apply smooth shading
    for poly in mesh_data.polygons:
        poly.use_smooth = True

    # Add Subdivision Surface Modifier for smooth organic curves
    subd_mod = mushroom_obj.modifiers.new(name="Subdivision", type='SUBSURF')
    subd_mod.levels = 1
    subd_mod.render_levels = 2

    # Slight overall tilt adjustment to match "rendered from a slightly elevated perspective"
    mushroom_obj.rotation_euler = (math.radians(5), math.radians(-8), math.radians(15))

    return mushroom_obj

def main():
    clear_scene()
    build_mushroom_mesh()

if __name__ == "__main__":
    main()