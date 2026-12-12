import bpy
import bmesh

def clear_scene():
    bpy.ops.object.select_all(action='SELECT')
    bpy.ops.object.delete(confirm=False)
    for block in bpy.data.meshes:
        bpy.data.meshes.remove(block)
    for block in bpy.data.materials:
        bpy.data.materials.remove(block)

def create_materials():
    wood_mat = bpy.data.materials.new(name="DarkWood")
    wood_mat.use_nodes = True
    bsdf = wood_mat.node_tree.nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs['Base Color'].default_value = (0.05, 0.025, 0.012, 1.0)
        bsdf.inputs['Roughness'].default_value = 0.38

    metal_mat = bpy.data.materials.new(name="AgedBronze")
    metal_mat.use_nodes = True
    bsdf_m = metal_mat.node_tree.nodes.get("Principled BSDF")
    if bsdf_m:
        bsdf_m.inputs['Base Color'].default_value = (0.12, 0.09, 0.06, 1.0)
        bsdf_m.inputs['Metallic'].default_value = 0.9
        bsdf_m.inputs['Roughness'].default_value = 0.28

    return wood_mat, metal_mat

def add_box(bm, x_range, y_range, z_range):
    verts_before = set(bm.verts)
    bmesh.ops.create_cube(bm, size=1.0)
    new_verts = [v for v in bm.verts if v not in verts_before]
    x0, x1 = x_range
    y0, y1 = y_range
    z0, z1 = z_range
    for v in new_verts:
        v.co.x = x0 if v.co.x < 0 else x1
        v.co.y = y0 if v.co.y < 0 else y1
        v.co.z = z0 if v.co.z < 0 else z1
    return new_verts

def build_cabinet_carcass(wood_mat):
    mesh = bpy.data.meshes.new("Cabinet_Carcass_Mesh")
    obj = bpy.data.objects.new("Cabinet_Carcass", mesh)
    bpy.context.collection.objects.link(obj)

    bm = bmesh.new()

    # Base / Plinth
    add_box(bm, (-0.31, 0.31), (-0.24, 0.24), (0.0, 0.08))
    add_box(bm, (-0.30, 0.30), (-0.23, 0.23), (0.08, 0.12))

    # Main Carcass Walls (Left, Right, Back, Top, Bottom)
    add_box(bm, (-0.30, -0.26), (-0.22, 0.22), (0.12, 1.68))  # Left wall
    add_box(bm, (0.26, 0.30), (-0.22, 0.22), (0.12, 1.68))   # Right wall
    add_box(bm, (-0.26, 0.26), (-0.22, -0.19), (0.12, 1.68)) # Back wall
    add_box(bm, (-0.26, 0.26), (-0.19, 0.22), (0.12, 0.15))  # Bottom panel
    add_box(bm, (-0.26, 0.26), (-0.19, 0.22), (1.65, 1.68))  # Upper inner cap

    # Recessed Side Panels for Detail
    add_box(bm, (-0.305, -0.298), (-0.18, 0.18), (0.22, 1.58))
    add_box(bm, (0.298, 0.305), (-0.18, 0.18), (0.22, 1.58))

    # Crown Molding / Top Cap
    add_box(bm, (-0.31, 0.31), (-0.23, 0.23), (1.68, 1.71))
    add_box(bm, (-0.33, 0.33), (-0.245, 0.245), (1.71, 1.75))
    add_box(bm, (-0.32, 0.32), (-0.238, 0.238), (1.75, 1.77))
    add_box(bm, (-0.34, 0.34), (-0.255, 0.255), (1.77, 1.80))

    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=0.0001)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(mesh)
    bm.free()

    obj.data.materials.append(wood_mat)

    bev = obj.modifiers.new("Bevel", 'BEVEL')
    bev.width = 0.0025
    bev.segments = 2

    return obj

def build_door(wood_mat):
    mesh = bpy.data.meshes.new("Cabinet_Door_Mesh")
    obj = bpy.data.objects.new("Cabinet_Door", mesh)
    bpy.context.collection.objects.link(obj)

    bm = bmesh.new()

    # Outer Frame Stiles & Rails (Stile and Rail Panel Door Construction)
    add_box(bm, (-0.275, -0.215), (0.215, 0.245), (0.14, 1.66))  # Left stile
    add_box(bm, (0.215, 0.275), (0.215, 0.245), (0.14, 1.66))   # Right stile
    add_box(bm, (-0.215, 0.215), (0.215, 0.245), (1.58, 1.66))   # Top rail
    add_box(bm, (-0.215, 0.215), (0.215, 0.245), (0.76, 0.84))   # Mid rail
    add_box(bm, (-0.215, 0.215), (0.215, 0.245), (0.14, 0.22))   # Bottom rail

    # Upper Recessed Panel Base & Raised Center Field
    add_box(bm, (-0.22, 0.22), (0.222, 0.232), (0.84, 1.58))
    add_box(bm, (-0.185, 0.185), (0.222, 0.240), (0.875, 1.545))

    # Lower Recessed Panel Base & Raised Center Field
    add_box(bm, (-0.22, 0.22), (0.222, 0.232), (0.22, 0.76))
    add_box(bm, (-0.185, 0.185), (0.222, 0.240), (0.255, 0.725))

    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=0.0001)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(mesh)
    bm.free()

    obj.data.materials.append(wood_mat)

    bev = obj.modifiers.new("Bevel", 'BEVEL')
    bev.width = 0.002
    bev.segments = 2

    return obj

def build_handle(metal_mat):
    mesh = bpy.data.meshes.new("Cabinet_Handle_Mesh")
    obj = bpy.data.objects.new("Cabinet_Handle", mesh)
    bpy.context.collection.objects.link(obj)

    bm = bmesh.new()

    # Backplate
    add_box(bm, (0.195, 0.215), (0.245, 0.249), (0.82, 0.98))

    # Top and Bottom Standoff Posts
    add_box(bm, (0.20, 0.21), (0.249, 0.282), (0.94, 0.96))
    add_box(bm, (0.20, 0.21), (0.249, 0.282), (0.84, 0.86))

    # Vertical Pull Handle Bar
    add_box(bm, (0.198, 0.212), (0.278, 0.292), (0.81, 0.99))

    # Decorative Keyhole Accent
    add_box(bm, (0.202, 0.208), (0.248, 0.252), (0.89, 0.91))

    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=0.0001)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(mesh)
    bm.free()

    obj.data.materials.append(metal_mat)

    bev = obj.modifiers.new("Bevel", 'BEVEL')
    bev.width = 0.0012
    bev.segments = 2

    return obj

def build_shelves(wood_mat):
    mesh = bpy.data.meshes.new("Cabinet_Shelves_Mesh")
    obj = bpy.data.objects.new("Cabinet_Shelves", mesh)
    bpy.context.collection.objects.link(obj)

    bm = bmesh.new()

    shelf_heights = [0.52, 0.90, 1.28]
    for z in shelf_heights:
        add_box(bm, (-0.258, 0.258), (-0.18, 0.18), (z, z + 0.02))

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(mesh)
    bm.free()

    obj.data.materials.append(wood_mat)
    return obj

def main():
    clear_scene()
    wood_mat, metal_mat = create_materials()

    carcass = build_cabinet_carcass(wood_mat)
    door = build_door(wood_mat)
    handle = build_handle(metal_mat)
    shelves = build_shelves(wood_mat)

    door.parent = carcass
    handle.parent = door
    shelves.parent = carcass

    bpy.ops.object.select_all(action='DESELECT')
    carcass.select_set(True)
    bpy.context.view_layer.objects.active = carcass

if __name__ == "__main__":
    main()