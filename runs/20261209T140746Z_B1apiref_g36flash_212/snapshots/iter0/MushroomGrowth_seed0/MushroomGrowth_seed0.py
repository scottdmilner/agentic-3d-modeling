import bpy
import bmesh
import math
from mathutils import Vector, Matrix, noise

def create_mushroom():
    # -------------------------------------------------------------
    # Scene Setup & Clearing
    # -------------------------------------------------------------
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.cursor.location = (0, 0, 0)

    bm = bmesh.new()

    # -------------------------------------------------------------
    # 1. Curved & Tilted Stem Generation
    # -------------------------------------------------------------
    stem_rings = 40
    stem_segs = 32

    def get_spine_point(t):
        # Parametric spine: tilted at base, curving upward into upright cap
        x = 0.38 * ((1.0 - t) ** 2.2) + 0.05 * math.sin(t * math.pi)
        y = -0.24 * ((1.0 - t) ** 1.8)
        z = 2.2 * t
        return Vector((x, y, z))

    spine_pts = [get_spine_point(i / (stem_rings - 1)) for i in range(stem_rings)]

    # Compute Frenet-like frames (Tangent, Normal, Binormal) along spine
    frames = []
    for i in range(stem_rings):
        if i == 0:
            T = (spine_pts[1] - spine_pts[0]).normalized()
        elif i == stem_rings - 1:
            T = (spine_pts[-1] - spine_pts[-2]).normalized()
        else:
            T = (spine_pts[i+1] - spine_pts[i-1]).normalized()
        
        up = Vector((0, 0, 1))
        if abs(T.dot(up)) > 0.9:
            up = Vector((1, 0, 0))
        N = T.cross(up).normalized()
        B = T.cross(N).normalized()
        frames.append((T, N, B))

    stem_grid = []
    for i in range(stem_rings):
        t = i / (stem_rings - 1)
        p = spine_pts[i]
        T, N, B = frames[i]

        # Radius profile: thick bulbous tilted base tapering up, then flaring near top
        r = 0.40 * math.exp(-3.5 * t) + 0.17 + 0.04 * math.sin(t * math.pi)
        if t > 0.8:
            r += 0.14 * (((t - 0.8) / 0.2) ** 2)

        ring_verts = []
        for j in range(stem_segs):
            angle = 2.0 * math.pi * j / stem_segs
            cos_a = math.cos(angle)
            sin_a = math.sin(angle)

            rad_dir = cos_a * N + sin_a * B

            # Organic bumpy/rough surface displacement
            n_sample = (p + rad_dir * r) * 4.0
            n_val = noise.fractal(n_sample, 0.7, 2.1, 4)
            striation = 0.015 * math.sin(18 * angle + p.z * 7.0)
            disp = (n_val * 0.038 + striation) * (1.0 if t > 0.04 else t * 25.0)

            v_pos = p + rad_dir * (r + disp)
            v = bm.verts.new(v_pos)
            ring_verts.append(v)

        stem_grid.append(ring_verts)

    # Faces for stem body
    for i in range(stem_rings - 1):
        for j in range(stem_segs):
            j_next = (j + 1) % stem_segs
            v1 = stem_grid[i][j]
            v2 = stem_grid[i][j_next]
            v3 = stem_grid[i+1][j_next]
            v4 = stem_grid[i+1][j]
            bm.faces.new((v1, v2, v3, v4))

    # Tilted bottom cap of stem base
    bottom_center = bm.verts.new(spine_pts[0] - frames[0][0] * 0.06)
    for j in range(stem_segs):
        j_next = (j + 1) % stem_segs
        bm.faces.new((bottom_center, stem_grid[0][j_next], stem_grid[0][j]))

    # -------------------------------------------------------------
    # 2. Ring / Annulus Veil Remnant on Stem
    # -------------------------------------------------------------
    skirt_ring_idx = int(stem_rings * 0.73)
    skirt_base_p = spine_pts[skirt_ring_idx]
    _, s_N, s_B = frames[skirt_ring_idx]

    skirt_rows = 5
    skirt_segs = stem_segs
    skirt_grid = []

    for r_idx in range(skirt_rows):
        s_t = r_idx / (skirt_rows - 1)
        ring_verts = []
        for j in range(skirt_segs):
            angle = 2.0 * math.pi * j / skirt_segs
            cos_a = math.cos(angle)
            sin_a = math.sin(angle)
            rad_dir = cos_a * s_N + sin_a * s_B

            skirt_r = (0.24 + 0.18 * s_t) + 0.02 * math.sin(12 * angle)
            skirt_z_drop = -0.16 * s_t - 0.025 * math.cos(9 * angle) * s_t

            pos = skirt_base_p + rad_dir * skirt_r + Vector((0, 0, skirt_z_drop))
            ruffle = noise.noise(pos * 7.0) * 0.018 * s_t
            pos += rad_dir * ruffle

            v = bm.verts.new(pos)
            ring_verts.append(v)
        skirt_grid.append(ring_verts)

    for i in range(skirt_rows - 1):
        for j in range(skirt_segs):
            j_next = (j + 1) % skirt_segs
            v1 = skirt_grid[i][j]
            v2 = skirt_grid[i][j_next]
            v3 = skirt_grid[i+1][j_next]
            v4 = skirt_grid[i+1][j]
            bm.faces.new((v1, v2, v3, v4))

    # -------------------------------------------------------------
    # 3. Broad Organic Tan Cap Top
    # -------------------------------------------------------------
    cap_center_p = spine_pts[-1]
    cap_rings = 28
    cap_segs = 72

    cap_grid = []

    for i in range(cap_rings):
        v_factor = i / (cap_rings - 1)  # 0 at apex center, 1 at outer rim
        ring_verts = []

        for j in range(cap_segs):
            angle = 2.0 * math.pi * j / cap_segs
            cos_a = math.cos(angle)
            sin_a = math.sin(angle)

            # Irregular organic cap circumference
            r_max = 1.42 + 0.08 * math.sin(5 * angle) + 0.05 * math.cos(3 * angle + 1.2)
            curr_r = v_factor * r_max

            # Broad domed height profile
            z_elev = 0.45 * (1.0 - (v_factor ** 2.1))
            if v_factor > 0.82:
                edge_t = (v_factor - 0.82) / 0.18
                z_elev -= 0.06 * (edge_t ** 2)

            # High fidelity organic surface detail / wrinkles / bumps
            noise_p = Vector((curr_r * cos_a * 2.2, curr_r * sin_a * 2.2, z_elev * 2.8))
            cap_bmesh_noise = noise.fractal(noise_p, 0.65, 2.0, 4) * 0.05
            radial_folds = 0.022 * math.cos(16 * angle) * (v_factor ** 1.4)

            final_z = cap_center_p.z + z_elev + cap_bmesh_noise + radial_folds
            final_x = cap_center_p.x + curr_r * cos_a
            final_y = cap_center_p.y + curr_r * sin_a

            v = bm.verts.new(Vector((final_x, final_y, final_z)))
            ring_verts.append(v)

        cap_grid.append(ring_verts)

    # Apex center face fan
    cap_top_center_v = bm.verts.new(cap_center_p + Vector((0, 0, 0.45)))
    for j in range(cap_segs):
        j_next = (j + 1) % cap_segs
        bm.faces.new((cap_top_center_v, cap_grid[1][j], cap_grid[1][j_next]))

    for i in range(1, cap_rings - 1):
        for j in range(cap_segs):
            j_next = (j + 1) % cap_segs
            v1 = cap_grid[i][j]
            v2 = cap_grid[i][j_next]
            v3 = cap_grid[i+1][j_next]
            v4 = cap_grid[i+1][j]
            bm.faces.new((v1, v2, v3, v4))

    # -------------------------------------------------------------
    # 4. Dense Radiating Underside Gills
    # -------------------------------------------------------------
    num_gills = 84
    inner_r = 0.29

    for g in range(num_gills):
        angle = 2.0 * math.pi * g / num_gills
        cos_a = math.cos(angle)
        sin_a = math.sin(angle)

        perp_dir = Vector((-sin_a, cos_a, 0))

        r_max = 1.42 + 0.08 * math.sin(5 * angle) + 0.05 * math.cos(3 * angle + 1.2)
        outer_r = r_max * 0.95

        gill_pts_top = []
        gill_pts_bot = []

        steps = 12

        for s in range(steps):
            vf = s / (steps - 1)
            r_curr = inner_r + vf * (outer_r - inner_r)

            # Match local cap height profile
            r_norm = r_curr / r_max
            z_cap = cap_center_p.z + 0.45 * (1.0 - (r_norm ** 2.1))
            if r_norm > 0.82:
                z_cap -= 0.06 * (((r_norm - 0.82) / 0.18) ** 2)

            # Deep thin fins hanging down
            gill_depth = 0.18 * math.sin(math.pi * vf)
            wave = 0.007 * math.sin(22 * vf + g)

            x_pos = cap_center_p.x + r_curr * cos_a
            y_pos = cap_center_p.y + r_curr * sin_a

            pt_top = Vector((x_pos, y_pos, z_cap - 0.02)) + perp_dir * wave
            pt_bot = Vector((x_pos, y_pos, z_cap - 0.02 - gill_depth)) + perp_dir * wave

            v_top = bm.verts.new(pt_top)
            v_bot = bm.verts.new(pt_bot)
            gill_pts_top.append(v_top)
            gill_pts_bot.append(v_bot)

        for s in range(steps - 1):
            vt1 = gill_pts_top[s]
            vt2 = gill_pts_top[s+1]
            vb1 = gill_pts_bot[s]
            vb2 = gill_pts_bot[s+1]
            bm.faces.new((vt1, vt2, vb2, vb1))

    # -------------------------------------------------------------
    # 5. Base Soil Clumps & Mycelium Detail at Tilted Base
    # -------------------------------------------------------------
    base_center = spine_pts[0]
    num_clumps = 16
    for c in range(num_clumps):
        c_angle = 2.0 * math.pi * c / num_clumps
        c_r = 0.36 + 0.14 * (c % 3)
        cp = base_center + Vector((c_r * math.cos(c_angle), c_r * math.sin(c_angle), -0.06 + 0.04 * math.sin(c)))
        bmesh.ops.create_icosphere(
            bm, 
            subdivisions=1, 
            radius=0.09 + 0.04 * (c % 2), 
            matrix=Matrix.Translation(cp)
        )

    # Enable smooth shading on all faces
    for f in bm.faces:
        f.smooth = True

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])

    # -------------------------------------------------------------
    # Write BMesh to Object & Apply Subdivision
    # -------------------------------------------------------------
    mesh = bpy.data.meshes.new("MushroomMesh")
    bm.to_mesh(mesh)
    bm.free()

    obj = bpy.data.objects.new("Mushroom", mesh)
    scene.collection.objects.link(obj)

    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)

    # Subdivision modifier for organic curvature
    subsurf = obj.modifiers.new(name="Subdivision", type='SUBSURF')
    subsurf.levels = 1
    subsurf.render_levels = 2

    mesh.update()

create_mushroom()
