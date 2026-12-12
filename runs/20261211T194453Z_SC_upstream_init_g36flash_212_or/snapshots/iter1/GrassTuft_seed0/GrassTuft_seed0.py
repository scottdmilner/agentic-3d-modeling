import bpy
import bmesh
import math
import random
from mathutils import Vector, Matrix


def clear_scene():
    """Clear all mesh objects, materials, and default scene objects."""
    if bpy.context.object and bpy.context.object.mode != 'OBJECT':
        bpy.ops.object.mode_set(mode='OBJECT')

    for obj in list(bpy.data.objects):
        bpy.data.objects.remove(obj, do_unlink=True)
    for mesh in list(bpy.data.meshes):
        bpy.data.meshes.remove(mesh, do_unlink=True)
    for mat in list(bpy.data.materials):
        bpy.data.materials.remove(mat, do_unlink=True)


def create_grass_material():
    """Create a rich, dark-green procedural foliage material."""
    mat = bpy.data.materials.new(name="GrassMaterial")
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    links = mat.node_tree.links

    nodes.clear()

    output = nodes.new(type='ShaderNodeOutputMaterial')
    output.location = (600, 0)

    bsdf = nodes.new(type='ShaderNodeBsdfPrincipled')
    bsdf.location = (300, 0)

    # Color gradient along vertical position (Z height)
    tex_coord = nodes.new(type='ShaderNodeTexCoord')
    tex_coord.location = (-500, 0)

    separate_xyz = nodes.new(type='ShaderNodeSeparateXYZ')
    separate_xyz.location = (-300, 0)

    color_ramp = nodes.new(type='ShaderNodeValToRGB')
    color_ramp.location = (-100, 0)
    
    # Configure gradient: pale yellowish root -> rich dark green middle -> slightly golden tip
    ramp = color_ramp.color_ramp
    ramp.elements[0].position = 0.0
    ramp.elements[0].color = (0.12, 0.18, 0.05, 1.0)  # Root pale green
    
    e1 = ramp.elements.new(0.3)
    e1.color = (0.02, 0.12, 0.02, 1.0)  # Main dark green body
    
    ramp.elements[-1].position = 1.0
    ramp.elements[-1].color = (0.05, 0.14, 0.03, 1.0)  # Tip

    links.new(tex_coord.outputs['Object'], separate_xyz.inputs['Vector'])
    links.new(separate_xyz.outputs['Z'], color_ramp.inputs['Factor'])
    links.new(color_ramp.outputs['Color'], bsdf.inputs['Base Color'])

    # Material physical attributes for natural matte leaf look
    if "Roughness" in bsdf.inputs:
        bsdf.inputs["Roughness"].default_value = 0.65
    if "Specular IOR Level" in bsdf.inputs:
        bsdf.inputs["Specular IOR Level"].default_value = 0.2
    elif "Specular" in bsdf.inputs:
        bsdf.inputs["Specular"].default_value = 0.2
        
    if "Subsurface Weight" in bsdf.inputs:
        bsdf.inputs["Subsurface Weight"].default_value = 0.25
    elif "Subsurface" in bsdf.inputs:
        bsdf.inputs["Subsurface"].default_value = 0.25

    if "Subsurface Color" in bsdf.inputs:
        bsdf.inputs["Subsurface Color"].default_value = (0.05, 0.25, 0.04, 1.0)

    links.new(bsdf.outputs['BSDF'], output.inputs['Surface'])
    return mat


def generate_blade(bm, base_pos, angle, length, width, max_tilt, curvature):
    """Generate a single arching grass blade with V-shaped cross section."""
    segments = 10
    ring_verts = []

    dir_h = Vector((math.cos(angle), math.sin(angle), 0.0))
    dir_v = Vector((0.0, 0.0, 1.0))

    curr_pos = base_pos.copy()
    step_len = length / segments

    for i in range(segments + 1):
        t = i / segments

        # Progressive outward tilting and downward arching curve
        tilt = (t ** curvature) * max_tilt
        dir_curr = (dir_h * math.sin(tilt) + dir_v * math.cos(tilt)).normalized()

        # Width taper: narrow base, wide middle, sharp tip
        if t < 0.15:
            w = width * (0.5 + 0.5 * (t / 0.15))
        else:
            w = width * ((1.0 - t) ** 0.85)

        w = max(w, 0.0005)
        keel_depth = w * 0.35  # V-channel depth

        # Local coordinate frame
        up = Vector((0.0, 0.0, 1.0))
        if abs(dir_curr.z) > 0.95:
            up = Vector((1.0, 0.0, 0.0))
        
        side = dir_curr.cross(up).normalized()
        norm = dir_curr.cross(side).normalized()

        # Twist along length
        twist_angle = math.sin(t * math.pi) * 0.2
        rot = Matrix.Rotation(twist_angle, 3, dir_curr)
        side = rot @ side
        norm = rot @ norm

        v_left = curr_pos - side * (w * 0.5)
        v_mid = curr_pos - norm * keel_depth
        v_right = curr_pos + side * (w * 0.5)

        bm_l = bm.verts.new(v_left)
        bm_m = bm.verts.new(v_mid)
        bm_r = bm.verts.new(v_right)

        ring_verts.append((bm_l, bm_m, bm_r))
        curr_pos += dir_curr * step_len

    # Build faces along blade length
    for i in range(segments):
        r0 = ring_verts[i]
        r1 = ring_verts[i + 1]
        bm.faces.new((r0[0], r1[0], r1[1], r0[1]))
        bm.faces.new((r0[1], r1[1], r1[2], r0[2]))

    # Close blade tip
    tip_vert = bm.verts.new(curr_pos)
    r_last = ring_verts[-1]
    bm.faces.new((r_last[0], tip_vert, r_last[1]))
    bm.faces.new((r_last[1], tip_vert, r_last[2]))


def build_grass_tuft():
    """Construct a full tuft of grass with realistic layered distribution."""
    clear_scene()
    random.seed(42)

    bm = bmesh.new()

    # Layer 1: Core upright young shoots
    for _ in range(50):
        r = random.uniform(0.0, 0.02)
        angle = random.uniform(0.0, math.tau)
        base = Vector((r * math.cos(angle), r * math.sin(angle), random.uniform(0.0, 0.01)))
        
        length = random.uniform(0.18, 0.30)
        width = random.uniform(0.012, 0.018)
        tilt = math.radians(random.uniform(15.0, 35.0))
        curve = random.uniform(1.1, 1.4)
        
        generate_blade(bm, base, angle, length, width, tilt, curve)

    # Layer 2: Middle main arching blades
    for _ in range(90):
        r = random.uniform(0.015, 0.05)
        angle = random.uniform(0.0, math.tau)
        base = Vector((r * math.cos(angle), r * math.sin(angle), random.uniform(-0.005, 0.005)))
        
        length = random.uniform(0.30, 0.45)
        width = random.uniform(0.015, 0.024)
        tilt = math.radians(random.uniform(40.0, 75.0))
        curve = random.uniform(1.3, 1.8)
        
        generate_blade(bm, base, angle, length, width, tilt, curve)

    # Layer 3: Outer sweeping & drooping blades
    for _ in range(60):
        r = random.uniform(0.04, 0.08)
        angle = random.uniform(0.0, math.tau)
        base = Vector((r * math.cos(angle), r * math.sin(angle), random.uniform(-0.01, 0.0)))
        
        length = random.uniform(0.25, 0.38)
        width = random.uniform(0.014, 0.022)
        tilt = math.radians(random.uniform(70.0, 110.0))
        curve = random.uniform(1.5, 2.2)
        
        generate_blade(bm, base, angle, length, width, tilt, curve)

    # Finalize Mesh Object
    mesh = bpy.data.meshes.new("GrassTuftMesh")
    bm.to_mesh(mesh)
    bm.free()

    for p in mesh.polygons:
        p.use_smooth = True

    obj = bpy.data.objects.new("GrassTuft", mesh)
    bpy.context.collection.objects.link(obj)

    # Modifiers for slight thickness and organic smoothness
    solid = obj.modifiers.new(name="Solidify", type='SOLIDIFY')
    solid.thickness = 0.0006
    solid.use_even_offset = True

    subsurf = obj.modifiers.new(name="Subdivision", type='SUBSURF')
    subsurf.levels = 1
    subsurf.render_levels = 1

    # Apply dark green material
    mat = create_grass_material()
    obj.data.materials.append(mat)

    # Active selection setup
    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)


build_grass_tuft()