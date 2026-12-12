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
    """Create a rich, dark-green foliage material with height gradient."""
    mat = bpy.data.materials.new(name="DarkGrassMaterial")
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    links = mat.node_tree.links

    nodes.clear()

    output = nodes.new(type='ShaderNodeOutputMaterial')
    output.location = (700, 0)

    bsdf = nodes.new(type='ShaderNodeBsdfPrincipled')
    bsdf.location = (400, 0)

    tex_coord = nodes.new(type='ShaderNodeTexCoord')
    tex_coord.location = (-600, 0)

    sep_xyz = nodes.new(type='ShaderNodeSeparateXYZ')
    sep_xyz.location = (-400, 0)

    map_range = nodes.new(type='ShaderNodeMapRange')
    map_range.location = (-200, 0)
    map_range.inputs['From Min'].default_value = 0.0
    map_range.inputs['From Max'].default_value = 0.35
    map_range.inputs['To Min'].default_value = 0.0
    map_range.inputs['To Max'].default_value = 1.0

    color_ramp = nodes.new(type='ShaderNodeValToRGB')
    color_ramp.location = (0, 0)

    # Color gradient: Dark earthy root -> Deep forest green body -> Rich dark green tip
    ramp = color_ramp.color_ramp
    ramp.elements[0].position = 0.0
    ramp.elements[0].color = (0.02, 0.03, 0.008, 1.0)  # Dark root

    ramp.elements[1].position = 0.25
    ramp.elements[1].color = (0.008, 0.05, 0.01, 1.0)  # Dark green lower blade

    e2 = ramp.elements.new(0.7)
    e2.color = (0.012, 0.075, 0.015, 1.0)  # Deep forest green mid

    ramp.elements[-1].position = 1.0
    ramp.elements[-1].color = (0.025, 0.09, 0.02, 1.0)  # Soft green tip

    links.new(tex_coord.outputs['Object'], sep_xyz.inputs['Vector'])
    links.new(sep_xyz.outputs['Z'], map_range.inputs['Value'])
    links.new(map_range.outputs['Result'], color_ramp.inputs['Factor'])
    links.new(color_ramp.outputs['Color'], bsdf.inputs['Base Color'])

    # Matte leaf surface properties
    if "Roughness" in bsdf.inputs:
        bsdf.inputs["Roughness"].default_value = 0.45
    if "Specular IOR Level" in bsdf.inputs:
        bsdf.inputs["Specular IOR Level"].default_value = 0.25
    elif "Specular" in bsdf.inputs:
        bsdf.inputs["Specular"].default_value = 0.25

    if "Subsurface Weight" in bsdf.inputs:
        bsdf.inputs["Subsurface Weight"].default_value = 0.05

    links.new(bsdf.outputs['BSDF'], output.inputs['Surface'])
    return mat


def generate_blade(bm, base_pos, radial_angle, length, max_width, bend_angle, droop_factor):
    """Generate a smoothly arching grass blade with V-shaped cross section and proper root taper."""
    segments = 12
    ring_verts = []

    cos_a = math.cos(radial_angle)
    sin_a = math.sin(radial_angle)
    out_dir = Vector((cos_a, sin_a, 0.0))

    # Construct curved path using Bezier-like trajectory
    p0 = base_pos.copy()
    
    # Control points for realistic arching curve
    p1 = p0 + Vector((out_dir.x * length * 0.2 * math.sin(bend_angle),
                      out_dir.y * length * 0.2 * math.sin(bend_angle),
                      length * 0.5 * math.cos(bend_angle)))
    
    p2 = p0 + Vector((out_dir.x * length * math.sin(bend_angle * 1.2),
                      out_dir.y * length * math.sin(bend_angle * 1.2),
                      length * math.cos(bend_angle) - length * droop_factor))

    for i in range(segments + 1):
        t = i / segments
        
        # Quadratic Bezier position along blade length
        curr_pos = (1 - t)**2 * p0 + 2 * (1 - t) * t * p1 + t**2 * p2

        # Tangent vector
        tangent = (-2 * (1 - t) * p0 + 2 * (1 - 2 * t) * p1 + 2 * t * p2).normalized()

        # Local cross-section framing
        up_ref = Vector((0, 0, 1))
        if abs(tangent.z) > 0.98:
            up_ref = Vector((1, 0, 0))
        
        side = tangent.cross(up_ref).normalized()
        norm = side.cross(tangent).normalized()

        # Slight twist along blade
        twist = math.sin(t * math.pi) * 0.15
        rot = Matrix.Rotation(twist, 3, tangent)
        side = rot @ side
        norm = rot @ norm

        # Width tapering: starts tight at root, reaches max width near 20%, tapers to sharp tip
        if t < 0.15:
            w = max_width * (0.2 + 0.8 * (t / 0.15))
        else:
            w = max_width * ((1.0 - t) / 0.85) ** 1.1

        w = max(w, 0.0002)
        keel_depth = w * 0.35  # V-shaped leaf crease depth

        v_left = curr_pos - side * (w * 0.5)
        v_mid = curr_pos - norm * keel_depth
        v_right = curr_pos + side * (w * 0.5)

        bm_l = bm.verts.new(v_left)
        bm_m = bm.verts.new(v_mid)
        bm_r = bm.verts.new(v_right)

        ring_verts.append((bm_l, bm_m, bm_r))

    # Build faces along blade body
    for i in range(segments):
        r0 = ring_verts[i]
        r1 = ring_verts[i + 1]
        bm.faces.new((r0[0], r1[0], r1[1], r0[1]))
        bm.faces.new((r0[1], r1[1], r1[2], r0[2]))


def build_grass_tuft():
    """Generate a compact tuft of grass with hundreds of layered arching blades."""
    clear_scene()
    random.seed(101)

    bm = bmesh.new()

    # Layer 1: Inner core upright shoot blades (tight center, standing tall)
    for _ in range(80):
        r = random.uniform(0.001, 0.012)
        angle = random.uniform(0.0, math.tau)
        base = Vector((r * math.cos(angle), r * math.sin(angle), random.uniform(0.0, 0.005)))
        
        length = random.uniform(0.22, 0.35)
        width = random.uniform(0.008, 0.013)
        bend = math.radians(random.uniform(10.0, 28.0))
        droop = random.uniform(0.05, 0.15)
        
        generate_blade(bm, base, angle, length, width, bend, droop)

    # Layer 2: Main middle layer arching outwards
    for _ in range(140):
        r = random.uniform(0.008, 0.025)
        angle = random.uniform(0.0, math.tau)
        base = Vector((r * math.cos(angle), r * math.sin(angle), random.uniform(0.0, 0.008)))
        
        length = random.uniform(0.28, 0.42)
        width = random.uniform(0.010, 0.016)
        bend = math.radians(random.uniform(30.0, 60.0))
        droop = random.uniform(0.15, 0.35)
        
        generate_blade(bm, base, angle, length, width, bend, droop)

    # Layer 3: Outer low-sweeping & heavily curved blades
    for _ in range(100):
        r = random.uniform(0.015, 0.035)
        angle = random.uniform(0.0, math.tau)
        base = Vector((r * math.cos(angle), r * math.sin(angle), random.uniform(0.0, 0.006)))
        
        length = random.uniform(0.24, 0.38)
        width = random.uniform(0.009, 0.015)
        bend = math.radians(random.uniform(55.0, 85.0))
        droop = random.uniform(0.35, 0.60)
        
        generate_blade(bm, base, angle, length, width, bend, droop)

    # Create mesh object
    mesh = bpy.data.meshes.new("GrassTuftMesh")
    bm.to_mesh(mesh)
    bm.free()

    for p in mesh.polygons:
        p.use_smooth = True

    obj = bpy.data.objects.new("GrassTuft", mesh)
    bpy.context.collection.objects.link(obj)

    # Slight physical thickness modifier
    solid = obj.modifiers.new(name="Solidify", type='SOLIDIFY')
    solid.thickness = 0.0004
    solid.use_even_offset = True

    # Assign dark green procedural material
    mat = create_grass_material()
    obj.data.materials.append(mat)

    # Ensure object active and selected
    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)


build_grass_tuft()