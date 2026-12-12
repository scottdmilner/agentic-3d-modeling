import bpy
import bmesh
import math
import random
from mathutils import Vector, Matrix, Quaternion

def add_hair_strand(bm, start_pos, direction, length=0.08, r_base=0.002, r_tip=0.0004, segments=4):
    """Generates a very fine, short, curved hair/style strand in bmesh."""
    # Add random bend/curl so hairs lie closer to fruit surface rather than spiking straight out
    bend = Vector((random.uniform(-0.6, 0.6), random.uniform(-0.6, 0.6), random.uniform(-0.5, 0.2)))
    prev_ring = None
    
    for s in range(segments + 1):
        t = s / segments
        pos = start_pos + direction * (length * t) + bend * (length * (t ** 2) * 0.6)
        r = r_base * (1.0 - t * 0.8) if s < segments else r_tip
        
        tangent = (direction + bend * t * 1.2).normalized()
        up = Vector((0, 0, 1)) if abs(tangent.z) < 0.9 else Vector((1, 0, 0))
        side = tangent.cross(up).normalized()
        up = side.cross(tangent).normalized()
        
        ring_verts = []
        for a in range(4):
            angle = a * math.pi / 2.0
            offset = (side * math.cos(angle) + up * math.sin(angle)) * r
            v = bm.verts.new(pos + offset)
            ring_verts.append(v)
            
        if prev_ring:
            for a in range(4):
                a_next = (a + 1) % 4
                bm.faces.new([prev_ring[a], prev_ring[a_next], ring_verts[a_next], ring_verts[a]])
                
        prev_ring = ring_verts
        
    if prev_ring:
        bm.faces.new(prev_ring)

def add_sepal(bm_stem, angle, top_z):
    """Generates a solid 3D leafy star sepal (calyx leaf) draping over top of fruit."""
    num_pts = 6
    spine = []
    widths = []
    rot_m = Matrix.Rotation(angle, 4, 'Z')
    
    for s in range(num_pts):
        st = s / (num_pts - 1)
        dist = 0.03 + st * 0.38
        # Drop down outward to hug top drupelets
        drop = (st ** 1.4) * 0.22 - 0.03 * math.sin(math.pi * st)
        # Leaf width profile (wide base/mid, sharp tip)
        w = math.sin(math.pi * (st ** 0.55)) * 0.10 * (1.0 - st * 0.88)
        
        pos_center = Vector((dist, 0, top_z - drop))
        spine.append(pos_center)
        widths.append(w)
        
    thick = 0.014
    top_verts = []
    bot_verts = []
    
    for s in range(num_pts):
        st = s / (num_pts - 1)
        p = spine[s]
        w = widths[s]
        t_curr = thick * (1.0 - st * 0.75)
        
        v_top_l = rot_m @ (p + Vector((0, w, t_curr * 0.5)))
        v_top_r = rot_m @ (p + Vector((0, -w, t_curr * 0.5)))
        v_bot_l = rot_m @ (p + Vector((0, w, -t_curr * 0.5)))
        v_bot_r = rot_m @ (p + Vector((0, -w, -t_curr * 0.5)))
        
        top_verts.append((bm_stem.verts.new(v_top_l), bm_stem.verts.new(v_top_r)))
        bot_verts.append((bm_stem.verts.new(v_bot_l), bm_stem.verts.new(v_bot_r)))
        
    for s in range(num_pts - 1):
        tl1, tr1 = top_verts[s]
        tl2, tr2 = top_verts[s+1]
        bl1, br1 = bot_verts[s]
        bl2, br2 = bot_verts[s+1]
        
        bm_stem.faces.new([tl1, tl2, tr2, tr1])
        bm_stem.faces.new([bl1, br1, br2, bl2])
        bm_stem.faces.new([tl1, bl1, bl2, tl2])
        bm_stem.faces.new([tr1, tr2, br2, br1])
        
    tl0, tr0 = top_verts[0]
    bl0, br0 = bot_verts[0]
    bm_stem.faces.new([tl0, tr0, br0, bl0])
    
    tle, tre = top_verts[-1]
    ble, bre = bot_verts[-1]
    bm_stem.faces.new([tle, ble, bre, tre])

def build_blackberry():
    # 1. Clear existing scene geometry and materials
    for obj in list(bpy.data.objects):
        bpy.data.objects.remove(obj, do_unlink=True)
    for mat in list(bpy.data.materials):
        bpy.data.materials.remove(mat, do_unlink=True)
    for mesh in list(bpy.data.meshes):
        bpy.data.meshes.remove(mesh, do_unlink=True)

    random.seed(101)

    # 2. Materials Setup
    mat_drupelet = bpy.data.materials.new(name="Drupelet_Mat")
    mat_drupelet.use_nodes = True
    nodes_d = mat_drupelet.node_tree.nodes
    bsdf_d = nodes_d.get("Principled BSDF")
    if bsdf_d:
        bsdf_d.inputs["Base Color"].default_value = (0.008, 0.002, 0.012, 1.0)
        bsdf_d.inputs["Roughness"].default_value = 0.04
        if "Specular IOR Level" in bsdf_d.inputs:
            bsdf_d.inputs["Specular IOR Level"].default_value = 0.9
        elif "Specular" in bsdf_d.inputs:
            bsdf_d.inputs["Specular"].default_value = 0.9
        
        if "Coat Weight" in bsdf_d.inputs:
            bsdf_d.inputs["Coat Weight"].default_value = 1.0
            if "Coat Roughness" in bsdf_d.inputs:
                bsdf_d.inputs["Coat Roughness"].default_value = 0.02
        elif "Clearcoat" in bsdf_d.inputs:
            bsdf_d.inputs["Clearcoat"].default_value = 1.0

    mat_stem = bpy.data.materials.new(name="Stem_Mat")
    mat_stem.use_nodes = True
    nodes_s = mat_stem.node_tree.nodes
    bsdf_s = nodes_s.get("Principled BSDF")
    if bsdf_s:
        bsdf_s.inputs["Base Color"].default_value = (0.12, 0.22, 0.06, 1.0)
        bsdf_s.inputs["Roughness"].default_value = 0.45

    mat_hair = bpy.data.materials.new(name="Hair_Mat")
    mat_hair.use_nodes = True
    nodes_h = mat_hair.node_tree.nodes
    bsdf_h = nodes_h.get("Principled BSDF")
    if bsdf_h:
        bsdf_h.inputs["Base Color"].default_value = (0.25, 0.12, 0.08, 1.0)
        bsdf_h.inputs["Roughness"].default_value = 0.75

    # 3. Create Drupelet Body Mesh & Inner Receptacle Core
    bm_body = bmesh.new()

    # Inner core shape (oblong envelope)
    bm_core = bmesh.new()
    bmesh.ops.create_uvsphere(bm_core, u_segments=16, v_segments=12, radius=1.0)
    for v in bm_core.verts:
        v.co.x *= 0.52
        v.co.y *= 0.52
        v.co.z *= 0.92
    bm_core.to_mesh(bpy.data.meshes.new("core_tmp"))
    bm_body.from_mesh(bpy.data.meshes.get("core_tmp"))
    bpy.data.meshes.remove(bpy.data.meshes.get("core_tmp"))
    bm_core.free()

    # Fibonacci Golden Spiral distribution on smooth oblong envelope (rounded top and bottom)
    num_drupelets = 180
    drupelet_centers = []
    drupelet_normals = []
    drupelet_radii = []

    golden_angle = math.pi * (3.0 - math.sqrt(5.0))

    for i in range(num_drupelets):
        t = i / (num_drupelets - 1)
        # Oblong height profile from z = -1.05 to +1.05
        z = -1.05 + t * 2.10
        nz = t
        
        # Symmetrical rounded oblong profile: sin(pi * t)^0.48 gives smooth rounded top & bottom ends
        r_factor = math.sin(math.pi * nz) ** 0.48
        radius = 0.76 * r_factor
        
        theta = i * golden_angle
        x = radius * math.cos(theta) + random.uniform(-0.01, 0.01)
        y = radius * math.sin(theta) + random.uniform(-0.01, 0.01)
        z_pos = z + random.uniform(-0.01, 0.01)

        d_rad = (0.155 + 0.035 * math.sin(math.pi * nz)) * random.uniform(0.96, 1.04)
        norm = Vector((x, y, z_pos * 0.55)).normalized()
        pos = Vector((x, y, z_pos)) + norm * (d_rad * 0.22)
        
        drupelet_centers.append(pos)
        drupelet_normals.append(norm)
        drupelet_radii.append(d_rad)

    bm_hairs = bmesh.new()
    z_axis = Vector((0, 0, 1))

    # Construct individual packed drupelets
    for i, (pos, norm, r) in enumerate(zip(drupelet_centers, drupelet_normals, drupelet_radii)):
        bm_d = bmesh.new()
        bmesh.ops.create_uvsphere(bm_d, u_segments=12, v_segments=10, radius=r)
        
        rot_q = z_axis.rotation_difference(norm)
        rot_m = rot_q.to_matrix().to_4x4()
        
        for v in bm_d.verts:
            v.co.x *= 0.95
            v.co.y *= 0.95
            v.co.z *= 1.12
            if v.co.z > 0:
                v.co.z += (v.co.z / r) ** 2 * 0.03 * r

        bm_d.transform(rot_m)
        bmesh.ops.translate(bm_d, vec=pos, verts=bm_d.verts)
        
        bm_d.to_mesh(bpy.data.meshes.new("d_tmp"))
        bm_body.from_mesh(bpy.data.meshes.get("d_tmp"))
        bpy.data.meshes.remove(bpy.data.meshes.get("d_tmp"))
        bm_d.free()

        # Add fine, delicate style hair to ~35% of drupelets (preventing sea-urchin/prickly look)
        if random.random() < 0.35 and pos.z < 0.85:
            hair_start = pos + norm * (r * 1.05)
            hair_dir = (norm + Vector((random.uniform(-0.4, 0.4), 
                                       random.uniform(-0.4, 0.4), 
                                       random.uniform(-0.3, 0.1)))).normalized()
            hair_len = random.uniform(0.05, 0.09)
            add_hair_strand(bm_hairs, hair_start, hair_dir, length=hair_len, r_base=0.002, r_tip=0.0004, segments=4)

    for f in bm_body.faces:
        f.smooth = True

    mesh_body = bpy.data.meshes.new("Blackberry_Body_Mesh")
    bm_body.to_mesh(mesh_body)
    bm_body.free()

    obj_body = bpy.data.objects.new("Blackberry_Body", mesh_body)
    bpy.context.collection.objects.link(obj_body)
    obj_body.data.materials.append(mat_drupelet)

    for f in bm_hairs.faces:
        f.smooth = True

    mesh_hairs = bpy.data.meshes.new("Blackberry_Hairs_Mesh")
    bm_hairs.to_mesh(mesh_hairs)
    bm_hairs.free()

    obj_hairs = bpy.data.objects.new("Blackberry_Hairs", mesh_hairs)
    bpy.context.collection.objects.link(obj_hairs)
    obj_hairs.data.materials.append(mat_hair)

    # 4. Create Stem & Calyx (5-pointed Leafy Star Cap) Mesh
    bm_stem = bmesh.new()
    num_sepals = 5
    top_z = 0.98

    # Build 5 distinct leafy sepals surrounding stem junction
    for k in range(num_sepals):
        angle = k * (2.0 * math.pi / num_sepals) + random.uniform(-0.05, 0.05)
        add_sepal(bm_stem, angle, top_z)

    # Curved pale-green stem cylinder
    stem_curve_pts = [
        Vector((0.0, 0.0, top_z - 0.02)),
        Vector((0.02, 0.01, top_z + 0.25)),
        Vector((0.07, 0.05, top_z + 0.55)),
        Vector((0.16, 0.12, top_z + 0.90))
    ]
    
    stem_rings = 16
    prev_ring_verts = None
    
    for r in range(stem_rings + 1):
        t = r / stem_rings
        p = ((1-t)**3)*stem_curve_pts[0] + 3*((1-t)**2)*t*stem_curve_pts[1] + 3*(1-t)*(t**2)*stem_curve_pts[2] + (t**3)*stem_curve_pts[3]
        
        radius = 0.075 * (1.0 - 0.3 * t)
        if r < 2:
            radius *= 1.4  # Slightly flared base connecting to calyx
            
        if r < stem_rings:
            t_next = (r + 1) / stem_rings
            p_next = ((1-t_next)**3)*stem_curve_pts[0] + 3*((1-t_next)**2)*t_next*stem_curve_pts[1] + 3*(1-t_next)*(t_next**2)*stem_curve_pts[2] + (t_next**3)*stem_curve_pts[3]
            tangent = (p_next - p).normalized()
        else:
            tangent = (stem_curve_pts[3] - stem_curve_pts[2]).normalized()
            
        up = Vector((0, 0, 1)) if abs(tangent.z) < 0.9 else Vector((1, 0, 0))
        side = tangent.cross(up).normalized()
        up = side.cross(tangent).normalized()
        
        ring_verts = []
        segments = 10
        for a in range(segments):
            ang = a * (2.0 * math.pi / segments)
            r_noise = radius * (1.0 + 0.04 * math.sin(ang * 4.0))
            offset = (side * math.cos(ang) + up * math.sin(ang)) * r_noise
            v = bm_stem.verts.new(p + offset)
            ring_verts.append(v)
            
        if prev_ring_verts:
            for a in range(segments):
                a_next = (a + 1) % segments
                bm_stem.faces.new([prev_ring_verts[a], prev_ring_verts[a_next], ring_verts[a_next], ring_verts[a]])
                
        prev_ring_verts = ring_verts

    if prev_ring_verts:
        bm_stem.faces.new(prev_ring_verts)

    for f in bm_stem.faces:
        f.smooth = True

    mesh_stem = bpy.data.meshes.new("Blackberry_Stem_Mesh")
    bm_stem.to_mesh(mesh_stem)
    bm_stem.free()

    obj_stem = bpy.data.objects.new("Blackberry_Stem", mesh_stem)
    bpy.context.collection.objects.link(obj_stem)
    obj_stem.data.materials.append(mat_stem)

    # 5. Parent all components to root Empty at origin
    parent_empty = bpy.data.objects.new("Blackberry", None)
    bpy.context.collection.objects.link(parent_empty)
    obj_body.parent = parent_empty
    obj_hairs.parent = parent_empty
    obj_stem.parent = parent_empty

build_blackberry()