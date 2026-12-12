import bpy
import bmesh
import math

def clear_scene():
    if bpy.ops.object.select_all.poll():
        bpy.ops.object.select_all(action='SELECT')
        bpy.ops.object.delete(use_global=False)
    
    for collection in [bpy.data.meshes, bpy.data.materials, bpy.data.curves, bpy.data.lights, bpy.data.cameras]:
        for item in list(collection):
            collection.remove(item)
            
    bpy.context.scene.cursor.location = (0, 0, 0)

def create_material(name, color_rgba, roughness=0.35, metallic=0.0):
    mat = bpy.data.materials.new(name=name)
    nodes = mat.node_tree.nodes
    bsdf = nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs["Base Color"].default_value = color_rgba
        bsdf.inputs["Roughness"].default_value = roughness
        bsdf.inputs["Metallic"].default_value = metallic
    return mat

def create_board(name, width, depth, thickness, location, material=None):
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0, 0, 0))
    board = bpy.context.active_object
    board.name = name
    board.scale = (width, depth, thickness)
    board.location = location
    
    bpy.context.view_layer.objects.active = board
    board.select_set(True)
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    
    if material:
        board.data.materials.append(material)
        
    return board

def create_arch_object(name, location, R_out, R_in, total_height, depth, leg_steps=16, arc_steps=32, material=None):
    z_center = total_height - R_out
    pairs = []
    
    # 1. Left vertical leg
    for j in range(leg_steps):
        z = z_center * (j / leg_steps)
        pairs.append(((-R_out, 0.0, z), (-R_in, 0.0, z)))
        
    # 2. Arch semi-circular top
    for i in range(arc_steps + 1):
        angle = math.pi - (math.pi * i / arc_steps)
        co_c = math.cos(angle)
        si_s = math.sin(angle)
        xo = R_out * co_c
        zo = z_center + R_out * si_s
        xi = R_in * co_c
        zi = z_center + R_in * si_s
        pairs.append(((xo, 0.0, zo), (xi, 0.0, zi)))
        
    # 3. Right vertical leg
    for j in range(1, leg_steps + 1):
        z = z_center * (1.0 - j / leg_steps)
        pairs.append(((R_out, 0.0, z), (R_in, 0.0, z)))
        
    bm = bmesh.new()
    vert_pairs = []
    for out_pt, in_pt in pairs:
        vo = bm.verts.new(out_pt)
        vi = bm.verts.new(in_pt)
        vert_pairs.append((vo, vi))
        
    profile_faces = []
    for k in range(len(vert_pairs) - 1):
        vo_k, vi_k = vert_pairs[k]
        vo_k1, vi_k1 = vert_pairs[k+1]
        f = bm.faces.new([vo_k, vo_k1, vi_k1, vi_k])
        profile_faces.append(f)
        
    res = bmesh.ops.extrude_face_region(bm, geom=profile_faces)
    extruded_verts = [v for v in res['geom'] if isinstance(v, bmesh.types.BMVert)]
    
    bmesh.ops.translate(bm, vec=(0.0, depth, 0.0), verts=extruded_verts)
    bmesh.ops.translate(bm, vec=(0.0, -depth / 2.0, 0.0), verts=bm.verts)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    
    obj = bpy.data.objects.new(name, mesh)
    obj.location = location
    bpy.context.collection.objects.link(obj)
    
    if material:
        obj.data.materials.append(material)
        
    return obj

def add_bevel_modifier(obj, width=0.003, segments=3):
    mod = obj.modifiers.new(name="Bevel", type='BEVEL')
    mod.width = width
    mod.segments = segments
    mod.limit_method = 'ANGLE'
    mod.angle_limit = math.radians(40)

def set_shade_smooth(obj):
    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)
    bpy.ops.object.shade_smooth()

def main():
    clear_scene()
    
    # Materials (Linear RGB values)
    mat_black = create_material("DarkBlack_Board", (0.007, 0.007, 0.008, 1.0), roughness=0.35)
    mat_mauve = create_material("MutedMauve_Arch", (0.190, 0.086, 0.150, 1.0), roughness=0.40)
    
    # Shelf Board parameters
    board_w = 1.4
    board_d = 0.28
    board_h = 0.032
    
    board = create_board("ShelfBoard", board_w, board_d, board_h, (0, 0, 0), mat_black)
    add_bevel_modifier(board, width=0.003, segments=3)
    set_shade_smooth(board)
    
    # Arch Support parameters
    arch_height = 0.44
    arch_r_out = 0.16
    arch_r_in = 0.11
    arch_depth = 0.24
    offset_x = 0.42
    
    z_base = board_h / 2.0
    
    # Symmetrically placed rounded arch brackets
    arch_l = create_arch_object(
        "ArchSupport_L",
        (-offset_x, 0.0, z_base),
        R_out=arch_r_out,
        R_in=arch_r_in,
        total_height=arch_height,
        depth=arch_depth,
        material=mat_mauve
    )
    add_bevel_modifier(arch_l, width=0.003, segments=3)
    set_shade_smooth(arch_l)
    arch_l.parent = board
    
    arch_r = create_arch_object(
        "ArchSupport_R",
        (offset_x, 0.0, z_base),
        R_out=arch_r_out,
        R_in=arch_r_in,
        total_height=arch_height,
        depth=arch_depth,
        material=mat_mauve
    )
    add_bevel_modifier(arch_r, width=0.003, segments=3)
    set_shade_smooth(arch_r)
    arch_r.parent = board

main()