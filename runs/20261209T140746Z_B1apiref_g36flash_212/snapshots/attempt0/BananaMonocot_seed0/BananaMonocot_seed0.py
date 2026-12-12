import bpy
import bmesh
import math
from mathutils import Vector, Matrix, Euler

def build_scene():
    bpy.ops.object.select_all(action='SELECT')
    bpy.ops.object.delete(confirm=False)
    
    for mesh in bpy.data.meshes:
        bpy.data.meshes.remove(mesh)
        
    bpy.context.scene.cursor.location = (0, 0, 0)

def create_leaf_mesh(length=1.7, max_width=0.45, petiole_ratio=0.22,
                     pitch_deg=45.0, arch_factor=0.85, droop_factor=0.4,
                     wave_freq=3.5, wave_amp=0.03, leaf_id=0):
    bm = bmesh.new()
    
    Nu = 38
    Nv = 17
    
    pitch_rad = math.radians(pitch_deg)
    
    backbone_pos = []
    backbone_tangent = []
    backbone_normal = []
    
    curr_p = Vector((0.0, 0.0, 0.0))
    ds = length / (Nu - 1)
    
    for i in range(Nu):
        u = i / (Nu - 1)
        ang = pitch_rad - (u ** 1.35) * (pitch_rad + math.radians(35.0)) * arch_factor
        
        tangent = Vector((0.0, math.cos(ang), math.sin(ang))).normalized()
        normal = Vector((0.0, -math.sin(ang), math.cos(ang))).normalized()
        
        backbone_pos.append(curr_p.copy())
        backbone_tangent.append(tangent)
        backbone_normal.append(normal)
        
        curr_p += tangent * ds
        
    grid_verts = []
    
    for i in range(Nu):
        u = i / (Nu - 1)
        row = []
        
        p_center = backbone_pos[i]
        norm = backbone_normal[i]
        binorm = Vector((1.0, 0.0, 0.0))
        
        if u < petiole_ratio:
            t_pet = u / petiole_ratio
            w = 0.038 + (0.055 - 0.038) * t_pet
            is_blade = False
        else:
            t_blade = (u - petiole_ratio) / (1.0 - petiole_ratio)
            w = max_width * math.sin(math.pi * (t_blade ** 0.5)) * ((1.0 - t_blade * 0.95) ** 0.35)
            w = max(w, 0.015)
            is_blade = True
            
        for j in range(Nv):
            v = (j / (Nv - 1)) * 2.0 - 1.0
            pt = p_center.copy()
            
            if not is_blade:
                offset_side = v * (w * 0.5)
                offset_depth = - (1.0 - v*v) * 0.02
                pt += binorm * offset_side + norm * offset_depth
            else:
                offset_side = v * (w * 0.5)
                droop = - (abs(v) ** 1.35) * (w * 0.32) * droop_factor
                
                t_blade = (u - petiole_ratio) / (1.0 - petiole_ratio)
                wave = math.sin(t_blade * wave_freq * math.pi * 2.0 + leaf_id * 1.5) * wave_amp * (abs(v) ** 1.4) * w
                
                offset_depth = droop + wave
                pt += binorm * offset_side + norm * offset_depth
                
            vert = bm.verts.new(pt)
            row.append(vert)
            
        grid_verts.append(row)
        
    for i in range(Nu - 1):
        for j in range(Nv - 1):
            v1 = grid_verts[i][j]
            v2 = grid_verts[i+1][j]
            v3 = grid_verts[i+1][j+1]
            v4 = grid_verts[i][j+1]
            bm.faces.new((v1, v2, v3, v4))
            
    mid_idx = Nv // 2
    midrib_bottom = []
    for i in range(Nu):
        u = i / (Nu - 1)
        top_v = grid_verts[i][mid_idx]
        norm = backbone_normal[i]
        thick = 0.022 * (1.0 - u * 0.75)
        m_vert = bm.verts.new(top_v.co - norm * thick)
        midrib_bottom.append(m_vert)
        
    for i in range(Nu - 1):
        v_top1 = grid_verts[i][mid_idx]
        v_top2 = grid_verts[i+1][mid_idx]
        v_bot1 = midrib_bottom[i]
        v_bot2 = midrib_bottom[i+1]
        
        v_l1 = grid_verts[i][mid_idx - 1]
        v_l2 = grid_verts[i+1][mid_idx - 1]
        v_r1 = grid_verts[i][mid_idx + 1]
        v_r2 = grid_verts[i+1][mid_idx + 1]
        
        bm.faces.new((v_top1, v_top2, v_bot2, v_bot1))
        bm.faces.new((v_bot1, v_bot2, v_r2, v_r1))
        bm.faces.new((v_l1, v_l2, v_bot2, v_bot1))

    bm.verts.ensure_lookup_table()
    bm.faces.ensure_lookup_table()
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    
    for f in bm.faces:
        f.smooth = True
        
    mesh = bpy.data.meshes.new(f"LeafMesh_{leaf_id}")
    bm.to_mesh(mesh)
    bm.free()
    return mesh

def create_cigar_shoot_mesh(length=0.95, base_rad=0.026, curve_val=0.07):
    bm = bmesh.new()
    
    Nu = 32
    Nv = 16
    turns = 2.3
    
    verts_grid = []
    for i in range(Nu):
        u = i / (Nu - 1)
        z = u * length
        
        curve_x = (u ** 2.2) * curve_val
        r_curr = base_rad * ((1.0 - u * 0.88) ** 0.85)
        r_curr = max(r_curr, 0.002)
        
        row = []
        for j in range(Nv):
            v = j / (Nv - 1)
            theta = v * math.pi * turns
            r_scroll = r_curr * (0.35 + 0.65 * v)
            
            x = r_scroll * math.cos(theta) + curve_x
            y = r_scroll * math.sin(theta)
            
            vert = bm.verts.new(Vector((x, y, z)))
            row.append(vert)
        verts_grid.append(row)
        
    for i in range(Nu - 1):
        for j in range(Nv - 1):
            v1 = verts_grid[i][j]
            v2 = verts_grid[i+1][j]
            v3 = verts_grid[i+1][j+1]
            v4 = verts_grid[i][j+1]
            bm.faces.new((v1, v2, v3, v4))

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    for f in bm.faces:
        f.smooth = True
        
    mesh = bpy.data.meshes.new("CigarShootMesh")
    bm.to_mesh(mesh)
    bm.free()
    return mesh

def create_pseudostalk_mesh(leaf_attachments):
    bm = bmesh.new()
    
    N_ring = 28
    N_height = 24
    stalk_h = 1.4
    
    core_verts = []
    for i in range(N_height):
        t = i / (N_height - 1)
        z = t * stalk_h
        
        flare = 0.09 * math.exp(-t * 4.5)
        r = 0.085 * (1.0 - t * 0.42) + flare
        
        ring = []
        for j in range(N_ring):
            ang = (j / N_ring) * math.pi * 2.0
            x = r * math.cos(ang)
            y = r * math.sin(ang)
            v = bm.verts.new(Vector((x, y, z)))
            ring.append(v)
        core_verts.append(ring)
        
    for i in range(N_height - 1):
        for j in range(N_ring):
            j_next = (j + 1) % N_ring
            v1 = core_verts[i][j]
            v2 = core_verts[i+1][j]
            v3 = core_verts[i+1][j_next]
            v4 = core_verts[i][j_next]
            bm.faces.new((v1, v2, v3, v4))
            
    for idx, attach in enumerate(leaf_attachments):
        z_attach = attach['height']
        rot_ang = attach['angle']
        
        N_s_h = 14
        N_s_arc = 14
        arc_span = math.radians(220.0)
        
        sheath_verts = []
        for i in range(N_s_h):
            t = i / (N_s_h - 1)
            z = t * z_attach
            
            flare = 0.092 * math.exp(- (z / stalk_h) * 4.5)
            r = (0.088 * (1.0 - (z / stalk_h) * 0.4) + flare) + idx * 0.002
            
            ring = []
            for j in range(N_s_arc):
                arc_t = (j / (N_s_arc - 1)) - 0.5
                ang = rot_ang + arc_t * arc_span
                
                r_offset = r + 0.005 * math.cos(arc_t * math.pi)
                x = r_offset * math.cos(ang)
                y = r_offset * math.sin(ang)
                v = bm.verts.new(Vector((x, y, z)))
                ring.append(v)
            sheath_verts.append(ring)
            
        for i in range(N_s_h - 1):
            for j in range(N_s_arc - 1):
                v1 = sheath_verts[i][j]
                v2 = sheath_verts[i+1][j]
                v3 = sheath_verts[i+1][j+1]
                v4 = sheath_verts[i][j+1]
                bm.faces.new((v1, v2, v3, v4))

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    for f in bm.faces:
        f.smooth = True

    mesh = bpy.data.meshes.new("PseudostalkMesh")
    bm.to_mesh(mesh)
    bm.free()
    return mesh

def main():
    build_scene()
    
    created_objects = []
    golden_angle = math.radians(137.5)
    
    leaf_configs = [
        (0.65, 0 * golden_angle,         18.0, 1.65, 0.42, 0.95, 0.45),
        (0.75, 1 * golden_angle + 0.1,   24.0, 1.75, 0.45, 0.90, 0.42),
        (0.85, 2 * golden_angle - 0.15,  32.0, 1.85, 0.48, 0.85, 0.40),
        (0.95, 3 * golden_angle + 0.2,   40.0, 1.90, 0.50, 0.80, 0.38),
        (1.05, 4 * golden_angle - 0.05,  48.0, 1.80, 0.47, 0.75, 0.35),
        (1.15, 5 * golden_angle + 0.15,  56.0, 1.70, 0.44, 0.70, 0.32),
        (1.23, 6 * golden_angle - 0.1,   64.0, 1.55, 0.40, 0.65, 0.28),
        (1.30, 7 * golden_angle + 0.05,  72.0, 1.40, 0.36, 0.60, 0.25),
        (1.36, 8 * golden_angle - 0.2,   78.0, 1.25, 0.32, 0.55, 0.22),
    ]
    
    attachments_info = []
    
    for idx, (z_h, rot_z, pitch, lgth, w_max, arch, droop) in enumerate(leaf_configs):
        attachments_info.append({'height': z_h, 'angle': rot_z})
        
        leaf_mesh = create_leaf_mesh(
            length=lgth,
            max_width=w_max,
            petiole_ratio=0.22,
            pitch_deg=pitch,
            arch_factor=arch,
            droop_factor=droop,
            wave_freq=3.2 + (idx % 3) * 0.5,
            wave_amp=0.025 + (idx % 2) * 0.01,
            leaf_id=idx
        )
        
        leaf_obj = bpy.data.objects.new(f"Banana_Leaf_{idx}", leaf_mesh)
        bpy.context.collection.objects.link(leaf_obj)
        
        leaf_obj.location = Vector((0.0, 0.0, z_h))
        leaf_obj.rotation_euler = Euler((0.0, 0.0, rot_z), 'XYZ')
        
        mod = leaf_obj.modifiers.new(name="Solidify", type='SOLIDIFY')
        mod.thickness = 0.0025
        mod.offset = 0.0
        
        bpy.context.view_layer.objects.active = leaf_obj
        leaf_obj.select_set(True)
        bpy.ops.object.modifier_apply(modifier=mod.name)
        leaf_obj.select_set(False)
        
        created_objects.append(leaf_obj)
        
    cigar_configs = [
        (1.38, 9 * golden_angle,         6.0, 1.05, 0.028, 0.08),
        (1.35, 9.6 * golden_angle + 0.4, 12.0, 0.80, 0.022, 0.05),
        (1.40, 10.2 * golden_angle - 0.3, 3.0, 1.15, 0.030, 0.09)
    ]
    
    for idx, (z_h, rot_z, tilt, lgth, rad, crv) in enumerate(cigar_configs):
        shoot_mesh = create_cigar_shoot_mesh(length=lgth, base_rad=rad, curve_val=crv)
        shoot_obj = bpy.data.objects.new(f"Cigar_Shoot_{idx}", shoot_mesh)
        bpy.context.collection.objects.link(shoot_obj)
        
        shoot_obj.location = Vector((0.0, 0.0, z_h))
        shoot_obj.rotation_euler = Euler((math.radians(tilt), 0.0, rot_z), 'XYZ')
        
        created_objects.append(shoot_obj)
        
    stalk_mesh = create_pseudostalk_mesh(attachments_info)
    stalk_obj = bpy.data.objects.new("Pseudostalk", stalk_mesh)
    bpy.context.collection.objects.link(stalk_obj)
    created_objects.append(stalk_obj)
    
    bpy.ops.object.select_all(action='DESELECT')
    for obj in created_objects:
        obj.select_set(True)
    
    bpy.context.view_layer.objects.active = stalk_obj
    bpy.ops.object.join()
    
    final_plant = bpy.context.active_object
    final_plant.name = "Banana_Plant"
    final_plant.location = (0, 0, 0)
    
    bm = bmesh.new()
    bm.from_mesh(final_plant.data)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(final_plant.data)
    bm.free()
    final_plant.data.update()

main()
