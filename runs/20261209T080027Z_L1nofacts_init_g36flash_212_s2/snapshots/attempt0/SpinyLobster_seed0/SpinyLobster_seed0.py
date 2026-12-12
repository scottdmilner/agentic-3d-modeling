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
        # Warm orange-red color
        bsdf.inputs['Base Color'].default_value = (0.85, 0.22, 0.06, 1.0)
        
        # Adjust roughness and specular for shiny shell finish
        if 'Roughness' in bsdf.inputs:
            bsdf.inputs['Roughness'].default_value = 0.25
        if 'Specular' in bsdf.inputs:
            bsdf.inputs['Specular'].default_value = 0.7
        elif 'Specular IOR Level' in bsdf.inputs:
            bsdf.inputs['Specular IOR Level'].default_value = 0.7
            
        # Add slight subsurface/coat if available for organic depth
        if 'Subsurface Weight' in bsdf.inputs:
            bsdf.inputs['Subsurface Weight'].default_value = 0.15
            if 'Subsurface Color' in bsdf.inputs:
                bsdf.inputs['Subsurface Color'].default_value = (0.95, 0.45, 0.1, 1.0)
        elif 'Subsurface' in bsdf.inputs:
            bsdf.inputs['Subsurface'].default_value = 0.15
            
        if 'Coat Weight' in bsdf.inputs:
            bsdf.inputs['Coat Weight'].default_value = 0.3

    return mat

def create_cream_material():
    """Create a lighter yellowish-cream material for joints, underside, and antenna tips."""
    mat = bpy.data.materials.new(name="LobsterCream")
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    bsdf = nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs['Base Color'].default_value = (0.92, 0.75, 0.45, 1.0)
        if 'Roughness' in bsdf.inputs:
            bsdf.inputs['Roughness'].default_value = 0.4
    return mat

def create_eye_material():
    """Create glossy dark eye material."""
    mat = bpy.data.materials.new(name="LobsterEye")
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    bsdf = nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs['Base Color'].default_value = (0.02, 0.02, 0.03, 1.0)
        if 'Roughness' in bsdf.inputs:
            bsdf.inputs['Roughness'].default_value = 0.05
    return mat

def apply_material(obj, mat):
    if obj.data.materials:
        obj.data.materials[0] = mat
    else:
        obj.data.materials.append(mat)

def build_carapace(shell_mat):
    """Build the short, compact, spiny cephalothorax."""
    mesh = bpy.data.meshes.new("CarapaceMesh")
    obj = bpy.data.objects.new("Carapace", mesh)
    bpy.context.collection.objects.link(obj)
    
    bm = bmesh.new()
    
    # Create base cylinder/ellipsoid for carapace
    subdiv = 16
    length_segments = 12
    carapace_len = 0.16
    
    verts_grid = []
    for j in range(length_segments + 1):
        v_row = []
        v_factor = j / length_segments
        y = (0.5 - v_factor) * carapace_len
        
        # Radius tapers: wider at back, narrower at head
        rad_x = 0.055 * math.sin(math.pi * (v_factor * 0.85 + 0.15))
        rad_z = 0.045 * math.sin(math.pi * (v_factor * 0.85 + 0.15))
        
        # Flatten bottom slightly
        z_offset = 0.01 * (1.0 - v_factor)
        
        for i in range(subdiv):
            angle = i * (2.0 * math.pi / subdiv)
            x = rad_x * math.cos(angle)
            z = rad_z * math.sin(angle) + z_offset
            
            # Pinch bottom
            if z < z_offset:
                z = z_offset + (z - z_offset) * 0.7
                
            v = bm.verts.new((x, y, z))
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
            
    bm.to_mesh(mesh)
    bm.free()
    
    # Add spines to the carapace surface
    bpy.context.view_layer.objects.active = obj
    
    # Spines generation
    spine_locations = [
        # Front rostral horns (prominent above eyes)
        (0.022, 0.07, 0.038), (-0.022, 0.07, 0.038),
        (0.015, 0.075, 0.035), (-0.015, 0.075, 0.035),
        # Dorsal rows
        (0.02, 0.04, 0.042), (-0.02, 0.04, 0.042),
        (0.03, 0.01, 0.045), (-0.03, 0.01, 0.045),
        (0.018, -0.02, 0.046), (-0.018, -0.02, 0.046),
        (0.032, -0.04, 0.044), (-0.032, -0.04, 0.044),
        (0.025, -0.06, 0.04), (-0.025, -0.06, 0.04),
        # Lateral rows
        (0.048, 0.03, 0.015), (-0.048, 0.03, 0.015),
        (0.052, 0.0, 0.015), (-0.052, 0.0, 0.015),
        (0.05, -0.03, 0.015), (-0.05, -0.03, 0.015),
    ]
    
    for loc in spine_locations:
        bpy.ops.mesh.primitive_cone_add(
            vertices=6,
            radius1=0.004,
            radius2=0.0,
            depth=0.012,
            location=loc
        )
        spine = bpy.context.active_object
        # Point forwards and slightly up
        rot_y = -0.4 if loc[0] >= 0 else 0.4
        spine.rotation_euler = (0.6, rot_y, 0.0)
        spine.parent = obj
        apply_material(spine, shell_mat)
        
    apply_material(obj, shell_mat)
    
    # Add subdivision surface for smooth organic shape
    subsurf = obj.modifiers.new(name="Subsurf", type='SUBSURF')
    subsurf.levels = 2
    subsurf.render_levels = 2
    
    return obj

def build_abdomen(shell_mat):
    """Build the segmented abdomen with overlapping smooth carapace segments and side pleura."""
    abdomen_group = []
    num_segments = 6
    start_y = -0.08
    segment_len = 0.035
    
    for seg_i in range(num_segments):
        t = seg_i / (num_segments - 1)
        
        # Size tapers towards the tail
        width = 0.052 * (1.0 - t * 0.4)
        height = 0.038 * (1.0 - t * 0.4)
        y_pos = start_y - seg_i * (segment_len * 0.78)
        z_pos = -0.005 - (seg_i ** 1.3) * 0.003
        
        mesh = bpy.data.meshes.new(f"AbdomenSegMesh_{seg_i}")
        obj = bpy.data.objects.new(f"AbdomenSeg_{seg_i}", mesh)
        bpy.context.collection.objects.link(obj)
        
        bm = bmesh.new()
        
        # Build arched segment ring
        subdiv = 14
        length_sub = 4
        
        verts_grid = []
        for j in range(length_sub + 1):
            v_row = []
            fy = j / length_sub
            curr_y = (0.5 - fy) * segment_len
            
            # Segment cross-section shape (arch with side flaps/pleura)
            for i in range(subdiv):
                angle = i * (2.0 * math.pi / subdiv)
                
                # Elliptical arch shape
                x = width * math.cos(angle)
                z = height * math.sin(angle)
                
                # Pleura (downward side flaps) extensions
                if math.cos(angle) > 0.4:  # Right side flap
                    z -= 0.012 * math.sin(math.pi * ((math.cos(angle) - 0.4) / 0.6))
                    x += 0.005
                elif math.cos(angle) < -0.4:  # Left side flap
                    z -= 0.012 * math.sin(math.pi * ((-math.cos(angle) - 0.4) / 0.6))
                    x -= 0.005
                    
                # Slightly curve the segment downward at edges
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
        
        # Slightly arch whole abdomen segment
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
    
    # 1. Telson (Central flap)
    telson_mesh = bpy.data.meshes.new("TelsonMesh")
    telson_obj = bpy.data.objects.new("Telson", telson_mesh)
    bpy.context.collection.objects.link(telson_obj)
    
    bm = bmesh.new()
    bmesh.ops.create_cone(
        bm,
        cap_ends=True,
        cap_triangles=False,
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
    
    # 2. Uropods (2 pairs of lateral fan blades)
    for side in [-1, 1]:
        for inner_outer, angle_offset, scale_f in [(1, 0.28, 1.0), (2, 0.55, 0.9)]:
            uropod_mesh = bpy.data.meshes.new(f"Uropod_{side}_{inner_outer}")
            uropod_obj = bpy.data.objects.new(f"Uropod_{side}_{inner_outer}", uropod_mesh)
            bpy.context.collection.objects.link(uropod_obj)
            
            bm = bmesh.new()
            # Oval flattened fan blade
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
    """Build one extremely long, stout, upward-curving antenna."""
    # 1. Peduncle (Stout spiny base)
    peduncle_mesh = bpy.data.meshes.new(f"AntennaPeduncle_{side}")
    peduncle_obj = bpy.data.objects.new(f"AntennaPeduncle_{side}", peduncle_mesh)
    bpy.context.collection.objects.link(peduncle_obj)
    
    bm = bmesh.new()
    bmesh.ops.create_cone(
        bm,
        cap_ends=True,
        segments=10,
        radius1=0.012,
        radius2=0.008,
        depth=0.045
    )
    bm.to_mesh(peduncle_mesh)
    bm.free()
    
    peduncle_obj.location = (side * 0.028, 0.075, 0.015)
    peduncle_obj.rotation_euler = (math.radians(-30), side * math.radians(-25), side * math.radians(-15))
    apply_material(peduncle_obj, shell_mat)
    
    # Add small spines to peduncle
    for i in range(3):
        bpy.ops.mesh.primitive_cone_add(
            vertices=6,
            radius1=0.0025,
            radius2=0.0,
            depth=0.008,
            location=(side * (0.026 + i*0.003), 0.065 + i*0.012, 0.015 + i*0.005)
        )
        aspine = bpy.context.active_object
        aspine.rotation_euler = (math.radians(-40), 0, side * math.radians(-30))
        aspine.parent = peduncle_obj
        apply_material(aspine, shell_mat)

    # 2. Main Long Flagellum (Curve transformed into tapered tube)
    curve_data = bpy.data.curves.new(name=f"AntennaCurve_{side}", type='CURVE')
    curve_data.dimensions = '3D'
    curve_data.fill_mode = 'FULL'
    curve_data.bevel_depth = 0.007
    curve_data.bevel_resolution = 4

    spline = curve_data.splines.new('BEZIER')
    
    # Points sweeping forward, then curving stoutly upward and back over body
    points = [
        # (Location, Left Handle, Right Handle)
        ((side * 0.035, 0.09, 0.025),  (side * 0.03, 0.08, 0.02),    (side * 0.045, 0.13, 0.04)),
        ((side * 0.065, 0.17, 0.08),   (side * 0.05, 0.14, 0.05),    (side * 0.085, 0.19, 0.14)),
        ((side * 0.11,  0.18, 0.22),   (side * 0.09, 0.19, 0.17),    (side * 0.13,  0.15, 0.30)),
        ((side * 0.14,  0.02, 0.40),   (side * 0.14, 0.08, 0.34),    (side * 0.14, -0.06, 0.46)),
        ((side * 0.15, -0.22, 0.52),   (side * 0.15, -0.14, 0.50),   (side * 0.15, -0.32, 0.53))
    ]
    
    spline.bezier_points.add(len(points) - 1)
    for i, (pt, lh, rh) in enumerate(points):
        bp = spline.bezier_points[i]
        bp.co = pt
        bp.handle_left = lh
        bp.handle_right = rh
        # Radius taper towards tip
        bp.radius = 1.0 - (i / len(points)) * 0.75

    curve_obj = bpy.data.objects.new(f"AntennaFlagellum_{side}", curve_data)
    bpy.context.collection.objects.link(curve_obj)
    apply_material(curve_obj, shell_mat)

    return [peduncle_obj, curve_obj]

def build_antennules(shell_mat):
    """Build smaller inner antennules (small branched sensory feelers in front)."""
    objs = []
    for side in [-1, 1]:
        curve_data = bpy.data.curves.new(name=f"Antennule_{side}", type='CURVE')
        curve_data.dimensions = '3D'
        curve_data.bevel_depth = 0.0025
        curve_data.bevel_resolution = 3

        spline = curve_data.splines.new('BEZIER')
        pts = [
            (side * 0.01, 0.08, 0.01),
            (side * 0.015, 0.12, 0.012),
            (side * 0.022, 0.16, 0.005)
        ]
        spline.bezier_points.add(len(pts) - 1)
        for i, pt in enumerate(pts):
            bp = spline.bezier_points[i]
            bp.co = pt
            bp.radius = 1.0 - i * 0.3

        aobj = bpy.data.objects.new(f"Antennule_{side}", curve_data)
        bpy.context.collection.objects.link(aobj)
        apply_material(aobj, shell_mat)
        objs.append(aobj)
    return objs

def build_eyes(eye_mat):
    """Build prominent dark stalks and eyes."""
    eye_objs = []
    for side in [-1, 1]:
        # Eye stalk
        bpy.ops.mesh.primitive_cylinder_add(
            radius=0.004,
            depth=0.012,
            location=(side * 0.022, 0.065, 0.02)
        )
        stalk = bpy.context.active_object
        stalk.rotation_euler = (math.radians(-30), side * math.radians(35), 0)
        
        # Eye bulb
        bpy.ops.mesh.primitive_uv_sphere_add(
            radius=0.006,
            location=(side * 0.026, 0.072, 0.023)
        )
        bulb = bpy.context.active_object
        apply_material(bulb, eye_mat)
        eye_objs.extend([stalk, bulb])
        
    return eye_objs

def build_walking_legs(shell_mat, cream_mat):
    """Build 5 pairs of jointed walking legs (pereiopods) - no large claws, pointed tips."""
    legs = []
    num_pairs = 5
    
    for i in range(num_pairs):
        # Position along carapace length
        y_base = 0.045 - i * 0.024
        leg_scale = 1.0 - i * 0.05
        
        for side in [-1, 1]:
            # Create a jointed leg using a series of connected segments
            # Coxa/Merus -> Carpus -> Propodus -> Dactylus (claw tip)
            
            joints = [
                Vector((side * 0.04, y_base, -0.015)),                                # Base attached to body
                Vector((side * 0.075 * leg_scale, y_base + 0.005, -0.035)),            # Outward & down
                Vector((side * 0.095 * leg_scale, y_base - 0.01, -0.065)),             # Downwards curve
                Vector((side * 0.085 * leg_scale, y_base - 0.02, -0.095 * leg_scale))  # Pointed tip arching in
            ]
            
            for j in range(len(joints) - 1):
                p1 = joints[j]
                p2 = joints[j+1]
                vec = p2 - p1
                length = vec.length
                mid = (p1 + p2) / 2.0
                
                # Determine segment thickness (tapering to tip)
                r1 = 0.005 * (1.0 - j * 0.22) * leg_scale
                r2 = 0.005 * (1.0 - (j + 1) * 0.22) * leg_scale
                if r2 < 0.001:
                    r2 = 0.001
                
                mesh = bpy.data.meshes.new(f"Leg_{i}_{side}_seg{j}")
                seg_obj = bpy.data.objects.new(f"Leg_{i}_{side}_seg{j}", mesh)
                bpy.context.collection.objects.link(seg_obj)
                
                bm = bmesh.new()
                bmesh.ops.create_cone(
                    bm,
                    cap_ends=True,
                    segments=8,
                    radius1=r1,
                    radius2=r2,
                    depth=length
                )
                bm.to_mesh(mesh)
                bm.free()
                
                seg_obj.location = mid
                
                # Align cylinder with connection vector
                phi = math.atan2(vec.y, vec.x)
                theta = math.acos(vec.z / length)
                seg_obj.rotation_euler = Euler((0, theta, phi), 'ZXY')
                
                # Tip gets cream color, main leg shell material
                mat = cream_mat if j == len(joints) - 2 else shell_mat
                apply_material(seg_obj, mat)
                legs.append(seg_obj)
                
    return legs

def create_spiny_lobster():
    """Main function to construct and assemble the spiny lobster model."""
    clear_scene()
    
    # Create materials
    shell_mat = create_shell_material()
    cream_mat = create_cream_material()
    eye_mat = create_eye_material()
    
    # Container for all generated parts
    all_objects = []
    
    # 1. Carapace
    carapace = build_carapace(shell_mat)
    all_objects.append(carapace)
    
    # 2. Abdomen Segments
    abdomen = build_abdomen(shell_mat)
    all_objects.extend(abdomen)
    
    # 3. Tail Fan
    tail = build_tail_fan(shell_mat, cream_mat)
    all_objects.extend(tail)
    
    # 4. Long Curved Antennae
    for side in [-1, 1]:
        ant_objs = build_long_antenna(side, shell_mat, cream_mat)
        all_objects.extend(ant_objs)
        
    # 5. Inner Antennules
    antennules = build_antennules(shell_mat)
    all_objects.extend(antennules)
    
    # 6. Eyes
    eyes = build_eyes(eye_mat)
    all_objects.extend(eyes)
    
    # 7. Walking Legs
    legs = build_walking_legs(shell_mat, cream_mat)
    all_objects.extend(legs)
    
    # Select all created mesh/curve objects and parent them to a single root Empty object
    root = bpy.data.objects.new("SpinyLobster", None)
    bpy.context.collection.objects.link(root)
    root.location = (0, 0, 0.08) # Raise slightly off ground line
    
    for obj in all_objects:
        if obj.parent is None:
            obj.parent = root
            
    # Shade smooth for all mesh objects
    for obj in bpy.data.objects:
        if obj.type == 'MESH':
            for poly in obj.data.polygons:
                poly.use_smooth = True

    # Deselect all, then select root
    bpy.ops.object.select_all(action='DESELECT')
    root.select_set(True)
    bpy.context.view_layer.objects.active = root

if __name__ == "__main__":
    create_spiny_lobster()