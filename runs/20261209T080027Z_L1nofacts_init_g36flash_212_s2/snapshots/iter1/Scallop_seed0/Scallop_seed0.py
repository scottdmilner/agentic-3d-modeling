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
    """Generate high-detail geometric scallop valve with fan shape, triangular auricles (ears), 17 radial ribs, and growth ridges."""
    nu_fan = 65
    nv_fan = 65
    depth = 0.22 if is_top else 0.28
    w_hinge = 0.55  # Half-width of top hinge line

    # 1. Fan Body Vertices & Faces
    fan_verts = []
    fan_faces = []

    nv_attach = 18  # Steps along lower fan side attached to ears

    left_attach_indices = []
    right_attach_indices = []

    for j in range(nv_fan):
        t = j / (nv_fan - 1)
        r_ratio = 0.02 + 0.98 * t

        for i in range(nu_fan):
            u_norm = (i / (nu_fan - 1)) * 2.0 - 1.0  # -1.0 to 1.0
            max_angle = math.radians(52.0)
            angle = u_norm * max_angle

            # Curved outer margin contour profile
            margin_factor = math.cos(u_norm * math.pi * 0.46)**0.22
            r_max = 1.48 * margin_factor
            r = r_ratio * r_max

            x = r * math.sin(angle)
            y = r * math.cos(angle)

            # Bowl depth / curvature
            z_dome = -depth * math.sin(t * math.pi * 0.5) * (1.0 - 0.15 * u_norm**2)

            # 17 Prominent Radial Ribs (Costae)
            num_ribs = 17
            rib_wave = math.cos(num_ribs * math.pi * u_norm)
            rib_profile = math.copysign(abs(rib_wave)**0.7, rib_wave)
            rib_amp = 0.042 * (t**1.15)

            # Concentric growth ridges (annuli)
            growth_ring = 0.006 * math.sin(t * 40.0 * math.pi) * t

            z = z_dome + rib_profile * rib_amp + growth_ring

            if is_top:
                z = -z * 0.88

            idx = len(fan_verts)
            fan_verts.append((x, y, z))

            if i == 0 and j <= nv_attach:
                left_attach_indices.append(idx)
            if i == nu_fan - 1 and j <= nv_attach:
                right_attach_indices.append(idx)

    for j in range(nv_fan - 1):
        for i in range(nu_fan - 1):
            i0 = j * nu_fan + i
            i1 = i0 + 1
            i2 = (j + 1) * nu_fan + 1 + i
            i3 = (j + 1) * nu_fan + i
            fan_faces.append((i0, i1, i2, i3))

    # 2. Triangular Auricles (Ears) flanking the hinge
    nu_ear = 13
    nv_ear = nv_attach + 1

    # Left Ear
    left_ear_verts = []
    left_ear_faces = []

    for j in range(nv_ear):
        t_e = j / (nv_ear - 1)
        p_inner = Vector(fan_verts[left_attach_indices[j]])

        # Top outer corner of left ear along straight hinge line
        p_top_outer = Vector((-w_hinge, 0.0, 0.0))
        # Outer notch corner of left ear (auricular sinus)
        p_bot_outer = Vector((-0.46, 0.32, p_inner.z * 0.5))

        p_outer = (1.0 - t_e) * p_top_outer + t_e * p_bot_outer

        for i in range(nu_ear):
            s = i / (nu_ear - 1)  # 0 at fan inner edge, 1 at ear outer margin
            pos = (1.0 - s) * p_inner + s * p_outer
            
            # Subtle vertical ear striations
            striation = 0.003 * math.sin(s * 10.0 * math.pi) * (1.0 - s)
            pos.z += striation

            left_ear_verts.append((pos.x, pos.y, pos.z))

    for j in range(nv_ear - 1):
        for i in range(nu_ear - 1):
            i0 = j * nu_ear + i
            i1 = i0 + 1
            i2 = (j + 1) * nu_ear + 1 + i
            i3 = (j + 1) * nu_ear + i
            left_ear_faces.append((i0, i1, i2, i3))

    # Right Ear
    right_ear_verts = []
    right_ear_faces = []

    for j in range(nv_ear):
        t_e = j / (nv_ear - 1)
        p_inner = Vector(fan_verts[right_attach_indices[j]])

        p_top_outer = Vector((w_hinge, 0.0, 0.0))
        p_bot_outer = Vector((0.46, 0.32, p_inner.z * 0.5))

        p_outer = (1.0 - t_e) * p_top_outer + t_e * p_bot_outer

        for i in range(nu_ear):
            s = i / (nu_ear - 1)
            pos = (1.0 - s) * p_inner + s * p_outer
            
            striation = 0.003 * math.sin(s * 10.0 * math.pi) * (1.0 - s)
            pos.z += striation

            right_ear_verts.append((pos.x, pos.y, pos.z))

    for j in range(nv_ear - 1):
        for i in range(nu_ear - 1):
            i0 = j * nu_ear + i
            i1 = i0 + 1
            i2 = (j + 1) * nu_ear + 1 + i
            i3 = (j + 1) * nu_ear + i
            right_ear_faces.append((i0, i1, i2, i3))

    # Build combined Mesh via BMesh and merge boundary vertices cleanly
    bm = bmesh.new()

    fan_bm_verts = [bm.verts.new(v) for v in fan_verts]
    bm.verts.ensure_lookup_table()
    for f in fan_faces:
        bm.faces.new([fan_bm_verts[idx] for idx in f])

    l_ear_bm_verts = [bm.verts.new(v) for v in left_ear_verts]
    bm.verts.ensure_lookup_table()
    for f in left_ear_faces:
        bm.faces.new([l_ear_bm_verts[idx] for idx in f])

    r_ear_bm_verts = [bm.verts.new(v) for v in right_ear_verts]
    bm.verts.ensure_lookup_table()
    for f in right_ear_faces:
        bm.faces.new([r_ear_bm_verts[idx] for idx in f])

    # Merge overlapping seam vertices between ears and fan
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=0.001)

    # Recalculate face normals
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)

    mesh = bpy.data.meshes.new(name + "_mesh")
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

    # Position valve halves touching directly at narrow hinge line and partially open
    valve_bottom.rotation_euler = (math.radians(-14.0), 0.0, 0.0)
    valve_bottom.location = (0.0, 0.0, 0.0)

    valve_top.rotation_euler = (math.radians(16.0), 0.0, 0.0)
    valve_top.location = (0.0, 0.0, 0.0)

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
