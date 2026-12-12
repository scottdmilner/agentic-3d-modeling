import bpy
import math
from mathutils import Vector

# Clear existing objects in the scene
if bpy.context.active_object and bpy.context.active_object.mode != 'OBJECT':
    bpy.ops.object.mode_set(mode='OBJECT')
bpy.ops.object.select_all(action='SELECT')
bpy.ops.object.delete(use_global=False)

def bezier_spine(t):
    """
    Computes position, tangent, normal, and side vector along a smooth continuous 
    spine curve running seamlessly from petiole base at ground to the leaf blade tip.
    """
    # Control points for unified natural arching plant curve
    P = [
        Vector((0.0, -0.25, 0.00)),   # Ground base
        Vector((0.0, -0.22, 0.38)),   # Steeply rising stem
        Vector((0.0, -0.10, 0.72)),   # Gentle transition into leaf base
        Vector((0.0,  0.32, 0.94)),   # Peak of leaf arch
        Vector((0.0,  1.00, 0.78)),   # Downward swooping midrib
        Vector((0.0,  1.55, 0.42))    # Drooping leaf tip
    ]
    n = 5
    
    pt = Vector((0.0, 0.0, 0.0))
    dpt = Vector((0.0, 0.0, 0.0))
    
    for k in range(n + 1):
        coeff = math.comb(n, k) * ((1.0 - t) ** (n - k)) * (t ** k)
        pt += P[k] * coeff
        
    for k in range(n):
        coeff_d = n * math.comb(n - 1, k) * ((1.0 - t) ** (n - 1 - k)) * (t ** k)
        dpt += (P[k + 1] - P[k]) * coeff_d
        
    tangent = dpt.normalized()
    normal = Vector((0.0, -tangent.z, tangent.y)).normalized()
    side = Vector((1.0, 0.0, 0.0))
    
    return pt, tangent, normal, side

def create_banana_blade(t_base=0.30):
    """Generates the main banana leaf blade with natural arching, cupping, downward edge curl, and venation."""
    Nu = 140  # Segments along length
    Nv = 44   # Segments across width
    
    max_half_width = 0.25
    
    verts = []
    faces = []
    
    for i in range(Nu):
        u = i / (Nu - 1)
        # Spine parameter t mapped from leaf base to leaf tip
        t = t_base + u * (1.0 - t_base)
        
        spine_pt, tangent, normal, side = bezier_spine(t)
        
        # Leaf profile width scaling (tapered base, full middle, pointed tip)
        w_scale = math.sin(math.pi * (u ** 0.55)) * (1.0 - 0.22 * u)
        leaf_w = max_half_width * w_scale
        
        for j in range(Nv):
            v = -1.0 + 2.0 * j / (Nv - 1)
            abs_v = abs(v)
            
            # Cross-sectional shaping: V-channel cupping near midrib + pronounced downward edge curl
            z_cross = leaf_w * (0.12 * abs_v - 0.26 * (abs_v ** 2.2))
            
            # Central groove over midrib
            if abs_v < 0.15:
                t_g = abs_v / 0.15
                z_groove = -0.008 * (1.0 - t_g * t_g) * (1.0 - 0.5 * u)
            else:
                z_groove = 0.0
                
            # Fine parallel venation angled slightly towards margins
            u_vein = u - 0.10 * abs_v
            vein_disp = 0.0025 * math.cos(u_vein * math.pi * 90.0) * (1.0 - 0.7 * abs_v) * w_scale
            
            # Edge waviness along leaf margin
            z_wave = 0.004 * math.sin(u * math.pi * 14.0) * (abs_v ** 2)
            
            # Combine surface offset perpendicular to spine curve
            norm_offset = z_cross + z_groove + vein_disp + z_wave
            
            pos = spine_pt + (v * leaf_w) * side + norm_offset * normal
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
    
    obj = bpy.data.objects.new("BananaBlade", mesh)
    return obj

def create_underside_midrib(t_base=0.30):
    """Generates the continuous midrib running smoothly along the underside of the leaf."""
    N_steps = 100
    N_sides = 12
    
    verts = []
    faces = []
    
    for i in range(N_steps):
        u = i / (N_steps - 1)
        t = t_base + u * (1.0 - t_base)
        
        spine_pt, tangent, normal, side = bezier_spine(t)
        
        # Tapering radius of midrib from base to tip
        r = 0.014 * (1.0 - 0.85 * u)
        center = spine_pt - 0.004 * normal
        
        for j in range(N_sides):
            angle = 2.0 * math.pi * j / N_sides
            dx = r * math.cos(angle)
            dn = -r * math.sin(angle)
            
            pos = center + dx * side + dn * normal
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
    
    obj = bpy.data.objects.new("BananaMidrib", mesh)
    return obj

def create_petiole_stem(t_base=0.30):
    """Generates the petiole stem smoothly arching from ground directly into the leaf midrib."""
    N_steps = 60
    N_cross = 16
    
    verts = []
    faces = []
    
    for i in range(N_steps):
        s = i / (N_steps - 1)
        t = s * t_base
        
        spine_pt, tangent, normal, side = bezier_spine(t)
        
        # Stem width and channel depth tapering upward
        w = 0.038 * (1.0 - 0.52 * s)
        depth = 0.026 * (1.0 - 0.48 * s)
        
        for j in range(N_cross):
            theta = -math.pi * 0.68 + (math.pi * 1.36) * (j / (N_cross - 1))
            
            dx = w * math.sin(theta)
            dn = -depth * math.cos(theta)
            
            pos = spine_pt + dx * side + dn * normal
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
    
    obj = bpy.data.objects.new("BananaPetiole", mesh)
    return obj

def create_base_sheaths():
    """Generates pseudostem base sheaths wrapping around the stem at ground level."""
    objects = []
    
    for k, (scale_r, height, angle_offset) in enumerate([
        (0.046, 0.26, 0.0),
        (0.053, 0.17, 2.1),
        (0.060, 0.11, -1.8)
    ]):
        N_steps = 24
        N_cross = 16
        verts = []
        faces = []
        
        for i in range(N_steps):
            s = i / (N_steps - 1)
            t = s * 0.12
            spine_pt, _, _, _ = bezier_spine(t)
            
            z_pos = height * s
            r = scale_r * (1.0 - 0.28 * s)
            
            for j in range(N_cross):
                a = angle_offset + (-math.pi * 0.7 + (math.pi * 1.4) * (j / (N_cross - 1)))
                x = r * math.cos(a)
                y = spine_pt.y + r * math.sin(a)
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
    
    # Split parameter between stem petiole and leaf blade
    t_base = 0.30
    
    # Generate continuous procedural components
    blade_obj = create_banana_blade(t_base)
    midrib_obj = create_underside_midrib(t_base)
    petiole_obj = create_petiole_stem(t_base)
    sheath_objs = create_base_sheaths()
    
    all_objs = [blade_obj, midrib_obj, petiole_obj] + sheath_objs
    
    for obj in all_objs:
        collection.objects.link(obj)
        obj.select_set(True)
        
    # Apply modifiers to blade for realistic leaf depth and smooth curve
    solid_mod = blade_obj.modifiers.new(name="Solidify", type='SOLIDIFY')
    solid_mod.thickness = 0.0016
    
    subsurf_blade = blade_obj.modifiers.new(name="Subsurf", type='SUBSURF')
    subsurf_blade.levels = 1
    subsurf_blade.render_levels = 2
    
    subsurf_petiole = petiole_obj.modifiers.new(name="Subsurf", type='SUBSURF')
    subsurf_petiole.levels = 1
    subsurf_petiole.render_levels = 2

    # Set smooth shading for all meshes
    for obj in all_objs:
        mesh = obj.data
        for poly in mesh.polygons:
            poly.use_smooth = True

    # Join into a single cohesive young banana plant object
    bpy.context.view_layer.objects.active = blade_obj
    bpy.ops.object.join()
    
    final_obj = bpy.context.active_object
    final_obj.name = "Young_Banana_Plant"
    
    # Orient for an elegant side perspective display
    final_obj.rotation_euler = (math.radians(5), math.radians(0), math.radians(-20))

if __name__ == "__main__":
    main()
