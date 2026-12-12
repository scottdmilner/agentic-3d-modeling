import bpy
import bmesh
import math
from mathutils import Euler

def create_tall_wall_mirror():
    # Clear existing scene geometry
    bpy.ops.object.select_all(action='SELECT')
    bpy.ops.object.delete(use_global=False)

    for col in (bpy.data.meshes, bpy.data.materials, bpy.data.cameras, bpy.data.lights):
        for item in list(col):
            col.remove(item)

    bpy.context.scene.cursor.location = (0, 0, 0)

    bm = bmesh.new()

    # Overall Dimensions (meters)
    W = 0.68       # Overall Width (X)
    H = 1.68       # Overall Height (Z)
    border = 0.020 # Thin dark border frame width
    depth = 0.036  # Outer frame depth (Y)

    w_half = W / 2.0
    h_half = H / 2.0

    # ==========================================
    # 1. MITERED FRAME WITH DETAILED PROFILE
    # ==========================================
    # 2D Profile in local frame cross-section:
    # (dx relative to outer perimeter, y relative to front face)
    profile_2d = [
        (-0.0025, 0.0000),                 # Outer front bevel start
        (-border + 0.0025, 0.0000),         # Inner front bevel start
        (-border + 0.0025, 0.0035),         # Step down to glass rebate lip
        (-border + 0.0090, 0.0035),         # Rebate shelf (glass rest plane)
        (-border + 0.0090, depth - 0.0060), # Rebate vertical wall
        (-border, depth - 0.0060),         # Step back for backboard rebate
        (-border, depth),                 # Inner rear frame edge
        (0.0000, depth),                  # Outer rear frame edge
        (0.0000, 0.0025),                 # Outer side face bevel
    ]

    corners_sign = [(1, 1), (-1, 1), (-1, -1), (1, -1)]

    vert_grid = []
    for sx, sz in corners_sign:
        row = []
        for dx, y_val in profile_2d:
            px = sx * (w_half + dx)
            pz = sz * (h_half + dx)
            py = y_val
            v = bm.verts.new((px, py, pz))
            row.append(v)
        vert_grid.append(row)

    num_corners = 4
    num_prof = len(profile_2d)

    for c in range(num_corners):
        c_next = (c + 1) % num_corners
        for p in range(num_prof):
            p_next = (p + 1) % num_prof
            v1 = vert_grid[c][p]
            v2 = vert_grid[c_next][p]
            v3 = vert_grid[c_next][p_next]
            v4 = vert_grid[c][p_next]
            bm.faces.new((v1, v4, v3, v2))

    # ==========================================
    # 2. LARGE REFLECTIVE GLASS PANE (BEVELED)
    # ==========================================
    glass_inset = border - 0.0090
    gx_half = w_half - glass_inset - 0.0005
    gz_half = h_half - glass_inset - 0.0005

    y_glass_front_outer = 0.0035
    y_glass_front_inner = 0.0018  # Slanted inner mirror panel face
    y_glass_back = 0.0095
    bevel_margin = 0.016

    # Rear glass boundary
    gb_verts = [
        bm.verts.new(( gx_half, y_glass_back,  gz_half)),
        bm.verts.new((-gx_half, y_glass_back,  gz_half)),
        bm.verts.new((-gx_half, y_glass_back, -gz_half)),
        bm.verts.new(( gx_half, y_glass_back, -gz_half)),
    ]

    # Outer front glass boundary
    gf_outer_verts = [
        bm.verts.new(( gx_half, y_glass_front_outer,  gz_half)),
        bm.verts.new((-gx_half, y_glass_front_outer,  gz_half)),
        bm.verts.new((-gx_half, y_glass_front_outer, -gz_half)),
        bm.verts.new(( gx_half, y_glass_front_outer, -gz_half)),
    ]

    # Inner front glass boundary (beveled reflection plane)
    igx = gx_half - bevel_margin
    igz = gz_half - bevel_margin
    gf_inner_verts = [
        bm.verts.new(( igx, y_glass_front_inner,  igz)),
        bm.verts.new((-igx, y_glass_front_inner,  igz)),
        bm.verts.new((-igx, y_glass_front_inner, -igz)),
        bm.verts.new(( igx, y_glass_front_inner, -igz)),
    ]

    # Glass Faces
    bm.faces.new((gb_verts[0], gb_verts[1], gb_verts[2], gb_verts[3]))
    for i in range(4):
        i_next = (i + 1) % 4
        bm.faces.new((gb_verts[i], gb_verts[i_next], gf_outer_verts[i_next], gf_outer_verts[i]))
        bm.faces.new((gf_outer_verts[i], gf_outer_verts[i_next], gf_inner_verts[i_next], gf_inner_verts[i]))
    bm.faces.new((gf_inner_verts[3], gf_inner_verts[2], gf_inner_verts[1], gf_inner_verts[0]))

    # ==========================================
    # 3. REAR BACKING BOARD
    # ==========================================
    bx_half = w_half - (border - 0.001)
    bz_half = h_half - (border - 0.001)
    y_back_front = depth - 0.0060
    y_back_rear = depth - 0.0020

    bb_front = [
        bm.verts.new(( bx_half, y_back_front,  bz_half)),
        bm.verts.new((-bx_half, y_back_front,  bz_half)),
        bm.verts.new((-bx_half, y_back_front, -bz_half)),
        bm.verts.new(( bx_half, y_back_front, -bz_half)),
    ]
    bb_rear = [
        bm.verts.new(( bx_half, y_back_rear,  bz_half)),
        bm.verts.new((-bx_half, y_back_rear,  bz_half)),
        bm.verts.new((-bx_half, y_back_rear, -bz_half)),
        bm.verts.new(( bx_half, y_back_rear, -bz_half)),
    ]

    bm.faces.new((bb_rear[3], bb_rear[2], bb_rear[1], bb_rear[0]))
    for i in range(4):
        i_next = (i + 1) % 4
        bm.faces.new((bb_front[i], bb_front[i_next], bb_rear[i_next], bb_rear[i]))

    # ==========================================
    # 4. BACKING BOARD RETAINING CLIPS
    # ==========================================
    clip_positions = [
        ( 0.0,  bz_half, 0.0), ( 0.0, -bz_half, 0.0),
        ( bx_half,  h_half * 0.4, 0.0), ( bx_half, -h_half * 0.4, 0.0),
        (-bx_half,  h_half * 0.4, 0.0), (-bx_half, -h_half * 0.4, 0.0),
        ( w_half * 0.4,  bz_half, 0.0), (-w_half * 0.4,  bz_half, 0.0),
    ]

    for cx, cz, _ in clip_positions:
        cw, ch, cd = 0.009, 0.016, 0.002
        cy = y_back_rear
        v_clip = [
            bm.verts.new((cx - cw, cy,      cz - ch)),
            bm.verts.new((cx + cw, cy,      cz - ch)),
            bm.verts.new((cx + cw, cy,      cz + ch)),
            bm.verts.new((cx - cw, cy,      cz + ch)),
            bm.verts.new((cx - cw, cy + cd, cz - ch)),
            bm.verts.new((cx + cw, cy + cd, cz - ch)),
            bm.verts.new((cx + cw, cy + cd, cz + ch)),
            bm.verts.new((cx - cw, cy + cd, cz + ch)),
        ]
        bm.faces.new((v_clip[0], v_clip[1], v_clip[2], v_clip[3]))
        bm.faces.new((v_clip[7], v_clip[6], v_clip[5], v_clip[4]))
        for i in range(4):
            i_n = (i + 1) % 4
            bm.faces.new((v_clip[i], v_clip[i_n], v_clip[i_n + 4], v_clip[i + 4]))

    # ==========================================
    # 5. WALL MOUNTING D-RING HARDWARE
    # ==========================================
    hanger_x_offsets = [w_half * 0.5, -w_half * 0.5]
    hanger_z = h_half * 0.75
    hanger_y = y_back_rear

    for hx in hanger_x_offsets:
        pw, ph, pd = 0.011, 0.022, 0.002
        p_verts = [
            bm.verts.new((hx - pw, hanger_y,      hanger_z - ph)),
            bm.verts.new((hx + pw, hanger_y,      hanger_z - ph)),
            bm.verts.new((hx + pw, hanger_y,      hanger_z + ph)),
            bm.verts.new((hx - pw, hanger_y,      hanger_z + ph)),
            bm.verts.new((hx - pw, hanger_y + pd, hanger_z - ph)),
            bm.verts.new((hx + pw, hanger_y + pd, hanger_z - ph)),
            bm.verts.new((hx + pw, hanger_y + pd, hanger_z + ph)),
            bm.verts.new((hx - pw, hanger_y + pd, hanger_z + ph)),
        ]
        bm.faces.new((p_verts[7], p_verts[6], p_verts[5], p_verts[4]))
        for i in range(4):
            i_n = (i + 1) % 4
            bm.faces.new((p_verts[i], p_verts[i_n], p_verts[i_n + 4], p_verts[i + 4]))

        # D-Ring Loop (octagonal curve segment)
        r_outer = 0.011
        r_inner = 0.007
        r_thick = 0.0018
        ring_y = hanger_y + pd + r_thick
        ring_cz = hanger_z - ph - 0.003

        segments = 8
        r_verts_front = []
        r_verts_back = []
        for s in range(segments):
            angle = math.pi + (s / (segments - 1)) * math.pi
            cos_a = math.cos(angle)
            sin_a = math.sin(angle)
            rx = hx + cos_a * (r_outer + r_inner) * 0.5
            rz = ring_cz + sin_a * (r_outer + r_inner) * 0.5
            v_f = bm.verts.new((rx, ring_y - r_thick, rz))
            v_b = bm.verts.new((rx, ring_y + r_thick, rz))
            r_verts_front.append(v_f)
            r_verts_back.append(v_b)

        for s in range(segments - 1):
            bm.faces.new((r_verts_front[s], r_verts_front[s+1], r_verts_back[s+1], r_verts_back[s]))

    # ==========================================
    # 6. BOTTOM RUBBER WALL BUMPERS
    # ==========================================
    bumper_offsets = [(w_half * 0.7, -h_half * 0.85), (-w_half * 0.7, -h_half * 0.85)]
    for bx, bz in bumper_offsets:
        bradius = 0.008
        bheight = 0.006
        by_start = y_back_rear
        b_segments = 10

        b_top = []
        b_bot = []
        for s in range(b_segments):
            ang = (s / b_segments) * 2.0 * math.pi
            px = bx + math.cos(ang) * bradius
            pz = bz + math.sin(ang) * bradius
            b_bot.append(bm.verts.new((px, by_start, pz)))
            b_top.append(bm.verts.new((px, by_start + bheight, pz)))

        bm.faces.new(b_top)
        for s in range(b_segments):
            s_n = (s + 1) % b_segments
            bm.faces.new((b_bot[s], b_bot[s_n], b_top[s_n], b_top[s]))

    # Final Mesh Finalization
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])

    mesh_data = bpy.data.meshes.new("TallWallMirrorMesh")
    bm.to_mesh(mesh_data)
    bm.free()

    mirror_obj = bpy.data.objects.new("TallWallMirror", mesh_data)
    bpy.context.collection.objects.link(mirror_obj)

    # Set active object
    bpy.context.view_layer.objects.active = mirror_obj
    mirror_obj.select_set(True)

    # Center mirror object at origin base
    mirror_obj.location = (0, 0, H / 2.0)

    # Apply three-quarter perspective orientation with slight rear tilt
    mirror_obj.rotation_euler = Euler((math.radians(4.0), math.radians(0.0), math.radians(-22.0)), 'XYZ')

    # Apply smooth shading
    bpy.ops.object.shade_smooth()

    return mirror_obj

create_tall_wall_mirror()