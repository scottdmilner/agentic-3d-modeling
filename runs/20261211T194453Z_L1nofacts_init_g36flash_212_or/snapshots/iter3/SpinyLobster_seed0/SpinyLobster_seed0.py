import bpy
import bmesh
import math
from mathutils import Vector, Euler, Matrix

def clear_scene():
    """Clear all existing mesh, light, and camera objects from the scene."""
    bpy.ops.object.select_all(action='SELECT')
    bpy.ops.object.delete(confirm=False)
    
    # Remove orphan data blocks
    for collection in [bpy.data.meshes, bpy.data.curves, bpy.data.materials]:
        for block in collection:
            if block.users == 0:
                collection.remove(block)

def create_cylinder_between_points(name, p1, p2, r1, r2, segments=10):
    """Utility to create a tapered cylinder cleanly connecting two 3D points."""
    vec = p2 - p1
    length = vec.length
    if length < 1e-6:
        return None
    
    mesh = bpy.data.meshes.new(name + "_mesh")
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    
    bm = bmesh.new()
    bmesh.ops.create_cone(
        bm,
        cap_ends=True,
        segments=segments,
        radius1=r1,
        radius2=r2,
        depth=length
    )
    bm.to_mesh(mesh)
    bm.free()
    
    # Center and align along vec
    obj.location = (p1 + p2) / 2.0
    z_axis = Vector((0, 0, 1))
    rot_quat = z_axis.rotation_difference(vec.normalized())
    obj.rotation_mode = 'QUATERNION'
    obj.rotation_quaternion = rot_quat
    
    return obj

def add_spine(carapace_obj, pos, dir_vec, radius, length):
    """Create a sharp spine anchored directly to a specified surface coordinate."""
    p1 = Vector(pos)
    dir_v = Vector(dir_vec).normalized()
    p2 = p1 + dir_v * length
    spine_obj = create_cylinder_between_points("Spine", p1, p2, radius, 0.0005, segments=6)
    if spine_obj and carapace_obj:
        spine_obj.parent = carapace_obj

def build_carapace():
    """Build the compact, spiny cephalothorax with rostral horns, carapace spines, and ventral sternum."""
    mesh = bpy.data.meshes.new("CarapaceMesh")
    obj = bpy.data.objects.new("Carapace", mesh)
    bpy.context.collection.objects.link(obj)
    
    bm = bmesh.new()
    
    subdiv_ring = 20
    length_segments = 16
    
    verts_grid = []
    for j in range(length_segments + 1):
        v_row = []
        v_factor = j / length_segments
        # Carapace extends from y = +0.135 to y = -0.135
        y = 0.135 - v_factor * 0.270
        
        # Carapace profile: rounded front, broad midsection, remaining wide at rear rim
        if v_factor < 0.25:
            profile_scale = 0.65 + 0.35 * math.sin((v_factor / 0.25) * (math.pi / 2.0))
        else:
            profile_scale = 1.0 - 0.12 * ((v_factor - 0.25) / 0.75)**2
            
        rad_x = 0.082 * profile_scale
        rad_z = 0.068 * profile_scale
        z_offset = 0.010 + 0.012 * math.sin(math.pi * v_factor)
        
        for i in range(subdiv_ring):
            angle = i * (2.0 * math.pi / subdiv_ring)
            x = rad_x * math.cos(angle)
            z = rad_z * math.sin(angle) + z_offset
            
            # Slightly flatten the ventral underside
            if z < z_offset - 0.015:
                z = z_offset - 0.015 + (z - (z_offset - 0.015)) * 0.4
                
            v = bm.verts.new((x, y, z))
            v_row.append(v)
        verts_grid.append(v_row)
        
    for j in range(length_segments):
        for i in range(subdiv_ring):
            ni = (i + 1) % subdiv_ring
            v1 = verts_grid[j][i]
            v2 = verts_grid[j][ni]
            v3 = verts_grid[j+1][ni]
            v4 = verts_grid[j+1][i]
            bm.faces.new((v1, v2, v3, v4))
            
    bm.to_mesh(mesh)
    bm.free()
    
    subsurf = obj.modifiers.new(name="Subsurf", type='SUBSURF')
    subsurf.levels = 1
    subsurf.render_levels = 2

    # Ventral sternum plate to seal the underside where legs attach cleanly
    sternum_mesh = bpy.data.meshes.new("SternumMesh")
    sternum_obj = bpy.data.objects.new("Sternum", sternum_mesh)
    bpy.context.collection.objects.link(sternum_obj)
    
    s_bm = bmesh.new()
    bmesh.ops.create_cube(s_bm, size=1.0)
    s_bm.to_mesh(sternum_mesh)
    s_bm.free()
    sternum_obj.location = (0, -0.005, -0.018)
    sternum_obj.scale = (0.09, 0.21, 0.035)
    sternum_obj.parent = obj

    # 1. Rostral Horns (large forward/upward curving main spines)
    for side in [-1, 1]:
        p_base = Vector((side * 0.032, 0.115, 0.040))
        p_mid  = Vector((side * 0.038, 0.145, 0.070))
        p_tip  = Vector((side * 0.042, 0.175, 0.095))
        
        s1 = create_cylinder_between_points(f"RostralHorn_base_{side}", p_base, p_mid, 0.010, 0.006, segments=8)
        s2 = create_cylinder_between_points(f"RostralHorn_tip_{side}", p_mid, p_tip, 0.006, 0.001, segments=8)
        if s1: s1.parent = obj
        if s2: s2.parent = obj

    # 2. Carapace Spines (dorsal and lateral rows)
    spine_data = [
        # Frontal / Supraorbital smaller spines
        ((-0.02, 0.125, 0.035), (-0.05, 0.8, 0.4), 0.005, 0.035),
        ((0.02, 0.125, 0.035), (0.05, 0.8, 0.4), 0.005, 0.035),
        # Dorsal rows
        ((-0.03, 0.08, 0.065), (-0.1, 0.3, 0.9), 0.005, 0.028),
        ((0.03, 0.08, 0.065), (0.1, 0.3, 0.9), 0.005, 0.028),
        ((-0.045, 0.03, 0.068), (-0.2, 0.3, 0.9), 0.005, 0.026),
        ((0.045, 0.03, 0.068), (0.2, 0.3, 0.9), 0.005, 0.026),
        ((-0.05, -0.02, 0.065), (-0.2, 0.2, 0.9), 0.005, 0.024),
        ((0.05, -0.02, 0.065), (0.2, 0.2, 0.9), 0.005, 0.024),
        ((-0.052, -0.07, 0.060), (-0.3, 0.1, 0.9), 0.004, 0.022),
        ((0.052, -0.07, 0.060), (0.3, 0.1, 0.9), 0.004, 0.022),
        # Lateral rows
        ((-0.075, 0.06, 0.025), (-0.8, 0.3, 0.3), 0.004, 0.020),
        ((0.075, 0.06, 0.025), (0.8, 0.3, 0.3), 0.004, 0.020),
        ((-0.080, 0.01, 0.025), (-0.8, 0.2, 0.3), 0.004, 0.020),
        ((0.080, 0.01, 0.025), (0.8, 0.2, 0.3), 0.004, 0.020),
        ((-0.080, -0.04, 0.022), (-0.8, 0.1, 0.3), 0.004, 0.020),
        ((0.080, -0.04, 0.022), (0.8, 0.1, 0.3), 0.004, 0.020),
    ]
    
    for pos, dir_v, r, l in spine_data:
        add_spine(obj, pos, dir_v, r, l)
        
    return obj

def build_abdomen():
    """Build wide 6-segmented abdomen with overlapping carapace plates, merging continuously with carapace."""
    abdomen_segments = []
    num_segments = 6
    
    # Position first segment inside the carapace rear rim to eliminate any gap
    start_y = -0.105
    segment_spacing = 0.055
    
    for seg_i in range(num_segments):
        t = seg_i / (num_segments - 1)
        
        width = 0.155 * (1.0 - t * 0.38)
        height = 0.092 * (1.0 - t * 0.38)
        seg_length = 0.068
        
        y_pos = start_y - seg_i * segment_spacing
        z_pos = -0.005 - (seg_i ** 1.2) * 0.008
        
        mesh = bpy.data.meshes.new(f"AbdomenSegMesh_{seg_i}")
        obj = bpy.data.objects.new(f"AbdomenSeg_{seg_i}", mesh)
        bpy.context.collection.objects.link(obj)
        
        bm = bmesh.new()
        subdiv_x = 16
        subdiv_y = 6
        
        verts_grid = []
        for j in range(subdiv_y + 1):
            v_row = []
            fy = j / subdiv_y
            curr_y = (0.5 - fy) * seg_length
            
            for i in range(subdiv_x + 1):
                angle = -math.pi * 0.65 + (i / subdiv_x) * (math.pi * 1.30)
                
                x = width * 0.5 * math.sin(angle)
                z = height * math.cos(angle)
                
                # Form pointed downward side pleura (lateral plates)
                if abs(angle) > math.pi * 0.42:
                    pleura_factor = (abs(angle) - math.pi * 0.42) / (math.pi * 0.23)
                    z -= 0.035 * pleura_factor
                    curr_y_offset = -0.012 * pleura_factor
                else:
                    curr_y_offset = 0.0
                    
                v = bm.verts.new((x, curr_y + curr_y_offset, z))
                v_row.append(v)
            verts_grid.append(v_row)
            
        for j in range(subdiv_y):
            for i in range(subdiv_x):
                v1 = verts_grid[j][i]
                v2 = verts_grid[j][i+1]
                v3 = verts_grid[j+1][i+1]
                v4 = verts_grid[j+1][i]
                bm.faces.new((v1, v2, v3, v4))
                
        bm.to_mesh(mesh)
        bm.free()
        
        obj.location = (0, y_pos, z_pos)
        obj.rotation_euler = (-0.06 * seg_i, 0, 0)
        
        subsurf = obj.modifiers.new(name="Subsurf", type='SUBSURF')
        subsurf.levels = 1
        subsurf.render_levels = 2
        
        abdomen_segments.append(obj)
        
    return abdomen_segments

def create_telson_plate(length, base_width, tip_width, thickness):
    """Construct flat, broad central telson plate for the tail fan."""
    mesh = bpy.data.meshes.new("TelsonMesh")
    obj = bpy.data.objects.new("Telson", mesh)
    bpy.context.collection.objects.link(obj)
    
    bm = bmesh.new()
    subdiv_x = 8
    subdiv_y = 12
    
    verts_grid = []
    for j in range(subdiv_y + 1):
        fy = j / subdiv_y
        y = -fy * length
        
        if fy < 0.75:
            cur_w = base_width + (tip_width - base_width) * (fy / 0.75)
        else:
            tf = (fy - 0.75) / 0.25
            cur_w = tip_width * math.cos(tf * math.pi * 0.5)
            
        v_row = []
        for i in range(subdiv_x + 1):
            fx = (i / subdiv_x) - 0.5
            x = fx * cur_w
            z = thickness * (1.0 - (2.0 * fx)**2)
            v = bm.verts.new((x, y, z))
            v_row.append(v)
        verts_grid.append(v_row)
        
    for j in range(subdiv_y):
        for i in range(subdiv_x):
            v1 = verts_grid[j][i]
            v2 = verts_grid[j][i+1]
            v3 = verts_grid[j+1][i+1]
            v4 = verts_grid[j+1][i]
            bm.faces.new((v1, v2, v3, v4))
            
    bm.to_mesh(mesh)
    bm.free()
    return obj

def create_uropod_blade(name, length, width, thickness):
    """Construct a flared, flattened uropod fan blade."""
    mesh = bpy.data.meshes.new(name + "_Mesh")
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    
    bm = bmesh.new()
    subdiv_x = 6
    subdiv_y = 10
    
    verts_grid = []
    for j in range(subdiv_y + 1):
        fy = j / subdiv_y
        y = -fy * length
        
        w_factor = math.sin(math.pi * (fy ** 0.65))
        cur_w = width * w_factor
        
        v_row = []
        for i in range(subdiv_x + 1):
            fx = (i / subdiv_x) - 0.5
            x = fx * cur_w
            z = thickness * (1.0 - (2.0 * fx)**2) * (1.0 - 0.4 * fy)
            v = bm.verts.new((x, y, z))
            v_row.append(v)
        verts_grid.append(v_row)
        
    for j in range(subdiv_y):
        for i in range(subdiv_x):
            v1 = verts_grid[j][i]
            v2 = verts_grid[j][i+1]
            v3 = verts_grid[j+1][i+1]
            v4 = verts_grid[j+1][i]
            bm.faces.new((v1, v2, v3, v4))
            
    bm.to_mesh(mesh)
    bm.free()
    return obj

def build_tail_fan():
    """Build a complete, flared semi-circular tail fan (telson + uropods)."""
    tail_objs = []
    base_pos = Vector((0, -0.410, -0.055))
    
    # 1. Central Telson
    telson = create_telson_plate(length=0.13, base_width=0.045, tip_width=0.10, thickness=0.005)
    telson.location = base_pos
    telson.rotation_euler = (math.radians(-6), 0, 0)
    tail_objs.append(telson)
    
    # 2. Lateral Uropod Blades (Inner and Outer pairs)
    uropod_configs = [
        (-1, "Inner", -math.radians(22), 0.12, 0.055),
        (-1, "Outer", -math.radians(45), 0.13, 0.062),
        ( 1, "Inner",  math.radians(22), 0.12, 0.055),
        ( 1, "Outer",  math.radians(45), 0.13, 0.062),
    ]
    
    for side, type_label, rot_z, length, width in uropod_configs:
        uropod = create_uropod_blade(f"Uropod_{type_label}_{side}", length, width, thickness=0.004)
        offset_x = side * (0.015 if type_label == "Inner" else 0.028)
        uropod.location = base_pos + Vector((offset_x, 0.005, -0.002 if type_label == "Inner" else -0.004))
        uropod.rotation_euler = (math.radians(-5), 0, rot_z)
        tail_objs.append(uropod)
        
    return tail_objs

def build_antennae():
    """Build two extremely long, stout, upward-and-backward curving primary antennae."""
    antenna_objs = []
    
    for side in [-1, 1]:
        # Jointed peduncle bases attached seamlessly into front carapace
        p0 = Vector((side * 0.040, 0.125, 0.025))
        p1 = Vector((side * 0.058, 0.155, 0.038))
        p2 = Vector((side * 0.068, 0.185, 0.052))
        p3 = Vector((side * 0.075, 0.210, 0.068))
        
        j1 = create_cylinder_between_points(f"AntennaPeduncle1_{side}", p0, p1, 0.018, 0.015, segments=8)
        j2 = create_cylinder_between_points(f"AntennaPeduncle2_{side}", p1, p2, 0.015, 0.013, segments=8)
        j3 = create_cylinder_between_points(f"AntennaPeduncle3_{side}", p2, p3, 0.013, 0.011, segments=8)
        
        for j_obj in [j1, j2, j3]:
            if j_obj:
                antenna_objs.append(j_obj)

        # Long Flagellum (sweeping whip curve)
        curve_data = bpy.data.curves.new(name=f"AntennaCurve_{side}", type='CURVE')
        curve_data.dimensions = '3D'
        curve_data.fill_mode = 'FULL'
        curve_data.bevel_depth = 0.011
        curve_data.bevel_resolution = 6

        spline = curve_data.splines.new('BEZIER')
        
        control_points = [
            (Vector((side * 0.075, 0.21, 0.068)),  Vector((side * 0.070, 0.19, 0.05)),   Vector((side * 0.09, 0.25, 0.11))),
            (Vector((side * 0.12,  0.30, 0.18)),   Vector((side * 0.10,  0.27, 0.13)),   Vector((side * 0.15, 0.33, 0.26))),
            (Vector((side * 0.18,  0.26, 0.45)),   Vector((side * 0.16,  0.31, 0.36)),   Vector((side * 0.20, 0.18, 0.58))),
            (Vector((side * 0.22, -0.05, 0.72)),   Vector((side * 0.21,  0.08, 0.68)),   Vector((side * 0.23,-0.22, 0.76))),
            (Vector((side * 0.25, -0.45, 0.82)),   Vector((side * 0.24, -0.32, 0.81)),   Vector((side * 0.26,-0.60, 0.81))),
            (Vector((side * 0.26, -0.80, 0.72)),   Vector((side * 0.26, -0.70, 0.77)),   Vector((side * 0.26,-0.90, 0.67)))
        ]
        
        spline.bezier_points.add(len(control_points) - 1)
        for i, (pt, lh, rh) in enumerate(control_points):
            bp = spline.bezier_points[i]
            bp.co = pt
            bp.handle_left = lh
            bp.handle_right = rh
            bp.radius = 1.0 - (i / len(control_points)) ** 0.7 * 0.88

        curve_obj = bpy.data.objects.new(f"AntennaFlagellum_{side}", curve_data)
        bpy.context.collection.objects.link(curve_obj)

        bpy.context.view_layer.objects.active = curve_obj
        curve_obj.select_set(True)
        bpy.ops.object.convert(target='MESH')
        curve_obj.select_set(False)
        
        antenna_objs.append(curve_obj)

    return antenna_objs

def build_antennules():
    """Build smaller inner feelers (antennules)."""
    objs = []
    for side in [-1, 1]:
        curve_data = bpy.data.curves.new(name=f"Antennule_{side}", type='CURVE')
        curve_data.dimensions = '3D'
        curve_data.fill_mode = 'FULL'
        curve_data.bevel_depth = 0.003
        curve_data.bevel_resolution = 4

        spline = curve_data.splines.new('BEZIER')
        pts = [
            (Vector((side * 0.015, 0.13, 0.02)),  Vector((side * 0.015, 0.12, 0.01)),  Vector((side * 0.018, 0.16, 0.03))),
            (Vector((side * 0.025, 0.22, 0.05)),  Vector((side * 0.020, 0.18, 0.04)),  Vector((side * 0.030, 0.28, 0.06))),
            (Vector((side * 0.038, 0.32, 0.06)),  Vector((side * 0.032, 0.29, 0.06)),  Vector((side * 0.042, 0.35, 0.06)))
        ]
        spline.bezier_points.add(len(pts) - 1)
        for i, (pt, lh, rh) in enumerate(pts):
            bp = spline.bezier_points[i]
            bp.co = pt
            bp.handle_left = lh
            bp.handle_right = rh
            bp.radius = 1.0 - i * 0.35

        aobj = bpy.data.objects.new(f"Antennule_{side}", curve_data)
        bpy.context.collection.objects.link(aobj)
        
        bpy.context.view_layer.objects.active = aobj
        aobj.select_set(True)
        bpy.ops.object.convert(target='MESH')
        aobj.select_set(False)
        
        objs.append(aobj)
    return objs

def build_eyes():
    """Build stalked eye assemblies beneath the rostral horns."""
    eye_objs = []
    for side in [-1, 1]:
        p_base = Vector((side * 0.028, 0.115, 0.030))
        p_bulb = Vector((side * 0.050, 0.145, 0.042))
        
        stalk = create_cylinder_between_points(f"EyeStalk_{side}", p_base, p_bulb, 0.0055, 0.0065, segments=8)
        if stalk:
            eye_objs.append(stalk)
            
        mesh = bpy.data.meshes.new(f"EyeBulb_{side}_mesh")
        bulb = bpy.data.objects.new(f"EyeBulb_{side}", mesh)
        bpy.context.collection.objects.link(bulb)
        
        bm = bmesh.new()
        bmesh.ops.create_icosphere(bm, subdivisions=3, radius=0.009)
        bm.to_mesh(mesh)
        bm.free()
        
        bulb.location = p_bulb
        eye_objs.append(bulb)
        
    return eye_objs

def build_walking_legs():
    """Build 5 pairs of jointed, clawless walking legs properly attached into the sternum/carapace base."""
    legs = []
    num_pairs = 5
    
    for i in range(num_pairs):
        y_base = 0.075 - i * 0.036
        leg_scale = 1.0 - i * 0.04
        
        for side in [-1, 1]:
            # Leg nodes originating cleanly inside the ventral thoracic sternum
            p0 = Vector((side * 0.042, y_base, -0.018))
            p1 = Vector((side * 0.120 * leg_scale, y_base + 0.010, -0.022 * leg_scale))
            p2 = Vector((side * 0.180 * leg_scale, y_base - 0.010, -0.075 * leg_scale))
            p3 = Vector((side * 0.210 * leg_scale, y_base - 0.025, -0.140 * leg_scale))
            p4 = Vector((side * 0.220 * leg_scale, y_base - 0.035, -0.180 * leg_scale))
            
            nodes = [
                (p0, p1, 0.0090, 0.0075),
                (p1, p2, 0.0075, 0.0060),
                (p2, p3, 0.0060, 0.0042),
                (p3, p4, 0.0042, 0.0010)
            ]
            
            for seg_i, (p_start, p_end, r_start, r_end) in enumerate(nodes):
                seg_obj = create_cylinder_between_points(
                    f"Leg_{i}_{side}_seg{seg_i}",
                    p_start, p_end,
                    r_start * leg_scale, r_end * leg_scale,
                    segments=8
                )
                if seg_obj:
                    legs.append(seg_obj)
                
    return legs

def create_spiny_lobster():
    """Construct and assemble the complete spiny lobster 3D model."""
    clear_scene()
    
    all_objects = []
    
    carapace = build_carapace()
    all_objects.append(carapace)
    
    abdomen = build_abdomen()
    all_objects.extend(abdomen)
    
    tail = build_tail_fan()
    all_objects.extend(tail)
    
    antennae = build_antennae()
    all_objects.extend(antennae)
    
    antennules = build_antennules()
    all_objects.extend(antennules)
    
    eyes = build_eyes()
    all_objects.extend(eyes)
    
    legs = build_walking_legs()
    all_objects.extend(legs)
    
    # Root empty container centered at origin
    root = bpy.data.objects.new("SpinyLobster", None)
    bpy.context.collection.objects.link(root)
    root.location = (0, 0, 0)
    
    for obj in all_objects:
        if obj and obj.parent is None:
            obj.parent = root
            
    # Enable smooth shading across all mesh geometry
    for obj in bpy.data.objects:
        if obj.type == 'MESH':
            for poly in obj.data.polygons:
                poly.use_smooth = True

    bpy.ops.object.select_all(action='DESELECT')
    root.select_set(True)
    bpy.context.view_layer.objects.active = root

if __name__ == "__main__":
    create_spiny_lobster()
