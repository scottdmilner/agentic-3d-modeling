import bpy
import bmesh
import math
from mathutils import Vector

def clear_scene():
    bpy.ops.object.select_all(action='SELECT')
    bpy.ops.object.delete(confirm=False)
    for mat in bpy.data.materials:
        bpy.data.materials.remove(mat)

def create_pink_material():
    mat = bpy.data.materials.new(name="BlushPinkFabric")
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs['Base Color'].default_value = (0.88, 0.58, 0.62, 1.0)
        bsdf.inputs['Roughness'].default_value = 0.65
    return mat

def create_dark_trim_material():
    mat = bpy.data.materials.new(name="DarkPatternedTrim")
    mat.use_nodes = True
    tree = mat.node_tree
    nodes = tree.nodes
    links = tree.links
    nodes.clear()

    output = nodes.new(type='ShaderNodeOutputMaterial')
    bsdf = nodes.new(type='ShaderNodeBsdfPrincipled')
    
    tex = nodes.new(type='ShaderNodeTexChecker')
    tex.inputs['Scale'].default_value = 35.0
    
    ramp = nodes.new(type='ShaderNodeValToRGB')
    ramp.color_ramp.elements[0].color = (0.05, 0.03, 0.05, 1.0)
    ramp.color_ramp.elements[1].color = (0.22, 0.08, 0.12, 1.0)
    
    links.new(tex.outputs['Color'], ramp.inputs['Fac'])
    links.new(ramp.outputs['Color'], bsdf.inputs['Base Color'])
    bsdf.inputs['Roughness'].default_value = 0.5
    links.new(bsdf.outputs['BSDF'], output.inputs['Surface'])
    
    return mat

def build_shirt_mesh():
    clear_scene()
    
    mat_pink = create_pink_material()
    mat_trim = create_dark_trim_material()

    mesh = bpy.data.meshes.new("ShirtMesh")
    obj = bpy.data.objects.new("Shirt", mesh)
    bpy.context.collection.objects.link(obj)

    obj.data.materials.append(mat_pink)  # Index 0: Blush Pink
    obj.data.materials.append(mat_trim)  # Index 1: Dark Trim

    bm = bmesh.new()

    Nx = 24
    Ny = 30
    
    front_verts = [[None for _ in range(Nx)] for _ in range(Ny)]
    back_verts = [[None for _ in range(Nx)] for _ in range(Ny)]
    
    y_min, y_max = -0.35, 0.28
    
    for j in range(Ny):
        v = j / (Ny - 1)
        y = y_min + v * (y_max - y_min)
        
        if v < 0.65:
            w = 0.22 + 0.015 * math.cos(math.pi * v / 0.65)
        else:
            w = 0.20 + 0.04 * ((v - 0.65) / 0.35)
            
        for i in range(Nx):
            u = i / (Nx - 1)
            x = (u - 0.5) * 2.0 * w
            
            neck_u = (u - 0.5) / 0.24
            neck_v_front = (v - 0.82) / 0.14
            neck_v_back = (v - 0.86) / 0.10
            
            d_front = math.sqrt(neck_u**2 + neck_v_front**2)
            d_back = math.sqrt(neck_u**2 + neck_v_back**2)
            
            z_f = 0.025 + 0.012 * math.cos(math.pi * (u - 0.5)) + 0.005 * math.sin(math.pi * v)
            z_f += 0.003 * math.sin(16 * x + 12 * y) + 0.002 * math.cos(20 * y - 6 * x)
            
            z_b = 0.004 + 0.004 * math.cos(math.pi * (u - 0.5)) + 0.002 * math.sin(12 * x + 8 * y)
            
            if d_front >= 1.0 or v < 0.65:
                v_f = bm.verts.new((x, y, z_f))
                front_verts[j][i] = v_f
                
            if d_back >= 1.0 or v < 0.65:
                v_b = bm.verts.new((x, y, z_b))
                back_verts[j][i] = v_b

    # Front & Back faces
    for j in range(Ny - 1):
        is_hem = (j < 2)
        mat_idx = 1 if is_hem else 0
        for i in range(Nx - 1):
            v1, v2, v3, v4 = front_verts[j][i], front_verts[j][i+1], front_verts[j+1][i+1], front_verts[j+1][i]
            if v1 and v2 and v3 and v4:
                f = bm.faces.new((v1, v2, v3, v4))
                f.material_index = mat_idx
                
            b1, b2, b3, b4 = back_verts[j][i], back_verts[j][i+1], back_verts[j+1][i+1], back_verts[j+1][i]
            if b1 and b2 and b3 and b4:
                f = bm.faces.new((b1, b4, b3, b2))
                f.material_index = mat_idx

    # Side seams
    for j in range(Ny - 1):
        mat_idx = 1 if j < 2 else 0
        fl1, fl2 = front_verts[j][0], front_verts[j+1][0]
        bl1, bl2 = back_verts[j][0], back_verts[j+1][0]
        if fl1 and fl2 and bl1 and bl2:
            f = bm.faces.new((fl1, fl2, bl2, bl1))
            f.material_index = mat_idx
            
        fr1, fr2 = front_verts[j][Nx-1], front_verts[j+1][Nx-1]
        br1, br2 = back_verts[j][Nx-1], back_verts[j+1][Nx-1]
        if fr1 and fr2 and br1 and br2:
            f = bm.faces.new((fr1, br1, br2, fr2))
            f.material_index = mat_idx

    # Bottom hem closure
    for i in range(Nx - 1):
        f1, f2 = front_verts[0][i], front_verts[0][i+1]
        b1, b2 = back_verts[0][i], back_verts[0][i+1]
        if f1 and f2 and b1 and b2:
            f = bm.faces.new((f1, b1, b2, f2))
            f.material_index = 1

    # Shoulder top seams
    j_top = Ny - 1
    for i in range(Nx - 1):
        f1, f2 = front_verts[j_top][i], front_verts[j_top][i+1]
        b1, b2 = back_verts[j_top][i], back_verts[j_top][i+1]
        if f1 and f2 and b1 and b2:
            f = bm.faces.new((f1, f2, b2, b1))
            f.material_index = 0

    # Collar Trim
    num_collar_pts = 32
    collar_inner = []
    collar_outer = []
    r_x, r_y = 0.095, 0.075
    center_y = 0.19
    trim_w = 0.018
    
    for k in range(num_collar_pts):
        ang = 2.0 * math.pi * k / num_collar_pts
        cx = r_x * math.cos(ang)
        cy = center_y + r_y * math.sin(ang)
        cz = 0.026 + 0.008 * math.sin(ang)
        
        dir_x = math.cos(ang)
        dir_y = math.sin(ang)
        
        v_in = bm.verts.new((cx, cy, cz))
        v_out = bm.verts.new((cx + dir_x * trim_w, cy + dir_y * trim_w, cz + 0.004))
        collar_inner.append(v_in)
        collar_outer.append(v_out)
        
    for k in range(num_collar_pts):
        kn = (k + 1) % num_collar_pts
        f = bm.faces.new((collar_inner[k], collar_inner[kn], collar_outer[kn], collar_outer[k]))
        f.material_index = 1

    # Sleeves (raised arms extending outward)
    def create_sleeve(side_sign):
        N_rings = 26
        N_seg = 20
        rings = []
        
        for r in range(N_rings):
            t = r / (N_rings - 1)
            
            x_c = side_sign * (0.22 + 0.44 * t)
            y_c = 0.18 - 0.12 * t + 0.04 * math.sin(math.pi * t)
            sin_val = max(0.0, math.sin(math.pi * t))
            z_c = 0.028 + 0.045 * (sin_val ** 0.75) + 0.015 * t
            
            radius = 0.075 * (1.0 - 0.35 * t)
            
            t_next = min(1.0, t + 0.01)
            x_next = side_sign * (0.22 + 0.44 * t_next)
            y_next = 0.18 - 0.12 * t_next + 0.04 * math.sin(math.pi * t_next)
            sin_next = max(0.0, math.sin(math.pi * t_next))
            z_next = 0.028 + 0.045 * (sin_next ** 0.75) + 0.015 * t_next
            
            tangent = Vector((x_next - x_c, y_next - y_c, z_next - z_c))
            if tangent.length > 0:
                tangent.normalize()
            else:
                tangent = Vector((side_sign, 0, 0))
                
            up = Vector((0, 0, 1))
            binormal = tangent.cross(up)
            if binormal.length > 0:
                binormal = binormal.normalized() * side_sign
            else:
                binormal = Vector((0, 1, 0))
            normal = binormal.cross(tangent).normalized()
            
            ring_v = []
            for s in range(N_seg):
                theta = 2.0 * math.pi * s / N_seg
                cos_t = math.cos(theta)
                sin_t = math.sin(theta)
                
                wrinkle = 0.003 * math.sin(6 * theta + 16 * t) + 0.002 * math.cos(20 * t)
                offset = binormal * (cos_t * radius) + normal * (sin_t * radius * 0.7 + wrinkle)
                
                pos = Vector((x_c, y_c, z_c)) + offset
                v_s = bm.verts.new(pos)
                ring_v.append(v_s)
            rings.append(ring_v)
            
        for r in range(N_rings - 1):
            t_mid = (r + 0.5) / (N_rings - 1)
            is_cuff = (t_mid >= 0.84)
            mat_idx = 1 if is_cuff else 0
            
            r1 = rings[r]
            r2 = rings[r+1]
            for s in range(N_seg):
                sn = (s + 1) % N_seg
                v1, v2, v3, v4 = r1[s], r1[sn], r2[sn], r2[s]
                if side_sign < 0:
                    f = bm.faces.new((v1, v2, v3, v4))
                else:
                    f = bm.faces.new((v1, v4, v3, v2))
                f.material_index = mat_idx
                
        # Cuff end rim closure
        cuff_ring = rings[-1]
        cuff_center_pos = Vector((side_sign * (0.22 + 0.44), 0.18 - 0.12, 0.043))
        v_cuff_center = bm.verts.new(cuff_center_pos)
        for s in range(N_seg):
            sn = (s + 1) % N_seg
            if side_sign < 0:
                f = bm.faces.new((cuff_ring[s], cuff_ring[sn], v_cuff_center))
            else:
                f = bm.faces.new((cuff_ring[s], v_cuff_center, cuff_ring[sn]))
            f.material_index = 1

    create_sleeve(-1.0)
    create_sleeve(1.0)

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(mesh)
    bm.free()

    for poly in mesh.polygons:
        poly.use_smooth = True

    subsurf = obj.modifiers.new(name="Subdivision", type='SUBSURF')
    subsurf.levels = 2
    subsurf.render_levels = 2

    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)

build_shirt_mesh()