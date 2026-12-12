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
    Generate high-detail geometric scallop valve with fan shape, 
    flat triangular auricles (ears) at the hinge line, 17 radial ribs, and growth ridges.
    """
    nu = 81   # Radial angular resolution
    nv = 101  # Concentric growth resolution

    verts = []
    faces = []

    # Valve proportions
    depth = 0.22 if is_top else 0.28
    w_hinge = 0.46     # Half-width at straight hinge line (y=0)
    w_notch = 0.30     # Half-width at ear notch where ears meet fan
    y_notch = 0.18     # Height where ears transition into main fan
    v_ear = 0.18       # Fraction of v parameter dedicated to ear region
    
    num_ribs = 17      # Classic scallop costae count
    max_angle = math.radians(54.0)

    for j in range(nv):
        v = j / (nv - 1)
        
        for i in range(nu):
            u = i / (nu - 1)
            u_norm = u * 2.0 - 1.0  # -1.0 to +1.0

            if v <= v_ear:
                # --- Auricle (Hinge Ear / Wing) Region ---
                t_e = v / v_ear  # 0.0 to 1.0 in ear region
                
                # Outer edge slants smoothly from wide hinge line down to ear notch
                w_current = w_hinge * (1.0 - t_e) + w_notch * t_e
                x = u_norm * w_current
                y = t_e * y_notch

                # Flat ear surface with slight central ridge and fine striations
                z_base = -depth * 0.12 * (1.0 - u_norm**2) * t_e
                ear_striation = (0.003 * math.sin(t_e * 28.0 * math.pi) + 
                                0.002 * math.cos(u_norm * 16.0 * math.pi)) * t_e
                growth_ring = 0.003 * math.sin(v * 40.0 * math.pi)
                
                z = z_base + ear_striation + growth_ring

            else:
                # --- Main Fan Body Region ---
                t_f = (v - v_ear) / (1.0 - v_ear)  # 0.0 to 1.0 in fan region

                angle = u_norm * max_angle
                
                # Broad convex fan rim contour
                margin_factor = math.cos(u_norm * math.pi * 0.42)**0.25
                r_outer = 1.32 * margin_factor
                x_outer = r_outer * math.sin(angle)
                y_outer = y_notch + r_outer * math.cos(angle)

                x_notch = u_norm * w_notch
                x = (1.0 - t_f) * x_notch + t_f * x_outer
                y = (1.0 - t_f) * y_notch + t_f * y_outer

                # Bowl / dome curvature seamlessly extending from beak/ear base
                z_dome = -depth * (0.12 * (1.0 - u_norm**2) * (1.0 - t_f) + 
                                  math.sin(t_f * math.pi * 0.5) * math.cos(u_norm * math.pi * 0.38) * 0.88)

                # 17 Prominent Radial Ribs (Costae)
                rib_wave = math.cos(num_ribs * math.pi * u_norm)
                rib_profile = math.copysign(abs(rib_wave)**0.7, rib_wave)
                rib_amp = 0.040 * (t_f**1.1)

                # Secondary fine striations & concentric growth rings (annuli)
                sub_rib = 0.004 * math.cos(num_ribs * 3 * math.pi * u_norm) * t_f
                ring1 = math.sin(t_f * 32.0 * math.pi)
                ring2 = math.sin(t_f * 75.0 * math.pi + rib_wave * 0.4)
                growth_ring = (0.006 * ring1 + 0.003 * ring2) * (0.2 + 0.8 * t_f)

                z = z_dome + rib_profile * rib_amp + sub_rib + growth_ring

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

    # Recalculate face normals cleanly
    bm = bmesh.new()
    bm.from_mesh(mesh)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(mesh)
    bm.free()

    obj = bpy.data.objects.new(name, mesh)
    return obj

def apply_vertex_colors(obj):
    """Add vertex color attribute for outer growth rings and natural shell coloration."""
    mesh = obj.data
    color_layer = mesh.color_attributes.new(name="Col", type='BYTE_COLOR', domain='CORNER')
    
    cream = (0.88, 0.80, 0.66, 1.0)
    brown = (0.38, 0.18, 0.08, 1.0)
    dark_brown = (0.16, 0.07, 0.03, 1.0)

    for loop in mesh.loops:
        v_idx = loop.vertex_index
        co = mesh.vertices[v_idx].co
        r = math.sqrt((co.x * 0.75)**2 + (co.y - 0.18)**2)
        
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

    # Materials for outer shell surface and dark interior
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
    mod_sol_b.material_offset = 1  # Interior gets dark material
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
    mod_sol_t.offset = -1.0
    mod_sol_t.material_offset = 1
    mod_sol_t.use_rim = True

    mod_sub_t = valve_top.modifiers.new(name="Subsurf", type='SUBSURF')
    mod_sub_t.levels = 1
    mod_sub_t.render_levels = 2

    # Apply modifiers before positioning and joining
    for obj in (valve_bottom, valve_top):
        bpy.context.view_layer.objects.active = obj
        for mod in list(obj.modifiers):
            bpy.ops.object.modifier_apply(modifier=mod.name)

    # Position valve halves hinged cleanly along y=0 and partially open
    valve_bottom.rotation_euler = (math.radians(-12.0), 0.0, 0.0)
    valve_bottom.location = (0.0, 0.0, -0.01)

    valve_top.rotation_euler = (math.radians(16.0), 0.0, 0.0)
    valve_top.location = (0.0, 0.0, 0.01)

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

    # Orient the assembled shell into a three-quarter perspective pose at origin
    scallop.location = (0.0, 0.0, 0.0)
    scallop.rotation_euler = (math.radians(28.0), math.radians(-12.0), math.radians(-38.0))

if __name__ == "__main__":
    main()