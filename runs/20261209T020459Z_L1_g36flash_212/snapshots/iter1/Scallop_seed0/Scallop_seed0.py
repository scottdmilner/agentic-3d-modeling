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
    Generate geometric scallop valve with cupped fan shape, realistic triangular auricles (ears),
    straight top hinge line, 17 radial ribs, and growth ridges.
    """
    nu = 89   # Radial angular resolution
    nv = 109  # Concentric growth resolution

    verts = []
    faces = []

    v_ear_split = 0.20
    w_hinge = 0.72  # Wide straight hinge line
    w_notch = 0.44  # Byssal notch width where ear meets main body
    depth_max = 0.38 if is_top else 0.48  # Pronounced cupping / concavity

    for j in range(nv):
        v = j / (nv - 1)
        for i in range(nu):
            u = (i / (nu - 1)) * 2.0 - 1.0  # Normalized u from -1.0 to 1.0
            abs_u = abs(u)
            side = 1.0 if u >= 0 else -1.0

            # Base contour coordinates at the ear-to-disk transition (v = v_ear_split)
            if abs_u <= 0.35:
                u_local = u / 0.35
                x_base = u_local * 0.26
                y_base = 0.26
                z_base_val = -depth_max * 0.22 * (1.0 - u_local**2)
            else:
                s_base = (abs_u - 0.35) / 0.65
                x_base = side * (0.26 * (1.0 - s_base) + w_notch * s_base)
                y_base = 0.26 * (1.0 - 0.15 * s_base)
                z_base_val = 0.0

            if v <= v_ear_split:
                # Hinge & Triangular Auricles (Ears) Region
                t = v / v_ear_split  # 0 at straight top hinge line, 1 at ear notch

                if abs_u <= 0.35:
                    # Central Umbo / Beak Apex
                    u_local = u / 0.35
                    w_curr = 0.14 * (1.0 - t) + 0.26 * t
                    x = u_local * w_curr
                    y = t * 0.26
                    z = -depth_max * 0.22 * (1.0 - u_local**2) * (t**1.2)
                else:
                    # Flaring Triangular Auricles (Ears)
                    s = (abs_u - 0.35) / 0.65
                    x_inner = side * (0.14 * (1.0 - t) + 0.26 * t)
                    x_outer = side * (w_hinge * (1.0 - t) + w_notch * t)
                    x = x_inner * (1.0 - s) + x_outer * s
                    y = t * 0.26 * (1.0 - 0.15 * s)

                    # Fine ear striations & thin plate profile
                    ear_ribs = 0.005 * math.sin(s * 14.0 * math.pi) * t
                    ear_growth = 0.003 * math.cos(t * 18.0 * math.pi)
                    z = -depth_max * 0.06 * (1.0 - s) * t + ear_ribs + ear_growth

                # Subtle raised hinge rail along top line
                if j == 0:
                    z += 0.008

            else:
                # Main Fan Disk Region
                t = (v - v_ear_split) / (1.0 - v_ear_split)  # 0 at umbo base, 1 at outer margin

                angle = u * math.radians(54.0)
                margin_factor = math.cos(u * math.pi * 0.44)**0.22
                r_max = 1.48 * margin_factor

                x_margin = r_max * math.sin(angle)
                y_margin = 0.26 + r_max * math.cos(angle)

                # Smooth continuous shape interpolation from umbo to outer margin
                x = x_base * (1.0 - t) + x_margin * t
                y = y_base * (1.0 - t) + y_margin * t

                # Deep interior cupping concavity (bowl curvature)
                arch_x = math.cos(u * math.pi * 0.46)**0.65
                arch_y = math.sin(t * math.pi * 0.82)**1.15
                z_dome = -depth_max * arch_x * arch_y

                # 17 Prominent Radial Ribs (Costae)
                num_ribs = 17
                rib_wave = math.cos(num_ribs * math.pi * u)
                rib_profile = math.copysign(abs(rib_wave)**0.65, rib_wave)
                rib_amp = 0.055 * (t**1.1)

                # Concentric growth ridges (annuli)
                ring1 = math.sin(t * 42.0 * math.pi)
                ring2 = math.sin(t * 88.0 * math.pi + rib_wave * 0.4)
                growth_ring = (0.008 * ring1 + 0.004 * ring2) * (0.2 + 0.8 * t)

                z = z_base_val * (1.0 - t) + z_dome + rib_profile * rib_amp + growth_ring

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
