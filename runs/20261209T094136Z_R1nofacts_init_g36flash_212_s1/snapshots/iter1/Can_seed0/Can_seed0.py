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

def get_ring_vertices(z, delta_r, w_base=1.0, d_base=1.0, r_base=0.16, seg=6):
    """Generate a clean 2D rounded rectangle vertex ring offset at Z height."""
    w = w_base + 2.0 * delta_r
    d = d_base + 2.0 * delta_r
    hw, hd = w / 2.0, d / 2.0

    r = max(0.01, r_base + delta_r)
    r = min(r, hw - 0.01, hd - 0.01)

    cx = hw - r
    cy = hd - r

    centers = [(cx, cy), (-cx, cy), (-cx, -cy), (cx, -cy)]
    start_angles = [0.0, math.pi / 2.0, math.pi, 3.0 * math.pi / 2.0]

    verts = []
    for c_idx in range(4):
        ccx, ccy = centers[c_idx]
        sa = start_angles[c_idx]
        for s in range(seg):
            angle = sa + (math.pi / 2.0) * (s / seg)
            px = ccx + r * math.cos(angle)
            py = ccy + r * math.sin(angle)
            verts.append(Vector((px, py, z)))

    return verts

def create_tin_can(mat_body, mat_lid):
    """Construct square tin body with rounded vertical edges, rim, and recessed stamped lid."""
    mesh = bpy.data.meshes.new("TinBodyMesh")
    mesh.materials.append(mat_body)
    mesh.materials.append(mat_lid)

    bm = bmesh.new()

    # Z profile spec: (height, radial_offset, material_index)
    rings_spec = [
        # Bottom crimped rim flare
        (0.000,  0.015, 0),
        (0.035,  0.015, 0),
        (0.045,  0.000, 0),
        # Body lower section
        (0.320,  0.000, 0),
        # Lower structural rib groove
        (0.350, -0.012, 0),
        (0.390, -0.012, 0),
        (0.420,  0.000, 0),
        # Body mid section
        (0.670,  0.000, 0),
        # Upper structural rib groove
        (0.700, -0.012, 0),
        (0.740, -0.012, 0),
        (0.770,  0.000, 0),
        # Body upper section
        (1.070,  0.000, 0),
        # Top rolled rim lip
        (1.110,  0.016, 0),
        (1.140,  0.008, 0),
        # Step down into deep recessed top lid
        (1.140, -0.035, 1),
        (1.060, -0.035, 1),
        # Stamped lid concentric details
        (1.060, -0.070, 1),
        (1.052, -0.075, 1),
        (1.052, -0.110, 1),
        (1.064, -0.115, 1),
        (1.064, -0.220, 1),
        (1.060, -0.225, 1),
        (1.060, -0.380, 1),
    ]

    all_rings_bm_verts = []
    for z, delta_r, mat_idx in rings_spec:
        pts = get_ring_vertices(z, delta_r, w_base=1.0, d_base=1.0, r_base=0.16, seg=6)
        bm_verts = [bm.verts.new(p) for p in pts]
        all_rings_bm_verts.append((bm_verts, mat_idx))

    n_rings = len(all_rings_bm_verts)
    n_pts = len(all_rings_bm_verts[0][0])

    # Connect adjacent rings with quad faces
    for r in range(n_rings - 1):
        r_curr, mat_curr = all_rings_bm_verts[r]
        r_next, mat_next = all_rings_bm_verts[r + 1]
        mat_idx = mat_next

        for i in range(n_pts):
            i_next = (i + 1) % n_pts
            v1 = r_curr[i]
            v2 = r_curr[i_next]
            v3 = r_next[i_next]
            v4 = r_next[i]
            f = bm.faces.new([v1, v2, v3, v4])
            f.material_index = mat_idx

    # Bottom cap
    bot_verts = all_rings_bm_verts[0][0]
    f_bot = bm.faces.new(reversed(bot_verts))
    f_bot.material_index = 0

    # Top lid center cap
    top_center_verts = all_rings_bm_verts[-1][0]
    f_top = bm.faces.new(top_center_verts)
    f_top.material_index = 1

    bm.to_mesh(mesh)
    bm.free()

    obj = bpy.data.objects.new("TinCanBody", mesh)
    return obj

def create_pull_tab(mat_silver):
    """Construct realistic ring pull opener inside recessed top lid."""
    mesh = bpy.data.meshes.new("PullTabMesh")
    bm = bmesh.new()

    # Rivet mount
    bmesh.ops.create_cone(
        bm, cap_ends=True, cap_tris=False, segments=16,
        radius1=0.024, radius2=0.020, depth=0.014,
        matrix=Matrix.Translation((0, -0.16, 1.069))
    )

    # Attachment tongue
    tongue = bmesh.ops.create_cube(
        bm, size=1.0,
        matrix=Matrix.Translation((0, -0.09, 1.070))
    )
    bmesh.ops.scale(bm, vec=(0.07, 0.11, 0.006), verts=tongue['verts'])

    # Circular ring pull
    ring_center = Vector((0, 0.05, 1.072))
    r_outer = 0.11
    r_inner = 0.06
    n_seg = 24
    thickness = 0.008

    ring_verts_top_out = []
    ring_verts_top_in = []
    ring_verts_bot_out = []
    ring_verts_bot_in = []

    for i in range(n_seg):
        angle = 2.0 * math.pi * i / n_seg
        cos_a = math.cos(angle)
        sin_a = math.sin(angle)

        vo_x = ring_center.x + r_outer * cos_a
        vo_y = ring_center.y + r_outer * sin_a
        vi_x = ring_center.x + r_inner * cos_a
        vi_y = ring_center.y + r_inner * sin_a

        vto = bm.verts.new((vo_x, vo_y, ring_center.z + thickness / 2.0))
        vti = bm.verts.new((vi_x, vi_y, ring_center.z + thickness / 2.0))
        vbo = bm.verts.new((vo_x, vo_y, ring_center.z - thickness / 2.0))
        vbi = bm.verts.new((vi_x, vi_y, ring_center.z - thickness / 2.0))

        ring_verts_top_out.append(vto)
        ring_verts_top_in.append(vti)
        ring_verts_bot_out.append(vbo)
        ring_verts_bot_in.append(vbi)

    bm.verts.ensure_lookup_table()

    for i in range(n_seg):
        nxt = (i + 1) % n_seg
        bm.faces.new([ring_verts_top_out[i], ring_verts_top_out[nxt], ring_verts_top_in[nxt], ring_verts_top_in[i]])
        bm.faces.new([ring_verts_bot_out[nxt], ring_verts_bot_out[i], ring_verts_bot_in[i], ring_verts_bot_in[nxt]])
        bm.faces.new([ring_verts_bot_out[i], ring_verts_bot_out[nxt], ring_verts_top_out[nxt], ring_verts_top_out[i]])
        bm.faces.new([ring_verts_top_in[i], ring_verts_top_in[nxt], ring_verts_bot_in[nxt], ring_verts_bot_in[i]])

    bm.to_mesh(mesh)
    bm.free()

    obj = bpy.data.objects.new("PullTab", mesh)
    obj.data.materials.append(mat_silver)
    return obj

def setup_camera_and_lighting():
    """Position camera for an elevated three-quarter perspective with studio lighting."""
    target_pos = Vector((0.0, 0.0, 0.55))

    # Elevated 3/4 camera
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

    # Rim light (highlight metallic top rim and edges)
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

    # Materials
    mat_body = create_material("WarmBrownMetal", (0.38, 0.18, 0.07, 1.0), metallic=0.88, roughness=0.30)
    mat_lid = create_material("DarkLidMetal", (0.07, 0.07, 0.08, 1.0), metallic=0.92, roughness=0.22)
    mat_silver = create_material("SilverMetal", (0.75, 0.75, 0.78, 1.0), metallic=0.95, roughness=0.18)

    # Geometry creation
    can_obj = create_tin_can(mat_body, mat_lid)
    tab_obj = create_pull_tab(mat_silver)

    col = bpy.context.scene.collection
    col.objects.link(can_obj)
    col.objects.link(tab_obj)

    # Combine into single object
    bpy.ops.object.select_all(action='DESELECT')
    can_obj.select_set(True)
    tab_obj.select_set(True)
    bpy.context.view_layer.objects.active = can_obj
    bpy.ops.object.join()

    final_obj = can_obj
    final_obj.name = "SquareTinCan"

    # Smooth shading
    for poly in final_obj.data.polygons:
        poly.use_smooth = True

    # Bevel modifier for metallic edge highlights
    bevel_mod = final_obj.modifiers.new(name="EdgeBevel", type='BEVEL')
    bevel_mod.width = 0.002
    bevel_mod.segments = 2
    bevel_mod.limit_method = 'ANGLE'
    bevel_mod.angle_limit = math.radians(40)

    # Camera and Lighting setup
    setup_camera_and_lighting()

if __name__ == "__main__":
    main()
