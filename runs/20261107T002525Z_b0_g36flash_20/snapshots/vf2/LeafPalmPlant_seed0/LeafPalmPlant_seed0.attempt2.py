import bpy
import bmesh
import math
from mathutils import Vector

def clear_scene():
    """Clear existing objects in the scene."""
    if bpy.context.object and bpy.context.object.mode != 'OBJECT':
        bpy.ops.object.mode_set(mode='OBJECT')
    bpy.ops.object.select_all(action='SELECT')
    bpy.ops.object.delete(confirm=False)

def create_fan_palm_leaf():
    bm = bmesh.new()
    
    # Parameters for fan palm leaf
    num_ribs = 32           # Number of radiating pleats/ribs
    fan_angle = math.radians(200.0)  # Fan angle spread
    radial_res = 16         # Subdivisions along radius
    r_inner = 0.04          # Base attachment radius
    r_outer_center = 1.0    # Outer radius at middle rib
    
    half_fan = fan_angle / 2.0
    
    # Generate polar grid points: (r_idx, rib_idx)
    # Ribs alternate high (ridge) and low (valley)
    grid_verts = []
    
    for r_idx in range(radial_res + 1):
        t_r = r_idx / radial_res
        row = []
        
        for i in range(num_ribs):
            t_angle = i / (num_ribs - 1)
            angle = -half_fan + t_angle * fan_angle
            
            # Outer boundary shape (elliptic arch curve for natural palmate silhouette)
            norm_angle = (t_angle - 0.5) * 2.0  # -1 to 1
            length_factor = math.cos(norm_angle * math.pi * 0.42)
            r_max = r_outer_center * (0.65 + 0.35 * length_factor)
            
            r = r_inner + t_r * (r_max - r_inner)
            
            # Pleat offset (alternating high and low)
            is_ridge = (i % 2 == 0)
            pleat_amplitude = 0.03 * math.sin(t_r * math.pi * 0.9)
            z_pleat = pleat_amplitude if is_ridge else -pleat_amplitude
            
            # Overall leaf blade arching (drooping gently at outer edges)
            z_arch = -0.15 * (t_r ** 1.8) - 0.05 * (norm_angle ** 2) * t_r
            
            # In the split outer zone (t_r > 0.5), narrow the ribs to form gaps/splits
            split_start = 0.5
            if t_r > split_start:
                split_t = (t_r - split_start) / (1.0 - split_start)
                # Taper radius towards tip for each segment
                # Odd valleys collapse slightly inward to separate leaf segment tips
                if not is_ridge:
                    r *= (1.0 - 0.08 * split_t)
            
            x = r * math.sin(angle)
            y = r * math.cos(angle)
            z = z_arch + z_pleat
            
            v = bm.verts.new((x, y, z))
            row.append(v)
            
        grid_verts.append(row)
        
    # Build faces for the fan blade
    for r_idx in range(radial_res):
        t_r = (r_idx + 0.5) / radial_res
        is_outer_split = t_r > 0.55
        
        for i in range(num_ribs - 1):
            v00 = grid_verts[r_idx][i]
            v01 = grid_verts[r_idx][i+1]
            v10 = grid_verts[r_idx+1][i]
            v11 = grid_verts[r_idx+1][i+1]
            
            # In split region, skip faces between segment pairs to create splits/fringes
            if is_outer_split and (i % 2 == 1):
                continue
                
            bm.faces.new((v00, v10, v11, v01))

    # --- Hastula (Raised collar at center top) ---
    hastula_verts = []
    hastula_res = 16
    for j in range(hastula_res):
        t_h = j / (hastula_res - 1)
        ang_h = -half_fan * 0.8 + t_h * (fan_angle * 0.8)
        r_h = r_inner * 1.5
        x_h = r_h * math.sin(ang_h)
        y_h = r_h * math.cos(ang_h)
        z_h = 0.02 * math.sin(t_h * math.pi) + 0.005
        hastula_verts.append(bm.verts.new((x_h, y_h, z_h)))
        
    v_center_hastula = bm.verts.new((0.0, 0.0, 0.01))
    for j in range(hastula_res - 1):
        bm.faces.new((hastula_verts[j], hastula_verts[j+1], v_center_hastula))

    # --- Petiole (Long curved stem) ---
    petiole_res = 24
    petiole_sides = 10
    p_length = 1.4
    p_radius_top = 0.022
    p_radius_bot = 0.016
    
    petiole_rings = []
    for i in range(petiole_res + 1):
        t_p = i / petiole_res
        
        # Curve extending down and slightly back
        y_p = -t_p * p_length * 0.75
        z_p = -t_p * p_length * 0.65 - 0.04 * math.sin(t_p * math.pi)
        x_p = 0.0
        
        center_pt = Vector((x_p, y_p, z_p))
        
        # Tangent vector for ring orientation
        if i < petiole_res:
            t_next = (i + 1) / petiole_res
            next_pt = Vector((0.0, -t_next * p_length * 0.75, -t_next * p_length * 0.65 - 0.04 * math.sin(t_next * math.pi)))
            tangent = (next_pt - center_pt).normalized()
        else:
            prev_pt = Vector((0.0, -(t_p-0.04) * p_length * 0.75, -(t_p-0.04) * p_length * 0.65))
            tangent = (center_pt - prev_pt).normalized()
            
        up = Vector((0, 0, 1))
        side = tangent.cross(up).normalized()
        normal = side.cross(tangent).normalized()
        
        r_curr = p_radius_top * (1.0 - t_p) + p_radius_bot * t_p
        
        ring = []
        for s in range(petiole_sides):
            angle_s = s * (2.0 * math.pi / petiole_sides)
            # Slightly flattened top section for realistic D-shape petiole
            cos_a = math.cos(angle_s)
            sin_a = math.sin(angle_s)
            if sin_a > 0:
                sin_a *= 0.7
                
            offset = side * (cos_a * r_curr) + normal * (sin_a * r_curr * 1.1)
            ring.append(bm.verts.new(center_pt + offset))
            
        petiole_rings.append(ring)
        
    for i in range(petiole_res):
        r1 = petiole_rings[i]
        r2 = petiole_rings[i+1]
        for s in range(petiole_sides):
            sn = (s + 1) % petiole_sides
            bm.faces.new((r1[s], r1[sn], r2[sn], r2[s]))
            
    # Bottom cap for stem
    bm.faces.new(petiole_rings[-1])

    # Finalize BMesh
    mesh = bpy.data.meshes.new("FanPalmMesh")
    bm.to_mesh(mesh)
    bm.free()
    
    obj = bpy.data.objects.new("Fan_Palm_Leaf", mesh)
    bpy.context.collection.objects.link(obj)
    
    # Solidify modifier for thin leaf thickness
    solidify = obj.modifiers.new(name="Solidify", type='SOLIDIFY')
    solidify.thickness = 0.0025
    solidify.offset = 0.0
    
    # Smooth shading
    for poly in obj.data.polygons:
        poly.use_smooth = True
        
    # Orient leaf gracefully in scene
    obj.rotation_euler = (math.radians(15), math.radians(-5), math.radians(15))
    obj.location = (0, 0.1, 0.2)
    
    return obj

def main():
    clear_scene()
    create_fan_palm_leaf()

main()