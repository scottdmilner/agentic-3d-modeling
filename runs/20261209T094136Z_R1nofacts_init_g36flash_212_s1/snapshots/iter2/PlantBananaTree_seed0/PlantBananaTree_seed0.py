import bpy
import math
from mathutils import Vector

# Clear existing objects in the scene
if bpy.context.active_object and bpy.context.active_object.mode != 'OBJECT':
    bpy.ops.object.mode_set(mode='OBJECT')
bpy.ops.object.select_all(action='SELECT')
bpy.ops.object.delete(use_global=False)

def get_blade_centerline(u, L=1.55):
    """Calculates the leaf blade centerline position for parameter u in [0, 1]."""
    y = u * L
    # Continuous sweeping arch: starts at (0, 0.72) with forward/upward slope and arches down smoothly
    z = 0.72 + 0.25 * y - 0.38 * (y ** 1.45)
    return y, z

def get_petiole_point_and_frame(t):
    """Calculates petiole curve point and oriented coordinate frame (tangent, normal, binormal) for t in [0, 1]."""
    # Cubic Bezier control points ensuring C1 smooth continuity into the leaf midrib at t=1
    P0 = Vector((0.0, -0.18, 0.05))
    P1 = Vector((0.0, -0.18, 0.38))
    P2 = Vector((0.0, -0.09, 0.6975))
    P3 = Vector((0.0, 0.0, 0.72))
    
    # Bezier point
    B = ((1-t)**3)*P0 + 3*((1-t)**2)*t*P1 + 3*(1-t)*(t**2)*P2 + (t**3)*P3
    
    # Tangent vector dB/dt
    dB = 3*((1-t)**2)*(P1-P0) + 6*(1-t)*t*(P2-P1) + 3*(t**2)*(P3-P2)
    tangent = dB.normalized()
    
    # Coordinate frame perpendicular to petiole direction
    normal = Vector((1.0, 0.0, 0.0))
    binormal = tangent.cross(normal).normalized()
    
    return B, tangent, normal, binormal

def create_banana_blade():
    """Generates the main banana leaf blade with fine parallel venation and natural curvature."""
    Nu = 140  # Segments along length for fine vein resolution
    Nv = 44   # Segments across width
    L = 1.55  # Blade length
    max_half_width = 0.24  # Maximum half-width of blade
    
    verts = []
    faces = []
    
    for i in range(Nu):
        u = i / (Nu - 1)
        y_center, z_center = get_blade_centerline(u, L)
        
        # Leaf profile width scaling (tapered base, wide middle, elegant pointed tip)
        w_scale = math.sin(math.pi * (u ** 0.58)) * (1.0 - 0.26 * u)
        
        for j in range(Nv):
            v = -1.0 + 2.0 * j / (Nv - 1)
            abs_v = abs(v)
            
            # Lateral position across width
            x_pos = v * max_half_width * w_scale
            
            # Natural leaf cross-section: slight V-shape from midrib + droop toward margins
            z_vshape = 0.07 * abs_v * (1.0 - 0.4 * u) * w_scale
            z_droop = -0.10 * (abs_v ** 2.2) * (0.3 + 0.7 * u) * w_scale
            
            # Fine parallel venation (angled from midrib to edge)
            u_vein = u - 0.10 * abs_v
            vein_freq = 95.0
            vein_disp = 0.0025 * math.cos(u_vein * math.pi * vein_freq) * (1.0 - 0.7 * abs_v) * w_scale
            
            # Upper midrib indentation channel
            if abs_v < 0.12:
                t_m = abs_v / 0.12
                z_groove = -0.008 * (1.0 - t_m * t_m) * (1.0 - 0.5 * u)
            else:
                z_groove = 0.0
                
            # Subtle edge waviness along leaf margin
            z_wave = 0.004 * math.sin(u * math.pi * 14.0) * (abs_v ** 2)
            
            z_pos = z_center + z_vshape + z_droop + vein_disp + z_groove + z_wave
            
            verts.append((x_pos, y_center, z_pos))
            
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

def create_underside_midrib():
    """Generates the prominent midrib running underneath the leaf center smoothly from blade base to tip."""
    N_steps = 110
    N_sides = 12
    L = 1.55
    
    verts = []
    faces = []
    
    for i in range(N_steps):
        u = i / (N_steps - 1)
        y_center, z_center = get_blade_centerline(u, L)
        
        # Tapering radius of midrib from base to tip
        radius = 0.014 * (1.0 - 0.82 * u)
        center = Vector((0.0, y_center, z_center - 0.004))
        
        for j in range(N_sides):
            angle = 2.0 * math.pi * j / N_sides
            dx = radius * math.sin(angle)
            dz = -radius * math.cos(angle)
            verts.append((center.x + dx, center.y, center.z + dz))
            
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

def create_petiole_stem():
    """Generates the petiole stem curving smoothly from the pseudostem into the leaf blade."""
    N_steps = 60
    N_cross = 16
    
    verts = []
    faces = []
    
    for i in range(N_steps):
        t = i / (N_steps - 1)
        pos, tangent, normal, binormal = get_petiole_point_and_frame(t)
        
        # Stem width and depth taper slightly upwards
        w = 0.042 * (1.0 - 0.35 * t)
        d = 0.032 * (1.0 - 0.35 * t)
        
        for j in range(N_cross):
            # U-channel cross section angle
            theta = -math.pi * 0.68 + (math.pi * 1.36) * (j / (N_cross - 1))
            
            x_off = w * math.sin(theta)
            z_off = -d * math.cos(theta)
            
            v_pos = pos + normal * x_off + binormal * z_off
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

def create_pseudostem():
    """Generates a solid, smooth pseudostem trunk at the base with natural sheath wrapping layers."""
    N_rings = 36
    N_around = 24
    
    verts = []
    faces = []
    
    z_min = -0.02
    z_max = 0.38
    
    # Center axis offset of pseudostem trunk
    base_y = -0.18
    
    for i in range(N_rings):
        t_z = i / (N_rings - 1)
        z_pos = z_min + t_z * (z_max - z_min)
        
        # Trunk radius flares near ground level and tapers upward into the petiole
        base_radius = 0.062 * (1.0 + 0.35 * math.exp(-t_z * 7.0)) * (1.0 - 0.38 * t_z)
        
        for j in range(N_around):
            angle = 2.0 * math.pi * j / N_around
            
            # Sculpt subtle natural sheath lip overlaps into the single continuous solid mesh surface
            sheath_ridge = 0.0035 * math.sin(t_z * math.pi * 5.0) * math.sin(angle * 1.5 + t_z)
            r = base_radius + sheath_ridge
            
            # Slightly flattened oval trunk cross-section
            x_pos = r * 0.92 * math.cos(angle)
            y_pos = base_y + r * 1.05 * math.sin(angle)
            
            verts.append((x_pos, y_pos, z_pos))
            
    # Side quads along the trunk cylinder
    for i in range(N_rings - 1):
        for j in range(N_around):
            j_next = (j + 1) % N_around
            v0 = i * N_around + j
            v1 = i * N_around + j_next
            v2 = (i + 1) * N_around + j_next
            v3 = (i + 1) * N_around + j
            faces.append((v0, v1, v2, v3))
            
    # Bottom cap vertex to seal base tightly at ground level
    bottom_center_idx = len(verts)
    verts.append((0.0, base_y, z_min))
    for j in range(N_around):
        j_next = (j + 1) % N_around
        faces.append((bottom_center_idx, j_next, j))
        
    mesh = bpy.data.meshes.new("PseudostemMesh")
    mesh.from_pydata(verts, [], faces)
    mesh.update()
    
    return bpy.data.objects.new("BananaPseudostem", mesh)

def main():
    collection = bpy.context.collection
    
    # Generate geometry components
    blade_obj = create_banana_blade()
    midrib_obj = create_underside_midrib()
    petiole_obj = create_petiole_stem()
    pseudostem_obj = create_pseudostem()
    
    all_objs = [blade_obj, midrib_obj, petiole_obj, pseudostem_obj]
    
    for obj in all_objs:
        collection.objects.link(obj)
        obj.select_set(True)
        
    # Apply modifiers to blade for natural depth and smooth curve
    solid_mod = blade_obj.modifiers.new(name="Solidify", type='SOLIDIFY')
    solid_mod.thickness = 0.0016
    
    subsurf_blade = blade_obj.modifiers.new(name="Subsurf", type='SUBSURF')
    subsurf_blade.levels = 1
    subsurf_blade.render_levels = 2
    
    subsurf_petiole = petiole_obj.modifiers.new(name="Subsurf", type='SUBSURF')
    subsurf_petiole.levels = 1
    subsurf_petiole.render_levels = 2

    subsurf_pseudostem = pseudostem_obj.modifiers.new(name="Subsurf", type='SUBSURF')
    subsurf_pseudostem.levels = 1
    subsurf_pseudostem.render_levels = 2

    # Set smooth shading for all created meshes
    for obj in all_objs:
        mesh = obj.data
        for poly in mesh.polygons:
            poly.use_smooth = True

    # Join into a single cohesive young banana plant object
    bpy.context.view_layer.objects.active = blade_obj
    bpy.ops.object.join()
    
    final_obj = bpy.context.active_object
    final_obj.name = "Young_Banana_Plant"
    
    # Orient slightly to enhance side perspective viewing
    final_obj.rotation_euler = (math.radians(5), math.radians(0), math.radians(-25))

if __name__ == "__main__":
    main()
