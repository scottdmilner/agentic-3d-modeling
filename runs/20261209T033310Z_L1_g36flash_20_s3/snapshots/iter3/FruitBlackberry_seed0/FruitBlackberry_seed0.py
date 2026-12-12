import bpy
import bmesh
import math
import random
from mathutils import Vector, Matrix, Quaternion

def clear_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)

def create_materials():
    # 1. Glossy dark purple-black material for drupelets
    mat_drupe = bpy.data.materials.new(name="Blackberry_Drupelet")
    mat_drupe.use_nodes = True
    bsdf_drupe = mat_drupe.node_tree.nodes.get("Principled BSDF")
    
    bsdf_drupe.inputs["Base Color"].default_value = (0.006, 0.001, 0.010, 1.0)
    bsdf_drupe.inputs["Roughness"].default_value = 0.05
    
    if "IOR" in bsdf_drupe.inputs:
        bsdf_drupe.inputs["IOR"].default_value = 1.48
    if "Specular IOR Level" in bsdf_drupe.inputs:
        bsdf_drupe.inputs["Specular IOR Level"].default_value = 0.85
    if "Subsurface Weight" in bsdf_drupe.inputs:
        bsdf_drupe.inputs["Subsurface Weight"].default_value = 0.15
    if "Subsurface Color" in bsdf_drupe.inputs:
        bsdf_drupe.inputs["Subsurface Color"].default_value = (0.12, 0.004, 0.02, 1.0)

    # 2. Pale green material for stem and calyx (sepals)
    mat_stem = bpy.data.materials.new(name="Blackberry_Stem")
    mat_stem.use_nodes = True
    bsdf_stem = mat_stem.node_tree.nodes.get("Principled BSDF")
    bsdf_stem.inputs["Base Color"].default_value = (0.13, 0.24, 0.07, 1.0)
    bsdf_stem.inputs["Roughness"].default_value = 0.45
    if "Subsurface Weight" in bsdf_stem.inputs:
        bsdf_stem.inputs["Subsurface Weight"].default_value = 0.15
    if "Subsurface Color" in bsdf_stem.inputs:
        bsdf_stem.inputs["Subsurface Color"].default_value = (0.16, 0.30, 0.09, 1.0)

    # 3. Fine hair/style material (dry brownish-green)
    mat_hair = bpy.data.materials.new(name="Blackberry_Hair")
    mat_hair.use_nodes = True
    bsdf_hair = mat_hair.node_tree.nodes.get("Principled BSDF")
    bsdf_hair.inputs["Base Color"].default_value = (0.28, 0.22, 0.14, 1.0)
    bsdf_hair.inputs["Roughness"].default_value = 0.70

    return mat_drupe, mat_stem, mat_hair

def create_curved_hair_bm(radius_base=0.003, radius_tip=0.0005, length=0.08, segments=5, sides=6):
    """Creates a thin, slightly curved hair mesh with base at origin z=0 extending upward."""
    bm = bmesh.new()
    rings = []
    for i in range(segments + 1):
        t = i / segments
        r = radius_base * (1.0 - t) + radius_tip * t
        z = t * length
        # Subtle organic curve along length
        x_off = 0.008 * (t ** 1.5)
        y_off = 0.003 * (t ** 1.2)
        
        ring = []
        for s in range(sides):
            angle = s * (2.0 * math.pi / sides)
            vx = x_off + r * math.cos(angle)
            vy = y_off + r * math.sin(angle)
            vz = z
            ring.append(bm.verts.new((vx, vy, vz)))
        rings.append(ring)
        
    for i in range(segments):
        r1, r2 = rings[i], rings[i+1]
        for s in range(sides):
            bm.faces.new([r1[s], r1[(s+1)%sides], r2[(s+1)%sides], r2[s]])
            
    bm.faces.new(reversed(rings[-1]))
    return bm

def generate_blackberry():
    clear_scene()
    random.seed(42)

    bm_main = bmesh.new()

    # -----------------------------------------------------------------
    # Master Drupelet Template
    # -----------------------------------------------------------------
    bm_drupe = bmesh.new()
    base_drupe_radius = 0.165
    bmesh.ops.create_uvsphere(bm_drupe, u_segments=14, v_segments=10, radius=base_drupe_radius)
    
    # Shape deformation for organic drupelet
    for v in bm_drupe.verts:
        z_norm = v.co.z / base_drupe_radius
        if z_norm > 0.2:
            r_xy = math.sqrt(v.co.x**2 + v.co.y**2)
            indent = 0.025 * max(0.0, 1.0 - (r_xy / (base_drupe_radius * 0.8))**2)
            v.co.z -= indent
        side_bulge = 1.0 + 0.06 * math.cos(z_norm * math.pi * 0.5)
        v.co.x *= side_bulge
        v.co.y *= side_bulge
        v.co.z *= 0.95

    # -----------------------------------------------------------------
    # Master Hair Templates
    # -----------------------------------------------------------------
    bm_hair_main = create_curved_hair_bm(radius_base=0.0035, radius_tip=0.0006, length=0.11, segments=5)
    bm_hair_side = create_curved_hair_bm(radius_base=0.0028, radius_tip=0.0005, length=0.08, segments=4)

    # -----------------------------------------------------------------
    # Cluster Layout (Fibonacci Spiral on Ovoid Surface)
    # -----------------------------------------------------------------
    N = 160  # Balanced count for snug fit
    Z_MIN, Z_MAX = -1.25, 0.90
    HEIGHT = Z_MAX - Z_MIN
    R_MAX = 0.88
    golden_angle = math.pi * (3.0 - math.sqrt(5.0))

    drupe_data = []

    for i in range(N):
        t = (i + 0.5) / N
        z = Z_MIN + t * HEIGHT
        
        # Smooth tapered ovoid profile
        zn = (z - (Z_MIN + HEIGHT * 0.42)) / (HEIGHT * 0.58)
        zn = max(-1.0, min(1.0, zn))
        r = R_MAX * math.sqrt(max(0.0, 1.0 - zn**2)) * (1.0 - 0.13 * zn)
        
        theta = i * golden_angle
        
        x = r * math.cos(theta) + random.uniform(-0.01, 0.01)
        y = r * math.sin(theta) + random.uniform(-0.01, 0.01)
        z_pos = z + random.uniform(-0.008, 0.008)
        
        # Vector along surface normal
        dz = 0.01
        zn_n = ((z + dz) - (Z_MIN + HEIGHT * 0.42)) / (HEIGHT * 0.58)
        zn_n = max(-1.0, min(1.0, zn_n))
        r_n = R_MAX * math.sqrt(max(0.0, 1.0 - zn_n**2)) * (1.0 - 0.13 * zn_n)
        dr_dz = (r_n - r) / dz
        
        norm = Vector((math.cos(theta), math.sin(theta), -dr_dz)).normalized()
        pos = Vector((x, y, z_pos))
        
        scale = (0.82 + 0.30 * (r / R_MAX)) * random.uniform(0.95, 1.05)
        drupe_data.append((pos, norm, scale))

        # Position and rotate drupelet
        up = Vector((0, 0, 1))
        rot_q = up.rotation_difference(norm)
        rand_twist = Quaternion(norm, random.uniform(0, 2 * math.pi))
        rot_q = rand_twist @ rot_q
        
        mat_trans = Matrix.Translation(pos)
        mat_rot = rot_q.to_matrix().to_4x4()
        mat_scale = Matrix.Scale(scale, 4, Vector((1, 0, 0))) @ \
                    Matrix.Scale(scale, 4, Vector((0, 1, 0))) @ \
                    Matrix.Scale(scale * 1.03, 4, Vector((0, 0, 1)))
        
        mat_final = mat_trans @ mat_rot @ mat_scale
        
        bm_curr = bm_drupe.copy()
        bm_curr.transform(mat_final)
        for f in bm_curr.faces:
            f.material_index = 0
            
        bm_curr.to_mesh(bpy.data.meshes.new("t_d"))
        bm_main.from_mesh(bpy.data.meshes["t_d"])
        bpy.data.meshes.remove(bpy.data.meshes["t_d"])
        bm_curr.free()

        r_eff = base_drupe_radius * scale

        # 1. Primary style hair anchored deep inside the drupelet body (0.35 * r_eff)
        # Deep anchoring guarantees physical intersection with the drupelet surface.
        if random.random() < 0.75:
            hair_base_pos = pos + norm * (r_eff * 0.35)
            splay_axis = Vector((random.uniform(-1, 1), random.uniform(-1, 1), random.uniform(-1, 1))).normalized()
            splay_q = Quaternion(splay_axis, random.uniform(0, 0.18))
            hair_rot = splay_q @ up.rotation_difference(norm)
            
            h_scale = scale * random.uniform(0.85, 1.15)
            mat_h = Matrix.Translation(hair_base_pos) @ hair_rot.to_matrix().to_4x4() @ Matrix.Scale(h_scale, 4)
            
            bm_h = bm_hair_main.copy()
            bm_h.transform(mat_h)
            for f in bm_h.faces:
                f.material_index = 2
                
            bm_h.to_mesh(bpy.data.meshes.new("t_h"))
            bm_main.from_mesh(bpy.data.meshes["t_h"])
            bpy.data.meshes.remove(bpy.data.meshes["t_h"])
            bm_h.free()

        # 2. Secondary fine inter-drupelet hair angled towards drupelet edges
        # Base is anchored inside the parent drupelet so it CANNOT float.
        if random.random() < 0.45:
            side_dir = (norm + Vector((random.uniform(-0.8, 0.8), random.uniform(-0.8, 0.8), random.uniform(-0.5, 0.5)))).normalized()
            side_base_pos = pos + norm * (r_eff * 0.30)
            side_rot = Quaternion(Vector((random.uniform(-1, 1), random.uniform(-1, 1), random.uniform(-1, 1))).normalized(), random.uniform(0.1, 0.3)) @ up.rotation_difference(side_dir)
            
            sh_scale = scale * random.uniform(0.75, 1.05)
            mat_sh = Matrix.Translation(side_base_pos) @ side_rot.to_matrix().to_4x4() @ Matrix.Scale(sh_scale, 4)
            
            bm_sh = bm_hair_side.copy()
            bm_sh.transform(mat_sh)
            for f in bm_sh.faces:
                f.material_index = 2
                
            bm_sh.to_mesh(bpy.data.meshes.new("t_sh"))
            bm_main.from_mesh(bpy.data.meshes["t_sh"])
            bpy.data.meshes.remove(bpy.data.meshes["t_sh"])
            bm_sh.free()

    bm_drupe.free()
    bm_hair_main.free()
    bm_hair_side.free()

    # -----------------------------------------------------------------
    # Sepals (Calyx Star at Top Base of Stem)
    # -----------------------------------------------------------------
    top_z = Z_MAX - 0.06
    num_sepals = 5
    
    for k in range(num_sepals):
        angle = k * (2 * math.pi / num_sepals) + random.uniform(-0.06, 0.06)
        
        bm_sepal = bmesh.new()
        x_segs, y_segs = 4, 8
        grid_verts = []
        for j in range(y_segs + 1):
            row = []
            y_norm = j / y_segs
            w = math.sin(y_norm * math.pi) if y_norm < 0.65 else (1.0 - y_norm) / 0.35
            width = w * 0.17
            length = y_norm * 0.52
            z_bend = -0.18 * (y_norm ** 1.6)
            
            for m in range(x_segs + 1):
                x_norm = (m / x_segs) - 0.5
                x = x_norm * width
                y = length
                z = z_bend + 0.010 * math.sin(x_norm * math.pi * 2)
                row.append(bm_sepal.verts.new((x, y, z)))
            grid_verts.append(row)
            
        for j in range(y_segs):
            for m in range(x_segs):
                bm_sepal.faces.new([grid_verts[j][m], grid_verts[j][m+1], grid_verts[j+1][m+1], grid_verts[j+1][m]])
                
        bmesh.ops.solidify(bm_sepal, geom=bm_sepal.faces[:], thickness=0.012)
        
        rot_tilt = Matrix.Rotation(math.radians(16 + random.uniform(-4, 4)), 4, 'X')
        align_rot = Matrix.Rotation(angle - math.pi/2, 4, 'Z')
        trans = Matrix.Translation(Vector((0.05 * math.cos(angle), 0.05 * math.sin(angle), top_z)))
        
        bm_sepal.transform(trans @ align_rot @ rot_tilt)
        for f in bm_sepal.faces:
            f.material_index = 1
            
        bm_sepal.to_mesh(bpy.data.meshes.new("t_sep"))
        bm_main.from_mesh(bpy.data.meshes["t_sep"])
        bpy.data.meshes.remove(bpy.data.meshes["t_sep"])
        bm_sepal.free()

    # -----------------------------------------------------------------
    # Receptacle Core Node & Pale Green Stem
    # -----------------------------------------------------------------
    bm_collar = bmesh.new()
    bmesh.ops.create_cone(bm_collar, cap_ends=True, segments=12, radius1=0.12, radius2=0.07, depth=0.14)
    bm_collar.transform(Matrix.Translation(Vector((0, 0, top_z + 0.03))))
    for f in bm_collar.faces:
        f.material_index = 1
    bm_collar.to_mesh(bpy.data.meshes.new("t_col"))
    bm_main.from_mesh(bpy.data.meshes["t_col"])
    bpy.data.meshes.remove(bpy.data.meshes["t_col"])
    bm_collar.free()

    # Curved stem geometry
    bm_stem = bmesh.new()
    stem_steps = 16
    radius_start, radius_end = 0.058, 0.038
    stem_rings = []
    
    for s in range(stem_steps + 1):
        t = s / stem_steps
        sx = 0.15 * (t ** 1.4)
        sy = 0.06 * math.sin(t * math.pi)
        sz = top_z + 0.08 + t * 0.85
        center = Vector((sx, sy, sz))
        
        dt = 0.01
        sx_n = 0.15 * ((t+dt) ** 1.4)
        sy_n = 0.06 * math.sin((t+dt) * math.pi)
        sz_n = top_z + 0.08 + (t+dt) * 0.85
        tangent = (Vector((sx_n, sy_n, sz_n)) - center).normalized()
        
        normal = Vector((-tangent.y, tangent.x, 0.0)).normalized()
        if normal.length < 1e-4:
            normal = Vector((1.0, 0.0, 0.0))
        binormal = tangent.cross(normal).normalized()
        
        r_curr = radius_start + (radius_end - radius_start) * t
        
        ring = []
        sides = 10
        for k in range(sides):
            ang = k * (2 * math.pi / sides)
            offset = (normal * math.cos(ang) + binormal * math.sin(ang)) * r_curr
            ring.append(bm_stem.verts.new(center + offset))
        stem_rings.append(ring)

    for s in range(stem_steps):
        r1, r2 = stem_rings[s], stem_rings[s+1]
        sides = len(r1)
        for k in range(sides):
            bm_stem.faces.new([r1[k], r1[(k+1)%sides], r2[(k+1)%sides], r2[k]])
            
    bm_stem.faces.new(reversed(stem_rings[-1]))
    for f in bm_stem.faces:
        f.material_index = 1
        
    bm_stem.to_mesh(bpy.data.meshes.new("t_st"))
    bm_main.from_mesh(bpy.data.meshes["t_st"])
    bpy.data.meshes.remove(bpy.data.meshes["t_st"])
    bm_stem.free()

    # -----------------------------------------------------------------
    # Final Object Creation & Material Assignment
    # -----------------------------------------------------------------
    final_mesh = bpy.data.meshes.new("Blackberry_Mesh")
    bm_main.to_mesh(final_mesh)
    bm_main.free()

    blackberry_obj = bpy.data.objects.new("Blackberry", final_mesh)
    bpy.context.collection.objects.link(blackberry_obj)

    mat_drupe, mat_stem, mat_hair = create_materials()
    blackberry_obj.data.materials.append(mat_drupe)
    blackberry_obj.data.materials.append(mat_stem)
    blackberry_obj.data.materials.append(mat_hair)

    # Enable smooth shading for smooth organic appearance
    for poly in final_mesh.polygons:
        poly.use_smooth = True

    # Subdivision surface modifier for smooth drupelets
    subsurf = blackberry_obj.modifiers.new(name="Subdivision", type='SUBSURF')
    subsurf.levels = 1
    subsurf.render_levels = 2

    blackberry_obj.location = (0, 0, 0)
    
    return blackberry_obj

generate_blackberry()