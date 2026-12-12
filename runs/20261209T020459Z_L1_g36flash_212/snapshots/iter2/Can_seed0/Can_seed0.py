import bpy
import bmesh
import math
from mathutils import Vector, Matrix

def clear_scene():
    """Clear all existing objects, meshes, materials, lights, and cameras."""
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

def make_ring_points(z, d, width=1.0, r_base=0.18, n_corner=6, n_edge=2):
    """Generate vertices for a 2D rounded square ring at height z with radial offset d."""
    half = width / 2.0
    cx0 = half - r_base
    cy0 = half - r_base

    target_half = max(0.01, half + d)
    
    if target_half < r_base:
        scale = target_half / half
        cx = cx0 * scale
        cy = cy0 * scale
        r_eff = r_base * scale
    else:
        cx = cx0
        cy = cy0
        r_eff = target_half - cx0

    corners = [
        (( cx,  cy), 0.0,                 math.pi / 2.0),
        ((-cx,  cy), math.pi / 2.0,       math.pi),
        ((-cx, -cy), math.pi,             3.0 * math.pi / 2.0),
        (( cx, -cy), 3.0 * math.pi / 2.0, 2.0 * math.pi)
    ]

    pts = []
    for idx in range(4):
        center, a_start, a_end = corners[idx]
        for i in range(n_corner):
            t = i / float(n_corner)
            ang = a_start + t * (a_end - a_start)
            px = center[0] + r_eff * math.cos(ang)
            py = center[1] + r_eff * math.sin(ang)
            pts.append(Vector((px, py, z)))

        p_arc_end = Vector((center[0] + r_eff * math.cos(a_end), center[1] + r_eff * math.sin(a_end), z))
        next_center, next_a_start, _ = corners[(idx + 1) % 4]
        p_next_start = Vector((next_center[0] + r_eff * math.cos(next_a_start), next_center[1] + r_eff * math.sin(next_a_start), z))

        for j in range(1, n_edge + 1):
            t = j / float(n_edge + 1)
            pts.append(p_arc_end.lerp(p_next_start, t))

    return pts

def add_pull_tab(bm, lid_z=0.980, silver_mat_idx=2):
    """Add pull tab and central attachment rivet directly into bmesh."""
    # Rivet
    r_pos = Vector((0.0, -0.15, lid_z))
    n_riv = 16
    r_radius = 0.022
    r_h = 0.010
    bot_v, top_v = [], []
    for i in range(n_riv):
        ang = 2.0 * math.pi * i / n_riv
        ca, sa = math.cos(ang), math.sin(ang)
        bot_v.append(bm.verts.new((r_pos.x + r_radius * ca, r_pos.y + r_radius * sa, r_pos.z)))
        top_v.append(bm.verts.new((r_pos.x + r_radius * ca, r_pos.y + r_radius * sa, r_pos.z + r_h)))

    for i in range(n_riv):
        nxt = (i + 1) % n_riv
        f = bm.faces.new([bot_v[i], bot_v[nxt], top_v[nxt], top_v[i]])
        f.material_index = silver_mat_idx

    f_bot = bm.faces.new(list(reversed(bot_v)))
    f_top = bm.faces.new(top_v)
    f_bot.material_index = silver_mat_idx
    f_top.material_index = silver_mat_idx

    # Ring handle
    ring_pos = Vector((0.0, 0.04, lid_z + 0.006))
    r_out = 0.085
    r_in = 0.050
    thick = 0.006
    n_seg = 24
    tilt_angle = math.radians(4.0)

    t_out, t_in, b_out, b_in = [], [], [], []
    for i in range(n_seg):
        ang = 2.0 * math.pi * i / n_seg
        ca, sa = math.cos(ang), math.sin(ang)

        lx_o, ly_o = r_out * ca, r_out * sa
        lx_i, ly_i = r_in * ca, r_in * sa

        lz_o = ly_o * math.sin(tilt_angle)
        lz_i = ly_i * math.sin(tilt_angle)

        xo, yo, zo = ring_pos.x + lx_o, ring_pos.y + ly_o, ring_pos.z + lz_o
        xi, yi, zi = ring_pos.x + lx_i, ring_pos.y + ly_i, ring_pos.z + lz_i

        t_out.append(bm.verts.new((xo, yo, zo + thick / 2.0)))
        t_in.append(bm.verts.new((xi, yi, zi + thick / 2.0)))
        b_out.append(bm.verts.new((xo, yo, zo - thick / 2.0)))
        b_in.append(bm.verts.new((xi, yi, zi - thick / 2.0)))

    for i in range(n_seg):
        nxt = (i + 1) % n_seg
        f1 = bm.faces.new([t_out[i], t_out[nxt], t_in[nxt], t_in[i]])
        f2 = bm.faces.new([b_out[nxt], b_out[i], b_in[i], b_in[nxt]])
        f3 = bm.faces.new([b_out[i], b_out[nxt], t_out[nxt], t_out[i]])
        f4 = bm.faces.new([t_in[i], t_in[nxt], b_in[nxt], b_in[i]])
        for f in (f1, f2, f3, f4):
            f.material_index = silver_mat_idx

    # Attachment tongue
    ty_min, ty_max = -0.15, -0.03
    tx = 0.035
    tz = lid_z + 0.005
    th_t = 0.005

    b0 = bm.verts.new((-tx, ty_min, tz))
    b1 = bm.verts.new(( tx, ty_min, tz))
    b2 = bm.verts.new(( tx, ty_max, tz))
    b3 = bm.verts.new((-tx, ty_max, tz))

    t0 = bm.verts.new((-tx, ty_min, tz + th_t))
    t1 = bm.verts.new(( tx, ty_min, tz + th_t))
    t2 = bm.verts.new(( tx, ty_max, tz + th_t))
    t3 = bm.verts.new((-tx, ty_max, tz + th_t))

    t_faces = [
        bm.faces.new([t0, t1, t2, t3]),
        bm.faces.new([b3, b2, b1, b0]),
        bm.faces.new([b0, b1, t1, t0]),
        bm.faces.new([b1, b2, t2, t1]),
        bm.faces.new([b2, b3, t3, t2]),
        bm.faces.new([b3, b0, t0, t3]),
    ]
    for f in t_faces:
        f.material_index = silver_mat_idx

def create_square_tin_can(mat_body, mat_lid, mat_silver):
    """Construct complete square tin can with recessed lid and rolled rim lip."""
    mesh = bpy.data.meshes.new("SquareTinCanMesh")
    bm = bmesh.new()

    # Profile stack defining height, inset/outset offset, and material assignment
    profile_data = [
        # Bottom seam crimp
        {"z": 0.000, "d": 0.015, "mat": 0},
        {"z": 0.030, "d": 0.015, "mat": 0},
        {"z": 0.040, "d": 0.000, "mat": 0},
        
        # Lower body wall & structural rib 1
        {"z": 0.300, "d": 0.000, "mat": 0},
        {"z": 0.320, "d": -0.008, "mat": 0},
        {"z": 0.380, "d": -0.008, "mat": 0},
        {"z": 0.400, "d": 0.000, "mat": 0},
        
        # Mid body wall & structural rib 2
        {"z": 0.650, "d": 0.000, "mat": 0},
        {"z": 0.670, "d": -0.008, "mat": 0},
        {"z": 0.730, "d": -0.008, "mat": 0},
        {"z": 0.750, "d": 0.000, "mat": 0},
        
        # Upper body wall
        {"z": 1.000, "d": 0.000, "mat": 0},
        
        # Rolled top metal lip / rim
        {"z": 1.030, "d": 0.015, "mat": 2},
        {"z": 1.050, "d": 0.012, "mat": 2},
        {"z": 1.055, "d": -0.010, "mat": 2},
        
        # Recessed lid well step down
        {"z": 1.010, "d": -0.030, "mat": 1},
        {"z": 0.980, "d": -0.040, "mat": 1},
        
        # Recessed dark lid stamped details
        {"z": 0.980, "d": -0.065, "mat": 1},
        {"z": 0.970, "d": -0.075, "mat": 1},
        {"z": 0.970, "d": -0.130, "mat": 1},
        {"z": 0.980, "d": -0.140, "mat": 1},
        {"z": 0.980, "d": -0.280, "mat": 1},
    ]

    ring_bm_verts = []
    for prof in profile_data:
        pts = make_ring_points(prof["z"], prof["d"], width=1.0, r_base=0.18, n_corner=6, n_edge=2)
        bm_verts = [bm.verts.new(p) for p in pts]
        ring_bm_verts.append(bm_verts)

    num_rings = len(ring_bm_verts)
    num_verts_per_ring = len(ring_bm_verts[0])

    # Connect ring loops into quad surface strips
    for k in range(num_rings - 1):
        mat_idx = profile_data[k]["mat"]
        r1 = ring_bm_verts[k]
        r2 = ring_bm_verts[k + 1]
        for m in range(num_verts_per_ring):
            m_next = (m + 1) % num_verts_per_ring
            f = bm.faces.new([r1[m], r1[m_next], r2[m_next], r2[m]])
            f.material_index = mat_idx

    # Bottom floor face
    bottom_face = bm.faces.new(list(reversed(ring_bm_verts[0])))
    bottom_face.material_index = 0

    # Top recessed center face
    top_face = bm.faces.new(ring_bm_verts[-1])
    top_face.material_index = 1

    # Add ring pull tab
    add_pull_tab(bm, lid_z=0.980, silver_mat_idx=2)

    # Set smooth shading flag on all faces
    for f in bm.faces:
        f.smooth = True

    bm.normal_update()
    bm.to_mesh(mesh)
    bm.free()

    obj = bpy.data.objects.new("SquareTinCan", mesh)
    obj.data.materials.append(mat_body)
    obj.data.materials.append(mat_lid)
    obj.data.materials.append(mat_silver)

    return obj

def setup_camera_and_lighting():
    """Setup studio environment with lights and camera focused on the object."""
    target_pos = Vector((0.0, 0.0, 0.52))

    # Elevated three-quarter perspective camera
    cam_data = bpy.data.cameras.new("Camera")
    cam_data.lens = 50
    cam_obj = bpy.data.objects.new("Camera", cam_data)
    cam_pos = Vector((2.2, -2.2, 1.70))
    cam_obj.location = cam_pos
    dir_vec = target_pos - cam_pos
    cam_obj.rotation_euler = dir_vec.to_track_quat('-Z', 'Y').to_euler()

    bpy.context.scene.collection.objects.link(cam_obj)
    bpy.context.scene.camera = cam_obj

    # Key light
    key_data = bpy.data.lights.new("KeyLight", type='AREA')
    key_data.energy = 350
    key_data.size = 1.5
    key_data.color = (1.0, 0.95, 0.90)
    key_obj = bpy.data.objects.new("KeyLight", key_data)
    key_obj.location = (2.5, -2.0, 3.2)
    key_obj.rotation_euler = (target_pos - key_obj.location).to_track_quat('-Z', 'Y').to_euler()
    bpy.context.scene.collection.objects.link(key_obj)

    # Fill light
    fill_data = bpy.data.lights.new("FillLight", type='AREA')
    fill_data.energy = 120
    fill_data.size = 2.0
    fill_data.color = (0.85, 0.92, 1.0)
    fill_obj = bpy.data.objects.new("FillLight", fill_data)
    fill_obj.location = (-2.2, -1.5, 2.0)
    fill_obj.rotation_euler = (target_pos - fill_obj.location).to_track_quat('-Z', 'Y').to_euler()
    bpy.context.scene.collection.objects.link(fill_obj)

    # Rim light for edge specular highlights
    rim_data = bpy.data.lights.new("RimLight", type='SPOT')
    rim_data.energy = 280
    rim_data.spot_size = math.radians(45)
    rim_data.color = (1.0, 0.98, 0.95)
    rim_obj = bpy.data.objects.new("RimLight", rim_data)
    rim_obj.location = (-1.6, 2.2, 2.6)
    rim_obj.rotation_euler = (target_pos - rim_obj.location).to_track_quat('-Z', 'Y').to_euler()
    bpy.context.scene.collection.objects.link(rim_obj)

def main():
    clear_scene()

    # Create materials
    mat_body = create_material("WarmBrownMetal", (0.38, 0.17, 0.06, 1.0), metallic=0.86, roughness=0.28)
    mat_lid = create_material("DarkLidMetal", (0.07, 0.07, 0.08, 1.0), metallic=0.92, roughness=0.22)
    mat_silver = create_material("SilverMetal", (0.80, 0.80, 0.82, 1.0), metallic=0.95, roughness=0.18)

    # Build tin can
    can_obj = create_square_tin_can(mat_body, mat_lid, mat_silver)
    bpy.context.scene.collection.objects.link(can_obj)

    # Bevel modifier for edge highlights
    bevel_mod = can_obj.modifiers.new(name="EdgeBevel", type='BEVEL')
    bevel_mod.width = 0.003
    bevel_mod.segments = 2
    bevel_mod.limit_method = 'ANGLE'
    bevel_mod.angle_limit = math.radians(35)

    setup_camera_and_lighting()

if __name__ == "__main__":
    main()
