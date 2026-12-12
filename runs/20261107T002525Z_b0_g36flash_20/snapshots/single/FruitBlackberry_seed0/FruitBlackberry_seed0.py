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
    if abs(z_axis.z) < 0.9:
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
    # 1. Drupelet Material: Deep glossy dark purple-black with wet coat
    mat_drupelet = bpy.data.materials.new(name="Blackberry_Drupelet_Mat")
    mat_drupelet.use_nodes = True
    nodes = mat_drupelet.node_tree.nodes
    bsdf = nodes.get("Principled BSDF")
    if bsdf:
        set_node_input(bsdf, "Base Color", (0.008, 0.002, 0.012, 1.0))
        set_node_input(bsdf, "Roughness", 0.10)
        set_node_input(bsdf, "Specular IOR Level", 0.8)
        set_node_input(bsdf, "Specular", 0.8)
        set_node_input(bsdf, "Coat Weight", 1.0)
        set_node_input(bsdf, "Clearcoat", 1.0)
        set_node_input(bsdf, "Coat Roughness", 0.03)
        set_node_input(bsdf, "Clearcoat Roughness", 0.03)
        set_node_input(bsdf, "Subsurface Weight", 0.25)
        set_node_input(bsdf, "Subsurface", 0.25)
        set_node_input(bsdf, "Subsurface Color", (0.35, 0.01, 0.10, 1.0))

    # 2. Stem & Calyx Material: Organic pale green
    mat_stem = bpy.data.materials.new(name="Blackberry_Stem_Mat")
    mat_stem.use_nodes = True
    bsdf_s = mat_stem.node_tree.nodes.get("Principled BSDF")
    if bsdf_s:
        set_node_input(bsdf_s, "Base Color", (0.14, 0.30, 0.07, 1.0))
        set_node_input(bsdf_s, "Roughness", 0.45)
        set_node_input(bsdf_s, "Subsurface Weight", 0.15)
        set_node_input(bsdf_s, "Subsurface", 0.15)
        set_node_input(bsdf_s, "Subsurface Color", (0.22, 0.38, 0.06, 1.0))

    # 3. Style Hairs Material: Dry fine brownish filaments
    mat_hair = bpy.data.materials.new(name="Blackberry_Hair_Mat")
    mat_hair.use_nodes = True
    bsdf_h = mat_hair.node_tree.nodes.get("Principled BSDF")
    if bsdf_h:
        set_node_input(bsdf_h, "Base Color", (0.40, 0.30, 0.20, 1.0))
        set_node_input(bsdf_h, "Roughness", 0.60)

    return mat_drupelet, mat_stem, mat_hair

def generate_blackberry_fruit(mat_drupelet):
    bm = bmesh.new()
    
    H = 2.5
    R_max = 0.90
    N_drupelets = 140
    golden_angle = 2.39996323
    
    random.seed(42)
    
    drupelet_centers = []
    drupelet_normals = []
    
    for i in range(N_drupelets):
        u = (i + 0.5) / N_drupelets
        z = -H/2 + H * (0.03 + 0.92 * u)
        
        norm_z = (z + H/2) / H
        r_profile = R_max * math.sin(math.pi * (norm_z ** 0.70)) * (1.08 - 0.28 * norm_z)
        r_profile = max(0.04, r_profile)
        
        theta = i * golden_angle
        x = r_profile * math.cos(theta)
        y = r_profile * math.sin(theta)
        
        pos = Vector((x, y, z))
        core_center = Vector((0, 0, z * 0.35))
        norm = (pos - core_center).normalized()
        
        drupelet_centers.append(pos)
        drupelet_normals.append(norm)
        
        r_d = 0.18 + 0.025 * random.uniform(-1, 1)
        rot_mat = get_rotation_matrix(norm)
        
        # Main drupelet sphere
        sphere_ret = bmesh.ops.create_uvsphere(bm, u_segments=12, v_segments=10, radius=1.0)
        verts = sphere_ret['verts']
        
        for v in verts:
            lx, ly, lz = v.co.x, v.co.y, v.co.z
            
            if lz < 0:
                # Taper inner side towards central core
                lz_mod = lz * (1.0 - 0.40 * lz)
                lx_mod = lx * (1.0 + 0.18 * lz)
                ly_mod = ly * (1.0 + 0.18 * lz)
            else:
                # Outer side: plump with central style dimple
                r2 = lx*lx + ly*ly
                dimple = 0.16 * math.exp(-r2 / 0.16) if lz > 0.4 else 0.0
                lz_mod = lz - dimple
                lx_mod = lx * 1.05
                ly_mod = ly * 1.05
                
            v_local = Vector((lx_mod * r_d, ly_mod * r_d, lz_mod * r_d * 1.06))
            v.co = pos + rot_mat @ v_local

        # Crevice micro-drupelets (adds realistic packed edge detail)
        if i % 2 == 0:
            micro_offset = Vector((random.uniform(-0.08, 0.08), random.uniform(-0.08, 0.08), random.uniform(-0.06, 0.06)))
            micro_pos = pos + micro_offset - norm * 0.09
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

    # Apply Subdivision Surface Modifier
    subsurf = obj.modifiers.new(name="Subsurf", type='SUBSURF')
    subsurf.levels = 1
    subsurf.render_levels = 2

    return obj, drupelet_centers, drupelet_normals

def generate_calyx_and_stem(mat_stem):
    bm = bmesh.new()
    random.seed(88)

    base_z = 1.15
    num_sepals = 5
    sepal_len = 0.85

    # 1. Sepals
    for i in range(num_sepals):
        angle = i * (2 * math.pi / num_sepals) + random.uniform(-0.08, 0.08)
        cos_a = math.cos(angle)
        sin_a = math.sin(angle)
        
        u_steps = 7
        v_steps = 3
        grid_verts = []
        
        for u_idx in range(u_steps):
            u = u_idx / (u_steps - 1)
            r = 0.22 + u * sepal_len
            
            # Curving down over fruit top
            z = base_z + 0.10 * math.sin(u * math.pi * 0.5) - 0.48 * (u ** 1.5)
            w = 0.24 * math.sin(u * math.pi) ** 0.65 if u > 0 else 0.14
            if u_idx == u_steps - 1:
                w = 0.015

            row = []
            for v_idx in range(v_steps):
                v_frac = (v_idx / (v_steps - 1)) - 0.5
                dx = -sin_a * v_frac * w
                dy = cos_a * v_frac * w
                dz = 0.04 * (1.0 - 4.0 * (v_frac ** 2)) * math.sin(u * math.pi)
                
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

    # 2. Receptacle Dome
    receptacle_ret = bmesh.ops.create_uvsphere(bm, u_segments=12, v_segments=8, radius=0.35)
    for rv in receptacle_ret['verts']:
        rv.co.z = base_z + (rv.co.z * 0.4)

    # 3. Curved Stem
    stem_base_z = base_z + 0.05
    stem_height = 1.35
    stem_radius_bottom = 0.11
    stem_radius_top = 0.075
    stem_segments = 14
    stem_rings = 12

    stem_rows = []
    for r_idx in range(stem_rings):
        u = r_idx / (stem_rings - 1)
        z = stem_base_z + u * stem_height
        
        curve_x = 0.18 * (u ** 1.4)
        curve_y = 0.10 * math.sin(u * math.pi * 0.8)
        
        r = stem_radius_bottom + (stem_radius_top - stem_radius_bottom) * u

        row = []
        for s_idx in range(stem_segments):
            theta = s_idx * (2 * math.pi / stem_segments)
            r_mod = r * (1.0 + 0.06 * math.cos(5 * theta))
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

    # Cap stem top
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
    solid.thickness = 0.025

    subsurf = obj.modifiers.new(name="Subsurf", type='SUBSURF')
    subsurf.levels = 1
    subsurf.render_levels = 2

    return obj

def generate_styles(drupelet_centers, drupelet_normals, mat_hair):
    bm = bmesh.new()
    random.seed(2024)

    for pos, norm in zip(drupelet_centers, drupelet_normals):
        if random.random() > 0.82:
            continue

        r_d = 0.18
        start_p = pos + norm * (r_d * 0.82)
        h_len = random.uniform(0.18, 0.30)
        
        rand_dir = (norm + Vector((
            random.uniform(-0.45, 0.45),
            random.uniform(-0.45, 0.45),
            random.uniform(-0.25, 0.25)
        ))).normalized()

        num_pts = 4
        pts = []
        curr = start_p.copy()
        step_dir = rand_dir.copy()

        for p_idx in range(num_pts):
            pts.append(curr.copy())
            step_dir += Vector((
                random.uniform(-0.2, 0.2),
                random.uniform(-0.2, 0.2),
                random.uniform(-0.2, 0.2)
            ))
            step_dir.normalize()
            curr += step_dir * (h_len / (num_pts - 1))

        tube_sides = 4
        prev_ring = []
        for p_idx, pt in enumerate(pts):
            u = p_idx / (num_pts - 1)
            radius = max(0.001, 0.007 * (1.0 - 0.85 * u))
            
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
    
    # Parent assembly to main fruit object
    calyx_obj.parent = fruit_obj
    styles_obj.parent = fruit_obj
    
    # Ensure active object
    bpy.context.view_layer.objects.active = fruit_obj
    fruit_obj.select_set(True)

main()
