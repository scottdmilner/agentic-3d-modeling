import bpy
import bmesh
import math
from math import sin, cos, pi, floor, exp, sqrt

def create_comforter():
    # Clear existing objects in scene
    if bpy.context.object and bpy.context.object.mode != 'OBJECT':
        bpy.ops.object.mode_set(mode='OBJECT')
    bpy.ops.object.select_all(action='SELECT')
    bpy.ops.object.delete(use_global=False)

    # Dimensions and Parameters
    width = 1.6           # X total width (-0.8m to 0.8m)
    len_main = 1.65       # Y main flat length
    fold_start = 0.65     # Y coordinate where fold begins
    len_fold = 0.40       # length of folded section
    unrolled_len = len_main + len_fold  # total unrolled Y length (~2.05m)
    
    nx = 96               # Grid resolution X
    ny = 128              # Grid resolution Y
    
    thick_base = 0.032    # Duvet base thickness (3.2 cm)
    puff_height = 0.018   # Quilt puffing height (1.8 cm)
    
    patches_x = 6         # 6 patch columns
    patches_y = 8         # 8 patch rows along main body
    cuff_unrolled_y = 1.88 # Unrolled Y position where folded border cuff begins

    # Patch color mapping matrix (0: Peach-Pink dominant, 1: Lavender, 2: Soft Blue, 3: Cream, 4: Pale Pink)
    patch_color_grid = [
        [0, 1, 0, 3, 0, 2],
        [2, 0, 4, 0, 1, 0],
        [0, 3, 0, 2, 0, 4],
        [1, 0, 0, 0, 3, 0],
        [0, 4, 2, 0, 0, 1],
        [3, 0, 1, 4, 2, 0],
        [0, 2, 0, 3, 0, 4],
        [4, 0, 3, 1, 0, 0],
    ]

    # Create Mesh and Object
    mesh = bpy.data.meshes.new("ComforterMesh")
    obj = bpy.data.objects.new("Comforter", mesh)
    bpy.context.collection.objects.link(obj)

    # Create Materials
    colors = [
        ("Mat_PeachPink", (0.957, 0.714, 0.667, 1.0)),
        ("Mat_Lavender",  (0.831, 0.769, 0.914, 1.0)),
        ("Mat_SoftBlue",  (0.680, 0.780, 0.880, 1.0)),
        ("Mat_Cream",     (0.961, 0.937, 0.878, 1.0)),
        ("Mat_PalePink",  (0.976, 0.839, 0.863, 1.0)),
        ("Mat_BorderCuff",(0.940, 0.900, 0.850, 1.0)),
    ]
    for name, rgba in colors:
        mat = bpy.data.materials.new(name=name)
        mat.use_nodes = True
        bsdf = mat.node_tree.nodes.get("Principled BSDF")
        if bsdf:
            bsdf.inputs["Base Color"].default_value = rgba
            bsdf.inputs["Roughness"].default_value = 0.75
        obj.data.materials.append(mat)

    bm = bmesh.new()

    # Helper: Spine math for 180-degree turn-down fold
    def get_spine_point(y_un):
        s = y_un - fold_start
        if s <= 0.0:
            return y_un, 0.0, 0.0, 1.0, 0.0
        else:
            R = 0.036  # Fold turn radius
            arc_len = pi * R
            if s <= arc_len:
                angle = pi * (s / arc_len)
                Y_s = fold_start + R * sin(angle)
                Z_s = R * (1.0 - cos(angle))
            else:
                s_flat = s - arc_len
                angle = pi
                Y_s = fold_start - s_flat
                Z_s = 2.0 * R + 0.004  # Slight elevation resting on main body
            
            ny = -sin(angle)
            nz = cos(angle)
            return Y_s, Z_s, ny, nz, angle

    # Grid storage for vertex references
    top_grid = [[None for _ in range(ny)] for _ in range(nx)]
    bot_grid = [[None for _ in range(ny)] for _ in range(nx)]

    # Generate Vertices
    for i in range(nx):
        u_x = i / (nx - 1)
        x = -width / 2.0 + u_x * width
        
        # Outer edge taper for soft piping rim
        edge_x_dist = abs(x) / (width / 2.0)
        edge_taper = 1.0 - 0.25 * (edge_x_dist ** 4)

        for j in range(ny):
            v_y = j / (ny - 1)
            y_unrolled = -1.0 + v_y * unrolled_len
            y_shift = y_unrolled - (-1.0) # 0.0 to unrolled_len

            # Spine transformation
            Y_s, Z_s, ny_dir, nz_dir, fold_angle = get_spine_point(y_unrolled)

            # Check if in border cuff region
            is_cuff = (y_shift >= cuff_unrolled_y)

            if not is_cuff:
                # Quilt patch coordinates
                v_patch_norm = y_shift / cuff_unrolled_y
                px = u_x * patches_x
                py = v_patch_norm * patches_y
                
                cx = max(0, min(patches_x - 1, int(floor(px))))
                cy = max(0, min(patches_y - 1, int(floor(py))))
                
                lu = px - cx
                lv = py - cy

                # Quilted pillow puff dome shape
                p_u = sin(pi * lu)
                p_v = sin(pi * lv)
                puff = ((p_u * p_v) ** 0.65) * puff_height

                # Recessed seam lines between patches
                dist_u = min(lu, 1.0 - lu)
                dist_v = min(lv, 1.0 - lv)
                seam_u = exp(-((dist_u / 0.045) ** 2))
                seam_v = exp(-((dist_v / 0.045) ** 2))
                seam_depth = 0.007 * max(seam_u, seam_v)

                # Tuft/stitch point indentations at grid intersections
                if dist_u < 0.07 and dist_v < 0.07:
                    cd = sqrt(dist_u**2 + dist_v**2) / 0.07
                    seam_depth += 0.004 * (1.0 - cd)

                net_puff = puff - seam_depth
            else:
                # Border cuff: smooth puffy trim with hem seam
                cuff_prog = (y_shift - cuff_unrolled_y) / (unrolled_len - cuff_unrolled_y)
                net_puff = 0.008 * sin(pi * cuff_prog)
                
                # Seam line where cuff joins main duvet
                hem_dist = abs(y_shift - cuff_unrolled_y)
                if hem_dist < 0.025:
                    net_puff -= 0.005 * cos((hem_dist / 0.025) * (pi / 2.0))

            # Fabric organic waves & drape
            wave = (0.005 * sin(4.0 * x + 2.0 * y_unrolled) + 
                    0.003 * cos(7.0 * x - 3.0 * y_unrolled))
            
            # Edge sag along mattress sides
            sag = -0.015 * (edge_x_dist ** 4)
            if y_unrolled < -0.5:
                sag -= 0.018 * (((-0.5 - y_unrolled) / 0.5) ** 2)

            t_half = (thick_base / 2.0) * edge_taper
            h_top = t_half + net_puff + wave
            h_bot = -t_half - (net_puff * 0.6) + wave

            pos_top = (x, Y_s + h_top * ny_dir, Z_s + h_top * nz_dir + sag)
            pos_bot = (x, Y_s + h_bot * ny_dir, Z_s + h_bot * nz_dir + sag)

            top_grid[i][j] = bm.verts.new(pos_top)
            bot_grid[i][j] = bm.verts.new(pos_bot)

    bm.verts.ensure_lookup_table()

    # Create Faces & Assign Patch Materials
    for i in range(nx - 1):
        u_mid = (i + 0.5) / (nx - 1)
        for j in range(ny - 1):
            v_mid = (j + 0.5) / (ny - 1)
            y_mid_un = -1.0 + v_mid * unrolled_len
            y_shift_mid = y_mid_un - (-1.0)

            # Material calculation
            if y_shift_mid >= cuff_unrolled_y:
                top_mat = 5 # Border Cuff Material
            else:
                v_patch_norm = y_shift_mid / cuff_unrolled_y
                cx = max(0, min(patches_x - 1, int(floor(u_mid * patches_x))))
                cy = max(0, min(patches_y - 1, int(floor(v_patch_norm * patches_y))))
                top_mat = patch_color_grid[cy][cx]

            # Top skin face
            v1 = top_grid[i][j]
            v2 = top_grid[i+1][j]
            v3 = top_grid[i+1][j+1]
            v4 = top_grid[i][j+1]
            f_top = bm.faces.new((v1, v2, v3, v4))
            f_top.smooth = True
            f_top.material_index = top_mat

            # Bottom skin face (reversed winding for outward normal)
            b1 = bot_grid[i][j]
            b2 = bot_grid[i][j+1]
            b3 = bot_grid[i+1][j+1]
            b4 = bot_grid[i+1][j]
            f_bot = bm.faces.new((b1, b2, b3, b4))
            f_bot.smooth = True
            f_bot.material_index = 3 # Solid Cream underside lining

    # Create Perimeter Side Wall Faces
    for i in range(nx - 1):
        # Front edge (y_unrolled = -1.0)
        f = bm.faces.new((top_grid[i][0], bot_grid[i][0], bot_grid[i+1][0], top_grid[i+1][0]))
        f.smooth = True
        f.material_index = 3
        
        # Back edge (y_unrolled = end of fold)
        f = bm.faces.new((top_grid[i][ny-1], top_grid[i+1][ny-1], bot_grid[i+1][ny-1], bot_grid[i][ny-1]))
        f.smooth = True
        f.material_index = 5

    for j in range(ny - 1):
        # Left edge (x = -width/2)
        f = bm.faces.new((top_grid[0][j], top_grid[0][j+1], bot_grid[0][j+1], bot_grid[0][j]))
        f.smooth = True
        f.material_index = 3
        
        # Right edge (x = +width/2)
        f = bm.faces.new((top_grid[nx-1][j], bot_grid[nx-1][j], bot_grid[nx-1][j+1], top_grid[nx-1][j+1]))
        f.smooth = True
        f.material_index = 3

    # Clean up geometry & recalculate normals
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(mesh)
    bm.free()

    # Add Subdivision Surface Modifier for plush realistic fabric curves
    subsurf = obj.modifiers.new(name="Subsurf", type='SUBSURF')
    subsurf.levels = 1
    subsurf.render_levels = 2

    # Smooth shading setup
    for poly in mesh.polygons:
        poly.use_smooth = True

    return obj

create_comforter()
