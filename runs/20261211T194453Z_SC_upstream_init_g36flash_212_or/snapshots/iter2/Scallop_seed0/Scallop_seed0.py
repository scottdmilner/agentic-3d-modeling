import bpy
import bmesh
import math

def clear_scene():
    """Remove all existing objects, materials, and meshes."""
    for obj in list(bpy.data.objects):
        bpy.data.objects.remove(obj, do_unlink=True)
    for mat in list(bpy.data.materials):
        bpy.data.materials.remove(mat, do_unlink=True)
    for mesh in list(bpy.data.meshes):
        bpy.data.meshes.remove(mesh, do_unlink=True)

def create_outer_material():
    """Create procedural material with realistic brown-and-cream concentric growth rings."""
    mat = bpy.data.materials.new(name="Scallop_Outer")
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    links = mat.node_tree.links
    nodes.clear()

    output = nodes.new('ShaderNodeOutputMaterial')
    bsdf = nodes.new('ShaderNodeBsdfPrincipled')
    tex_coord = nodes.new('ShaderNodeTexCoord')
    mapping = nodes.new('ShaderNodeMapping')

    # Distance from hinge origin for concentric growth bands
    vec_len = nodes.new('ShaderNodeVectorMath')
    vec_len.operation = 'LENGTH'

    # Slight organic noise distortion for natural band variation
    noise = nodes.new('ShaderNodeTexNoise')
    noise.inputs['Scale'].default_value = 8.0
    noise.inputs['Detail'].default_value = 3.0
    noise.inputs['Distortion'].default_value = 0.4

    # Concentric wave texture
    wave = nodes.new('ShaderNodeTexWave')
    wave.wave_type = 'RINGS'
    wave.rings_direction = 'SPHERICAL'
    wave.inputs['Scale'].default_value = 22.0
    wave.inputs['Distortion'].default_value = 1.2
    wave.inputs['Detail'].default_value = 2.0

    # Color Ramp: Alternating Brown and Cream growth tones
    color_ramp = nodes.new('ShaderNodeValToRGB')
    ramp = color_ramp.color_ramp
    ramp.interpolation = 'LINEAR'
    
    ramp.elements[0].position = 0.05
    ramp.elements[0].color = (0.92, 0.84, 0.70, 1.0)  # Cream
    
    e1 = ramp.elements.new(0.30)
    e1.color = (0.42, 0.22, 0.10, 1.0)  # Warm medium brown
    
    e2 = ramp.elements.new(0.60)
    e2.color = (0.18, 0.08, 0.03, 1.0)  # Dark brown
    
    e3 = ramp.elements.new(0.85)
    e3.color = (0.86, 0.76, 0.62, 1.0)  # Light cream/tan

    # Bump map for subtle concentric physical ridges
    bump = nodes.new('ShaderNodeBump')
    bump.inputs['Strength'].default_value = 0.06

    # Node connections
    links.new(tex_coord.outputs['Object'], mapping.inputs['Vector'])
    links.new(mapping.outputs['Vector'], wave.inputs['Vector'])
    links.new(wave.outputs['Color'], color_ramp.inputs['Fac'])
    links.new(color_ramp.outputs['Color'], bsdf.inputs['Base Color'])
    
    bsdf.inputs['Roughness'].default_value = 0.4

    links.new(wave.outputs['Fac'], bump.inputs['Height'])
    links.new(bump.outputs['Normal'], bsdf.inputs['Normal'])

    links.new(bsdf.outputs['BSDF'], output.inputs['Surface'])
    return mat

def create_inner_material():
    """Create dark glossy interior material."""
    mat = bpy.data.materials.new(name="Scallop_Inner")
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs['Base Color'].default_value = (0.10, 0.05, 0.03, 1.0)  # Dark shell interior
        bsdf.inputs['Roughness'].default_value = 0.15  # Glossy nacre
    return mat

def generate_scallop_valve(name, is_top=False):
    """Generate accurate parametric scallop valve with realistic fan shape and ears."""
    nu = 65   # Angular resolution
    nv = 55   # Radial resolution

    verts = []
    faces = []

    max_angle = math.radians(54.0)
    num_ribs = 17
    depth = 0.22

    for j in range(nv):
        v_frac = j / (nv - 1)  # 0 at hinge line, 1 at outer margin
        for i in range(nu):
            u_frac = i / (nu - 1)
            u_norm = u_frac * 2.0 - 1.0  # -1.0 to +1.0
            angle = u_norm * max_angle

            if v_frac <= 0.18:
                # Auricles (Ears / Hinge Wings)
                # Straight hinge line at y=0 extending to wide corners, tapering to fan shoulder
                w_t = v_frac / 0.18
                hinge_half_w = 0.38
                fan_shoulder_x = 0.18 * math.sin(angle)
                
                x = (u_norm * hinge_half_w) * (1.0 - w_t) + fan_shoulder_x * w_t
                y = 0.14 * w_t * math.cos(angle * 0.5)
                
                z_dome = -depth * 0.12 * w_t * (1.0 - u_norm**2)
                z_rib = 0.0
                z_growth = 0.0
            else:
                # Main Fan Shell Body
                t = (v_frac - 0.18) / 0.82
                
                # Fan outline contour
                r_max = 1.0 * (math.cos(angle * 0.55) ** 0.45)
                r = 0.14 + t * (r_max - 0.14)

                x = r * math.sin(angle)
                y = r * math.cos(angle)

                # Concave dome cup curvature
                z_dome = -depth * math.sin(t * math.pi * 0.82) * math.cos(angle * 0.65)

                # Prominent radiating fan ribs
                rib_wave = math.cos(num_ribs * angle)
                rib_profile = math.copysign(abs(rib_wave) ** 0.75, rib_wave)
                rib_amp = 0.038 * (t ** 0.8)

                # Subtle concentric growth rings in geometry
                z_growth = 0.003 * t * math.sin(t * 48.0)

            z = z_dome + z_rib + z_growth

            if is_top:
                z = -z

            verts.append((x, y, z))

    # Quad faces topology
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

    # Recalculate face normals cleanly
    bm = bmesh.new()
    bm.from_mesh(mesh)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(mesh)
    bm.free()

    obj = bpy.data.objects.new(name, mesh)
    return obj

def main():
    clear_scene()

    mat_outer = create_outer_material()
    mat_inner = create_inner_material()

    # Bottom Valve Half
    valve_bottom = generate_scallop_valve("Valve_Bottom", is_top=False)
    bpy.context.collection.objects.link(valve_bottom)
    valve_bottom.data.materials.append(mat_outer)
    valve_bottom.data.materials.append(mat_inner)

    mod_sol_b = valve_bottom.modifiers.new(name="Solidify", type='SOLIDIFY')
    mod_sol_b.thickness = 0.024
    mod_sol_b.offset = -1.0
    mod_sol_b.material_offset = 1  # Dark interior material
    mod_sol_b.use_rim = True

    mod_sub_b = valve_bottom.modifiers.new(name="Subsurf", type='SUBSURF')
    mod_sub_b.levels = 1
    mod_sub_b.render_levels = 2

    # Top Valve Half
    valve_top = generate_scallop_valve("Valve_Top", is_top=True)
    bpy.context.collection.objects.link(valve_top)
    valve_top.data.materials.append(mat_outer)
    valve_top.data.materials.append(mat_inner)

    mod_sol_t = valve_top.modifiers.new(name="Solidify", type='SOLIDIFY')
    mod_sol_t.thickness = 0.024
    mod_sol_t.offset = 1.0
    mod_sol_t.material_offset = 1
    mod_sol_t.use_rim = True

    mod_sub_t = valve_top.modifiers.new(name="Subsurf", type='SUBSURF')
    mod_sub_t.levels = 1
    mod_sub_t.render_levels = 2

    # Apply modifiers before positioning
    for obj in (valve_bottom, valve_top):
        bpy.context.view_layer.objects.active = obj
        for mod in list(obj.modifiers):
            bpy.ops.object.modifier_apply(modifier=mod.name)

    # Position valve halves hinged together at y=0 and partially open
    valve_bottom.rotation_euler = (math.radians(-14.0), 0.0, 0.0)
    valve_top.rotation_euler = (math.radians(26.0), 0.0, 0.0)

    # Join into single cohesive object assembly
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

    # Orient assembled shell into three-quarter perspective pose at origin
    scallop.location = (0.0, 0.0, 0.0)
    scallop.rotation_euler = (math.radians(35.0), math.radians(-15.0), math.radians(-30.0))

if __name__ == "__main__":
    main()