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
    Generate high-detail geometric scallop valve with:
    - Cupped/concave hollow fan body
    - Distinct lateral hinge ears (auricles)
    - Straight hinge line along base (y=0)
    - 17 radial costae (ribs) and concentric growth rings
    """
    bm = bmesh.new()

    w_hinge = 0.48
    r_beak = 0.05
    max_angle = math.radians(50.0)
    depth = 0.18 if is_top else 0.22

    # 1. FAN BODY GEOMETRY
    nu = 65  # Radial resolution
    nv = 49  # Concentric resolution
    fan_verts = []

    for j in range(nv):
        v = j / (nv - 1)
        row = []
        for i in range(nu):
            u = i / (nu - 1)
            u_norm = u * 2.0 - 1.0
            theta = u_norm * max_angle

            # Outer rim contour formula
            r_rim = 1.22 * (math.cos(u_norm * math.pi * 0.45)**0.32)
            r = r_beak + v * (r_rim - r_beak)

            x = r * math.sin(theta)
            y = r * math.cos(theta) - r_beak * math.cos(max_angle)

            # Dish concavity (hollow bowl interior): zero at hinge & rim, max depth in center
            z_cup = -depth * math.sin(v * math.pi)

            # 17 Prominent Radial Ribs (Costae)
            num_ribs = 17
            rib_wave = math.cos(num_ribs * math.pi * u_norm)
            rib_profile = math.copysign(abs(rib_wave)**0.7, rib_wave)
            rib_amp = 0.035 * (v**1.1)

            # Concentric Growth Rings
            growth = 0.005 * math.sin(v * 42.0 * math.pi) * (0.1 + 0.9 * v)

            z = z_cup + rib_profile * rib_amp + growth

            if is_top:
                z = -z * 0.88

            bv = bm.verts.new((x, y, z))
            row.append(bv)
        fan_verts.append(row)

    # Fan faces
    for j in range(nv - 1):
        for i in range(nu - 1):
            v0 = fan_verts[j][i]
            v1 = fan_verts[j][i+1]
            v2 = fan_verts[j+1][i+1]
            v3 = fan_verts[j+1][i]
            if is_top:
                bm.faces.new((v0, v3, v2, v1))
            else:
                bm.faces.new((v0, v1, v2, v3))

    # 2. AURICLES (HINGE EARS / WINGS)
    v_attach_idx = int(nv * 0.24)
    ne_x = 10
    ne_y = 10

    # Left Ear
    p_bot_out = Vector((-w_hinge, 0.0, 0.0))
    p_top_out = Vector((-w_hinge, 0.16, 0.0))

    left_ear_grid = []
    for je in range(ne_y + 1):
        sy = je / ne_y
        v_idx = int(round(sy * v_attach_idx))
        p_in = fan_verts[v_idx][0].co
        p_out = p_bot_out.lerp(p_top_out, sy)

        row = []
        for ie in range(ne_x + 1):
            if ie == 0:
                row.append(fan_verts[v_idx][0])
            else:
                sx = ie / ne_x
                p = p_in.lerp(p_out, sx)
                ear_rib = 0.003 * math.sin(sx * 14.0 * math.pi) + 0.002 * math.sin(sy * 10.0 * math.pi)
                if is_top:
                    ear_rib = -ear_rib
                bv = bm.verts.new((p.x, p.y, p.z + ear_rib))
                row.append(bv)
        left_ear_grid.append(row)

    for je in range(ne_y):
        for ie in range(ne_x):
            v0 = left_ear_grid[je][ie]
            v1 = left_ear_grid[je][ie+1]
            v2 = left_ear_grid[je+1][ie+1]
            v3 = left_ear_grid[je+1][ie]
            if is_top:
                bm.faces.new((v0, v3, v2, v1))
            else:
                bm.faces.new((v0, v1, v2, v3))

    # Right Ear
    p_bot_out_r = Vector((w_hinge, 0.0, 0.0))
    p_top_out_r = Vector((w_hinge, 0.16, 0.0))

    right_ear_grid = []
    for je in range(ne_y + 1):
        sy = je / ne_y
        v_idx = int(round(sy * v_attach_idx))
        p_in = fan_verts[v_idx][-1].co
        p_out = p_bot_out_r.lerp(p_top_out_r, sy)

        row = []
        for ie in range(ne_x + 1):
            if ie == 0:
                row.append(fan_verts[v_idx][-1])
            else:
                sx = ie / ne_x
                p = p_in.lerp(p_out, sx)
                ear_rib = 0.003 * math.sin(sx * 14.0 * math.pi) + 0.002 * math.sin(sy * 10.0 * math.pi)
                if is_top:
                    ear_rib = -ear_rib
                bv = bm.verts.new((p.x, p.y, p.z + ear_rib))
                row.append(bv)
        right_ear_grid.append(row)

    for je in range(ne_y):
        for ie in range(ne_x):
            v0 = right_ear_grid[je][ie]
            v1 = right_ear_grid[je][ie+1]
            v2 = right_ear_grid[je+1][ie+1]
            v3 = right_ear_grid[je+1][ie]
            if is_top:
                bm.faces.new((v0, v3, v2, v1))
            else:
                bm.faces.new((v0, v1, v2, v3))

    # Clean normals
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)

    mesh = bpy.data.meshes.new(name + "_mesh")
    bm.to_mesh(mesh)
    bm.free()

    obj = bpy.data.objects.new(name, mesh)
    return obj

def apply_vertex_colors(obj):
    """Add vertex color attribute for outer growth rings and subtle patterns."""
    mesh = obj.data
    color_layer = mesh.color_attributes.new(name="Col", type='BYTE_COLOR', domain='CORNER')
    
    cream = (0.90, 0.83, 0.70, 1.0)
    brown = (0.40, 0.20, 0.09, 1.0)
    dark_brown = (0.18, 0.08, 0.03, 1.0)

    for loop in mesh.loops:
        v_idx = loop.vertex_index
        co = mesh.vertices[v_idx].co
        r = math.sqrt((co.x * 0.75)**2 + co.y**2)
        
        ring_val = 0.5 + 0.5 * math.sin(r * 32.0 + math.sin(co.x * 5.0) * 0.4)
        
        if ring_val > 0.55:
            t_col = (ring_val - 0.55) / 0.45
            col = [cream[k] * (1 - t_col) + brown[k] * t_col for k in range(4)]
        else:
            t_col = ring_val / 0.55
            col = [dark_brown[k] * (1 - t_col) + cream[k] * t_col for k in range(4)]

        color_layer.data[loop.index].color = col

def main():
    clear_scene()

    # Materials for outer shell and dark interior
    mat_outer = create_simple_material("Scallop_Outer", (0.72, 0.56, 0.42, 1.0), roughness=0.5)
    mat_inner = create_simple_material("Scallop_Inner", (0.10, 0.05, 0.03, 1.0), roughness=0.25)

    # Generate Bottom Valve
    valve_bottom = generate_scallop_valve("Valve_Bottom", is_top=False)
    bpy.context.collection.objects.link(valve_bottom)
    apply_vertex_colors(valve_bottom)

    valve_bottom.data.materials.append(mat_outer)
    valve_bottom.data.materials.append(mat_inner)

    mod_sol_b = valve_bottom.modifiers.new(name="Solidify", type='SOLIDIFY')
    mod_sol_b.thickness = 0.024
    mod_sol_b.offset = -1.0
    mod_sol_b.material_offset = 1  # Interior faces get dark interior material
    mod_sol_b.use_rim = True

    mod_sub_b = valve_bottom.modifiers.new(name="Subsurf", type='SUBSURF')
    mod_sub_b.levels = 1
    mod_sub_b.render_levels = 2

    # Generate Top Valve
    valve_top = generate_scallop_valve("Valve_Top", is_top=True)
    bpy.context.collection.objects.link(valve_top)
    apply_vertex_colors(valve_top)

    valve_top.data.materials.append(mat_outer)
    valve_top.data.materials.append(mat_inner)

    mod_sol_t = valve_top.modifiers.new(name="Solidify", type='SOLIDIFY')
    mod_sol_t.thickness = 0.024
    mod_sol_t.offset = -1.0
    mod_sol_t.material_offset = 1
    mod_sol_t.use_rim = True

    mod_sub_t = valve_top.modifiers.new(name="Subsurf", type='SUBSURF')
    mod_sub_t.levels = 1
    mod_sub_t.render_levels = 2

    # Apply modifiers prior to positioning and joining
    for obj in (valve_bottom, valve_top):
        bpy.context.view_layer.objects.active = obj
        for mod in list(obj.modifiers):
            bpy.ops.object.modifier_apply(modifier=mod.name)

    # Position valves hinged directly along their straight base edges at y=0, z=0
    valve_bottom.rotation_euler = (math.radians(-16.0), 0.0, 0.0)
    valve_bottom.location = (0.0, 0.0, 0.0)

    valve_top.rotation_euler = (math.radians(16.0), 0.0, 0.0)
    valve_top.location = (0.0, 0.0, 0.0)

    # Join both valves into ONE cohesive scallop assembly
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

    # Center origin to geometry bounds
    bpy.ops.object.origin_set(type='ORIGIN_GEOMETRY', center='BOUNDS')

    # Pose into three-quarter perspective orientation at origin
    scallop.location = (0.0, 0.0, 0.0)
    scallop.rotation_euler = (math.radians(28.0), math.radians(-12.0), math.radians(-38.0))

if __name__ == "__main__":
    main()