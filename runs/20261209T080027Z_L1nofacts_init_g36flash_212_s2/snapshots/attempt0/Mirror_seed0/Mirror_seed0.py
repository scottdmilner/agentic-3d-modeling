import bpy
import bmesh
import math
from mathutils import Vector, Matrix

def clear_scene():
    """Removes all default objects, meshes, and materials from the scene."""
    if bpy.context.active_object and bpy.context.active_object.mode != 'OBJECT':
        bpy.ops.object.mode_set(mode='OBJECT')
    bpy.ops.object.select_all(action='SELECT')
    bpy.ops.object.delete(use_global=False)
    
    for block in bpy.data.meshes:
        if block.users == 0:
            bpy.data.meshes.remove(block)
    for block in bpy.data.materials:
        if block.users == 0:
            bpy.data.materials.remove(block)

def create_materials():
    """Creates materials for frame, mirror panel, backing, and hardware."""
    # 1. Thin Dark Border (Frame)
    mat_frame = bpy.data.materials.new(name="Mat_DarkFrame")
    mat_frame.use_nodes = True
    bsdf = mat_frame.node_tree.nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs['Base Color'].default_value = (0.04, 0.04, 0.045, 1.0)
        bsdf.inputs['Metallic'].default_value = 0.85
        bsdf.inputs['Roughness'].default_value = 0.25

    # 2. Reflective Inner Panel (Warm cream-beige to pale taupe tone)
    mat_mirror = bpy.data.materials.new(name="Mat_MirrorPanel")
    mat_mirror.use_nodes = True
    bsdf = mat_mirror.node_tree.nodes.get("Principled BSDF")
    if bsdf:
        # Warm pale taupe / cream-beige tint with high metallic reflection
        bsdf.inputs['Base Color'].default_value = (0.86, 0.81, 0.74, 1.0)
        bsdf.inputs['Metallic'].default_value = 0.97
        bsdf.inputs['Roughness'].default_value = 0.02

    # 3. Backboard (Kraft / MDF)
    mat_back = bpy.data.materials.new(name="Mat_Backboard")
    mat_back.use_nodes = True
    bsdf = mat_back.node_tree.nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs['Base Color'].default_value = (0.30, 0.22, 0.15, 1.0)
        bsdf.inputs['Metallic'].default_value = 0.0
        bsdf.inputs['Roughness'].default_value = 0.85

    # 4. Metal Hardware (Hangers & Screws)
    mat_hardware = bpy.data.materials.new(name="Mat_Hardware")
    mat_hardware.use_nodes = True
    bsdf = mat_hardware.node_tree.nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs['Base Color'].default_value = (0.70, 0.70, 0.72, 1.0)
        bsdf.inputs['Metallic'].default_value = 0.90
        bsdf.inputs['Roughness'].default_value = 0.30

    # 5. Rubber Bumpers
    mat_bumper = bpy.data.materials.new(name="Mat_Bumper")
    mat_bumper.use_nodes = True
    bsdf = mat_bumper.node_tree.nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs['Base Color'].default_value = (0.02, 0.02, 0.02, 1.0)
        bsdf.inputs['Metallic'].default_value = 0.0
        bsdf.inputs['Roughness'].default_value = 0.60

    return mat_frame, mat_mirror, mat_back, mat_hardware, mat_bumper

def build_frame(w, h, d, border_w, mat):
    """Builds the outer thin rectangular border frame with bevels."""
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    
    for v in bm.verts:
        v.co.x *= w
        v.co.y *= d
        v.co.z *= h

    front_face = [f for f in bm.faces if f.normal.y > 0.9][0]
    back_face = [f for f in bm.faces if f.normal.y < -0.9][0]

    res_f = bmesh.ops.inset_individual(bm, faces=[front_face], thickness=border_w, use_even_offset=True)
    res_b = bmesh.ops.inset_individual(bm, faces=[back_face], thickness=border_w, use_even_offset=True)

    bmesh.ops.bridge_loops(bm, faces=[res_f['faces'][0], res_b['faces'][0]])

    mesh = bpy.data.meshes.new("Mesh_Frame")
    bm.to_mesh(mesh)
    bm.free()

    obj = bpy.data.objects.new("Frame", mesh)
    bpy.context.collection.objects.link(obj)
    obj.data.materials.append(mat)

    bevel = obj.modifiers.new(name="Bevel", type='BEVEL')
    bevel.width = 0.0015
    bevel.segments = 3
    bevel.limit_method = 'ANGLE'
    bevel.angle_limit = math.radians(35)

    return obj

def build_glass_panel(w, h, bevel_margin, bevel_depth, thickness, mat):
    """Builds the bevelled mirror glass panel."""
    bm = bmesh.new()
    
    # Create front plane facing +Y
    bmesh.ops.create_grid(bm, x_segments=1, y_segments=1, size=0.5)
    matrix_rot = Matrix.Rotation(math.radians(90), 4, 'X')
    bmesh.ops.transform(bm, matrix=matrix_rot, verts=bm.verts)

    for v in bm.verts:
        v.co.x *= w
        v.co.z *= h

    # Inset front face to create bevel border
    front_face = bm.faces[0]
    inset_res = bmesh.ops.inset_individual(bm, faces=[front_face], thickness=bevel_margin, use_even_offset=True)
    center_face = inset_res['faces'][0]

    # Extrude back to generate glass thickness
    ext_res = bmesh.ops.extrude_face_region(bm, faces=bm.faces)
    extruded_verts = [v for v in ext_res['geom'] if isinstance(v, bmesh.types.BMVert)]
    for v in extruded_verts:
        v.co.y -= thickness

    # Push the inner center face forward in +Y to form 45-degree bevel edge
    for v in center_face.verts:
        v.co.y += bevel_depth

    mesh = bpy.data.meshes.new("Mesh_Glass")
    bm.to_mesh(mesh)
    bm.free()

    obj = bpy.data.objects.new("MirrorGlass", mesh)
    bpy.context.collection.objects.link(obj)
    obj.data.materials.append(mat)

    return obj

def build_backboard(w, h, thickness, mat):
    """Builds the backing board that secures the mirror inside the frame."""
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    for v in bm.verts:
        v.co.x *= w
        v.co.y *= thickness
        v.co.z *= h

    mesh = bpy.data.meshes.new("Mesh_Backboard")
    bm.to_mesh(mesh)
    bm.free()

    obj = bpy.data.objects.new("Backboard", mesh)
    bpy.context.collection.objects.link(obj)
    obj.data.materials.append(mat)
    return obj

def build_d_ring(mat):
    """Creates a wall mounting D-ring hanger assembly."""
    bm = bmesh.new()
    
    # Base Plate
    pw, ph, pd = 0.024, 0.045, 0.002
    bmesh.ops.create_cube(bm, size=1.0)
    for v in bm.verts:
        v.co.x *= pw
        v.co.y *= pd
        v.co.z *= ph

    # Central Strap Bracket
    bracket_verts = bmesh.ops.create_cube(bm, size=1.0)['verts']
    for v in bracket_verts:
        v.co.x *= 0.012
        v.co.y = v.co.y * 0.006 - 0.003
        v.co.z = v.co.z * 0.010 + 0.005

    # D-Ring Wire Loop
    torus_res = bmesh.ops.create_torus(
        bm, 
        smaj=0.011, 
        smin=0.002, 
        major_segments=16, 
        minor_segments=8
    )
    torus_verts = torus_res['verts']
    for v in torus_verts:
        # Orient torus onto XY plane, shifted up to strap
        vx, vy, vz = v.co.x, v.co.y, v.co.z
        v.co.x = vx
        v.co.y = vz - 0.004
        v.co.z = vy + 0.016

    mesh = bpy.data.meshes.new("Mesh_DRing")
    bm.to_mesh(mesh)
    bm.free()

    obj = bpy.data.objects.new("DRing", mesh)
    bpy.context.collection.objects.link(obj)
    obj.data.materials.append(mat)
    return obj

def build_retaining_clips(w, h, back_y, mat):
    """Creates turn clips around back rim of the frame."""
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    for v in bm.verts:
        v.co.x = v.co.x * 0.014 + 0.005
        v.co.y *= 0.003
        v.co.z *= 0.008

    # Screw head
    bmesh.ops.create_cone(bm, cap_ends=True, segments=8, diameter1=0.003, diameter2=0.003, depth=0.004)

    mesh = bpy.data.meshes.new("Mesh_Clip")
    bm.to_mesh(mesh)
    bm.free()

    base_clip = bpy.data.objects.new("Clip_Proto", mesh)
    base_clip.data.materials.append(mat)
    bpy.context.collection.objects.link(base_clip)

    clip_positions = [
        (-w/2 + 0.002, back_y, -h*0.35, 0),
        (-w/2 + 0.002, back_y, 0.0, 0),
        (-w/2 + 0.002, back_y, h*0.35, 0),
        (w/2 - 0.002, back_y, -h*0.35, math.pi),
        (w/2 - 0.002, back_y, 0.0, math.pi),
        (w/2 - 0.002, back_y, h*0.35, math.pi),
        (0.0, back_y, h/2 - 0.002, -math.pi/2),
        (0.0, back_y, -h/2 + 0.002, math.pi/2),
    ]

    created_clips = []
    for x, y, z, rot_y in clip_positions:
        c = base_clip.copy()
        c.location = (x, y, z)
        c.rotation_euler.y = rot_y
        bpy.context.collection.objects.link(c)
        created_clips.append(c)

    bpy.context.collection.objects.unlink(base_clip)
    return created_clips

def build_bumpers(w, h, back_y, mat):
    """Creates rubber bumpers at the bottom back corners."""
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=True, segments=12, diameter1=0.012, diameter2=0.010, depth=0.006)
    matrix_rot = Matrix.Rotation(math.radians(90), 4, 'X')
    bmesh.ops.transform(bm, matrix=matrix_rot, verts=bm.verts)

    mesh = bpy.data.meshes.new("Mesh_Bumper")
    bm.to_mesh(mesh)
    bm.free()

    bumpers = []
    locs = [
        (-w/2 + 0.06, back_y - 0.003, -h/2 + 0.08),
        (w/2 - 0.06, back_y - 0.003, -h/2 + 0.08)
    ]
    for x, y, z in locs:
        b = bpy.data.objects.new("Bumper", mesh)
        b.location = (x, y, z)
        b.data.materials.append(mat)
        bpy.context.collection.objects.link(b)
        bumpers.append(b)

    return bumpers

def main():
    clear_scene()

    # Dimensions (Tall rectangular wall mirror)
    width = 0.70          # 0.70 m wide (~27.5 in)
    height = 1.75         # 1.75 m tall (~69 in)
    depth = 0.032         # 3.2 cm deep frame profile
    border_w = 0.016      # 1.6 cm thin dark border

    # Materials
    mat_frame, mat_mirror, mat_back, mat_hardware, mat_bumper = create_materials()

    # Objects list for final assembly
    assembly_objects = []

    # 1. Outer Frame
    frame_obj = build_frame(width, height, depth, border_w, mat_frame)
    assembly_objects.append(frame_obj)

    # 2. Inner Reflective Glass Panel
    glass_w = width - (2 * border_w) + 0.008
    glass_h = height - (2 * border_w) + 0.008
    glass_obj = build_glass_panel(
        w=glass_w,
        h=glass_h,
        bevel_margin=0.022,   # 2.2 cm bevel edge width
        bevel_depth=0.002,    # 2 mm bevel depth offset
        thickness=0.005,
        mat=mat_mirror
    )
    # Position glass slightly recessed behind the front frame face
    glass_obj.location = (0.0, (depth / 2.0) - 0.006, 0.0)
    assembly_objects.append(glass_obj)

    # 3. Backboard
    back_w = glass_w - 0.002
    back_h = glass_h - 0.002
    backboard_obj = build_backboard(back_w, back_h, thickness=0.004, mat=mat_back)
    backboard_obj.location = (0.0, (depth / 2.0) - 0.011, 0.0)
    assembly_objects.append(backboard_obj)

    # 4. Wall Hangers (D-Rings)
    dring_left = build_d_ring(mat_hardware)
    dring_left.location = (-width * 0.30, -depth / 2.0, height * 0.35)
    
    dring_right = build_d_ring(mat_hardware)
    dring_right.location = (width * 0.30, -depth / 2.0, height * 0.35)
    
    assembly_objects.extend([dring_left, dring_right])

    # 5. Retaining Clips along back rim
    clips = build_retaining_clips(width, height, back_y=-depth/2.0 + 0.002, mat=mat_hardware)
    assembly_objects.extend(clips)

    # 6. Lower Wall Bumpers
    bumpers = build_bumpers(width, height, back_y=-depth/2.0, mat=mat_bumper)
    assembly_objects.extend(bumpers)

    # Join all components into a single coherent model
    bpy.ops.object.select_all(action='DESELECT')
    for obj in assembly_objects:
        obj.select_set(True)
    
    bpy.context.view_layer.objects.active = frame_obj
    bpy.ops.object.join()

    final_model = bpy.context.active_object
    final_model.name = "Tall_Rectangular_Wall_Mirror"
    final_model.location = (0.0, 0.0, 0.0)

main()