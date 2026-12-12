import bpy
import bmesh
import math
import random
from mathutils import Vector, Matrix

def clear_scene():
    """Clears the scene of all objects and data blocks, resets cursor location."""
    if bpy.context.object and bpy.context.object.mode != 'OBJECT':
        bpy.ops.object.mode_set(mode='OBJECT')
    
    bpy.ops.object.select_all(action='SELECT')
    bpy.ops.object.delete(use_global=False)
    
    for mesh in bpy.data.meshes:
        bpy.data.meshes.remove(mesh)
    for mat in bpy.data.materials:
        bpy.data.materials.remove(mat)
        
    bpy.context.scene.cursor.location = (0, 0, 0)

def get_spine_color(t, is_secondary=False):
    """
    Returns an RGBA tuple representing the color gradient along a spine.
    t = 0.0 at base (dark core), t = 1.0 at tip (deep reddish-purple).
    """
    if is_secondary:
        r = 0.08 + (t**1.2) * 0.38
        g = 0.02 + (t**1.2) * 0.03
        b = 0.07 + (t**1.2) * 0.22
    else:
        r = 0.10 + (t**1.1) * 0.55
        g = 0.02 + (t**1.1) * 0.05
        b = 0.08 + (t**1.1) * 0.35
    return (r, g, b, 1.0)

def build_test_shell(bm, color_layer):
    """Generates the central oblate test (shell) with subtle pentamerous symmetry."""
    bm_temp = bmesh.new()
    bmesh.ops.create_uvsphere(bm_temp, u_segments=48, v_segments=36, radius=0.95)
    
    dark_core_color = (0.06, 0.03, 0.05, 1.0)
    v_map = {}
    
    for v in bm_temp.verts:
        co = Vector(v.co)
        co.z *= 0.62  # Flatten sphere along Z axis
        
        # Apply pentamerous (5-fold) radial deformation
        angle = math.atan2(co.y, co.x)
        penta = 1.0 + 0.035 * math.cos(5 * angle) * (1.0 - (co.z / 0.62)**2)
        co.x *= penta
        co.y *= penta
        
        # Flatten bottom peristome area slightly
        if co.z < -0.4:
            co.z = -0.4 + (co.z + 0.4) * 0.5
            
        v_new = bm.verts.new(co)
        v_map[v] = v_new
        
    for f in bm_temp.faces:
        verts_new = [v_map[v] for v in f.verts]
        f_new = bm.faces.new(verts_new)
        for loop in f_new.loops:
            loop[color_layer] = dark_core_color
            
    bm_temp.free()

def add_tubercle(bm, color_layer, pos, normal, radius=0.04, height=0.018):
    """Creates a small tubercle (mounting bump) on the test shell."""
    up = Vector((0, 0, 1))
    rot = up.rotation_difference(normal)
    dark_color = (0.07, 0.03, 0.06, 1.0)
    
    segments = 8
    verts_base = []
    verts_top = []
    
    for i in range(segments):
        a = (i / segments) * 2 * math.pi
        cos_a, sin_a = math.cos(a), math.sin(a)
        
        p_b = pos + rot @ Vector((radius * cos_a, radius * sin_a, 0.0))
        p_t = pos + rot @ Vector((radius * 0.6 * cos_a, radius * 0.6 * sin_a, height))
        
        verts_base.append(bm.verts.new(p_b))
        verts_top.append(bm.verts.new(p_t))
        
    v_peak = bm.verts.new(pos + rot @ Vector((0, 0, height * 1.25)))
    
    for i in range(segments):
        inxt = (i + 1) % segments
        f1 = bm.faces.new([verts_base[i], verts_base[inxt], verts_top[inxt], verts_top[i]])
        f2 = bm.faces.new([verts_top[i], verts_top[inxt], v_peak])
        for loop in f1.loops:
            loop[color_layer] = dark_color
        for loop in f2.loops:
            loop[color_layer] = dark_color

def add_spine(bm, color_layer, location, direction, length, base_radius, tip_radius, 
              num_ribs=8, curvature=0.06, is_secondary=False):
    """
    Constructs a detailed tapered spine with longitudinal ridges and color gradient.
    """
    up = Vector((0, 0, 1))
    rot = up.rotation_difference(direction)
    
    h_segments = 5 if not is_secondary else 3
    rib_amp = 0.12  # Longitudinal ridge amplitude
    
    if curvature > 0:
        rand_angle = random.uniform(0, 2 * math.pi)
        t1 = direction.orthogonal().normalized()
        t2 = direction.cross(t1).normalized()
        curve_dir = t1 * math.cos(rand_angle) + t2 * math.sin(rand_angle)
    else:
        curve_dir = Vector((0, 0, 0))
        
    verts_rings = []
    t_values = []
    
    for i in range(h_segments + 1):
        t = i / h_segments
        t_values.append(t)
        
        # Milled base collar vs tapered shaft
        if t < 0.08:
            r = base_radius * (0.85 + (t / 0.08) * 0.35)
        else:
            t_body = (t - 0.08) / 0.92
            r = base_radius * 1.2 * (1.0 - t_body**0.85) + tip_radius * t_body
            r = max(r, tip_radius)
            
        z_pos = t * length
        bend_offset = curve_dir * (t**1.8 * curvature * length)
        
        ring_verts = []
        for j in range(num_ribs):
            angle = (j / num_ribs) * 2 * math.pi
            rib_factor = 1.0 + rib_amp * math.cos(angle * num_ribs) * (1.0 - t * 0.4)
            local_r = r * rib_factor
            
            x = local_r * math.cos(angle)
            y = local_r * math.sin(angle)
            
            p_local = Vector((x, y, z_pos)) + bend_offset
            v = bm.verts.new(location + rot @ p_local)
            ring_verts.append(v)
            
        verts_rings.append(ring_verts)
        
    # Spine tip vertex
    p_tip_local = Vector((0, 0, length)) + curve_dir * (curvature * length)
    v_tip = bm.verts.new(location + rot @ p_tip_local)
    
    # Generate quad faces along spine height
    for i in range(h_segments):
        r1 = verts_rings[i]
        r2 = verts_rings[i+1]
        t1_val = t_values[i]
        t2_val = t_values[i+1]
        col1 = get_spine_color(t1_val, is_secondary)
        col2 = get_spine_color(t2_val, is_secondary)
        
        for j in range(num_ribs):
            jn = (j + 1) % num_ribs
            f = bm.faces.new([r1[j], r1[jn], r2[jn], r2[j]])
            f.loops[0][color_layer] = col1
            f.loops[1][color_layer] = col1
            f.loops[2][color_layer] = col2
            f.loops[3][color_layer] = col2
            
    # Generate tip triangular cap
    r_last = verts_rings[-1]
    t_last = t_values[-1]
    col_last = get_spine_color(t_last, is_secondary)
    col_tip = get_spine_color(1.0, is_secondary)
    
    for j in range(num_ribs):
        jn = (j + 1) % num_ribs
        f = bm.faces.new([r_last[j], r_last[jn], v_tip])
        f.loops[0][color_layer] = col_last
        f.loops[1][color_layer] = col_last
        f.loops[2][color_layer] = col_tip

def sample_shell_points(num_points=1100):
    """Generates quasi-uniform points on the upper and side portions of the shell."""
    points = []
    golden_ratio = (1.0 + 5.0**0.5) / 2.0
    
    for i in range(num_points):
        t = i / (num_points - 1)
        z_norm = -0.38 + t * 1.33  # Distribution height limit
        if z_norm > 0.95:
            continue
            
        radius_at_z = math.sqrt(max(0.01, 1.0 - min(0.98, z_norm**2)))
        theta = 2.0 * math.pi * i / golden_ratio
        
        x_unit = radius_at_z * math.cos(theta)
        y_unit = radius_at_z * math.sin(theta)
        z_unit = z_norm
        
        angle = math.atan2(y_unit, x_unit)
        penta = 1.0 + 0.035 * math.cos(5 * angle) * (1.0 - z_unit**2)
        
        px = x_unit * 0.95 * penta
        py = y_unit * 0.95 * penta
        pz = z_unit * 0.95 * 0.62
        
        # Surface normal vector approximation
        nx = px / (0.95 * penta)**2
        ny = py / (0.95 * penta)**2
        nz = pz / (0.95 * 0.62)**2
        normal = Vector((nx, ny, nz)).normalized()
        
        points.append((Vector((px, py, pz)), normal))
        
    return points

def create_sea_urchin():
    clear_scene()
    random.seed(42)  # Deterministic seed for procedural consistency
    
    mesh = bpy.data.meshes.new("SeaUrchinMesh")
    obj = bpy.data.objects.new("SeaUrchin", mesh)
    bpy.context.collection.objects.link(obj)
    
    bm = bmesh.new()
    color_layer = bm.loops.layers.color.new("Color")
    
    # 1. Build test shell
    build_test_shell(bm, color_layer)
    
    # 2. Sample points for spine placement
    sampled_points = sample_shell_points(num_points=1100)
    
    # 3. Partition into primary and secondary spines
    primary_samples = []
    secondary_samples = []
    
    for idx, sample in enumerate(sampled_points):
        # Stratified sampling logic for spine types
        if idx % 3 == 0:
            primary_samples.append(sample)
        else:
            secondary_samples.append(sample)
            
    # 4. Generate primary spines & tubercles
    for pos, normal in primary_samples:
        # Outward direction with subtle organic angle variation
        tilt_axis = normal.cross(Vector((0, 0, 1)))
        if tilt_axis.length > 0.001:
            tilt_axis.normalize()
            tilt_angle = random.uniform(-0.12, 0.12)
            rot_matrix = Matrix.Rotation(tilt_angle, 3, tilt_axis)
            dir_vec = (rot_matrix @ normal).normalized()
        else:
            dir_vec = normal
            
        # Length varies by vertical position (equatorial spines longest)
        height_factor = 1.0 - 0.35 * (pos.z / 0.6)**2
        length = random.uniform(1.3, 1.8) * max(0.6, height_factor)
        base_radius = random.uniform(0.032, 0.042)
        tip_radius = 0.003
        curvature = random.uniform(0.02, 0.07)
        
        add_tubercle(bm, color_layer, pos, normal, radius=base_radius * 1.2)
        add_spine(bm, color_layer, pos, dir_vec, length, base_radius, tip_radius, 
                  num_ribs=8, curvature=curvature, is_secondary=False)
        
    # 5. Generate secondary spines
    for pos, normal in secondary_samples:
        tilt_axis = normal.cross(Vector((0, 0, 1)))
        if tilt_axis.length > 0.001:
            tilt_axis.normalize()
            tilt_angle = random.uniform(-0.18, 0.18)
            rot_matrix = Matrix.Rotation(tilt_angle, 3, tilt_axis)
            dir_vec = (rot_matrix @ normal).normalized()
        else:
            dir_vec = normal
            
        length = random.uniform(0.35, 0.65)
        base_radius = random.uniform(0.016, 0.024)
        tip_radius = 0.002
        curvature = random.uniform(0.01, 0.04)
        
        add_spine(bm, color_layer, pos, dir_vec, length, base_radius, tip_radius, 
                  num_ribs=6, curvature=curvature, is_secondary=True)
        
    # 6. Finalize BMesh geometry
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(mesh)
    bm.free()
    
    # Set smooth shading on polygons
    mesh.polygons.foreach_set("use_smooth", [True] * len(mesh.polygons))
    mesh.update()
    
    # 7. Create procedural material utilizing color attributes
    mat = bpy.data.materials.new(name="UrchinSpineMaterial")
    nodes = mat.node_tree.nodes
    links = mat.node_tree.links
    nodes.clear()
    
    attr_node = nodes.new(type="ShaderNodeAttribute")
    attr_node.attribute_name = "Color"
    
    bsdf_node = nodes.new(type="ShaderNodeBsdfPrincipled")
    bsdf_node.inputs["Roughness"].default_value = 0.35
    
    output_node = nodes.new(type="ShaderNodeOutputMaterial")
    
    links.new(attr_node.outputs["Color"], bsdf_node.inputs["Base Color"])
    links.new(bsdf_node.outputs["BSDF"], output_node.inputs["Surface"])
    
    obj.data.materials.append(mat)
    
    # Select object and set active
    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)

create_sea_urchin()