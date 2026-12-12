import bpy
import bmesh
import mathutils
import math

def create_brain_coral():
    # 1. Clear default scene
    bpy.ops.object.select_all(action='SELECT')
    bpy.ops.object.delete(confirm=False)
    bpy.context.scene.cursor.location = (0, 0, 0)

    # 2. Construct dome mesh using bmesh
    bm = bmesh.new()
    bmesh.ops.create_icosphere(bm, subdivisions=6, radius=1.2)

    vert_colors = []
    
    # Offsets for multi-frequency noise field
    off1 = mathutils.Vector((1.73, 3.14, 0.82))
    off2 = mathutils.Vector((4.21, 0.57, 2.93))

    for v in bm.verts:
        p = v.co.copy()
        
        # Dome height adjustment: squash Z and place base at z=0
        p.z *= 0.70
        p.z += 0.84  # Range z in [0.0, 1.68]
        
        # Macro organic asymmetry
        macro_n = mathutils.noise.noise_vector(p * 0.85 + off1)
        p += macro_n * 0.07
        
        # Domain warp for continuous serpentine meanders
        warp = mathutils.noise.noise_vector(p * 1.5 + off2) * 0.38
        p_warped = p + warp
        
        # Continuous labyrinth phase calculation
        n1 = mathutils.noise.noise(p_warped * 3.4, mathutils.noise.types.PERLIN_ORIGINAL)
        n2 = mathutils.noise.noise(p_warped * 6.8 + off1, mathutils.noise.types.PERLIN_ORIGINAL)
        
        phase = (n1 * 18.0 + n2 * 4.2) * math.pi
        wave = math.sin(phase)
        
        # Ridge crest and valley trough shaping
        if wave > 0:
            h_base = math.pow(wave, 0.65) * 0.08
            # Ridge crest central septal groove
            if wave > 0.80:
                h_base -= math.pow((wave - 0.80) / 0.20, 2.0) * 0.018
        else:
            h_base = -math.pow(-wave, 0.65) * 0.06
            
        # Micro septa wall texture
        wall_factor = 1.0 - abs(wave)
        septa_noise = mathutils.noise.noise(p * 40.0)
        septa = septa_noise * wall_factor * 0.005
        
        h_total = h_base + septa
        
        # Fade displacement near bottom attachment base
        z_val = max(0.0, p.z)
        if z_val < 0.25:
            fade = z_val / 0.25
            fade = fade * fade * (3.0 - 2.0 * fade)
        else:
            fade = 1.0
            
        # Flatten bottom base resting at z=0
        if z_val < 0.10:
            factor = z_val / 0.10
            p.z *= (factor * factor)
            
        # Normal direction displacement outward from center
        center_ref = mathutils.Vector((0.0, 0.0, 0.35))
        disp_dir = (p - center_ref).normalized()
        
        # Apply displacement
        p_final = p + disp_dir * (h_total * fade)
        v.co = p_final
        
        # Compute procedural vertex color attribute (warm beige, tan, and pale green valleys)
        norm_h = max(-1.0, min(1.0, h_total / 0.08))
        if norm_h < -0.15:
            t = (norm_h + 1.0) / 0.85
            r = 0.42 + t * (0.72 - 0.42)
            g = 0.52 + t * (0.60 - 0.52)
            b = 0.40 + t * (0.46 - 0.40)
        else:
            t = (norm_h + 0.15) / 1.15
            r = 0.72 + t * (0.87 - 0.72)
            g = 0.60 + t * (0.79 - 0.60)
            b = 0.46 + t * (0.67 - 0.46)
            
        c_noise = (mathutils.noise.noise(p * 14.0) - 0.5) * 0.03
        r = max(0.0, min(1.0, r + c_noise))
        g = max(0.0, min(1.0, g + c_noise))
        b = max(0.0, min(1.0, b + c_noise))
        
        vert_colors.append((r, g, b, 1.0))

    for f in bm.faces:
        f.smooth = True

    # 3. Create Blender object
    mesh = bpy.data.meshes.new("BrainCoralMesh")
    bm.to_mesh(mesh)
    bm.free()

    obj = bpy.data.objects.new("BrainCoral", mesh)
    bpy.context.collection.objects.link(obj)

    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)

    # Store color attribute
    color_attr = mesh.color_attributes.new(name="BaseColor", type='FLOAT_COLOR', domain='POINT')
    for i, col in enumerate(vert_colors):
        color_attr.data[i].color = col

    # 4. Subdivision modifier for high smoothness
    subd = obj.modifiers.new(name="Subdivision", type='SUBSURF')
    subd.levels = 1
    subd.render_levels = 1
    bpy.ops.object.modifier_apply(modifier="Subdivision")

    # 5. Create procedural material
    mat = bpy.data.materials.new(name="BrainCoralMaterial")
    nodes = mat.node_tree.nodes
    links = mat.node_tree.links

    bsdf = nodes.get("Principled BSDF")
    attr_node = nodes.new(type='ShaderNodeAttribute')
    attr_node.attribute_name = "BaseColor"

    if bsdf and attr_node:
        links.new(attr_node.outputs['Color'], bsdf.inputs['Base Color'])
        bsdf.inputs['Roughness'].default_value = 0.50

    obj.data.materials.append(mat)
    mesh.update()

create_brain_coral()