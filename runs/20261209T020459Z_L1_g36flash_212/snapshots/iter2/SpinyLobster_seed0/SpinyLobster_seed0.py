import bpy
import bmesh
import math
from mathutils import Vector, Euler, Matrix

def clear_scene():
    """Clear all existing mesh, light, and camera objects from the scene."""
    bpy.ops.object.select_all(action='SELECT')
    bpy.ops.object.delete(confirm=False)

def create_shell_material():
    """Create a warm orange-red crustacean shell material."""
    mat = bpy.data.materials.new(name="SpinyLobsterShell")
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    bsdf = nodes.get("Principled BSDF")
    
    if bsdf:
        bsdf.inputs['Base Color'].default_value = (0.85, 0.22, 0.05, 1.0)
        
        if 'Roughness' in bsdf.inputs:
            bsdf.inputs['Roughness'].default_value = 0.28
        if 'Specular IOR Level' in bsdf.inputs:
            bsdf.inputs['Specular IOR Level'].default_value = 0.7
        elif 'Specular' in bsdf.inputs:
            bsdf.inputs['Specular'].default_value = 0.7
            
        if 'Subsurface Weight' in bsdf.inputs:
            bsdf.inputs['Subsurface Weight'].default_value = 0.12
            if 'Subsurface Color' in bsdf.inputs:
                bsdf.inputs['Subsurface Color'].default_value = (0.95, 0.40, 0.08, 1.0)
        elif 'Subsurface' in bsdf.inputs:
            bsdf.inputs['Subsurface'].default_value = 0.12

    return mat

def create_cream_material():
    """Create a lighter yellowish-cream material for joints and underside."""
    mat = bpy.data.materials.new(name="LobsterCream")
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    bsdf = nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs['Base Color'].default_value = (0.92, 0.72, 0.42, 1.0)
        if 'Roughness' in bsdf.inputs:
            bsdf.inputs['Roughness'].default_value = 0.35
    return mat

def create_eye_material():
    """Create glossy dark eye material."""
    mat = bpy.data.materials.new(name="LobsterEye")
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    bsdf = nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs['Base Color'].default_value = (0.01, 0.01, 0.02, 1.0)
        if 'Roughness' in bsdf.inputs:
            bsdf.inputs['Roughness'].default_value = 0.05
    return mat

def apply_material(obj, mat):
    if obj.data.materials:
        obj.data.materials[0] = mat
    else:
        obj.data.materials.append(mat)

def create_bone_segment(bm, p1, p2, r1, r2, subdiv=8):
    """Create a tapered continuous cylinder segment between p1 and p2."""
    vec = p2 - p1
    length = vec.length
    if length < 1e-6:
        return
    
    axis = vec.normalized()
    if abs(axis.z) < 0.9:
        ref = Vector((0, 0, 1))
    else:
        ref = Vector((1, 0, 0))
    u = axis.cross(ref).normalized()
    v = axis.cross(u).normalized()
    
    verts_p1 = []
    verts_p2 = []
    
    for i in range(subdiv):
        angle = 2.0 * math.pi * i / subdiv
        cos_a = math.cos(angle)
        sin_a = math.sin(angle)
        
        offset_1 = (u * cos_a + v * sin_a) * r1
        offset_2 = (u * cos_a + v * sin_a) * r2
        
        verts_p1.append(bm.verts.new(p1 + offset_1))
        verts_p2.append(bm.verts.new(p2 + offset_2))
        
    for i in range(subdiv):
        ni = (i + 1) % subdiv
        bm.faces.new((verts_p1[i], verts_p1[ni], verts_p2[ni], verts_p2[i]))

def get_carapace_surface(y_frac, angle_rad):
    """Calculate point on carapace surface mathematically."""
    carapace_len = 0.16
    y = (0.5 - y_frac) * carapace_len
    rad_x = 0.055 * math.sin(math.pi * (y_frac * 0.85 + 0.15))
    rad_z = 0.045 * math.sin(math.pi * (y_frac * 0.85 + 0.15))
    z_offset = 0.01 * (1.0 - y_frac)
    
    x = rad_x * math.cos(angle_rad)
    z = rad_z * math.sin(angle_rad) + z_offset
    if z < z_offset:
        z = z_offset + (z - z_offset) * 0.7
    return Vector((x, y, z))

def build_carapace(shell_mat):
    """Build the short, compact, spiny cephalothorax with embedded spines."""
    mesh = bpy.data.meshes.new("CarapaceMesh")
    obj = bpy.data.objects.new("Carapace", mesh)
    bpy.context.collection.objects.link(obj)
    
    bm = bmesh.new()
    
    subdiv = 16
    length_segments = 12
    
    verts_grid = []
    for j in range(length_segments + 1):
        v_row = []
        v_factor = j / length_segments
        for i in range(subdiv):
            angle = i * (2.0 * math.pi / subdiv)
            pt = get_carapace_surface(v_factor, angle)
            v = bm.verts.new(pt)
            v_row.append(v)
        verts_grid.append(v_row)
        
    for j in range(length_segments):
        for i in range(subdiv):
            ni = (i + 1) % subdiv
            v1 = verts_grid[j][i]
            v2 = verts_grid[j][ni]
            v3 = verts_grid[j+1][ni]
            v4 = verts_grid[j+1][i]
            bm.faces.new((v1, v2, v3, v4))
            
    # Add embedded surface spines directly into the carapace mesh
    spine_specs = [
        # Front rostral horns
        (0.08, 55, 0.018, 0.005),  (0.08, 125, 0.018, 0.005),
        (0.12, 65, 0.014, 0.004),  (0.12, 115, 0.014, 0.004),
        # Dorsal rows
        (0.25, 75, 0.012, 0.0035), (0.25, 105, 0.012, 0.0035),
        (0.40, 70, 0.012, 0.0035), (0.40, 110, 0.012, 0.0035),
        (0.55, 75, 0.011, 0.003),  (0.55, 105, 0.011, 0.003),
        (0.70, 70, 0.010, 0.003),  (0.70, 110, 0.010, 0.003),
        (0.85, 75, 0.009, 0.0025), (0.85, 105, 0.009, 0.0025),
        # Lateral rows
        (0.30, 30, 0.010, 0.003),  (0.30, 150, 0.010, 0.003),
        (0.50, 25, 0.010, 0.003),  (0.50, 155, 0.010, 0.003),
        (0.70, 25, 0.009, 0.0025), (0.70, 155, 0.009, 0.0025),
    ]

    for y_frac, angle_deg, spine_length, spine_radius in spine_specs:
        surf_pt = get_carapace_surface(y_frac, math.radians(angle_deg))
        center_pt = Vector((0, surf_pt.y, 0.01))
        normal = (surf_pt - center_pt).normalized()
        dir_vec = (normal * 0.7 + Vector((0, 0.3, 0.1))).normalized()

        p1 = surf_pt - dir_vec * 0.003  # embedded into carapace
        p2 = surf_pt + dir_vec * spine_length
        create_bone_segment(bm, p1, p2, spine_radius, 0.0005)

    bm.to_mesh(mesh)
    bm.free()
    
    apply_material(obj, shell_mat)
    
    subsurf = obj.modifiers.new(name="Subsurf", type='SUBSURF')
    subsurf.levels = 2
    subsurf.render_levels = 2
    
    return obj

def build_sternum(shell_mat):
    """Build sternum plate under cephalothorax to anchor leg attachments."""
    mesh = bpy.data.meshes.new("SternumMesh")
    obj = bpy.data.objects.new("Sternum", mesh)
    bpy.context.collection.objects.link(obj)
    
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    bm.to_mesh(mesh)
    bm.free()
    
    obj.scale = (0.05, 0.13, 0.02)
    obj.location = (0, 0.01, -0.018)
    apply_material(obj, shell_mat)
    return obj

def build_abdomen(shell_mat):
    """Build the segmented abdomen with overlapping smooth carapace segments."""
    abdomen_group = []
    num_segments = 6
    start_y = -0.08
    segment_len = 0.035
    
    for seg_i in range(num_segments):
        t = seg_i / (num_segments - 1)
        
        width = 0.052 * (1.0 - t * 0.4)
        height = 0.038 * (1.0 - t * 0.4)
        y_pos = start_y - seg_i * (segment_len * 0.78)
        z_pos = -0.005 - (seg_i ** 1.3) * 0.003
        
        mesh = bpy.data.meshes.new(f"AbdomenSegMesh_{seg_i}")
        obj = bpy.data.objects.new(f"AbdomenSeg_{seg_i}", mesh)
        bpy.context.collection.objects.link(obj)
        
        bm = bmesh.new()
        subdiv = 14
        length_sub = 4
        
        verts_grid = []
        for j in range(length_sub + 1):
            v_row = []
            fy = j / length_sub
            curr_y = (0.5 - fy) * segment_len
            
            for i in range(subdiv):
                angle = i * (2.0 * math.pi / subdiv)
                x = width * math.cos(angle)
                z = height * math.sin(angle)
                
                if math.cos(angle) > 0.4:
                    z -= 0.012 * math.sin(math.pi * ((math.cos(angle) - 0.4) / 0.6))
                    x += 0.005
                elif math.cos(angle) < -0.4:
                    z -= 0.012 * math.sin(math.pi * ((-math.cos(angle) - 0.4) / 0.6))
                    x -= 0.005
                    
                z += 0.005
                v = bm.verts.new((x, curr_y, z))
                v_row.append(v)
            verts_grid.append(v_row)
            
        for j in range(length_sub):
            for i in range(subdiv):
                ni = (i + 1) % subdiv
                v1 = verts_grid[j][i]
                v2 = verts_grid[j][ni]
                v3 = verts_grid[j+1][ni]
                v4 = verts_grid[j+1][i]
                bm.faces.new((v1, v2, v3, v4))
                
        bm.to_mesh(mesh)
        bm.free()
        
        obj.location = (0, y_pos, z_pos)
        obj.rotation_euler = (-0.08 * seg_i, 0, 0)
        apply_material(obj, shell_mat)
        
        subsurf = obj.modifiers.new(name="Subsurf", type='SUBSURF')
        subsurf.levels = 2
        subsurf.render_levels = 2
        
        abdomen_group.append(obj)
        
    return abdomen_group

def build_tail_fan(shell_mat, cream_mat):
    """Build fan-shaped tail (telson in middle, paired uropods on sides)."""
    tail_objs = []
    base_y = -0.235
    base_z = -0.035
    
    # Telson
    telson_mesh = bpy.data.meshes.new("TelsonMesh")
    telson_obj = bpy.data.objects.new("Telson", telson_mesh)
    bpy.context.collection.objects.link(telson_obj)
    
    bm = bmesh.new()
    bmesh.ops.create_cone(
        bm,
        cap_ends=True,
        segments=12,
        radius1=0.022,
        radius2=0.005,
        depth=0.055
    )
    bm.to_mesh(telson_mesh)
    bm.free()
    
    telson_obj.scale = (1.0, 0.15, 1.0)
    telson_obj.rotation_euler = (math.radians(85), 0, 0)
    telson_obj.location = (0, base_y - 0.025, base_z)
    apply_material(telson_obj, shell_mat)
    tail_objs.append(telson_obj)
    
    # Uropods
    for side in [-1, 1]:
        for inner_outer, angle_offset, scale_f in [(1, 0.28, 1.0), (2, 0.55, 0.9)]:
            uropod_mesh = bpy.data.meshes.new(f"Uropod_{side}_{inner_outer}")
            uropod_obj = bpy.data.objects.new(f"Uropod_{side}_{inner_outer}", uropod_mesh)
            bpy.context.collection.objects.link(uropod_obj)
            
            bm = bmesh.new()
            bmesh.ops.create_cone(
                bm,
                cap_ends=True,
                segments=12,
                radius1=0.018 * scale_f,
                radius2=0.003,
                depth=0.05 * scale_f
            )
            bm.to_mesh(uropod_mesh)
            bm.free()
            
            uropod_obj.scale = (0.8, 0.1, 1.0)
            uropod_obj.rotation_euler = (
                math.radians(82),
                0,
                side * angle_offset
            )
            uropod_obj.location = (side * 0.012, base_y - 0.02, base_z - 0.002)
            apply_material(uropod_obj, cream_mat if inner_outer == 2 else shell_mat)
            tail_objs.append(uropod_obj)
            
    return tail_objs

def build_long_antenna(side, shell_mat, cream_mat):
    """Build one extremely long, stout, upward-curving antenna with spiny peduncle."""
    objs = []
    
    # Antenna base / peduncle
    peduncle_mesh = bpy.data.meshes.new(f"AntennaPeduncle_{side}")
    peduncle_obj = bpy.data.objects.new(f"AntennaPeduncle_{side}", peduncle_mesh)
    bpy.context.collection.objects.link(peduncle_obj)
    
    bm = bmesh.new()
    p_start = Vector((side * 0.022, 0.070, 0.012))
    p_mid1  = Vector((side * 0.030, 0.082, 0.020))
    p_mid2  = Vector((side * 0.036, 0.098, 0.032))
    p_end   = Vector((side * 0.040, 0.115, 0.045))
    
    create_bone_segment(bm, p_start, p_mid1, 0.011, 0.009)
    bmesh.ops.create_icosphere(bm, subdivisions=2, radius=0.010, matrix=Matrix.Translation(p_mid1))
    create_bone_segment(bm, p_mid1, p_mid2, 0.009, 0.0075)
    bmesh.ops.create_icosphere(bm, subdivisions=2, radius=0.008, matrix=Matrix.Translation(p_mid2))
    create_bone_segment(bm, p_mid2, p_end, 0.0075, 0.006)
    
    # Spines along peduncle
    for pt in [p_mid1, p_mid2]:
        sp_dir = Vector((side * 0.5, 0.4, 0.8)).normalized()
        create_bone_segment(bm, pt, pt + sp_dir * 0.008, 0.0025, 0.0005)
        
    bm.to_mesh(peduncle_mesh)
    bm.free()
    apply_material(peduncle_obj, shell_mat)
    objs.append(peduncle_obj)

    # Long flagellum curve
    curve_data = bpy.data.curves.new(name=f"AntennaCurve_{side}", type='CURVE')
    curve_data.dimensions = '3D'
    curve_data.fill_mode = 'FULL'
    curve_data.bevel_depth = 0.0065
    curve_data.bevel_resolution = 5

    spline = curve_data.splines.new('BEZIER')
    
    points = [
        ((side * 0.040, 0.115, 0.045), (side * 0.036, 0.098, 0.032), (side * 0.046, 0.140, 0.065)),
        ((side * 0.065, 0.180, 0.100), (side * 0.052, 0.155, 0.075), (side * 0.082, 0.205, 0.135)),
        ((side * 0.110, 0.190, 0.240), (side * 0.092, 0.200, 0.185), (side * 0.130, 0.170, 0.320)),
        ((side * 0.145, 0.030, 0.420), (side * 0.142, 0.100, 0.360), (side * 0.145, -0.06, 0.480)),
        ((side * 0.155, -0.220, 0.540), (side * 0.152, -0.140, 0.520), (side * 0.155, -0.32, 0.550))
    ]
    
    spline.bezier_points.add(len(points) - 1)
    for i, (pt, lh, rh) in enumerate(points):
        bp = spline.bezier_points[i]
        bp.co = pt
        bp.handle_left = lh
        bp.handle_right = rh
        bp.radius = 1.0 - (i / len(points)) * 0.78

    curve_obj = bpy.data.objects.new(f"AntennaFlagellum_{side}", curve_data)
    bpy.context.collection.objects.link(curve_obj)
    apply_material(curve_obj, shell_mat)

    bpy.context.view_layer.objects.active = curve_obj
    curve_obj.select_set(True)
    bpy.ops.object.convert(target='MESH')
    curve_obj.select_set(False)

    objs.append(curve_obj)
    return objs

def build_antennules(shell_mat):
    """Build smaller inner antennules attached to front of head."""
    objs = []
    for side in [-1, 1]:
        curve_data = bpy.data.curves.new(name=f"Antennule_{side}", type='CURVE')
        curve_data.dimensions = '3D'
        curve_data.fill_mode = 'FULL'
        curve_data.bevel_depth = 0.0022
        curve_data.bevel_resolution = 3

        spline = curve_data.splines.new('BEZIER')
        pts = [
            (side * 0.008, 0.075, 0.010),
            (side * 0.014, 0.120, 0.012),
            (side * 0.020, 0.165, 0.005)
        ]
        spline.bezier_points.add(len(pts) - 1)
        for i, pt in enumerate(pts):
            bp = spline.bezier_points[i]
            bp.co = pt
            bp.handle_left = (pt[0] - side*0.002, pt[1] - 0.01, pt[2])
            bp.handle_right = (pt[0] + side*0.002, pt[1] + 0.01, pt[2])
            bp.radius = 1.0 - i * 0.35

        aobj = bpy.data.objects.new(f"Antennule_{side}", curve_data)
        bpy.context.collection.objects.link(aobj)
        apply_material(aobj, shell_mat)
        
        bpy.context.view_layer.objects.active = aobj
        aobj.select_set(True)
        bpy.ops.object.convert(target='MESH')
        aobj.select_set(False)
        
        objs.append(aobj)
    return objs

def build_eyes(eye_mat, shell_mat):
    """Build stalked dark eyes attached firmly to cephalothorax."""
    eye_objs = []
    for side in [-1, 1]:
        mesh = bpy.data.meshes.new(f"EyeStalk_{side}")
        obj = bpy.data.objects.new(f"EyeStalk_{side}", mesh)
        bpy.context.collection.objects.link(obj)
        
        bm = bmesh.new()
        p_base = Vector((side * 0.018, 0.068, 0.015))
        p_top  = Vector((side * 0.026, 0.076, 0.024))
        create_bone_segment(bm, p_base, p_top, 0.0035, 0.0030)
        bm.to_mesh(mesh)
        bm.free()
        apply_material(obj, shell_mat)
        eye_objs.append(obj)
        
        bpy.ops.mesh.primitive_uv_sphere_add(
            radius=0.0055,
            location=p_top + Vector((side * 0.002, 0.002, 0.002))
        )
        bulb = bpy.context.active_object
        apply_material(bulb, eye_mat)
        eye_objs.append(bulb)
        
    return eye_objs

def build_walking_legs(shell_mat, cream_mat):
    """Build 5 pairs of jointed walking legs embedded seamlessly into thorax underside."""
    legs = []
    num_pairs = 5
    
    for i in range(num_pairs):
        y_base = 0.04 - i * 0.022
        leg_scale = 1.0 - i * 0.04
        
        for side in [-1, 1]:
            mesh = bpy.data.meshes.new(f"Leg_{i}_{side}")
            obj = bpy.data.objects.new(f"Leg_{i}_{side}", mesh)
            bpy.context.collection.objects.link(obj)
            
            bm = bmesh.new()
            
            # Nodes for leg joints: p0 is deeply embedded in the sternum/cephalothorax
            p0 = Vector((side * 0.015, y_base, -0.018))
            p1 = Vector((side * 0.045, y_base - 0.002, -0.024))
            p2 = Vector((side * 0.080 * leg_scale, y_base + 0.008, -0.045))
            p3 = Vector((side * 0.100 * leg_scale, y_base - 0.012, -0.075))
            p4 = Vector((side * 0.088 * leg_scale, y_base - 0.022, -0.105 * leg_scale))
            
            nodes = [p0, p1, p2, p3, p4]
            radii = [
                0.007 * leg_scale,
                0.006 * leg_scale,
                0.0045 * leg_scale,
                0.003 * leg_scale,
                0.0008 * leg_scale
            ]
            
            # Create continuous tube segments and articulating joint spheres
            for j in range(len(nodes) - 1):
                create_bone_segment(bm, nodes[j], nodes[j+1], radii[j], radii[j+1])
                bmesh.ops.create_icosphere(
                    bm,
                    subdivisions=2,
                    radius=radii[j] * 1.1,
                    matrix=Matrix.Translation(nodes[j])
                )
                
            bm.to_mesh(mesh)
            bm.free()
            
            apply_material(obj, shell_mat)
            
            subsurf = obj.modifiers.new(name="Subsurf", type='SUBSURF')
            subsurf.levels = 1
            subsurf.render_levels = 1
            
            legs.append(obj)
                
    return legs

def create_spiny_lobster():
    """Construct and assemble the complete spiny lobster model."""
    clear_scene()
    
    shell_mat = create_shell_material()
    cream_mat = create_cream_material()
    eye_mat = create_eye_material()
    
    all_objects = []
    
    carapace = build_carapace(shell_mat)
    all_objects.append(carapace)
    
    sternum = build_sternum(shell_mat)
    all_objects.append(sternum)
    
    abdomen = build_abdomen(shell_mat)
    all_objects.extend(abdomen)
    
    tail = build_tail_fan(shell_mat, cream_mat)
    all_objects.extend(tail)
    
    for side in [-1, 1]:
        ant_objs = build_long_antenna(side, shell_mat, cream_mat)
        all_objects.extend(ant_objs)
        
    antennules = build_antennules(shell_mat)
    all_objects.extend(antennules)
    
    eyes = build_eyes(eye_mat, shell_mat)
    all_objects.extend(eyes)
    
    legs = build_walking_legs(shell_mat, cream_mat)
    all_objects.extend(legs)
    
    root = bpy.data.objects.new("SpinyLobster", None)
    bpy.context.collection.objects.link(root)
    root.location = (0, 0, 0.05)
    
    for obj in all_objects:
        if obj.parent is None:
            obj.parent = root
            
    for obj in bpy.data.objects:
        if obj.type == 'MESH':
            for poly in obj.data.polygons:
                poly.use_smooth = True

    bpy.ops.object.select_all(action='DESELECT')
    root.select_set(True)
    bpy.context.view_layer.objects.active = root

if __name__ == "__main__":
    create_spiny_lobster()
