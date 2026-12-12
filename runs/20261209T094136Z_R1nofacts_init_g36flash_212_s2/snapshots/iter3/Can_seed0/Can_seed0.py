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

def create_material(name, color, metallic=0.9, roughness=0.25):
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

def get_rounded_square_loop(sx, sy, r, seg=8):
    """Generate a smooth 2D perimeter vertex loop for a rounded rectangle."""
    hx, hy = sx / 2.0, sy / 2.0
    r = min(r, hx - 0.01, hy - 0.01)
    
    centers = [
        (hx - r, hy - r, 0.0),              # Top-Right
        (-(hx - r), hy - r, math.pi/2.0),    # Top-Left
        (-(hx - r), -(hy - r), math.pi),     # Bottom-Left
        (hx - r, -(hy - r), 3.0*math.pi/2.0) # Bottom-Right
    ]
    
    pts = []
    for cx, cy, start_angle in centers:
        for i in range(seg):
            a = start_angle + (math.pi / 2.0) * (i / seg)
            x = cx + r * math.cos(a)
            y = cy + r * math.sin(a)
            pts.append((x, y))
    return pts

def create_square_tin(mat_body, mat_lid, mat_silver):
    """
    Construct a square tin can using continuous profile ring extrusion.
    Guarantees manifold geometry, softly rounded corners, structural body ribs,
    a rolled top rim, a deeply recessed dark lid, and a silver pull tab.
    """
    mesh = bpy.data.meshes.new("SquareTinMesh")
    bm = bmesh.new()

    sx, sy = 1.0, 1.0
    r_corner = 0.16
    seg_per_corner = 8
    base_pts = get_rounded_square_loop(sx, sy, r_corner, seg=seg_per_corner)
    N = len(base_pts)

    # Profile rings definition: (z_height, scale_factor, material_index)
    profile_rings = [
        (0.000, 0.980, 0),  # 0: Bottom face boundary
        (0.000, 1.000, 0),  # 1: Outer bottom edge
        (0.030, 1.018, 0),  # 2: Lower crimped seam flare
        (0.050, 1.000, 0),  # 3: Lower body transition
        (0.380, 1.000, 0),  # 4: Lower rib upper edge
        (0.400, 0.982, 0),  # 5: Lower rib indented groove
        (0.420, 1.000, 0),  # 6: Lower rib lower edge
        (0.730, 1.000, 0),  # 7: Upper rib upper edge
        (0.750, 0.982, 0),  # 8: Upper rib indented groove
        (0.770, 1.000, 0),  # 9: Upper rib lower edge
        (1.100, 1.000, 0),  # 10: Upper body shoulder
        (1.135, 1.018, 0),  # 11: Top crimped seam outer flare
        (1.150, 1.000, 0),  # 12: Top rim crest outer edge
        (1.150, 0.930, 1),  # 13: Top rim inner crest (start of recessed lid material)
        (1.060, 0.920, 1),  # 14: Recessed lid well drop wall bottom
        (1.060, 0.820, 1),  # 15: Recessed lid outer floor channel
        (1.054, 0.810, 1),  # 16: Lid stamped groove outer drop
        (1.054, 0.740, 1),  # 17: Lid stamped groove bottom
        (1.064, 0.730, 1),  # 18: Lid raised central panel outer rim
        (1.064, 0.050, 1),  # 19: Lid center inner ring
    ]

    # Instantiate rings of vertices
    ring_verts = []
    for z, scale, mat_idx in profile_rings:
        r_verts = []
        for x, y in base_pts:
            v = bm.verts.new((x * scale, y * scale, z))
            r_verts.append(v)
        ring_verts.append(r_verts)

    # 1. Close bottom floor face
    v_bot_center = bm.verts.new((0.0, 0.0, 0.000))
    for i in range(N):
        i_next = (i + 1) % N
        f = bm.faces.new([v_bot_center, ring_verts[0][i_next], ring_verts[0][i]])
        f.material_index = 0

    # 2. Build quad rings along height profile
    for r in range(len(profile_rings) - 1):
        mat_idx = profile_rings[r + 1][2]
        r1 = ring_verts[r]
        r2 = ring_verts[r + 1]
        for i in range(N):
            i_next = (i + 1) % N
            f = bm.faces.new([r1[i], r1[i_next], r2[i_next], r2[i]])
            f.material_index = mat_idx

    # 3. Close recessed lid center floor face
    v_top_center = bm.verts.new((0.0, 0.0, 1.064))
    r_last = ring_verts[-1]
    for i in range(N):
        i_next = (i + 1) % N
        f = bm.faces.new([r_last[i], r_last[i_next], v_top_center])
        f.material_index = 1

    # 4. Construct Silver Pull Tab & Attachment Rivet on Recessed Lid
    faces_before_tab = set(bm.faces)
    z_tab = 1.070

    # Attachment Rivet
    bmesh.ops.create_cone(
        bm, cap_ends=True, cap_tris=False, segments=16,
        radius1=0.024, radius2=0.018, depth=0.012,
        matrix=Matrix.Translation((0.0, -0.12, z_tab))
    )

    # Tongue Plate
    tongue = bmesh.ops.create_cube(
        bm, size=1.0,
        matrix=Matrix.Translation((0.0, -0.05, z_tab))
    )
    bmesh.ops.scale(bm, vec=(0.07, 0.11, 0.006), verts=tongue['verts'])

    # Circular Ring Pull
    ring_center = Vector((0.0, 0.08, z_tab))
    r_outer, r_inner = 0.12, 0.065
    n_seg = 24
    thickness = 0.006

    ring_verts_top_out, ring_verts_top_in = [], []
    ring_verts_bot_out, ring_verts_bot_in = [], []

    for i in range(n_seg):
        angle = 2.0 * math.pi * i / n_seg
        cos_a, sin_a = math.cos(angle), math.sin(angle)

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

    # Assign silver material to pull tab geometry
    for f in bm.faces:
        if f not in faces_before_tab:
            f.material_index = 2

    bm.normal_update()

    # Finalize BMesh
    bm.to_mesh(mesh)
    bm.free()

    obj = bpy.data.objects.new("SquareTinCan", mesh)
    obj.data.materials.append(mat_body)
    obj.data.materials.append(mat_lid)
    obj.data.materials.append(mat_silver)

    # Move origin to center of geometry bounding box
    mesh.shade_smooth()

    return obj

def setup_camera_and_lighting():
    """Set up camera for an elevated three-quarter view with 3-point studio lighting."""
    target_pos = Vector((0.0, 0.0, 0.55))

    # Elevated three-quarter camera
    cam_data = bpy.data.cameras.new("Camera")
    cam_data.lens = 55
    cam_obj = bpy.data.objects.new("Camera", cam_data)
    cam_pos = Vector((2.2, -2.2, 1.8))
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
    fill_data.energy = 95
    fill_data.size = 2.0
    fill_data.color = (0.88, 0.92, 1.0)
    fill_obj = bpy.data.objects.new("FillLight", fill_data)
    fill_obj.location = (-2.2, -1.5, 2.0)
    fill_obj.rotation_euler = (target_pos - fill_obj.location).to_track_quat('-Z', 'Y').to_euler()
    bpy.context.scene.collection.objects.link(fill_obj)

    # Rim light (metallic highlight)
    rim_data = bpy.data.lights.new("RimLight", type='SPOT')
    rim_data.energy = 240
    rim_data.spot_size = math.radians(45)
    rim_data.color = (1.0, 0.98, 0.95)
    rim_obj = bpy.data.objects.new("RimLight", rim_data)
    rim_obj.location = (-1.5, 2.2, 2.5)
    rim_obj.rotation_euler = (target_pos - rim_obj.location).to_track_quat('-Z', 'Y').to_euler()
    bpy.context.scene.collection.objects.link(rim_obj)

def main():
    clear_scene()

    # Materials setup
    mat_body = create_material("WarmBrownMetal", (0.42, 0.20, 0.08, 1.0), metallic=0.90, roughness=0.25)
    mat_lid = create_material("DarkLidMetal", (0.08, 0.08, 0.09, 1.0), metallic=0.92, roughness=0.22)
    mat_silver = create_material("SilverMetal", (0.80, 0.80, 0.82, 1.0), metallic=0.95, roughness=0.15)

    # Generate tin can geometry
    tin_obj = create_square_tin(mat_body, mat_lid, mat_silver)
    bpy.context.scene.collection.objects.link(tin_obj)

    # Bevel modifier for crisp highlights on sharp edges
    bevel_mod = tin_obj.modifiers.new(name="EdgeBevel", type='BEVEL')
    bevel_mod.width = 0.003
    bevel_mod.segments = 2
    bevel_mod.limit_method = 'ANGLE'
    bevel_mod.angle_limit = math.radians(40)

    # Position camera and scene lights
    setup_camera_and_lighting()

if __name__ == "__main__":
    main()
