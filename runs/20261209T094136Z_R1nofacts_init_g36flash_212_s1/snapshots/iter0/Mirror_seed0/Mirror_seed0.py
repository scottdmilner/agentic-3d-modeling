import bpy
import math

def clear_scene():
    """Removes all objects, meshes, and materials from the current scene."""
    if bpy.context.active_object and bpy.context.active_object.mode != 'OBJECT':
        bpy.ops.object.mode_set(mode='OBJECT')
    
    for obj in list(bpy.data.objects):
        bpy.data.objects.remove(obj, do_unlink=True)
    for mesh in list(bpy.data.meshes):
        bpy.data.meshes.remove(mesh)
    for mat in list(bpy.data.materials):
        bpy.data.materials.remove(mat)

def create_materials():
    """Creates materials for dark frame border, mirror panel, backboard, and hardware."""
    # 1. Thin Dark Border (Frame)
    mat_frame = bpy.data.materials.new(name="Mat_DarkFrame")
    mat_frame.use_nodes = True
    bsdf_frame = mat_frame.node_tree.nodes.get("Principled BSDF")
    if bsdf_frame:
        bsdf_frame.inputs['Base Color'].default_value = (0.04, 0.04, 0.045, 1.0)
        bsdf_frame.inputs['Metallic'].default_value = 0.85
        bsdf_frame.inputs['Roughness'].default_value = 0.25

    # 2. Reflective Inner Panel (Warm cream-beige to pale taupe tone)
    mat_mirror = bpy.data.materials.new(name="Mat_MirrorPanel")
    mat_mirror.use_nodes = True
    bsdf_mirror = mat_mirror.node_tree.nodes.get("Principled BSDF")
    if bsdf_mirror:
        bsdf_mirror.inputs['Base Color'].default_value = (0.86, 0.80, 0.72, 1.0)
        bsdf_mirror.inputs['Metallic'].default_value = 0.96
        bsdf_mirror.inputs['Roughness'].default_value = 0.03

    # 3. Backboard (Kraft / Wood MDF)
    mat_back = bpy.data.materials.new(name="Mat_Backboard")
    mat_back.use_nodes = True
    bsdf_back = mat_back.node_tree.nodes.get("Principled BSDF")
    if bsdf_back:
        bsdf_back.inputs['Base Color'].default_value = (0.28, 0.20, 0.14, 1.0)
        bsdf_back.inputs['Metallic'].default_value = 0.0
        bsdf_back.inputs['Roughness'].default_value = 0.80

    # 4. Metal Hardware (Mounting D-Rings)
    mat_hardware = bpy.data.materials.new(name="Mat_Hardware")
    mat_hardware.use_nodes = True
    bsdf_hw = mat_hardware.node_tree.nodes.get("Principled BSDF")
    if bsdf_hw:
        bsdf_hw.inputs['Base Color'].default_value = (0.70, 0.70, 0.72, 1.0)
        bsdf_hw.inputs['Metallic'].default_value = 0.90
        bsdf_hw.inputs['Roughness'].default_value = 0.30

    return mat_frame, mat_mirror, mat_back, mat_hardware

def create_box_mesh(name, dx, dy, dz):
    """Creates a basic box mesh centered at origin with given dimensions."""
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

def build_frame_mesh(w, h, d, bw):
    """Constructs the outer thin rectangular hollow border frame mesh."""
    iw = w - 2.0 * bw
    ih = h - 2.0 * bw

    verts = [
        # Front outer 0..3
        (-w/2,  d/2, -h/2), ( w/2,  d/2, -h/2), ( w/2,  d/2,  h/2), (-w/2,  d/2,  h/2),
        # Front inner 4..7
        (-iw/2, d/2, -ih/2), ( iw/2, d/2, -ih/2), ( iw/2, d/2,  ih/2), (-iw/2, d/2,  ih/2),
        # Back outer 8..11
        (-w/2, -d/2, -h/2), ( w/2, -d/2, -h/2), ( w/2, -d/2,  h/2), (-w/2, -d/2,  h/2),
        # Back inner 12..15
        (-iw/2,-d/2, -ih/2), ( iw/2,-d/2, -ih/2), ( iw/2,-d/2,  ih/2), (-iw/2,-d/2,  ih/2),
    ]

    faces = [
        # Front face ring
        (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7),
        # Back face ring
        (8, 12, 13, 9), (9, 13, 14, 10), (10, 14, 15, 11), (11, 15, 12, 8),
        # Outer sides
        (0, 8, 9, 1), (1, 9, 10, 2), (2, 10, 11, 3), (3, 11, 8, 0),
        # Inner sides
        (4, 5, 13, 12), (5, 6, 14, 13), (6, 7, 15, 14), (7, 4, 12, 15),
    ]

    mesh = bpy.data.meshes.new("FrameMesh")
    mesh.from_pydata(verts, [], faces)
    mesh.update()
    return mesh

def build_mirror_glass_mesh(gw, gh, gt, bevel_margin, bevel_depth):
    """Constructs the inner glass panel with a sleek bevelled perimeter."""
    fw = gw - 2.0 * bevel_margin
    fh = gh - 2.0 * bevel_margin

    verts = [
        # Front inner bevel panel (Y = gt/2)
        (-fw/2,  gt/2, -fh/2), ( fw/2,  gt/2, -fh/2),
        ( fw/2,  gt/2,  fh/2), (-fw/2,  gt/2,  fh/2),
        # Front outer edge (Y = gt/2 - bevel_depth)
        (-gw/2,  gt/2 - bevel_depth, -gh/2), ( gw/2,  gt/2 - bevel_depth, -gh/2),
        ( gw/2,  gt/2 - bevel_depth,  gh/2), (-gw/2,  gt/2 - bevel_depth,  gh/2),
        # Back face corners (Y = -gt/2)
        (-gw/2, -gt/2, -gh/2), ( gw/2, -gt/2, -gh/2),
        ( gw/2, -gt/2,  gh/2), (-gw/2, -gt/2,  gh/2),
    ]

    faces = [
        # Center front face
        (0, 1, 2, 3),
        # Beveled border faces
        (4, 5, 1, 0), (5, 6, 2, 1), (6, 7, 3, 2), (7, 4, 0, 3),
        # Back face
        (8, 11, 10, 9),
        # Outer rim sides
        (4, 8, 9, 5), (5, 9, 10, 6), (6, 10, 11, 7), (7, 11, 8, 4),
    ]

    mesh = bpy.data.meshes.new("MirrorGlassMesh")
    mesh.from_pydata(verts, [], faces)
    mesh.update()
    return mesh

def build_dring_mesh():
    """Constructs a wall mounting D-ring bracket assembly."""
    verts = []
    faces = []

    # Base Plate
    pw, ph, pd = 0.024, 0.040, 0.002
    hx, hy, hz = pw / 2.0, pd / 2.0, ph / 2.0
    base_v = [
        (-hx, -hy, -hz), (hx, -hy, -hz), (hx, hy, -hz), (-hx, hy, -hz),
        (-hx, -hy,  hz), (hx, -hy,  hz), (hx, hy,  hz), (-hx, hy,  hz)
    ]
    verts.extend(base_v)
    faces.extend([
        (0, 1, 2, 3), (4, 7, 6, 5),
        (0, 4, 5, 1), (1, 5, 6, 2),
        (2, 6, 7, 3), (3, 7, 4, 0)
    ])

    # Ring Loop
    ring_r = 0.011
    n_seg = 12
    v_offset = len(verts)
    for i in range(n_seg):
        angle = math.pi * 2.0 * i / n_seg
        rx = math.cos(angle) * ring_r
        rz = math.sin(angle) * ring_r + 0.008
        verts.append((rx, hy + 0.002, rz))
        verts.append((rx, hy + 0.004, rz))

    for i in range(n_seg):
        ni = (i + 1) % n_seg
        v1 = v_offset + i * 2
        v2 = v_offset + i * 2 + 1
        v3 = v_offset + ni * 2 + 1
        v4 = v_offset + ni * 2
        faces.append((v1, v4, v3, v2))

    mesh = bpy.data.meshes.new("DRingMesh")
    mesh.from_pydata(verts, [], faces)
    mesh.update()
    return mesh

def main():
    clear_scene()

    # Mirror proportions: Tall rectangular wall mirror
    width = 0.68          # 0.68 m (~26.8 in)
    height = 1.68         # 1.68 m (~66.1 in)
    depth = 0.032         # 3.2 cm profile thickness
    border_w = 0.016      # 1.6 cm thin border frame profile

    mat_frame, mat_mirror, mat_back, mat_hardware = create_materials()
    assembly_objects = []

    # 1. Thin Dark Frame
    frame_mesh = build_frame_mesh(width, height, depth, border_w)
    frame_obj = bpy.data.objects.new("Frame", frame_mesh)
    bpy.context.collection.objects.link(frame_obj)
    frame_obj.data.materials.append(mat_frame)

    bevel = frame_obj.modifiers.new(name="Bevel", type='BEVEL')
    bevel.width = 0.0015
    bevel.segments = 3
    
    bpy.context.view_layer.objects.active = frame_obj
    bpy.ops.object.modifier_apply(modifier="Bevel")
    assembly_objects.append(frame_obj)

    # 2. Reflective Inner Panel (Warm cream-beige / pale taupe bevelled mirror)
    glass_w = width - (2.0 * border_w) + 0.006
    glass_h = height - (2.0 * border_w) + 0.006
    glass_d = 0.006
    glass_mesh = build_mirror_glass_mesh(
        gw=glass_w,
        gh=glass_h,
        gt=glass_d,
        bevel_margin=0.018,
        bevel_depth=0.002
    )
    glass_obj = bpy.data.objects.new("MirrorGlass", glass_mesh)
    bpy.context.collection.objects.link(glass_obj)
    glass_obj.data.materials.append(mat_mirror)
    glass_obj.location = (0.0, (depth / 2.0) - (glass_d / 2.0) - 0.004, 0.0)
    assembly_objects.append(glass_obj)

    # 3. MDF Backboard
    back_mesh = create_box_mesh("BackboardMesh", glass_w - 0.002, 0.004, glass_h - 0.002)
    back_obj = bpy.data.objects.new("Backboard", back_mesh)
    bpy.context.collection.objects.link(back_obj)
    back_obj.data.materials.append(mat_back)
    back_obj.location = (0.0, (depth / 2.0) - glass_d - 0.006, 0.0)
    assembly_objects.append(back_obj)

    # 4. Wall Hanger D-Rings (Back side)
    dring_mesh = build_dring_mesh()

    dring_left = bpy.data.objects.new("DRing_Left", dring_mesh)
    bpy.context.collection.objects.link(dring_left)
    dring_left.data.materials.append(mat_hardware)
    dring_left.location = (-width * 0.28, -depth / 2.0, height * 0.32)
    assembly_objects.append(dring_left)

    dring_right = bpy.data.objects.new("DRing_Right", dring_mesh)
    bpy.context.collection.objects.link(dring_right)
    dring_right.data.materials.append(mat_hardware)
    dring_right.location = (width * 0.28, -depth / 2.0, height * 0.32)
    assembly_objects.append(dring_right)

    # Join all mirror parts into a single clean final model at origin
    bpy.ops.object.select_all(action='DESELECT')
    for obj in assembly_objects:
        obj.select_set(True)

    bpy.context.view_layer.objects.active = frame_obj
    bpy.ops.object.join()

    final_model = bpy.context.active_object
    final_model.name = "Tall_Rectangular_Wall_Mirror"
    final_model.location = (0.0, 0.0, 0.0)

main()