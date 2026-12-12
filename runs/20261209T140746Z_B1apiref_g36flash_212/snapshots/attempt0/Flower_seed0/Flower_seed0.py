import bpy
import bmesh
import math
import random
from mathutils import Vector, Matrix

def clear_scene():
    for obj in list(bpy.data.objects):
        bpy.data.objects.remove(obj, do_unlink=True)
    for mesh in list(bpy.data.meshes):
        bpy.data.meshes.remove(mesh)
    for mat in list(bpy.data.materials):
        bpy.data.materials.remove(mat)
    if bpy.context.scene:
        bpy.context.scene.cursor.location = (0, 0, 0)

def create_material(name, color, roughness=0.4):
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    bsdf = nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs['Base Color'].default_value = color
        bsdf.inputs['Roughness'].default_value = roughness
    return mat

def create_petal_mesh(name, length, width, camber, curve_up, ruffle, thickness, nu=10, nv=16):
    bm = bmesh.new()
    verts_grid = []
    
    for i in range(nv + 1):
        v = i / nv
        w_factor = math.sin(math.pi * (v ** 0.55)) * (0.18 + 0.82 * math.sin(v * math.pi * 0.85))
        if v > 0.8:
            w_factor *= math.cos((v - 0.8) / 0.2 * (math.pi * 0.48))
            
        row = []
        for j in range(nu + 1):
            u = -1.0 + 2.0 * (j / nu)
            
            x = u * (width * 0.5) * w_factor
            y = v * length
            
            z_long = curve_up * (v ** 1.6) * length
            z_camber = -camber * (1.0 - u * u) * math.sin(v * math.pi)
            z_ruffle = ruffle * (u ** 3 - u * 0.6) * math.sin(v * math.pi * 2.2) if v > 0.35 else 0.0
            
            z = z_long + z_camber + z_ruffle
            v_obj = bm.verts.new((x, y, z))
            row.append(v_obj)
        verts_grid.append(row)
        
    for i in range(nv):
        for j in range(nu):
            v0 = verts_grid[i][j]
            v1 = verts_grid[i][j+1]
            v2 = verts_grid[i+1][j+1]
            v3 = verts_grid[i+1][j]
            bm.faces.new((v0, v1, v2, v3))
            
    bmesh.ops.remove_doubles(bm, verts=bm.verts[:], dist=0.0001)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    
    if thickness > 0:
        bmesh.ops.solidify(bm, geom=bm.faces[:] + bm.verts[:] + bm.edges[:], thickness=thickness)
        
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    return mesh

def create_sepal_mesh(name, length=1.1, width=0.45, thickness=0.025, nu=8, nv=12):
    bm = bmesh.new()
    verts_grid = []
    
    for i in range(nv + 1):
        v = i / nv
        w_factor = math.sin(math.pi * v) * (1.0 - 0.45 * v)
        
        row = []
        for j in range(nu + 1):
            u = -1.0 + 2.0 * (j / nu)
            
            x = u * (width * 0.5) * w_factor
            y = v * length
            
            z_curve = -0.15 * (v ** 1.4) * length
            z_rib = 0.035 * (1.0 - abs(u)) * math.sin(v * math.pi)
            
            z = z_curve + z_rib
            v_obj = bm.verts.new((x, y, z))
            row.append(v_obj)
        verts_grid.append(row)
        
    for i in range(nv):
        for j in range(nu):
            v0 = verts_grid[i][j]
            v1 = verts_grid[i][j+1]
            v2 = verts_grid[i+1][j+1]
            v3 = verts_grid[i+1][j]
            bm.faces.new((v0, v1, v2, v3))
            
    bmesh.ops.remove_doubles(bm, verts=bm.verts[:], dist=0.0001)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    bmesh.ops.solidify(bm, geom=bm.faces[:] + bm.verts[:] + bm.edges[:], thickness=thickness)
    
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    return mesh

def create_stamen_mesh(name, mat_filament, mat_anther, height=0.55, bend=0.08, filament_rad=0.013):
    bm = bmesh.new()
    
    n_seg = 10
    n_circ = 6
    filament_verts = []
    
    for i in range(n_seg + 1):
        t = i / n_seg
        z = t * height
        x_off = bend * (t ** 1.8)
        rad = filament_rad * (1.0 - 0.35 * t)
        
        ring = []
        for j in range(n_circ):
            angle = 2.0 * math.pi * (j / n_circ)
            vx = x_off + rad * math.cos(angle)
            vy = rad * math.sin(angle)
            vz = z
            v = bm.verts.new((vx, vy, vz))
            ring.append(v)
        filament_verts.append(ring)
        
    filament_faces = []
    for i in range(n_seg):
        for j in range(n_circ):
            j_next = (j + 1) % n_circ
            v0 = filament_verts[i][j]
            v1 = filament_verts[i][j_next]
            v2 = filament_verts[i+1][j_next]
            v3 = filament_verts[i+1][j]
            f = bm.faces.new((v0, v1, v2, v3))
            filament_faces.append(f)
            
    top_center = Vector((bend, 0, height))
    n_lat = 8
    n_lon = 12
    anther_w = 0.040
    anther_l = 0.075
    anther_h = 0.032
    
    anther_grid = []
    for i in range(n_lat + 1):
        lat = -math.pi/2 + math.pi * (i / n_lat)
        ring = []
        for j in range(n_lon):
            lon = 2.0 * math.pi * (j / n_lon)
            lobe_factor = 1.0 - 0.22 * (math.cos(2 * lon) ** 2)
            
            ax = anther_w * math.cos(lat) * math.cos(lon) * lobe_factor
            ay = anther_l * math.cos(lat) * math.sin(lon)
            az = anther_h * math.sin(lat)
            
            v_pos = top_center + Vector((ax, ay, az))
            v = bm.verts.new(v_pos)
            ring.append(v)
        anther_grid.append(ring)
        
    anther_faces = []
    for i in range(n_lat):
        for j in range(n_lon):
            j_next = (j + 1) % n_lon
            v0 = anther_grid[i][j]
            v1 = anther_grid[i][j_next]
            v2 = anther_grid[i+1][j_next]
            v3 = anther_grid[i+1][j]
            f = bm.faces.new((v0, v1, v2, v3))
            anther_faces.append(f)
            
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    
    for f in filament_faces:
        f.material_index = 0
    for f in anther_faces:
        f.material_index = 1
        
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    
    obj = bpy.data.objects.new(name, mesh)
    obj.data.materials.append(mat_filament)
    obj.data.materials.append(mat_anther)
    return obj

def create_center_receptacle(mat_receptacle):
    bm = bmesh.new()
    
    bmesh.ops.create_uvsphere(bm, u_segments=16, v_segments=12, radius=0.35)
    for v in bm.verts:
        v.co.z = v.co.z * 0.55 - 0.12
        v.co.x *= 1.1
        v.co.y *= 1.1
        
    p_verts = []
    n_seg = 8
    for i in range(n_seg + 1):
        t = i / n_seg
        z = 0.0 + t * 0.42
        r = 0.045 * (1.0 - 0.4 * t)
        ring = []
        for j in range(8):
            ang = 2 * math.pi * j / 8
            v = bm.verts.new((r * math.cos(ang), r * math.sin(ang), z))
            ring.append(v)
        p_verts.append(ring)
        
    for i in range(n_seg):
        for j in range(8):
            j_n = (j + 1) % 8
            bm.faces.new((p_verts[i][j], p_verts[i][j_n], p_verts[i+1][j_n], p_verts[i+1][j]))
            
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    mesh = bpy.data.meshes.new("Receptacle")
    bm.to_mesh(mesh)
    bm.free()
    
    obj = bpy.data.objects.new("Receptacle", mesh)
    obj.data.materials.append(mat_receptacle)
    return obj

def create_stem(mat_sepal):
    bm = bmesh.new()
    
    n_seg = 12
    n_circ = 12
    stem_verts = []
    
    z_start = -0.20
    z_end = -0.85
    
    for i in range(n_seg + 1):
        t = i / n_seg
        z = z_start + t * (z_end - z_start)
        x_off = -0.07 * (t ** 1.5)
        y_off = 0.03 * (t ** 1.2)
        r = 0.11 * (1.0 - 0.25 * t)
        
        ring = []
        for j in range(n_circ):
            ang = 2 * math.pi * j / n_circ
            vx = x_off + r * math.cos(ang)
            vy = y_off + r * math.sin(ang)
            vz = z
            v = bm.verts.new((vx, vy, vz))
            ring.append(v)
        stem_verts.append(ring)
        
    for i in range(n_seg):
        for j in range(n_circ):
            j_n = (j + 1) % n_circ
            bm.faces.new((stem_verts[i][j], stem_verts[i][j_n], stem_verts[i+1][j_n], stem_verts[i+1][j]))
            
    bm.faces.new(stem_verts[-1][::-1])
    
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    mesh = bpy.data.meshes.new("Stem")
    bm.to_mesh(mesh)
    bm.free()
    
    obj = bpy.data.objects.new("Stem", mesh)
    obj.data.materials.append(mat_sepal)
    return obj

def build_flower_bloom():
    clear_scene()
    random.seed(42)
    
    mat_petal_inner = create_material("PetalInner", (0.52, 0.76, 0.96, 1.0), roughness=0.3)
    mat_petal = create_material("PetalOuter", (0.42, 0.68, 0.93, 1.0), roughness=0.35)
    mat_sepal = create_material("SepalDarkGreen", (0.10, 0.32, 0.08, 1.0), roughness=0.45)
    mat_stamen_filament = create_material("StamenFilament", (0.75, 0.85, 0.80, 1.0), roughness=0.3)
    mat_anther = create_material("AntherBrown", (0.35, 0.18, 0.06, 1.0), roughness=0.6)
    mat_receptacle = create_material("ReceptacleGreen", (0.18, 0.44, 0.15, 1.0), roughness=0.4)
    
    all_objs = []
    
    stem_obj = create_stem(mat_sepal)
    bpy.context.collection.objects.link(stem_obj)
    all_objs.append(stem_obj)
    
    rec_obj = create_center_receptacle(mat_receptacle)
    bpy.context.collection.objects.link(rec_obj)
    all_objs.append(rec_obj)
    
    stamen_rings = [
        (10, 0.11, 0.55, 8.0,  0.0),
        (14, 0.20, 0.50, 18.0, 0.2),
        (16, 0.29, 0.45, 28.0, 0.4),
    ]
    
    for ring_idx, (count, r, h, tilt, rot_off) in enumerate(stamen_rings):
        for k in range(count):
            theta = (2 * math.pi * k / count) + rot_off
            bend = 0.05 + random.uniform(-0.01, 0.02)
            stamen_obj = create_stamen_mesh(
                f"Stamen_{ring_idx}_{k}",
                mat_stamen_filament,
                mat_anther,
                height=h + random.uniform(-0.03, 0.03),
                bend=bend,
                filament_rad=0.013
            )
            bpy.context.collection.objects.link(stamen_obj)
            
            tilt_rad = math.radians(tilt + random.uniform(-2.0, 2.0))
            rot_z = theta + math.radians(random.uniform(-1.5, 1.5))
            
            mat_tilt = Matrix.Rotation(tilt_rad, 4, 'Y')
            mat_rot = Matrix.Rotation(rot_z, 4, 'Z')
            mat_trans = Matrix.Translation((r * math.cos(theta), r * math.sin(theta), 0.02))
            
            stamen_obj.matrix_world = mat_trans @ mat_rot @ mat_tilt
            all_objs.append(stamen_obj)
            
    sepal_mesh_base = create_sepal_mesh("SepalBase", length=1.1, width=0.45, thickness=0.025)
    sepal_count, sepal_r, sepal_pitch_deg, sepal_z_off = 6, 0.45, -12.0, -0.20
    for k in range(sepal_count):
        theta = 2 * math.pi * k / sepal_count
        sep_obj = bpy.data.objects.new(f"Sepal_{k}", sepal_mesh_base)
        sep_obj.data.materials.append(mat_sepal)
        bpy.context.collection.objects.link(sep_obj)
        
        pitch_rad = math.radians(sepal_pitch_deg + random.uniform(-2.0, 2.0))
        rot_z = theta + math.radians(random.uniform(-1.0, 1.0))
        
        mat_pitch = Matrix.Rotation(pitch_rad, 4, 'X')
        mat_rot = Matrix.Rotation(rot_z, 4, 'Z')
        mat_trans = Matrix.Translation((sepal_r * math.cos(theta), sepal_r * math.sin(theta), sepal_z_off))
        
        sep_obj.matrix_world = mat_trans @ mat_rot @ mat_pitch
        all_objs.append(sep_obj)
        
    petal_layers = [
        ("Inner",  5, 1.35, 0.85, 0.28, 0.45, 0.04, 0.16, 68.0,  0.04, 0.00,        mat_petal_inner),
        ("MidIn",  6, 1.65, 1.05, 0.24, 0.38, 0.07, 0.32, 52.0,  0.00, math.pi / 6, mat_petal),
        ("MidOut", 7, 1.95, 1.25, 0.20, 0.30, 0.09, 0.50, 38.0, -0.06, math.pi / 7, mat_petal),
        ("Outer",  8, 2.20, 1.40, 0.16, 0.22, 0.12, 0.68, 25.0, -0.12, 0.20,        mat_petal),
    ]
    
    for layer_idx, (layer_name, count, p_len, p_wid, camber, curve, ruffle, r, pitch_deg, z_off, rot_off, mat) in enumerate(petal_layers):
        petal_mesh_base = create_petal_mesh(
            f"PetalMesh_{layer_idx}",
            length=p_len,
            width=p_wid,
            camber=camber,
            curve_up=curve,
            ruffle=ruffle,
            thickness=0.022
        )
        
        for k in range(count):
            theta = (2 * math.pi * k / count) + rot_off
            p_obj = bpy.data.objects.new(f"Petal_{layer_name}_{k}", petal_mesh_base)
            p_obj.data.materials.append(mat)
            bpy.context.collection.objects.link(p_obj)
            
            pitch_rad = math.radians(pitch_deg + random.uniform(-2.5, 2.5))
            rot_z = theta + math.radians(random.uniform(-2.0, 2.0))
            roll_rad = math.radians(random.uniform(-3.0, 3.0))
            scale_f = random.uniform(0.96, 1.04)
            
            mat_scale = Matrix.Scale(scale_f, 4)
            mat_roll = Matrix.Rotation(roll_rad, 4, 'Y')
            mat_pitch = Matrix.Rotation(pitch_rad, 4, 'X')
            mat_rot = Matrix.Rotation(rot_z, 4, 'Z')
            mat_trans = Matrix.Translation((
                r * math.cos(theta),
                r * math.sin(theta),
                z_off + random.uniform(-0.01, 0.01)
            ))
            
            p_obj.matrix_world = mat_trans @ mat_rot @ mat_pitch @ mat_roll @ mat_scale
            all_objs.append(p_obj)
            
    bpy.ops.object.select_all(action='DESELECT')
    for obj in all_objs:
        obj.select_set(True)
        
    main_obj = all_objs[0]
    bpy.context.view_layer.objects.active = main_obj
    bpy.ops.object.join()
    
    main_obj.name = "Flower_Bloom"
    
    subsurf = main_obj.modifiers.new(name="Subsurf", type='SUBSURF')
    subsurf.levels = 1
    subsurf.render_levels = 1
    
    bpy.ops.object.shade_smooth()

build_flower_bloom()
