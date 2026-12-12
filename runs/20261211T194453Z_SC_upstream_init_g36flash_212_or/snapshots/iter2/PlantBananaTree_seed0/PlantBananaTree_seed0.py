import bpy
import math
from mathutils import Vector

# Clear existing scene
if bpy.context.active_object and bpy.context.active_object.mode != 'OBJECT':
    bpy.ops.object.mode_set(mode='OBJECT')
bpy.ops.object.select_all(action='SELECT')
bpy.ops.object.delete(use_global=False)

def get_path_point(t):
    """
    Evaluates a smooth continuous trajectory from ground stem base (t=0)
    through the petiole to the leaf tip (t=1).
    Centered around the origin for ideal camera framing.
    """
    # Y positioning: starts at base (-0.45), extends to tip (+0.75)
    y = 1.20 * (t ** 1.15) - 0.45
    
    # Z positioning: rises from ground (-0.45), arches up to apex (+0.35), then droops at tip (+0.10)
    z = 1.45 * (t ** 0.65) * (1.0 - 0.42 * (t ** 1.3)) - 0.45
    
    return Vector((0.0, y, z))

def get_path_tangent(t, delta=0.001):
    t0 = max(0.0, t - delta)
    t1 = min(1.0, t + delta)
    p0 = get_path_point(t0)
    p1 = get_path_point(t1)
    tangent = (p1 - p0).normalized()
    return tangent

def create_leaf_blade():
    """Generates the main banana leaf blade with visible parallel venation, midrib crease, and natural droop."""
    Nu = 130  # Along leaf length
    Nv = 44   # Across leaf width
    
    verts = []
    faces = []
    
    for i in range(Nu):
        u = i / (Nu - 1)
        # Plant path parameter t corresponding to leaf blade section
        t = 0.28 + 0.72 * u
        
        pos = get_path_point(t)
        tangent = get_path_tangent(t)
        
        # Local coordinate frame
        binormal = Vector((1.0, 0.0, 0.0))  # X axis (width direction)
        normal = tangent.cross(binormal).normalized()  # Upward normal direction
        
        # Blade width profile: narrow base, broad oval mid-section, tapered tip
        w = 0.36 * math.sin(math.pi * (u ** 0.55)) * (1.0 - 0.25 * u) + 0.015 * (1.0 - u)
        
        for j in range(Nv):
            v = -1.0 + 2.0 * j / (Nv - 1)
            abs_v = abs(v)
            
            # Distance from center midrib
            dist_x = v * w
            
            # Lateral arching cross-section: shallow V-shape at midrib + drooping margins
            v_height = 0.18 * abs_v * w
            droop_height = -0.32 * (abs_v ** 2.2) * w
            
            # Prominent parallel venation angled at ~75 degrees from midrib
            u_vein = u - 0.12 * abs_v
            vein_freq = 85.0
            vein_disp = 0.0065 * math.sin(u_vein * math.pi * vein_freq) * (1.0 - 0.25 * abs_v) * math.sin(math.pi * u)
            
            # Upper surface midrib trough channel
            midrib_trough = 0.0
            if abs_v < 0.12:
                tc = abs_v / 0.12
                midrib_trough = -0.012 * (1.0 - tc * tc) * (1.0 - 0.5 * u)
                
            # Subtle wavy leaf margin
            edge_wave = 0.007 * math.sin(u * math.pi * 16.0) * (abs_v ** 3)
            
            # Total offset along local surface normal
            n_offset = v_height + droop_height + vein_disp + midrib_trough + edge_wave
            
            p = pos + binormal * dist_x + normal * n_offset
            verts.append((p.x, p.y, p.z))
            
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

def create_midrib():
    """Generates a thick prominent cylindrical midrib structure underneath the leaf central vein."""
    N_steps = 110
    N_sides = 12
    
    verts = []
    faces = []
    
    for i in range(N_steps):
        u = i / (N_steps - 1)
        t = 0.28 + 0.72 * u
        
        pos = get_path_point(t)
        tangent = get_path_tangent(t)
        
        binormal = Vector((1.0, 0.0, 0.0))
        normal = tangent.cross(binormal).normalized()
        
        # Midrib radius tapers from base to tip
        r = 0.018 * (1.0 - 0.78 * u) + 0.002
        
        # Midrib sits slightly below leaf blade center line
        center = pos - normal * (r * 0.4)
        
        for j in range(N_sides):
            angle = 2.0 * math.pi * j / N_sides
            dx = r * math.sin(angle)
            dn = -r * math.cos(angle)
            
            p = center + binormal * dx + normal * dn
            verts.append((p.x, p.y, p.z))
            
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
    """Generates the U-channel petiole stem connecting ground base seamlessly to the leaf blade."""
    N_steps = 45
    N_cross = 16
    
    verts = []
    faces = []
    
    for i in range(N_steps):
        u = i / (N_steps - 1)
        t = 0.0 + 0.30 * u  # Stem path segment
        
        pos = get_path_point(t)
        tangent = get_path_tangent(t)
        
        binormal = Vector((1.0, 0.0, 0.0))
        normal = tangent.cross(binormal).normalized()
        
        # Tapering radius of U-shaped stem
        r = 0.034 * (1.0 - 0.48 * u) + 0.005
        depth = 0.026 * (1.0 - 0.48 * u) + 0.004
        
        for j in range(N_cross):
            # Concave U-channel profile facing upward/inward
            theta = -math.pi * 0.70 + (math.pi * 1.40) * (j / (N_cross - 1))
            
            dx = r * math.sin(theta)
            dn = -depth * math.cos(theta)
            
            p = pos + binormal * dx + normal * dn
            verts.append((p.x, p.y, p.z))
            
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
    """Generates pseudostem sheath layers wrapping around ground base."""
    sheath_objs = []
    
    base_pos = get_path_point(0.0)
    
    for k, (scale_r, height, angle_offset) in enumerate([
        (0.046, 0.22, 0.0),
        (0.054, 0.14, 2.2),
        (0.062, 0.09, -1.9)
    ]):
        N_steps = 20
        N_cross = 16
        verts = []
        faces = []
        
        for i in range(N_steps):
            u = i / (N_steps - 1)
            z_val = base_pos.z + height * u
            r = scale_r * (1.0 - 0.28 * u)
            
            for j in range(N_cross):
                a = angle_offset + (-math.pi * 0.75 + (math.pi * 1.50) * (j / (N_cross - 1)))
                x = base_pos.x + r * math.cos(a)
                y = base_pos.y + r * math.sin(a)
                verts.append((x, y, z_val))
                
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
        sheath_objs.append(bpy.data.objects.new(f"BananaSheath_{k}", mesh))
        
    return sheath_objs

def main():
    collection = bpy.context.collection
    
    blade_obj = create_leaf_blade()
    midrib_obj = create_midrib()
    petiole_obj = create_petiole_stem()
    sheath_objs = create_base_sheaths()
    
    all_objs = [blade_obj, midrib_obj, petiole_obj] + sheath_objs
    
    for obj in all_objs:
        collection.objects.link(obj)
        obj.select_set(True)
        
    # Apply modifiers to blade for natural physical thickness
    solid_mod = blade_obj.modifiers.new(name="Solidify", type='SOLIDIFY')
    solid_mod.thickness = 0.003
    
    subsurf_blade = blade_obj.modifiers.new(name="Subsurf", type='SUBSURF')
    subsurf_blade.levels = 1
    subsurf_blade.render_levels = 2

    subsurf_petiole = petiole_obj.modifiers.new(name="Subsurf", type='SUBSURF')
    subsurf_petiole.levels = 1
    subsurf_petiole.render_levels = 2

    # Set smooth shading on all objects
    for obj in all_objs:
        mesh = obj.data
        for poly in mesh.polygons:
            poly.use_smooth = True

    # Join components into single young banana plant object
    bpy.context.view_layer.objects.active = blade_obj
    bpy.ops.object.join()
    
    final_obj = bpy.context.active_object
    final_obj.name = "Young_Banana_Plant"

if __name__ == "__main__":
    main()