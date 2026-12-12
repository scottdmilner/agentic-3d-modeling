import bpy
import bmesh
import math
import random
from mathutils import Vector, Matrix

def reset_scene():
    """Clear all objects in default scene and reset 3D cursor."""
    if bpy.context.object and bpy.context.object.mode != 'OBJECT':
        bpy.ops.object.mode_set(mode='OBJECT')
    bpy.ops.object.select_all(action='SELECT')
    bpy.ops.object.delete(confirm=False)

    # Clear orphaned data
    for block in bpy.data.meshes:
        if block.users == 0:
            bpy.data.meshes.remove(block)
    for block in bpy.data.materials:
        if block.users == 0:
            bpy.data.materials.remove(block)

    bpy.context.scene.cursor.location = (0, 0, 0)

def create_tussock_grass_clump():
    random.seed(101) # Ensure reproducible procedural generation

    verts = []
    faces = []

    # ----------------------------------------------------
    # 1. BASE CROWN (SOIL / ROOT MOUND)
    # ----------------------------------------------------
    dome_rings = 7
    dome_segments = 16
    dome_r = 0.16
    dome_h = 0.08

    dome_start_idx = len(verts)
    verts.append(Vector((0.0, 0.0, dome_h))) # Top apex

    for r in range(1, dome_rings):
        phi = (r / (dome_rings - 1)) * (math.pi / 2)
        z = dome_h * math.cos(phi)
        radius = dome_r * math.sin(phi)
        for s in range(dome_segments):
            theta = (s / dome_segments) * 2.0 * math.pi
            x = radius * math.cos(theta)
            y = radius * math.sin(theta)
            verts.append(Vector((x, y, z)))

    # Dome top fan faces
    for s in range(dome_segments):
        s_next = (s + 1) % dome_segments
        faces.append([dome_start_idx, dome_start_idx + 1 + s, dome_start_idx + 1 + s_next])

    # Dome quad rings
    for r in range(1, dome_rings - 1):
        r_curr = dome_start_idx + 1 + (r - 1) * dome_segments
        r_next = dome_start_idx + 1 + r * dome_segments
        for s in range(dome_segments):
            s_next = (s + 1) % dome_segments
            faces.append([
                r_curr + s,
                r_next + s,
                r_next + s_next,
                r_curr + s_next
            ])

    # ----------------------------------------------------
    # 2. GRASS BLADES GENERATOR
    # ----------------------------------------------------
    # Generate main upright & arching grass blades
    num_main_blades = 1100
    num_base_shoots = 300
    total_blades = num_main_blades + num_base_shoots

    num_seg = 10 # Longitudinal subdivisions per blade

    for i in range(total_blades):
        is_base_shoot = (i >= num_main_blades)

        if not is_base_shoot:
            # Distribution via golden spiral on root crown disk
            frac = i / float(num_main_blades)
            r_norm = math.sqrt(frac)
            crown_r = 0.155 * r_norm
            angle = i * 2.3999632297286533 # Golden angle
            
            jitter_r = crown_r + random.uniform(-0.008, 0.008)
            jitter_r = max(0.001, min(0.16, jitter_r))
            jitter_angle = angle + random.uniform(-0.15, 0.15)
            
            bx = jitter_r * math.cos(jitter_angle)
            by = jitter_r * math.sin(jitter_angle)
            bz = max(0.0, dome_h * math.cos(min(math.pi / 2, (jitter_r / 0.16) * (math.pi / 2))))
            
            base_pitch = (r_norm ** 0.75) * 1.25 + random.uniform(-0.1, 0.1)
            base_pitch = max(0.08, min(1.42, base_pitch)) # ~5 deg to 81 deg
            
            length_factor = 1.05 - 0.25 * ((r_norm - 0.4) ** 2)
            blade_length = random.uniform(0.48, 0.72) * length_factor
            blade_w_base = random.uniform(0.013, 0.022)
            blade_depth = blade_w_base * random.uniform(0.3, 0.45)
            droop_strength = 0.25 + 0.70 * (r_norm ** 1.3) + random.uniform(-0.08, 0.08)
        else:
            # Short cascading shoots at the lower base rim
            r_norm = random.uniform(0.7, 1.0)
            crown_r = 0.155 * r_norm
            jitter_angle = random.uniform(0, 2 * math.pi)
            
            bx = crown_r * math.cos(jitter_angle)
            by = crown_r * math.sin(jitter_angle)
            bz = random.uniform(0.005, 0.03)
            
            base_pitch = random.uniform(1.2, 1.48) # Steep outward tilt
            blade_length = random.uniform(0.18, 0.32)
            blade_w_base = random.uniform(0.010, 0.016)
            blade_depth = blade_w_base * 0.35
            droop_strength = random.uniform(0.8, 1.15)

        base_pos = Vector((bx, by, bz))
        
        # Horizontal facing direction (outward + random noise)
        horiz_dir = Vector((bx, by, 0.0))
        if horiz_dir.length < 1e-4:
            horiz_dir = Vector((math.cos(jitter_angle), math.sin(jitter_angle), 0.0))
        horiz_dir.normalize()
        
        # Apply slight yaw rotation jitter
        yaw_jitter = random.uniform(-0.25, 0.25)
        cos_y, sin_y = math.cos(yaw_jitter), math.sin(yaw_jitter)
        horiz_dir = Vector((
            horiz_dir.x * cos_y - horiz_dir.y * sin_y,
            horiz_dir.x * sin_y + horiz_dir.y * cos_y,
            0.0
        )).normalized()

        # Initial launch direction vector
        init_dir = Vector((
            math.sin(base_pitch) * horiz_dir.x,
            math.sin(base_pitch) * horiz_dir.y,
            math.cos(base_pitch)
        )).normalized()

        # Side tangent vector (perpendicular to length direction)
        right_dir = Vector((-horiz_dir.y, horiz_dir.x, 0.0)).normalized()

        # Curve parameterization settings
        total_twist = random.uniform(-0.35, 0.35)
        side_curl = random.uniform(-0.035, 0.035)

        spine_pts = []
        spine_tangs = []
        spine_sides = []
        spine_norms = []

        curr_p = base_pos.copy()
        curr_dir = init_dir.copy()
        seg_len = blade_length / float(num_seg)

        for s in range(num_seg + 1):
            t = s / float(num_seg)
            
            if s > 0:
                # Gravitational bending and natural outward arching
                gravity_vec = Vector((0.0, 0.0, -1.0)) * (droop_strength * (t ** 1.7) * 0.85)
                arch_vec = horiz_dir * (0.35 * (t ** 1.3))
                new_dir = (init_dir + gravity_vec + arch_vec).normalized()
                
                side_offset = right_dir * (math.sin(t * math.pi) * side_curl)
                curr_p = curr_p + new_dir * seg_len + side_offset * (1.0 / num_seg)
                curr_dir = new_dir

            spine_pts.append(curr_p.copy())
            spine_tangs.append(curr_dir.copy())

            # Local coordinate frame at spine point
            tang = curr_dir.copy()
            side = tang.cross(Vector((0.0, 0.0, 1.0)))
            if side.length < 1e-4:
                side = tang.cross(Vector((1.0, 0.0, 0.0)))
            side.normalize()

            # Apply axial twist matrix
            rot_mat = Matrix.Rotation(total_twist * t, 3, tang)
            side = (rot_mat @ side).normalized()
            norm = side.cross(tang).normalized()

            spine_sides.append(side)
            spine_norms.append(norm)

        # Construct blade profile vertices (V-shaped cross section)
        blade_base_idx = len(verts)

        for s in range(num_seg):
            t = s / float(num_seg)
            p = spine_pts[s]
            side = spine_sides[s]
            norm = spine_norms[s]

            # Width and V-depth taper towards tip
            w = blade_w_base * (1.0 - (t ** 1.15))
            d = blade_depth * (1.0 - (t ** 0.85))

            v_left = p - side * (w * 0.5) + norm * (d * 0.3)
            v_center = p - norm * (d * 0.7)
            v_right = p + side * (w * 0.5) + norm * (d * 0.3)

            verts.append(v_left)
            verts.append(v_center)
            verts.append(v_right)

        # Single pointed vertex at blade tip
        tip_idx = len(verts)
        verts.append(spine_pts[-1])

        # Construct blade faces
        for s in range(num_seg - 1):
            l1 = blade_base_idx + s * 3
            c1 = blade_base_idx + s * 3 + 1
            r1 = blade_base_idx + s * 3 + 2

            l2 = blade_base_idx + (s + 1) * 3
            c2 = blade_base_idx + (s + 1) * 3 + 1
            r2 = blade_base_idx + (s + 1) * 3 + 2

            # Left crease quad
            faces.append([l1, c1, c2, l2])
            # Right crease quad
            faces.append([c1, r1, r2, c2])

        # Tip closing triangles
        l_last = blade_base_idx + (num_seg - 1) * 3
        c_last = blade_base_idx + (num_seg - 1) * 3 + 1
        r_last = blade_base_idx + (num_seg - 1) * 3 + 2

        faces.append([l_last, c_last, tip_idx])
        faces.append([c_last, r_last, tip_idx])

    # ----------------------------------------------------
    # 3. MESH CREATION & REFINEMENT
    # ----------------------------------------------------
    mesh = bpy.data.meshes.new("TussockGrassMesh")
    mesh.from_pydata(verts, [], faces)
    mesh.update()

    # Apply smooth shading across all polygons
    mesh.polygons.foreach_set("use_smooth", [True] * len(mesh.polygons))

    # Recalculate face normals via bmesh for crisp, clean shading
    bm = bmesh.new()
    bm.from_mesh(mesh)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(mesh)
    bm.free()
    mesh.update()

    # Create scene object
    obj = bpy.data.objects.new("TussockGrassClump", mesh)
    bpy.context.collection.objects.link(obj)
    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)

    # ----------------------------------------------------
    # 4. MATERIAL SETUP (Vibrant Green Untextured Shader)
    # ----------------------------------------------------
    mat = bpy.data.materials.new(name="VibrantTussockGreen")
    nodes = mat.node_tree.nodes
    bsdf = nodes.get("Principled BSDF")
    if bsdf:
        # Vibrant lush grass green base color
        bsdf.inputs["Base Color"].default_value = (0.14, 0.45, 0.07, 1.0)
        bsdf.inputs["Roughness"].default_value = 0.35

    obj.data.materials.append(mat)

    return obj

# Main execution
reset_scene()
tussock_obj = create_tussock_grass_clump()
