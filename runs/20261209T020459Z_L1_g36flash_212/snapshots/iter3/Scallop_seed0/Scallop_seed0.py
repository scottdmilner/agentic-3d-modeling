import bpy
import bmesh
import math
from mathutils import Vector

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
    Generate geometric scallop valve with cupped fan shape, realistic curved auricles (ears),
    seamlessly blended hinge extensions with ear costae, 17 radial ribs, and growth ridges.
    """
    nu = 97   # Radial angular resolution
    nv = 113  # Concentric growth resolution

    verts = []
    faces = []

    v_ear_split = 0.22
    w_hinge = 0.76   # Hinge line full width
    w_notch = 0.48   # Width at byssal notch (ear transition)
    depth_max = 0.40 if is_top else 0.50  # Shell concavity depth

    for j in range(nv):
        v = j / (nv - 1)
        for i in range(nu):
            u = (i / (nu - 1)) * 2.0 - 1.0  # Normalized u from -1.0 to 1.0
            abs_u = abs(u)
            side = 1.0 if u >= 0 else -1.0

            # Continuous overall dome concavity across entire shell surface
            arch_x = math.cos(u * math.pi * 0.46)**0.65
            arch_y = math.sin(v * math.pi * 0.80)**1.1
            z_cup = -depth_max * arch_x * arch_y

            if v <= v_ear_split:
                # --- HINGE & AURICLES (EARS) REGION ---
                t_ear = v / v_ear_split  # 0 at hinge line, 1 at ear notch

                # Central umbo width expands from apex at hinge line to disk base
                w_beak = 0.10 * (1.0 - t_ear) + 0.28 * t_ear

                # Ear outer curve from hinge tip to notch with natural byssal notch contour
                w_outer = w_hinge * (1.0 - (t_ear**0.85)) + w_notch * (t_ear**0.85)
                notch_indent = 0.03 * math.sin(t_ear * math.pi)
                w_outer -= side * notch_indent

                if abs_u <= 0.32:
                    # Umbo (Beak Apex)
                    u_norm = u / 0.32
                    x = u_norm * w_beak
                    y = t_ear * 0.28
                    z_detail = 0.008 * math.cos(17.0 * math.pi * u) * (t_ear**1.5)
                else:
                    # Flaring Curved Auricles (Ears)
                    s = (abs_u - 0.32) / 0.68  # 0 to 1 from umbo edge to ear outer tip
                    x_in = side * w_beak
                    x_out = side * w_outer
                    x = x_in * (1.0 - s) + x_out * s
                    y = 0.28 * t_ear * (1.0 - 0.15 * s)

                    # Curved 3D Ear Details (5 radiating ear costae, growth lines, and byssal groove)
                    ear_ribs = 0.014 * math.sin(s * 5.0 * math.pi) * (1.0 - 0.3 * t_ear) * s
                    ear_growth = 0.004 * math.sin(t_ear * 14.0 * math.pi)
                    groove = -0.018 * math.exp(-((s) / 0.25)**2) * t_ear

                    z_detail = ear_ribs + ear_growth + groove

                # Smoothly raised hinge rail along top edge
                if j == 0:
                    z_detail += 0.006 * (1.0 - abs_u**2)

                z = z_cup + z_detail

            else:
                # --- MAIN FAN DISK REGION ---
                t_disk = (v - v_ear_split) / (1.0 - v_ear_split)  # 0 at notch, 1 at outer rim

                angle = u * math.radians(55.0)
                margin_factor = math.cos(u * math.pi * 0.44)**0.22
                r_max = 1.48 * margin_factor

                # Base transition smoothly matching ear notch at t_disk = 0
                if abs_u <= 0.32:
                    x_base = (u / 0.32) * 0.28
                    y_base = 0.28
                else:
                    s = (abs_u - 0.32) / 0.68
                    x_base = side * (0.28 * (1.0 - s) + w_notch * s)
                    y_base = 0.28 * (1.0 - 0.15 * s)

                x_margin = r_max * math.sin(angle)
                y_margin = 0.28 + r_max * math.cos(angle)

                x = x_base * (1.0 - t_disk) + x_margin * t_disk
                y = y_base * (1.0 - t_disk) + y_margin * t_disk

                # 17 Prominent Radial Ribs (Costae)
                num_ribs = 17
                rib_wave = math.cos(num_ribs * math.pi * u)
                rib_profile = math.copysign(abs(rib_wave)**0.65, rib_wave)
                rib_amp = 0.058 * (t_disk**1.1)

                # Concentric growth ridges (annuli)
                ring1 = math.sin(t_disk * 42.0 * math.pi)
                ring2 = math.sin(t_disk * 88.0 * math.pi + rib_wave * 0.4)
                growth_ring = (0.008 * ring1 + 0.004 * ring2) * (0.15 + 0.85 * t_disk)

                z = z_cup + rib_profile * rib_amp + growth_ring

            if is_top:
                z = -z * 0.85

            verts.append((x, y, z))

    # Quad mesh topology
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

def apply_vertex_colors(obj):
    """Add vertex color attribute for outer growth rings."""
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

    # Solidify & Subsurf for Bottom Valve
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

    # Position valve halves hinged along top line and partially open
    valve_bottom.rotation_euler = (math.radians(-12.0), 0.0, 0.0)
    valve_bottom.location = (0.0, 0.0, -0.015)

    valve_top.rotation_euler = (math.radians(16.0), 0.0, 0.0)
    valve_top.location = (0.0, 0.0, 0.015)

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
