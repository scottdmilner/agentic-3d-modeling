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
    nodes = mat.node_tree.nodes
    bsdf = nodes.get("Principled BSDF")
    if bsdf:
        # Light blush pink linear color
        bsdf.inputs['Base Color'].default_value = (0.82, 0.46, 0.49, 1.0)
        bsdf.inputs['Roughness'].default_value = 0.68
        if 'Subsurface Weight' in bsdf.inputs:
            bsdf.inputs['Subsurface Weight'].default_value = 0.15
            if 'Subsurface Color' in bsdf.inputs:
                bsdf.inputs['Subsurface Color'].default_value = (0.88, 0.52, 0.55, 1.0)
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
    
    # Procedural pattern generator for dark trim
    tex = nodes.new(type='ShaderNodeTexChecker')
    tex.inputs['Scale'].default_value = 40.0
    
    ramp = nodes.new(type='ShaderNodeValToRGB')
    ramp.color_ramp.elements[0].color = (0.03, 0.02, 0.03, 1.0)  # Dark charcoal
    ramp.color_ramp.elements[1].color = (0.15, 0.05, 0.08, 1.0)  # Dark patterned wine/maroon
    
    links.new(tex.outputs['Color'], ramp.inputs['Fac'])
    links.new(ramp.outputs['Color'], bsdf.inputs['Base Color'])
    
    bsdf.inputs['Roughness'].default_value = 0.55
    links.new(bsdf.outputs['BSDF'], output.inputs['Surface'])
    
    return mat

def generate_shirt():
    clear_scene()
    
    mat_pink = create_pink_material()
    mat_trim = create_dark_trim_material()

    mesh = bpy.data.meshes.new("ShirtMesh")
    obj = bpy.data.objects.new("Shirt", mesh)
    bpy.context.collection.objects.link(obj)

    obj.data.materials.append(mat_pink)  # Index 0
    obj.data.materials.append(mat_trim)  # Index 1

    bm = bmesh.new()

    # --- 1. TORSO GENERATION ---
    Nx = 22
    Ny = 28
    
    front_verts = [[None for _ in range(Nx)] for _ in range(Ny)]
    back_verts = [[None for _ in range(Nx)] for _ in range(Ny)]
    
    for j in range(Ny):
        v = j / (Ny - 1)
        y = -0.34 + v * 0.58
        
        # Width modulation (waist taper + shoulder flare)
        if v < 0.7:
            w = 0.20 + 0.012 * math.cos(math.pi * (y - 0.0) / 0.3)
        else:
            w = 0.20 + 0.035 * ((v - 0.7) / 0.3)
            
        for i in range(Nx):
            u = i / (Nx - 1)
            x = (u - 0.5) * 2.0 * w
            
            # Check neck cutout
            d_front = math.sqrt(((u - 0.5) / 0.22)**2 + ((v - 0.84) / 0.13)**2)
            d_back = math.sqrt(((u - 0.5) / 0.22)**2 + ((v - 0.88) / 0.09)**2)
            
            # Front vertex height & organic cloth folds
            z_f = 0.024 + 0.015 * math.cos(math.pi * (u - 0.5)) + 0.006 * math.sin(math.pi * v)
            z_f += 0.0035 * math.sin(18 * x + 14 * y) + 0.002 * math.cos(24 * y - 8 * x)
            
            # Back vertex height & folds
            z_b = 0.004 + 0.004 * math.cos(math.pi * (u - 0.5))
            z_b += 0.002 * math.sin(14 * x + 10 * y)
            
            if d_front >= 1.0 or v < 0.7:
                v_f = bm.verts.new(Vector((x, y, z_f)))
                front_verts[j][i] = v_f
                
            if d_back >= 1.0 or v < 0.7:
                v_b = bm.verts.new(Vector((x, y, z_b)))
                back_verts[j][i] = v_b

    # Create Front and Back faces
    for j in range(Ny - 1):
        is_hem_row = (j < 2)
        mat_idx = 1 if is_hem_row else 0
        for i in range(Nx - 1):
            # Front quads
            v1 = front_verts[j][i]
            v2 = front_verts[j][i+1]
            v3 = front_verts[j+1][i+1]
            v4 = front_verts[j+1][i]
            if v1 and v2 and v3 and v4:
                f = bm.faces.new((v1, v2, v3, v4))
                f.material_index = mat_idx
                
            # Back quads
            b1 = back_verts[j][i]
            b2 = back_verts[j][i+1]
            b3 = back_verts[j+1][i+1]
            b4 = back_verts[j+1][i]
            if b1 and b2 and b3 and b4:
                f = bm.faces.new((b1, b4, b3, b2))
                f.material_index = mat_idx

    # Side Seams: Stitch front and back left/right edges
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

    # Bottom Hem Closure
    for i in range(Nx - 1):
        f1, f2 = front_verts[0][i], front_verts[0][i+1]
        b1, b2 = back_verts[0][i], back_verts[0][i+1]
        if f1 and f2 and b1 and b2:
            f = bm.faces.new((f1, b1, b2, f2))
            f.material_index = 1

    # Shoulder Seams
    j_top = Ny - 1
    for i in range(Nx - 1):
        f1, f2 = front_verts[j_top][i], front_verts[j_top][i+1]
        b1, b2 = back_verts[j_top][i], back_verts[j_top][i+1]
        if f1 and f2 and b1 and b2:
            f = bm.faces.new((f1, f2, b2, b1))
            f.material_index = 0

    # --- 2. COLLAR TRIM GENERATION ---
    num_collar_pts = 32
    collar_inner_ring = []
    collar_outer_ring = []
    
    r_x = 0.092
    r_y = 0.070
    center_y = 0.19
    width_trim = 0.016
    
    for k in range(num_collar_pts):
        ang = 2.0 * math.pi * k / num_collar_pts
        cx = r_x * math.cos(ang)
        cy = center_y + r_y * math.sin(ang)
        cz = 0.026 + 0.008 * math.sin(ang)
        
        dir_x = math.cos(ang)
        dir_y = math.sin(ang)
        
        v_in = bm.verts.new(Vector((cx, cy, cz)))
        v_out = bm.verts.new(Vector((cx + dir_x * width_trim, cy + dir_y * width_trim, cz + 0.004)))
        
        collar_inner_ring.append(v_in)
        collar_outer_ring.append(v_out)
        
    for k in range(num_collar_pts):
        k_next = (k + 1) % num_collar_pts
        i1 = collar_inner_ring[k]
        i2 = collar_inner_ring[k_next]
        o2 = collar_outer_ring[k_next]
        o1 = collar_outer_ring[k]
        
        f = bm.faces.new((i1, i2, o2, o1))
        f.material_index = 1  # Dark trim

    # --- 3. SLEEVES GENERATION (RAISED ARMS) ---
    def build_sleeve(side_sign):
        N_sleeve_rings = 24
        N_sleeve_seg = 18
        
        sleeve_rings = []
        
        for r in range(N_sleeve_rings):
            t = r / (N_sleeve_rings - 1)
            
            # Sleeve center path: extending outwards, slightly down, and raised in Z off the body
            x_c = side_sign * (0.21 + 0.43 * t)
            y_c = 0.19 - 0.14 * t + 0.03 * math.sin(math.pi * t)
            z_c = 0.026 + 0.042 * math.sin(math.pi * t)**0.75 + 0.015 * t  # Raised off surface
            
            rad = 0.072 * (1.0 - 0.36 * t)
            
            dt = 0.01
            x_next = side_sign * (0.21 + 0.43 * (t + dt))
            y_next = 0.19 - 0.14 * (t + dt) + 0.03 * math.sin(math.pi * (t + dt))
            z_next = 0.026 + 0.042 * math.sin(math.pi * (t + dt))**0.75 + 0.015 * (t + dt)
            
            tangent = Vector((x_next - x_c, y_next - y_c, z_next - z_c)).normalized()
            up = Vector((0, 0, 1))
            binormal = tangent.cross(up).normalized() * side_sign
            normal = binormal.cross(tangent).normalized()
            
            ring_verts = []
            for s in range(N_sleeve_seg):
                theta = 2.0 * math.pi * s / N_sleeve_seg
                cos_t = math.cos(theta)
                sin_t = math.sin(theta)
                
                wrinkle = 0.0035 * math.sin(6 * theta + 18 * t) + 0.0025 * math.cos(22 * t)
                offset = binormal * (cos_t * rad) + normal * (sin_t * rad * 0.68 + wrinkle)
                pos = Vector((x_c, y_c, z_c)) + offset
                v_s = bm.verts.new(pos)
                ring_verts.append(v_s)
                
            sleeve_rings.append(ring_verts)
            
        for r in range(N_sleeve_rings - 1):
            t_mid = (r + 0.5) / (N_sleeve_rings - 1)
            is_cuff = (t_mid >= 0.85)
            mat_idx = 1 if is_cuff else 0
            
            r1 = sleeve_rings[r]
            r2 = sleeve_rings[r+1]
            
            for s in range(N_sleeve_seg):
                s_next = (s + 1) % N_sleeve_seg
                v1 = r1[s]
                v2 = r1[s_next]
                v3 = r2[s_next]
                v4 = r2[s]
                
                if side_sign < 0:
                    f = bm.faces.new((v1, v2, v3, v4))
                else:
                    f = bm.faces.new((v1, v4, v3, v2))
                f.material_index = mat_idx
                
        # Cuff end closure
        wrist_ring = sleeve_rings[-1]
        cuff_center = Vector((side_sign * 0.64, 0.05, 0.041))
        v_center = bm.verts.new(cuff_center)
        for s in range(N_sleeve_seg):
            s_next = (s + 1) % N_sleeve_seg
            if side_sign < 0:
                f = bm.faces.new((wrist_ring[s], wrist_ring[s_next], v_center))
            else:
                f = bm.faces.new((wrist_ring[s], v_center, wrist_ring[s_next]))
            f.material_index = 1

    build_sleeve(-1.0)  # Left arm
    build_sleeve(+1.0)  # Right arm

    # Finalize BMesh
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(mesh)
    bm.free()

    # Smooth shading
    for poly in mesh.polygons:
        poly.use_smooth = True

    # Subdivision surface modifier for smooth realistic fabric look
    subsurf = obj.modifiers.new(name="Subdivision", type='SUBSURF')
    subsurf.levels = 2
    subsurf.render_levels = 2

    obj.location = (0, 0, 0)
    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)

generate_shirt()