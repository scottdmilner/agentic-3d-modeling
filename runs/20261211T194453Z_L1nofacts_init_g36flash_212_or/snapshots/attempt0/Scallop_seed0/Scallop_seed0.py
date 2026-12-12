import bpy
import bmesh
import math
from mathutils import Vector, Matrix

def clear_scene():
    """Remove all existing objects, materials, and collections."""
    for obj in list(bpy.data.objects):
        bpy.data.objects.remove(obj, do_unlink=True)
    for mat in list(bpy.data.materials):
        bpy.data.materials.remove(mat, do_unlink=True)
    for mesh in list(bpy.data.meshes):
        bpy.data.meshes.remove(mesh, do_unlink=True)

def create_outer_material():
    """Create procedural material for outer shell with concentric brown & cream growth rings."""
    mat = bpy.data.materials.new(name="Scallop_Outer")
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    links = mat.node_tree.links
    nodes.clear()

    output = nodes.new('ShaderNodeOutputMaterial')
    bsdf = nodes.new('ShaderNodeBsdfPrincipled')
    tex_coord = nodes.new('ShaderNodeTexCoord')
    mapping = nodes.new('ShaderNodeMapping')
    noise = nodes.new('ShaderNodeNoiseTexture')
    color_ramp = nodes.new('ShaderNodeValToRGB')
    
    # Distance calculation nodes for concentric rings from umbo (hinge center)
    sep_xyz = nodes.new('ShaderNodeSeparateXYZ')
    math_x_sq = nodes.new('ShaderNodeMath')
    math_x_sq.operation = 'MULTIPLY'
    math_y_sq = nodes.new('ShaderNodeMath')
    math_y_sq.operation = 'MULTIPLY'
    math_add = nodes.new('ShaderNodeMath')
    math_add.operation = 'ADD'
    math_sqrt = nodes.new('ShaderNodeMath')
    math_sqrt.operation = 'SQRT'

    math_noise_scale = nodes.new('ShaderNodeMath')
    math_noise_scale.operation = 'MULTIPLY'
    math_noise_scale.inputs[1].default_value = 0.06

    math_dist_wobble = nodes.new('ShaderNodeMath')
    math_dist_wobble.operation = 'ADD'

    math_freq = nodes.new('ShaderNodeMath')
    math_freq.operation = 'MULTIPLY'
    math_freq.inputs[1].default_value = 8.5  # Growth ring density

    math_frac = nodes.new('ShaderNodeMath')
    math_frac.operation = 'FRACTION'

    # Noise texture settings for subtle natural distortion
    noise.inputs['Scale'].default_value = 16.0
    noise.inputs['Detail'].default_value = 4.0

    # Color Ramp for Concentric Growth Rings (Browns, Tans, Creams)
    ramp = color_ramp.color_ramp
    ramp.interpolation = 'LINEAR'
    
    # Stop 0: Deep Mocha Brown
    ramp.elements[0].position = 0.0
    ramp.elements[0].color = (0.16, 0.07, 0.03, 1.0)
    
    # Stop 1: Warm Cream
    ramp.elements[1].position = 0.20
    ramp.elements[1].color = (0.88, 0.80, 0.66, 1.0)
    
    # Additional Stops
    e2 = ramp.elements.new(0.40)
    e2.color = (0.42, 0.19, 0.08, 1.0)  # Chestnut brown
    
    e3 = ramp.elements.new(0.60)
    e3.color = (0.92, 0.86, 0.74, 1.0)  # Soft off-white cream
    
    e4 = ramp.elements.new(0.80)
    e4.color = (0.55, 0.28, 0.13, 1.0)  # Golden tan/brown
    
    e5 = ramp.elements.new(1.0)
    e5.color = (0.16, 0.07, 0.03, 1.0)  # Deep brown

    # Node Connections
    links.new(tex_coord.outputs['Object'], mapping.inputs['Vector'])
    links.new(mapping.outputs['Vector'], sep_xyz.inputs['Vector'])

    # Radius = sqrt((X*0.75)^2 + Y^2)
    math_x_scaled = nodes.new('ShaderNodeMath')
    math_x_scaled.operation = 'MULTIPLY'
    math_x_scaled.inputs[1].default_value = 0.75
    links.new(sep_xyz.outputs['X'], math_x_scaled.inputs[0])

    links.new(math_x_scaled.outputs['Value'], math_x_sq.inputs[0])
    links.new(math_x_scaled.outputs['Value'], math_x_sq.inputs[1])
    links.new(sep_xyz.outputs['Y'], math_y_sq.inputs[0])
    links.new(sep_xyz.outputs['Y'], math_y_sq.inputs[1])

    links.new(math_x_sq.outputs['Value'], math_add.inputs[0])
    links.new(math_y_sq.outputs['Value'], math_add.inputs[1])
    links.new(math_add.outputs['Value'], math_sqrt.inputs[0])

    # Add noise wobble
    links.new(tex_coord.outputs['Object'], noise.inputs['Vector'])
    links.new(noise.outputs['Fac'], math_noise_scale.inputs[0])
    links.new(math_sqrt.outputs['Value'], math_dist_wobble.inputs[0])
    links.new(math_noise_scale.outputs['Value'], math_dist_wobble.inputs[1])

    # Frequency & Fraction -> Color Ramp
    links.new(math_dist_wobble.outputs['Value'], math_freq.inputs[0])
    links.new(math_freq.outputs['Value'], math_frac.inputs[0])
    links.new(math_frac.outputs['Value'], color_ramp.inputs['Fac'])

    # Material outputs
    links.new(color_ramp.outputs['Color'], bsdf.inputs['Base Color'])
    bsdf.inputs['Roughness'].default_value = 0.52
    links.new(bsdf.outputs['BSDF'], output.inputs['Surface'])

    return mat

def create_inner_material():
    """Create procedural material for shell interior with a darker, smooth polished appearance."""
    mat = bpy.data.materials.new(name="Scallop_Inner")
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    links = mat.node_tree.links
    nodes.clear()

    output = nodes.new('ShaderNodeOutputMaterial')
    bsdf = nodes.new('ShaderNodeBsdfPrincipled')
    tex_coord = nodes.new('ShaderNodeTexCoord')
    color_ramp = nodes.new('ShaderNodeValToRGB')
    sep_xyz = nodes.new('ShaderNodeSeparateXYZ')

    # Gradient from darker hinge interior to rich dark amber shell interior
    ramp = color_ramp.color_ramp
    ramp.elements[0].position = 0.0
    ramp.elements[0].color = (0.05, 0.03, 0.025, 1.0)  # Very dark brown
    ramp.elements[1].position = 1.0
    ramp.elements[1].color = (0.13, 0.07, 0.05, 1.0)   # Dark polished chocolate

    links.new(tex_coord.outputs['Object'], sep_xyz.inputs['Vector'])
    links.new(sep_xyz.outputs['Y'], color_ramp.inputs['Fac'])
    links.new(color_ramp.outputs['Color'], bsdf.inputs['Base Color'])

    bsdf.inputs['Roughness'].default_value = 0.22  # Smooth glossy interior
    links.new(bsdf.outputs['BSDF'], output.inputs['Surface'])

    return mat

def generate_scallop_valve(name, is_top=False):
    """Generate high-detail geometric scallop valve with fan shape, auricles (ears), radial ribs, and growth rings."""
    nu = 95   # Radial angular resolution
    nv = 130  # Concentric growth resolution

    verts = []
    faces = []

    v_ear = 0.22
    w_hinge = 0.62
    w_notch = 0.38
    depth = 0.28 if is_top else 0.36

    for j in range(nv):
        v = j / (nv - 1)
        for i in range(nu):
            u = (i / (nu - 1)) * 2.0 - 1.0  # -1.0 to 1.0

            if v <= v_ear:
                # Auricle (Hinge Ear / Wing) region
                t_ear = v / v_ear
                w_edge = w_hinge + (w_notch - w_hinge) * t_ear
                x = u * w_edge
                y = v * 0.42

                # Striations on hinge ears
                ear_rib = 0.006 * math.sin(u * 26.0 * math.pi) * (1.0 - t_ear * 0.4)
                z = -depth * 0.12 * (1.0 - u**2) * t_ear + ear_rib

            else:
                # Main Fan Body
                t = (v - v_ear) / (1.0 - v_ear)
                max_angle = math.radians(53.0)
                angle = u * max_angle

                # Curved fan boundary contour
                margin = math.cos(u * math.pi * 0.46)**0.22
                r = 0.42 + t * 1.68 * margin

                x = r * math.sin(angle)
                y = 0.42 * (1.0 - t) + r * math.cos(angle)

                # Base dome / shell cupping
                r_norm = math.sqrt((x / 1.3)**2 + ((y - 0.95) / 1.4)**2)
                z_dome = -depth * math.cos(min(1.0, r_norm) * math.pi * 0.48) * (1.0 - 0.18 * u**2)

                # 17 Prominent Radial Costae (Ribs)
                num_ribs = 17
                rib_wave = math.cos(num_ribs * math.pi * u)
                rib_profile = math.copysign(abs(rib_wave)**0.72, rib_wave)
                rib_amp = 0.046 * (t**1.15)

                # Secondary fine ribbing
                sub_rib = 0.007 * math.cos(num_ribs * 3 * math.pi * u) * t

                # Concentric growth ring ridges
                ring1 = math.sin(t * 40.0 * math.pi)
                ring2 = math.sin(t * 95.0 * math.pi + rib_wave * 0.5)
                ring3 = math.sin(t * 190.0 * math.pi)
                growth_ring = (0.010 * ring1 + 0.005 * ring2 + 0.003 * ring3) * (0.15 + 0.85 * t)

                z = z_dome + rib_profile * rib_amp + sub_rib + growth_ring

            # Invert depth direction for top valve half
            if is_top:
                z = -z * 0.85

            verts.append((x, y, z))

    # Construct quad mesh topology
    for j in range(nv - 1):
        for i in range(nu - 1):
            i0 = j * nu + i
            i1 = i0 + 1
            i2 = (j + 1) * nu + 1 + i
            i3 = (j + 1) * nu + i
            
            if is_top:
                faces.append((i0, i3, i2, i1))
            else:
                faces.append((i0, i1, i2, i3))

    mesh = bpy.data.meshes.new(name + "_mesh")
    mesh.from_pydata(verts, [], faces)
    mesh.update()

    # Recalculate face normals cleanly using bmesh
    bm = bmesh.new()
    bm.from_mesh(mesh)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(mesh)
    bm.free()

    obj = bpy.data.objects.new(name, mesh)
    return obj

def apply_color_attributes(obj, is_top=False):
    """Add vertex color attribute for outer growth rings and inner shading."""
    mesh = obj.data
    color_layer = mesh.color_attributes.new(name="Col", type='BYTE_COLOR', domain='CORNER')
    
    cream = (0.88, 0.80, 0.66, 1.0)
    brown = (0.38, 0.18, 0.08, 1.0)
    dark_brown = (0.16, 0.07, 0.03, 1.0)

    for loop in mesh.loops:
        v_idx = loop.vertex_index
        co = mesh.vertices[v_idx].co
        r = math.sqrt((co.x * 0.75)**2 + co.y**2)
        
        ring_val = 0.5 + 0.5 * math.sin(r * 34.0 + math.sin(co.x * 6.0) * 0.4)
        
        if ring_val > 0.55:
            t_col = (ring_val - 0.55) / 0.45
            col = [cream[k] * (1 - t_col) + brown[k] * t_col for k in range(4)]
        else:
            t_col = ring_val / 0.55
            col = [dark_brown[k] * (1 - t_col) + cream[k] * t_col for k in range(4)]

        color_layer.data[loop.index].color = col

def main():
    clear_scene()

    # Create procedural materials
    mat_outer = create_outer_material()
    mat_inner = create_inner_material()

    # Generate Bottom Valve Half
    valve_bottom = generate_scallop_valve("Valve_Bottom", is_top=False)
    bpy.context.collection.objects.link(valve_bottom)
    apply_color_attributes(valve_bottom, is_top=False)

    # Assign Materials (Slot 0: Outer, Slot 1: Inner)
    valve_bottom.data.materials.append(mat_outer)
    valve_bottom.data.materials.append(mat_inner)

    # Solidify & Subsurf for Bottom Valve
    mod_sol_b = valve_bottom.modifiers.new(name="Solidify", type='SOLIDIFY')
    mod_sol_b.thickness = 0.034
    mod_sol_b.offset = -1.0
    mod_sol_b.material_offset = 1  # Inner faces get dark interior material
    mod_sol_b.use_rim = True

    mod_sub_b = valve_bottom.modifiers.new(name="Subsurf", type='SUBSURF')
    mod_sub_b.levels = 1
    mod_sub_b.render_levels = 2

    # Generate Top Valve Half
    valve_top = generate_scallop_valve("Valve_Top", is_top=True)
    bpy.context.collection.objects.link(valve_top)
    apply_color_attributes(valve_top, is_top=True)

    valve_top.data.materials.append(mat_outer)
    valve_top.data.materials.append(mat_inner)

    mod_sol_t = valve_top.modifiers.new(name="Solidify", type='SOLIDIFY')
    mod_sol_t.thickness = 0.034
    mod_sol_t.offset = 1.0
    mod_sol_t.material_offset = 1
    mod_sol_t.use_rim = True

    mod_sub_t = valve_top.modifiers.new(name="Subsurf", type='SUBSURF')
    mod_sub_t.levels = 1
    mod_sub_t.render_levels = 2

    # Apply modifiers before hinge rotation and assembly
    for obj in (valve_bottom, valve_top):
        bpy.context.view_layer.objects.active = obj
        for mod in list(obj.modifiers):
            bpy.ops.object.modifier_apply(modifier=mod.name)

    # Position valve halves hinged together and partially open
    # Hinge line is along X axis at Y=0
    valve_bottom.rotation_euler = (math.radians(-13.0), 0.0, 0.0)
    valve_bottom.location = (0.0, 0.0, -0.02)

    valve_top.rotation_euler = (math.radians(17.0), 0.0, 0.0)
    valve_top.location = (0.0, 0.0, 0.02)

    # Join both valves into ONE single cohesive object assembly
    bpy.ops.object.select_all(action='DESELECT')
    valve_bottom.select_set(True)
    valve_top.select_set(True)
    bpy.context.view_layer.objects.active = valve_bottom
    bpy.ops.object.join()

    scallop = bpy.context.view_layer.objects.active
    scallop.name = "ScallopShell"

    # Set Smooth Shading
    for poly in scallop.data.polygons:
        poly.use_smooth = True

    # Center origin to bounds geometry
    bpy.ops.object.origin_set(type='ORIGIN_GEOMETRY', center='BOUNDS')

    # Orient the assembled shell into a dramatic three-quarter perspective pose at origin
    scallop.location = (0.0, 0.0, 0.0)
    scallop.rotation_euler = (math.radians(28.0), math.radians(-12.0), math.radians(-38.0))

if __name__ == "__main__":
    main()