import bpy
import bmesh
import math
import random
from mathutils import Vector, Matrix


def generate_scale_template(nu=11, nv=7):
    """
    Generates template vertex coordinates and face topology for a single pinecone scale.
    The scale is constructed in local space starting at (0,0,0) and extending along +X.
    Includes an outer diamond-shaped umbo, cupped upper surface, bottom keel, and surface striations.
    """
    verts = []
    faces = []
    
    top_grid = {}
    bot_grid = {}
    
    idx = 0
    for i in range(nu):
        u = i / (nu - 1)  # 0.0 to 1.0 along scale length
        
        # Width profile along length: narrow base, wide fan, diamond umbo taper
        if u < 0.35:
            w = 0.15 + (u / 0.35) * 0.75
        elif u < 0.75:
            w = 0.90 + math.sin((u - 0.35) / 0.40 * math.pi * 0.5) * 0.10
        elif u < 0.90:
            w = 1.0 - ((u - 0.75) / 0.15) * 0.40
        else:
            w = 0.60 * (1.0 - ((u - 0.90) / 0.10) ** 1.3)
        w = max(0.01, w)
        
        # Longitudinal upward curvature
        z_curve = (u ** 1.7) * 0.14
        
        # Scale thickness profile
        if u < 0.75:
            thick = 0.03 + (u / 0.75) * 0.09
        else:
            thick = 0.12 - ((u - 0.75) / 0.25) * 0.07
            
        # Umbo boss elevation around u = 0.86
        umbo_h = 0.0
        if 0.65 <= u <= 0.96:
            umbo_h = math.sin((u - 0.65) / 0.31 * math.pi) * 0.045
            
        for j in range(nv):
            v = (j / (nv - 1)) * 2.0 - 1.0  # -1.0 to +1.0 across scale width
            v_abs = abs(v)
            
            x = u
            y = v * (w * 0.5)
            
            # Subtle wood grain striation ridges on upper surface
            striation = 0.0
            if 0.12 < u < 0.78:
                striation = 0.006 * math.cos(v * math.pi * 5.0) * (1.0 - v_abs)
                
            # Diamond facet sloped surface on umbo tip
            umbo_facets = 0.0
            if 0.65 <= u <= 0.96:
                umbo_facets = umbo_h * (1.0 - v_abs * 0.75)
                
            # Concave dish cross section on upper face
            dish = (v ** 2 - 0.5) * 0.025 * w
            
            z_top = z_curve + dish + striation + umbo_facets + thick * 0.35
            
            # Convex bottom keel
            keel = thick * (1.0 - 0.70 * (v_abs ** 1.2))
            z_bot = z_curve - keel
            
            # Small terminal prickle / point at apical tip
            if u > 0.95:
                prickle_factor = (u - 0.95) / 0.05
                if v_abs < 0.25:
                    z_top += prickle_factor * 0.018
                    x += prickle_factor * 0.01
                    
            top_grid[(i, j)] = idx
            verts.append((x, y, z_top))
            idx += 1
            
            bot_grid[(i, j)] = idx
            verts.append((x, y, z_bot))
            idx += 1
            
    # Construct grid faces for top and bottom surfaces
    for i in range(nu - 1):
        for j in range(nv - 1):
            faces.append((
                top_grid[(i, j)],
                top_grid[(i + 1, j)],
                top_grid[(i + 1, j + 1)],
                top_grid[(i, j + 1)]
            ))
            faces.append((
                bot_grid[(i, j)],
                bot_grid[(i, j + 1)],
                bot_grid[(i + 1, j + 1)],
                bot_grid[(i + 1, j)]
            ))
            
    # Stitch perimeter side faces
    for i in range(nu - 1):
        faces.append((top_grid[(i, 0)], bot_grid[(i, 0)], bot_grid[(i + 1, 0)], top_grid[(i + 1, 0)]))
        faces.append((top_grid[(i, nv - 1)], top_grid[(i + 1, nv - 1)], bot_grid[(i + 1, nv - 1)], bot_grid[(i, nv - 1)]))
        
    # Base end cap
    for j in range(nv - 1):
        faces.append((top_grid[(0, j)], top_grid[(0, j + 1)], bot_grid[(0, j + 1)], bot_grid[(0, j)]))
        
    # Tip end cap
    for j in range(nv - 1):
        faces.append((top_grid[(nu - 1, j)], bot_grid[(nu - 1, j)], bot_grid[(nu - 1, j + 1)], top_grid[(nu - 1, j + 1)]))
        
    return verts, faces


def get_pinecone_radius(t):
    """
    Computes the ovoid radius envelope of the pinecone body as a function of height fraction t (0.0 to 1.0).
    """
    if t < 0.0 or t > 1.0:
        return 0.12
    shape = math.sin(math.pi * (t ** 0.62))
    taper = 1.0 - 0.25 * t
    return 0.92 * shape * taper + 0.12


def build_core_stem(bm, z_bottom, z_top, n_rings=24, n_seg=14):
    """
    Constructs a central tapered woody stem core inside the master bmesh.
    """
    ring_verts = []
    
    for k in range(n_rings):
        t_core = k / (n_rings - 1)
        z_k = z_bottom + t_core * (z_top - z_bottom)
        
        if z_k < -1.15:
            # Lower stick attachment stem
            r_base = 0.11 + 0.02 * math.cos(z_k * 8.0)
        elif z_k <= 1.15:
            # Main body inner shaft
            t_body = (z_k - (-1.15)) / (1.15 - (-1.15))
            r_base = 0.28 * get_pinecone_radius(t_body) + 0.06
        else:
            # Apex tip
            r_base = 0.06
            
        current_ring = []
        for m in range(n_seg):
            angle = (m / n_seg) * 2.0 * math.pi
            # Rough bark noise
            r_noise = r_base * (1.0 + 0.05 * math.sin(5.0 * angle + 8.0 * z_k))
            x = r_noise * math.cos(angle)
            y = r_noise * math.sin(angle)
            v = bm.verts.new((x, y, z_k))
            current_ring.append(v)
            
        ring_verts.append(current_ring)
        
    # Connect cylinder faces
    for k in range(n_rings - 1):
        r1 = ring_verts[k]
        r2 = ring_verts[k + 1]
        for m in range(n_seg):
            m_next = (m + 1) % n_seg
            bm.faces.new([r1[m], r1[m_next], r2[m_next], r2[m]])
            
    # Bottom cap
    v_bot_center = bm.verts.new((0.0, 0.0, z_bottom))
    for m in range(n_seg):
        m_next = (m + 1) % n_seg
        bm.faces.new([v_bot_center, ring_verts[0][m_next], ring_verts[0][m]])
        
    # Top cap
    v_top_center = bm.verts.new((0.0, 0.0, z_top))
    for m in range(n_seg):
        m_next = (m + 1) % n_seg
        bm.faces.new([v_top_center, ring_verts[-1][m], ring_verts[-1][m_next]])


def create_pinecone():
    # 1. Reset scene safe state
    bpy.ops.object.select_all(action='SELECT')
    bpy.ops.object.delete()
    bpy.context.scene.cursor.location = (0, 0, 0)

    # 2. Generate scale template geometry
    template_verts, template_faces = generate_scale_template(nu=11, nv=7)
    
    master_bm = bmesh.new()
    random.seed(42)
    
    # 3. Parameters for phyllotaxis spiral distribution
    N_SCALES = 165
    GOLDEN_ANGLE = 2.3999632297286533  # rad (~137.50776 degrees)
    Z_MIN = -1.15
    Z_MAX = 1.15
    
    for i in range(N_SCALES):
        t = i / (N_SCALES - 1)
        z_pos = Z_MIN + t * (Z_MAX - Z_MIN)
        
        r_env = get_pinecone_radius(t)
        
        # Fibonacci spiral angle around vertical Z axis
        theta = i * GOLDEN_ANGLE + random.uniform(-0.025, 0.025)
        
        # Pitch angle (upward flare)
        if t < 0.12:
            frac = t / 0.12
            pitch = math.radians(-6.0 + frac * 20.0)
        elif t < 0.80:
            frac = (t - 0.12) / 0.68
            pitch = math.radians(14.0 + math.sin(frac * math.pi) * 12.0)
        else:
            frac = (t - 0.80) / 0.20
            pitch = math.radians(26.0 + (frac ** 1.3) * 45.0)
            
        pitch += random.uniform(-0.03, 0.03)
        roll = random.uniform(-0.04, 0.04)
        
        # Scale dimensions tailored to height position
        scale_x = r_env * 0.95 * random.uniform(0.96, 1.04)
        
        w_factor = 0.72 * r_env * (0.65 + 0.35 * math.sin(t * math.pi))
        if t < 0.08:
            w_factor *= (0.6 + 0.4 * (t / 0.08))
        if t > 0.85:
            w_factor *= (1.0 - 0.4 * ((t - 0.85) / 0.15))
        scale_y = w_factor * random.uniform(0.96, 1.04)
        
        scale_z = (0.7 + 0.3 * r_env) * random.uniform(0.95, 1.05)
        
        # Anchored inside central stem core
        r_attach = r_env * 0.26 + 0.02
        
        # Transformation matrices
        mat_trans = Matrix.Translation(Vector((
            r_attach * math.cos(theta),
            r_attach * math.sin(theta),
            z_pos
        )))
        mat_rot_z = Matrix.Rotation(theta, 4, 'Z')
        mat_rot_y = Matrix.Rotation(-pitch, 4, 'Y')
        mat_rot_x = Matrix.Rotation(roll, 4, 'X')
        mat_scale = Matrix.Diagonal((scale_x, scale_y, scale_z, 1.0))
        
        transform_mat = mat_trans @ mat_rot_z @ mat_rot_y @ mat_rot_x @ mat_scale
        
        # Append transformed scale vertices to master bmesh
        v_mapping = []
        for vx, vy, vz in template_verts:
            vec = transform_mat @ Vector((vx, vy, vz))
            v_mapping.append(master_bm.verts.new(vec))
            
        # Append scale faces to master bmesh
        for f_indices in template_faces:
            master_bm.faces.new([v_mapping[idx] for idx in f_indices])
            
    # 4. Add central core stem
    build_core_stem(master_bm, Z_MIN - 0.35, Z_MAX + 0.1)
    
    master_bm.verts.ensure_lookup_table()
    master_bm.faces.ensure_lookup_table()
    
    # Recalculate face normals
    bmesh.ops.recalc_face_normals(master_bm, faces=master_bm.faces)
    
    # 5. Create final Blender object
    mesh = bpy.data.meshes.new("Pinecone_Mesh")
    master_bm.to_mesh(mesh)
    master_bm.free()
    
    pinecone_obj = bpy.data.objects.new("Pinecone", mesh)
    bpy.context.collection.objects.link(pinecone_obj)
    
    # Set context active object explicitly
    bpy.context.view_layer.objects.active = pinecone_obj
    pinecone_obj.select_set(True)
    
    # Add Subdivision Surface modifier for natural organic curvature
    subsurf = pinecone_obj.modifiers.new(name="Subsurf", type='SUBSURF')
    subsurf.levels = 1
    subsurf.render_levels = 2
    
    # Smooth shading
    bpy.ops.object.shade_smooth()

    return pinecone_obj


# Execute construction
create_pinecone()
