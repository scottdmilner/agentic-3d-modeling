import bpy
import bmesh
import math
import random
from mathutils import Vector, Matrix, Quaternion

def add_hair_strand(bm, start_pos, direction, length=0.18, r_base=0.007, r_tip=0.002, segments=4):
    """Generates a small tapered curved strand (style / hair) in bmesh."""
    bend = Vector((random.uniform(-0.25, 0.25), random.uniform(-0.25, 0.25), random.uniform(-0.25, 0.25)))
    prev_ring = None
    
    for s in range(segments + 1):
        t = s / segments
        pos = start_pos + direction * (length * t) + bend * (length * (t ** 2) * 0.5)
        r = r_base * (1.0 - t * 0.85) if s < segments else r_tip
        
        tangent = (direction + bend * t).normalized()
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
    # Glossy deep dark purple-black drupelet material
    mat_drupelet = bpy.data.materials.new(name="Drupelet_Mat")
    mat_drupelet.use_nodes = True
    nodes_d = mat_drupelet.node_tree.nodes
    bsdf_d = nodes_d.get("Principled BSDF")
    if bsdf_d:
        bsdf_d.inputs["Base Color"].default_value = (0.008, 0.002, 0.012, 1.0)
        bsdf_d.inputs["Roughness"].default_value = 0.05
        if "Specular IOR Level" in bsdf_d.inputs:
            bsdf_d.inputs["Specular IOR Level"].default_value = 0.85
        elif "Specular" in bsdf_d.inputs:
            bsdf_d.inputs["Specular"].default_value = 0.85
        
        if "Coat Weight" in bsdf_d.inputs:
            bsdf_d.inputs["Coat Weight"].default_value = 1.0
            if "Coat Roughness" in bsdf_d.inputs:
                bsdf_d.inputs["Coat Roughness"].default_value = 0.02
        elif "Clearcoat" in bsdf_d.inputs:
            bsdf_d.inputs["Clearcoat"].default_value = 1.0
            
        if "Subsurface Weight" in bsdf_d.inputs:
            bsdf_d.inputs["Subsurface Weight"].default_value = 0.06
            if "Subsurface Color" in bsdf_d.inputs:
                bsdf_d.inputs["Subsurface Color"].default_value = (0.3, 0.01, 0.05, 1.0)

    # Pale green stem & calyx material
    mat_stem = bpy.data.materials.new(name="Stem_Mat")
    mat_stem.use_nodes = True
    nodes_s = mat_stem.node_tree.nodes
    bsdf_s = nodes_s.get("Principled BSDF")
    if bsdf_s:
        bsdf_s.inputs["Base Color"].default_value = (0.14, 0.24, 0.07, 1.0)
        bsdf_s.inputs["Roughness"].default_value = 0.45
        if "Subsurface Weight" in bsdf_s.inputs:
            bsdf_s.inputs["Subsurface Weight"].default_value = 0.08
            if "Subsurface Color" in bsdf_s.inputs:
                bsdf_s.inputs["Subsurface Color"].default_value = (0.2, 0.3, 0.05, 1.0)

    # Dried style/hair material
    mat_hair = bpy.data.materials.new(name="Hair_Mat")
    mat_hair.use_nodes = True
    nodes_h = mat_hair.node_tree.nodes
    bsdf_h = nodes_h.get("Principled BSDF")
    if bsdf_h:
        bsdf_h.inputs["Base Color"].default_value = (0.22, 0.08, 0.05, 1.0)
        bsdf_h.inputs["Roughness"].default_value = 0.7

    # 3. Create Drupelet Body Mesh & Inner Receptacle Core
    bm_body = bmesh.new()

    # Inner core to prevent light passing through center gaps
    bm_core = bmesh.new()
    bmesh.ops.create_uvsphere(bm_core, u_segments=16, v_segments=12, radius=1.0)
    for v in bm_core.verts:
        v.co.x *= 0.52
        v.co.y *= 0.52
        v.co.z *= 0.85
        v.co.z -= 0.05
    bm_core.to_mesh(bpy.data.meshes.new("core_tmp"))
    bm_body.from_mesh(bpy.data.meshes.get("core_tmp"))
    bpy.data.meshes.remove(bpy.data.meshes.get("core_tmp"))
    bm_core.free()

    # Generate Fibonacci Golden Spiral distribution on berry surface
    num_drupelets = 175
    drupelet_centers = []
    drupelet_normals = []
    drupelet_radii = []

    golden_angle = math.pi * (3.0 - math.sqrt(5.0))

    for i in range(num_drupelets):
        t = i / (num_drupelets - 1)
        z = -1.1 + t * 2.1
        nz = (z + 1.1) / 2.1
        
        r_factor = math.sin(math.pi * (nz ** 0.62)) * (1.0 + 0.05 * math.sin(3 * math.pi * nz))
        radius = 0.82 * r_factor
        
        theta = i * golden_angle
        x = radius * math.cos(theta) + random.uniform(-0.015, 0.015)
        y = radius * math.sin(theta) + random.uniform(-0.015, 0.015)
        z += random.uniform(-0.015, 0.015)

        d_rad = (0.185 + 0.045 * math.sin(math.pi * nz)) * random.uniform(0.95, 1.08)
        norm = Vector((x, y, z * 0.55)).normalized()
        pos = Vector((x, y, z)) + norm * (d_rad * 0.25)
        
        drupelet_centers.append(pos)
        drupelet_normals.append(norm)
        drupelet_radii.append(d_rad)

    bm_hairs = bmesh.new()

    # Construct individual drupelets
    z_axis = Vector((0, 0, 1))
    for pos, norm, r in zip(drupelet_centers, drupelet_normals, drupelet_radii):
        bm_d = bmesh.new()
        bmesh.ops.create_uvsphere(bm_d, u_segments=12, v_segments=10, radius=r)
        
        rot_q = z_axis.rotation_difference(norm)
        rot_m = rot_q.to_matrix().to_4x4()
        
        for v in bm_d.verts:
            v.co.x *= 0.94
            v.co.y *= 0.94
            v.co.z *= 1.15
            if v.co.z > 0:
                v.co.z += (v.co.z / r) ** 2 * 0.04 * r

        bm_d.transform(rot_m)
        bmesh.ops.translate(bm_d, vec=pos, verts=bm_d.verts)
        
        bm_d.to_mesh(bpy.data.meshes.new("d_tmp"))
        bm_body.from_mesh(bpy.data.meshes.get("d_tmp"))
        bpy.data.meshes.remove(bpy.data.meshes.get("d_tmp"))
        bm_d.free()

        # Add fine hair-like style structure at apex of drupelet
        hair_start = pos + norm * (r * 1.12)
        hair_dir = (norm + Vector((random.uniform(-0.35, 0.35), 
                                   random.uniform(-0.35, 0.35), 
                                   random.uniform(-0.2, 0.3)))).normalized()
        hair_len = random.uniform(0.14, 0.22)
        add_hair_strand(bm_hairs, hair_start, hair_dir, length=hair_len, r_base=0.007, r_tip=0.002, segments=4)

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

    # 4. Create Stem & Calyx (Sepals) Mesh
    bm_stem = bmesh.new()
    num_sepals = 5
    top_z = 1.02

    for k in range(num_sepals):
        angle = k * (2.0 * math.pi / num_sepals) + random.uniform(-0.08, 0.08)
        dir_out = Vector((math.cos(angle), math.sin(angle), -0.35)).normalized()
        dir_side = Vector((-math.sin(angle), math.cos(angle), 0.0)).normalized()
        
        sepal_segments = 5
        prev_left, prev_right = None, None
        
        for s in range(sepal_segments + 1):
            st = s / sepal_segments
            dist = st * 0.55
            width = math.sin(math.pi * (st ** 0.5)) * 0.11 * (1.0 - st * 0.7)
            drop = (st ** 1.8) * 0.35
            
            center_pt = Vector((0, 0, top_z)) + dir_out * dist + Vector((0, 0, -drop))
            v_left = bm_stem.verts.new(center_pt + dir_side * width)
            v_right = bm_stem.verts.new(center_pt - dir_side * width)
            
            if prev_left and prev_right:
                bm_stem.faces.new([prev_left, v_left, v_right, prev_right])
                
            prev_left, prev_right = v_left, v_right

        sepal_tip = Vector((0, 0, top_z)) + dir_out * 0.55 + Vector((0, 0, -0.35))
        add_hair_strand(bm_stem, sepal_tip, dir_out, length=0.08, r_base=0.005, r_tip=0.001, segments=3)

    # Curved stem cylinder
    stem_curve_pts = [
        Vector((0.0, 0.0, top_z - 0.05)),
        Vector((0.02, 0.01, top_z + 0.3)),
        Vector((0.08, 0.05, top_z + 0.7)),
        Vector((0.18, 0.12, top_z + 1.1))
    ]
    
    stem_rings = 16
    prev_ring_verts = None
    
    for r in range(stem_rings + 1):
        t = r / stem_rings
        p = ((1-t)**3)*stem_curve_pts[0] + 3*((1-t)**2)*t*stem_curve_pts[1] + 3*(1-t)*(t**2)*stem_curve_pts[2] + (t**3)*stem_curve_pts[3]
        
        radius = 0.09 * (1.0 - 0.35 * t)
        if r < 2:
            radius *= 1.3
            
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

    # 5. Parent all objects to a single root Empty at origin
    parent_empty = bpy.data.objects.new("Blackberry", None)
    bpy.context.collection.objects.link(parent_empty)
    obj_body.parent = parent_empty
    obj_hairs.parent = parent_empty
    obj_stem.parent = parent_empty

build_blackberry()