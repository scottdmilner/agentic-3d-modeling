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

def get_rounded_square_profile(w=1.0, d=1.0, r=0.16, pts_per_corner=8):
    """Generate 2D vertices for a rounded square profile with smooth corner arcs."""
    hx = (w / 2.0) - r
    hy = (d / 2.0) - r
    pts = []
    corners = [
        (hx, hy, 0.0, math.pi / 2.0),
        (-hx, hy, math.pi / 2.0, math.pi),
        (-hx, -hy, math.pi, 3.0 * math.pi / 2.0),
        (hx, -hy, 3.0 * math.pi / 2.0, 2.0 * math.pi),
    ]
    for cx, cy, start_angle, end_angle in corners:
        for i in range(pts_per_corner):
            a = start_angle + (end_angle - start_angle) * (i / pts_per_corner)
            pts.append((cx + r * math.cos(a), cy + r * math.sin(a)))
    return pts

def create_tin_can_bmesh():
    """Construct a clean, non-pinched square tin can with recessed dark lid and top rim."""
    bm = bmesh.new()
    profile_2d = get_rounded_square_profile(w=1.0, d=1.0, r=0.16, pts_per_corner=8)
    num_pts = len(profile_2d)

    # Vertical ring layout defining tin geometry: (z_height, scale_factor, material_index)
    # Material index 0 = Warm Brown Body, 1 = Recessed Dark Lid
    ring_specs = [
        # Bottom recess floor
        (0.010, 0.000, 0),  # Bottom center vertex
        (0.005, 0.920, 0),  # Bottom inner floor ring
        (0.000, 0.990, 0),  # Bottom outer edge
        # Bottom crimped seam
        (0.030, 1.025, 0),  # Outer crimp seam flare
        (0.050, 1.000, 0),  # Base wall transition
        # Lower main wall & rib 1
        (0.350, 1.000, 0),  # Lower wall
        (0.370, 0.982, 0),  # Lower rib start (indented band)
        (0.410, 0.982, 0),  # Lower rib end
        (0.430, 1.000, 0),  # Mid wall lower
        # Upper main wall & rib 2
        (0.700, 1.000, 0),  # Mid wall upper
        (0.720, 0.982, 0),  # Upper rib start (indented band)
        (0.760, 0.982, 0),  # Upper rib end
        (0.780, 1.000, 0),  # Upper wall
        # Top rolled rim lip
        (1.080, 1.000, 0),  # Under rim shoulder
        (1.120, 1.032, 0),  # Top rim flared outer lip
        (1.140, 1.015, 0),  # Top rim crest (outer top edge)
        (1.130, 0.920, 0),  # Rim inner lip corner
        # Recessed dark lid well
        (1.060, 0.910, 1),  # Recessed lid inner wall (drops 0.07 units down)
        (1.060, 0.860, 1),  # Outer lid channel
        (1.065, 0.820, 1),  # Outer lid step up
        (1.065, 0.680, 1),  # Stamped concentric ridge outer
        (1.058, 0.660, 1),  # Stamped concentric ridge inner groove
        (1.062, 0.520, 1),  # Recessed lid center panel
        (1.062, 0.000, 1),  # Lid center vertex
    ]

    rings = []
    for z, scale, mat_idx in ring_specs:
        if scale == 0.0:
            v = bm.verts.new((0.0, 0.0, z))
            rings.append(([v], mat_idx, True))
        else:
            ring_verts = [bm.verts.new((px * scale, py * scale, z)) for px, py in profile_2d]
            rings.append((ring_verts, mat_idx, False))

    bm.verts.ensure_lookup_table()

    # Bridge consecutive rings with clean quad loops or triangle fans at caps
    for r in range(len(rings) - 1):
        verts_a, mat_a, is_center_a = rings[r]
        verts_b, mat_b, is_center_b = rings[r + 1]
        face_mat = mat_b if mat_b != 0 else mat_a

        if is_center_a:
            c_vert = verts_a[0]
            for i in range(num_pts):
                v_next = verts_b[(i + 1) % num_pts]
                v_curr = verts_b[i]
                f = bm.faces.new([c_vert, v_next, v_curr])
                f.material_index = face_mat
        elif is_center_b:
            c_vert = verts_b[0]
            for i in range(num_pts):
                v_curr = verts_a[i]
                v_next = verts_a[(i + 1) % num_pts]
                f = bm.faces.new([v_curr, v_next, c_vert])
                f.material_index = face_mat
        else:
            for i in range(num_pts):
                v1 = verts_a[i]
                v2 = verts_a[(i + 1) % num_pts]
                v3 = verts_b[(i + 1) % num_pts]
                v4 = verts_b[i]
                f = bm.faces.new([v1, v2, v3, v4])
                f.material_index = face_mat

    # Add silver ring pull tab on the recessed lid surface
    existing_faces = set(bm.faces)

    # Attachment rivet head
    bmesh.ops.create_cone(
        bm, cap_ends=True, cap_tris=False, segments=16,
        radius1=0.026, radius2=0.022, depth=0.014,
        matrix=Matrix.Translation((0.0, -0.15, 1.069))
    )

    # Attachment tongue
    tongue = bmesh.ops.create_cube(
        bm, size=1.0,
        matrix=Matrix.Translation((0.0, -0.06, 1.071))
    )
    bmesh.ops.scale(bm, vec=(0.075, 0.11, 0.006), verts=tongue['verts'])

    # Circular pull ring
    ring_center = Vector((0.0, 0.08, 1.074))
    r_outer = 0.115
    r_inner = 0.065
    n_seg = 24
    thickness = 0.007

    top_out, top_in, bot_out, bot_in = [], [], [], []
    for i in range(n_seg):
        a = 2.0 * math.pi * i / n_seg
        ca, sa = math.cos(a), math.sin(a)
        top_out.append(bm.verts.new((ring_center.x + r_outer * ca, ring_center.y + r_outer * sa, ring_center.z + thickness / 2.0)))
        top_in.append(bm.verts.new((ring_center.x + r_inner * ca, ring_center.y + r_inner * sa, ring_center.z + thickness / 2.0)))
        bot_out.append(bm.verts.new((ring_center.x + r_outer * ca, ring_center.y + r_outer * sa, ring_center.z - thickness / 2.0)))
        bot_in.append(bm.verts.new((ring_center.x + r_inner * ca, ring_center.y + r_inner * sa, ring_center.z - thickness / 2.0)))

    bm.verts.ensure_lookup_table()
    for i in range(n_seg):
        nxt = (i + 1) % n_seg
        bm.faces.new([top_out[i], top_out[nxt], top_in[nxt], top_in[i]])
        bm.faces.new([bot_out[nxt], bot_out[i], bot_in[i], bot_in[nxt]])
        bm.faces.new([bot_out[i], bot_out[nxt], top_out[nxt], top_out[i]])
        bm.faces.new([top_in[i], top_in[nxt], bot_in[nxt], bot_in[i]])

    # Material index 2 = Silver Metallic Pull Tab
    for f in bm.faces:
        if f not in existing_faces:
            f.material_index = 2

    return bm

def setup_camera_and_lighting():
    """Position camera for an elevated three-quarter view with studio 3-point lighting."""
    target_pos = Vector((0.0, 0.0, 0.58))

    # Elevated three-quarter view camera setup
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

    # Fill light (cool studio fill)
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

    # Create materials
    mat_body = create_material("WarmBrownMetal", (0.40, 0.20, 0.08, 1.0), metallic=0.88, roughness=0.28)
    mat_lid = create_material("DarkLidMetal", (0.08, 0.08, 0.09, 1.0), metallic=0.92, roughness=0.22)
    mat_silver = create_material("SilverMetal", (0.75, 0.75, 0.78, 1.0), metallic=0.95, roughness=0.18)

    # Build tin can mesh
    mesh = bpy.data.meshes.new("SquareTinCanMesh")
    bm = create_tin_can_bmesh()
    bm.to_mesh(mesh)
    bm.free()

    obj = bpy.data.objects.new("SquareTinCan", mesh)
    obj.data.materials.append(mat_body)
    obj.data.materials.append(mat_lid)
    obj.data.materials.append(mat_silver)

    bpy.context.scene.collection.objects.link(obj)

    # Set smooth shading across polygons
    for poly in obj.data.polygons:
        poly.use_smooth = True

    # Add subtle bevel modifier for crisp metallic edge highlights
    bevel_mod = obj.modifiers.new(name="EdgeBevel", type='BEVEL')
    bevel_mod.width = 0.003
    bevel_mod.segments = 2
    bevel_mod.limit_method = 'ANGLE'
    bevel_mod.angle_limit = math.radians(40)

    # Setup camera and lighting
    setup_camera_and_lighting()

if __name__ == "__main__":
    main()