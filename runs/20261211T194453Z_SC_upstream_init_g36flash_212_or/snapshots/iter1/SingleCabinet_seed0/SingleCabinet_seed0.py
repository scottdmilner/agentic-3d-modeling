import bpy
import bmesh
from mathutils import Vector
import math

def clean_scene():
    bpy.ops.object.select_all(action='SELECT')
    bpy.ops.object.delete(confirm=False)

def build_cabinet():
    clean_scene()

    # Materials
    wood_mat = bpy.data.materials.new(name="Dark_Wood")
    wood_mat.use_nodes = True
    nodes_w = wood_mat.node_tree.nodes
    bsdf_w = nodes_w.get("Principled BSDF")
    if bsdf_w:
        bsdf_w.inputs['Base Color'].default_value = (0.045, 0.022, 0.01, 1.0)
        bsdf_w.inputs['Roughness'].default_value = 0.35

    metal_mat = bpy.data.materials.new(name="Brass_Hardware")
    metal_mat.use_nodes = True
    nodes_m = metal_mat.node_tree.nodes
    bsdf_m = nodes_m.get("Principled BSDF")
    if bsdf_m:
        bsdf_m.inputs['Base Color'].default_value = (0.55, 0.42, 0.18, 1.0)
        bsdf_m.inputs['Metallic'].default_value = 0.9
        bsdf_m.inputs['Roughness'].default_value = 0.25

    bm = bmesh.new()

    def add_box(center, size, mat_idx=0):
        res = bmesh.ops.create_cube(bm, size=1.0)
        verts = res['verts']
        bmesh.ops.scale(bm, vec=size, verts=verts)
        bmesh.ops.translate(bm, vec=center, verts=verts)
        for f in bm.faces:
            if all(v in verts for v in f.verts):
                f.material_index = mat_idx
        return verts

    def add_cylinder(center, radius, height, mat_idx=1, axis='Z', segments=12):
        top_v = []
        bot_v = []
        cx, cy, cz = center
        half_h = height / 2.0
        for i in range(segments):
            angle = 2.0 * math.pi * i / segments
            ca, sa = math.cos(angle) * radius, math.sin(angle) * radius
            if axis == 'Z':
                p_bot = Vector((cx + ca, cy + sa, cz - half_h))
                p_top = Vector((cx + ca, cy + sa, cz + half_h))
            elif axis == 'Y':
                p_bot = Vector((cx + ca, cy - half_h, cz + sa))
                p_top = Vector((cx + ca, cy + half_h, cz + sa))
            else:
                p_bot = Vector((cx - half_h, cy + ca, cz + sa))
                p_top = Vector((cx + half_h, cy + ca, cz + sa))
            bot_v.append(bm.verts.new(p_bot))
            top_v.append(bm.verts.new(p_top))
        
        created_faces = []
        for i in range(segments):
            ni = (i + 1) % segments
            f = bm.faces.new([bot_v[i], bot_v[ni], top_v[ni], top_v[i]])
            f.smooth = True
            created_faces.append(f)
        
        f_bot = bm.faces.new(reversed(bot_v))
        f_top = bm.faces.new(top_v)
        created_faces.extend([f_bot, f_top])

        for f in created_faces:
            f.material_index = mat_idx

    # 1. Base / Plinth
    foot_w, foot_d, foot_h = 0.06, 0.06, 0.06
    add_box((-0.21, -0.17, 0.03), (foot_w, foot_d, foot_h))
    add_box((0.21, -0.17, 0.03), (foot_w, foot_d, foot_h))
    add_box((-0.21, 0.17, 0.03), (foot_w, foot_d, foot_h))
    add_box((0.21, 0.17, 0.03), (foot_w, foot_d, foot_h))

    add_box((0, 0, 0.08), (0.49, 0.41, 0.04))
    add_box((0, 0, 0.11), (0.51, 0.43, 0.02))

    # 2. Cabinet Carcase Body
    add_box((-0.225, 0, 0.92), (0.03, 0.40, 1.60))
    add_box((0.225, 0, 0.92), (0.03, 0.40, 1.60))
    add_box((0, 0, 0.135), (0.42, 0.40, 0.03))
    add_box((0, 0, 1.705), (0.42, 0.40, 0.03))
    add_box((0, 0.19, 0.92), (0.42, 0.02, 1.60))

    # Front face filler rails
    add_box((0, -0.19, 0.135), (0.42, 0.02, 0.03))
    add_box((0, -0.19, 1.705), (0.42, 0.02, 0.03))

    # Side Decorative Panels
    add_box((-0.241, 0, 1.25), (0.006, 0.28, 0.60))
    add_box((-0.241, 0, 0.55), (0.006, 0.28, 0.60))
    add_box((0.241, 0, 1.25), (0.006, 0.28, 0.60))
    add_box((0.241, 0, 0.55), (0.006, 0.28, 0.60))

    # 3. Crown Molding Cap
    add_box((0, 0, 1.73), (0.50, 0.42, 0.02))
    add_box((0, 0, 1.755), (0.53, 0.45, 0.03))
    add_box((0, 0, 1.78), (0.55, 0.47, 0.02))
    add_box((0, 0, 1.795), (0.52, 0.44, 0.01))

    # 4. Single Door Assembly
    door_y = -0.208
    add_box((-0.175, door_y, 0.92), (0.07, 0.02, 1.54))
    add_box((0.175, door_y, 0.92), (0.07, 0.02, 1.54))
    add_box((0, door_y, 1.655), (0.28, 0.02, 0.07))
    add_box((0, door_y, 0.92), (0.28, 0.02, 0.07))
    add_box((0, door_y, 0.185), (0.28, 0.02, 0.07))
    add_box((0, door_y + 0.004, 0.92), (0.28, 0.01, 1.54))
    add_box((0, door_y - 0.004, 1.2875), (0.24, 0.012, 0.605))
    add_box((0, door_y - 0.004, 0.5525), (0.24, 0.012, 0.605))

    # 5. Hardware
    handle_x = 0.16
    handle_y = door_y - 0.015
    handle_z = 0.92

    add_box((handle_x, handle_y, handle_z), (0.02, 0.004, 0.14), mat_idx=1)
    add_cylinder((handle_x, handle_y - 0.01, handle_z + 0.05), 0.005, 0.016, mat_idx=1, axis='Y')
    add_cylinder((handle_x, handle_y - 0.01, handle_z - 0.05), 0.005, 0.016, mat_idx=1, axis='Y')
    add_cylinder((handle_x, handle_y - 0.018, handle_z), 0.006, 0.15, mat_idx=1, axis='Z')

    hinge_x = -0.215
    hinge_y = door_y + 0.002
    for hz in [0.30, 0.92, 1.54]:
        add_cylinder((hinge_x, hinge_y, hz), 0.005, 0.04, mat_idx=1, axis='Z')
        add_box((hinge_x + 0.005, hinge_y, hz), (0.01, 0.01, 0.03), mat_idx=1)

    # Mesh creation
    mesh = bpy.data.meshes.new("Cabinet_Mesh")
    bm.to_mesh(mesh)
    bm.free()

    obj = bpy.data.objects.new("Tall_Single_Door_Cabinet", mesh)
    bpy.context.collection.objects.link(obj)

    obj.data.materials.append(wood_mat)
    obj.data.materials.append(metal_mat)

    bevel_mod = obj.modifiers.new(name="Bevel", type='BEVEL')
    bevel_mod.width = 0.0015
    bevel_mod.segments = 2

build_cabinet()