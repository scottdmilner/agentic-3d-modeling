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
    """Create procedural material with brown-and-cream concentric growth rings."""
    mat = bpy.data.materials.new(name="Scallop_Outer")
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    links = mat.node_tree.links
    nodes.clear()

    output = nodes.new('ShaderNodeOutputMaterial')
    bsdf = nodes.new('ShaderNodeBsdfPrincipled')
    tex_coord = nodes.new('ShaderNodeTexCoord')
    mapping = nodes.new('ShaderNodeMapping')
    wave = nodes.new('ShaderNodeTexWave')
    color_ramp = nodes.new('ShaderNodeValToRGB')
    bump = nodes.new('ShaderNodeBump')

    # Wave texture settings for concentric rings
    wave.wave_type = 'RINGS'
    wave.rings_direction = 'SPHERICAL'
    wave.inputs['Scale'].default_value = 16.0
    wave.inputs['Distortion'].default_value = 2.0
    wave.inputs['Detail'].default_value = 3.0

    # Color Ramp: Dark brown to cream tones
    ramp = color_ramp.color_ramp
    ramp.elements[0].position = 0.15
    ramp.elements[0].color = (0.22, 0.10, 0.04, 1.0)  # Dark brown
    
    ramp.elements[1].position = 0.85
    ramp.elements[1].color = (0.90, 0.82, 0.68, 1.0)  # Cream
    
    e1 = ramp.elements.new(0.50)
    e1.color = (0.55, 0.32, 0.16, 1.0)  # Medium warm brown

    # Links
    links.new(tex_coord.outputs['Object'], mapping.inputs['Vector'])
    links.new(mapping.outputs['Vector'], wave.inputs['Vector'])
    links.new(wave.outputs['Color'], color_ramp.inputs['Fac'])
    links.new(color_ramp.outputs['Color'], bsdf.inputs['Base Color'])
    
    bsdf.inputs['Roughness'].default_value = 0.4

    # Subtle surface bump
    bump.inputs['Strength'].default_value = 0.05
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
        bsdf.inputs['Roughness'].default_value = 0.2
    return mat

def generate_scallop_valve(name, is_top=False):
    """Generate high-detail geometric scallop valve with fan shape and proper auricles (ears)."""
    nu = 71   # Radial cross resolution
    nv = 81   # Growth length resolution

    verts = []
    faces = []

    v_ear = 0.20
    depth = 0.22 if is_top else 0.30

    for j in range(nv):
        v = j / (nv - 1)
        for i in range(nu):
            u = i / (nu - 1)
            u_norm = u * 2.0 - 1.0  # -1.0 to 1.0

            if v <= v_ear:
                # Auricles (Straight hinge wings)
                t_ear = v / v_ear
                y = v * 0.22
                w = 0.44 * (1.0 - t_ear) + 0.32 * t_ear
                x = u_norm * w
                z = -depth * 0.15 * (1.0 - u_norm**2) * t_ear
            else:
                # Main Fan Body
                t = (v - v_ear) / (1.0 - v_ear)
                max_angle = math.radians(52.0)
                angle = u_norm * max_angle

                # Curved outer fan contour
                r_max = 1.35 * math.cos(u_norm * math.pi * 0.42)**0.25
                r = 0.32 + t * (r_max - 0.32)

                x = r * math.sin(angle)
                y = 0.22 * (1.0 - t) + r * math.cos(angle)

                # Dome curvature
                z_dome = -depth * math.sin(t * math.pi * 0.85) * (1.0 - 0.18 * u_norm**2)

                # 17 Prominent Radial Ribs
                num_ribs = 17
                rib_wave = math.cos(num_ribs * math.pi * u_norm)
                rib_profile = math.copysign(abs(rib_wave)**0.7, rib_wave)
                rib_amp = 0.042 * (t**0.85)

                # Concentric growth ridges
                growth_ring = 0.005 * math.sin(t * 36.0 * math.pi) * t

                z = z_dome + rib_profile * rib_amp + growth_ring

            if is_top:
                z = -z * 0.85

            verts.append((x, y, z))

    # Construct quad topology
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
    mod_sol_b.thickness = 0.028
    mod_sol_b.offset = -1.0
    mod_sol_b.material_offset = 1  # Dark interior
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
    mod_sol_t.thickness = 0.028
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

    # Position valve halves hinged together and partially open
    valve_bottom.rotation_euler = (math.radians(-12.0), 0.0, 0.0)
    valve_top.rotation_euler = (math.radians(28.0), 0.0, 0.0)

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
    scallop.rotation_euler = (math.radians(32.0), math.radians(-15.0), math.radians(-32.0))

if __name__ == "__main__":
    main()