import bpy
import bmesh
import mathutils
from mathutils import Vector, Matrix
import math

def clear_scene():
    """Clears all default objects in the scene and resets the 3D cursor."""
    if bpy.context.object and bpy.context.object.mode != 'OBJECT':
        bpy.ops.object.mode_set(mode='OBJECT')
    bpy.ops.object.select_all(action='SELECT')
    bpy.ops.object.delete()
    
    # Remove orphan data blocks
    for mesh in bpy.data.meshes:
        bpy.data.meshes.remove(mesh)
    for curve in bpy.data.curves:
        bpy.data.curves.remove(curve)
    for mat in bpy.data.materials:
        bpy.data.materials.remove(mat)
        
    bpy.context.scene.cursor.location = (0, 0, 0)

def create_mesh_object(name, verts, faces):
    """Utility to create a mesh object from vertices and faces."""
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(verts, [], faces)
    mesh.update()
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    return obj

def get_spine_data(n_samples=160):
    """
    Computes points and local coordinate frames (Tangent, Normal, Binormal)
    along the 3D arching curve of the banana petiole and midrib.
    """
    points = []
    tangents = []
    normals = []
    binormals = []
    
    for i in range(n_samples):
        t = i / (n_samples - 1)
        # Spine trajectory: rises from pseudostem, arches horizontally, droops near tip
        y = 1.75 * (t ** 1.08)
        z = 0.15 + 1.50 * t - 1.05 * (t ** 2.35)
        x = 0.035 * math.sin(t * math.pi * 1.1)
        points.append(Vector((x, y, z)))
        
    for i in range(n_samples):
        if i < n_samples - 1:
            T = (points[i+1] - points[i]).normalized()
        else:
            T = (points[i] - points[i-1]).normalized()
        tangents.append(T)
        
    ref_up = Vector((0, 0, 1))
    for i in range(n_samples):
        T = tangents[i]
        B = T.cross(ref_up)
        if B.length < 1e-4:
            B = T.cross(Vector((1, 0, 0)))
        B.normalize()
        N = B.cross(T).normalized()
        normals.append(N)
        binormals.append(B)
        
    return points, tangents, normals, binormals

def build_midrib(points, normals, binormals):
    """
    Builds a channelled (U-shaped top, rounded bottom) tapering midrib tube.
    """
    n_samples = len(points)
    verts = []
    faces = []
    
    n_prof = 14
    
    for i in range(n_samples):
        t = i / (n_samples - 1)
        P = points[i]
        N = normals[i]
        B = binormals[i]
        
        # Radius tapers smoothly along length
        r = 0.034 * (1.0 - 0.84 * (t ** 0.65))
        
        # U-shaped cross section profile
        profile = []
        # Outer semicircle (bottom half)
        for k in range(9):
            ang = math.pi + (k / 8.0) * math.pi
            u = r * math.cos(ang)
            v = r * math.sin(ang) * 0.85
            profile.append((u, v))
            
        # Top concave channel
        for k in range(1, 5):
            frac = k / 5.0
            u = r * (1.0 - 2.0 * frac)
            v = -0.25 * r * math.cos((frac - 0.5) * 2.0 * math.pi) + 0.08 * r
            profile.append((u, v))
            
        for u, v in profile:
            v_pos = P + B * u + N * v
            verts.append(v_pos)
            
    for i in range(n_samples - 1):
        for j in range(n_prof):
            j_next = (j + 1) % n_prof
            v1 = i * n_prof + j
            v2 = i * n_prof + j_next
            v3 = (i + 1) * n_prof + j_next
            v4 = (i + 1) * n_prof + j
            faces.append([v1, v2, v3, v4])
            
    return create_mesh_object("Midrib", verts, faces)

def build_leaf_blade(points, normals, binormals):
    """
    Builds the main elongated oval banana leaf blade with 3D fine parallel venation,
    transverse arching, drooping margins, and wavy edge undulations.
    """
    n_spine = len(points)
    
    # Leaf blade spans along the spine from index 32 to 154
    start_idx = 30
    end_idx = 155
    n_len = 320  # High resolution along length to resolve fine parallel veins
    n_side = 40  # Vertices across each half of the blade width
    n_width = n_side * 2 + 1
    
    verts = []
    faces = []
    
    for i in range(n_len):
        s = i / (n_len - 1)  # Normalized length [0, 1]
        
        # Map s to spine index
        spine_frac = start_idx + s * (end_idx - start_idx)
        idx_low = int(math.floor(spine_frac))
        idx_high = min(n_spine - 1, idx_low + 1)
        alpha = spine_frac - idx_low
        
        P = points[idx_low].lerp(points[idx_high], alpha)
        N = normals[idx_low].lerp(normals[idx_high], alpha).normalized()
        B = binormals[idx_low].lerp(binormals[idx_high], alpha).normalized()
        
        # Midrib radius at this point
        t_global = spine_frac / (n_spine - 1)
        r_mid = 0.034 * (1.0 - 0.84 * (t_global ** 0.65))
        
        # Elongated oval width profile
        if s < 0.10:
            shape_factor = (s / 0.10) ** 0.55
        elif s > 0.72:
            shape_factor = ((1.0 - s) / 0.28) ** 0.75
        else:
            shape_factor = 1.0 - 0.18 * ((s - 0.42) / 0.32) ** 2
            
        w_max = 0.29  # Half width at broadest point (58cm total width)
        W = max(0.003, w_max * max(0.0, shape_factor))
        
        # Generate row of vertices across leaf width (from left margin to right margin)
        for j in range(n_width):
            u = (j - n_side) / n_side  # u in [-1.0, 1.0]
            u_abs = abs(u)
            side_sign = -1.0 if u < 0 else 1.0
            
            # Distance from midrib along binormal
            d = r_mid * 0.9 + u_abs * (W - r_mid * 0.9)
            
            # 1. Fine Parallel Venation ( angled ~75 deg to midrib )
            vein_freq = 80.0
            vein_angle_shift = 0.13
            v_coord = s * vein_freq - u_abs * (vein_freq * vein_angle_shift)
            
            # Primary vein ridge + fine secondary harmonic
            v_ridge = math.sin(2.0 * math.pi * v_coord) + 0.32 * math.sin(4.0 * math.pi * v_coord + 0.4)
            v_amp = 0.0024 * math.sin(math.pi * s) ** 0.5 * (1.0 - 0.18 * u_abs)
            vein_disp = v_ridge * v_amp
            
            # 2. Transverse Arching & Droop
            arch = 0.14 * u_abs * ((1.0 - u_abs) ** 1.4) * W
            droop = -0.24 * (u_abs ** 2.1) * W
            
            # 3. Wavy Edge Ruffle
            wave_freq = 12.0
            edge_wave = 0.011 * (u_abs ** 3) * math.sin(2.0 * math.pi * wave_freq * s + 1.2)
            
            # Combined vertical displacement relative to spine plane
            z_offset = arch + droop + vein_disp + edge_wave
            
            v_pos = P + B * (side_sign * d) + N * z_offset
            verts.append(v_pos)
            
    # Generate quad grid faces
    for i in range(n_len - 1):
        for j in range(n_width - 1):
            v1 = i * n_width + j
            v2 = i * n_width + (j + 1)
            v3 = (i + 1) * n_width + (j + 1)
            v4 = (i + 1) * n_width + j
            faces.append([v1, v2, v3, v4])
            
    obj = create_mesh_object("LeafBlade", verts, faces)
    
    # Add Solidify modifier for realistic leaf thickness
    sol = obj.modifiers.new(name="Solidify", type='SOLIDIFY')
    sol.thickness = 0.0014
    sol.offset = 0.0
    
    return obj

def build_sheath_layer(name, r_bot, r_top, height, cut_angle_deg, rot_z_deg):
    """
    Builds a single concentric leaf base sheath with sheath-fiber ridges and an angled top cut.
    """
    bm = bmesh.new()
    n_rings = 28
    n_seg = 36
    cut_rad = math.radians(cut_angle_deg)
    rot_rad = math.radians(rot_z_deg)
    
    wall_thickness = 0.003
    
    for ring in range(n_rings):
        t_h = ring / (n_rings - 1)
        z_base = t_h * height
        
        for s in range(n_seg):
            angle = (s / n_seg) * 2.0 * math.pi + rot_rad
            
            # Longitudinal sheath fiber ridges
            fiber_ripple = 0.0012 * math.sin(20.0 * angle)
            
            # Angled cut-off top rim
            height_mod = math.cos(angle - rot_rad) * math.tan(cut_rad) * r_top
            z = min(height, z_base + max(0.0, height_mod * t_h))
            
            r_out = (r_bot + (r_top - r_bot) * (z / height)) + fiber_ripple
            
            x_out = r_out * math.cos(angle)
            y_out = r_out * math.sin(angle)
            
            bm.verts.new((x_out, y_out, z))
            
    bm.verts.ensure_lookup_table()
    
    # Quad faces for outer wall
    for r in range(n_rings - 1):
        for s in range(n_seg):
            s_next = (s + 1) % n_seg
            v1 = bm.verts[r * n_seg + s]
            v2 = bm.verts[r * n_seg + s_next]
            v3 = bm.verts[(r + 1) * n_seg + s_next]
            v4 = bm.verts[(r + 1) * n_seg + s]
            bm.faces.new([v1, v2, v3, v4])
            
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    
    sol = obj.modifiers.new(name="Solidify", type='SOLIDIFY')
    sol.thickness = wall_thickness
    sol.offset = -1.0
    
    return obj

def build_emerging_shoot():
    """
    Builds a tightly rolled unopened central cigar leaf spike emerging from the pseudostem.
    """
    verts = []
    faces = []
    
    n_rings = 40
    n_seg = 16
    height = 0.68
    
    for i in range(n_rings):
        t = i / (n_rings - 1)
        z = 0.30 + t * height
        
        # Slight curved bend
        x_center = 0.015 * (t ** 1.5)
        y_center = 0.025 * (t ** 1.2)
        
        # Tapering cone/cylinder radius
        r = 0.013 * (1.0 - 0.90 * (t ** 0.8))
        
        for j in range(n_seg):
            angle = (j / n_seg) * 2.0 * math.pi
            # Spiral seam offset
            spiral_r = r * (1.0 + 0.08 * math.sin(angle + t * 6.0 * math.pi))
            
            x = x_center + spiral_r * math.cos(angle)
            y = y_center + spiral_r * math.sin(angle)
            verts.append(Vector((x, y, z)))
            
    for i in range(n_rings - 1):
        for j in range(n_seg):
            j_next = (j + 1) % n_seg
            v1 = i * n_seg + j
            v2 = i * n_seg + j_next
            v3 = (i + 1) * n_seg + j_next
            v4 = (i + 1) * n_seg + j
            faces.append([v1, v2, v3, v4])
            
    return create_mesh_object("EmergingShoot", verts, faces)

def generate_banana_plant():
    clear_scene()
    
    # 1. Generate main Spine curve data
    points, tangents, normals, binormals = get_spine_data(n_samples=160)
    
    # 2. Build Midrib & Leaf Blade
    midrib_obj = build_midrib(points, normals, binormals)
    blade_obj = build_leaf_blade(points, normals, binormals)
    
    # 3. Build Concentric Pseudostem Base Sheaths
    sheath_1 = build_sheath_layer("Pseudostem_Outer", r_bot=0.062, r_top=0.048, height=0.24, cut_angle_deg=35, rot_z_deg=15)
    sheath_2 = build_sheath_layer("Pseudostem_Mid", r_bot=0.050, r_top=0.038, height=0.36, cut_angle_deg=28, rot_z_deg=135)
    sheath_3 = build_sheath_layer("Pseudostem_Inner", r_bot=0.040, r_top=0.031, height=0.46, cut_angle_deg=22, rot_z_deg=250)
    
    # 4. Build Central Unfurling Cigar Leaf Shoot
    shoot_obj = build_emerging_shoot()
    
    # 5. Apply modifiers and combine into a single clean model object
    all_objects = [blade_obj, midrib_obj, sheath_1, sheath_2, sheath_3, shoot_obj]
    
    bpy.ops.object.select_all(action='DESELECT')
    for obj in all_objects:
        bpy.context.view_layer.objects.active = obj
        obj.select_set(True)
        # Apply any active modifiers (Solidify)
        for mod in list(obj.modifiers):
            bpy.ops.object.modifier_apply(modifier=mod.name)
            
    # Join into single unified object
    bpy.context.view_layer.objects.active = blade_obj
    bpy.ops.object.join()
    
    final_plant = blade_obj
    final_plant.name = "Young_Banana_Plant"
    
    # Apply smooth shading
    bpy.ops.object.shade_smooth()
    
    # Ensure root position sits at ground level (Z = 0)
    final_plant.location = (0, 0, 0)
    
    return final_plant

if __name__ == "__main__":
    generate_banana_plant()
