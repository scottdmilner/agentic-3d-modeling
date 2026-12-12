import bpy
import bmesh
from mathutils import Vector
import math

def clean_scene():
    bpy.ops.object.select_all(action='SELECT')
    bpy.ops.object.delete(confirm=False)

def create_cabinet():
    clean_scene()

    # Materials
    wood_mat = bpy.data.materials.new(name="Dark_Wood")
    wood_mat.use_nodes = True
    nodes_w = wood_mat.node_tree.nodes
    bsdf_w = nodes_w.get("Principled BSDF")
    if bsdf_w:
        bsdf_w.inputs['Base Color'].default_value = (0.025, 0.012, 0.005, 1.0)
        bsdf_w.inputs['Roughness'].default_value = 0.4

    metal_mat = bpy.data.materials.new(name="Brass_Hardware")
    metal_mat.use_nodes = True
    nodes_m = metal_mat.node_tree.nodes
    bsdf_m = nodes_m.get("Principled BSDF")
    if bsdf_m:
        bsdf_m.inputs['Base Color'].default_value = (0.6, 0.45, 0.15, 1.0)
        bsdf_m.inputs['Metallic'].default_value = 0.95
        bsdf_m.inputs['Roughness'].default_value = 0.2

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

    def add_cylinder(center, radius, height, mat_idx=1, axis='Z', segments=16):
        top_v, bot_v = [], []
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

    # Dimensions
    # Cabinet Body: W=0.50, D=0.40, H=1.80
    
    # 1. Base / Feet
    foot_w, foot_d, foot_h = 0.06, 0.06, 0.08
    add_box((-0.20, -0.16, 0.04), (foot_w, foot_d, foot_h))
    add_box((0.20, -0.16, 0.04), (foot_w, foot_d, foot_h))
    add_box((-0.20, 0.16, 0.04), (foot_w, foot_d, foot_h))
    add_box((0.20, 0.16, 0.04), (foot_w, foot_d, foot_h))

    # Plinth Base Platform
    add_box((0, 0, 0.09), (0.50, 0.40, 0.02))
    add_box((0, 0, 0.11), (0.52, 0.42, 0.02))

    # 2. Main Carcase Body (Box from z=0.12 to z=1.68)
    body_z_min = 0.12
    body_z_max = 1.68
    body_h = body_z_max - body_z_min
    body_cz = (body_z_min + body_z_max) / 2.0

    # Side Walls
    add_box((-0.235, 0, body_cz), (0.03, 0.38, body_h))
    add_box((0.235, 0, body_cz), (0.03, 0.38, body_h))

    # Bottom and Top Plates inside
    add_box((0, 0, body_z_min + 0.015), (0.44, 0.38, 0.03))
    add_box((0, 0, body_z_max - 0.015), (0.44, 0.38, 0.03))

    # Back Panel
    add_box((0, 0.18, body_cz), (0.44, 0.02, body_h))

    # 3. Front Face Frame
    frame_y = -0.19
    frame_w = 0.04
    frame_h_top = 0.05
    frame_h_bot = 0.05

    # Left and Right Face Frame Stipes
    add_box((-0.23, frame_y, body_cz), (frame_w, 0.02, body_h))
    add_box((0.23, frame_y, body_cz), (frame_w, 0.02, body_h))

    # Top and Bottom Face Frame Rails
    add_box((0, frame_y, body_z_max - frame_h_top/2.0), (0.42, 0.02, frame_h_top))
    add_box((0, frame_y, body_z_min + frame_h_bot/2.0), (0.42, 0.02, frame_h_bot))

    # Side Decorative Recessed Panels
    add_box((-0.251, 0, body_cz + 0.35), (0.005, 0.26, 0.55))
    add_box((-0.251, 0, body_cz - 0.35), (0.005, 0.26, 0.55))
    add_box((0.251, 0, body_cz + 0.35), (0.005, 0.26, 0.55))
    add_box((0.251, 0, body_cz - 0.35), (0.005, 0.26, 0.55))

    # 4. Crown Molding Top
    add_box((0, 0, 1.69), (0.52, 0.42, 0.02))
    add_box((0, 0, 1.715), (0.55, 0.45, 0.03))
    add_box((0, 0, 1.735), (0.53, 0.43, 0.01))

    # 5. Single Door Assembly
    # Fits neatly into the frame opening
    door_opening_h = body_h - frame_h_top - frame_h_bot - 0.008  # small gap
    door_opening_w = 0.42 - frame_w - 0.008
    door_cz = body_cz
    door_y = -0.198

    # Door Outer Stile/Rail Frame
    door_frame_w = 0.05
    door_frame_thick = 0.02

    # Vertical Stiles
    add_box((-door_opening_w/2.0 + door_frame_w/2.0, door_y, door_cz), (door_frame_w, door_frame_thick, door_opening_h))
    add_box((door_opening_w/2.0 - door_frame_w/2.0, door_y, door_cz), (door_frame_w, door_frame_thick, door_opening_h))

    # Horizontal Rails (Top, Middle, Bottom)
    inner_w = door_opening_w - 2 * door_frame_w
    add_box((0, door_y, door_cz + door_opening_h/2.0 - door_frame_w/2.0), (inner_w, door_frame_thick, door_frame_w))
    add_box((0, door_y, door_cz), (inner_w, door_frame_thick, door_frame_w))
    add_box((0, door_y, door_cz - door_opening_h/2.0 + door_frame_w/2.0), (inner_w, door_frame_thick, door_frame_w))

    # Door Recessed Panels
    panel_h = (door_opening_h - 3 * door_frame_w) / 2.0
    panel_y = door_y + 0.003
    add_box((0, panel_y, door_cz + door_opening_h/4.0), (inner_w, 0.01, panel_h))
    add_box((0, panel_y, door_cz - door_opening_h/4.0), (inner_w, 0.01, panel_h))

    # 6. Door Handle (Brass Pull Knob/Bar)
    handle_x = door_opening_w/2.0 - 0.03
    handle_y = door_y - 0.025
    handle_z = door_cz

    add_box((handle_x, handle_y + 0.008, handle_z), (0.018, 0.004, 0.12), mat_idx=1)
    add_cylinder((handle_x, handle_y + 0.004, handle_z + 0.04), 0.004, 0.012, mat_idx=1, axis='Y')
    add_cylinder((handle_x, handle_y + 0.004, handle_z - 0.04), 0.004, 0.012, mat_idx=1, axis='Y')
    add_cylinder((handle_x, handle_y, handle_z), 0.006, 0.13, mat_idx=1, axis='Z')

    # Hinges
    hinge_x = -door_opening_w/2.0 - 0.002
    hinge_y = door_y + 0.005
    for hz in [door_cz - 0.5, door_cz, door_cz + 0.5]:
        add_cylinder((hinge_x, hinge_y, hz), 0.004, 0.035, mat_idx=1, axis='Z')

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

create_cabinet()