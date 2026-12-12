import bpy
import bmesh
import math
from mathutils import Vector, Euler

def clear_scene():
    """Clear all existing objects from the scene."""
    bpy.ops.object.select_all(action='SELECT')
    bpy.ops.object.delete(confirm=False)

def create_materials():
    """Create warm orange-red shell, cream underside/joints, and eye materials."""
    # Main shell material
    shell_mat = bpy.data.materials.new(name="LobsterShell")
    shell_mat.use_nodes = True
    bsdf = shell_mat.node_tree.nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs['Base Color'].default_value = (0.75, 0.12, 0.02, 1.0)
        if 'Roughness' in bsdf.inputs:
            bsdf.inputs['Roughness'].default_value = 0.3
        if 'Specular IOR Level' in bsdf.inputs:
            bsdf.inputs['Specular IOR Level'].default_value = 0.5
        elif 'Specular' in bsdf.inputs:
            bsdf.inputs['Specular'].default_value = 0.5
            
    # Cream joint material
    cream_mat = bpy.data.materials.new(name="LobsterCream")
    cream_mat.use_nodes = True
    bsdf_c = cream_mat.node_tree.nodes.get("Principled BSDF")
    if bsdf_c:
        bsdf_c.inputs['Base Color'].default_value = (0.85, 0.65, 0.40, 1.0)
        if 'Roughness' in bsdf_c.inputs:
            bsdf_c.inputs['Roughness'].default_value = 0.4

    # Dark eye material
    eye_mat = bpy.data.materials.new(name="LobsterEye")
    eye_mat.use_nodes = True
    bsdf_e = eye_mat.node_tree.nodes.get("Principled BSDF")
    if bsdf_e:
        bsdf_e.inputs['Base Color'].default_value = (0.01, 0.01, 0.01, 1.0)
        if 'Roughness' in bsdf_e.inputs:
            bsdf_e.inputs['Roughness'].default_value = 0.05

    return shell_mat, cream_mat, eye_mat

def build_spiny_lobster():
    clear_scene()
    shell_mat, cream_mat, eye_mat = create_materials()

    parts = []

    # 1. CARAPACE (Cephalothorax)
    bm = bmesh.new()
    res_u, res_v = 20, 16
    carapace_len = 0.95
    rad_x, rad_z = 0.40, 0.34
    
    verts_grid = []
    for j in range(res_v + 1):
        v_row = []
        v_fac = j / res_v
        y = (0.5 - v_fac) * carapace_len
        shape_fac = math.sin(v_fac * math.pi * 0.85 + 0.15 * math.pi)
        rx, rz = rad_x * shape_fac, rad_z * shape_fac
        
        for i in range(res_u):
            u_angle = i * (2.0 * math.pi / res_u)
            x = rx * math.cos(u_angle)
            z = rz * math.sin(u_angle)
            if z < 0:
                z *= 0.65
            v = bm.verts.new((x, y + 0.45, z))
            v_row.append(v)
        verts_grid.append(v_row)
        
    for j in range(res_v):
        for i in range(res_u):
            ni = (i + 1) % res_u
            v1, v2 = verts_grid[j][i], verts_grid[j][ni]
            v3, v4 = verts_grid[j+1][ni], verts_grid[j+1][i]
            bm.faces.new((v1, v2, v3, v4))

    bmesh.ops.holes_fill(bm, edges=[e for e in bm.edges if e.is_boundary])
    bm.normal_update()
    
    carapace_mesh = bpy.data.meshes.new("Carapace")
    bm.to_mesh(carapace_mesh)
    bm.free()
    
    carapace_obj = bpy.data.objects.new("Carapace", carapace_mesh)
    bpy.context.collection.objects.link(carapace_obj)
    carapace_obj.data.materials.append(shell_mat)
    parts.append(carapace_obj)

    # Carapace Horns & Spines
    for side in [-1, 1]:
        # Rostral horn (large front horn)
        h_bm = bmesh.new()
        bmesh.ops.create_cone(h_bm, cap_ends=True, segments=8, radius1=0.05, radius2=0.008, depth=0.32)
        h_mesh = bpy.data.meshes.new(f"Horn_{side}")
        h_bm.to_mesh(h_mesh)
        h_bm.free()
        h_obj = bpy.data.objects.new(f"Horn_{side}", h_mesh)
        bpy.context.collection.objects.link(h_obj)
        h_obj.location = (side * 0.18, 0.85, 0.22)
        h_obj.rotation_euler = (math.radians(-25), side * math.radians(-15), side * math.radians(-10))
        h_obj.data.materials.append(shell_mat)
        parts.append(h_obj)

        # Spines attached onto carapace
        spine_locs = [
            (side * 0.16, 0.65, 0.28),
            (side * 0.26, 0.55, 0.24),
            (side * 0.20, 0.35, 0.30),
            (side * 0.30, 0.25, 0.22),
            (side * 0.18, 0.05, 0.30),
        ]
        for idx, loc in enumerate(spine_locs):
            sp_bm = bmesh.new()
            bmesh.ops.create_cone(sp_bm, cap_ends=True, segments=6, radius1=0.03, radius2=0.005, depth=0.12)
            sp_mesh = bpy.data.meshes.new(f"Spine_{side}_{idx}")
            sp_bm.to_mesh(sp_mesh)
            sp_bm.free()
            sp_obj = bpy.data.objects.new(f"Spine_{side}_{idx}", sp_mesh)
            bpy.context.collection.objects.link(sp_obj)
            sp_obj.location = loc
            sp_obj.rotation_euler = (math.radians(-35), side * math.radians(-20), 0)
            sp_obj.data.materials.append(shell_mat)
            parts.append(sp_obj)

    # 2. ABDOMEN (6 overlapping solid segments)
    num_seg = 6
    seg_len = 0.20
    for seg_i in range(num_seg):
        t = seg_i / (num_seg - 1)
        width = 0.38 * (1.0 - t * 0.35)
        height = 0.26 * (1.0 - t * 0.3)
        y_pos = 0.0 - seg_i * (seg_len * 0.72)
        z_pos = -0.02 - seg_i * 0.035
        
        seg_bm = bmesh.new()
        res_u, res_v = 16, 6
        v_grid = []
        for j in range(res_v + 1):
            row = []
            v_fac = j / res_v
            curr_y = (0.5 - v_fac) * seg_len
            for i in range(res_u + 1):
                u_fac = i / res_u
                ang = math.pi * u_fac
                x = -width * math.cos(ang)
                z = height * math.sin(ang)
                
                # Side pleura flaps
                if u_fac < 0.15:
                    z -= (0.15 - u_fac) * 1.1 * height
                elif u_fac > 0.85:
                    z -= (u_fac - 0.85) * 1.1 * height
                    
                v = seg_bm.verts.new((x, curr_y, z))
                row.append(v)
            v_grid.append(row)
            
        for j in range(res_v):
            for i in range(res_u):
                seg_bm.faces.new((v_grid[j][i], v_grid[j][i+1], v_grid[j+1][i+1], v_grid[j+1][i]))
                
        bmesh.ops.holes_fill(seg_bm, edges=[e for e in seg_bm.edges if e.is_boundary])
        seg_bm.normal_update()
        
        seg_mesh = bpy.data.meshes.new(f"AbdomenSeg_{seg_i}")
        seg_bm.to_mesh(seg_mesh)
        seg_bm.free()
        
        seg_obj = bpy.data.objects.new(f"AbdomenSeg_{seg_i}", seg_mesh)
        bpy.context.collection.objects.link(seg_obj)
        seg_obj.location = (0, y_pos, z_pos)
        seg_obj.rotation_euler = (math.radians(-3 * seg_i), 0, 0)
        seg_obj.data.materials.append(shell_mat)
        parts.append(seg_obj)

    # 3. TAIL FAN (Telson and side Uropods)
    tail_base_y = -num_seg * (seg_len * 0.72) + 0.05
    tail_base_z = -num_seg * 0.035
    
    # Telson
    tel_bm = bmesh.new()
    bmesh.ops.create_cone(tel_bm, cap_ends=True, segments=12, radius1=0.16, radius2=0.02, depth=0.40)
    tel_mesh = bpy.data.meshes.new("Telson")
    tel_bm.to_mesh(tel_mesh)
    tel_bm.free()
    tel_obj = bpy.data.objects.new("Telson", tel_mesh)
    bpy.context.collection.objects.link(tel_obj)
    tel_obj.scale = (1.0, 0.08, 1.0)
    tel_obj.rotation_euler = (math.radians(85), 0, 0)
    tel_obj.location = (0, tail_base_y - 0.18, tail_base_z)
    tel_obj.data.materials.append(shell_mat)
    parts.append(tel_obj)
    
    # Uropods
    for side in [-1, 1]:
        for u_i, (ang_y, scale_s) in enumerate([(0.32, 1.0), (0.60, 0.85)]):
            u_bm = bmesh.new()
            bmesh.ops.create_cone(u_bm, cap_ends=True, segments=12, radius1=0.14 * scale_s, radius2=0.02, depth=0.38 * scale_s)
            u_mesh = bpy.data.meshes.new(f"Uropod_{side}_{u_i}")
            u_bm.to_mesh(u_mesh)
            u_bm.free()
            u_obj = bpy.data.objects.new(f"Uropod_{side}_{u_i}", u_mesh)
            bpy.context.collection.objects.link(u_obj)
            u_obj.scale = (1.0, 0.08, 1.0)
            u_obj.rotation_euler = (math.radians(82), 0, side * ang_y)
            u_obj.location = (side * 0.10, tail_base_y - 0.16, tail_base_z - 0.01)
            u_obj.data.materials.append(cream_mat if u_i == 1 else shell_mat)
            parts.append(u_obj)

    # 4. EYES AND STALKS
    for side in [-1, 1]:
        st_bm = bmesh.new()
        bmesh.ops.create_cone(st_bm, cap_ends=True, segments=8, radius1=0.035, radius2=0.025, depth=0.14)
        st_mesh = bpy.data.meshes.new(f"EyeStalk_{side}")
        st_bm.to_mesh(st_mesh)
        st_bm.free()
        st_obj = bpy.data.objects.new(f"EyeStalk_{side}", st_mesh)
        bpy.context.collection.objects.link(st_obj)
        st_obj.location = (side * 0.15, 0.80, 0.12)
        st_obj.rotation_euler = (math.radians(-25), side * math.radians(25), 0)
        st_obj.data.materials.append(cream_mat)
        parts.append(st_obj)

        e_bm = bmesh.new()
        bmesh.ops.create_uvsphere(e_bm, u_segments=12, v_segments=12, radius=0.05)
        e_mesh = bpy.data.meshes.new(f"EyeBulb_{side}")
        e_bm.to_mesh(e_mesh)
        e_bm.free()
        e_obj = bpy.data.objects.new(f"EyeBulb_{side}", e_mesh)
        bpy.context.collection.objects.link(e_obj)
        e_obj.location = (side * 0.18, 0.86, 0.14)
        e_obj.data.materials.append(eye_mat)
        parts.append(e_obj)

    # 5. ANTENNAE (Long, stout, upward & backward curving)
    for side in [-1, 1]:
        ped_bm = bmesh.new()
        bmesh.ops.create_cone(ped_bm, cap_ends=True, segments=10, radius1=0.075, radius2=0.05, depth=0.30)
        ped_mesh = bpy.data.meshes.new(f"Peduncle_{side}")
        ped_bm.to_mesh(ped_mesh)
        ped_bm.free()
        ped_obj = bpy.data.objects.new(f"Peduncle_{side}", ped_mesh)
        bpy.context.collection.objects.link(ped_obj)
        ped_obj.location = (side * 0.16, 0.88, 0.08)
        ped_obj.rotation_euler = (math.radians(-35), side * math.radians(-20), side * math.radians(-10))
        ped_obj.data.materials.append(shell_mat)
        parts.append(ped_obj)

        # Main antenna flagellum curve
        curve_data = bpy.data.curves.new(name=f"AntennaCurve_{side}", type='CURVE')
        curve_data.dimensions = '3D'
        curve_data.fill_mode = 'FULL'
        curve_data.bevel_depth = 0.04
        curve_data.bevel_resolution = 5

        spline = curve_data.splines.new('BEZIER')
        pts = [
            (side * 0.20, 0.98, 0.12),
            (side * 0.38, 1.20, 0.45),
            (side * 0.52, 1.10, 1.00),
            (side * 0.62, 0.40, 1.60),
            (side * 0.68, -0.60, 1.90),
            (side * 0.72, -1.50, 2.00)
        ]
        spline.bezier_points.add(len(pts) - 1)
        for i, pt in enumerate(pts):
            bp = spline.bezier_points[i]
            bp.co = Vector(pt)
            h_vec = Vector((side * 0.04, -0.25 if i > 2 else 0.25, 0.25))
            bp.handle_left = Vector(pt) - h_vec
            bp.handle_right = Vector(pt) + h_vec
            bp.radius = max(0.15, 1.0 - (i / (len(pts) - 1)) * 0.82)

        ant_obj = bpy.data.objects.new(f"Antenna_{side}", curve_data)
        bpy.context.collection.objects.link(ant_obj)
        ant_obj.data.materials.append(shell_mat)
        
        bpy.context.view_layer.objects.active = ant_obj
        ant_obj.select_set(True)
        bpy.ops.object.convert(target='MESH')
        ant_obj.select_set(False)
        parts.append(ant_obj)

        # Small inner antennule
        an_curve = bpy.data.curves.new(name=f"Antennule_{side}", type='CURVE')
        an_curve.dimensions = '3D'
        an_curve.fill_mode = 'FULL'
        an_curve.bevel_depth = 0.015
        an_spline = an_curve.splines.new('BEZIER')
        an_pts = [
            (side * 0.06, 0.90, 0.04),
            (side * 0.09, 1.15, 0.06),
            (side * 0.12, 1.40, 0.02)
        ]
        an_spline.bezier_points.add(len(an_pts) - 1)
        for i, pt in enumerate(an_pts):
            bp = an_spline.bezier_points[i]
            bp.co = Vector(pt)
            bp.handle_left = Vector(pt) - Vector((0, 0.08, 0))
            bp.handle_right = Vector(pt) + Vector((0, 0.08, 0))
            bp.radius = 1.0 - i * 0.3
            
        an_obj = bpy.data.objects.new(f"Antennule_{side}", an_curve)
        bpy.context.collection.objects.link(an_obj)
        an_obj.data.materials.append(cream_mat)
        bpy.context.view_layer.objects.active = an_obj
        an_obj.select_set(True)
        bpy.ops.object.convert(target='MESH')
        an_obj.select_set(False)
        parts.append(an_obj)

    # 6. WALKING LEGS (5 pairs beneath carapace, jointed & pointed, NO claws)
    for i in range(5):
        y_leg = 0.65 - i * 0.13
        leg_scale = 1.0 - i * 0.05
        
        for side in [-1, 1]:
            joint_coords = [
                Vector((side * 0.20, y_leg, -0.08)),
                Vector((side * 0.46 * leg_scale, y_leg + 0.04, -0.20)),
                Vector((side * 0.62 * leg_scale, y_leg - 0.04, -0.45)),
                Vector((side * 0.54 * leg_scale, y_leg - 0.10, -0.70))
            ]
            
            for j in range(len(joint_coords) - 1):
                p1, p2 = joint_coords[j], joint_coords[j+1]
                v_seg = p2 - p1
                seg_len = v_seg.length
                mid = (p1 + p2) * 0.5
                
                r1 = 0.035 * (1.0 - j * 0.22)
                r2 = 0.035 * (1.0 - (j + 1) * 0.22)
                
                seg_bm = bmesh.new()
                bmesh.ops.create_cone(seg_bm, cap_ends=True, segments=8, radius1=r1, radius2=r2, depth=seg_len)
                seg_mesh = bpy.data.meshes.new(f"Leg_{i}_{side}_{j}")
                seg_bm.to_mesh(seg_mesh)
                seg_bm.free()
                
                seg_obj = bpy.data.objects.new(f"Leg_{i}_{side}_{j}", seg_mesh)
                bpy.context.collection.objects.link(seg_obj)
                seg_obj.location = mid
                
                phi = math.atan2(v_seg.y, v_seg.x)
                theta = math.acos(max(-1.0, min(1.0, v_seg.z / seg_len)))
                seg_obj.rotation_euler = Euler((0, theta, phi), 'ZXY')
                
                seg_obj.data.materials.append(cream_mat if j == 2 else shell_mat)
                parts.append(seg_obj)

    # 7. JOIN ALL PARTS INTO SINGLE MESH AT ORIGIN
    bpy.ops.object.select_all(action='DESELECT')
    for obj in parts:
        obj.select_set(True)
    
    bpy.context.view_layer.objects.active = parts[0]
    bpy.ops.object.join()
    
    final_obj = bpy.context.active_object
    final_obj.name = "SpinyLobster"
    
    for poly in final_obj.data.polygons:
        poly.use_smooth = True
        
    # Center object bounding box at scene origin
    bbox = [final_obj.matrix_world @ Vector(corner) for corner in final_obj.bound_box]
    min_b = Vector((min(v.x for v in bbox), min(v.y for v in bbox), min(v.z for v in bbox)))
    max_b = Vector((max(v.x for v in bbox), max(v.y for v in bbox), max(v.z for v in bbox)))
    center = (min_b + max_b) * 0.5
    
    final_obj.location = -center
    bpy.ops.object.transform_apply(location=True, rotation=False, scale=False)

if __name__ == "__main__":
    build_spiny_lobster()