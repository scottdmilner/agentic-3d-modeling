import bpy
import bmesh
import math
import random
from mathutils import Vector, Matrix

def clear_scene():
    bpy.ops.object.select_all(action='SELECT')
    bpy.ops.object.delete(use_global=False)
    for collection in [bpy.data.meshes, bpy.data.materials, bpy.data.curves]:
        for item in list(collection):
            collection.remove(item)

def get_rotation_matrix(target_dir):
    z_axis = target_dir.normalized()
    if abs(z_axis.z) < 0.99:
        up = Vector((0, 0, 1))
    else:
        up = Vector((1, 0, 0))
    x_axis = up.cross(z_axis).normalized()
    y_axis = z_axis.cross(x_axis).normalized()
    return Matrix((x_axis, y_axis, z_axis)).transposed()

def set_node_input(node, name, val):
    if name in node.inputs:
        node.inputs[name].default_value = val

def create_materials():
    # 1. Drupelet Material: Deep glossy dark purple-black
    mat_drupelet = bpy.data.materials.new(name="Blackberry_Drupelet_Mat")
    mat_drupelet.use_nodes = True
    nodes = mat_drupelet.node_tree.nodes
    bsdf = nodes.get("Principled BSDF")
    if bsdf:
        set_node_input(bsdf, "Base Color", (0.005, 0.002, 0.008, 1.0))
        set_node_input(bsdf, "Roughness", 0.08)
        set_node_input(bsdf, "Specular IOR Level", 0.7)
        set_node_input(bsdf, "Coat Weight", 1.0)
        set_node_input(bsdf, "Coat Roughness", 0.02)
        set_node_input(bsdf, "Subsurface Weight", 0.3)
        set_node_input(bsdf, "Subsurface Radius", (0.05, 0.01, 0.02))
        set_node_input(bsdf, "Subsurface Color", (0.25, 0.01, 0.08, 1.0))

    # 2. Stem & Calyx Material: Realistic matte pale organic green
    mat_stem = bpy.data.materials.new(name="Blackberry_Stem_Mat")
    mat_stem.use_nodes = True
    bsdf_s = mat_stem.node_tree.nodes.get("Principled BSDF")
    if bsdf_s:
        set_node_input(bsdf_s, "Base Color", (0.12, 0.22, 0.06, 1.0))
        set_node_input(bsdf_s, "Roughness", 0.55)
        set_node_input(bsdf_s, "Subsurface Weight", 0.2)
        set_node_input(bsdf_s, "Subsurface Color", (0.18, 0.30, 0.05, 1.0))

    # 3. Style Hairs Material: Soft fine tan/pale filaments
    mat_hair = bpy.data.materials.new(name="Blackberry_Hair_Mat")
    mat_hair.use_nodes = True
    bsdf_h = mat_hair.node_tree.nodes.get("Principled BSDF")
    if bsdf_h:
        set_node_input(bsdf_h, "Base Color", (0.35, 0.28, 0.20, 1.0))
        set_node_input(bsdf_h, "Roughness", 0.80)

    return mat_drupelet, mat_stem, mat_hair

def generate_blackberry_fruit(mat_drupelet):
    bm = bmesh.new()
    
    H = 2.4
    R_max = 0.95
    N_drupelets = 160
    golden_angle = 2.39996323
    
    random.seed(101)
    
    drupelet_centers = []
    drupelet_normals = []
    
    for i in range(N_drupelets):
        u = (i + 0.5) / N_drupelets
        z = -H/2 + H * (0.05 + 0.90 * u)
        
        # Rounded oval profile (fuller middle, gently rounded top/bottom)
        norm_z = (z + H/2) / H
        r_profile = R_max * math.sin(math.pi * (norm_z ** 0.85)) * (1.02 - 0.12 * (norm_z - 0.5)**2)
        r_profile = max(0.12, r_profile)
        
        theta = i * golden_angle
        x = r_profile * math.cos(theta)
        y = r_profile * math.sin(theta)
        
        pos = Vector((x, y, z))
        core_center = Vector((0, 0, z * 0.4))
        norm = (pos - core_center).normalized()
        
        drupelet_centers.append(pos)
        drupelet_normals.append(norm)
        
        r_d = 0.175 + 0.02 * random.uniform(-1, 1)
        rot_mat = get_rotation_matrix(norm)
        
        # Plump drupelet sphere with micro-dimple on apex
        sphere_ret = bmesh.ops.create_uvsphere(bm, u_segments=10, v_segments=8, radius=1.0)
        verts = sphere_ret['verts']
        
        for v in verts:
            lx, ly, lz = v.co.x, v.co.y, v.co.z
            
            if lz < 0:
                # Taper inner base to fit tightly into cluster
                lz_mod = lz * (1.0 - 0.35 * lz)
                lx_mod = lx * (1.0 + 0.15 * lz)
                ly_mod = ly * (1.0 + 0.15 * lz)
            else:
                # Outer face: plump dome with subtle central pit
                r2 = lx*lx + ly*ly
                dimple = 0.12 * math.exp(-r2 / 0.12) if lz > 0.5 else 0.0
                lz_mod = lz - dimple
                lx_mod = lx * 1.04
                ly_mod = ly * 1.04
                
            v_local = Vector((lx_mod * r_d, ly_mod * r_d, lz_mod * r_d * 1.05))
            v.co = pos + rot_mat @ v_local

        # Crevice micro-drupelets filling gaps
        if random.random() < 0.4:
            micro_offset = Vector((random.uniform(-0.06, 0.06), random.uniform(-0.06, 0.06), random.uniform(-0.05, 0.05)))
            micro_pos = pos + micro_offset - norm * 0.08
            micro_r = random.uniform(0.06, 0.09)
            micro_ret = bmesh.ops.create_uvsphere(bm, u_segments=8, v_segments=6, radius=micro_r)
            for mv in micro_ret['verts']:
                mv.co += micro_pos

    for f in bm.faces:
        f.smooth = True

    mesh = bpy.data.meshes.new("Blackberry_Fruit_Mesh")
    bm.to_mesh(mesh)
    bm.free()

    obj = bpy.data.objects.new("Blackberry_Fruit", mesh)
    bpy.context.collection.objects.link(obj)
    obj.data.materials.append(mat_drupelet)

    subsurf = obj.modifiers.new(name="Subsurf", type='SUBSURF')
    subsurf.levels = 1
    subsurf.render_levels = 2

    return obj, drupelet_centers, drupelet_normals

def generate_calyx_and_stem(mat_stem):
    bm = bmesh.new()
    random.seed(42)

    base_z = 1.08
    num_sepals = 5
    sepal_len = 0.65

    # 1. Sepals hugging the top drupelets tightly
    for i in range(num_sepals):
        angle = i * (2 * math.pi / num_sepals) + random.uniform(-0.05, 0.05)
        cos_a = math.cos(angle)
        sin_a = math.sin(angle)
        
        u_steps = 7
        v_steps = 3
        grid_verts = []
        
        for u_idx in range(u_steps):
            u = u_idx / (u_steps - 1)
            r = 0.18 + u * sepal_len
            
            # Curving down over top of fruit body
            z = base_z + 0.04 * math.sin(u * math.pi * 0.5) - 0.42 * (u ** 1.3)
            w = 0.18 * math.sin(u * math.pi) ** 0.6 if u > 0 else 0.12
            if u_idx == u_steps - 1:
                w = 0.01

            row = []
            for v_idx in range(v_steps):
                v_frac = (v_idx / (v_steps - 1)) - 0.5
                dx = -sin_a * v_frac * w
                dy = cos_a * v_frac * w
                dz = 0.02 * (1.0 - 4.0 * (v_frac ** 2))
                
                vx = r * cos_a + dx
                vy = r * sin_a + dy
                vz = z + dz
                row.append(bm.verts.new((vx, vy, vz)))
            grid_verts.append(row)

        for u_idx in range(u_steps - 1):
            for v_idx in range(v_steps - 1):
                v1 = grid_verts[u_idx][v_idx]
                v2 = grid_verts[u_idx + 1][v_idx]
                v3 = grid_verts[u_idx + 1][v_idx + 1]
                v4 = grid_verts[u_idx][v_idx + 1]
                bm.faces.new([v1, v2, v3, v4])

    # 2. Receptacle central cap
    receptacle_ret = bmesh.ops.create_uvsphere(bm, u_segments=10, v_segments=6, radius=0.25)
    for rv in receptacle_ret['verts']:
        rv.co.z = base_z + (rv.co.z * 0.3)

    # 3. Stem
    stem_base_z = base_z + 0.02
    stem_height = 1.10
    stem_radius_bottom = 0.085
    stem_radius_top = 0.065
    stem_segments = 12
    stem_rings = 10

    stem_rows = []
    for r_idx in range(stem_rings):
        u = r_idx / (stem_rings - 1)
        z = stem_base_z + u * stem_height
        
        curve_x = 0.12 * (u ** 1.3)
        curve_y = 0.06 * math.sin(u * math.pi * 0.7)
        
        r = stem_radius_bottom + (stem_radius_top - stem_radius_bottom) * u

        row = []
        for s_idx in range(stem_segments):
            theta = s_idx * (2 * math.pi / stem_segments)
            r_mod = r * (1.0 + 0.04 * math.cos(4 * theta))
            sx = curve_x + r_mod * math.cos(theta)
            sy = curve_y + r_mod * math.sin(theta)
            sz = z
            row.append(bm.verts.new((sx, sy, sz)))
        stem_rows.append(row)

    for r_idx in range(stem_rings - 1):
        for s_idx in range(stem_segments):
            s_next = (s_idx + 1) % stem_segments
            v1 = stem_rows[r_idx][s_idx]
            v2 = stem_rows[r_idx + 1][s_idx]
            v3 = stem_rows[r_idx + 1][s_next]
            v4 = stem_rows[r_idx][s_next]
            bm.faces.new([v1, v2, v3, v4])

    bm.faces.new(stem_rows[-1][::-1])

    for f in bm.faces:
        f.smooth = True

    mesh = bpy.data.meshes.new("Blackberry_Stem_Mesh")
    bm.to_mesh(mesh)
    bm.free()

    obj = bpy.data.objects.new("Blackberry_Stem_Calyx", mesh)
    bpy.context.collection.objects.link(obj)
    obj.data.materials.append(mat_stem)

    solid = obj.modifiers.new(name="Solidify", type='SOLIDIFY')
    solid.thickness = 0.018

    subsurf = obj.modifiers.new(name="Subsurf", type='SUBSURF')
    subsurf.levels = 1
    subsurf.render_levels = 2

    return obj

def generate_styles(drupelet_centers, drupelet_normals, mat_hair):
    bm = bmesh.new()
    random.seed(999)

    # Generate thin, subtle hair filaments (pistil styles) on ~40% of drupelets
    for pos, norm in zip(drupelet_centers, drupelet_normals):
        if random.random() > 0.45:
            continue

        r_d = 0.17
        start_p = pos + norm * (r_d * 0.95)
        h_len = random.uniform(0.08, 0.14)
        
        # Soft curling direction
        curl_dir = Vector((
            random.uniform(-0.6, 0.6),
            random.uniform(-0.6, 0.6),
            random.uniform(-0.4, 0.3)
        ))
        rand_dir = (norm * 0.6 + curl_dir * 0.4).normalized()

        num_pts = 4
        pts = []
        curr = start_p.copy()
        step_dir = rand_dir.copy()

        for p_idx in range(num_pts):
            pts.append(curr.copy())
            step_dir += Vector((
                random.uniform(-0.25, 0.25),
                random.uniform(-0.25, 0.25),
                random.uniform(-0.25, 0.25)
            ))
            step_dir.normalize()
            curr += step_dir * (h_len / (num_pts - 1))

        tube_sides = 3
        prev_ring = []
        for p_idx, pt in enumerate(pts):
            u = p_idx / (num_pts - 1)
            # Very thin hair strand radius
            radius = max(0.0008, 0.0028 * (1.0 - 0.85 * u))
            
            if p_idx < num_pts - 1:
                tangent = (pts[p_idx + 1] - pt).normalized()
            else:
                tangent = (pt - pts[p_idx - 1]).normalized()

            rot = get_rotation_matrix(tangent)
            ring = []
            for s in range(tube_sides):
                th = s * (2 * math.pi / tube_sides)
                loc = Vector((radius * math.cos(th), radius * math.sin(th), 0))
                ring.append(bm.verts.new(pt + rot @ loc))

            if prev_ring:
                for s in range(tube_sides):
                    s_next = (s + 1) % tube_sides
                    bm.faces.new([prev_ring[s], ring[s], ring[s_next], prev_ring[s_next]])
            prev_ring = ring

    for f in bm.faces:
        f.smooth = True

    mesh = bpy.data.meshes.new("Blackberry_Styles_Mesh")
    bm.to_mesh(mesh)
    bm.free()

    obj = bpy.data.objects.new("Blackberry_Styles", mesh)
    bpy.context.collection.objects.link(obj)
    obj.data.materials.append(mat_hair)

    return obj

def main():
    clear_scene()
    mat_drupelet, mat_stem, mat_hair = create_materials()
    
    fruit_obj, centers, normals = generate_blackberry_fruit(mat_drupelet)
    calyx_obj = generate_calyx_and_stem(mat_stem)
    styles_obj = generate_styles(centers, normals, mat_hair)
    
    calyx_obj.parent = fruit_obj
    styles_obj.parent = fruit_obj
    
    bpy.context.view_layer.objects.active = fruit_obj
    fruit_obj.select_set(True)

main()