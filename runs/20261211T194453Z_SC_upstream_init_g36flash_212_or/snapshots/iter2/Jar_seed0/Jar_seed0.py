import bpy
import bmesh
import math

def clear_scene():
    """Clear existing objects in the scene."""
    bpy.ops.object.select_all(action='SELECT')
    bpy.ops.object.delete(confirm=False)

def create_brown_glass_material():
    """Create a transparent brownish tinted glass material."""
    mat = bpy.data.materials.new(name="BrownishTintedGlass")
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    nodes.clear()
    
    output_node = nodes.new(type='ShaderNodeOutputMaterial')
    bsdf = nodes.new(type='ShaderNodeBsdfPrincipled')
    
    # Warm amber / brownish glass tint
    bsdf.inputs['Base Color'].default_value = (0.35, 0.16, 0.04, 1.0)
    bsdf.inputs['Roughness'].default_value = 0.03
    bsdf.inputs['IOR'].default_value = 1.52
    
    if 'Transmission Weight' in bsdf.inputs:
        bsdf.inputs['Transmission Weight'].default_value = 0.88
    elif 'Transmission' in bsdf.inputs:
        bsdf.inputs['Transmission'].default_value = 0.88
        
    mat.node_tree.links.new(bsdf.outputs['BSDF'], output_node.inputs['Surface'])
    return mat

def create_dark_lid_material():
    """Create a dark charcoal black matte/semi-matte lid material."""
    mat = bpy.data.materials.new(name="DarkLidMaterial")
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    nodes.clear()
    
    output_node = nodes.new(type='ShaderNodeOutputMaterial')
    bsdf = nodes.new(type='ShaderNodeBsdfPrincipled')
    
    # Very dark charcoal black
    bsdf.inputs['Base Color'].default_value = (0.012, 0.012, 0.015, 1.0)
    bsdf.inputs['Roughness'].default_value = 0.35
    if 'Metallic' in bsdf.inputs:
        bsdf.inputs['Metallic'].default_value = 0.1
        
    mat.node_tree.links.new(bsdf.outputs['BSDF'], output_node.inputs['Surface'])
    return mat

def build_hexagonal_jar():
    """Build tall hexagonal glass jar with clean profile geometry."""
    mesh = bpy.data.meshes.new("HexJarMesh")
    obj = bpy.data.objects.new("HexJar", mesh)
    bpy.context.collection.objects.link(obj)
    
    bm = bmesh.new()
    
    r_body = 0.65
    r_neck = 0.46
    
    h_base = 0.06
    h_body = 1.65
    h_shoulder = 1.88
    h_neck = 2.08

    def hex_loop(radius, z_val):
        return [
            bm.verts.new((
                radius * math.cos(i * math.pi / 3.0 + math.pi / 6.0),
                radius * math.sin(i * math.pi / 3.0 + math.pi / 6.0),
                z_val
            ))
            for i in range(6)
        ]

    loop_0 = hex_loop(r_body * 0.92, 0.0)
    loop_1 = hex_loop(r_body, h_base)
    loop_2 = hex_loop(r_body, h_body)
    loop_3 = hex_loop(r_neck, h_shoulder)
    loop_4 = hex_loop(r_neck, h_neck)

    # Bottom cap
    bm.faces.new(reversed(loop_0))

    # Loft profile loops cleanly without twisting
    loops = [loop_0, loop_1, loop_2, loop_3, loop_4]
    for l_idx in range(len(loops) - 1):
        l_curr = loops[l_idx]
        l_next = loops[l_idx + 1]
        for i in range(6):
            bm.faces.new([
                l_curr[i],
                l_curr[(i + 1) % 6],
                l_next[(i + 1) % 6],
                l_next[i]
            ])

    bm.to_mesh(mesh)
    bm.free()

    # Enable smooth shading for clean modifier beveling
    for p in mesh.polygons:
        p.use_smooth = True

    # Bevel vertical hexagonal corners
    bevel_mod = obj.modifiers.new(name="EdgeBevel", type='BEVEL')
    bevel_mod.width = 0.04
    bevel_mod.segments = 3
    bevel_mod.limit_method = 'ANGLE'
    bevel_mod.angle_limit = math.radians(25)

    # Solidify modifier for glass thickness
    solid_mod = obj.modifiers.new(name="GlassWalls", type='SOLIDIFY')
    solid_mod.thickness = 0.045
    solid_mod.offset = -1.0
    solid_mod.use_even_offset = True
    solid_mod.use_rim = True

    glass_mat = create_brown_glass_material()
    obj.data.materials.append(glass_mat)
    
    return obj

def build_flat_disc_lid():
    """Build the dark flat disc lid fitting snugly on top of the jar."""
    mesh = bpy.data.meshes.new("LidMesh")
    obj = bpy.data.objects.new("Lid", mesh)
    bpy.context.collection.objects.link(obj)

    bm = bmesh.new()

    lid_radius = 0.49
    lid_thickness = 0.10
    lid_z_bottom = 2.05
    lid_z_top = lid_z_bottom + lid_thickness
    segments = 48

    b_verts = [bm.verts.new((lid_radius * math.cos(i * 2 * math.pi / segments),
                             lid_radius * math.sin(i * 2 * math.pi / segments),
                             lid_z_bottom)) for i in range(segments)]
    
    t_verts = [bm.verts.new((lid_radius * math.cos(i * 2 * math.pi / segments),
                             lid_radius * math.sin(i * 2 * math.pi / segments),
                             lid_z_top)) for i in range(segments)]

    bm.faces.new(reversed(b_verts))
    bm.faces.new(t_verts)

    for i in range(segments):
        bm.faces.new([
            b_verts[i],
            b_verts[(i + 1) % segments],
            t_verts[(i + 1) % segments],
            t_verts[i]
        ])

    bm.to_mesh(mesh)
    bm.free()

    for p in mesh.polygons:
        p.use_smooth = True

    bevel_mod = obj.modifiers.new(name="LidBevel", type='BEVEL')
    bevel_mod.width = 0.008
    bevel_mod.segments = 2
    bevel_mod.limit_method = 'ANGLE'
    bevel_mod.angle_limit = math.radians(40)

    lid_mat = create_dark_lid_material()
    obj.data.materials.append(lid_mat)

    return obj

def main():
    clear_scene()
    
    jar = build_hexagonal_jar()
    lid = build_flat_disc_lid()

    lid.parent = jar

    bpy.context.view_layer.objects.active = jar
    jar.select_set(True)
    lid.select_set(True)

if __name__ == "__main__":
    main()