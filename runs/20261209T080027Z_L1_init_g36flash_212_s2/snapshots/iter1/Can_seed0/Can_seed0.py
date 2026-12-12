import bpy
import bmesh
import math
from mathutils import Vector, Matrix

def clear_scene():
    """Remove default objects and materials from the scene."""
    for obj in list(bpy.data.objects):
        bpy.data.objects.remove(obj, do_unlink=True)
    for mesh in list(bpy.data.meshes):
        bpy.data.meshes.remove(mesh, do_unlink=True)
    for mat in list(bpy.data.materials):
        bpy.data.materials.remove(mat, do_unlink=True)
    for cam in list(bpy.data.cameras):
        bpy.data.cameras.remove(cam, do_unlink=True)
    for light in list(bpy.data.lights):
        bpy.data.lights.remove(light, do_unlink=True)

def create_material(name, color, metallic=0.9, roughness=0.3):
    """Create a metallic material using Principled BSDF."""
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    bsdf = nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs["Base Color"].default_value = color
        bsdf.inputs["Metallic"].default_value = metallic
        bsdf.inputs["Roughness"].default_value = roughness
    return mat

def generate_rounded_square_loop(w=1.0, d=1.0, r=0.16, pts_per_corner=8):
    """Generate 2D positions and outward unit normals for a rounded square profile."""
    hx = w / 2.0 - r
    hy = d / 2.0 - r
    centers = [
        (hx, hy),
        (-hx, hy),
        (-hx, -hy),
        (hx, -hy)
    ]
    angles_range = [
        (0.0, math.pi / 2.0),
        (math.pi / 2.0, math.pi),
        (math.pi, 1.5 * math.pi),
        (1.5 * math.pi, 2.0 * math.pi)
    ]

    loop = []
    for c_idx in range(4):
        cx, cy = centers[c_idx]
        a_start, a_end = angles_range[c_idx]
        for i in range(pts_per_corner):
            t = i / float(pts_per_corner)
            angle = a_start + t * (a_end - a_start)
            nx = math.cos(angle)
            ny = math.sin(angle)
            x = cx + r * nx
            y = cy + r * ny
            loop.append((x, y, nx, ny))
    return loop

def create_pull_tab_bm(bm, mat_idx=2):
    """Construct silver pull ring, tongue, and central rivet on the recessed lid."""
    # Central attachment rivet
    rivet_res = bmesh.ops.create_cone(
        bm, cap_ends=True, cap_tris=False, segments=16,
        radius1=0.025, radius2=0.022, depth=0.012,
        matrix=Matrix.Translation((0, -0.15, 1.081))
    )
    for v in rivet_res['verts']:
        for f in v.link_faces:
            f.material_index = mat_idx
            f.smooth = True

    # Attachment tongue
    tongue_res = bmesh.ops.create_cube(
        bm, size=1.0,
        matrix=Matrix.Translation((0, -0.07, 1.082))
    )
    bmesh.ops.scale(bm, vec=(0.07, 0.12, 0.006), verts=tongue_res['verts'])
    for v in tongue_res['verts']:
        for f in v.link_faces:
            f.material_index = mat_idx
            f.smooth = True

    # Circular pull ring
    ring_center = Vector((0, 0.07, 1.084))
    r_outer = 0.11
    r_inner = 0.06
    n_seg = 24
    thickness = 0.006

    ring_v_to, ring_v_ti, ring_v_bo, ring_v_bi = [], [], [], []
    for i in range(n_seg):
        a = 2.0 * math.pi * i / n_seg
        ca, sa = math.cos(a), math.sin(a)
        vo_x = ring_center.x + r_outer * ca
        vo_y = ring_center.y + r_outer * sa
        vi_x = ring_center.x + r_inner * ca
        vi_y = ring_center.y + r_inner * sa

        ring_v_to.append(bm.verts.new((vo_x, vo_y, ring_center.z + thickness / 2.0)))
        ring_v_ti.append(bm.verts.new((vi_x, vi_y, ring_center.z + thickness / 2.0)))
        ring_v_bo.append(bm.verts.new((vo_x, vo_y, ring_center.z - thickness / 2.0)))
        ring_v_bi.append(bm.verts.new((vi_x, vi_y, ring_center.z - thickness / 2.0)))

    for i in range(n_seg):
        nxt = (i + 1) % n_seg
        f1 = bm.faces.new([ring_v_to[i], ring_v_to[nxt], ring_v_ti[nxt], ring_v_ti[i]])
        f2 = bm.faces.new([ring_v_bo[nxt], ring_v_bo[i], ring_v_bi[i], ring_v_bi[nxt]])
        f3 = bm.faces.new([ring_v_bo[i], ring_v_bo[nxt], ring_v_to[nxt], ring_v_to[i]])
        f4 = bm.faces.new([ring_v_ti[i], ring_v_ti[nxt], ring_v_bi[nxt], ring_v_bi[i]])
        for f in (f1, f2, f3, f4):
            f.material_index = mat_idx
            f.smooth = True

def create_tin_can(mat_body, mat_lid, mat_silver):
    """Construct unified square tin can with smooth outer body, rolled upper rim, recessed lid, and pull tab."""
    mesh = bpy.data.meshes.new("SquareTinMesh")
    bm = bmesh.new()

    base_loop = generate_rounded_square_loop(w=1.0, d=1.0, r=0.16, pts_per_corner=8)
    N = len(base_loop)

    # Reference lip ring coords (d = -0.055)
    lip_coords = []
    for x, y, nx, ny in base_loop:
        lx = x - 0.055 * nx
        ly = y - 0.055 * ny
        lip_coords.append((lx, ly))

    # Profile rings defining body, rolled rim, recessed drop, and stamped lid
    profile_rings = [
        # (z_height, type, value, material_slot)
        (0.000, 'offset',  0.000, 0),  # 0: Base bottom
        (0.018, 'offset',  0.012, 0),  # 1: Bottom crimp flare
        (0.038, 'offset',  0.000, 0),  # 2: Bottom crimp top seam
        (0.350, 'offset',  0.000, 0),  # 3: Lower rib bottom
        (0.375, 'offset', -0.008, 0),  # 4: Lower rib groove
        (0.400, 'offset',  0.000, 0),  # 5: Lower rib top
        (0.700, 'offset',  0.000, 0),  # 6: Upper rib bottom
        (0.725, 'offset', -0.008, 0),  # 7: Upper rib groove
        (0.750, 'offset',  0.000, 0),  # 8: Upper rib top
        (1.060, 'offset',  0.000, 0),  # 9: Top rim start
        (1.105, 'offset',  0.012, 0),  # 10: Top rolled rim bulge
        (1.145, 'offset',  0.000, 0),  # 11: Top rim apex
        (1.145, 'offset', -0.055, 0),  # 12: Top rim horizontal lip
        (1.070, 'offset', -0.055, 1),  # 13: Recessed inner wall drop
        (1.070, 'scale',   0.920, 1),  # 14: Recessed lid outer floor
        (1.082, 'scale',   0.850, 1),  # 15: Stamped outer ring ridge
        (1.082, 'scale',   0.770, 1),  # 16: Stamped outer ring top
        (1.075, 'scale',   0.700, 1),  # 17: Stamped ring inner step
        (1.080, 'scale',   0.480, 1),  # 18: Inner panel ridge
        (1.075, 'scale',   0.420, 1),  # 19: Inner panel floor
        (1.075, 'scale',   0.150, 1),  # 20: Center panel ring
    ]

    ring_verts_list = []
    for z, method, val, mat_idx in profile_rings:
        v_ring = []
        for i in range(N):
            x, y, nx, ny = base_loop[i]
            if method == 'offset':
                vx = x + val * nx
                vy = y + val * ny
            else:  # 'scale'
                lx, ly = lip_coords[i]
                vx = lx * val
                vy = ly * val
            v = bm.verts.new((vx, vy, z))
            v_ring.append(v)
        ring_verts_list.append(v_ring)

    bm.verts.ensure_lookup_table()

    # Quad rings linking adjacent height profiles
    for r in range(len(profile_rings) - 1):
        mat_idx = profile_rings[r][3]
        v_curr = ring_verts_list[r]
        v_next = ring_verts_list[r + 1]
        for i in range(N):
            i_next = (i + 1) % N
            f = bm.faces.new([v_curr[i], v_curr[i_next], v_next[i_next], v_next[i]])
            f.material_index = mat_idx
            f.smooth = True

    # Bottom cap face
    f_bot = bm.faces.new([ring_verts_list[0][i] for i in reversed(range(N))])
    f_bot.material_index = 0
    f_bot.smooth = True

    # Lid central cap face
    f_top = bm.faces.new([ring_verts_list[-1][i] for i in range(N)])
    f_top.material_index = 1
    f_top.smooth = True

    # Add metallic pull tab details inside recessed lid
    create_pull_tab_bm(bm, mat_idx=2)

    bm.to_mesh(mesh)
    bm.free()

    obj = bpy.data.objects.new("SquareTinCan", mesh)
    obj.data.materials.append(mat_body)
    obj.data.materials.append(mat_lid)
    obj.data.materials.append(mat_silver)
    return obj

def setup_camera_and_lighting():
    """Position camera for elevated three-quarter view with 3-point studio lighting."""
    target_pos = Vector((0.0, 0.0, 0.55))

    # Elevated three-quarter camera setup
    cam_data = bpy.data.cameras.new("Camera")
    cam_data.lens = 55
    cam_obj = bpy.data.objects.new("Camera", cam_data)
    cam_pos = Vector((2.2, -2.2, 1.75))
    cam_obj.location = cam_pos
    dir_vec = target_pos - cam_pos
    cam_obj.rotation_euler = dir_vec.to_track_quat('-Z', 'Y').to_euler()

    bpy.context.scene.collection.objects.link(cam_obj)
    bpy.context.scene.camera = cam_obj

    # Key light (warm studio key)
    key_data = bpy.data.lights.new("KeyLight", type='AREA')
    key_data.energy = 280
    key_data.size = 1.5
    key_data.color = (1.0, 0.95, 0.90)
    key_obj = bpy.data.objects.new("KeyLight", key_data)
    key_obj.location = (2.5, -1.8, 3.0)
    key_obj.rotation_euler = (target_pos - key_obj.location).to_track_quat('-Z', 'Y').to_euler()
    bpy.context.scene.collection.objects.link(key_obj)

    # Fill light (cool fill)
    fill_data = bpy.data.lights.new("FillLight", type='AREA')
    fill_data.energy = 90
    fill_data.size = 2.0
    fill_data.color = (0.88, 0.92, 1.0)
    fill_obj = bpy.data.objects.new("FillLight", fill_data)
    fill_obj.location = (-2.2, -1.5, 2.0)
    fill_obj.rotation_euler = (target_pos - fill_obj.location).to_track_quat('-Z', 'Y').to_euler()
    bpy.context.scene.collection.objects.link(fill_obj)

    # Rim light (highlight metallic edges)
    rim_data = bpy.data.lights.new("RimLight", type='SPOT')
    rim_data.energy = 220
    rim_data.spot_size = math.radians(45)
    rim_data.color = (1.0, 0.98, 0.95)
    rim_obj = bpy.data.objects.new("RimLight", rim_data)
    rim_obj.location = (-1.5, 2.2, 2.5)
    rim_obj.rotation_euler = (target_pos - rim_obj.location).to_track_quat('-Z', 'Y').to_euler()
    bpy.context.scene.collection.objects.link(rim_obj)

def main():
    clear_scene()

    # Create metallic materials
    mat_body = create_material("WarmBrownMetal", (0.38, 0.18, 0.07, 1.0), metallic=0.88, roughness=0.28)
    mat_lid = create_material("DarkLidMetal", (0.06, 0.06, 0.07, 1.0), metallic=0.92, roughness=0.22)
    mat_silver = create_material("SilverMetal", (0.75, 0.75, 0.78, 1.0), metallic=0.95, roughness=0.18)

    # Construct complete square tin can object
    can_obj = create_tin_can(mat_body, mat_lid, mat_silver)
    bpy.context.scene.collection.objects.link(can_obj)

    # Crisp edge bevel for metallic rims and stamped features
    bevel_mod = can_obj.modifiers.new(name="EdgeBevel", type='BEVEL')
    bevel_mod.width = 0.003
    bevel_mod.segments = 2
    bevel_mod.limit_method = 'ANGLE'
    bevel_mod.angle_limit = math.radians(35)

    # Camera and lighting setup
    setup_camera_and_lighting()

if __name__ == "__main__":
    main()
