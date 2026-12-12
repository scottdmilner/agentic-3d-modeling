import bpy
import math
from mathutils import Vector

# Clear existing objects in the scene
if bpy.context.active_object and bpy.context.active_object.mode != 'OBJECT':
    bpy.ops.object.mode_set(mode='OBJECT')
bpy.ops.object.select_all(action='SELECT')
bpy.ops.object.delete(use_global=False)

def create_banana_blade():
    """Generates the main banana leaf blade with fine parallel venation and natural curvature."""
    Nu = 140  # Segments along length for fine vein resolution
    Nv = 44   # Segments across width
    
    L = 1.55  # Blade length
    max_half_width = 0.23  # Maximum half-width of blade
    
    verts = []
    faces = []
    
    for i in range(Nu):
        u = i / (Nu - 1)
        
        # Leaf profile width scaling (tapered base, wide middle, elegant pointed tip)
        w_scale = math.sin(math.pi * (u ** 0.6)) * (1.0 - 0.28 * u)
        
        # Arching curvature along leaf length
        z_arch = 0.72 - 0.38 * (u ** 1.6)
        y_pos = u * L
        
        for j in range(Nv):
            v = -1.0 + 2.0 * j / (Nv - 1)
            abs_v = abs(v)
            
            # Lateral position across width
            x_pos = v * max_half_width * w_scale
            
            # Natural leaf cross-section: slight V-shape from midrib + droop toward margins
            z_vshape = 0.075 * abs_v * (1.0 - 0.45 * u) * w_scale
            z_droop = -0.11 * (abs_v ** 2.2) * (0.3 + 0.7 * u) * w_scale
            
            # Fine parallel venation (angled at ~75 degrees from midrib to edge)
            u_vein = u - 0.11 * abs_v
            vein_freq = 95.0
            vein_disp = 0.0028 * math.cos(u_vein * math.pi * vein_freq) * (1.0 - 0.7 * abs_v) * w_scale
            
            # Upper midrib indentation channel
            if abs_v < 0.14:
                t = abs_v / 0.14
                z_groove = -0.01 * (1.0 - t * t) * (1.0 - 0.5 * u)
            else:
                z_groove = 0.0
                
            # Subtle edge waviness along leaf margin
            z_wave = 0.005 * math.sin(u * math.pi * 14.0) * (abs_v ** 2)
            
            z_pos = z_arch + z_vshape + z_droop + vein_disp + z_groove + z_wave
            
            verts.append((x_pos, y_pos, z_pos))
            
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
    
    obj = bpy.data.objects.new("BananaBlade", mesh)
    return obj

def create_underside_midrib():
    """Generates the prominent cylindrical midrib running underneath the leaf center."""
    N_steps = 100
    N_sides = 12
    L = 1.55
    
    verts = []
    faces = []
    
    for i in range(N_steps):
        u = i / (N_steps - 1)
        y_pos = u * L
        z_arch = 0.72 - 0.38 * (u ** 1.6) - 0.006
        
        # Tapering radius of midrib from base to tip
        radius = 0.015 * (1.0 - 0.82 * u)
        
        center = Vector((0.0, y_pos, z_arch))
        
        for j in range(N_sides):
            angle = 2.0 * math.pi * j / N_sides
            # Semi-circular profile focused on underside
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
    
    obj = bpy.data.objects.new("BananaMidrib", mesh)
    return obj

def create_petiole_stem():
    """Generates the long slender petiole stem rising from ground to leaf base with a U-channel cross section."""
    N_steps = 50
    N_cross = 14
    
    verts = []
    faces = []
    
    # Path coordinates from ground (0,-0.32,0) up to leaf blade base (0,0,0.72)
    for i in range(N_steps):
        t = i / (N_steps - 1)
        
        # Curved trajectory
        y_pos = -0.32 * ((1.0 - t) ** 1.6)
        z_pos = 0.72 * (t ** 0.85)
        
        # Stem width tapers slightly upwards
        w = 0.038 * (1.0 - 0.45 * t)
        depth = 0.028 * (1.0 - 0.45 * t)
        
        for j in range(N_cross):
            # Arc angle forming a concave U-channel stem
            theta = -math.pi * 0.65 + (math.pi * 1.3) * (j / (N_cross - 1))
            
            x = w * math.sin(theta)
            # Channel faces inward/upward
            z_off = -depth * math.cos(theta)
            y_off = 0.01 * math.cos(theta)
            
            verts.append((x, y_pos + y_off, z_pos + z_off))
            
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
    
    obj = bpy.data.objects.new("BananaPetiole", mesh)
    return obj

def create_base_sheaths():
    """Generates pseudostem base sheaths wrapping around the ground connection."""
    objects = []
    
    for k, (scale_r, height, angle_offset) in enumerate([
        (0.045, 0.25, 0.0),
        (0.052, 0.16, 2.1),
        (0.058, 0.10, -1.8)
    ]):
        N_steps = 24
        N_cross = 16
        verts = []
        faces = []
        
        for i in range(N_steps):
            t = i / (N_steps - 1)
            z_pos = height * t
            r = scale_r * (1.0 - 0.3 * t)
            
            for j in range(N_cross):
                a = angle_offset + (-math.pi * 0.7 + (math.pi * 1.4) * (j / (N_cross - 1)))
                x = r * math.cos(a)
                y = -0.32 + r * math.sin(a)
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
        
        obj = bpy.data.objects.new(f"BananaSheath_{k}", mesh)
        objects.append(obj)
        
    return objects

def main():
    collection = bpy.context.collection
    
    # Generate geometry components
    blade_obj = create_banana_blade()
    midrib_obj = create_underside_midrib()
    petiole_obj = create_petiole_stem()
    sheath_objs = create_base_sheaths()
    
    all_objs = [blade_obj, midrib_obj, petiole_obj] + sheath_objs
    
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
