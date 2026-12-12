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

def generate_rounded_square_2d(width, depth, radius, n_corner_verts=8):
    """Generate smooth 2D cross-section vertices for a rounded square with 4-fold symmetry."""
    half_w = width / 2.0 - radius
    half_d = depth / 2.0 - radius
    verts_2d = []

    corner_centers = [
        (half_w, half_d, 0.0, math.pi / 2.0),
        (-half_w, half_d, math.pi / 2.0, math.pi),
        (-half_w, -half_d, math.pi, 1.5 * math.pi),
        (half_w, -half_d, 1.5 * math.pi, 2.0 * math.pi),
    ]

    for cx, cy, start_angle, end_angle in corner_centers:
        for i in range(n_corner_verts):
            t = i / float(n_corner_verts)
            angle = start_angle + t * (end_angle - start_angle)
            x = cx + radius * math.cos(angle)
            y = cy + radius * math.sin(angle)
            verts_2d.append((x, y))

    return verts_2d

def create_tin_body(mat_body, mat_lid):
    """Construct main tin body with smooth rounded corners, crimp seams, ribs, and a deep recessed lid well."""
    mesh = bpy.data.meshes.new("TinBodyMesh")
    bm = bmesh.new()

    width, depth, radius = 1.0, 1.0, 0.16
    verts_2d = generate_rounded_square_2d(width, depth, radius, n_corner_verts=8)
    n_pts = len(verts_2d)

    # Profile definition: (radial_scale, z_height, material_index)
    profile = [
        # Bottom crimp seam
        (0.92, 0.000, 0),
        (1.02, 0.000, 0),
        (0.99, 0.025, 0),
        (1.00, 0.050, 0),
        # Lower structural rib
        (1.00, 0.350, 0),
        (0.985, 0.375, 0),
        (1.00, 0.400, 0),
        # Upper structural rib
        (1.00, 0.680, 0),
        (0.985, 0.705, 0),
        (1.00, 0.730, 0),
        # Top rolled rim
        (1.00, 1.020, 0),
        (1.03, 1.065, 0),
        (0.99, 1.085, 0),
        # Inner rim drop into recessed lid surface
        (0.88, 1.080, 1),
        (0.88, 1.030, 1),
        # Stamped lid details
        (0.82, 1.030, 1),
        (0.82, 1.038, 1),
        (0.68, 1.038, 1),
        (0.68, 1.030, 1),
        (0.50, 1.030, 1),
        (0.50, 1.025, 1),
    ]

    loops_verts = []
    for s, z, mat_idx in profile:
        row = []
        for x, y in verts_2d:
            v = bm.verts.new((x * s, y * s, z))
            row.append(v)
        loops_verts.append(row)

    bm.verts.ensure_lookup_table()

    # Bridge profile loops with quads
    for k in range(len(profile) - 1):
        mat_idx = profile[k][2]
        row_a = loops_verts[k]
        row_b = loops_verts[k + 1]
        for i in range(n_pts):
            nxt = (i + 1) % n_pts
            f = bm.faces.new([row_a[i], row_a[nxt], row_b[nxt], row_b[i]])
            f.material_index = mat_idx

    # Bottom cap
    v_bot_center = bm.verts.new((0.0, 0.0, profile[0][1]))
    row_bot = loops_verts[0]
    for i in range(n_pts):
        nxt = (i + 1) % n_pts
        f = bm.faces.new([v_bot_center, row_bot[nxt], row_bot[i]])
        f.material_index = 0

    # Recessed lid center cap
    v_top_center = bm.verts.new((0.0, 0.0, profile[-1][1]))
    row_top = loops_verts[-1]
    for i in range(n_pts):
        nxt = (i + 1) % n_pts
        f = bm.faces.new([v_top_center, row_top[i], row_top[nxt]])
        f.material_index = 1

    for f in bm.faces:
        f.smooth = True

    bm.to_mesh(mesh)
    bm.free()

    obj = bpy.data.objects.new("TinBody", mesh)
    obj.data.materials.append(mat_body)
    obj.data.materials.append(mat_lid)
    return obj

def create_pull_tab(mat_silver):
    """Construct a metallic pull tab, rivet, and ring pull seated inside the recessed lid."""
    mesh = bpy.data.meshes.new("PullTabMesh")
    bm = bmesh.new()

    # Center attachment rivet
    rivet_pos = Vector((0.0, -0.18, 1.030))
    bmesh.ops.create_cone(
        bm, cap_ends=True, cap_tris=False, segments=16,
        radius1=0.024, radius2=0.018, depth=0.012,
        matrix=Matrix.Translation(rivet_pos + Vector((0, 0, 0.006)))
    )

    # Tab attachment tongue
    tongue_matrix = Matrix.Translation((0.0, -0.09, 1.036))
    tongue = bmesh.ops.create_cube(bm, size=1.0, matrix=tongue_matrix)
    bmesh.ops.scale(bm, vec=(0.07, 0.14, 0.005), verts=tongue['verts'])

    # Ring pull tab
    ring_center = Vector((0.0, 0.09, 1.042))
    r_out = 0.105
    r_in = 0.060
    n_seg = 32
    thick = 0.007

    rot_x = math.radians(6.0)
    cos_r = math.cos(rot_x)
    sin_r = math.sin(rot_x)

    top_out, top_in, bot_out, bot_in = [], [], [], []

    for i in range(n_seg):
        angle = 2.0 * math.pi * i / n_seg
        ca, sa = math.cos(angle), math.sin(angle)

        lx_o, ly_o = r_out * ca, r_out * sa
        lx_i, ly_i = r_in * ca, r_in * sa

        for lx, ly, v_top_list, v_bot_list in [
            (lx_o, ly_o, top_out, bot_out),
            (lx_i, ly_i, top_in, bot_in)
        ]:
            rx = lx
            ry = ly * cos_r - (thick / 2.0) * sin_r
            rz = ly * sin_r + (thick / 2.0) * cos_r
            v_top = bm.verts.new(ring_center + Vector((rx, ry, rz)))

            ry_b = ly * cos_r - (-thick / 2.0) * sin_r
            rz_b = ly * sin_r + (-thick / 2.0) * cos_r
            v_bot = bm.verts.new(ring_center + Vector((rx, ry_b, rz_b)))

            v_top_list.append(v_top)
            v_bot_list.append(v_bot)

    bm.verts.ensure_lookup_table()

    for i in range(n_seg):
        nxt = (i + 1) % n_seg
        bm.faces.new([top_out[i], top_out[nxt], top_in[nxt], top_in[i]])
        bm.faces.new([bot_out[nxt], bot_out[i], bot_in[i], bot_in[nxt]])
        bm.faces.new([bot_out[i], bot_out[nxt], top_out[nxt], top_out[i]])
        bm.faces.new([top_in[i], top_in[nxt], bot_in[nxt], bot_in[i]])

    for f in bm.faces:
        f.smooth = True

    bm.to_mesh(mesh)
    bm.free()

    obj = bpy.data.objects.new("PullTab", mesh)
    obj.data.materials.append(mat_silver)
    return obj

def setup_camera_and_lighting():
    """Position camera for an elevated three-quarter view with studio metallic lighting."""
    target_pos = Vector((0.0, 0.0, 0.55))

    # Elevated three-quarter camera setup
    cam_data = bpy.data.cameras.new("Camera")
    cam_data.lens = 55
    cam_obj = bpy.data.objects.new("Camera", cam_data)
    cam_pos = Vector((2.2, -2.2, 1.85))
    cam_obj.location = cam_pos
    dir_vec = target_pos - cam_pos
    cam_obj.rotation_euler = dir_vec.to_track_quat('-Z', 'Y').to_euler()

    bpy.context.scene.collection.objects.link(cam_obj)
    bpy.context.scene.camera = cam_obj

    # Warm studio key light
    key_data = bpy.data.lights.new("KeyLight", type='AREA')
    key_data.energy = 320
    key_data.size = 1.8
    key_data.color = (1.0, 0.94, 0.88)
    key_obj = bpy.data.objects.new("KeyLight", key_data)
    key_obj.location = (2.5, -2.0, 3.2)
    key_obj.rotation_euler = (target_pos - key_obj.location).to_track_quat('-Z', 'Y').to_euler()
    bpy.context.scene.collection.objects.link(key_obj)

    # Cool fill light
    fill_data = bpy.data.lights.new("FillLight", type='AREA')
    fill_data.energy = 110
    fill_data.size = 2.2
    fill_data.color = (0.85, 0.92, 1.0)
    fill_obj = bpy.data.objects.new("FillLight", fill_data)
    fill_obj.location = (-2.2, -1.8, 2.2)
    fill_obj.rotation_euler = (target_pos - fill_obj.location).to_track_quat('-Z', 'Y').to_euler()
    bpy.context.scene.collection.objects.link(fill_obj)

    # Sharp rim light to highlight top rim and metallic edges
    rim_data = bpy.data.lights.new("RimLight", type='SPOT')
    rim_data.energy = 260
    rim_data.spot_size = math.radians(50)
    rim_data.color = (1.0, 0.98, 0.95)
    rim_obj = bpy.data.objects.new("RimLight", rim_data)
    rim_obj.location = (-1.6, 2.4, 2.8)
    rim_obj.rotation_euler = (target_pos - rim_obj.location).to_track_quat('-Z', 'Y').to_euler()
    bpy.context.scene.collection.objects.link(rim_obj)

def main():
    clear_scene()

    # Materials
    mat_body = create_material("WarmBrownMetal", (0.42, 0.20, 0.08, 1.0), metallic=0.90, roughness=0.28)
    mat_lid = create_material("DarkLidMetal", (0.08, 0.08, 0.09, 1.0), metallic=0.92, roughness=0.25)
    mat_silver = create_material("SilverMetal", (0.80, 0.80, 0.82, 1.0), metallic=0.95, roughness=0.20)

    # Geometry assembly
    body_obj = create_tin_body(mat_body, mat_lid)
    tab_obj = create_pull_tab(mat_silver)

    col = bpy.context.scene.collection
    col.objects.link(body_obj)
    col.objects.link(tab_obj)

    # Join into a single unified tin can object
    bpy.ops.object.select_all(action='DESELECT')
    body_obj.select_set(True)
    tab_obj.select_set(True)
    bpy.context.view_layer.objects.active = body_obj
    bpy.ops.object.join()

    final_obj = body_obj
    final_obj.name = "SquareTinCan"

    # Edge split modifier for crisp rim steps while maintaining smooth vertical corners
    edge_split = final_obj.modifiers.new(name="EdgeSplit", type='EDGE_SPLIT')
    edge_split.split_angle = math.radians(40)
    edge_split.use_edge_angle = True

    # Camera and lighting
    setup_camera_and_lighting()

if __name__ == "__main__":
    main()