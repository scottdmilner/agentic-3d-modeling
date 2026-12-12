import bpy
import bmesh
import math
from mathutils import Vector, Matrix, Euler
import random

random.seed(42)

def clear_scene():
    if bpy.context.object and bpy.context.object.mode != 'OBJECT':
        bpy.ops.object.mode_set(mode='OBJECT')
    bpy.ops.object.select_all(action='SELECT')
    bpy.ops.object.delete(use_global=False)
    for block in bpy.data.meshes:
        if block.users == 0:
            bpy.data.meshes.remove(block)

def set_smooth(obj):
    if obj.data and hasattr(obj.data, "polygons"):
        for f in obj.data.polygons:
            f.use_smooth = True

def build_head():
    bm = bmesh.new()
    
    # Main head capsule using quad box subdivision
    bmesh.ops.create_cube(bm, size=1.0)
    bmesh.ops.subdivide_edges(bm, edges=bm.edges[:], cuts=3, use_grid_fill=True)
    for v in bm.verts:
        v.co = v.co.normalized()
        v.co.x *= 0.60
        v.co.y *= 0.45
        v.co.z *= 0.48
        v.co.y += 1.45
        v.co.z += 0.25

    # Large Compound Eyes (Dorsal/Lateral convex domes)
    for side in [-1, 1]:
        eye_bm = bmesh.new()
        bmesh.ops.create_cube(eye_bm, size=1.0)
        bmesh.ops.subdivide_edges(eye_bm, edges=eye_bm.edges[:], cuts=4, use_grid_fill=True)
        for v in eye_bm.verts:
            v.co = v.co.normalized()
            v.co.x *= 0.46
            v.co.y *= 0.52
            v.co.z *= 0.50
            v.co.x += side * 0.40
            v.co.y += 1.48
            v.co.z += 0.30
        
        tmp_mesh = bpy.data.meshes.new("tmp_eye")
        eye_bm.to_mesh(tmp_mesh)
        bm.from_mesh(tmp_mesh)
        bpy.data.meshes.remove(tmp_mesh)
        eye_bm.free()

    # Antennae (Filamentous)
    for side in [-1, 1]:
        ant_verts = []
        steps = 8
        for i in range(steps + 1):
            t = i / steps
            x = side * (0.15 + t * 0.1)
            y = 1.85 + t * 0.2
            z = 0.5 + t * 0.2 - (t**2) * 0.1
            r = 0.018 * (1.0 - t * 0.7)
            ring = []
            for a in range(6):
                angle = a * math.pi / 3
                rx = x + r * math.cos(angle)
                rz = z + r * math.sin(angle)
                vert = bm.verts.new((rx, y, rz))
                ring.append(vert)
            ant_verts.append(ring)
        
        for i in range(steps):
            for a in range(6):
                a_next = (a + 1) % 6
                bm.faces.new((ant_verts[i][a], ant_verts[i+1][a], ant_verts[i+1][a_next], ant_verts[i][a_next]))

    mesh = bpy.data.meshes.new("Head_Mesh")
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new("Dragonfly_Head", mesh)
    return obj

def build_thorax():
    bm = bmesh.new()
    
    bmesh.ops.create_cube(bm, size=1.0)
    bmesh.ops.subdivide_edges(bm, edges=bm.edges[:], cuts=4, use_grid_fill=True)
    
    for v in bm.verts:
        x, y, z = v.co.x, v.co.y, v.co.z
        y_factor = 1.0 - 0.3 * (y**2)
        v.co.x = x * 0.70 * y_factor
        v.co.y = y * 1.10
        v.co.z = z * 0.90
        v.co.z += y * 0.35
        v.co.y += 0.3
        if z < 0:
            v.co.x *= (1.0 + z * 0.3)
            
    bm.verts.ensure_lookup_table()
    bm.faces.ensure_lookup_table()
    
    # Add fine hair-like details on thoracic chitin
    faces_to_hair = [f for f in bm.faces if f.calc_center_median().z > -0.2 and abs(f.calc_center_median().x) < 0.6]
    for f in faces_to_hair:
        if random.random() < 0.45:
            normal = f.normal.normalized()
            center = f.calc_center_median()
            h_radius = 0.012
            h_len = random.uniform(0.12, 0.22)
            hair_dir = (normal + Vector((0, -0.3, 0.2))).normalized()
            
            tangent = hair_dir.cross(Vector((1, 0, 0))).normalized()
            if tangent.length < 0.1:
                tangent = hair_dir.cross(Vector((0, 1, 0))).normalized()
            bitangent = hair_dir.cross(tangent).normalized()
            
            v_base = []
            for k in range(4):
                ang = k * math.pi / 2
                p = center + (tangent * math.cos(ang) + bitangent * math.sin(ang)) * h_radius
                v_base.append(bm.verts.new(p))
            
            v_tip = bm.verts.new(center + hair_dir * h_len)
            for k in range(4):
                k_next = (k + 1) % 4
                bm.faces.new((v_base[k], v_base[k_next], v_tip))

    mesh = bpy.data.meshes.new("Thorax_Mesh")
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new("Dragonfly_Thorax", mesh)
    return obj

def build_abdomen():
    bm = bmesh.new()
    
    num_segments = 10
    y_start = -0.6
    total_length = 6.8
    seg_lengths = [0.4, 0.5, 0.7, 0.75, 0.75, 0.75, 0.75, 0.7, 0.6, 0.5]
    
    current_y = y_start
    
    for s in range(num_segments):
        seg_len = seg_lengths[s]
        
        if s == 0:
            r_start, r_end = 0.55, 0.45
        elif s == 1:
            r_start, r_end = 0.45, 0.32
        else:
            r_start = 0.32 - (s - 2) * 0.022
            r_end = 0.32 - (s - 1) * 0.022
            
        r_start = max(r_start, 0.12)
        r_end = max(r_end, 0.10)
        
        num_rings = 5
        num_sides = 12
        
        ring_verts = []
        for r in range(num_rings):
            v_frac = r / (num_rings - 1)
            y_pos = current_y - v_frac * seg_len
            
            radius = r_start + (r_end - r_start) * v_frac
            if 0 < r < num_rings - 1:
                radius += 0.02 * math.sin(v_frac * math.pi)
            if r == num_rings - 1:
                radius *= 1.08  # Overlapping chitinous plate rim
                
            ring = []
            for a in range(num_sides):
                angle = a * (2 * math.pi / num_sides)
                x = radius * math.cos(angle)
                z = radius * math.sin(angle) * 0.85
                z_offset = -0.05 * ((y_start - y_pos) / total_length)**1.5
                v = bm.verts.new((x, y_pos, z + z_offset))
                ring.append(v)
            ring_verts.append(ring)
            
        for r in range(num_rings - 1):
            for a in range(num_sides):
                a_next = (a + 1) % num_sides
                bm.faces.new((ring_verts[r][a], ring_verts[r+1][a], ring_verts[r+1][a_next], ring_verts[r][a_next]))
                
        current_y -= seg_len
        
    # Terminal appendages (Cerci / Claspers at rear point)
    tail_tip_y = current_y
    for side in [-1, 1]:
        cercus_verts = []
        c_steps = 6
        for c in range(c_steps + 1):
            ct = c / c_steps
            cy = tail_tip_y - ct * 0.4
            cx = side * (0.05 + ct * 0.08 - (ct**2) * 0.04)
            cz = -0.15 + ct * 0.1 - (ct**2) * 0.12
            cr = 0.025 * (1.0 - ct * 0.7)
            
            c_ring = []
            for a in range(6):
                c_angle = a * math.pi / 3
                v = bm.verts.new((cx + cr * math.cos(c_angle), cy, cz + cr * math.sin(c_angle)))
                c_ring.append(v)
            cercus_verts.append(c_ring)
            
        for c in range(c_steps):
            for a in range(6):
                a_next = (a + 1) % 6
                bm.faces.new((cercus_verts[c][a], cercus_verts[c+1][a], cercus_verts[c+1][a_next], cercus_verts[c][a_next]))

    mesh = bpy.data.meshes.new("Abdomen_Mesh")
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new("Dragonfly_Abdomen", mesh)
    return obj

def build_legs():
    leg_objs = []
    leg_configs = [
        ("Leg_Front", 0.6, -0.4, 0.85, 0.6),
        ("Leg_Mid",   0.2, -0.5, 1.0,  0.2),
        ("Leg_Hind", -0.2, -0.5, 1.25, -0.3),
    ]
    
    for name_prefix, attach_y, attach_z, scale, fwd_ang in leg_configs:
        for side in [-1, 1]:
            bm = bmesh.new()
            
            p0 = Vector((side * 0.35, attach_y, attach_z))
            p1 = Vector((side * 0.55, attach_y - 0.1, attach_z - 0.2))
            p2 = Vector((side * 0.85 * scale, attach_y + fwd_ang * 0.4, attach_z - 0.7 * scale))
            p3 = Vector((side * 0.60 * scale, attach_y + fwd_ang * 0.8, attach_z - 1.3 * scale))
            p4 = Vector((side * 0.45 * scale, attach_y + fwd_ang * 1.0, attach_z - 1.5 * scale))
            
            joints = [p0, p1, p2, p3, p4]
            radii  = [0.08, 0.065, 0.05, 0.035, 0.02]
            
            prev_ring = None
            for j in range(len(joints) - 1):
                start_p = joints[j]
                end_p   = joints[j+1]
                r_s     = radii[j]
                r_e     = radii[j+1]
                
                subdivs = 4
                dir_vec = (end_p - start_p).normalized()
                
                up = Vector((0, 0, 1))
                if abs(dir_vec.dot(up)) > 0.9:
                    up = Vector((0, 1, 0))
                tangent = dir_vec.cross(up).normalized()
                bitangent = dir_vec.cross(tangent).normalized()
                
                for sub in range(subdivs + 1):
                    frac = sub / subdivs
                    p_curr = start_p.lerp(end_p, frac)
                    r_curr = r_s + (r_e - r_s) * frac
                    
                    ring = []
                    num_sides = 6
                    for a in range(num_sides):
                        ang = a * (2 * math.pi / num_sides)
                        v_pos = p_curr + (tangent * math.cos(ang) + bitangent * math.sin(ang)) * r_curr
                        vert = bm.verts.new(v_pos)
                        ring.append(vert)
                        
                    if prev_ring:
                        for a in range(num_sides):
                            a_next = (a + 1) % num_sides
                            bm.faces.new((prev_ring[a], ring[a], ring[a_next], prev_ring[a_next]))
                    prev_ring = ring
                    
                    # Spines on Tibia and Femur
                    if (j in [1, 2]) and 0 < sub < subdivs and (sub % 2 == 1):
                        spine_dir = (-tangent + Vector((0, 0, -0.5))).normalized()
                        spine_tip = p_curr + spine_dir * (0.12 * scale)
                        v_tip = bm.verts.new(spine_tip)
                        bm.faces.new((ring[0], ring[1], v_tip))
                        bm.faces.new((ring[1], ring[2], v_tip))

            mesh = bpy.data.meshes.new(f"{name_prefix}_{'R' if side==1 else 'L'}_Mesh")
            bm.to_mesh(mesh)
            bm.free()
            obj = bpy.data.objects.new(f"{name_prefix}_{'R' if side==1 else 'L'}", mesh)
            leg_objs.append(obj)
            
    return leg_objs

def build_wings():
    wing_objs = []
    
    wing_specs = [
        ("Forewing_R", False, Vector(( 0.35,  0.45, 0.45)),  math.radians(12),  math.radians(8),   math.radians(-4)),
        ("Forewing_L", False, Vector((-0.35,  0.45, 0.45)),  math.radians(-12), math.radians(-8),  math.radians(-4)),
        ("Hindwing_R", True,  Vector(( 0.35,  0.10, 0.38)),  math.radians(-10), math.radians(4),   math.radians(-8)),
        ("Hindwing_L", True,  Vector((-0.35,  0.10, 0.38)),  math.radians(10),  math.radians(-4),  math.radians(-8)),
    ]
    
    for name, is_hind, pos, yaw, pitch, roll in wing_specs:
        side = 1.0 if "_R" in name else -1.0
        
        length = 5.8 if not is_hind else 5.2
        max_w = 1.1 if not is_hind else 1.65
        
        bm_mem = bmesh.new()
        nx, ny = 24, 8
        
        grid_verts = []
        for i in range(nx + 1):
            u = i / nx
            row = []
            
            if not is_hind:
                w_top = math.sin(u * math.pi)**0.65 * (max_w * 0.38)
                w_bot = math.sin(u * math.pi)**0.45 * (max_w * 0.62)
            else:
                w_top = math.sin(u * math.pi)**0.6 * (max_w * 0.32)
                base_lobe = math.exp(-((u - 0.22)**2) / 0.04) * 0.55 + math.sin(u * math.pi)**0.5 * 0.6
                w_bot = base_lobe * max_w
                
            if u < 0.08:
                f = u / 0.08
                w_top *= f
                w_bot *= f
            elif u > 0.92:
                f = (1.0 - u) / 0.08
                w_top *= f
                w_bot *= f

            for j in range(ny + 1):
                v = j / ny
                lx = side * (u * length)
                
                if v >= 0.55:
                    ly = (v - 0.55) / 0.45 * w_top
                else:
                    ly = - (0.55 - v) / 0.55 * w_bot
                    
                lz = math.sin(v * math.pi) * 0.05 * (1.0 - u * 0.6)
                
                vert = bm_mem.verts.new((lx, ly, lz))
                row.append(vert)
            grid_verts.append(row)
            
        bm_mem.verts.ensure_lookup_table()
        
        for i in range(nx):
            for j in range(ny):
                v1 = grid_verts[i][j]
                v2 = grid_verts[i+1][j]
                v3 = grid_verts[i+1][j+1]
                v4 = grid_verts[i][j+1]
                bm_mem.faces.new((v1, v2, v3, v4))

        # Vein network duplicate bmesh
        bm_veins = bm_mem.copy()
        
        # Leading edge thick Costa vein
        costa_verts = [grid_verts[i][ny] for i in range(nx + 1)]
        for i in range(nx):
            p_start = costa_verts[i].co
            p_end = costa_verts[i+1].co
            v1 = bm_veins.verts.new(p_start + Vector((0, 0.015, 0.01)))
            v2 = bm_veins.verts.new(p_end + Vector((0, 0.015, 0.01)))
            v3 = bm_veins.verts.new(p_end + Vector((0, -0.015, -0.01)))
            v4 = bm_veins.verts.new(p_start + Vector((0, -0.015, -0.01)))
            bm_veins.faces.new((v1, v2, v3, v4))
            
        # Pterostigma (Dark patch cell near tip)
        i_ptero_start = int(nx * 0.72)
        i_ptero_end = int(nx * 0.85)
        j_ptero = ny - 1
        
        ptero_verts = []
        for i in range(i_ptero_start, i_ptero_end + 1):
            p1 = grid_verts[i][ny].co
            p2 = grid_verts[i][j_ptero].co
            v1 = bm_veins.verts.new(p1)
            v2 = bm_veins.verts.new(p2)
            ptero_verts.append((v1, v2))
            
        for k in range(len(ptero_verts) - 1):
            v1, v2 = ptero_verts[k]
            v1_n, v2_n = ptero_verts[k+1]
            bm_veins.faces.new((v1, v1_n, v2_n, v2))

        # Transform wings to body pose
        rot_mat = Euler((pitch, yaw, roll), 'XYZ').to_matrix().to_4x4()
        trans_mat = Matrix.Translation(pos)
        transform_mat = trans_mat @ rot_mat
        
        bm_mem.transform(transform_mat)
        bm_veins.transform(transform_mat)
        
        mesh_mem = bpy.data.meshes.new(f"{name}_Membrane")
        bm_mem.to_mesh(mesh_mem)
        bm_mem.free()
        
        mesh_vein = bpy.data.meshes.new(f"{name}_Veins")
        bm_veins.to_mesh(mesh_vein)
        bm_veins.free()
        
        obj_mem = bpy.data.objects.new(f"{name}_Membrane", mesh_mem)
        obj_vein = bpy.data.objects.new(f"{name}_Veins", mesh_vein)
        
        wing_objs.extend([obj_mem, obj_vein])
        
    return wing_objs

def main():
    clear_scene()
    
    head_obj = build_head()
    thorax_obj = build_thorax()
    abdomen_obj = build_abdomen()
    leg_objs = build_legs()
    wing_objs = build_wings()
    
    all_objs = [head_obj, thorax_obj, abdomen_obj] + leg_objs + wing_objs
    
    collection = bpy.context.collection
    for obj in all_objs:
        collection.objects.link(obj)
        set_smooth(obj)
        
    # Apply Wireframe modifier to vein objects for high detail 3D wing venation
    for obj in wing_objs:
        if "Veins" in obj.name:
            mod = obj.modifiers.new(name="Wireframe", type='WIREFRAME')
            mod.thickness = 0.012
            mod.use_boundary = True

    # Join all geometry into one unified dragonfly mesh object
    bpy.ops.object.select_all(action='DESELECT')
    for obj in all_objs:
        obj.select_set(True)
        
    bpy.context.view_layer.objects.active = thorax_obj
    bpy.ops.object.join()
    
    dragonfly = bpy.context.active_object
    dragonfly.name = "Dragonfly"
    dragonfly.location = (0, 0, 0)
    
    bpy.ops.object.select_all(action='DESELECT')
    dragonfly.select_set(True)

if __name__ == "__main__":
    main()