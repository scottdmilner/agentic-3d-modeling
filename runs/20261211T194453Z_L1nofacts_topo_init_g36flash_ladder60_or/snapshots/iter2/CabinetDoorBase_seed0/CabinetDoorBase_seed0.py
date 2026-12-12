import bpy
import bmesh
import math

def clear_scene():
    if bpy.context.object and bpy.context.object.mode != 'OBJECT':
        bpy.ops.object.mode_set(mode='OBJECT')
    bpy.ops.object.select_all(action='SELECT')
    bpy.ops.object.delete(use_global=False)
    for block in list(bpy.data.meshes):
        bpy.data.meshes.remove(block)
    for block in list(bpy.data.materials):
        bpy.data.materials.remove(block)

def get_right_profile_points():
    # Right-half profile specification (X >= 0)
    # Each entry: (X, Y_front, Y_back)
    return [
        (0.000,  0.0110, -0.0110),
        (0.030,  0.0110, -0.0110),
        (0.058,  0.0110, -0.0110),
        (0.060,  0.0092, -0.0110),
        (0.062,  0.0110, -0.0110),
        (0.090,  0.0110, -0.0110),
        (0.118,  0.0110, -0.0110),
        (0.120,  0.0092, -0.0110),
        (0.122,  0.0110, -0.0110),
        (0.145,  0.0110, -0.0110),
        (0.148,  0.0075, -0.0110),
        (0.154,  0.0075, -0.0110),
        (0.157,  0.0085, -0.0110),
        (0.161,  0.0108, -0.0110),
        (0.165,  0.0075, -0.0110),
        (0.169,  0.0075, -0.0110),
        (0.172,  0.0110, -0.0110),
        (0.183,  0.0110, -0.0110),
        (0.188,  0.0070, -0.0110),
        (0.190,  0.0030, -0.0030)
    ]

def build_full_profile():
    right_pts = get_right_profile_points()
    left_pts = [(-x, yf, yb) for x, yf, yb in reversed(right_pts[1:])]
    full_pts = left_pts + right_pts
    return full_pts

def build_cabinet_door():
    clear_scene()

    full_profile = build_full_profile()
    num_cols = len(full_profile)

    z_layers = [
        (-0.6750, 0.985),
        (-0.6720, 1.000),
        (-0.5500, 1.000),
        (-0.5480, 0.996),
        (-0.5460, 1.000),
        (-0.2000, 1.000),
        ( 0.0000, 1.000),
        ( 0.2000, 1.000),
        ( 0.5460, 1.000),
        ( 0.5480, 0.996),
        ( 0.5500, 1.000),
        ( 0.6720, 1.000),
        ( 0.6750, 0.985)
    ]

    bm = bmesh.new()
    grid_layers = []

    # Create structured 2D vertex grid at each Z height level
    for z, scale in z_layers:
        v_back = []
        v_mid = []
        v_front = []
        for x, yf, yb in full_profile:
            vx = x * scale
            vyf = yf * scale
            vyb = yb * scale if yb > 0 else yb
            vym = (vyf + vyb) / 2.0

            vb = bm.verts.new((vx, vyb, z))
            vm = bm.verts.new((vx, vym, z))
            vf = bm.verts.new((vx, vyf, z))

            v_back.append(vb)
            v_mid.append(vm)
            v_front.append(vf)

        grid_layers.append((v_back, v_mid, v_front))

    # Bottom Cap (Z = min) - 100% quads facing -Z
    b_back, b_mid, b_front = grid_layers[0]
    for c in range(num_cols - 1):
        bm.faces.new([b_back[c], b_mid[c], b_mid[c+1], b_back[c+1]])
        bm.faces.new([b_mid[c], b_front[c], b_front[c+1], b_mid[c+1]])

    # Top Cap (Z = max) - 100% quads facing +Z
    t_back, t_mid, t_front = grid_layers[-1]
    for c in range(num_cols - 1):
        bm.faces.new([t_back[c], t_back[c+1], t_mid[c+1], t_mid[c]])
        bm.faces.new([t_mid[c], t_mid[c+1], t_front[c+1], t_front[c]])

    # Side Outer Walls lofted along Z - 100% quads with consistent outward winding
    num_z = len(z_layers)
    for k in range(num_z - 1):
        g1 = grid_layers[k]
        g2 = grid_layers[k + 1]

        # Front Face
        for c in range(num_cols - 1):
            bm.faces.new([g1[2][c], g2[2][c], g2[2][c+1], g1[2][c+1]])

        # Right Side End Cap (+X)
        bm.faces.new([g1[2][-1], g2[2][-1], g2[1][-1], g1[1][-1]])
        bm.faces.new([g1[1][-1], g2[1][-1], g2[0][-1], g1[0][-1]])

        # Back Face
        for c in range(num_cols - 2, -1, -1):
            bm.faces.new([g1[0][c+1], g2[0][c+1], g2[0][c], g1[0][c]])

        # Left Side End Cap (-X)
        bm.faces.new([g1[0][0], g2[0][0], g2[1][0], g1[1][0]])
        bm.faces.new([g1[1][0], g2[1][0], g2[2][0], g1[2][0]])

    bm.verts.ensure_lookup_table()
    bm.faces.ensure_lookup_table()

    # Create Object
    mesh = bpy.data.meshes.new("CabinetDoorMesh")
    bm.to_mesh(mesh)
    bm.free()

    door_obj = bpy.data.objects.new("Cabinet_Door_Panel", mesh)
    bpy.context.collection.objects.link(door_obj)
    bpy.context.view_layer.objects.active = door_obj
    door_obj.select_set(True)

    # Smooth shading setup
    for poly in mesh.polygons:
        poly.use_smooth = True

    # Crisp architectural bevel modifier
    bevel_mod = door_obj.modifiers.new(name="Bevel", type='BEVEL')
    bevel_mod.width = 0.0008
    bevel_mod.segments = 2
    bevel_mod.limit_method = 'ANGLE'
    bevel_mod.angle_limit = math.radians(35.0)

    # Weighted Normal modifier to keep main planar faces flat
    wn_mod = door_obj.modifiers.new(name="WeightedNormal", type='WEIGHTED_NORMAL')
    wn_mod.keep_sharp = True

build_cabinet_door()
