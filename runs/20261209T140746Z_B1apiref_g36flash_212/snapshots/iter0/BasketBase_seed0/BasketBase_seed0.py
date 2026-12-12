import bpy
import bmesh
import math
from mathutils import Vector, Matrix

def clear_scene():
    bpy.ops.object.select_all(action='SELECT')
    bpy.ops.object.delete(use_global=False)
    bpy.context.scene.cursor.location = (0, 0, 0)

def create_mint_material():
    mat = bpy.data.materials.new(name="MintGreenPlastic")
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    principled = nodes.get("Principled BSDF")
    if principled:
        principled.inputs['Base Color'].default_value = (0.22, 0.72, 0.48, 1.0)
        principled.inputs['Roughness'].default_value = 0.28
        principled.inputs['Specular IOR Level'].default_value = 0.5
    return mat

def make_rounded_rect_loop(lx, ly, r, z, n_corner=10):
    pts = []
    half_x = lx / 2.0
    half_y = ly / 2.0
    r = min(r, half_x - 0.001, half_y - 0.001)
    
    centers = [
        (half_x - r, half_y - r, 0.0, math.pi / 2.0),
        (-half_x + r, half_y - r, math.pi / 2.0, math.pi),
        (-half_x + r, -half_y + r, math.pi, 1.5 * math.pi),
        (half_x - r, -half_y + r, 1.5 * math.pi, 2.0 * math.pi)
    ]
    
    for cx, cy, a_start, a_end in centers:
        for i in range(n_corner):
            t = i / float(n_corner)
            angle = a_start + t * (a_end - a_start)
            px = cx + r * math.cos(angle)
            py = cy + r * math.sin(angle)
            pts.append((px, py, z))
            
    return pts

def build_basket_mesh():
    bm = bmesh.new()
    
    loops_data = [
        (0.270, 0.170, 0.024, 0.000),   # outer bottom
        (0.274, 0.174, 0.025, 0.004),   # bottom corner fillet
        (0.278, 0.178, 0.026, 0.010),   # lower wall
        (0.306, 0.206, 0.030, 0.075),   # mid wall
        (0.334, 0.234, 0.034, 0.142),   # upper wall
        (0.344, 0.244, 0.036, 0.147),   # lip flange start
        (0.348, 0.248, 0.037, 0.154),   # lip flare peak
        (0.344, 0.244, 0.035, 0.158),   # top rim peak
        (0.330, 0.230, 0.032, 0.156),   # top rim inner dip
        (0.322, 0.222, 0.030, 0.146),   # inner wall top
        (0.294, 0.194, 0.026, 0.075),   # inner wall mid
        (0.266, 0.166, 0.020, 0.010),   # inner wall bottom
        (0.266, 0.166, 0.020, 0.008),   # inner floor
    ]
    
    n_corner = 10
    vert_loops = []
    for lx, ly, r, z in loops_data:
        pts = make_rounded_rect_loop(lx, ly, r, z, n_corner=n_corner)
        v_loop = [bm.verts.new(p) for p in pts]
        vert_loops.append(v_loop)
        
    bm.faces.new(reversed(vert_loops[0]))
    
    for i in range(len(vert_loops) - 1):
        loopA = vert_loops[i]
        loopB = vert_loops[i+1]
        N = len(loopA)
        for j in range(N):
            j_next = (j + 1) % N
            bm.faces.new([loopA[j], loopA[j_next], loopB[j_next], loopB[j]])
            
    bm.faces.new(vert_loops[-1])
    
    feet_coords = [
        (0.10, 0.055),
        (-0.10, 0.055),
        (-0.10, -0.055),
        (0.10, -0.055)
    ]
    r_foot = 0.012
    n_seg = 16
    for fx, fy in feet_coords:
        v_top = []
        v_bot = []
        for i in range(n_seg):
            ang = 2.0 * math.pi * i / n_seg
            px = fx + r_foot * math.cos(ang)
            py = fy + r_foot * math.sin(ang)
            v_top.append(bm.verts.new((px, py, 0.0)))
            v_bot.append(bm.verts.new((px, py, -0.003)))
            
        bm.faces.new(reversed(v_bot))
        for j in range(n_seg):
            j_next = (j + 1) % n_seg
            bm.faces.new([v_bot[j], v_bot[j_next], v_top[j_next], v_top[j]])
            
    bm.normal_update()
    
    mesh = bpy.data.meshes.new("StorageBasket")
    bm.to_mesh(mesh)
    bm.free()
    
    obj = bpy.data.objects.new("StorageBasket", mesh)
    bpy.context.collection.objects.link(obj)
    return obj

def build_handle_cutter():
    bm = bmesh.new()
    w = 0.088
    h = 0.026
    r = 0.009
    z_center = 0.115
    y_length = 0.40
    n_corner = 6
    
    half_x = w / 2.0
    half_z = h / 2.0
    r = min(r, half_x - 0.001, half_z - 0.001)
    
    centers = [
        (half_x - r, half_z - r, 0.0, math.pi / 2.0),
        (-half_x + r, half_z - r, math.pi / 2.0, math.pi),
        (-half_x + r, -half_z + r, math.pi, 1.5 * math.pi),
        (half_x - r, -half_z + r, 1.5 * math.pi, 2.0 * math.pi)
    ]
    
    xz_pts = []
    for cx, cz, a_start, a_end in centers:
        for i in range(n_corner):
            t = i / float(n_corner)
            angle = a_start + t * (a_end - a_start)
            px = cx + r * math.cos(angle)
            pz = z_center + cz + r * math.sin(angle)
            xz_pts.append((px, pz))
            
    v_back = [bm.verts.new((px, -y_length / 2.0, pz)) for px, pz in xz_pts]
    v_front = [bm.verts.new((px, y_length / 2.0, pz)) for px, pz in xz_pts]
    
    bm.faces.new(reversed(v_back))
    bm.faces.new(v_front)
    
    N = len(v_back)
    for j in range(N):
        j_next = (j + 1) % N
        bm.faces.new([v_back[j], v_back[j_next], v_front[j_next], v_front[j]])
        
    bm.normal_update()
    
    mesh = bpy.data.meshes.new("HandleCutter")
    bm.to_mesh(mesh)
    bm.free()
    
    cutter = bpy.data.objects.new("HandleCutter", mesh)
    bpy.context.collection.objects.link(cutter)
    return cutter

def main():
    clear_scene()
    
    basket = build_basket_mesh()
    cutter = build_handle_cutter()
    
    bpy.context.view_layer.objects.active = basket
    basket.select_set(True)
    
    bool_mod = basket.modifiers.new(name="HandleCutout", type='BOOLEAN')
    bool_mod.operation = 'DIFFERENCE'
    bool_mod.solver = 'FLOAT'
    bool_mod.object = cutter
    
    bpy.ops.object.modifier_apply(modifier=bool_mod.name)
    bpy.data.objects.remove(cutter, do_unlink=True)
    
    bevel_mod = basket.modifiers.new(name="Bevel", type='BEVEL')
    bevel_mod.width = 0.0015
    bevel_mod.segments = 2
    bevel_mod.limit_method = 'ANGLE'
    bevel_mod.angle_limit = math.radians(35)
    
    bpy.context.view_layer.objects.active = basket
    basket.select_set(True)
    bpy.ops.object.shade_smooth()
    
    mat = create_mint_material()
    basket.data.materials.append(mat)

main()