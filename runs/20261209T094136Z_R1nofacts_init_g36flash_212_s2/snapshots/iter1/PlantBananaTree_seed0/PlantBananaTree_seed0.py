import bpy
import math
from mathutils import Vector

# Clear existing objects in the scene
if bpy.context.active_object and bpy.context.active_object.mode != 'OBJECT':
    bpy.ops.object.mode_set(mode='OBJECT')
bpy.ops.object.select_all(action='SELECT')
bpy.ops.object.delete(use_global=False)

# -----------------------------------------------------------------------------
# Plant Central Spine (C1-continuous curve from ground to leaf tip)
# -----------------------------------------------------------------------------
# Petiole control points (Ground z=0 to leaf junction z=0.70)
A0 = Vector((0.0, -0.22, 0.00))
A1 = Vector((0.0, -0.22, 0.32))
A2 = Vector((0.0, -0.14, 0.56))
A3 = Vector((0.0,  0.00, 0.70))

# Blade control points (Leaf base to tip)
# B1 is aligned with (A3 - A2) to ensure a perfectly smooth C1 curve transition
B0 = A3
B1 = B0 + (A3 - A2) * 1.3
B2 = Vector((0.0,  0.80, 0.85))
B3 = Vector((0.0,  1.55, 0.38))

def eval_bezier_cubic(P0, P1, P2, P3, t):
    """Evaluates a cubic Bezier curve point and normalized tangent at t in [0, 1]."""
    omt = 1.0 - t
    omt2 = omt * omt
    omt3 = omt2 * omt
    t2 = t * t
    t3 = t2 * t
    
    x = omt3 * P0.x + 3 * omt2 * t * P1.x + 3 * omt * t2 * P2.x + t3 * P3.x
    y = omt3 * P0.y + 3 * omt2 * t * P1.y + 3 * omt * t2 * P2.y + t3 * P3.y
    z = omt3 * P0.z + 3 * omt2 * t * P1.z + 3 * omt * t2 * P2.z + t3 * P3.z
    pos = Vector((x, y, z))
    
    dx = 3 * omt2 * (P1.x - P0.x) + 6 * omt * t * (P2.x - P1.x) + 3 * t2 * (P3.x - P2.x)
    dy = 3 * omt2 * (P1.y - P0.y) + 6 * omt * t * (P2.y - P1.y) + 3 * t2 * (P3.y - P2.y)
    dz = 3 * omt2 * (P1.z - P0.z) + 6 * omt * t * (P2.z - P1.z) + 3 * t2 * (P3.z - P2.z)
    tangent = Vector((dx, dy, dz)).normalized()
    
    return pos, tangent

def get_curve_frame(tangent):
    """Calculates local coordinate frame (Binormal, Normal, Tangent) along YZ plane curve."""
    # Binormal points across blade width (X axis)
    binormal = Vector((1.0, 0.0, 0.0))
    # Normal points upward/perpendicular to stem in YZ plane
    normal = Vector((0.0, -tangent.z, tangent.y)).normalized()
    return binormal, normal

# -----------------------------------------------------------------------------
# 1. Leaf Blade Generation
# -----------------------------------------------------------------------------
def create_banana_blade():
    """Generates leaf blade surface attached seamlessly to the spine curve."""
    Nu = 140  # Resolution along length
    Nv = 44   # Resolution across width
    max_half_width = 0.24
    
    verts = []
    faces = []
    
    for i in range(Nu):
        u = i / (Nu - 1)
        pos, tangent = eval_bezier_cubic(B0, B1, B2, B3, u)
        B_vec, N_vec = get_curve_frame(tangent)
        
        # Blade width scaling (tapered base, wide middle, pointed tip)
        w_scale = math.sin(math.pi * (u ** 0.55)) * (1.0 - 0.25 * u) * max_half_width
        
        for j in range(Nv):
            v = -1.0 + 2.0 * j / (Nv - 1)
            abs_v = abs(v)
            
            x_offset = v * w_scale
            
            # Cross-sectional leaf shape: V-shape groove + drooping margins
            z_vshape = 0.07 * abs_v * (1.0 - 0.4 * u) * w_scale
            z_droop = -0.10 * (abs_v ** 2.2) * (0.3 + 0.7 * u) * w_scale
            
            # Fine parallel venation (angled at ~75 deg from midrib)
            u_vein = u - 0.10 * abs_v
            vein_disp = 0.0025 * math.cos(u_vein * math.pi * 90.0) * (1.0 - 0.6 * abs_v) * w_scale
            
            # Central midrib groove channel on top surface
            if abs_v < 0.12:
                t_g = abs_v / 0.12
                z_groove = -0.008 * (1.0 - t_g * t_g) * (1.0 - 0.4 * u)
            else:
                z_groove = 0.0
                
            # Subtle edge waviness along margins
            z_wave = 0.004 * math.sin(u * math.pi * 14.0) * (abs_v ** 2) * w_scale
            
            off_N = z_vshape + z_droop + vein_disp + z_groove + z_wave
            v_pos = pos + x_offset * B_vec + off_N * N_vec
            verts.append((v_pos.x, v_pos.y, v_pos.z))
            
    for i in range(Nu - 1):
        for j in range(Nv - 1):
            v0 = i * Nv + j
            v1 = v0 + 1
            v2 = (i + 1) * Nv + j + 1
            v3 = (i + 1) * Nv + j
            faces.append((v0, v1, v2, v3))
            
    mesh = bpy.data.meshes.new("BananaBladeMesh")
    mesh.from_pydata(verts, [], faces)
    mesh.update()
    
    return bpy.data.objects.new("BananaBlade", mesh)

# -----------------------------------------------------------------------------
# 2. Underside Midrib Generation
# -----------------------------------------------------------------------------
def create_underside_midrib():
    """Generates prominent semi-cylindrical midrib running underneath the leaf blade."""
    N_steps = 100
    N_sides = 12
    
    verts = []
    faces = []
    
    for i in range(N_steps):
        u = i / (N_steps - 1)
        pos, tangent = eval_bezier_cubic(B0, B1, B2, B3, u)
        B_vec, N_vec = get_curve_frame(tangent)
        
        # Midrib radius tapering toward leaf tip
        r = 0.016 * (1.0 - 0.8 * u)
        
        for j in range(N_sides):
            angle = 2.0 * math.pi * j / N_sides
            dx = r * math.cos(angle)
            dn = -r * math.sin(angle)  # Sits mainly on underside (-N_vec)
            
            v_pos = pos + dx * B_vec + dn * N_vec
            verts.append((v_pos.x, v_pos.y, v_pos.z))
            
    for i in range(N_steps - 1):
        for j in range(N_sides):
            j_next = (j + 1) % N_sides
            v0 = i * N_sides + j
            v1 = i * N_sides + j_next
            v2 = (i + 1) * N_sides + j_next
            v3 = (i + 1) * N_sides + j
            faces.append((v0, v1, v2, v3))
            
    mesh = bpy.data.meshes.new("MidribMesh")
    mesh.from_pydata(verts, [], faces)
    mesh.update()
    
    return bpy.data.objects.new("BananaMidrib", mesh)

# -----------------------------------------------------------------------------
# 3. Petiole Stem Generation (Smooth curve into leaf base)
# -----------------------------------------------------------------------------
def create_petiole_stem():
    """Generates the U-channel petiole stem flowing smoothly into the leaf blade base."""
    N_steps = 60
    N_cross = 16
    
    verts = []
    faces = []
    
    for i in range(N_steps):
        t = i / (N_steps - 1)
        pos, tangent = eval_bezier_cubic(A0, A1, A2, A3, t)
        B_vec, N_vec = get_curve_frame(tangent)
        
        # Width and depth transition smoothly from pseudostem base to leaf midrib base
        w = 0.018 + 0.022 * ((1.0 - t) ** 1.2)
        depth = 0.016 + 0.014 * ((1.0 - t) ** 1.2)
        
        for j in range(N_cross):
            theta = -math.pi * 0.72 + (math.pi * 1.44) * (j / (N_cross - 1))
            
            dx = w * math.sin(theta)
            dn = -depth * math.cos(theta)
            
            v_pos = pos + dx * B_vec + dn * N_vec
            verts.append((v_pos.x, v_pos.y, v_pos.z))
            
    for i in range(N_steps - 1):
        for j in range(N_cross - 1):
            v0 = i * N_cross + j
            v1 = v0 + 1
            v2 = (i + 1) * N_cross + j + 1
            v3 = (i + 1) * N_cross + j
            faces.append((v0, v1, v2, v3))
            
    mesh = bpy.data.meshes.new("PetioleMesh")
    mesh.from_pydata(verts, [], faces)
    mesh.update()
    
    return bpy.data.objects.new("BananaPetiole", mesh)

# -----------------------------------------------------------------------------
# 4. Continuous Pseudostem Base Sheaths
# -----------------------------------------------------------------------------
def create_sheath_layer(name, t_min, t_max, r_base, r_top, wrap_angle_deg, center_angle, wall_thickness):
    """Generates a solid, volumetric sheath wrapping continuously around the stem base."""
    N_height = 24
    N_arc = 18
    
    verts = []
    faces = []
    
    wrap_rad = math.radians(wrap_angle_deg)
    center_rad = math.radians(center_angle)
    
    # Outer (side 0) and Inner (side 1) volumetric surfaces
    for side in [0, 1]:
        r_delta = (wall_thickness / 2.0) if side == 0 else (-wall_thickness / 2.0)
        
        for i in range(N_height):
            s = i / (N_height - 1)
            t = t_min + s * (t_max - t_min)
            pos, tangent = eval_bezier_cubic(A0, A1, A2, A3, t)
            B_vec, N_vec = get_curve_frame(tangent)
            
            # Base flare and top taper
            base_flare = 0.016 * math.exp(-4.5 * s)
            top_thin = (1.0 - 0.18 * s)
            r = (r_base * (1.0 - s) + r_top * s + base_flare) * top_thin + r_delta
            
            for j in range(N_arc):
                arc_factor = -0.5 + j / (N_arc - 1)
                angle = center_rad + arc_factor * wrap_rad
                
                dx = r * math.cos(angle)
                dn = r * math.sin(angle)
                
                # Smoothly taper inner wall at the top rim
                if s > 0.82 and side == 1:
                    rim_taper = (1.0 - s) / 0.18
                    r_in = (r_base * (1.0 - s) + r_top * s + base_flare) * top_thin - (wall_thickness / 2.0) * rim_taper
                    dx = r_in * math.cos(angle)
                    dn = r_in * math.sin(angle)
                    
                v_pos = pos + dx * B_vec + dn * N_vec
                verts.append((v_pos.x, v_pos.y, v_pos.z))

    stride = N_height * N_arc
    # Outer wall faces
    for i in range(N_height - 1):
        for j in range(N_arc - 1):
            v0 = i * N_arc + j
            v1 = v0 + 1
            v2 = (i + 1) * N_arc + j + 1
            v3 = (i + 1) * N_arc + j
            faces.append((v0, v1, v2, v3))
            
            w0 = stride + i * N_arc + j
            w1 = w0 + 1
            w2 = stride + (i + 1) * N_arc + j + 1
            w3 = stride + (i + 1) * N_arc + j
            faces.append((w0, w3, w2, w1))  # Inner wall inverted winding

    # Top rim cap
    i_top = N_height - 1
    for j in range(N_arc - 1):
        vo0 = i_top * N_arc + j
        vo1 = vo0 + 1
        vi0 = stride + i_top * N_arc + j
        vi1 = vi0 + 1
        faces.append((vo0, vo1, vi1, vi0))
        
    # Side edge caps
    for i in range(N_height - 1):
        # Left edge
        vo0 = i * N_arc
        vo1 = (i + 1) * N_arc
        vi0 = stride + i * N_arc
        vi1 = stride + (i + 1) * N_arc
        faces.append((vo0, vi0, vi1, vo1))
        
        # Right edge
        j_last = N_arc - 1
        vo0 = i * N_arc + j_last
        vo1 = (i + 1) * N_arc + j_last
        vi0 = stride + i * N_arc + j_last
        vi1 = stride + (i + 1) * N_arc + j_last
        faces.append((vo0, vo1, vi1, vi0))

    # Bottom ground cap
    for j in range(N_arc - 1):
        vo0 = j
        vo1 = j + 1
        vi0 = stride + j
        vi1 = stride + j + 1
        faces.append((vo0, vi0, vi1, vo1))

    mesh = bpy.data.meshes.new(f"{name}Mesh")
    mesh.from_pydata(verts, [], faces)
    mesh.update()
    
    return bpy.data.objects.new(name, mesh)

def create_pseudostem_assembly():
    """Builds multi-layered overlapping pseudostem base sheaths."""
    # Inner primary sheath wrapping around petiole base
    s1 = create_sheath_layer("InnerSheath", t_min=0.0, t_max=0.55, r_base=0.048, r_top=0.032,
                             wrap_angle_deg=280, center_angle=180, wall_thickness=0.005)
    
    # Outer secondary sheath wrapping lower pseudostem
    s2 = create_sheath_layer("OuterSheath", t_min=0.0, t_max=0.32, r_base=0.058, r_top=0.042,
                             wrap_angle_deg=290, center_angle=0, wall_thickness=0.006)
                             
    return [s1, s2]

# -----------------------------------------------------------------------------
# Main Assembly Script
# -----------------------------------------------------------------------------
def main():
    collection = bpy.context.collection
    
    blade_obj = create_banana_blade()
    midrib_obj = create_underside_midrib()
    petiole_obj = create_petiole_stem()
    sheath_objs = create_pseudostem_assembly()
    
    all_objs = [blade_obj, midrib_obj, petiole_obj] + sheath_objs
    
    for obj in all_objs:
        collection.objects.link(obj)
        obj.select_set(True)
        
    # Apply leaf blade solidify modifier for natural thickness
    solid_mod = blade_obj.modifiers.new(name="Solidify", type='SOLIDIFY')
    solid_mod.thickness = 0.0016
    
    # Apply subdivision surfaces for smooth organic curves
    subsurf_blade = blade_obj.modifiers.new(name="Subsurf", type='SUBSURF')
    subsurf_blade.levels = 1
    subsurf_blade.render_levels = 2
    
    subsurf_petiole = petiole_obj.modifiers.new(name="Subsurf", type='SUBSURF')
    subsurf_petiole.levels = 1
    subsurf_petiole.render_levels = 2

    # Enable smooth shading on all generated meshes
    for obj in all_objs:
        mesh = obj.data
        for poly in mesh.polygons:
            poly.use_smooth = True

    # Join into a single unified young banana plant object
    bpy.context.view_layer.objects.active = blade_obj
    bpy.ops.object.join()
    
    final_obj = bpy.context.active_object
    final_obj.name = "Young_Banana_Plant"
    
    # Orient for optimal side-perspective viewing
    final_obj.rotation_euler = (math.radians(4), math.radians(0), math.radians(-22))

if __name__ == "__main__":
    main()
