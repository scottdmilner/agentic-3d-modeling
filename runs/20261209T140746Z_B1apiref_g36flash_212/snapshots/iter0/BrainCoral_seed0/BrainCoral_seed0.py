import bpy
import bmesh
import mathutils
import math

def create_brain_coral():
    # 1. Clear default scene
    bpy.ops.object.select_all(action='SELECT')
    bpy.ops.object.delete(confirm=False)
    bpy.context.scene.cursor.location = (0, 0, 0)

    # 2. Construct base icosphere mesh in bmesh
    bm = bmesh.new()
    bmesh.ops.create_icosphere(bm, subdivisions=6, radius=1.2)

    vert_colors = []

    # Offsets for multi-frequency noise sampling
    off1 = mathutils.Vector((1.73, 3.14, 0.82))
    off2 = mathutils.Vector((4.21, 0.57, 2.93))

    for v in bm.verts:
        p = v.co.copy()

        # Dome height adjustment: squash Z and elevate base near z=0
        p.z *= 0.72
        p.z += 0.86  # Height range approx [0.0, 1.7]

        # Macro organic asymmetry
        nx = mathutils.noise.noise(p * 0.85 + off1)
        ny = mathutils.noise.noise(p * 0.85 + off2)
        nz = mathutils.noise.noise(p * 0.85 + off1 + off2)
        p += mathutils.Vector((nx - 0.5, ny - 0.5, nz - 0.5)) * 0.14

        # Domain warping for serpentine labyrinth folds
        p_warp = p * 1.8
        wx = mathutils.noise.noise(p_warp)
        wy = mathutils.noise.noise(p_warp + off1)
        wz = mathutils.noise.noise(p_warp + off2)
        warp = mathutils.Vector((wx - 0.5, wy - 0.5, wz - 0.5)) * 0.55

        p_warped = p + warp

        # Continuous phase calculation for brain convolutions
        n1 = mathutils.noise.noise(p_warped * 3.2)
        n2 = mathutils.noise.noise(p_warped * 6.5 + off1)

        phase = (n1 * 16.0 + n2 * 5.0) * math.pi
        wave = math.sin(phase)

        # Crest and valley shaping
        if wave > 0:
            h_disp = math.pow(wave, 0.65) * 0.075
            # Central septal groove along wide crests
            if wave > 0.82:
                h_disp -= math.pow((wave - 0.82) / 0.18, 2.0) * 0.015
        else:
            h_disp = -math.pow(-wave, 0.65) * 0.055

        # Micro-texture along ridges and valleys
        septa = (mathutils.noise.noise(p * 35.0) - 0.5) * 0.006
        h_total = h_disp + septa

        # Base attachment transition (fade out displacement near bottom)
        z_val = max(0.0, p.z)
        if z_val < 0.30:
            fade = z_val / 0.30
            fade = fade * fade * (3.0 - 2.0 * fade)
        else:
            fade = 1.0

        # Flatten bottom edge resting at z=0
        if z_val < 0.12:
            flatten = max(0.0, z_val / 0.12)
            p.z *= (flatten * flatten)

        # Push outward along directional normal from core center
        center_ref = mathutils.Vector((0.0, 0.0, 0.35))
        disp_dir = (p - center_ref).normalized()

        p_final = p + disp_dir * (h_total * fade)
        v.co = p_final

        # Vertex coloring: warm beige/tan ridges with subtle pale green valley troughs
        if wave < -0.20:
            # Valley floor: pale greenish-tan tint
            t = (wave + 1.0) / 0.80
            r = 0.45 + t * (0.68 - 0.45)
            g = 0.54 + t * (0.62 - 0.54)
            b = 0.40 + t * (0.48 - 0.40)
        elif wave < 0.40:
            # Mid-slope transition: warm tan / sandy beige
            t = (wave + 0.20) / 0.60
            r = 0.68 + t * (0.84 - 0.68)
            g = 0.62 + t * (0.76 - 0.62)
            b = 0.48 + t * (0.60 - 0.48)
        else:
            # Ridge crest: bright warm ivory / beige
            t = (wave - 0.40) / 0.60
            r = 0.84 + t * (0.91 - 0.84)
            g = 0.76 + t * (0.84 - 0.76)
            b = 0.60 + t * (0.70 - 0.60)

        # Micro surface color variation
        cn = (mathutils.noise.noise(p * 12.0) - 0.5) * 0.04
        r = max(0.0, min(1.0, r + cn))
        g = max(0.0, min(1.0, g + cn))
        b = max(0.0, min(1.0, b + cn))

        vert_colors.append((r, g, b, 1.0))

    for f in bm.faces:
        f.smooth = True

    # 3. Transfer bmesh to mesh object
    mesh = bpy.data.meshes.new("BrainCoralMesh")
    bm.to_mesh(mesh)
    bm.free()

    obj = bpy.data.objects.new("BrainCoral", mesh)
    bpy.context.collection.objects.link(obj)

    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)

    # 4. Store vertex colors as point attribute
    color_attr = mesh.color_attributes.new(name="BaseColor", type='FLOAT_COLOR', domain='POINT')
    for i, col in enumerate(vert_colors):
        color_attr.data[i].color = col

    # 5. Apply subdivision surface for fine smoothness
    subd = obj.modifiers.new(name="Subdivision", type='SUBSURF')
    subd.levels = 1
    subd.render_levels = 1
    bpy.ops.object.modifier_apply(modifier="Subdivision")

    # 6. Procedural material using stored attribute
    mat = bpy.data.materials.new(name="BrainCoralMaterial")
    nodes = mat.node_tree.nodes
    links = mat.node_tree.links

    bsdf = nodes.get("Principled BSDF")
    attr_node = nodes.new(type='ShaderNodeAttribute')
    attr_node.attribute_name = "BaseColor"

    if bsdf and attr_node:
        links.new(attr_node.outputs['Color'], bsdf.inputs['Base Color'])
        bsdf.inputs['Roughness'].default_value = 0.55

    obj.data.materials.append(mat)
    mesh.update()

create_brain_coral()