import bpy
import bmesh
import math
from mathutils import Vector

def build_nautilus():
    # Clear existing mesh objects from scene
    bpy.ops.object.select_all(action='SELECT')
    bpy.ops.object.delete()

    if bpy.context.scene.cursor:
        bpy.context.scene.cursor.location = (0, 0, 0)

    # -------------------- 1. Shell Outer Body Mesh --------------------
    turns = 2.35
    theta_max = turns * 2.0 * math.pi
    theta_min = 0.15
    n_theta = 220
    n_phi = 40
    
    r0 = 0.055
    k = 0.175
    c_tube = 0.40
    
    bm = bmesh.new()
    grid = []
    
    for i in range(n_theta):
        t = i / (n_theta - 1)
        theta = theta_min + t * (theta_max - theta_min)
        
        # Logarithmic spiral
        r = r0 * math.exp(k * theta)
        
        cx = r * math.cos(theta)
        cy = 0.0
        cz = r * math.sin(theta)
        center = Vector((cx, cy, cz))
        
        dr_dtheta = k * r
        dcx = dr_dtheta * math.cos(theta) - r * math.sin(theta)
        dcz = dr_dtheta * math.sin(theta) + r * math.cos(theta)
        tangent = Vector((dcx, 0.0, dcz)).normalized()
        binormal = Vector((0.0, 1.0, 0.0))
        normal = binormal.cross(tangent).normalized()
        
        tube_r = r * c_tube
        
        # Aperture flare near the open end
        if t > 0.94:
            flare_factor = 1.0 + 0.12 * math.sin((t - 0.94) / 0.06 * math.pi * 0.5)
        else:
            flare_factor = 1.0
            
        tube_r *= flare_factor
        
        row = []
        for j in range(n_phi):
            phi = j / n_phi * 2.0 * math.pi
            
            cos_p = math.cos(phi)
            cos_2p = math.cos(2 * phi)
            cos_3p = math.cos(3 * phi)
            
            # Cross-section profile: rounded venter (outer rim), indented dorsum (inner coil overlap)
            shape_factor = 0.74 + 0.26 * cos_p - 0.11 * cos_2p + 0.04 * cos_3p
            
            # Wavy radiating stripe pattern (characteristic nautilus chevron undulation)
            chevron_shift = 2.4 * (math.sin(phi) ** 2)
            stripe_phase = 28.0 * theta - chevron_shift
            stripe_val = math.sin(stripe_phase)
            # Mask stripes to fade near dorsal side and peak across venter & flanks
            stripe_mask = max(0.0, cos_p + 0.35)
            stripe_disp = 0.024 * r * stripe_val * stripe_mask
            
            # Fine growth line ridges
            growth_disp = 0.003 * r * math.sin(150.0 * theta)
            
            total_r = tube_r * shape_factor + stripe_disp + growth_disp
            
            # Lateral flattening along Y axis
            offset_n = total_r * math.cos(phi)
            offset_b = total_r * math.sin(phi) * 0.84
            
            p = center + normal * offset_n + binormal * offset_b
            v = bm.verts.new(p)
            row.append(v)
            
        grid.append(row)
        
    # Connect shell grid quad faces
    for i in range(n_theta - 1):
        for j in range(n_phi):
            j_next = (j + 1) % n_phi
            v1 = grid[i][j]
            v2 = grid[i+1][j]
            v3 = grid[i+1][j_next]
            v4 = grid[i][j_next]
            bm.faces.new((v1, v2, v3, v4))
            
    # Cap inner apex at spiral start
    tip_pt = Vector((r0 * math.cos(theta_min), 0.0, r0 * math.sin(theta_min)))
    v_tip = bm.verts.new(tip_pt)
    for j in range(n_phi):
        j_next = (j + 1) % n_phi
        bm.faces.new((v_tip, grid[0][j_next], grid[0][j]))

    bm.verts.ensure_lookup_table()
    bm.faces.ensure_lookup_table()
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    
    mesh = bpy.data.meshes.new("NautilusShellMesh")
    bm.to_mesh(mesh)
    bm.free()
    
    shell_obj = bpy.data.objects.new("NautilusShell", mesh)
    bpy.context.collection.objects.link(shell_obj)
    
    # Solidify modifier for physical shell wall thickness
    sol_mod = shell_obj.modifiers.new(name="Solidify", type='SOLIDIFY')
    sol_mod.thickness = 0.012
    sol_mod.offset = -1.0
    
    # Subdivision surface modifier for smooth curvature
    sub_mod = shell_obj.modifiers.new(name="Subsurf", type='SUBSURF')
    sub_mod.levels = 2
    sub_mod.render_levels = 2
    
    # -------------------- 2. Internal Septa & Siphuncle --------------------
    bm_septa = bmesh.new()
    
    # Central siphuncle tube
    n_siph_theta = 140
    n_siph_phi = 12
    siph_grid = []
    
    for i in range(n_siph_theta):
        t = i / (n_siph_theta - 1)
        theta = theta_min + t * (theta_max * 0.82 - theta_min)
        r = r0 * math.exp(k * theta)
        
        cx = r * math.cos(theta)
        cz = r * math.sin(theta)
        center = Vector((cx, 0.0, cz))
        
        dr_dtheta = k * r
        dcx = dr_dtheta * math.cos(theta) - r * math.sin(theta)
        dcz = dr_dtheta * math.sin(theta) + r * math.cos(theta)
        tangent = Vector((dcx, 0.0, dcz)).normalized()
        binormal = Vector((0.0, 1.0, 0.0))
        normal = binormal.cross(tangent).normalized()
        
        siph_center = center - normal * (0.12 * r)
        siph_r = 0.022 * r
        
        row = []
        for j in range(n_siph_phi):
            phi = j / n_siph_phi * 2.0 * math.pi
            sp = siph_center + (normal * math.cos(phi) + binormal * math.sin(phi)) * siph_r
            row.append(bm_septa.verts.new(sp))
        siph_grid.append(row)
        
    for i in range(n_siph_theta - 1):
        for j in range(n_siph_phi):
            jn = (j + 1) % n_siph_phi
            bm_septa.faces.new((siph_grid[i][j], siph_grid[i+1][j], siph_grid[i+1][jn], siph_grid[i][jn]))
            
    # Concave chamber septa walls
    num_septa = 18
    for s_idx in range(num_septa):
        t_s = (s_idx + 1) / (num_septa + 1)
        theta_s = theta_min + (t_s ** 0.85) * (theta_max * 0.82 - theta_min)
        r_s = r0 * math.exp(k * theta_s)
        
        cx = r_s * math.cos(theta_s)
        cz = r_s * math.sin(theta_s)
        center = Vector((cx, 0.0, cz))
        
        dr_dtheta = k * r_s
        dcx = dr_dtheta * math.cos(theta_s) - r_s * math.sin(theta_s)
        dcz = dr_dtheta * math.sin(theta_s) + r_s * math.cos(theta_s)
        tangent = Vector((dcx, 0.0, dcz)).normalized()
        binormal = Vector((0.0, 1.0, 0.0))
        normal = binormal.cross(tangent).normalized()
        
        tube_r = r_s * c_tube
        
        n_rings = 4
        n_seg = 20
        septum_rings = []
        
        for r_i in range(n_rings + 1):
            u = (r_i + 1) / (n_rings + 1)
            u_rad = 0.18 + u * 0.78
            
            ring_v = []
            for j in range(n_seg):
                phi = j / n_seg * 2.0 * math.pi
                cos_p = math.cos(phi)
                cos_2p = math.cos(2 * phi)
                cos_3p = math.cos(3 * phi)
                shape_f = 0.74 + 0.26 * cos_p - 0.11 * cos_2p + 0.04 * cos_3p
                
                tot_r = tube_r * shape_f * u_rad
                off_n = tot_r * math.cos(phi)
                off_b = tot_r * math.sin(phi) * 0.84
                
                depth = -0.28 * r_s * (1.0 - (u_rad - 0.18)**2)
                
                p = center + normal * off_n + binormal * off_b + tangent * depth
                ring_v.append(bm_septa.verts.new(p))
            septum_rings.append(ring_v)
            
        for r_i in range(n_rings):
            for j in range(n_seg):
                jn = (j + 1) % n_seg
                v1 = septum_rings[r_i][j]
                v2 = septum_rings[r_i+1][j]
                v3 = septum_rings[r_i+1][jn]
                v4 = septum_rings[r_i][jn]
                bm_septa.faces.new((v1, v2, v3, v4))

    bm_septa.verts.ensure_lookup_table()
    bm_septa.faces.ensure_lookup_table()
    bmesh.ops.recalc_face_normals(bm_septa, faces=bm_septa.faces)
    
    septa_mesh = bpy.data.meshes.new("NautilusSeptaMesh")
    bm_septa.to_mesh(septa_mesh)
    bm_septa.free()
    
    septa_obj = bpy.data.objects.new("NautilusSepta", septa_mesh)
    bpy.context.collection.objects.link(septa_obj)
    
    # -------------------- 3. Assembly & Final Setup --------------------
    bpy.context.view_layer.objects.active = shell_obj
    shell_obj.select_set(True)
    septa_obj.select_set(True)
    
    # Join shell and internal structures into a single object
    bpy.ops.object.join()
    
    # Smooth shading
    bpy.ops.object.shade_smooth()
    
    # Center origin to object geometric bounding box center
    bpy.ops.object.origin_set(type='ORIGIN_GEOMETRY', center='BOUNDS')
    shell_obj.location = Vector((0, 0, 0))

build_nautilus()