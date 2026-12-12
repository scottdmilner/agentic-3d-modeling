import bpy
import math

def clear_scene():
    if bpy.context.active_object and bpy.context.active_object.mode != 'OBJECT':
        bpy.ops.object.mode_set(mode='OBJECT')
    
    for obj in list(bpy.data.objects):
        bpy.data.objects.remove(obj, do_unlink=True)
    for mesh in list(bpy.data.meshes):
        bpy.data.meshes.remove(mesh)
    for mat in list(bpy.data.materials):
        bpy.data.materials.remove(mat)

def create_materials():
    # 1. Thin Dark Frame
    mat_frame = bpy.data.materials.new(name="Mat_DarkFrame")
    mat_frame.use_nodes = True
    bsdf_frame = mat_frame.node_tree.nodes.get("Principled BSDF")
    if bsdf_frame:
        bsdf_frame.inputs['Base Color'].default_value = (0.05, 0.05, 0.05, 1.0)
        bsdf_frame.inputs['Metallic'].default_value = 0.8
        bsdf_frame.inputs['Roughness'].default_value = 0.25

    # 2. Warm cream-beige / pale taupe reflective mirror panel
    mat_mirror = bpy.data.materials.new(name="Mat_MirrorPanel")
    mat_mirror.use_nodes = True
    bsdf_mirror = mat_mirror.node_tree.nodes.get("Principled BSDF")
    if bsdf_mirror:
        # Warm cream-beige / pale taupe tint with moderate reflectivity
        bsdf_mirror.inputs['Base Color'].default_value = (0.88, 0.82, 0.74, 1.0)
        bsdf_mirror.inputs['Metallic'].default_value = 0.25
        bsdf_mirror.inputs['Roughness'].default_value = 0.03

    # 3. Backboard (Dark MDF)
    mat_back = bpy.data.materials.new(name="Mat_Backboard")
    mat_back.use_nodes = True
    bsdf_back = mat_back.node_tree.nodes.get("Principled BSDF")
    if bsdf_back:
        bsdf_back.inputs['Base Color'].default_value = (0.18, 0.14, 0.10, 1.0)
        bsdf_back.inputs['Metallic'].default_value = 0.0
        bsdf_back.inputs['Roughness'].default_value = 0.85

    # 4. Metal Hardware (D-Rings)
    mat_hw = bpy.data.materials.new(name="Mat_Hardware")
    mat_hw.use_nodes = True
    bsdf_hw = mat_hw.node_tree.nodes.get("Principled BSDF")
    if bsdf_hw:
        bsdf_hw.inputs['Base Color'].default_value = (0.7, 0.7, 0.72, 1.0)
        bsdf_hw.inputs['Metallic'].default_value = 0.95
        bsdf_hw.inputs['Roughness'].default_value = 0.2

    return mat_frame, mat_mirror, mat_back, mat_hw

def build_box(name, dx, dy, dz):
    hx, hy, hz = dx / 2.0, dy / 2.0, dz / 2.0
    verts = [
        (-hx, -hy, -hz), (hx, -hy, -hz), (hx, hy, -hz), (-hx, hy, -hz),
        (-hx, -hy,  hz), (hx, -hy,  hz), (hx, hy,  hz), (-hx, hy,  hz)
    ]
    faces = [
        (0, 1, 2, 3), (4, 7, 6, 5),
        (0, 4, 5, 1), (1, 5, 6, 2),
        (2, 6, 7, 3), (3, 7, 4, 0)
    ]
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(verts, [], faces)
    mesh.update()
    return mesh

def build_frame(w, h, d, bw):
    iw, ih = w - 2.0 * bw, h - 2.0 * bw
    verts = [
        # Front outer 0..3 (Y = d/2)
        (-w/2,  d/2, -h/2), ( w/2,  d/2, -h/2), ( w/2,  d/2,  h/2), (-w/2,  d/2,  h/2),
        # Front inner 4..7 (Y = d/2)
        (-iw/2, d/2, -ih/2), ( iw/2, d/2, -ih/2), ( iw/2, d/2,  ih/2), (-iw/2, d/2,  ih/2),
        # Back outer 8..11 (Y = -d/2)
        (-w/2, -d/2, -h/2), ( w/2, -d/2, -h/2), ( w/2, -d/2,  h/2), (-w/2, -d/2,  h/2),
        # Back inner lip 12..15 (Y = 0)
        (-iw/2, 0.0, -ih/2), ( iw/2, 0.0, -ih/2), ( iw/2, 0.0,  ih/2), (-iw/2, 0.0,  ih/2),
    ]

    faces = [
        # Front face rim
        (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7),
        # Outer side faces
        (0, 8, 9, 1), (1, 9, 10, 2), (2, 10, 11, 3), (3, 11, 8, 0),
        # Inner recess sides
        (4, 5, 13, 12), (5, 6, 14, 13), (6, 7, 15, 14), (7, 4, 12, 15),
    ]

    mesh = bpy.data.meshes.new("FrameMesh")
    mesh.from_pydata(verts, [], faces)
    mesh.update()
    return mesh

def build_dring():
    verts = []
    faces = []
    # Plate
    pw, ph, pd = 0.024, 0.036, 0.003
    hx, hy, hz = pw / 2.0, pd / 2.0, ph / 2.0
    verts.extend([
        (-hx, -hy, -hz), (hx, -hy, -hz), (hx, hy, -hz), (-hx, hy, -hz),
        (-hx, -hy,  hz), (hx, -hy,  hz), (hx, hy,  hz), (-hx, hy,  hz)
    ])
    faces.extend([
        (0, 1, 2, 3), (4, 7, 6, 5),
        (0, 4, 5, 1), (1, 5, 6, 2),
        (2, 6, 7, 3), (3, 7, 4, 0)
    ])

    # Ring
    r_radius = 0.012
    n_seg = 12
    vo = len(verts)
    for i in range(n_seg):
        a = math.pi * 2.0 * i / n_seg
        rx = math.cos(a) * r_radius
        rz = math.sin(a) * r_radius + 0.005
        verts.append((rx, -hy - 0.002, rz))
        verts.append((rx, -hy - 0.005, rz))

    for i in range(n_seg):
        ni = (i + 1) % n_seg
        v1 = vo + i * 2
        v2 = vo + i * 2 + 1
        v3 = vo + ni * 2 + 1
        v4 = vo + ni * 2
        faces.append((v1, v4, v3, v2))

    mesh = bpy.data.meshes.new("DRingMesh")
    mesh.from_pydata(verts, [], faces)
    mesh.update()
    return mesh

def main():
    clear_scene()

    width = 0.60
    height = 1.50
    depth = 0.028
    border_w = 0.015

    mat_frame, mat_mirror, mat_back, mat_hw = create_materials()
    assembly = []

    # 1. Outer Frame
    frame_mesh = build_frame(width, height, depth, border_w)
    frame_obj = bpy.data.objects.new("Frame", frame_mesh)
    bpy.context.collection.objects.link(frame_obj)
    frame_obj.data.materials.append(mat_frame)
    
    bevel = frame_obj.modifiers.new(name="Bevel", type='BEVEL')
    bevel.width = 0.0012
    bevel.segments = 2
    bpy.context.view_layer.objects.active = frame_obj
    bpy.ops.object.modifier_apply(modifier="Bevel")
    assembly.append(frame_obj)

    # 2. Reflective Inner Panel (Cream-beige pale taupe)
    pw = width - 2.0 * border_w + 0.004
    ph = height - 2.0 * border_w + 0.004
    pd = 0.006
    panel_mesh = build_box("PanelMesh", pw, pd, ph)
    panel_obj = bpy.data.objects.new("MirrorPanel", panel_mesh)
    bpy.context.collection.objects.link(panel_obj)
    panel_obj.data.materials.append(mat_mirror)
    panel_obj.location = (0.0, depth / 2.0 - pd / 2.0 - 0.002, 0.0)
    assembly.append(panel_obj)

    # 3. Solid Backboard (Dark wooden back)
    bw = width - 0.002
    bh = height - 0.002
    bd = 0.008
    back_mesh = build_box("BackMesh", bw, bd, bh)
    back_obj = bpy.data.objects.new("Backboard", back_mesh)
    bpy.context.collection.objects.link(back_obj)
    back_obj.data.materials.append(mat_back)
    back_obj.location = (0.0, -depth / 2.0 + bd / 2.0, 0.0)
    assembly.append(back_obj)

    # 4. Hardware Mounting D-Rings (Back side)
    dring_mesh = build_dring()

    dring_l = bpy.data.objects.new("DRing_L", dring_mesh)
    bpy.context.collection.objects.link(dring_l)
    dring_l.data.materials.append(mat_hw)
    dring_l.location = (-width * 0.25, -depth / 2.0, height * 0.3)
    assembly.append(dring_l)

    dring_r = bpy.data.objects.new("DRing_R", dring_mesh)
    bpy.context.collection.objects.link(dring_r)
    dring_r.data.materials.append(mat_hw)
    dring_r.location = (width * 0.25, -depth / 2.0, height * 0.3)
    assembly.append(dring_r)

    # Join into a single mesh model
    bpy.ops.object.select_all(action='DESELECT')
    for obj in assembly:
        obj.select_set(True)

    bpy.context.view_layer.objects.active = frame_obj
    bpy.ops.object.join()

    final_obj = bpy.context.active_object
    final_obj.name = "Tall_Rectangular_Wall_Mirror"
    final_obj.location = (0.0, 0.0, 0.0)

main()