import bpy
import bmesh
import math
import random
from mathutils import Vector, Matrix

def clear_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    for obj in list(bpy.data.objects):
        bpy.data.objects.remove(obj, do_unlink=True)
    bpy.context.scene.cursor.location = (0, 0, 0)

def setup_material(name, color, roughness, specular=0.5, subsurface=0.0, sss_color=None):
    mat = bpy.data.materials.new(name=name)
    nodes = mat.node_tree.nodes
    bsdf = nodes.get("Principled BSDF")
    if bsdf:
        if "Base Color" in bsdf.inputs:
            bsdf.inputs["Base Color"].default_value = color
        if "Roughness" in bsdf.inputs:
            bsdf.inputs["Roughness"].default_value = roughness
        if "Specular IOR Level" in bsdf.inputs:
            bsdf.inputs["Specular IOR Level"].default_value = specular
        elif "Specular" in bsdf.inputs:
            bsdf.inputs["Specular"].default_value = specular
        if subsurface > 0 and "Subsurface Weight" in bsdf.inputs:
            bsdf.inputs["Subsurface Weight"].default_value = subsurface
            if sss_color and "Subsurface Color" in bsdf.inputs:
                bsdf.inputs["Subsurface Color"].default_value = sss_color
    return mat

def create_drupelet_prototype(u_seg=12, v_seg=10):
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=u_seg, v_segments=v_seg, radius=1.0)
    
    for v in bm.verts:
        x, y, z = v.co.x, v.co.y, v.co.z
        if z < 0:
            v.co.z *= 0.65
            v.co.x *= (1.0 + 0.15 * z)
            v.co.y *= (1.0 + 0.15 * z)
        else:
            r_xy = math.sqrt(x * x + y * y)
            dimple = 0.20 * math.exp(- (r_xy / 0.38) ** 2)
            v.co.z -= dimple
            bulge = 1.0 + 0.12 * math.sin(math.pi * min(z, 1.0))
            v.co.x *= bulge
            v.co.y *= bulge

    for f in bm.faces:
        f.smooth = True
        
    return bm

def add_drupelet_to_bm(target_bm, proto_bm, position, normal, radius, rot_angle=0.0):
    z_axis = Vector((0, 0, 1))
    rot_q = z_axis.rotation_difference(normal)
    rot_m = rot_q.to_matrix().to_4x4()
    
    spin_m = Matrix.Rotation(rot_angle, 4, normal)
    scale_m = Matrix.Diagonal((radius * 1.05, radius * 1.05, radius * 0.82, 1.0))
    trans_m = Matrix.Translation(position)
    
    final_transform = trans_m @ spin_m @ rot_m @ scale_m
    
    vert_map = {}
    for v in proto_bm.verts:
        new_co = final_transform @ v.co
        vert_map[v] = target_bm.verts.new(new_co)
        
    for f in proto_bm.faces:
        new_f_verts = [vert_map[v] for v in f.verts]
        new_f = target_bm.faces.new(new_f_verts)
        new_f.smooth = True

def add_filament_style(bm, start_pos, dir_vec, length=0.14, radius=0.005):
    segments = 4
    sides = 4
    
    up = Vector((0, 0, -1))
    perp = dir_vec.cross(up).normalized() if abs(dir_vec.z) < 0.9 else Vector((1, 0, 0))
    droop_vec = (up * 0.45 + perp * random.uniform(-0.35, 0.35)).normalized()
    
    points = []
    for i in range(segments + 1):
        t = i / segments
        p = start_pos + dir_vec * (length * t) + droop_vec * (length * 0.35 * t * t)
        points.append(p)
        
    prev_ring = []
    for i, p in enumerate(points):
        tangent = (points[min(i + 1, segments)] - points[max(i - 1, 0)]).normalized()
        binormal = tangent.cross(Vector((0, 0, 1)))
        if binormal.length < 0.001:
            binormal = tangent.cross(Vector((1, 0, 0)))
        binormal.normalize()
        normal_f = binormal.cross(tangent).normalized()
        
        r_curr = radius * (1.0 - 0.65 * (i / segments))
        ring_verts = []
        for s in range(sides):
            angle = s * (2.0 * math.pi / sides)
            offset = (binormal * math.cos(angle) + normal_f * math.sin(angle)) * r_curr
            v = bm.verts.new(p + offset)
            ring_verts.append(v)
            
        if prev_ring:
            for s in range(sides):
                s_next = (s + 1) % sides
                f = bm.faces.new([prev_ring[s], prev_ring[s_next], ring_verts[s_next], ring_verts[s]])
                f.smooth = True
        prev_ring = ring_verts
        
    if prev_ring:
        f = bm.faces.new(prev_ring)
        f.smooth = True

def build_inner_core(bm, height=2.3, radius_max=0.62, segments=16, rings=20):
    prev_ring = []
    for r_idx in range(rings + 1):
        t = r_idx / rings
        z = -height / 2.0 + t * height
        r = radius_max * (math.sin(math.pi * t) ** 0.65) * (0.95 + 0.1 * (t - 0.5))
        r = max(r, 0.03)
        
        ring_verts = []
        for s in range(segments):
            angle = s * (2.0 * math.pi / segments)
            x = r * math.cos(angle)
            y = r * math.sin(angle)
            v = bm.verts.new((x, y, z))
            ring_verts.append(v)
            
        if prev_ring:
            for s in range(segments):
                s_next = (s + 1) % segments
                f = bm.faces.new([prev_ring[s], prev_ring[s_next], ring_verts[s_next], ring_verts[s]])
                f.smooth = True
        prev_ring = ring_verts

def build_sepal(bm, angle, base_pos, length=0.85, width=0.26):
    rings = 8
    cols = 5
    radial_dir = Vector((math.cos(angle), math.sin(angle), 0.0))
    perp_dir = Vector((-math.sin(angle), math.cos(angle), 0.0))
    
    prev_row = []
    for r in range(rings + 1):
        t = r / rings
        w_t = width * math.sin(math.pi * (t ** 0.55)) * (1.0 - 0.95 * t)
        
        r_dist = t * length
        z_drop = -0.38 * (t ** 1.3) + 0.12 * math.sin(math.pi * t)
        
        center_p = base_pos + radial_dir * r_dist + Vector((0, 0, z_drop))
        
        row_verts = []
        for c in range(cols):
            u = -1.0 + 2.0 * (c / (cols - 1))
            z_arch = 0.035 * (1.0 - u * u) * (1.0 - 0.7 * t)
            pos = center_p + perp_dir * (u * w_t * 0.5) + Vector((0, 0, z_arch))
            v = bm.verts.new(pos)
            row_verts.append(v)
            
        if prev_row:
            for c in range(cols - 1):
                f = bm.faces.new([prev_row[c], prev_row[c + 1], row_verts[c + 1], row_verts[c]])
                f.smooth = True
        prev_row = row_verts

def build_stem(bm, start_pos, height=1.45, radius=0.075):
    rings = 24
    cols = 10
    prev_ring = []
    
    for r in range(rings + 1):
        t = r / rings
        dx = 0.20 * (t ** 1.7)
        dy = 0.08 * math.sin(math.pi * t)
        dz = t * height
        
        pos = start_pos + Vector((dx, dy, dz))
        
        dt = 0.01
        dx2 = 0.20 * ((t + dt) ** 1.7)
        dy2 = 0.08 * math.sin(math.pi * (t + dt))
        dz2 = (t + dt) * height
        tangent = (Vector((dx2, dy2, dz2)) - Vector((dx, dy, dz))).normalized()
        
        binormal = tangent.cross(Vector((0, 1, 0)))
        if binormal.length < 0.001:
            binormal = tangent.cross(Vector((1, 0, 0)))
        binormal.normalize()
        normal_f = binormal.cross(tangent).normalized()
        
        r_t = radius * (1.0 + 0.75 * math.exp(-14.0 * t) + 0.15 * math.exp(-15.0 * (1.0 - t)))
        
        ring_verts = []
        for c in range(cols):
            angle = c * (2.0 * math.pi / cols)
            ridge = 1.0 + 0.035 * math.sin(5.0 * angle)
            off = (binormal * math.cos(angle) + normal_f * math.sin(angle)) * (r_t * ridge)
            v = bm.verts.new(pos + off)
            ring_verts.append(v)
            
        if prev_ring:
            for c in range(cols):
                c_next = (c + 1) % cols
                f = bm.faces.new([prev_ring[c], prev_ring[c_next], ring_verts[c_next], ring_verts[c]])
                f.smooth = True
        prev_ring = ring_verts
        
    if prev_ring:
        f = bm.faces.new(prev_ring)
        f.smooth = True

def main():
    random.seed(42)
    clear_scene()
    
    # Materials setup
    fruit_mat = setup_material(
        "Blackberry_Fruit_Mat",
        color=(0.012, 0.003, 0.02, 1.0),
        roughness=0.08,
        specular=0.85,
        subsurface=0.06,
        sss_color=(0.18, 0.01, 0.03, 1.0)
    )
    
    stem_mat = setup_material(
        "Blackberry_Stem_Mat",
        color=(0.18, 0.32, 0.08, 1.0),
        roughness=0.45,
        specular=0.3
    )
    
    style_mat = setup_material(
        "Blackberry_Style_Mat",
        color=(0.75, 0.65, 0.60, 1.0),
        roughness=0.3,
        specular=0.4
    )
    
    # Root object
    root_obj = bpy.data.objects.new("Blackberry", None)
    bpy.context.collection.objects.link(root_obj)
    
    # 1. Fruit Mesh Construction
    bm_fruit = bmesh.new()
    H = 2.3
    R_max = 0.82
    N = 115
    
    build_inner_core(bm_fruit, height=H, radius_max=R_max * 0.72)
    drupelet_proto = create_drupelet_prototype(u_seg=12, v_seg=10)
    
    golden_ratio = (1.0 + 5.0 ** 0.5) / 2.0
    golden_angle = 2.0 * math.pi * (1.0 - 1.0 / golden_ratio)
    
    bm_styles = bmesh.new()
    
    for i in range(N):
        t = 0.035 + 0.93 * (i + 0.5) / N
        z = -H / 2.0 + t * H
        
        profile = (math.sin(math.pi * t) ** 0.65) * (1.0 + 0.14 * (t - 0.5))
        r = R_max * profile
        
        theta = i * golden_angle
        x = r * math.cos(theta)
        y = r * math.sin(theta)
        pos = Vector((x, y, z))
        
        dt = 0.001
        t1, t2 = t - dt, t + dt
        r1 = R_max * (math.sin(math.pi * t1) ** 0.65) * (1.0 + 0.14 * (t1 - 0.5))
        r2 = R_max * (math.sin(math.pi * t2) ** 0.65) * (1.0 + 0.14 * (t2 - 0.5))
        drdz = (r2 - r1) / (2.0 * dt * H)
        
        norm = Vector((math.cos(theta), math.sin(theta), -drdz)).normalized()
        
        d_rad = 0.22 * (0.62 + 0.38 * (math.sin(math.pi * t) ** 0.5))
        d_rad *= random.uniform(0.94, 1.06)
        
        rot_angle = random.uniform(0.0, 2.0 * math.pi)
        
        # Shift inward slightly for interlocking packing
        d_pos = pos - norm * (d_rad * 0.22)
        add_drupelet_to_bm(bm_fruit, drupelet_proto, d_pos, norm, d_rad, rot_angle)
        
        # Styles (fine hairs) protruding from outer drupelet dimples
        if random.random() < 0.82 and t > 0.08:
            dimple_pos = d_pos + norm * (d_rad * 0.72)
            add_filament_style(bm_styles, dimple_pos, norm, length=random.uniform(0.12, 0.18), radius=0.005)
            
    drupelet_proto.free()
    
    fruit_mesh = bpy.data.meshes.new("Blackberry_Fruit_Mesh")
    bm_fruit.to_mesh(fruit_mesh)
    bm_fruit.free()
    fruit_mesh.update()
    
    fruit_obj = bpy.data.objects.new("Blackberry_Fruit", fruit_mesh)
    fruit_obj.data.materials.append(fruit_mat)
    bpy.context.collection.objects.link(fruit_obj)
    fruit_obj.parent = root_obj
    
    # Subsurf modifier on fruit for smooth glossy drupelets
    subsurf_fruit = fruit_obj.modifiers.new(name="Subsurf", type='SUBSURF')
    subsurf_fruit.levels = 1
    subsurf_fruit.render_levels = 2
    
    # 2. Styles Mesh
    styles_mesh = bpy.data.meshes.new("Blackberry_Styles_Mesh")
    bm_styles.to_mesh(styles_mesh)
    bm_styles.free()
    styles_mesh.update()
    
    styles_obj = bpy.data.objects.new("Blackberry_Styles", styles_mesh)
    styles_obj.data.materials.append(style_mat)
    bpy.context.collection.objects.link(styles_obj)
    styles_obj.parent = root_obj
    
    # 3. Stem and Calyx Mesh
    bm_stem = bmesh.new()
    calyx_center = Vector((0.0, 0.0, H / 2.0 - 0.02))
    
    # 6 Sepals in a crown pattern
    num_sepals = 6
    for k in range(num_sepals):
        angle = k * (2.0 * math.pi / num_sepals) + random.uniform(-0.1, 0.1)
        build_sepal(bm_stem, angle, calyx_center, length=random.uniform(0.75, 0.88), width=random.uniform(0.24, 0.28))
        
    # Pedicel Stem
    build_stem(bm_stem, calyx_center, height=1.4, radius=0.075)
    
    stem_mesh = bpy.data.meshes.new("Blackberry_Stem_Mesh")
    bm_stem.to_mesh(stem_mesh)
    bm_stem.free()
    stem_mesh.update()
    
    stem_obj = bpy.data.objects.new("Blackberry_Stem", stem_mesh)
    stem_obj.data.materials.append(stem_mat)
    bpy.context.collection.objects.link(stem_obj)
    stem_obj.parent = root_obj
    
    subsurf_stem = stem_obj.modifiers.new(name="Subsurf", type='SUBSURF')
    subsurf_stem.levels = 1
    subsurf_stem.render_levels = 2

if __name__ == "__main__":
    main()