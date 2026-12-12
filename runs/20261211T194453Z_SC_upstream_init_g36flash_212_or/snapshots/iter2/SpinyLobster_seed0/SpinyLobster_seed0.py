import bpy
import bmesh
import math
from mathutils import Vector, Euler

def clear_scene():
    bpy.ops.object.select_all(action='SELECT')
    bpy.ops.object.delete(confirm=False)

def create_materials():
    shell_mat = bpy.data.materials.new(name="LobsterShell")
    shell_mat.use_nodes = True
    bsdf = shell_mat.node_tree.nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs['Base Color'].default_value = (0.8, 0.2, 0.05, 1.0)
        bsdf.inputs['Roughness'].default_value = 0.3
        if 'Specular IOR Level' in bsdf.inputs:
            bsdf.inputs['Specular IOR Level'].default_value = 0.6
        elif 'Specular' in bsdf.inputs:
            bsdf.inputs['Specular'].default_value = 0.6

    cream_mat = bpy.data.materials.new(name="LobsterCream")
    cream_mat.use_nodes = True
    bsdf_c = cream_mat.node_tree.nodes.get("Principled BSDF")
    if bsdf_c:
        bsdf_c.inputs['Base Color'].default_value = (0.9, 0.75, 0.55, 1.0)
        bsdf_c.inputs['Roughness'].default_value = 0.4

    eye_mat = bpy.data.materials.new(name="LobsterEye")
    eye_mat.use_nodes = True
    bsdf_e = eye_mat.node_tree.nodes.get("Principled BSDF")
    if bsdf_e:
        bsdf_e.inputs['Base Color'].default_value = (0.01, 0.01, 0.01, 1.0)
        bsdf_e.inputs['Roughness'].default_value = 0.1

    return shell_mat, cream_mat, eye_mat

def create_spine(name, base_rad, height, loc, rot, material):
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=True, segments=8, radius1=base_rad, radius2=0.001, depth=height)
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    obj.location = loc
    obj.rotation_euler = rot
    obj.data.materials.append(material)
    return obj

def build_spiny_lobster():
    clear_scene()
    shell_mat, cream_mat, eye_mat = create_materials()
    parts = []

    # 1. CARAPACE (Solid sub-divided cylinder shape)
    bm = bmesh.new()
    res_u, res_v = 24, 16
    carapace_len = 1.1
    
    verts_grid = []
    for j in range(res_v + 1):
        v_fac = j / res_v
        y = (0.5 - v_fac) * carapace_len
        # Taper slightly at front and back
        shape_fac = math.sin(v_fac * math.pi * 0.8 + 0.1 * math.pi)
        rx = 0.42 * shape_fac
        rz = 0.35 * shape_fac
        
        row = []
        for i in range(res_u):
            u_angle = i * (2.0 * math.pi / res_u)
            x = rx * math.cos(u_angle)
            z = rz * math.sin(u_angle)
            # Flatten belly slightly
            if z < 0:
                z *= 0.7
            v = bm.verts.new((x, y + 0.4, z))
            row.append(v)
        verts_grid.append(row)
        
    for j in range(res_v):
        for i in range(res_u):
            ni = (i + 1) % res_u
            v1, v2 = verts_grid[j][i], verts_grid[j][ni]
            v3, v4 = verts_grid[j+1][ni], verts_grid[j+1][i]
            bm.faces.new((v1, v2, v3, v4))

    # Close front and back ends to keep carapace solid
    bmesh.ops.holes_fill(bm, edges=[e for e in bm.edges if e.is_boundary])
    bm.normal_update()
    
    c_mesh = bpy.data.meshes.new("Carapace")
    bm.to_mesh(c_mesh)
    bm.free()
    c_obj = bpy.data.objects.new("Carapace", c_mesh)
    bpy.context.collection.objects.link(c_obj)
    c_obj.data.materials.append(shell_mat)
    parts.append(c_obj)

    # 2. CARAPACE SPINES & HORNS (Embedded deeply into carapace surface)
    for side in [-1, 1]:
        # Rostral horns (large frontal spines over eyes)
        h_obj = create_spine(f"RostralHorn_{side}", 0.06, 0.4, 
                             (side * 0.14, 0.88, 0.22), 
                             (math.radians(-30), side * math.radians(-15), side * math.radians(-10)), 
                             shell_mat)
        parts.append(h_obj)
        
        # Carapace dorsal & lateral spines
        spines_data = [
            (side * 0.12, 0.70, 0.28, -25, side * -10),
            (side * 0.22, 0.55, 0.25, -20, side * -20),
            (side * 0.15, 0.40, 0.30, -20, side * -10),
            (side * 0.28, 0.30, 0.22, -15, side * -25),
            (side * 0.18, 0.10, 0.28, -15, side * -10),
        ]
        for idx, (sx, sy, sz, rx, ry) in enumerate(spines_data):
            sp_obj = create_spine(f"CarapaceSpine_{side}_{idx}", 0.035, 0.15,
                                  (sx, sy, sz),
                                  (math.radians(rx), math.radians(ry), 0),
                                  shell_mat)
            parts.append(sp_obj)

    # 3. SOLID ABDOMEN SEGMENTS (6 overlapping solid rings)
    num_seg = 6
    seg_len = 0.22
    for seg_i in range(num_seg):
        t = seg_i / (num_seg - 1)
        w = 0.38 * (1.0 - t * 0.32)
        h = 0.28 * (1.0 - t * 0.28)
        y_pos = 0.0 - seg_i * (seg_len * 0.70)
        z_pos = -0.02 - seg_i * 0.04
        
        seg_bm = bmesh.new()
        # Create solid cylinder segment
        bmesh.ops.create_cone(seg_bm, cap_ends=True, segments=16, radius1=w, radius2=w * 0.9, depth=seg_len)
        
        # Scale z to flatten slightly and pull side pleura down
        for v in seg_bm.verts:
            v.co.z *= (h / w)
            if abs(v.co.x) > w * 0.5:
                v.co.z -= 0.06 # Side pleura flaps
                
        seg_mesh = bpy.data.meshes.new(f"AbdomenSeg_{seg_i}")
        seg_bm.to_mesh(seg_mesh)
        seg_bm.free()
        
        seg_obj = bpy.data.objects.new(f"AbdomenSeg_{seg_i}", seg_mesh)
        bpy.context.collection.objects.link(seg_obj)
        seg_obj.location = (0, y_pos, z_pos)
        seg_obj.rotation_euler = (math.radians(-90 - seg_i * 3), 0, 0)
        seg_obj.data.materials.append(shell_mat)
        parts.append(seg_obj)

    # 4. TAIL FAN (Telson and Uropods attached to last segment)
    tail_y = -num_seg * (seg_len * 0.70) + 0.02
    tail_z = -num_seg * 0.04
    
    # Telson (Center flap)
    tel_bm = bmesh.new()
    bmesh.ops.create_cone(tel_bm, cap_ends=True, segments=12, radius1=0.16, radius2=0.03, depth=0.42)
    tel_mesh = bpy.data.meshes.new("Telson")
    tel_bm.to_mesh(tel_mesh)
    tel_bm.free()
    tel_obj = bpy.data.objects.new("Telson", tel_mesh)
    bpy.context.collection.objects.link(tel_obj)
    tel_obj.scale = (1.0, 0.08, 1.0)
    tel_obj.rotation_euler = (math.radians(82), 0, 0)
    tel_obj.location = (0, tail_y - 0.18, tail_z)
    tel_obj.data.materials.append(shell_mat)
    parts.append(tel_obj)
    
    # Uropods (Side flaps)
    for side in [-1, 1]:
        for u_i, (ang_z, scale_s) in enumerate([(0.35, 1.0), (0.65, 0.85)]):
            u_bm = bmesh.new()
            bmesh.ops.create_cone(u_bm, cap_ends=True, segments=12, radius1=0.15 * scale_s, radius2=0.02, depth=0.38 * scale_s)
            u_mesh = bpy.data.meshes.new(f"Uropod_{side}_{u_i}")
            u_bm.to_mesh(u_mesh)
            u_bm.free()
            u_obj = bpy.data.objects.new(f"Uropod_{side}_{u_i}", u_mesh)
            bpy.context.collection.objects.link(u_obj)
            u_obj.scale = (1.0, 0.08, 1.0)
            u_obj.rotation_euler = (math.radians(80), 0, side * ang_z)
            u_obj.location = (side * 0.09, tail_y - 0.16, tail_z)
            u_obj.data.materials.append(cream_mat if u_i == 1 else shell_mat)
            parts.append(u_obj)

    # 5. EYES & EYE STALKS
    for side in [-1, 1]:
        st_bm = bmesh.new()
        bmesh.ops.create_cone(st_bm, cap_ends=True, segments=8, radius1=0.035, radius2=0.025, depth=0.12)
        st_mesh = bpy.data.meshes.new(f"EyeStalk_{side}")
        st_bm.to_mesh(st_mesh)
        st_bm.free()
        st_obj = bpy.data.objects.new(f"EyeStalk_{side}", st_mesh)
        bpy.context.collection.objects.link(st_obj)
        st_obj.location = (side * 0.14, 0.82, 0.10)
        st_obj.rotation_euler = (math.radians(-20), side * math.radians(30), 0)
        st_obj.data.materials.append(cream_mat)
        parts.append(st_obj)

        e_bm = bmesh.new()
        bmesh.ops.create_uvsphere(e_bm, u_segments=12, v_segments=12, radius=0.045)
        e_mesh = bpy.data.meshes.new(f"EyeBulb_{side}")
        e_bm.to_mesh(e_mesh)
        e_bm.free()
        e_obj = bpy.data.objects.new(f"EyeBulb_{side}", e_mesh)
        bpy.context.collection.objects.link(e_obj)
        e_obj.location = (side * 0.17, 0.87, 0.12)
        e_obj.data.materials.append(eye_mat)
        parts.append(e_obj)

    # 6. ANTENNAE (Long, stout, smooth upward & backward sweeping curves)
    for side in [-1, 1]:
        # Heavy antenna base (peduncle)
        ped_bm = bmesh.new()
        bmesh.ops.create_cone(ped_bm, cap_ends=True, segments=10, radius1=0.08, radius2=0.05, depth=0.28)
        ped_mesh = bpy.data.meshes.new(f"Peduncle_{side}")
        ped_bm.to_mesh(ped_mesh)
        ped_bm.free()
        ped_obj = bpy.data.objects.new(f"Peduncle_{side}", ped_mesh)
        bpy.context.collection.objects.link(ped_obj)
        ped_obj.location = (side * 0.16, 0.88, 0.08)
        ped_obj.rotation_euler = (math.radians(-40), side * math.radians(-25), side * math.radians(-10))
        ped_obj.data.materials.append(shell_mat)
        parts.append(ped_obj)

        # Smooth upward sweeping long flagellum curve
        curve_data = bpy.data.curves.new(name=f"AntennaCurve_{side}", type='CURVE')
        curve_data.dimensions = '3D'
        curve_data.fill_mode = 'FULL'
        curve_data.bevel_depth = 0.045
        curve_data.bevel_resolution = 6

        spline = curve_data.splines.new('BEZIER')
        pts = [
            (side * 0.20, 0.95, 0.10),
            (side * 0.40, 1.15, 0.50),
            (side * 0.50, 0.70, 1.10),
            (side * 0.55, 0.00, 1.60),
            (side * 0.60, -0.90, 1.95),
            (side * 0.65, -1.80, 2.10)
        ]
        spline.bezier_points.add(len(pts) - 1)
        for i, pt in enumerate(pts):
            bp = spline.bezier_points[i]
            bp.co = Vector(pt)
            # Smooth tangency vector back along body
            tangent = Vector((side * 0.05, -0.4 if i > 1 else 0.3, 0.35))
            bp.handle_left = Vector(pt) - tangent
            bp.handle_right = Vector(pt) + tangent
            bp.radius = max(0.12, 1.0 - (i / (len(pts) - 1)) * 0.85)

        ant_obj = bpy.data.objects.new(f"Antenna_{side}", curve_data)
        bpy.context.collection.objects.link(ant_obj)
        ant_obj.data.materials.append(shell_mat)
        
        bpy.context.view_layer.objects.active = ant_obj
        ant_obj.select_set(True)
        bpy.ops.object.convert(target='MESH')
        ant_obj.select_set(False)
        parts.append(ant_obj)

        # Small inner antennules
        an_curve = bpy.data.curves.new(name=f"Antennule_{side}", type='CURVE')
        an_curve.dimensions = '3D'
        an_curve.fill_mode = 'FULL'
        an_curve.bevel_depth = 0.015
        an_spline = an_curve.splines.new('BEZIER')
        an_pts = [
            (side * 0.06, 0.90, 0.04),
            (side * 0.08, 1.15, 0.06),
            (side * 0.10, 1.35, 0.02)
        ]
        an_spline.bezier_points.add(len(an_pts) - 1)
        for i, pt in enumerate(an_pts):
            bp = an_spline.bezier_points[i]
            bp.co = Vector(pt)
            bp.handle_left = Vector(pt) - Vector((0, 0.06, 0))
            bp.handle_right = Vector(pt) + Vector((0, 0.06, 0))
            bp.radius = 1.0 - i * 0.3
            
        an_obj = bpy.data.objects.new(f"Antennule_{side}", an_curve)
        bpy.context.collection.objects.link(an_obj)
        an_obj.data.materials.append(cream_mat)
        bpy.context.view_layer.objects.active = an_obj
        an_obj.select_set(True)
        bpy.ops.object.convert(target='MESH')
        an_obj.select_set(False)
        parts.append(an_obj)

    # 7. WALKING LEGS (5 pairs, properly jointed & sprawling outwards)
    for i in range(5):
        y_leg = 0.62 - i * 0.12
        leg_len_fac = 1.0 - i * 0.04
        
        for side in [-1, 1]:
            # Multi-segment crustacean leg path: Body -> Base -> Elbow out -> Knee down -> Pointed Tip
            p0 = Vector((side * 0.18, y_leg, -0.10))
            p1 = Vector((side * 0.42 * leg_len_fac, y_leg + 0.02, -0.18))
            p2 = Vector((side * 0.56 * leg_len_fac, y_leg - 0.05, -0.42))
            p3 = Vector((side * 0.48 * leg_len_fac, y_leg - 0.10, -0.68))
            
            joint_coords = [p0, p1, p2, p3]
            
            for j in range(len(joint_coords) - 1):
                pt_a, pt_b = joint_coords[j], joint_coords[j+1]
                v_seg = pt_b - pt_a
                length = v_seg.length
                mid = (pt_a + pt_b) * 0.5
                
                r1 = 0.04 * (1.0 - j * 0.25)
                r2 = 0.04 * (1.0 - (j + 1) * 0.25)
                
                seg_bm = bmesh.new()
                bmesh.ops.create_cone(seg_bm, cap_ends=True, segments=8, radius1=r1, radius2=r2, depth=length)
                seg_mesh = bpy.data.meshes.new(f"Leg_{i}_{side}_{j}")
                seg_bm.to_mesh(seg_mesh)
                seg_bm.free()
                
                seg_obj = bpy.data.objects.new(f"Leg_{i}_{side}_{j}", seg_mesh)
                bpy.context.collection.objects.link(seg_obj)
                seg_obj.location = mid
                
                phi = math.atan2(v_seg.y, v_seg.x)
                theta = math.acos(max(-1.0, min(1.0, v_seg.z / length)))
                seg_obj.rotation_euler = Euler((0, theta, phi), 'ZXY')
                
                seg_obj.data.materials.append(cream_mat if j == 2 else shell_mat)
                parts.append(seg_obj)

    # 8. JOIN ALL PARTS INTO SINGLE MESH AT ORIGIN
    bpy.ops.object.select_all(action='DESELECT')
    for obj in parts:
        obj.select_set(True)
    
    bpy.context.view_layer.objects.active = parts[0]
    bpy.ops.object.join()
    
    final_obj = bpy.context.active_object
    final_obj.name = "SpinyLobster"
    
    for poly in final_obj.data.polygons:
        poly.use_smooth = True
        
    bbox = [final_obj.matrix_world @ Vector(corner) for corner in final_obj.bound_box]
    min_b = Vector((min(v.x for v in bbox), min(v.y for v in bbox), min(v.z for v in bbox)))
    max_b = Vector((max(v.x for v in bbox), max(v.y for v in bbox), max(v.z for v in bbox)))
    center = (min_b + max_b) * 0.5
    
    final_obj.location = -center
    bpy.ops.object.transform_apply(location=True, rotation=False, scale=False)

if __name__ == "__main__":
    build_spiny_lobster()