import bpy
import math
import random
from mathutils import Vector

def clear_scene():
    """Clear all existing mesh objects and materials from the scene."""
    for obj in list(bpy.data.objects):
        bpy.data.objects.remove(obj, do_unlink=True)
    for mesh in list(bpy.data.meshes):
        bpy.data.meshes.remove(mesh)
    for mat in list(bpy.data.materials):
        bpy.data.materials.remove(mat)
    bpy.context.scene.cursor.location = (0, 0, 0)

def durian_surface_point(theta, zn):
    """
    Calculate base surface coordinates for a 5-lobed durian fruit body.
    zn: normalized Z parameter in [-1, 1]
    theta: longitude angle in radians
    """
    abs_zn = abs(zn)
    # Profile curve tapering at poles
    r_fac = math.pow(max(0.0, 1.0 - math.pow(abs_zn, 2.2)), 0.42)
    
    # 5 carpels (lobes) typical of durian fruit
    lobe = 1.0 + 0.055 * math.cos(5.0 * theta)
    
    # Top stem socket dip
    if zn > 0.8:
        socket_factor = 1.0 - 0.3 * math.pow((zn - 0.8) / 0.2, 2.0)
        r_fac *= max(0.4, socket_factor)
        
    rx = 0.108 * r_fac * lobe
    ry = 0.108 * r_fac * lobe
    rz = 0.142 * zn
    return Vector((rx * math.cos(theta), ry * math.sin(theta), rz))

def durian_normal(theta, zn):
    """Calculate approximate surface normal at (theta, zn)."""
    eps_t = 0.002
    eps_z = 0.002
    p = durian_surface_point(theta, zn)
    p_t = durian_surface_point(theta + eps_t, zn)
    p_z = durian_surface_point(theta, min(0.98, zn + eps_z))
    
    dt = p_t - p
    dz = p_z - p
    n = dt.cross(dz)
    if n.length > 1e-6:
        n.normalize()
    else:
        n = Vector((0, 0, 1 if zn > 0 else -1))
    return n

def build_durian():
    clear_scene()
    random.seed(42)

    all_verts = []
    all_faces = []
    all_colors = []

    # -------------------------------------------------------------
    # 1. UNDERLYING HUSK BASE SHELL
    # -------------------------------------------------------------
    rings = 44
    segments = 64
    husk_vert_start = len(all_verts)
    
    # Generate shell vertices
    for r in range(rings + 1):
        v_factor = r / rings
        zn = math.cos(v_factor * math.pi)
        
        for s in range(segments):
            u_factor = s / segments
            theta = u_factor * 2.0 * math.pi
            
            # Base position slightly scaled inward so spine bases embed nicely
            pt = durian_surface_point(theta, zn) * 0.965
            all_verts.append(pt)
            
            # Recess shading (dark olive green)
            # Slightly lighter towards the equator, darker in deep carpel grooves
            carpel_val = 0.5 + 0.5 * math.cos(5.0 * theta)
            dark_olive = (
                0.16 + 0.04 * carpel_val,
                0.22 + 0.05 * carpel_val,
                0.07 + 0.02 * carpel_val
            )
            all_colors.append(dark_olive)

    # Shell faces
    for r in range(rings):
        for s in range(segments):
            next_s = (s + 1) % segments
            v0 = husk_vert_start + r * segments + s
            v1 = husk_vert_start + r * segments + next_s
            v2 = husk_vert_start + (r + 1) * segments + next_s
            v3 = husk_vert_start + (r + 1) * segments + s
            all_faces.append((v0, v1, v2, v3))

    # -------------------------------------------------------------
    # 2. DENSE PYRAMIDAL SPINES (THORNS)
    # -------------------------------------------------------------
    N_spines = 760
    
    for i in range(N_spines):
        # Fibonacci distribution on sphere
        t = i / (N_spines - 1)
        zn = 0.85 - 1.74 * t  # Avoid extreme poles
        theta = i * math.pi * (3.0 - math.sqrt(5.0))
        
        pos = durian_surface_point(theta, zn)
        norm = durian_normal(theta, zn)
        
        # Local orientation frame
        up = Vector((0, 0, 1))
        if abs(norm.z) > 0.92:
            up = Vector((1, 0, 0))
        tangent = norm.cross(up).normalized()
        bitangent = norm.cross(tangent).normalized()
        
        # Organic twist rotation
        twist = random.uniform(-0.35, 0.35)
        cos_t, sin_t = math.cos(twist), math.sin(twist)
        t_rot = tangent * cos_t + bitangent * sin_t
        b_rot = -tangent * sin_t + bitangent * cos_t
        
        # Scale depending on vertical position (smaller near stem/base)
        s_factor = (0.50 + 0.50 * math.sqrt(max(0.0, 1.0 - zn * zn))) * random.uniform(0.90, 1.10)
        h_spine = 0.024 * s_factor
        w_spine = 0.014 * s_factor
        
        spine_start = len(all_verts)
        
        # 0: Sharp Tip
        tip_pos = pos + norm * h_spine
        all_verts.append(tip_pos)
        all_colors.append((0.74, 0.77, 0.31))  # Bright pale yellow-green tip
        
        # Rings defining ridged pyramidal thorn geometry (8-gon cross section)
        # Upper ring (z = 0.70 h)
        # Mid ring   (z = 0.35 h)
        # Base skirt (z = -0.05 h)
        levels = [
            (0.70, 0.15, 0.28, (0.56, 0.63, 0.24)),  # z_frac, side_r, corner_r, color
            (0.35, 0.30, 0.52, (0.38, 0.46, 0.17)),
            (-0.05, 0.58, 0.82, (0.19, 0.26, 0.08))
        ]
        
        for z_frac, side_r, corner_r, col in levels:
            z_offset = norm * (h_spine * z_frac)
            for k in range(8):
                angle = k * (math.pi / 4.0)
                r_mult = side_r if (k % 2 == 0) else corner_r
                offset_vec = (t_rot * math.cos(angle) + b_rot * math.sin(angle)) * (w_spine * r_mult)
                all_verts.append(pos + z_offset + offset_vec)
                all_colors.append(col)
                
        # Faces for spine
        # Tip triangles (8)
        for k in range(8):
            nk = (k + 1) % 8
            all_faces.append((spine_start, spine_start + 1 + k, spine_start + 1 + nk))
            
        # Upper to Mid quads (8)
        for k in range(8):
            nk = (k + 1) % 8
            u_curr = spine_start + 1 + k
            u_next = spine_start + 1 + nk
            m_curr = spine_start + 9 + k
            m_next = spine_start + 9 + nk
            all_faces.append((u_curr, m_curr, m_next, u_next))
            
        # Mid to Base quads (8)
        for k in range(8):
            nk = (k + 1) % 8
            m_curr = spine_start + 9 + k
            m_next = spine_start + 9 + nk
            b_curr = spine_start + 17 + k
            b_next = spine_start + 17 + nk
            all_faces.append((m_curr, b_curr, b_next, m_next))

    # -------------------------------------------------------------
    # 3. WOODY STEM (STALK)
    # -------------------------------------------------------------
    stem_steps = 22
    stem_radial = 16
    stem_start_vert = len(all_verts)
    
    # Path of the curved stem
    stem_points = []
    for step in range(stem_steps + 1):
        u = step / stem_steps
        z = 0.125 + 0.075 * u
        # Slight organic arc curve
        x = 0.008 * math.sin(math.pi * u)
        y = 0.004 * (1.0 - math.cos(math.pi * u))
        
        # Radius profile: flared base, swollen woody node, tapered cut end
        if u < 0.15:
            r = 0.0135 - 0.025 * u
        elif u < 0.45:
            r = 0.0088
        elif u < 0.62:
            r = 0.0088 + 0.0032 * math.sin(math.pi * (u - 0.45) / 0.17)
        else:
            r = 0.0082
            
        stem_points.append((Vector((x, y, z)), r))

    for step, (center, r_base) in enumerate(stem_points):
        u = step / stem_steps
        # Tangent for cross section orientation
        if step < stem_steps:
            next_center = stem_points[step + 1][0]
            tangent = (next_center - center).normalized()
        else:
            prev_center = stem_points[step - 1][0]
            tangent = (center - prev_center).normalized()
            
        up = Vector((1, 0, 0))
        if abs(tangent.x) > 0.9:
            up = Vector((0, 1, 0))
        normal_u = tangent.cross(up).normalized()
        normal_v = tangent.cross(normal_u).normalized()
        
        is_top_cut = (step == stem_steps)
        
        for k in range(stem_radial):
            angle = k * (2.0 * math.pi / stem_radial)
            # Bark ridges along the stalk
            bark_groove = 1.0 + 0.07 * math.cos(8.0 * angle) + 0.04 * math.sin(14.0 * angle)
            r_final = r_base * bark_groove
            
            vert_pos = center + (normal_u * math.cos(angle) + normal_v * math.sin(angle)) * r_final
            all_verts.append(vert_pos)
            
            if is_top_cut:
                # Cut wood core color at the top
                all_colors.append((0.58, 0.46, 0.30))
            else:
                # Tan-brown bark color with subtle variation
                bark_col = (
                    0.36 + 0.04 * math.cos(5.0 * angle),
                    0.25 + 0.03 * math.sin(3.0 * angle),
                    0.15 + 0.02 * math.cos(7.0 * angle)
                )
                all_colors.append(bark_col)

    # Stem cylinder faces
    for step in range(stem_steps):
        for k in range(stem_radial):
            nk = (k + 1) % stem_radial
            v0 = stem_start_vert + step * stem_radial + k
            v1 = stem_start_vert + step * stem_radial + nk
            v2 = stem_start_vert + (step + 1) * stem_radial + nk
            v3 = stem_start_vert + (step + 1) * stem_radial + k
            all_faces.append((v0, v1, v2, v3))

    # Top cut cap face
    top_cap_center_idx = len(all_verts)
    top_center_pos = stem_points[-1][0] + Vector((0, 0, 0.001))
    all_verts.append(top_center_pos)
    all_colors.append((0.64, 0.52, 0.34))  # Lighter inner wood color
    
    top_ring_start = stem_start_vert + stem_steps * stem_radial
    for k in range(stem_radial):
        nk = (k + 1) % stem_radial
        all_faces.append((top_cap_center_idx, top_ring_start + k, top_ring_start + nk))

    # -------------------------------------------------------------
    # 4. CREATE MESH OBJECT & ASSIGN DATA
    # -------------------------------------------------------------
    mesh = bpy.data.meshes.new("Durian_Mesh")
    mesh.from_pydata(all_verts, [], all_faces)
    mesh.update()
    
    # Smooth shading across polygons
    for poly in mesh.polygons:
        poly.use_smooth = True

    # Store Procedural Vertex Colors
    color_layer = mesh.color_attributes.new(name="Color", type='FLOAT_COLOR', domain='POINT')
    for idx, col in enumerate(all_colors):
        color_layer.data[idx].color = (col[0], col[1], col[2], 1.0)

    # Attach to Object
    durian_obj = bpy.data.objects.new("Durian", mesh)
    bpy.context.collection.objects.link(durian_obj)
    bpy.context.view_layer.objects.active = durian_obj
    durian_obj.select_set(True)

    # -------------------------------------------------------------
    # 5. MATERIAL SETUP
    # -------------------------------------------------------------
    mat = bpy.data.materials.new(name="Durian_Material")
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    links = mat.node_tree.links

    bsdf = None
    for node in nodes:
        if node.type == 'BSDF_PRINCIPLED':
            bsdf = node
            break

    if bsdf:
        # Read vertex color attribute directly in material
        attr_node = nodes.new(type="ShaderNodeAttribute")
        attr_node.attribute_name = "Color"
        links.new(attr_node.outputs["Color"], bsdf.inputs["Base Color"])
        bsdf.inputs["Roughness"].default_value = 0.72

    durian_obj.data.materials.append(mat)

build_durian()