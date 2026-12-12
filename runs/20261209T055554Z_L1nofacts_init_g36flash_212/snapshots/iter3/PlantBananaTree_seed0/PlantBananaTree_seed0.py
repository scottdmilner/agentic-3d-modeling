import bpy
import math
from mathutils import Vector

# Clear existing objects in the scene
if bpy.context.active_object and bpy.context.active_object.mode != 'OBJECT':
    bpy.ops.object.mode_set(mode='OBJECT')
bpy.ops.object.select_all(action='SELECT')
bpy.ops.object.delete(use_global=False)

def build_backbone_spine():
    """
    Computes a continuous C1-smooth spine curve from ground (z=0) through the petiole 
    and into the leaf blade midrib. Eliminates right-angle bends and ensures organic arching.
    """
    # 1. Petiole segment
    N_pet = 60
    L_pet = 0.68
    pet_points = []
    pet_angles = []
    
    y, z = 0.0, 0.0
    dt = 1.0 / (N_pet - 1)
    
    for i in range(N_pet):
        t = i / (N_pet - 1)
        # Angle relative to horizontal: starts steep (76 deg) at ground, transitions smoothly to 42 deg
        ang_deg = 76.0 - 34.0 * (t ** 0.85)
        ang = math.radians(ang_deg)
        
        pet_points.append((y, z))
        pet_angles.append(ang)
        
        step_len = L_pet * dt
        y += step_len * math.cos(ang)
        z += step_len * math.sin(ang)
        
    # 2. Leaf blade segment ( seamless continuation from petiole tip )
    N_blade = 140
    L_blade = 1.45
    blade_points = []
    blade_angles = []
    blade_u = []
    
    du = 1.0 / (N_blade - 1)
    
    for i in range(N_blade):
        u = i / (N_blade - 1)
        # Angle starts at 42 deg (matching petiole end) and smoothly arches over down to -25 deg at the tip
        ang_deg = 42.0 - 67.0 * (u ** 1.1)
        ang = math.radians(ang_deg)
        
        blade_points.append((y, z))
        blade_angles.append(ang)
        blade_u.append(u)
        
        step_len = L_blade * du
        y += step_len * math.cos(ang)
        z += step_len * math.sin(ang)
        
    return (pet_points, pet_angles), (blade_points, blade_angles, blade_u)

def create_banana_blade(blade_spine):
    """Generates the banana leaf blade with natural longitudinal arching and downward edge curling (canopy shape)."""
    blade_points, blade_angles, blade_u = blade_spine
    Nu = len(blade_points)
    Nv = 45   # Resolution across leaf width
    
    max_half_width = 0.25
    
    verts = []
    faces = []
    
    for i in range(Nu):
        u = blade_u[i]
        y_sp, z_sp = blade_points[i]
        ang = blade_angles[i]
        
        # Local normal directions along the curved midrib spine
        N_y = -math.sin(ang)
        N_z = math.cos(ang)
        
        # Leaf profile width scaling (tapered base, full center, elegant tip)
        w = max_half_width * math.sin(math.pi * (u ** 0.55)) * (1.0 - 0.22 * u)
        
        for j in range(Nv):
            v = -1.0 + 2.0 * j / (Nv - 1)
            abs_v = abs(v)
            
            # Width offset along binormal (X axis)
            x_pos = v * w
            
            # Cross-section modeling: shallow V-shape at midrib + downward canopy arch toward margins
            n_vshape = 0.10 * abs_v * w
            n_droop = -0.28 * (v ** 2) * w  # Curls margins downward relative to midrib
            
            # Fine parallel venation angled along leaf surface
            u_vein = u - 0.10 * abs_v
            n_vein = 0.0024 * math.cos(u_vein * math.pi * 95.0) * (1.0 - 0.75 * abs_v) * w
            
            # Central midrib channel groove on upper surface
            if abs_v < 0.12:
                n_groove = -0.007 * (1.0 - (abs_v / 0.12) ** 2) * (1.0 - 0.5 * u)
            else:
                n_groove = 0.0
                
            # Natural margin waviness
            n_wave = 0.0035 * math.sin(u * math.pi * 15.0) * (abs_v ** 2)
            
            delta_n = n_vshape + n_droop + n_vein + n_groove + n_wave
            
            # Transform local normal offset to 3D world space
            y_pos = y_sp + delta_n * N_y
            z_pos = z_sp + delta_n * N_z
            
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
    
    return bpy.data.objects.new("BananaBlade", mesh)

def create_underside_midrib(blade_spine):
    """Generates the structural tapering midrib along the underside of the leaf blade."""
    blade_points, blade_angles, blade_u = blade_spine
    Nu = len(blade_points)
    N_sides = 12
    
    verts = []
    faces = []
    
    for i in range(Nu):
        u = blade_u[i]
        y_sp, z_sp = blade_points[i]
        ang = blade_angles[i]
        
        N_y = -math.sin(ang)
        N_z = math.cos(ang)
        
        # Tapering midrib radius
        radius = 0.015 * (1.0 - 0.85 * u) + 0.0015
        
        for j in range(N_sides):
            theta = 2.0 * math.pi * j / N_sides
            
            dx = radius * math.sin(theta)
            dn = -0.003 - radius * math.cos(theta)
            
            x_pos = dx
            y_pos = y_sp + dn * N_y
            z_pos = z_sp + dn * N_z
            
            verts.append((x_pos, y_pos, z_pos))
            
    for i in range(Nu - 1):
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

def create_petiole_stem(pet_spine):
    """Generates a smooth U-channel petiole stem with a flared base resting flush on the ground plane (z=0)."""
    pet_points, pet_angles = pet_spine
    N_steps = len(pet_points)
    N_cross = 16
    
    verts = []
    faces = []
    
    for i in range(N_steps):
        t = i / (N_steps - 1)
        y_sp, z_sp = pet_points[i]
        ang = pet_angles[i]
        
        N_y = -math.sin(ang)
        N_z = math.cos(ang)
        
        # Smooth flare near ground base (t=0) tapering gently upwards
        flare = math.exp(-10.0 * t)
        w = 0.032 * (1.0 - 0.45 * t) + 0.030 * flare
        depth = 0.024 * (1.0 - 0.45 * t) + 0.022 * flare
        
        for j in range(N_cross):
            theta = -math.pi * 0.65 + (math.pi * 1.3) * (j / (N_cross - 1))
            
            x_pos = w * math.sin(theta)
            dn = -depth * math.cos(theta)
            
            y_pos = y_sp + dn * N_y
            z_pos = z_sp + dn * N_z
            
            # Keep base flush with ground level
            if i == 0 and z_pos < 0.0:
                z_pos = 0.0
                
            verts.append((x_pos, y_pos, z_pos))
            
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
    """Generates layered pseudostem sheaths wrapping around the flared base at ground level."""
    objects = []
    
    sheath_params = [
        (0.048, 0.28, 0.0),
        (0.056, 0.18, 2.1),
        (0.064, 0.12, -1.8)
    ]
    
    for k, (scale_r, height, angle_offset) in enumerate(sheath_params):
        N_steps = 24
        N_cross = 16
        verts = []
        faces = []
        
        for i in range(N_steps):
            t = i / (N_steps - 1)
            z_pos = height * t
            
            # Base flare tapering upward
            r = scale_r * (1.0 - 0.35 * t + 0.22 * math.exp(-6.0 * t))
            
            for j in range(N_cross):
                a = angle_offset + (-math.pi * 0.7 + (math.pi * 1.4) * (j / (N_cross - 1)))
                x = r * math.cos(a)
                y = r * math.sin(a)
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
    
    # Calculate smooth continuous plant backbone curve
    pet_spine, blade_spine = build_backbone_spine()
    
    # Build geometry components
    blade_obj = create_banana_blade(blade_spine)
    midrib_obj = create_underside_midrib(blade_spine)
    petiole_obj = create_petiole_stem(pet_spine)
    sheath_objs = create_base_sheaths()
    
    all_objs = [blade_obj, midrib_obj, petiole_obj] + sheath_objs
    
    for obj in all_objs:
        collection.objects.link(obj)
        obj.select_set(True)
        
    # Apply modifiers for blade thickness and smooth surface modeling
    solid_mod = blade_obj.modifiers.new(name="Solidify", type='SOLIDIFY')
    solid_mod.thickness = 0.0016
    
    subsurf_blade = blade_obj.modifiers.new(name="Subsurf", type='SUBSURF')
    subsurf_blade.levels = 1
    subsurf_blade.render_levels = 2
    
    subsurf_petiole = petiole_obj.modifiers.new(name="Subsurf", type='SUBSURF')
    subsurf_petiole.levels = 1
    subsurf_petiole.render_levels = 2

    # Enable smooth shading across all meshes
    for obj in all_objs:
        mesh = obj.data
        for poly in mesh.polygons:
            poly.use_smooth = True

    # Join into a single cohesive young banana plant model
    bpy.context.view_layer.objects.active = blade_obj
    bpy.ops.object.join()
    
    final_obj = bpy.context.active_object
    final_obj.name = "Young_Banana_Plant"
    
    # Subtle angle adjustment to present an attractive side perspective
    final_obj.rotation_euler = (math.radians(3), math.radians(0), math.radians(-20))

if __name__ == "__main__":
    main()
