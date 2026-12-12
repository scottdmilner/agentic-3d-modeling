import bpy
import bmesh
import math
import random
from mathutils import Vector, Matrix

def clear_scene():
    bpy.ops.object.select_all(action='SELECT')
    bpy.ops.object.delete(confirm=False)
    
    for mesh in list(bpy.data.meshes):
        bpy.data.meshes.remove(mesh)
    for curve in list(bpy.data.curves):
        bpy.data.curves.remove(curve)
    for mat in list(bpy.data.materials):
        bpy.data.materials.remove(mat)

def organic_noise(pos, scale=1.0):
    """Procedural multi-frequency noise for surface bumpiness."""
    x, y, z = pos.x * scale, pos.y * scale, pos.z * scale
    val = math.sin(x * 2.3 + z * 1.7) * math.cos(y * 2.1 + x * 1.1)
    val += 0.5 * math.sin(x * 4.7 - y * 3.3 + z * 2.9)
    val += 0.25 * math.sin(y * 8.5 + z * 9.1 - x * 4.3)
    val += 0.125 * math.sin(x * 17.1 + y * 15.3 + z * 13.7)
    return val * 0.35

def get_stem_pos(t):
    """Spine trajectory: starts tilted at base, curves smoothly upward."""
    z = 2.4 * t
    x = 0.45 * math.cos(t * math.pi * 0.5) - 0.45 * ((1.0 - t) ** 1.8)
    y = 0.15 * math.sin(t * math.pi * 0.85)
    return Vector((x, y, z))

def get_stem_frame(t):
    """Computes spine position and local coordinate frame at normalized parameter t."""
    pos = get_stem_pos(t)
    dt = 0.001
    t1 = max(0.0, t - dt)
    t2 = min(1.0, t + dt)
    tangent = (get_stem_pos(t2) - get_stem_pos(t1)).normalized()

    ref = Vector((0.0, 0.0, 1.0))
    if abs(tangent.dot(ref)) > 0.92:
        ref = Vector((1.0, 0.0, 0.0))

    normal = tangent.cross(ref).normalized()
    binormal = tangent.cross(normal).normalized()

    return pos, tangent, normal, binormal

def build_mushroom_mesh():
    bm = bmesh.new()

    num_segs = 48  # Radial resolution
    num_stem_rings = 40

    # ==========================================
    # 1. STEM GEOMETRY
    # ==========================================
    stem_ring_verts = []

    for i in range(num_stem_rings):
        t = i / (num_stem_rings - 1)
        pos, tangent, normal, binormal = get_stem_frame(t)

        # Profile: flared tilted root base -> slender mid-stem -> upper flare at cap
        if t < 0.20:
            flare = (1.0 - (t / 0.20)) ** 2
            r = 0.22 * (1.0 + 1.2 * flare)
        elif t > 0.82:
            top_flare = (t - 0.82) / 0.18
            r = 0.16 + 0.08 * (top_flare ** 1.3)
        else:
            r = 0.16 + 0.02 * math.sin(t * math.pi * 2.0)

        ring = []
        for j in range(num_segs):
            angle = (j / num_segs) * math.pi * 2.0
            cos_a = math.cos(angle)
            sin_a = math.sin(angle)

            # Surface bumpiness & longitudinal striae
            noise_pos = Vector((cos_a * 2.0, sin_a * 2.0, t * 8.0))
            bump = organic_noise(noise_pos, scale=1.5) * 0.024
            striae = math.sin(angle * 18.0 + t * 3.0) * 0.005
            r_disp = r + bump + striae

            # Base asymmetry
            if t < 0.12:
                r_disp *= (1.0 + 0.2 * cos_a * (1.0 - t / 0.12))

            offset = (normal * cos_a + binormal * sin_a) * r_disp
            v = bm.verts.new(pos + offset)
            ring.append(v)
            
        stem_ring_verts.append(ring)

    # Stem quad faces
    for i in range(num_stem_rings - 1):
        r1 = stem_ring_verts[i]
        r2 = stem_ring_verts[i + 1]
        for j in range(num_segs):
            j_next = (j + 1) % num_segs
            bm.faces.new([r1[j], r1[j_next], r2[j_next], r2[j]])

    # Closed bottom cap at root base
    bottom_ring = stem_ring_verts[0]
    b_center_pos, _, _, _ = get_stem_frame(0.0)
    b_center = bm.verts.new(b_center_pos - Vector((0.0, 0.0, 0.04)))
    for j in range(num_segs):
        j_next = (j + 1) % num_segs
        bm.faces.new([b_center, bottom_ring[j_next], bottom_ring[j]])

    # ==========================================
    # 2. ANNULUS (STEM RING / SKIRT)
    # ==========================================
    skirt_t = 0.74
    skirt_idx = int(num_stem_rings * skirt_t)
    skirt_stem_ring = stem_ring_verts[skirt_idx]
    skirt_pos, _, skirt_norm, skirt_bin = get_stem_frame(skirt_t)

    skirt_outer_verts = []
    for j in range(num_segs):
        angle = (j / num_segs) * math.pi * 2.0
        cos_a = math.cos(angle)
        sin_a = math.sin(angle)

        pleat = math.sin(angle * 20.0) * 0.012
        skirt_r = 0.35 + pleat
        skirt_z_drop = -0.12 + math.cos(angle * 8.0) * 0.01

        offset = (skirt_norm * cos_a + skirt_bin * sin_a) * skirt_r + Vector((0.0, 0.0, skirt_z_drop))
        v = bm.verts.new(skirt_pos + offset)
        skirt_outer_verts.append(v)

    for j in range(num_segs):
        j_next = (j + 1) % num_segs
        bm.faces.new([skirt_stem_ring[j], skirt_stem_ring[j_next], skirt_outer_verts[j_next], skirt_outer_verts[j]])

    # ==========================================
    # 3. BROAD MUSHROOM CAP
    # ==========================================
    cap_top_pos, cap_tangent, cap_norm, cap_bin = get_stem_frame(1.0)
    
    # Cap coordinate space matching top of stem
    cap_rot = Matrix((cap_norm, cap_bin, cap_tangent)).transposed().to_4x4()
    cap_trans = Matrix.Translation(cap_top_pos)
    cap_mat = cap_trans @ cap_rot

    num_cap_rings = 20
    cap_radius = 1.40
    r_stem_top = 0.24

    top_grid = []
    bot_grid = []

    # Apex vertex for top surface center
    top_apex_z = 0.44 + 0.08 + organic_noise(Vector((0, 0, 0.5)), scale=2.0) * 0.02
    top_apex = bm.verts.new(cap_mat @ Vector((0, 0, top_apex_z)))

    # Generate Top & Bottom radial cap rings
    for i in range(num_cap_rings):
        frac = (i + 1) / num_cap_rings
        
        top_ring = []
        bot_ring = []

        for j in range(num_segs):
            theta = (j / num_segs) * math.pi * 2.0
            cos_t = math.cos(theta)
            sin_t = math.sin(theta)

            # Organic undulating rim profile
            wobble = 1.0 + 0.03 * math.sin(5.0 * theta + 0.3) + 0.015 * math.sin(11.0 * theta)
            
            # Top surface radius
            r_top = frac * cap_radius * wobble
            v_rad_top = r_top / cap_radius

            # Convex umbrella dome height profile + central umbo bump
            z_dome_top = 0.44 * (1.0 - (v_rad_top ** 1.85))
            z_umbo_top = 0.08 * math.exp(-((v_rad_top / 0.22) ** 2))
            radial_wrinkles = 0.01 * (v_rad_top ** 1.2) * math.sin(24.0 * theta)
            surface_noise = organic_noise(Vector((cos_t * r_top, sin_t * r_top, z_dome_top)), scale=2.2) * 0.02

            z_top = z_dome_top + z_umbo_top + radial_wrinkles + surface_noise

            # Bottom surface radius
            bot_frac = i / (num_cap_rings - 1)
            r_bot = (r_stem_top + (cap_radius - r_stem_top) * bot_frac) * wobble
            v_rad_bot = r_bot / cap_radius

            z_dome_bot = 0.44 * (1.0 - (v_rad_bot ** 1.85))
            z_umbo_bot = 0.08 * math.exp(-((v_rad_bot / 0.22) ** 2))
            thickness = 0.065 * (1.0 - (bot_frac ** 1.3)) + 0.015
            z_bot = (z_dome_bot + z_umbo_bot) - thickness

            v_t = bm.verts.new(cap_mat @ Vector((cos_t * r_top, sin_t * r_top, z_top)))
            v_b = bm.verts.new(cap_mat @ Vector((cos_t * r_bot, sin_t * r_bot, z_bot)))

            top_ring.append(v_t)
            bot_ring.append(v_b)

        top_grid.append(top_ring)
        bot_grid.append(bot_ring)

    # Top surface center fan
    for j in range(num_segs):
        j_next = (j + 1) % num_segs
        bm.faces.new([top_apex, top_grid[0][j], top_grid[0][j_next]])

    # Top surface quads
    for i in range(num_cap_rings - 1):
        for j in range(num_segs):
            j_next = (j + 1) % num_segs
            bm.faces.new([
                top_grid[i][j],
                top_grid[i + 1][j],
                top_grid[i + 1][j_next],
                top_grid[i][j_next]
            ])

    # Outer cap rim quads
    outer_i = num_cap_rings - 1
    for j in range(num_segs):
        j_next = (j + 1) % num_segs
        bm.faces.new([
            top_grid[outer_i][j],
            top_grid[outer_i][j_next],
            bot_grid[outer_i][j_next],
            bot_grid[outer_i][j]
        ])

    # Bottom surface quads
    for i in range(num_cap_rings - 1):
        for j in range(num_segs):
            j_next = (j + 1) % num_segs
            bm.faces.new([
                bot_grid[i][j],
                bot_grid[i][j_next],
                bot_grid[i + 1][j_next],
                bot_grid[i + 1][j]
            ])

    # Junction connecting stem top to cap underside inner ring
    stem_top_ring = stem_ring_verts[-1]
    bot_inner_ring = bot_grid[0]
    for j in range(num_segs):
        j_next = (j + 1) % num_segs
        bm.faces.new([
            stem_top_ring[j],
            stem_top_ring[j_next],
            bot_inner_ring[j_next],
            bot_inner_ring[j]
        ])

    # ==========================================
    # 4. UNDERSIDE RADIAL GILLS
    # ==========================================
    total_gills = 80
    gill_segs = 8
    gill_thick = 0.005

    for g in range(total_gills):
        g_angle = (g / total_gills) * math.pi * 2.0
        cos_g = math.cos(g_angle)
        sin_g = math.sin(g_angle)

        if g % 4 == 0:
            r_in_f, r_out_f, max_depth = 0.20, 0.94, 0.18
        elif g % 2 == 0:
            r_in_f, r_out_f, max_depth = 0.42, 0.94, 0.13
        else:
            r_in_f, r_out_f, max_depth = 0.65, 0.94, 0.08

        perp_off = Vector((-sin_g * gill_thick, cos_g * gill_thick, 0.0))

        v_lt, v_rt = [], []
        v_lb, v_rb = [], []

        for k in range(gill_segs):
            frac = k / (gill_segs - 1)
            v_rad = r_in_f + (r_out_f - r_in_f) * frac

            wobble = 1.0 + 0.03 * math.sin(5.0 * g_angle + 0.3) + 0.015 * math.sin(11.0 * g_angle)
            r_curr = v_rad * cap_radius * wobble

            z_dome = 0.44 * (1.0 - (v_rad ** 1.85))
            z_umbo = 0.08 * math.exp(-((v_rad / 0.22) ** 2))
            thickness = 0.065 * (1.0 - (v_rad ** 1.3)) + 0.015
            z_attach = (z_dome + z_umbo) - thickness

            depth_profile = math.sin(frac * math.pi) ** 0.7
            wavy_edge = 0.008 * math.sin(frac * math.pi * 4.0 + g_angle * 6.0)
            g_depth = max_depth * depth_profile + wavy_edge
            z_free = z_attach - g_depth

            pos_attach = Vector((cos_g * r_curr, sin_g * r_curr, z_attach))
            pos_free = Vector((cos_g * r_curr, sin_g * r_curr, z_free))

            v_lt.append(bm.verts.new(cap_mat @ (pos_attach + perp_off)))
            v_rt.append(bm.verts.new(cap_mat @ (pos_attach - perp_off)))
            v_lb.append(bm.verts.new(cap_mat @ (pos_free + perp_off)))
            v_rb.append(bm.verts.new(cap_mat @ (pos_free - perp_off)))

        # Gill side & bottom faces
        for k in range(gill_segs - 1):
            bm.faces.new([v_lt[k], v_lt[k + 1], v_lb[k + 1], v_lb[k]])
            bm.faces.new([v_rt[k + 1], v_rt[k], v_rb[k], v_rb[k + 1]])
            bm.faces.new([v_lb[k], v_lb[k + 1], v_rb[k + 1], v_rb[k]])

        # Gill end caps
        bm.faces.new([v_lt[0], v_lb[0], v_rb[0], v_rt[0]])
        bm.faces.new([v_lt[-1], v_rt[-1], v_rb[-1], v_lb[-1]])

    # Recalculate face normals for clean shading
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)

    # Output Object Creation
    mesh_data = bpy.data.meshes.new("MushroomMesh")
    bm.to_mesh(mesh_data)
    bm.free()

    mushroom_obj = bpy.data.objects.new("Mushroom", mesh_data)
    bpy.context.collection.objects.link(mushroom_obj)
    bpy.context.view_layer.objects.active = mushroom_obj
    mushroom_obj.select_set(True)

    # Enable smooth shading across geometry
    for poly in mesh_data.polygons:
        poly.use_smooth = True

    # Subdivision surface modifier for smooth organic finish
    subd_mod = mushroom_obj.modifiers.new(name="Subdivision", type='SUBSURF')
    subd_mod.levels = 1
    subd_mod.render_levels = 2

    # Center object origin nicely
    mushroom_obj.rotation_euler = (math.radians(4), math.radians(-6), math.radians(8))

    return mushroom_obj

def main():
    clear_scene()
    build_mushroom_mesh()

if __name__ == "__main__":
    main()
