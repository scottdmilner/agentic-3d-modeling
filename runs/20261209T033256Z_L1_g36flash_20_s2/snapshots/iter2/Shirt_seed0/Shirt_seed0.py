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

    Nx = 26
    Ny = 34
    
    front_verts = [[None for _ in range(Nx)] for _ in range(Ny)]
    back_verts = [[None for _ in range(Nx)] for _ in range(Ny)]
    
    y_min, y_max = -0.35, 0.30
    
    # Generate Torso Grid with organic curvature
    for j in range(Ny):
        v = j / (Ny - 1)
        y = y_min + v * (y_max - y_min)
        
        # Body width profile (waist curve to chest and shoulder taper)
        if v < 0.70:
            w = 0.22 + 0.015 * math.sin(math.pi * v / 0.70)
        else:
            v_sh = (v - 0.70) / 0.30
            w = 0.235 * (1.0 - 0.5 * v_sh)
            
        for i in range(Nx):
            u = i / (Nx - 1)
            x = (u - 0.5) * 2.0 * w
            
            # Neck hole evaluation
            neck_u = x / 0.095
            neck_v_front = (y - 0.20) / 0.085
            neck_v_back = (y - 0.23) / 0.050
            
            d_front = math.sqrt(neck_u**2 + neck_v_front**2)
            d_back = math.sqrt(neck_u**2 + neck_v_back**2)
            
            # Front surface coordinates with subtle fabric folds
            if d_front < 0.88 and v >= 0.70:
                pass  # Inside neck hole
            else:
                xf, yf = x, y
                if d_front < 1.05 and v >= 0.70:
                    xf = x / d_front
                    yf = 0.20 + (y - 0.20) / d_front
                    
                zf = 0.014 + 0.008 * math.cos(math.pi * (u - 0.5)) + 0.003 * math.sin(14 * xf + 10 * yf) + 0.002 * math.cos(18 * yf - 6 * xf)
                if d_front < 1.05 and v >= 0.70:
                    zf = 0.010
                front_verts[j][i] = bm.verts.new((xf, yf, zf))
                
            # Back surface coordinates
            if d_back < 0.88 and v >= 0.70:
                pass  # Inside neck hole
            else:
                xb, yb = x, y
                if d_back < 1.05 and v >= 0.70:
                    xb = x / d_back
                    yb = 0.23 + (y - 0.23) / d_back
                    
                zb = 0.002 + 0.003 * math.cos(math.pi * (u - 0.5)) + 0.0015 * math.sin(10 * xb + 8 * yb)
                if d_back < 1.05 and v >= 0.70:
                    zb = 0.004
                back_verts[j][i] = bm.verts.new((xb, yb, zb))

    # Build Front & Back faces
    for j in range(Ny - 1):
        is_hem = (j < 2)
        mat_idx = 1 if is_hem else 0
        for i in range(Nx - 1):
            v1, v2, v3, v4 = front_verts[j][i], front_verts[j][i+1], front_verts[j+1][i+1], front_verts[j+1][i]
            if v1 and v2 and v3 and v4:
                if len({v1, v2, v3, v4}) == 4:
                    f = bm.faces.new((v1, v2, v3, v4))
                    f.material_index = mat_idx
                
            b1, b2, b3, b4 = back_verts[j][i], back_verts[j][i+1], back_verts[j+1][i+1], back_verts[j+1][i]
            if b1 and b2 and b3 and b4:
                if len({b1, b2, b3, b4}) == 4:
                    f = bm.faces.new((b1, b4, b3, b2))
                    f.material_index = mat_idx

    # Side seams (up to armholes)
    j_armhole_start = int(Ny * 0.65)
    for j in range(j_armhole_start):
        mat_idx = 1 if j < 2 else 0
        fl1, fl2 = front_verts[j][0], front_verts[j+1][0]
        bl1, bl2 = back_verts[j][0], back_verts[j+1][0]
        if fl1 and fl2 and bl1 and bl2:
            bm.faces.new((fl1, fl2, bl2, bl1)).material_index = mat_idx
            
        fr1, fr2 = front_verts[j][Nx-1], front_verts[j+1][Nx-1]
        br1, br2 = back_verts[j][Nx-1], back_verts[j+1][Nx-1]
        if fr1 and fr2 and br1 and br2:
            bm.faces.new((fr1, br1, br2, fr2)).material_index = mat_idx

    # Bottom hem closure band
    for i in range(Nx - 1):
        f1, f2 = front_verts[0][i], front_verts[0][i+1]
        b1, b2 = back_verts[0][i], back_verts[0][i+1]
        if f1 and f2 and b1 and b2:
            bm.faces.new((f1, b1, b2, f2)).material_index = 1

    # Shoulder top seams
    j_top = Ny - 1
    for i in range(Nx - 1):
        f1, f2 = front_verts[j_top][i], front_verts[j_top][i+1]
        b1, b2 = back_verts[j_top][i], back_verts[j_top][i+1]
        if f1 and f2 and b1 and b2:
            bm.faces.new((f1, f2, b2, b1)).material_index = 0

    # Smooth Neck Collar Trim Ring
    num_collar_pts = 32
    collar_inner = []
    collar_outer = []
    r_x_in, r_y_in = 0.082, 0.066
    r_x_out, r_y_out = 0.098, 0.082
    center_y = 0.21
    
    for k in range(num_collar_pts):
        ang = 2.0 * math.pi * k / num_collar_pts
        cos_a, sin_a = math.cos(ang), math.sin(ang)
        
        z_in = 0.016 + 0.004 * math.sin(ang)
        z_out = 0.008 + 0.003 * math.sin(ang)
        
        v_in = bm.verts.new((r_x_in * cos_a, center_y + r_y_in * sin_a, z_in))
        v_out = bm.verts.new((r_x_out * cos_a, center_y + r_y_out * sin_a, z_out))
        collar_inner.append(v_in)
        collar_outer.append(v_out)
        
    for k in range(num_collar_pts):
        kn = (k + 1) % num_collar_pts
        f = bm.faces.new((collar_inner[k], collar_inner[kn], collar_outer[kn], collar_outer[k]))
        f.material_index = 1

    # Sleeves (Flattened, draped naturally near surface plane, cleanly integrated)
    def create_sleeve(side_sign):
        N_rings = 24
        N_seg = 16
        rings = []
        
        for r in range(N_rings):
            t = r / (N_rings - 1)
            
            x_c = side_sign * (0.225 + 0.40 * t)
            y_c = 0.19 - 0.11 * t + 0.025 * math.sin(math.pi * t)
            # Low elevation off surface: max ~0.028m height, resting flat near surface
            z_c = 0.010 + 0.018 * math.sin(math.pi * t)
            
            # Flattened cross-section (wide horizontally, thin vertically)
            rad_h = 0.068 * (1.0 - 0.25 * t)
            rad_v = 0.015 * (1.0 - 0.20 * t)
            
            ring_v = []
            for s in range(N_seg):
                theta = 2.0 * math.pi * s / N_seg
                cos_t = math.cos(theta)
                sin_t = math.sin(theta)
                
                wrinkle_z = 0.002 * math.sin(4 * theta + 16 * t) + 0.0015 * math.cos(18 * t)
                
                off_x = rad_h * cos_t * 0.3
                off_y = rad_h * cos_t * 0.95
                off_z = rad_v * sin_t + wrinkle_z
                
                pos = Vector((x_c + side_sign * off_x, y_c + off_y, z_c + off_z))
                v_s = bm.verts.new(pos)
                ring_v.append(v_s)
            rings.append(ring_v)
            
        # Sleeve quad faces
        for r in range(N_rings - 1):
            t_mid = (r + 0.5) / (N_rings - 1)
            is_cuff = (t_mid >= 0.85)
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
                
        # End Cuff Closure Rim (Dark Trim)
        cuff_ring = rings[-1]
        cuff_center_x = side_sign * (0.225 + 0.40)
        cuff_center_y = 0.19 - 0.11
        cuff_center_z = 0.010
        v_cuff_center = bm.verts.new((cuff_center_x, cuff_center_y, cuff_center_z))
        
        for s in range(N_seg):
            sn = (s + 1) % N_seg
            if side_sign < 0:
                f = bm.faces.new((cuff_ring[s], cuff_ring[sn], v_cuff_center))
            else:
                f = bm.faces.new((cuff_ring[s], v_cuff_center, cuff_ring[sn]))
            f.material_index = 1

    create_sleeve(-1.0)
    create_sleeve(1.0)

    # Weld overlapping boundary vertices to form a single continuous mesh
    bmesh.ops.find_doubles(bm, verts=bm.verts, dist=0.015)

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