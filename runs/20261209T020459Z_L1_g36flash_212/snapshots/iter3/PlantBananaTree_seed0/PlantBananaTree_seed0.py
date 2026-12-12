import bpy
import math
from mathutils import Vector

# Clear existing objects in the scene
if bpy.context.active_object and bpy.context.active_object.mode != 'OBJECT':
    bpy.ops.object.mode_set(mode='OBJECT')
bpy.ops.object.select_all(action='SELECT')
bpy.ops.object.delete(use_global=False)

# Central spine Bezier control points defining the continuous trajectory
# from the ground base up through the petiole and along the leaf midrib
SPINE_CONTROL_POINTS = [
    Vector((0.0, -0.35, 0.00)),  # Base at ground plane
    Vector((0.0, -0.30, 0.25)),  # Lower petiole rising vertically
    Vector((0.0, -0.16, 0.62)),  # Petiole arching gracefully forward/upward
    Vector((0.0, 0.25, 1.05)),   # Leaf midrib climbing to peak
    Vector((0.0, 0.85, 1.15)),   # Leaf midrib peak arch
    Vector((0.0, 1.55, 0.60))    # Leaf tip gently drooping downward
]

BLADE_START_T = 0.32  # Transition parameter along spine where leaf blade starts

def evaluate_spine(t):
    """Evaluates position on the continuous Bezier spine at parameter t in [0, 1]."""
    pts = SPINE_CONTROL_POINTS
    n = len(pts) - 1
    t = max(0.0, min(1.0, t))
    pos = Vector((0.0, 0.0, 0.0))
    for i, p in enumerate(pts):
        coeff = math.comb(n, i) * ((1.0 - t) ** (n - i)) * (t ** i)
        pos += coeff * p
    return pos

def evaluate_spine_frame(t):
    """Computes tangent, normal, and binormal frame vectors along the spine curve."""
    pts = SPINE_CONTROL_POINTS
    n = len(pts) - 1
    t = max(0.0, min(1.0, t))
    
    # First derivative of Bezier curve
    tangent = Vector((0.0, 0.0, 0.0))
    for i in range(n):
        coeff = math.comb(n - 1, i) * ((1.0 - t) ** (n - 1 - i)) * (t ** i)
        tangent += coeff * n * (pts[i + 1] - pts[i])
    tangent.normalize()
    
    # Lateral axis is orthogonal to the Y-Z plane
    binormal = Vector((1.0, 0.0, 0.0))
    
    # Upward/outward normal orthogonal to tangent in Y-Z plane
    normal = Vector((0.0, -tangent.z, tangent.y))
    if normal.z < 0:
        normal = -normal
    normal.normalize()
    
    return tangent, normal, binormal

def create_banana_blade():
    """Generates the main leaf blade seamlessly integrated along the upper spine curve."""
    Nu = 140  # Resolution along blade length
    Nv = 44   # Resolution across blade width
    
    verts = []
    faces = []
    
    W_max = 0.235  # Maximum half-width of blade
    
    for i in range(Nu):
        u = i / (Nu - 1)
        # Spine parameter t from blade start to tip
        t = BLADE_START_T + u * (1.0 - BLADE_START_T)
        
        center = evaluate_spine(t)
        tangent, normal, binormal = evaluate_spine_frame(t)
        
        # Blade width envelope (tapered base, full middle, elegant pointed tip)
        w_scale = math.sin(math.pi * (u ** 0.58)) * (1.0 - 0.22 * u)
        
        for j in range(Nv):
            v = -1.0 + 2.0 * j / (Nv - 1)
            abs_v = abs(v)
            
            # X displacement along binormal vector
            x_offset = v * W_max * w_scale
            
            # Leaf section profile offsets along normal vector
            z_vshape = 0.075 * abs_v * (1.0 - 0.35 * u) * w_scale
            z_droop = -0.10 * (abs_v ** 2.2) * (0.25 + 0.75 * u) * w_scale
            
            # Fine parallel venation (angled towards tip)
            u_vein = u - 0.10 * abs_v
            z_vein = 0.0026 * math.cos(u_vein * math.pi * 90.0) * (1.0 - 0.6 * abs_v) * w_scale
            
            # Midrib indentation channel on top surface
            if abs_v < 0.12:
                z_groove = -0.007 * (1.0 - (abs_v / 0.12) ** 2) * (1.0 - 0.5 * u)
            else:
                z_groove = 0.0
                
            # Margin waviness
            z_wave = 0.004 * math.sin(u * math.pi * 15.0) * (abs_v ** 2)
            
            h_offset = z_vshape + z_droop + z_vein + z_groove + z_wave
            
            pos = center + x_offset * binormal + h_offset * normal
            verts.append((pos.x, pos.y, pos.z))
            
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
    """Generates the structural midrib cylinder underneath the leaf blade."""
    N_steps = 100
    N_sides = 12
    
    verts = []
    faces = []
    
    for i in range(N_steps):
        u = i / (N_steps - 1)
        t = BLADE_START_T + u * (1.0 - BLADE_START_T)
        
        center = evaluate_spine(t)
        tangent, normal, binormal = evaluate_spine_frame(t)
        
        # Midrib tapers towards the leaf tip
        radius = 0.016 * (1.0 - 0.85 * u)
        midrib_center = center - 0.004 * normal
        
        for j in range(N_sides):
            angle = 2.0 * math.pi * j / N_sides
            dx = radius * math.sin(angle)
            dn = -radius * math.cos(angle)
            pos = midrib_center + dx * binormal + dn * normal
            verts.append((pos.x, pos.y, pos.z))
            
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
    """Generates the smoothly curving petiole stem with flared ground base and U-channel cross section."""
    N_steps = 40
    N_cross = 16
    
    verts = []
    faces = []
    
    for i in range(N_steps):
        t_factor = i / (N_steps - 1)
        t = t_factor * BLADE_START_T
        
        center = evaluate_spine(t)
        tangent, normal, binormal = evaluate_spine_frame(t)
        
        # Stem width flares smoothly at ground base (t_factor = 0)
        base_flare = (1.0 - t_factor) ** 1.8
        radius = 0.020 + 0.022 * base_flare
        
        for j in range(N_cross):
            theta = -math.pi * 0.70 + (math.pi * 1.40) * (j / (N_cross - 1))
            
            x_off = radius * math.sin(theta)
            # Concave U-channel section along upper side of petiole
            h_off = -radius * math.cos(theta) * 0.75 + 0.005 * math.cos(2.0 * theta)
            
            pos = center + x_off * binormal + h_off * normal
            
            # Flatten bottom edge flush to ground level
            if i == 0:
                pos.z = max(0.0, pos.z)
                
            verts.append((pos.x, pos.y, pos.z))
            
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

def create_base_sheaths():
    """Generates realistic pseudostem sheaths wrapping around the ground connection."""
    objects = []
    
    # Sheath definitions: (height, base_radius, top_radius, angle_offset)
    sheath_params = [
        (0.25, 0.048, 0.030, 0.0),
        (0.17, 0.055, 0.036, 2.1),
        (0.11, 0.062, 0.042, -1.8)
    ]
    
    for k, (height, r_base, r_top, angle_offset) in enumerate(sheath_params):
        N_steps = 20
        N_cross = 16
        verts = []
        faces = []
        
        for i in range(N_steps):
            t_s = i / (N_steps - 1)
            z_pos = height * t_s
            r = r_base * (1.0 - t_s) + r_top * t_s
            
            for j in range(N_cross):
                a = angle_offset + (-math.pi * 0.65 + (math.pi * 1.30) * (j / (N_cross - 1)))
                x = r * math.sin(a)
                y = -0.35 + r * math.cos(a)
                verts.append((x, y, z_pos))
                
        for i in range(N_steps - 1):
            for j in range(N_cross - 1):
                v0 = i * N_cross + j
                v1 = v0 + 1
                v2 = (i + 1) * N_cross + j + 1
                v3 = (i + 1) * N_cross + j
                faces.append((v0, v1, v2, v3))
                
        mesh = bpy.data.meshes.new(f"SheathMesh_{k}")
        mesh.from_pydata(verts, [], faces)
        mesh.update()
        
        objects.append(bpy.data.objects.new(f"BananaSheath_{k}", mesh))
        
    return objects

def main():
    collection = bpy.context.collection
    
    # Construct geometry elements
    blade_obj = create_banana_blade()
    midrib_obj = create_underside_midrib()
    petiole_obj = create_petiole_stem()
    sheath_objs = create_base_sheaths()
    
    all_objs = [blade_obj, midrib_obj, petiole_obj] + sheath_objs
    
    for obj in all_objs:
        collection.objects.link(obj)
        obj.select_set(True)
        
    # Apply modifiers to blade for depth and smooth curvature
    solid_mod = blade_obj.modifiers.new(name="Solidify", type='SOLIDIFY')
    solid_mod.thickness = 0.0018
    
    subsurf_blade = blade_obj.modifiers.new(name="Subsurf", type='SUBSURF')
    subsurf_blade.levels = 1
    subsurf_blade.render_levels = 2
    
    subsurf_petiole = petiole_obj.modifiers.new(name="Subsurf", type='SUBSURF')
    subsurf_petiole.levels = 1
    subsurf_petiole.render_levels = 2

    # Enable smooth shading across all generated surfaces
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
    final_obj.rotation_euler = (math.radians(5), math.radians(0), math.radians(-25))

if __name__ == "__main__":
    main()
