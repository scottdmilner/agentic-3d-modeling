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

def generate_tin_loop_2d(w=1.0, h=1.0, r=0.16, corner_segs=6, side_segs=3):
    """Generate 2D positions and outward unit normals for a rounded square profile."""
    points = []
    normals = []
    
    cx = w / 2.0 - r
    cy = h / 2.0 - r
    
    centers = [(cx, cy), (-cx, cy), (-cx, -cy), (cx, -cy)]
    start_angles = [0.0, math.pi / 2.0, math.pi, 3.0 * math.pi / 2.0]
    
    for q in range(4):
        c_x, c_y = centers[q]
        a0 = start_angles[q]
        a1 = a0 + math.pi / 2.0
        
        # Corner arc
        for i in range(corner_segs):
            t = i / float(corner_segs)
            ang = a0 + t * (math.pi / 2.0)
            nx = math.cos(ang)
            ny = math.sin(ang)
            px = c_x + r * nx
            py = c_y + r * ny
            points.append(Vector((px, py)))
            normals.append(Vector((nx, ny)))
            
        # Straight edge leading to next corner
        next_q = (q + 1) % 4
        next_cx, next_cy = centers[next_q]
        next_a0 = start_angles[next_q]
        
        p_start = Vector((c_x + r * math.cos(a1), c_y + r * math.sin(a1)))
        p_end = Vector((next_cx + r * math.cos(next_a0), next_cy + r * math.sin(next_a0)))
        edge_n = Vector((math.cos(a1), math.sin(a1)))
        
        for i in range(side_segs):
            t = (i + 1.0) / float(side_segs + 1.0)
            p = p_start.lerp(p_end, t)
            points.append(p)
            normals.append(edge_n)
            
    return points, normals

def create_tin_body_and_lid(mat_body, mat_lid):
    """Construct square tin body with rounded corners, rolled rim, recessed lid, and body ribs."""
    mesh = bpy.data.meshes.new("TinBodyMesh")
    bm = bmesh.new()
    
    base_pts, base_ns = generate_tin_loop_2d(w=1.0, h=1.0, r=0.16, corner_segs=6, side_segs=3)
    num_pts = len(base_pts)
    
    # Precise vertical profile definition: (z, scale, offset)
    profile = [
        # Bottom floor (recessed base)
        (0.005, 0.00,  0.000),  # 0: Center of bottom
        (0.005, 0.82,  0.000),  # 1: Inner bottom floor
        (0.002, 0.94,  0.000),  # 2: Outer bottom step
        
        # Outer body wall & bottom seam
        (0.000, 1.00,  0.008),  # 3: Outer bottom rim base
        (0.015, 1.00,  0.015),  # 4: Bottom seam bulge
        (0.035, 1.00,  0.000),  # 5: Main wall base
        
        # Lower body rib
        (0.380, 1.00,  0.000),  # 6: Below lower rib
        (0.395, 1.00, -0.006),  # 7: Lower rib top slope
        (0.405, 1.00, -0.010),  # 8: Lower rib groove center
        (0.415, 1.00, -0.006),  # 9: Lower rib bottom slope
        (0.430, 1.00,  0.000),  # 10: Above lower rib
        
        # Upper body rib
        (0.720, 1.00,  0.000),  # 11: Below upper rib
        (0.735, 1.00, -0.006),  # 12: Upper rib top slope
        (0.745, 1.00, -0.010),  # 13: Upper rib groove center
        (0.755, 1.00, -0.006),  # 14: Upper rib bottom slope
        (0.770, 1.00,  0.000),  # 15: Above upper rib
        
        # Top rolled outer rim
        (1.080, 1.00,  0.000),  # 16: Main wall upper top
        (1.105, 1.00,  0.010),  # 17: Rolled rim outer flare
        (1.125, 1.00,  0.015),  # 18: Rolled rim apex
        (1.130, 1.00,  0.006),  # 19: Rolled rim top inner curve
        
        # Recessed lid inner drop wall (clearly defined recessed well)
        (1.120, 1.00, -0.025),  # 20: Inner lip top chamfer
        (1.060, 1.00, -0.035),  # 21: Inner lip wall bottom (recess floor level)
        
        # Recessed lid surface & stamped concentric details
        (1.060, 0.94, -0.035),  # 22: Outer lid floor
        (1.054, 0.88, -0.035),  # 23: Outer debossed ring channel start
        (1.054, 0.82, -0.035),  # 24: Outer debossed ring channel end
        (1.065, 0.76, -0.035),  # 25: Step up to raised middle panel
        (1.065, 0.52, -0.035),  # 26: Central raised panel
        (1.058, 0.46, -0.035),  # 27: Inner debossed ring start
        (1.058, 0.40, -0.035),  # 28: Inner debossed ring end
        (1.063, 0.35, -0.035),  # 29: Center cap panel edge
        (1.063, 0.00,  0.000),  # 30: Lid center point
    ]
    
    # Generate 3D vertex rings
    rings = []
    for z, scale, offset in profile:
        if scale == 0.0:
            v = bm.verts.new((0.0, 0.0, z))
            rings.append([v])
        else:
            ring_verts = []
            for p, n in zip(base_pts, base_ns):
                pos_2d = (p + n * offset) * scale
                v = bm.verts.new((pos_2d.x, pos_2d.y, z))
                ring_verts.append(v)
            rings.append(ring_verts)
            
    bm.verts.ensure_lookup_table()
    
    # Construct clean quad and triangle fan faces across all rings
    for j in range(len(profile) - 1):
        r1 = rings[j]
        r2 = rings[j + 1]
        mat_idx = 1 if j >= 20 else 0  # Mat 0: Body, Mat 1: Recessed Lid
        
        if len(r1) == 1 and len(r2) > 1:
            v_center = r1[0]
            for k in range(num_pts):
                k_next = (k + 1) % num_pts
                f = bm.faces.new([v_center, r2[k_next], r2[k]])
                f.material_index = mat_idx
        elif len(r1) > 1 and len(r2) == 1:
            v_center = r2[0]
            for k in range(num_pts):
                k_next = (k + 1) % num_pts
                f = bm.faces.new([r1[k], r1[k_next], v_center])
                f.material_index = mat_idx
        else:
            for k in range(num_pts):
                k_next = (k + 1) % num_pts
                f = bm.faces.new([r1[k], r1[k_next], r2[k_next], r2[k]])
                f.material_index = mat_idx
                
    bm.normal_update()
    bm.to_mesh(mesh)
    bm.free()
    
    obj = bpy.data.objects.new("TinBody", mesh)
    obj.data.materials.append(mat_body)
    obj.data.materials.append(mat_lid)
    return obj

def create_pull_tab(mat_silver):
    """Construct silver metallic pull ring and attachment rivet on recessed lid surface."""
    mesh = bpy.data.meshes.new("PullTabMesh")
    bm = bmesh.new()

    # Rivet head sitting inside the recessed lid well (z = 1.065)
    bmesh.ops.create_cone(
        bm, cap_ends=True, cap_tris=False, segments=16,
        radius1=0.024, radius2=0.020, depth=0.012,
        matrix=Matrix.Translation((0, -0.22, 1.071))
    )

    # Attachment tongue plate
    tongue = bmesh.ops.create_cube(
        bm, size=1.0,
        matrix=Matrix.Translation((0, -0.12, 1.073))
    )
    bmesh.ops.scale(bm, vec=(0.07, 0.15, 0.005), verts=tongue['verts'])

    # Ring pull tilted slightly inside the recess
    ring_center = Vector((0, 0.06, 1.077))
    tilt_angle = math.radians(6)
    rot_m = Matrix.Rotation(tilt_angle, 4, 'X')

    r_outer = 0.105
    r_inner = 0.062
    n_seg = 24
    thickness = 0.006

    ring_verts_top_out = []
    ring_verts_top_in = []
    ring_verts_bot_out = []
    ring_verts_bot_in = []

    for i in range(n_seg):
        angle = 2.0 * math.pi * i / n_seg
        cos_a = math.cos(angle)
        sin_a = math.sin(angle)

        p_to = Vector((r_outer * cos_a, r_outer * sin_a, thickness / 2.0))
        p_ti = Vector((r_inner * cos_a, r_inner * sin_a, thickness / 2.0))
        p_bo = Vector((r_outer * cos_a, r_outer * sin_a, -thickness / 2.0))
        p_bi = Vector((r_inner * cos_a, r_inner * sin_a, -thickness / 2.0))

        vto = bm.verts.new(ring_center + rot_m @ p_to)
        vti = bm.verts.new(ring_center + rot_m @ p_ti)
        vbo = bm.verts.new(ring_center + rot_m @ p_bo)
        vbi = bm.verts.new(ring_center + rot_m @ p_bi)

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
    """Position camera for elevated three-quarter view with 3-point studio lighting."""
    target_pos = Vector((0.0, 0.0, 0.55))

    cam_data = bpy.data.cameras.new("Camera")
    cam_data.lens = 55
    cam_obj = bpy.data.objects.new("Camera", cam_data)
    cam_pos = Vector((2.2, -2.2, 1.8))
    cam_obj.location = cam_pos
    dir_vec = target_pos - cam_pos
    cam_obj.rotation_euler = dir_vec.to_track_quat('-Z', 'Y').to_euler()

    bpy.context.scene.collection.objects.link(cam_obj)
    bpy.context.scene.camera = cam_obj

    # Key light
    key_data = bpy.data.lights.new("KeyLight", type='AREA')
    key_data.energy = 280
    key_data.size = 1.5
    key_data.color = (1.0, 0.95, 0.90)
    key_obj = bpy.data.objects.new("KeyLight", key_data)
    key_obj.location = (2.5, -1.8, 3.0)
    key_obj.rotation_euler = (target_pos - key_obj.location).to_track_quat('-Z', 'Y').to_euler()
    bpy.context.scene.collection.objects.link(key_obj)

    # Fill light
    fill_data = bpy.data.lights.new("FillLight", type='AREA')
    fill_data.energy = 90
    fill_data.size = 2.0
    fill_data.color = (0.88, 0.92, 1.0)
    fill_obj = bpy.data.objects.new("FillLight", fill_data)
    fill_obj.location = (-2.2, -1.5, 2.0)
    fill_obj.rotation_euler = (target_pos - fill_obj.location).to_track_quat('-Z', 'Y').to_euler()
    bpy.context.scene.collection.objects.link(fill_obj)

    # Rim light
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
    mat_body = create_material("WarmBrownMetal", (0.42, 0.20, 0.08, 1.0), metallic=0.88, roughness=0.28)
    mat_lid = create_material("DarkLidMetal", (0.08, 0.08, 0.10, 1.0), metallic=0.92, roughness=0.22)
    mat_silver = create_material("SilverMetal", (0.78, 0.78, 0.80, 1.0), metallic=0.95, roughness=0.18)

    # Sub-components
    tin_obj = create_tin_body_and_lid(mat_body, mat_lid)
    tab_obj = create_pull_tab(mat_silver)

    col = bpy.context.scene.collection
    col.objects.link(tin_obj)
    col.objects.link(tab_obj)

    # Join into a single unified tin can object
    bpy.ops.object.select_all(action='DESELECT')
    tin_obj.select_set(True)
    tab_obj.select_set(True)
    bpy.context.view_layer.objects.active = tin_obj
    bpy.ops.object.join()

    final_obj = tin_obj
    final_obj.name = "SquareTinCan"

    # Smooth shading across all faces
    for poly in final_obj.data.polygons:
        poly.use_smooth = True

    setup_camera_and_lighting()

if __name__ == "__main__":
    main()