import bpy
import bmesh
import math
import random
from mathutils import Vector, Matrix

def clear_scene():
    if bpy.ops.object.select_all.poll():
        bpy.ops.object.select_all(action='SELECT')
        bpy.ops.object.delete(confirm=False)
    for block in bpy.data.meshes:
        bpy.data.meshes.remove(block)
    for block in bpy.data.materials:
        bpy.data.materials.remove(block)
    bpy.context.scene.cursor.location = (0, 0, 0)

def create_material(name, color, roughness=0.5):
    mat = bpy.data.materials.new(name=name)
    bsdf = mat.node_tree.nodes.get('Principled BSDF')
    if bsdf:
        bsdf.inputs['Base Color'].default_value = color
        bsdf.inputs['Roughness'].default_value = roughness
    return mat

def create_leaflet_bmesh(bm, length=0.30, width=0.26, notch_depth=0.05, crease_depth=0.03):
    nu = 7
    nv = 9
    grid_verts = []
    
    for iv in range(nv):
        v_frac = iv / (nv - 1)
        row = []
        for iu in range(nu):
            u_frac = (iu / (nu - 1)) * 2.0 - 1.0
            
            if v_frac < 0.2:
                w_factor = math.sin(v_frac / 0.2 * math.pi / 2)
            else:
                w_factor = math.sin((1.0 - (v_frac - 0.2) / 0.8) * math.pi / 2) ** 0.6
                
            y_pos = v_frac * length
            if v_frac > 0.65 and abs(u_frac) < 0.45:
                indent = (1.0 - abs(u_frac)/0.45) * ((v_frac - 0.65) / 0.35) * notch_depth
                y_pos -= indent
                
            x_pos = u_frac * (width * 0.5) * w_factor
            z_pos = (abs(u_frac) ** 1.5) * crease_depth - (crease_depth * 0.5)
            z_pos += math.sin(v_frac * math.pi) * 0.015
            
            vert = bm.verts.new(Vector((x_pos, y_pos, z_pos)))
            row.append(vert)
        grid_verts.append(row)
        
    for iv in range(nv - 1):
        for iu in range(nu - 1):
            v0 = grid_verts[iv][iu]
            v1 = grid_verts[iv][iu+1]
            v2 = grid_verts[iv+1][iu+1]
            v3 = grid_verts[iv+1][iu]
            bm.faces.new((v0, v1, v2, v3))
            
    bm.verts.ensure_lookup_table()

def add_clover_stalk(bm_target, base_pos, apex_pos, curve_dir, num_leaflets=3, leaflet_size=(0.28, 0.25), mat_stem_idx=1, mat_leaf_idx=0, seed=0):
    rnd = random.Random(seed)
    
    num_segments = 10
    radius_base = 0.022
    radius_top = 0.012
    sides = 6
    
    mid_pos = (base_pos + apex_pos) * 0.5 + curve_dir
    ring_verts_prev = None
    
    for i in range(num_segments + 1):
        t = i / num_segments
        pos = (1-t)**2 * base_pos + 2*(1-t)*t * mid_pos + t**2 * apex_pos
        tangent = 2*(1-t)*(mid_pos - base_pos) + 2*t*(apex_pos - mid_pos)
        tangent.normalize()
        
        up = Vector((0, 0, 1))
        if abs(tangent.dot(up)) > 0.95:
            up = Vector((1, 0, 0))
        normal = tangent.cross(up).normalized()
        binormal = tangent.cross(normal).normalized()
        
        r = radius_base * (1.0 - t) + radius_top * t
        
        ring_verts = []
        for s in range(sides):
            angle = (s / sides) * 2.0 * math.pi
            offset = (math.cos(angle) * normal + math.sin(angle) * binormal) * r
            v = bm_target.verts.new(pos + offset)
            ring_verts.append(v)
            
        if ring_verts_prev:
            for s in range(sides):
                s_next = (s + 1) % sides
                f = bm_target.faces.new((
                    ring_verts_prev[s],
                    ring_verts_prev[s_next],
                    ring_verts[s_next],
                    ring_verts[s]
                ))
                f.material_index = mat_stem_idx
        else:
            f = bm_target.faces.new(list(reversed(ring_verts)))
            f.material_index = mat_stem_idx
            
        ring_verts_prev = ring_verts
        
    f_top = bm_target.faces.new(ring_verts_prev)
    f_top.material_index = mat_stem_idx

    tangent_top = (apex_pos - mid_pos).normalized()
    up = Vector((0, 0, 1))
    if abs(tangent_top.dot(up)) > 0.95:
        up = Vector((1, 0, 0))
    x_axis = tangent_top.cross(up).normalized()
    y_axis = x_axis.cross(tangent_top).normalized()
    rot_apex = Matrix((x_axis, y_axis, tangent_top)).transposed()
    
    angle_step = (2.0 * math.pi) / num_leaflets
    base_angle = rnd.uniform(0, 2 * math.pi)
    
    for l_idx in range(num_leaflets):
        bm_leaf = bmesh.new()
        l_scale = rnd.uniform(0.88, 1.12)
        length = leaflet_size[0] * l_scale
        width = leaflet_size[1] * l_scale
        
        create_leaflet_bmesh(bm_leaf, length=length, width=width, notch_depth=0.05*l_scale, crease_depth=0.03*l_scale)
        
        radial_angle = base_angle + l_idx * angle_step + rnd.uniform(-0.08, 0.08)
        pitch = math.radians(rnd.uniform(15, 28))
        roll = math.radians(rnd.uniform(-8, 8))
        
        mat_leaf_local = Matrix.Rotation(radial_angle, 4, 'Z') @ Matrix.Rotation(pitch, 4, 'X') @ Matrix.Rotation(roll, 4, 'Y')
        transform_mat = Matrix.Translation(apex_pos) @ rot_apex.to_4x4() @ mat_leaf_local @ Matrix.Translation(Vector((0, 0.015, 0)))
        
        for v in bm_leaf.verts:
            v.co = transform_mat @ v.co
            
        vert_map = {}
        for v in bm_leaf.verts:
            vert_map[v] = bm_target.verts.new(v.co)
        for f in bm_leaf.faces:
            nf = bm_target.faces.new([vert_map[v] for v in f.verts])
            nf.material_index = mat_leaf_idx
            
        bm_leaf.free()

def build_pot_and_soil(bm, mat_pot_idx, mat_soil_idx):
    sides = 12
    r_base = 0.52
    r_mid = 0.68
    r_top = 0.75
    r_inner = 0.65
    
    z_bottom = 0.0
    z_mid = 0.85
    z_top = 1.05
    z_soil = 0.98
    
    base_ring = [bm.verts.new(Vector((math.cos(i*2*math.pi/sides)*r_base, math.sin(i*2*math.pi/sides)*r_base, z_bottom))) for i in range(sides)]
    mid_ring = [bm.verts.new(Vector((math.cos(i*2*math.pi/sides)*r_mid, math.sin(i*2*math.pi/sides)*r_mid, z_mid))) for i in range(sides)]
    top_ring = [bm.verts.new(Vector((math.cos(i*2*math.pi/sides)*r_top, math.sin(i*2*math.pi/sides)*r_top, z_top))) for i in range(sides)]
    inner_ring = [bm.verts.new(Vector((math.cos(i*2*math.pi/sides)*r_inner, math.sin(i*2*math.pi/sides)*r_inner, z_top))) for i in range(sides)]
    
    f_bot = bm.faces.new(list(reversed(base_ring)))
    f_bot.material_index = mat_pot_idx
    
    for i in range(sides):
        i_next = (i + 1) % sides
        f1 = bm.faces.new((base_ring[i], base_ring[i_next], mid_ring[i_next], mid_ring[i]))
        f1.material_index = mat_pot_idx
        f2 = bm.faces.new((mid_ring[i], mid_ring[i_next], top_ring[i_next], top_ring[i]))
        f2.material_index = mat_pot_idx
        f3 = bm.faces.new((top_ring[i], top_ring[i_next], inner_ring[i_next], inner_ring[i]))
        f3.material_index = mat_pot_idx
        
    soil_outer_ring = [bm.verts.new(Vector((math.cos(i*2*math.pi/sides)*r_inner, math.sin(i*2*math.pi/sides)*r_inner, z_soil))) for i in range(sides)]
    
    for i in range(sides):
        i_next = (i + 1) % sides
        f = bm.faces.new((inner_ring[i], inner_ring[i_next], soil_outer_ring[i_next], soil_outer_ring[i]))
        f.material_index = mat_pot_idx
        
    soil_center = bm.verts.new(Vector((0, 0, z_soil + 0.07)))
    for i in range(sides):
        i_next = (i + 1) % sides
        f = bm.faces.new((soil_outer_ring[i], soil_outer_ring[i_next], soil_center))
        f.material_index = mat_soil_idx

def generate_clover_plant():
    clear_scene()
    
    mat_leaf = create_material("Mat_Leaf", (0.04, 0.22, 0.06, 1.0), roughness=0.35)
    mat_stem = create_material("Mat_Stem", (0.08, 0.35, 0.10, 1.0), roughness=0.40)
    mat_soil = create_material("Mat_Soil", (0.05, 0.03, 0.02, 1.0), roughness=0.90)
    mat_pot = create_material("Mat_Pot", (0.45, 0.18, 0.09, 1.0), roughness=0.50)
    
    bm = bmesh.new()
    
    mat_leaf_idx = 0
    mat_stem_idx = 1
    mat_soil_idx = 2
    mat_pot_idx = 3
    
    build_pot_and_soil(bm, mat_pot_idx, mat_soil_idx)
    
    z_soil_start = 1.02
    
    stems_config = [
        ( 0.00,  0.00, 1.35,  0.05,  0.02, 4, (0.32, 0.28), 101),
        ( 0.12,  0.08, 1.25,  0.18,  0.12, 3, (0.30, 0.26), 102),
        (-0.10,  0.12, 1.18, -0.15,  0.15, 3, (0.28, 0.25), 103),
        (-0.14, -0.08, 1.10, -0.20, -0.12, 3, (0.29, 0.26), 104),
        ( 0.08, -0.15, 1.20,  0.14, -0.22, 3, (0.31, 0.27), 105),
        ( 0.22, -0.02, 0.95,  0.25, -0.05, 3, (0.26, 0.23), 106),
        (-0.20,  0.02, 0.90, -0.24,  0.04, 3, (0.25, 0.22), 107),
        ( 0.04,  0.20, 0.85,  0.06,  0.22, 3, (0.24, 0.21), 108),
        (-0.05, -0.18, 0.75, -0.08, -0.20, 3, (0.22, 0.20), 109),
    ]
    
    for cfg in stems_config:
        x_off, y_off, h, cx, cy, num_l, l_size, seed = cfg
        base_pos = Vector((x_off, y_off, z_soil_start))
        apex_pos = Vector((x_off + cx*1.2, y_off + cy*1.2, z_soil_start + h))
        curve_dir = Vector((cx, cy, h * 0.15))
        
        add_clover_stalk(
            bm, 
            base_pos, 
            apex_pos, 
            curve_dir, 
            num_leaflets=num_l, 
            leaflet_size=l_size, 
            mat_stem_idx=mat_stem_idx, 
            mat_leaf_idx=mat_leaf_idx, 
            seed=seed
        )
        
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    
    mesh = bpy.data.meshes.new("CloverPlantMesh")
    bm.to_mesh(mesh)
    bm.free()
    
    obj = bpy.data.objects.new("CloverPlant", mesh)
    bpy.context.collection.objects.link(obj)
    
    obj.data.materials.append(mat_leaf)
    obj.data.materials.append(mat_stem)
    obj.data.materials.append(mat_soil)
    obj.data.materials.append(mat_pot)
    
    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)

generate_clover_plant()