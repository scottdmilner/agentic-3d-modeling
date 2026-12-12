import bpy
import bmesh
import math

def clear_scene():
    """Remove all existing objects, materials, and collections."""
    for obj in list(bpy.data.objects):
        bpy.data.objects.remove(obj, do_unlink=True)
    for mat in list(bpy.data.materials):
        bpy.data.materials.remove(mat, do_unlink=True)
    for mesh in list(bpy.data.meshes):
        bpy.data.meshes.remove(mesh, do_unlink=True)

def create_simple_material(name, color, roughness=0.4):
    """Create a basic procedural material with given base color and roughness."""
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs['Base Color'].default_value = color
        bsdf.inputs['Roughness'].default_value = roughness
    return mat

def generate_scallop_valve(name, is_top=False):
    """
    Generate high-detail geometric scallop valve with flat triangular auricles (ears)
    flanking a narrow straight hinge line at the base, 17 radial ribs on the main fan disk,
    and concentric growth rings.
    """
    nu = 65   # Resolution along width (13 left ear, 39 disk, 13 right ear)
    nv = 81   # Resolution along height from hinge to outer margin

    verts = []
    faces = []

    w_hinge = 0.62       # Half-width of the straight hinge line
    w_ear_top = 0.50     # Outer width at top of the triangular auricles
    y_ear = 0.36         # Height where auricles meet byssal notch
    x_umbo_base = 0.04   # Base radius of umbo at center hinge

    depth = 0.22 if is_top else 0.30
    num_ribs = 17

    for j in range(nv):
        v = j / (nv - 1)
        for i in range(nu):
            u = i / (nu - 1)  # 0 to 1

            if i < 12:
                # Left Auricle (Ear)
                t_ear = i / 12.0  # 0 (outer tip) to 1 (inner disk boundary)
                region = 'left_ear'
            elif i > 52:
                # Right Auricle (Ear)
                t_ear = (64 - i) / 12.0  # 0 (outer tip) to 1 (inner disk boundary)
                region = 'right_ear'
            else:
                # Central Fan Disk Body
                t_disk = (i - 12) / 40.0
                u_disk = t_disk * 2.0 - 1.0  # -1.0 to 1.0
                region = 'disk'

            # ---------------- MAIN DISK CALCULATIONS ----------------
            max_angle = math.radians(52.0)
            u_disk_eval = u_disk if region == 'disk' else (-1.0 if region == 'left_ear' else 1.0)
            angle_disk = u_disk_eval * max_angle

            margin_factor = math.cos(u_disk_eval * math.pi * 0.45)**0.25
            r_max = 1.65 * margin_factor
            r_disk = x_umbo_base + v * (r_max - x_umbo_base)

            x_disk = r_disk * math.sin(angle_disk)
            y_disk = r_disk * math.cos(angle_disk)

            r_norm = math.sqrt((x_disk / 1.2)**2 + ((y_disk - 0.75) / 1.25)**2)
            z_dome = -depth * math.cos(min(1.0, r_norm) * math.pi * 0.48) * (1.0 - 0.12 * u_disk_eval**2)

            rib_wave = math.cos(num_ribs * math.pi * u_disk_eval)
            rib_profile = math.copysign(abs(rib_wave)**0.75, rib_wave)
            rib_amp = 0.042 * (v**1.1)

            ring1 = math.sin(v * 36.0 * math.pi)
            ring2 = math.sin(v * 80.0 * math.pi + rib_wave * 0.4)
            growth_ring = (0.007 * ring1 + 0.0035 * ring2) * (0.15 + 0.85 * v)

            z_disk = z_dome + rib_profile * rib_amp + growth_ring

            # ---------------- REGION POSITIONING ----------------
            if region == 'disk':
                x = x_disk
                y = y_disk
                z = z_disk
            else:
                sign_x = -1.0 if region == 'left_ear' else 1.0

                if v <= 0.35:
                    frac_v = v / 0.35
                    # Hinge line at v=0: perfectly straight along X axis
                    x_hinge = sign_x * (w_hinge - t_ear * (w_hinge - x_umbo_base))
                    y_hinge = 0.0

                    # Ear top edge at v=0.35
                    r_disk_ear = x_umbo_base + 0.35 * (1.65 * math.cos(math.pi * 0.45)**0.25 - x_umbo_base)
                    x_disk_at_ear = r_disk_ear * math.sin(sign_x * max_angle)
                    x_top = sign_x * (w_ear_top - t_ear * (w_ear_top - abs(x_disk_at_ear)))
                    y_top = y_ear * (1.0 - 0.12 * (1.0 - t_ear))  # Slight notch contour

                    x = x_hinge * (1.0 - frac_v) + x_top * frac_v
                    y = y_hinge * (1.0 - frac_v) + y_top * frac_v

                    # Fine horizontal striations on ears
                    ear_striation = 0.0035 * math.sin(frac_v * 22.0 * math.pi)
                    z_ear = -depth * 0.06 * frac_v * (1.0 - 0.5 * t_ear) + ear_striation
                else:
                    # Above ear height: blend smoothly onto fan disk outer edge
                    frac_after = (v - 0.35) / 0.65
                    blend = math.sin(frac_after * math.pi * 0.5)

                    r_disk_ear = x_umbo_base + 0.35 * (1.65 * math.cos(math.pi * 0.45)**0.25 - x_umbo_base)
                    x_disk_at_ear = r_disk_ear * math.sin(sign_x * max_angle)
                    x_top = sign_x * (w_ear_top - t_ear * (w_ear_top - abs(x_disk_at_ear)))
                    y_top = y_ear * (1.0 - 0.12 * (1.0 - t_ear))

                    x = x_top * (1.0 - blend) + x_disk * blend
                    y = y_top * (1.0 - blend) + y_disk * blend
                    z_ear = z_disk * (1.0 - (1.0 - blend) * 0.4)

                # Smoothly blend ear Z to main disk Z at inner ear boundary (t_ear = 1)
                z = z_ear * (1.0 - t_ear**2) + z_disk * (t_ear**2)

            if is_top:
                z = -z * 0.85

            verts.append((x, y, z))

    # Quad mesh indexing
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

    # Ensure correct outward face normals
    bm = bmesh.new()
    bm.from_mesh(mesh)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(mesh)
    bm.free()

    obj = bpy.data.objects.new(name, mesh)
    return obj

def apply_vertex_colors(obj):
    """Add vertex color attribute for outer growth rings and fan coloring."""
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

    # Materials for shell surface and dark interior
    mat_outer = create_simple_material("Scallop_Outer", (0.68, 0.52, 0.38, 1.0), roughness=0.5)
    mat_inner = create_simple_material("Scallop_Inner", (0.12, 0.06, 0.04, 1.0), roughness=0.2)

    # Generate Bottom Valve Half
    valve_bottom = generate_scallop_valve("Valve_Bottom", is_top=False)
    bpy.context.collection.objects.link(valve_bottom)
    apply_vertex_colors(valve_bottom)

    valve_bottom.data.materials.append(mat_outer)
    valve_bottom.data.materials.append(mat_inner)

    mod_sol_b = valve_bottom.modifiers.new(name="Solidify", type='SOLIDIFY')
    mod_sol_b.thickness = 0.028
    mod_sol_b.offset = -1.0
    mod_sol_b.material_offset = 1
    mod_sol_b.use_rim = True

    mod_sub_b = valve_bottom.modifiers.new(name="Subsurf", type='SUBSURF')
    mod_sub_b.levels = 1
    mod_sub_b.render_levels = 2

    # Generate Top Valve Half
    valve_top = generate_scallop_valve("Valve_Top", is_top=True)
    bpy.context.collection.objects.link(valve_top)
    apply_vertex_colors(valve_top)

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

    # Apply modifiers cleanly
    for obj in (valve_bottom, valve_top):
        bpy.ops.object.select_all(action='DESELECT')
        obj.select_set(True)
        bpy.context.view_layer.objects.active = obj
        for mod in list(obj.modifiers):
            bpy.ops.object.modifier_apply(modifier=mod.name)

    # Position valves hinged directly along base hinge line and partially open
    valve_bottom.rotation_euler = (math.radians(-14.0), 0.0, 0.0)
    valve_bottom.location = (0.0, 0.0, -0.01)

    valve_top.rotation_euler = (math.radians(18.0), 0.0, 0.0)
    valve_top.location = (0.0, 0.0, 0.01)

    # Join both valves into a single cohesive object assembly
    bpy.ops.object.select_all(action='DESELECT')
    valve_bottom.select_set(True)
    valve_top.select_set(True)
    bpy.context.view_layer.objects.active = valve_bottom
    bpy.ops.object.join()

    scallop = bpy.context.view_layer.objects.active
    scallop.name = "ScallopShell"

    # Set Smooth Shading (Blender 5.0 compatible)
    try:
        scallop.data.shade_smooth()
    except AttributeError:
        for poly in scallop.data.polygons:
            poly.use_smooth = True

    # Center origin to bounds geometry
    bpy.ops.object.origin_set(type='ORIGIN_GEOMETRY', center='BOUNDS')

    # Orient the assembled shell into a three-quarter perspective pose at origin
    scallop.location = (0.0, 0.0, 0.0)
    scallop.rotation_euler = (math.radians(28.0), math.radians(-12.0), math.radians(-38.0))

if __name__ == "__main__":
    main()
