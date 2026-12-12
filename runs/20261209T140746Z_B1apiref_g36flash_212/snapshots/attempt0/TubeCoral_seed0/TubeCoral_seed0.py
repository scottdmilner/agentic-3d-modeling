import bpy
import bmesh
import math
import random
from mathutils import Vector, Matrix

# Clear scene and reset cursor
bpy.ops.object.select_all(action='SELECT')
bpy.ops.object.delete(confirm=False)
bpy.context.scene.cursor.location = (0, 0, 0)

random.seed(42)

def build_tube(bm, base_x, base_y, tilt_deg, azimuth_deg, height, r_base, r_mid, r_top, tube_id):
    N_RINGS = 44
    N_SEGS = 32
    
    azimuth = math.radians(azimuth_deg)
    tilt = math.radians(tilt_deg)
    
    u_dir = Vector((math.cos(azimuth), math.sin(azimuth), 0.0))
    v_dir = Vector((-math.sin(azimuth), math.cos(azimuth), 0.0))
    base_pos = Vector((base_x, base_y, 0.02))
    
    outer_rings = []
    seed_off = tube_id * 17.31
    
    for k in range(N_RINGS + 1):
        t = k / N_RINGS
        
        z = height * t
        d = math.tan(tilt) * height * (t ** 1.25)
        w = 0.025 * height * math.sin(math.pi * t) * math.sin(2.5 * t + seed_off)
        
        c_pos = base_pos + u_dir * d + v_dir * w + Vector((0, 0, z))
        
        t_next = min(1.0, t + 0.01)
        z_n = height * t_next
        d_n = math.tan(tilt) * height * (t_next ** 1.25)
        w_n = 0.025 * height * math.sin(math.pi * t_next) * math.sin(2.5 * t_next + seed_off)
        c_pos_next = base_pos + u_dir * d_n + v_dir * w_n + Vector((0, 0, z_n))
        
        diff = c_pos_next - c_pos
        tangent = diff.normalized() if diff.length > 1e-5 else Vector((0, 0, 1))
        
        b_frame = tangent.cross(u_dir).normalized()
        if b_frame.length < 1e-4:
            b_frame = tangent.cross(Vector((1, 0, 0))).normalized()
        n_frame = b_frame.cross(tangent).normalized()
        
        if t < 0.5:
            factor = t / 0.5
            r_curr = r_base * (1.0 - factor) + r_mid * factor
        else:
            factor = (t - 0.5) / 0.5
            r_curr = r_mid * (1.0 - factor) + r_top * factor
            
        if t > 0.90:
            flare = ((t - 0.90) / 0.10) ** 2
            r_curr *= (1.0 + 0.18 * flare)
            
        ring_verts = []
        for j in range(N_SEGS):
            phi = 2.0 * math.pi * j / N_SEGS
            r_dir = n_frame * math.cos(phi) + b_frame * math.sin(phi)
            
            p_est = c_pos + r_curr * r_dir
            px, py, pz = p_est.x, p_est.y, p_est.z
            
            rib = 1.0 + 0.02 * math.sin(16.0 * phi) + 0.01 * math.cos(32.0 * phi)
            n_mid = 0.012 * math.sin(10.0 * pz + 3.0 * phi + seed_off)
            
            # Multi-frequency granular polyp texture
            g1 = math.sin(48.0 * px + 1.2 + seed_off) * math.sin(48.0 * py + 0.7) * math.sin(48.0 * pz + 2.3)
            g2 = math.sin(105.0 * px - 0.5) * math.cos(105.0 * py + 1.4) * math.sin(105.0 * pz - 1.8 + seed_off)
            
            p_bump = (max(0.0, g1) ** 2.2) * 0.024 + (max(0.0, g2) ** 1.8) * 0.011
            
            r_final = r_curr * rib + n_mid + p_bump
            v_pos = c_pos + r_final * r_dir
            
            v = bm.verts.new(v_pos)
            ring_verts.append(v)
            
        outer_rings.append(ring_verts)
        
    outer_faces = []
    for k in range(N_RINGS):
        r1 = outer_rings[k]
        r2 = outer_rings[k + 1]
        for j in range(N_SEGS):
            j_next = (j + 1) % N_SEGS
            v1 = r1[j]
            v2 = r1[j_next]
            v3 = r2[j_next]
            v4 = r2[j]
            f = bm.faces.new((v1, v2, v3, v4))
            outer_faces.append((f, k, j))

    # Inner Cavity (hollow cup at top)
    CUP_RINGS = 14
    inner_rings = []
    top_k = N_RINGS
    r_top_ring = outer_rings[top_k]
    
    rim_in_verts = []
    c_center_top = Vector((0, 0, 0))
    for v in r_top_ring:
        c_center_top += v.co
    c_center_top /= N_SEGS
    
    for j in range(N_SEGS):
        v_out = r_top_ring[j]
        in_vec = (c_center_top - v_out.co).normalized()
        v_in_pos = v_out.co + in_vec * 0.022 - Vector((0, 0, 0.012))
        v_in = bm.verts.new(v_in_pos)
        rim_in_verts.append(v_in)
        
    for j in range(N_SEGS):
        j_next = (j + 1) % N_SEGS
        v1 = r_top_ring[j]
        v2 = r_top_ring[j_next]
        v3 = rim_in_verts[j_next]
        v4 = rim_in_verts[j]
        bm.faces.new((v1, v2, v3, v4))
        
    inner_rings.append(rim_in_verts)
    start_cup_t = 0.98
    end_cup_t = 0.68
    
    for ic in range(1, CUP_RINGS + 1):
        cup_factor = ic / CUP_RINGS
        t_cup = start_cup_t * (1.0 - cup_factor) + end_cup_t * cup_factor
        k_level = int(t_cup * N_RINGS)
        outer_r_level = outer_rings[k_level]
        
        c_center = Vector((0, 0, 0))
        for v in outer_r_level:
            c_center += v.co
        c_center /= N_SEGS
        
        cup_layer_verts = []
        for j in range(N_SEGS):
            v_out_ref = outer_r_level[j]
            dir_to_center = (c_center - v_out_ref.co)
            dist_to_center = dir_to_center.length
            wall_thick = 0.022 * (1.0 - 0.4 * cup_factor)
            target_dist = max(0.005, dist_to_center - wall_thick)
            
            v_cup_pos = c_center - dir_to_center.normalized() * target_dist
            v_cup = bm.verts.new(v_cup_pos)
            cup_layer_verts.append(v_cup)
            
        inner_rings.append(cup_layer_verts)
        
    for ic in range(CUP_RINGS):
        r1 = inner_rings[ic]
        r2 = inner_rings[ic + 1]
        for j in range(N_SEGS):
            j_next = (j + 1) % N_SEGS
            v1 = r1[j]
            v2 = r1[j_next]
            v3 = r2[j_next]
            v4 = r2[j]
            bm.faces.new((v4, v3, v2, v1))
            
    bottom_inner_ring = inner_rings[-1]
    b_center_pos = Vector((0, 0, 0))
    for v in bottom_inner_ring:
        b_center_pos += v.co
    b_center_pos /= N_SEGS
    v_bottom_center = bm.verts.new(b_center_pos - Vector((0, 0, 0.01)))
    
    for j in range(N_SEGS):
        j_next = (j + 1) % N_SEGS
        v1 = bottom_inner_ring[j]
        v2 = bottom_inner_ring[j_next]
        bm.faces.new((v_bottom_center, v2, v1))

    # Inset micro polyp calyces on selected outer faces
    faces_to_extrude = []
    for f, k, j in outer_faces:
        if 8 <= k <= N_RINGS - 4:
            if (k * 13 + j * 7 + tube_id * 19) % 8 == 0:
                faces_to_extrude.append(f)
                
    if faces_to_extrude:
        res = bmesh.ops.inset_individual(bm, faces=faces_to_extrude, thickness=0.0035, depth=0.003, use_even_offset=True)
        new_faces = res.get('faces', [])
        if new_faces:
            bmesh.ops.inset_individual(bm, faces=new_faces, thickness=0.002, depth=-0.004, use_even_offset=True)

def build_base_mound(bm):
    N_RAD = 16
    N_CIRC = 40
    R_MAX = 0.48
    
    base_rings = []
    for r_idx in range(N_RAD + 1):
        frac = r_idx / N_RAD
        r = R_MAX * (frac ** 0.85)
        z_height = 0.22 * (1.0 - frac ** 1.8)
        
        ring = []
        for c_idx in range(N_CIRC):
            phi = 2.0 * math.pi * c_idx / N_CIRC
            px = r * math.cos(phi)
            py = r * math.sin(phi)
            
            n1 = 0.035 * math.sin(6.0 * px + 4.0 * py)
            n2 = 0.02 * math.cos(12.0 * px - 8.0 * py)
            bump = (max(0.0, math.sin(25.0 * px) * math.sin(25.0 * py)) ** 2) * 0.015
            
            vz = max(0.0, z_height + n1 + n2 + bump)
            if r_idx == N_RAD:
                vz = 0.0
                
            v = bm.verts.new(Vector((px + n1 * 0.4, py + n2 * 0.4, vz)))
            ring.append(v)
        base_rings.append(ring)
        
    for r_idx in range(N_RAD):
        r1 = base_rings[r_idx]
        r2 = base_rings[r_idx + 1]
        for c_idx in range(N_CIRC):
            c_next = (c_idx + 1) % N_CIRC
            v1 = r1[c_idx]
            v2 = r1[c_next]
            v3 = r2[c_next]
            v4 = r2[c_idx]
            bm.faces.new((v1, v2, v3, v4))

def create_tube_coral():
    bm = bmesh.new()
    
    # Shared base mound
    build_base_mound(bm)
    
    # Parametric tubes fanning outward in a hand-like splayed arrangement
    tubes_data = [
        # (base_x, base_y, tilt_deg, azimuth_deg, height, r_base, r_mid, r_top)
        ( 0.00,  0.00,  4.0,   0.0, 1.40, 0.11, 0.13, 0.14),
        ( 0.08,  0.06, 12.0,  35.0, 1.30, 0.10, 0.12, 0.13),
        (-0.06,  0.08, 14.0, 115.0, 1.25, 0.10, 0.12, 0.13),
        (-0.09, -0.06, 15.0, 215.0, 1.28, 0.10, 0.12, 0.13),
        ( 0.07, -0.08, 16.0, 305.0, 1.32, 0.11, 0.13, 0.14),
        
        # Outer splayed finger tubes
        ( 0.20,  0.10, 28.0,  25.0, 1.10, 0.09, 0.11, 0.12),
        ( 0.12,  0.22, 32.0,  60.0, 1.02, 0.09, 0.11, 0.12),
        (-0.16,  0.19, 34.0, 130.0, 1.05, 0.09, 0.11, 0.12),
        (-0.24, -0.04, 36.0, 190.0, 0.95, 0.08, 0.10, 0.11),
        (-0.14, -0.22, 35.0, 240.0, 0.98, 0.08, 0.10, 0.11),
        ( 0.16, -0.20, 30.0, 310.0, 1.08, 0.09, 0.11, 0.12),
        
        # Lower side sprout tubes
        ( 0.28, -0.08, 42.0,  15.0, 0.55, 0.07, 0.08, 0.09),
        (-0.26,  0.14, 46.0, 155.0, 0.48, 0.06, 0.08, 0.08),
        ( 0.02, -0.30, 40.0, 265.0, 0.52, 0.07, 0.08, 0.09),
    ]
    
    for i, t_info in enumerate(tubes_data):
        build_tube(bm, t_info[0], t_info[1], t_info[2], t_info[3], t_info[4], t_info[5], t_info[6], t_info[7], i)
        
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=0.001)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    
    for f in bm.faces:
        f.smooth = True
        
    mesh = bpy.data.meshes.new("TubeCoralMesh")
    bm.to_mesh(mesh)
    bm.free()
    
    obj = bpy.data.objects.new("TubeCoral", mesh)
    bpy.context.collection.objects.link(obj)
    
    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)
    
    # Assign vertex colors & procedural material (Warm beige, muted olive, pink blush)
    color_attr = mesh.color_attributes.new(name="Col", type='FLOAT_COLOR', domain='POINT')
    max_z = max(v.co.z for v in mesh.vertices) if mesh.vertices else 1.0
    
    c_olive = Vector((0.40, 0.45, 0.30, 1.0))
    c_beige = Vector((0.84, 0.74, 0.58, 1.0))
    c_pink  = Vector((0.86, 0.60, 0.62, 1.0))
    c_dark  = Vector((0.20, 0.17, 0.13, 1.0))
    c_poly  = Vector((0.92, 0.83, 0.70, 1.0))
    
    for i, v in enumerate(mesh.vertices):
        z_norm = v.co.z / max_z if max_z > 0 else 0.0
        
        if z_norm < 0.15:
            factor = z_norm / 0.15
            col = c_olive.lerp(c_beige, factor)
        elif z_norm < 0.75:
            factor = (z_norm - 0.15) / 0.60
            n_var = 0.08 * math.sin(v.co.x * 20.0 + v.co.y * 20.0)
            col = c_beige.lerp(c_olive, max(0.0, n_var))
        else:
            factor = (z_norm - 0.75) / 0.25
            col = c_beige.lerp(c_pink, factor ** 1.3)
            
        bump_noise = math.sin(v.co.x * 48.0) * math.sin(v.co.y * 48.0) * math.sin(v.co.z * 48.0)
        if bump_noise > 0.4:
            col = col.lerp(c_poly, (bump_noise - 0.4) * 0.8)
            
        dist_xy = Vector((v.co.x, v.co.y)).length
        if z_norm > 0.4 and dist_xy < 0.25 and v.normal.z < -0.3:
            col = col.lerp(c_dark, 0.85)
            
        color_attr.data[i].color = (col.x, col.y, col.z, col.w)
        
    mat = bpy.data.materials.new(name="TubeCoralMaterial")
    nodes = mat.node_tree.nodes
    links = mat.node_tree.links
    nodes.clear()
    
    out_node = nodes.new(type='ShaderNodeOutputMaterial')
    bsdf = nodes.new(type='ShaderNodeBsdfPrincipled')
    links.new(bsdf.outputs['BSDF'], out_node.inputs['Surface'])
    
    attr_node = nodes.new(type='ShaderNodeAttribute')
    attr_node.attribute_name = "Col"
    links.new(attr_node.outputs['Color'], bsdf.inputs['Base Color'])
    
    bsdf.inputs['Roughness'].default_value = 0.82
    obj.data.materials.append(mat)
    
    subsurf = obj.modifiers.new(name="Subsurf", type='SUBSURF')
    subsurf.levels = 1
    subsurf.render_levels = 1

create_tube_coral()
